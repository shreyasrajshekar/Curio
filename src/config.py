import os
import json
from typing import Dict, Any, List

CONFIG_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".knowledge_curator_config.json"))

DEFAULT_TEMPLATE = """# {concept}

## Definition

{definition}

## Key Points

{key_points}

## Example

{example}

## Related

{related}
"""

DEFAULT_SETTINGS: Dict[str, Any] = {
    "gemini_api_key": "",
    "vault_path": os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Vault")),
    "default_folders": [
        "Programming/Python",
        "Programming/DSA",
        "Programming/Databases",
        "Programming/Operating Systems",
        "Programming/Networking",
        "AI/Machine Learning",
        "AI/Deep Learning",
        "Mathematics",
        "Physics",
        "Projects",
        "Misc"
    ],
    "note_template": DEFAULT_TEMPLATE,
    "auto_linking": True,
    "auto_merge_duplicates": True
}

class Configuration:
    def __init__(self, config_path: str = CONFIG_FILE):
        self.config_path = config_path
        self.settings = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self) -> None:
        """Loads settings from the config file, fallback to defaults."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    # Merge loaded settings with default structure to prevent missing keys
                    for key, val in loaded.items():
                        if key in self.settings:
                            self.settings[key] = val
            except Exception as e:
                print(f"Error loading configuration: {e}")
                # Fallback to defaults if parsing fails
                self.settings = DEFAULT_SETTINGS.copy()
        else:
            self.save()

    def save(self) -> None:
        """Saves current settings to the config file."""
        try:
            # Ensure parent directory exists
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving configuration: {e}")

    def get(self, key: str) -> Any:
        """Get a setting value."""
        return self.settings.get(key, DEFAULT_SETTINGS.get(key))

    def set(self, key: str, value: Any) -> None:
        """Set a setting value and save immediately."""
        if key in DEFAULT_SETTINGS:
            self.settings[key] = value
            self.save()

# Global configuration instance
config = Configuration()
