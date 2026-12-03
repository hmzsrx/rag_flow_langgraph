import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rags.rag_workflow import build_filter, delete_thread_chunks, retrieve_chunks


class TestRagFilters(unittest.TestCase):
    def test_thread_only_filter(self):
        self.assertEqual(
            build_filter("thread-1"),
            {"thread_id": "thread-1"},
        )

    def test_thread_and_source_filter(self):
        self.assertEqual(
            build_filter("thread-1", "pdf:a.pdf"),
            {
                "$and": [
                    {"thread_id": "thread-1"},
                    {"source": "pdf:a.pdf"},
                ]
            },
        )

    def test_empty_thread_rejected(self):
        with self.assertRaises(ValueError):
            build_filter("")
        with self.assertRaises(ValueError):
            build_filter("   ")

    def test_retrieve_rejects_empty_thread(self):
        with self.assertRaises(ValueError):
            retrieve_chunks("hello", "")

    def test_delete_rejects_empty_thread(self):
        with self.assertRaises(ValueError):
            delete_thread_chunks("")
        with self.assertRaises(ValueError):
            delete_thread_chunks("   ")


if __name__ == "__main__":
    unittest.main()
