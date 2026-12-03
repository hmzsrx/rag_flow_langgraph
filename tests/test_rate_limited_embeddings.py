import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from langchain_core.embeddings import Embeddings

from rags.embeddings import RateLimitedEmbeddings


class FakeEmbeddings(Embeddings):
    def __init__(self, failures: int = 0):
        self.calls: list[list[str]] = []
        self.query_calls: list[str] = []
        self.failures = failures

    def embed_documents(self, texts):
        if self.failures:
            self.failures -= 1
            raise RuntimeError(
                "429 RESOURCE_EXHAUSTED. Please retry in 1.0s."
            )
        self.calls.append(list(texts))
        return [[float(len(text))] for text in texts]

    def embed_query(self, text):
        self.query_calls.append(text)
        return [float(len(text))]


class TestRateLimitedEmbeddings(unittest.TestCase):
    def test_documents_are_batched_and_order_preserved(self):
        base = FakeEmbeddings()
        embeddings = RateLimitedEmbeddings(
            base,
            max_texts_per_minute=1000,
            batch_size=4,
        )

        texts = [f"text-{i}" for i in range(10)]
        vectors = embeddings.embed_documents(texts)

        self.assertEqual([len(call) for call in base.calls], [4, 4, 2])
        self.assertEqual([call[0] for call in base.calls], ["text-0", "text-4", "text-8"])
        self.assertEqual(vectors, [[float(len(text))] for text in texts])

    def test_rate_limit_error_is_retried(self):
        base = FakeEmbeddings(failures=1)
        embeddings = RateLimitedEmbeddings(
            base,
            max_texts_per_minute=1000,
            batch_size=10,
        )

        with patch("rags.embeddings.time.sleep") as sleep:
            vectors = embeddings.embed_documents(["hello"])

        self.assertEqual(vectors, [[5.0]])
        sleep.assert_called_once()
        self.assertAlmostEqual(sleep.call_args.args[0], 2.0)

    def test_non_rate_limit_error_is_not_retried(self):
        class BrokenEmbeddings(FakeEmbeddings):
            def embed_documents(self, texts):
                self.calls.append(list(texts))
                raise RuntimeError("invalid api key")

        embeddings = RateLimitedEmbeddings(
            BrokenEmbeddings(),
            max_texts_per_minute=1000,
        )

        with patch("rags.embeddings.time.sleep") as sleep:
            with self.assertRaises(RuntimeError):
                embeddings.embed_documents(["hello"])

        sleep.assert_not_called()

    def test_embed_query_delegates(self):
        base = FakeEmbeddings()
        embeddings = RateLimitedEmbeddings(base, max_texts_per_minute=1000)

        self.assertEqual(embeddings.embed_query("query"), [5.0])
        self.assertEqual(base.query_calls, ["query"])


if __name__ == "__main__":
    unittest.main()
