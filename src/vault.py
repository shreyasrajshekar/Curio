import os
import re
import difflib
from typing import Dict, List, Optional, Tuple
from src.config import config

class VaultManager:
    def __init__(self, vault_path: Optional[str] = None):
        self.vault_path = vault_path or config.get("vault_path")
        # Map of lowercase_concept_name -> { "absolute_path": str, "concept_name": str }
        self.index: Dict[str, Dict[str, str]] = {}
        self.reindex()

    def set_vault_path(self, path: str) -> None:
        """Update vault path and trigger reindexing."""
        self.vault_path = path
        self.reindex()

    def reindex(self) -> None:
        """Recursively scans the vault directory for .md files to build the index."""
        self.index.clear()
        if not self.vault_path or not os.path.exists(self.vault_path):
            return

        for root, dirs, files in os.walk(self.vault_path):
            # Exclude hidden directories like .obsidian, .git, etc.
            dirs[:] = [d for d in dirs if not d.startswith('.')]

            for file in files:
                if file.endswith(".md"):
                    clean_name = file[:-3]  # Strip .md
                    abs_path = os.path.join(root, file)
                    self.index[clean_name.lower().strip()] = {
                        "absolute_path": abs_path,
                        "concept_name": clean_name
                    }

    def get_existing_concept_names(self) -> List[str]:
        """Returns list of all concept names currently in the vault."""
        return [item["concept_name"] for item in self.index.values()]

    def find_concept(self, concept_name: str) -> Optional[str]:
        """
        Check if a concept already exists.
        Returns the absolute path to the file if found, otherwise None.
        """
        key = concept_name.lower().strip()
        if key in self.index:
            return self.index[key]["absolute_path"]
        return None

    def find_similar_concepts(self, new_concept: str, threshold: float = 0.8) -> List[str]:
        """
        Finds existing concepts that are similar to the new concept.
        Utilized for duplicate detection (e.g. Attention vs Self Attention vs Transformer Attention).
        """
        new_clean = new_concept.lower().strip()
        existing_names = self.get_existing_concept_names()
        
        # 1. Check for exact substring match
        substring_matches = []
        for name in existing_names:
            name_clean = name.lower().strip()
            if name_clean != new_clean and (new_clean in name_clean or name_clean in new_clean):
                substring_matches.append(name)
        
        # 2. Fuzzy matches
        fuzzy_matches = difflib.get_close_matches(new_concept, existing_names, n=5, cutoff=threshold)
        
        # Combine and remove duplicates while preserving order
        combined = []
        for match in substring_matches + fuzzy_matches:
            if match not in combined and match.lower().strip() != new_clean:
                combined.append(match)
                
        return combined

    def write_note(self, concept_name: str, category: str, content: str) -> str:
        """
        Writes a note's content to the correct folder inside the Obsidian vault.
        Creates subdirectories if they do not exist.
        Returns the absolute path of the written file.
        """
        # Ensure clean concept name (no slashes, colons, or other invalid filename characters)
        safe_concept_name = re.sub(r'[\\/*?:"<>|]', "", concept_name).strip()
        filename = f"{safe_concept_name}.md"

        # Determine target folder path based on category (e.g. "AI/Machine Learning")
        clean_category = category.replace("\\", "/").strip("/")
        target_dir = os.path.join(self.vault_path, clean_category)
        
        os.makedirs(target_dir, exist_ok=True)
        file_path = os.path.join(target_dir, filename)

        # Write file with UTF-8
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        # Update local index
        self.index[safe_concept_name.lower().strip()] = {
            "absolute_path": file_path,
            "concept_name": safe_concept_name
        }

        return file_path

    def read_note(self, file_path: str) -> str:
        """Reads and returns the content of an existing note."""
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
