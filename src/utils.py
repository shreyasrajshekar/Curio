import os
import re
import time
import datetime
import threading
import queue
import traceback
from typing import List, Dict, Any, Callable, Optional, Tuple

class AppStatistics:
    """Thread-safe statistics tracking."""
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.extracted_concepts = 0
            self.created_notes = 0
            self.updated_notes = 0
            self.links_generated = 0
            self.processed_items = 0

    def increment_concepts(self, count: int = 1) -> None:
        with self.lock:
            self.extracted_concepts += count

    def increment_created(self, count: int = 1) -> None:
        with self.lock:
            self.created_notes += count

    def increment_updated(self, count: int = 1) -> None:
        with self.lock:
            self.updated_notes += count

    def increment_links(self, count: int = 1) -> None:
        with self.lock:
            self.links_generated += count

    def increment_processed(self, count: int = 1) -> None:
        with self.lock:
            self.processed_items += count

    def get_stats(self) -> Dict[str, int]:
        with self.lock:
            return {
                "extracted_concepts": self.extracted_concepts,
                "created_notes": self.created_notes,
                "updated_notes": self.updated_notes,
                "links_generated": self.links_generated,
                "processed_items": self.processed_items
            }


class LogEntry:
    def __init__(self, level: str, message: str):
        self.timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.level = level  # 'CREATED', 'UPDATED', 'LINKED', 'INFO', 'ERROR'
        self.message = message

    def to_string(self) -> str:
        return f"[{self.timestamp}] [{self.level}] {self.message}"


class AppLogger:
    """Thread-safe log manager that feeds into file and UI logs."""
    def __init__(self, log_file: str = "curator.log"):
        self.log_file = log_file
        self.entries: List[LogEntry] = []
        self.lock = threading.Lock()
        self.callbacks: List[Callable[[LogEntry], None]] = []

    def register_callback(self, cb: Callable[[LogEntry], None]) -> None:
        self.callbacks.append(cb)

    def log(self, level: str, message: str) -> None:
        entry = LogEntry(level, message)
        with self.lock:
            self.entries.append(entry)
            # Write to file
            try:
                with open(self.log_file, "a", encoding="utf-8") as f:
                    f.write(f"{datetime.datetime.now().isoformat()} [{level}] {message}\n")
            except Exception as e:
                print(f"Failed to write to log file: {e}")

        # Trigger UI callbacks
        for cb in self.callbacks:
            try:
                cb(entry)
            except Exception:
                pass

    def get_entries(self) -> List[LogEntry]:
        with self.lock:
            return list(self.entries)


class QueueItem:
    """Representation of an import task in the processing queue."""
    def __init__(self, item_type: str, source: str, name: str):
        self.id = str(time.time_ns())
        self.type = item_type  # 'PDF', 'TEXT', 'YOUTUBE', 'WEB', 'DOCX'
        self.source = source  # Path, URL, or raw text
        self.name = name  # Display name in UI
        self.status = "Queued"  # 'Queued', 'Processing', 'Awaiting User', 'Completed', 'Failed'
        self.progress = 0.0  # 0.0 to 1.0
        self.error_msg = ""
        self.added_at = time.time()


