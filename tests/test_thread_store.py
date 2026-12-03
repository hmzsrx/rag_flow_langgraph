import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import thread_store


class TestThreadStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_list(self):
        thread = thread_store.create_thread(db_path=self.db_path)
        self.assertTrue(thread["thread_id"])
        self.assertEqual(thread["title"], "New chat")

        threads = thread_store.list_threads(db_path=self.db_path)
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0]["thread_id"], thread["thread_id"])

    def test_ensure_thread_is_idempotent(self):
        thread_store.ensure_thread("thread-1", db_path=self.db_path)
        thread_store.ensure_thread("thread-1", db_path=self.db_path)
        self.assertEqual(
            len(thread_store.list_threads(db_path=self.db_path)),
            1,
        )

    def test_touch_sets_title_only_once(self):
        thread = thread_store.create_thread(db_path=self.db_path)
        thread_id = thread["thread_id"]

        thread_store.touch_thread(
            thread_id,
            title="resume.pdf",
            db_path=self.db_path,
        )
        self.assertEqual(
            thread_store.get_thread(thread_id, db_path=self.db_path)["title"],
            "resume.pdf",
        )

        thread_store.touch_thread(
            thread_id,
            title="second question",
            db_path=self.db_path,
        )
        self.assertEqual(
            thread_store.get_thread(thread_id, db_path=self.db_path)["title"],
            "resume.pdf",
        )

    def test_sources_deduplicated(self):
        thread = thread_store.create_thread(db_path=self.db_path)
        thread_id = thread["thread_id"]

        thread_store.add_source(thread_id, "pdf:a.pdf", db_path=self.db_path)
        thread_store.add_source(thread_id, "pdf:a.pdf", db_path=self.db_path)
        thread_store.add_source(
            thread_id,
            "https://example.com",
            db_path=self.db_path,
        )

        self.assertEqual(
            thread_store.list_sources(thread_id, db_path=self.db_path),
            ["pdf:a.pdf", "https://example.com"],
        )

    def test_get_missing_thread(self):
        self.assertIsNone(
            thread_store.get_thread("missing", db_path=self.db_path)
        )

    def test_delete_thread(self):
        thread = thread_store.create_thread(db_path=self.db_path)
        thread_id = thread["thread_id"]
        thread_store.add_source(thread_id, "pdf:a.pdf", db_path=self.db_path)

        self.assertTrue(
            thread_store.delete_thread(thread_id, db_path=self.db_path)
        )
        self.assertIsNone(
            thread_store.get_thread(thread_id, db_path=self.db_path)
        )
        self.assertEqual(
            thread_store.list_sources(thread_id, db_path=self.db_path),
            [],
        )
        self.assertFalse(
            thread_store.delete_thread(thread_id, db_path=self.db_path)
        )


if __name__ == "__main__":
    unittest.main()
