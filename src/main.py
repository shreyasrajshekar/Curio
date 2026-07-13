"""
Curio — Main Entry Point
Wires together configuration, vault, AI, worker, and UI.
"""
import os
import sys
import queue
import threading

# Ensure the project root is on the Python path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import config
from src.vault import VaultManager
from src.ai import GeminiClient
from src.utils import AppStatistics, AppLogger, QueueWorker
from src.ui import KnowledgeCuratorApp


def main():
    # 1. Ensure the vault directory exists (default path if not configured)
    vault_path = config.get("vault_path")
    if vault_path:
        os.makedirs(vault_path, exist_ok=True)

        # Create default folder structure
        for folder in config.get("default_folders"):
            os.makedirs(os.path.join(vault_path, folder), exist_ok=True)

    # 2. Initialize shared components
    stats = AppStatistics()
    
    log_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "curator.log")
    logger = AppLogger(log_file=log_file)

    vault_mgr = VaultManager(vault_path=vault_path)
    ai_client = GeminiClient(api_key=config.get("gemini_api_key"))

    task_queue: queue.Queue = queue.Queue()

    # 3. Launch the UI (must happen on main thread)
    app = KnowledgeCuratorApp(task_queue, stats, logger)

    # 4. Define conflict resolver (bridges worker thread → UI thread)
    def conflict_resolver(new_concept: str, candidates: list) -> str:
        return app.show_conflict_dialog(new_concept, candidates)

    # 5. Start the background worker thread
    worker = QueueWorker(
        task_queue=task_queue,
        vault_mgr=vault_mgr,
        ai_client=ai_client,
        stats=stats,
        logger=logger,
        conflict_resolver_callback=conflict_resolver
    )

    # When settings are saved, reinitialize vault and AI client
    def refresh_components():
        new_vault_path = config.get("vault_path")
        vault_mgr.set_vault_path(new_vault_path)
        ai_client.update_api_key(config.get("gemini_api_key"))

    # Monkey-patch the app's on_settings_saved to also refresh components
    _original_on_settings = app._on_settings_saved
    def _extended_on_settings():
        _original_on_settings()
        refresh_components()
    app._on_settings_saved = _extended_on_settings

    worker.start()
    logger.log("INFO", "Curio started. Ready to curate your vault.")

    # 6. Run the Tkinter main loop
    app.mainloop()

    # 7. Graceful shutdown
    worker.stop()
    logger.log("INFO", "Curio shut down.")


if __name__ == "__main__":
    main()
