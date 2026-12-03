import tempfile
import unittest
from pathlib import Path

from app.infrastructure.thread_repository import ThreadRepository


class TestThreadRepository(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "state.sqlite"
        self.repo = ThreadRepository(self.db_path)
        self.repo.initialize()

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_and_list(self):
        thread = self.repo.create()
        self.assertTrue(thread.thread_id)
        self.assertEqual(thread.title, "New chat")

        threads = self.repo.list_threads()
        self.assertEqual(len(threads), 1)
        self.assertEqual(threads[0].thread_id, thread.thread_id)

    def test_ensure_is_idempotent(self):
        self.repo.ensure("thread-1")
        self.repo.ensure("thread-1")
        self.assertEqual(len(self.repo.list_threads()), 1)

    def test_touch_sets_title_only_once(self):
        thread = self.repo.create()
        thread_id = thread.thread_id

        self.repo.touch(thread_id, title="resume.pdf")
        self.assertEqual(self.repo.get(thread_id).title, "resume.pdf")

        self.repo.touch(thread_id, title="second question")
        self.assertEqual(self.repo.get(thread_id).title, "resume.pdf")

    def test_sources_deduplicated(self):
        thread = self.repo.create()
        thread_id = thread.thread_id

        self.repo.add_source(thread_id, "pdf:a.pdf")
        self.repo.add_source(thread_id, "pdf:a.pdf")
        self.repo.add_source(thread_id, "https://example.com")

        self.assertEqual(
            self.repo.list_sources(thread_id),
            ["pdf:a.pdf", "https://example.com"],
        )

    def test_get_missing_thread(self):
        self.assertIsNone(self.repo.get("missing"))

    def test_delete_thread(self):
        thread = self.repo.create()
        thread_id = thread.thread_id
        self.repo.add_source(thread_id, "pdf:a.pdf")

        self.assertTrue(self.repo.delete(thread_id))
        self.assertIsNone(self.repo.get(thread_id))
        self.assertEqual(self.repo.list_sources(thread_id), [])
        self.assertFalse(self.repo.delete(thread_id))


if __name__ == "__main__":
    unittest.main()
