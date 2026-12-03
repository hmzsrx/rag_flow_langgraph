import unittest

from app.config import Settings
from app.rag.vector_store import ChromaVectorStore, build_filter


class TestRagFilters(unittest.TestCase):
    def setUp(self):
        self.store = ChromaVectorStore(Settings(_env_file=None))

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
            self.store.retrieve("hello", "")

    def test_delete_rejects_empty_thread(self):
        with self.assertRaises(ValueError):
            self.store.delete_thread("")
        with self.assertRaises(ValueError):
            self.store.delete_thread("   ")

    def test_ingest_rejects_empty_text(self):
        with self.assertRaises(ValueError):
            self.store.ingest_text("", "pdf:a.pdf", "thread-1")


if __name__ == "__main__":
    unittest.main()
