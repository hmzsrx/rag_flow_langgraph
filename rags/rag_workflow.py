from functools import lru_cache

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.vectorstores import VectorStoreRetriever
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rags.embeddings import RateLimitedEmbeddings

load_dotenv()


@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    return Chroma(
        collection_name="website_rag",
        embedding_function=RateLimitedEmbeddings(
            GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")
        ),
        persist_directory="./chroma_db",
        collection_metadata={"hnsw:space": "cosine"},
    )


@lru_cache(maxsize=1)
def get_retriever() -> VectorStoreRetriever:
    return get_vectorstore().as_retriever(
        search_type="similarity",
        search_kwargs={"k": 3},
    )


@lru_cache(maxsize=8)
def get_splitter(
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> RecursiveCharacterTextSplitter:
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def split_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 150,
) -> list[str]:
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    if not 0 <= chunk_overlap < chunk_size:
        raise ValueError("Invalid chunk_overlap.")

    chunks = get_splitter(chunk_size, chunk_overlap).split_text(text)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def ingest_text(text: str, source: str, thread_id: str) -> int:
    if not text or not text.strip():
        raise ValueError("No text to ingest.")
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    chunks = split_text(text)
    if not chunks:
        return 0

    vs = get_vectorstore()
    vs.delete(where=build_filter(thread_id, source))

    ids = [f"{thread_id}_{source}_chunks_{i}" for i in range(len(chunks))]
    metadatas = [
        {"source": source, "thread_id": thread_id, "chunk_index": i}
        for i in range(len(chunks))
    ]
    vs.add_texts(chunks, metadatas=metadatas, ids=ids)
    return len(chunks)


def build_filter(thread_id: str, source: str | None = None) -> dict:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")
    if source:
        return {"$and": [{"thread_id": thread_id}, {"source": source}]}
    return {"thread_id": thread_id}


def retrieve_chunks(
    question: str,
    thread_id: str,
    top_k: int = 3,
    source: str | None = None,
) -> list[str]:
    if not question.strip():
        raise ValueError("Question cannot be empty.")
    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    docs = get_retriever().invoke(
        question,
        k=top_k,
        filter=build_filter(thread_id, source),
    )
    return [d.page_content for d in docs]


def delete_thread_chunks(thread_id: str) -> None:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    get_vectorstore().delete(where={"thread_id": thread_id})
