import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "frontend"))
from utils import extract_url


class TestExtractUrl(unittest.TestCase):
    def test_only_url(self):
        self.assertEqual(
            extract_url("https://example.com"),
            ("https://example.com", ""),
        )

    def test_url_then_question(self):
        self.assertEqual(
            extract_url("https://example.com who is this?"),
            ("https://example.com", "who is this?"),
        )

    def test_url_in_sentence(self):
        self.assertEqual(
            extract_url("tell me about https://example.com please"),
            ("https://example.com", "tell me about please"),
        )

    def test_trailing_punctuation_removed(self):
        self.assertEqual(
            extract_url("see https://example.com."),
            ("https://example.com", "see"),
        )

    def test_no_url(self):
        self.assertEqual(
            extract_url("just a question"),
            (None, "just a question"),
        )

    def test_empty(self):
        self.assertEqual(extract_url(""), (None, ""))
        self.assertEqual(extract_url("   "), (None, ""))


if __name__ == "__main__":
    unittest.main()
