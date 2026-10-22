import unittest
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rags.rag_workflow import split_text


class TestSplitText(unittest.TestCase):
    def test_basic(self):
        text = "a " * 1200
        chunks = split_text(text)
        self.assertGreater(len(chunks), 0)
        self.assertTrue(all(1 <= len(c) <= 1000 for c in chunks))

    def test_no_spaces(self):
        text = "a" * 10000
        chunks = split_text(text)
        self.assertGreater(len(chunks), 0)
        # no word boundaries → each chunk is at most chunk_size chars of 'a'
        self.assertTrue(all(all(c == "a" for c in chunk) for chunk in chunks))

    def test_space_near_start_no_hang(self):
        # Reproduces the bug from rag_workflow.py (infinite loop when last space
        # falls within chunk_overlap of start).
        text = "a " + "b" * 1200
        start = time.monotonic()
        chunks = split_text(text)
        elapsed = time.monotonic() - start
        self.assertLess(elapsed, 1.0, "split_text hung on space-near-start")
        self.assertGreater(len(chunks), 0)

    def test_empty(self):
        self.assertEqual(split_text(""), [])
        self.assertEqual(split_text("   "), [])

    def test_small_chunk_size(self):
        text = "x " * 500
        chunks = split_text(text, chunk_size=50, chunk_overlap=10)
        self.assertGreater(len(chunks), 0)
        self.assertTrue(all(1 <= len(c) <= 50 for c in chunks))

    def test_invalid_args(self):
        with self.assertRaises(ValueError):
            split_text("a", chunk_size=0)
        with self.assertRaises(ValueError):
            split_text("a", chunk_size=10, chunk_overlap=10)
        with self.assertRaises(ValueError):
            split_text("a", chunk_size=10, chunk_overlap=-1)

    def test_progress_monotonic(self):
        # start position must advance each iteration; otherwise infinite loop.
        text = "a " + "b" * 5000
        chunks = split_text(text)
        self.assertGreater(len(chunks), 0)


if __name__ == "__main__":
    unittest.main()