class QueueWorker(threading.Thread):
    def __init__(self, 
                 task_queue: queue.Queue, 
                 vault_mgr: Any, 
                 ai_client: Any, 
                 stats: AppStatistics, 
                 logger: AppLogger,
                 conflict_resolver_callback: Callable[[str, List[str]], str]):
        """
        conflict_resolver_callback: function that takes (new_concept, list_of_existing_similar_concepts)
                                   and blocks returning "merge", "separate", or "skip".
        """
        super().__init__()
        self.task_queue = task_queue
        self.vault_mgr = vault_mgr
        self.ai_client = ai_client
        self.stats = stats
        self.logger = logger
        self.conflict_resolver = conflict_resolver_callback
        self.daemon = True
        self.running = True
        
        self.current_item: Optional[QueueItem] = None
        self.active_lock = threading.Lock()

    def stop(self) -> None:
        self.running = False

    def get_current_item(self) -> Optional[QueueItem]:
        with self.active_lock:
            return self.current_item

    def run(self) -> None:
        from src.importers import ContentImporter
        
        # Create temp directory for downloading media
        temp_dir = os.path.join(os.path.expanduser("~"), ".knowledge_curator_temp")
        os.makedirs(temp_dir, exist_ok=True)

        while self.running:
            try:
                # Poll task queue
                try:
                    item: QueueItem = self.task_queue.get(timeout=1.0)
                except queue.Empty:
                    continue

                with self.active_lock:
                    self.current_item = item
                    item.status = "Processing"
                    item.progress = 0.0

                self.logger.log("INFO", f"Starting task: {item.name} ({item.type})")

                try:
                    # 1. Parse text from the input source
                    text_chunks: List[str] = []
                    
                    if item.type == 'TEXT':
                        text_chunks = [item.source]
                        item.progress = 0.2
                    elif item.type == 'WEB':
                        item.status = "Downloading article..."
                        text = ContentImporter.parse_web_article(item.source)
                        text_chunks = [text]
                        item.progress = 0.2
                    elif item.type == 'DOCX':
                        item.status = "Reading Word doc..."
                        text = ContentImporter.parse_docx(item.source)
                        text_chunks = [text]
                        item.progress = 0.2
                    elif item.type == 'YOUTUBE':
                        item.status = "Fetching YouTube transcript..."
                        try:
                            text = ContentImporter.fetch_youtube_transcript(item.source)
                            text_chunks = [text]
                            item.progress = 0.2
                        except Exception as e:
                            self.logger.log("INFO", f"Transcript not available. Attempting audio fallback: {e}")
                            item.status = "Downloading YouTube audio (fallback)..."
                            audio_file = ContentImporter.fetch_youtube_audio(item.source, temp_dir)
                            
                            item.status = "AI transcribing and curating concepts from audio..."
                            item.progress = 0.4
                            
                            # For audio, we ask Gemini directly to extract concepts from file
                            existing_concepts = self.vault_mgr.get_existing_concept_names()
                            concepts = self.ai_client.extract_concepts_from_audio(audio_file, existing_concepts)
                            
                            # Clean up temp file
                            try:
                                if os.path.exists(audio_file):
                                    os.remove(audio_file)
                            except Exception as fe:
                                print(f"Could not remove audio file: {fe}")
                                
                            self.process_extracted_concepts(concepts)
                            item.progress = 1.0
                            item.status = "Completed"
                            self.stats.increment_processed()
                            self.logger.log("INFO", f"Finished YouTube audio curation: {item.name}")
                            continue
                            
                    elif item.type == 'PDF':
                        item.status = "Reading PDF pages..."
                        # For PDF we yield chunks of pages
                        for chunk in ContentImporter.parse_pdf_in_chunks(item.source, pages_per_chunk=10):
                            text_chunks.append(chunk)
                        item.progress = 0.1
                    
                    # 2. Extract concepts from text chunks
                    total_chunks = len(text_chunks)
                    if total_chunks == 0:
                        raise ValueError("No text content could be extracted.")

                    all_concepts = []
                    for idx, chunk in enumerate(text_chunks):
                        item.status = f"Extracting concepts (Chunk {idx+1}/{total_chunks})..."
                        existing_concepts = self.vault_mgr.get_existing_concept_names()
                        concepts = self.ai_client.extract_concepts_from_text(chunk, existing_concepts)
                        all_concepts.extend(concepts)
                        item.progress = 0.2 + 0.6 * ((idx + 1) / total_chunks)

                    # 3. Process extracted concepts
                    item.status = f"Saving {len(all_concepts)} concepts..."
                    self.process_extracted_concepts(all_concepts)

                    item.progress = 1.0
                    item.status = "Completed"
                    self.stats.increment_processed()
                    self.logger.log("INFO", f"Successfully completed: {item.name}")

                except Exception as e:
                    traceback.print_exc()
                    item.status = "Failed"
                    item.error_msg = str(e)
                    self.logger.log("ERROR", f"Task '{item.name}' failed: {e}")

                finally:
                    self.task_queue.task_done()
                    with self.active_lock:
                        self.current_item = None

            except Exception as outer_e:
                print(f"Error in background worker main loop: {outer_e}")

    def process_extracted_concepts(self, concepts: List[Dict[str, Any]]) -> None:
        """Process list of raw concepts extracted from Gemini API, write or merge notes."""
        from src.config import config
        auto_merge = config.get("auto_merge_duplicates")
        note_template = config.get("note_template")
        auto_linking = config.get("auto_linking")

        self.stats.increment_concepts(len(concepts))

        for concept in concepts:
            name = concept.get("concept_name", "").strip()
            category = concept.get("category", "Misc").strip()
            
            if not name:
                continue

            # Check if note already exists
            existing_path = self.vault_mgr.find_concept(name)
            
            # If not exact match, perform similarity check for duplicate names
            action = "create"  # 'create', 'merge', 'skip'
            target_path = existing_path

            if not existing_path:
                similar = self.vault_mgr.find_similar_concepts(name)
                if similar:
                    # Duplicate conflict detected
                    if auto_merge:
                        # Auto merge into the first match
                        matched_name = similar[0]
                        target_path = self.vault_mgr.find_concept(matched_name)
                        action = "merge"
                        self.logger.log("INFO", f"Auto-merging duplicate '{name}' into existing '{matched_name}'")
                    else:
                        # Ask user (callback triggers blocking dialog in main thread)
                        self.logger.log("INFO", f"Conflict detected: '{name}' matches {similar}")
                        if self.current_item:
                            prev_status = self.current_item.status
                            self.current_item.status = "Awaiting user conflict decision..."
                        
                        choice = self.conflict_resolver(name, similar)
                        
                        if self.current_item:
                            self.current_item.status = prev_status
                        
                        if choice.startswith("merge:"):
                            matched_name = choice.split(":", 1)[1]
                            target_path = self.vault_mgr.find_concept(matched_name)
                            action = "merge"
                            self.logger.log("INFO", f"User chose to merge '{name}' into existing '{matched_name}'")
                        elif choice == "separate":
                            action = "create"
                            self.logger.log("INFO", f"User chose to keep '{name}' separate.")
                        else:
                            action = "skip"
                            self.logger.log("INFO", f"User skipped concept '{name}'.")
            else:
                action = "merge"

            if action == "skip":
                continue

            if action == "create":
                # Create markdown file content
                definition = concept.get("definition", "")
                key_points_list = concept.get("key_points", [])
                key_points = "\n".join(f"- {pt}" for pt in key_points_list)
                example = concept.get("example", "") or "No example provided."
                
                # Setup related links
                related_links = []
                if auto_linking:
                    for rc in concept.get("related_concepts", []):
                        if rc.strip():
                            related_links.append(f"[[{rc.strip()}]]")
                related = "\n".join(related_links) if related_links else "None."

                # Render template
                rendered = note_template.format(
                    concept=name,
                    definition=definition,
                    key_points=key_points,
                    example=example,
                    related=related
                )

                file_path = self.vault_mgr.write_note(name, category, rendered)
                self.stats.increment_created()
                self.stats.increment_links(len(related_links))
                self.logger.log("CREATED", f"Created concept note: {os.path.basename(file_path)} under {category}")
                
            elif action == "merge" and target_path:
                # Read existing markdown file content
                existing_content = self.vault_mgr.read_note(target_path)
                
                # Ask Gemini to merge them
                try:
                    merged_content = self.ai_client.merge_notes(existing_content, concept, note_template)
                    # Write merged content back
                    # Preserve path, but if concept category was changed we can keep it in same place or rewrite it
                    # Let's keep it in same folder to preserve links
                    with open(target_path, "w", encoding="utf-8") as f:
                        f.write(merged_content)
                        
                    # Recount links in merged content
                    # Simple regex matching [[...]]
                    links = re.findall(r'\[\[(.*?)\]\]', merged_content)
                    self.stats.increment_links(len(links))
                    
                    self.stats.increment_updated()
                    self.logger.log("UPDATED", f"Merged/Updated note: {os.path.basename(target_path)}")
                except Exception as merge_err:
                    self.logger.log("ERROR", f"Failed to merge note {os.path.basename(target_path)}: {merge_err}")
