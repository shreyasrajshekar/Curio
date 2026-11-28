"""
Unit tests for the Knowledge Curator application.
"""
import os
import sys
import unittest
import tempfile
import shutil

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import Configuration, DEFAULT_TEMPLATE
from src.vault import VaultManager


# ─────────────────────────────────────────
# Configuration Tests
# ─────────────────────────────────────────
class TestConfiguration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg_path = os.path.join(self.tmp, "test_config.json")
        self.cfg = Configuration(config_path=self.cfg_path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_default_values(self):
        self.assertEqual(self.cfg.get("auto_linking"), True)
        self.assertEqual(self.cfg.get("auto_merge_duplicates"), True)

    def test_set_and_persist(self):
        self.cfg.set("auto_linking", False)
        cfg2 = Configuration(config_path=self.cfg_path)
        self.assertEqual(cfg2.get("auto_linking"), False)

    def test_api_key_default_empty(self):
        self.assertEqual(self.cfg.get("gemini_api_key"), "")

    def test_template_present(self):
        tpl = self.cfg.get("note_template")
        self.assertIn("{concept}", tpl)
        self.assertIn("{definition}", tpl)
        self.assertIn("{key_points}", tpl)
        self.assertIn("{related}", tpl)


# ─────────────────────────────────────────
# Vault Manager Tests
# ─────────────────────────────────────────
class TestVaultManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.vault = VaultManager(vault_path=self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_empty_vault_has_no_concepts(self):
        self.assertEqual(len(self.vault.get_existing_concept_names()), 0)

    def test_write_and_find_note(self):
        content = "# Gradient Descent\n\n## Definition\n\nAn optimization algorithm."
        path = self.vault.write_note("Gradient Descent", "AI/Machine Learning", content)
        self.assertTrue(os.path.exists(path))
        found = self.vault.find_concept("Gradient Descent")
        self.assertIsNotNone(found)
        self.assertEqual(os.path.basename(found), "Gradient Descent.md")

    def test_find_concept_case_insensitive(self):
        self.vault.write_note("Learning Rate", "AI/Machine Learning", "# Learning Rate")
        found = self.vault.find_concept("learning rate")
        self.assertIsNotNone(found)

    def test_find_similar_concepts(self):
        self.vault.write_note("Self Attention", "AI/Deep Learning", "# Self Attention")
        self.vault.write_note("Attention", "AI/Deep Learning", "# Attention")
        similar = self.vault.find_similar_concepts("Self Attention Mechanism")
        # Should find "Self Attention" (substring) or "Attention"
        self.assertGreater(len(similar), 0)

    def test_write_note_creates_subdirectory(self):
        self.vault.write_note("Gradient Descent", "AI/Machine Learning/Optimizers", "# Gradient Descent")
        expected_dir = os.path.join(self.tmp, "AI", "Machine Learning", "Optimizers")
        self.assertTrue(os.path.exists(expected_dir))

    def test_read_note(self):
        content = "# Backpropagation\n\n## Definition\n\nAn algorithm."
        path = self.vault.write_note("Backpropagation", "AI", content)
        read_back = self.vault.read_note(path)
        self.assertEqual(read_back.strip(), content.strip())

    def test_no_duplicate_on_reindex(self):
        self.vault.write_note("Concept A", "Misc", "# Concept A")
        self.vault.write_note("Concept B", "Misc", "# Concept B")
        self.vault.reindex()
        names = self.vault.get_existing_concept_names()
        self.assertEqual(len(names), len(set(n.lower() for n in names)))

    def test_sanitizes_invalid_filename_characters(self):
        # Concept names with colons or slashes should be sanitized
        path = self.vault.write_note("C++: Pointers & Memory", "Programming", "# C++ Pointers")
        self.assertFalse(":" in os.path.basename(path))

    def test_template_rendering(self):
        template = DEFAULT_TEMPLATE
        rendered = template.format(
            concept="Loss Function",
            definition="A function measuring prediction error.",
            key_points="- Measures error\n- Used in training",
            example="MSE = mean((y_pred - y_true)^2)",
            related="[[Gradient Descent]]\n[[Backpropagation]]"
        )
        self.assertIn("# Loss Function", rendered)
        self.assertIn("## Definition", rendered)
        self.assertIn("## Key Points", rendered)
        self.assertIn("## Related", rendered)
        self.assertIn("[[Gradient Descent]]", rendered)


# ─────────────────────────────────────────
# Importer Tests (no network calls)
# ─────────────────────────────────────────
class TestYouTubeVideoIdExtraction(unittest.TestCase):
    def test_standard_url(self):
        from src.importers import ContentImporter
        vid = ContentImporter.extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        self.assertEqual(vid, "dQw4w9WgXcQ")

    def test_short_url(self):
        from src.importers import ContentImporter
        vid = ContentImporter.extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ")
        self.assertEqual(vid, "dQw4w9WgXcQ")

    def test_invalid_url(self):
        from src.importers import ContentImporter
        vid = ContentImporter.extract_youtube_video_id("https://google.com")
        self.assertIsNone(vid)




class TestGeminiRetry(unittest.TestCase):
    """Transient API errors (503/429) are retried; permanent ones are not."""

    def _client(self, side_effects):
        from unittest import mock
        from src.ai import GeminiClient
        c = GeminiClient(api_key="test")
        c._client = mock.Mock()
        c._client.models.generate_content.side_effect = side_effects
        return c

    def _err(self, code):
        from google.genai.errors import APIError
        return APIError(code, {"error": {"code": code, "message": "x", "status": "X"}})

    def test_retries_503_then_succeeds(self):
        from unittest import mock
        c = self._client([self._err(503), self._err(503), "ok"])
        with mock.patch("src.ai.time.sleep") as sleep:
            self.assertEqual(c._generate(model="m", contents="c"), "ok")
        self.assertEqual(sleep.call_count, 2)

    def test_does_not_retry_400(self):
        from unittest import mock
        from google.genai.errors import APIError
        c = self._client([self._err(400)])
        with mock.patch("src.ai.time.sleep") as sleep:
            with self.assertRaises(APIError):
                c._generate(model="m", contents="c")
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
