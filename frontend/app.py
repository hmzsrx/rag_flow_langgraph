import sys
from datetime import datetime
from pathlib import Path

import requests
import streamlit as st

FRONTEND_DIR = Path(__file__).resolve().parent
if str(FRONTEND_DIR) not in sys.path:
    sys.path.insert(0, str(FRONTEND_DIR))

from utils import extract_url


DEFAULT_BACKEND = "http://127.0.0.1:8000"
REQUEST_TIMEOUT = 180
INGEST_TIMEOUT = 600

st.set_page_config(
    page_title="AI Job Assistant",
    page_icon="🤖",
    layout="centered",
)


def backend_error(response: requests.Response) -> RuntimeError:
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        detail = response.text

    return RuntimeError(f"Backend error ({response.status_code}): {detail}")


def base_url(backend_url: str) -> str:
    return backend_url.rstrip("/")


def ask_backend(
    backend_url: str,
    question: str,
    thread_id: str,
    source: str | None,
) -> dict:
    payload = {
        "question": question,
        "thread_id": thread_id,
        "source": source or None,
    }

    response = requests.post(
        f"{base_url(backend_url)}/query-rag",
        json=payload,
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()


def upload_pdf(backend_url: str, uploaded_file, thread_id: str) -> dict:
    response = requests.post(
        f"{base_url(backend_url)}/upload-pdf",
        files={
            "file": (
                uploaded_file.name,
                uploaded_file.getvalue(),
                "application/pdf",
            )
        },
        data={"thread_id": thread_id},
        timeout=INGEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()


def scrape_url(backend_url: str, url: str, thread_id: str) -> dict:
    response = requests.post(
        f"{base_url(backend_url)}/scrape-url",
        json={"url": url, "thread_id": thread_id},
        timeout=INGEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()


def fetch_threads(backend_url: str) -> list[dict]:
    response = requests.get(
        f"{base_url(backend_url)}/threads",
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()


def create_thread(backend_url: str) -> str:
    response = requests.post(
        f"{base_url(backend_url)}/threads",
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()["thread_id"]


def fetch_thread_history(backend_url: str, thread_id: str) -> list[dict]:
    response = requests.get(
        f"{base_url(backend_url)}/threads/{thread_id}/messages",
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json().get("messages", [])


def delete_thread(backend_url: str, thread_id: str) -> dict:
    response = requests.delete(
        f"{base_url(backend_url)}/threads/{thread_id}",
        timeout=REQUEST_TIMEOUT,
    )

    if response.status_code != 200:
        raise backend_error(response)

    return response.json()


def format_time(value: str) -> str:
    try:
        return datetime.fromisoformat(value).strftime("%d %b, %H:%M")
    except (TypeError, ValueError):
        return ""


def render_jobs(jobs: list[dict]) -> None:
    if not jobs:
        return

    st.markdown("**Job listings**")

    for job in jobs:
        title = job.get("title") or "Untitled role"
        url = job.get("url")
        description = job.get("description")
        published = job.get("published_date")

        if url:
            st.markdown(f"- [{title}]({url})")
        else:
            st.markdown(f"- {title}")

        if description:
            st.caption(description)
        if published:
            st.caption(f"Published: {published}")


st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending", None)
st.session_state.setdefault("auto_source", None)
st.session_state.setdefault("thread_id", None)
st.session_state.setdefault("history_loaded", False)
st.session_state.setdefault("thread_error", None)
st.session_state.setdefault("pending_delete", None)


def current_thread_id() -> str | None:
    return st.session_state.get("thread_id")


def set_thread(thread_id: str, messages: list[dict] | None = None) -> None:
    st.session_state.thread_id = thread_id
    st.query_params["thread_id"] = thread_id
    st.session_state.messages = messages if messages is not None else []
    st.session_state.pending = None
    st.session_state.auto_source = None
    st.session_state.history_loaded = True
    st.session_state.thread_error = None
    st.session_state.pending_delete = None


def bootstrap_thread(backend_url: str) -> str | None:
    thread_id = current_thread_id() or st.query_params.get("thread_id")

    if thread_id:
        st.session_state.thread_id = thread_id
        st.query_params["thread_id"] = thread_id

        if not st.session_state.history_loaded:
            try:
                st.session_state.messages = fetch_thread_history(
                    backend_url,
                    thread_id,
                )
            except Exception as exc:
                st.session_state.thread_error = str(exc)
            st.session_state.history_loaded = True

        return thread_id

    try:
        thread_id = create_thread(backend_url)
    except Exception as exc:
        st.session_state.thread_error = str(exc)
        return None

    set_thread(thread_id, [])
    return thread_id


with st.sidebar:
    st.header("Settings")

    backend_url = st.text_input(
        "Backend URL",
        value=DEFAULT_BACKEND,
    )


thread_id = bootstrap_thread(backend_url)


with st.sidebar:
    st.subheader("Chats")

    if st.button(
        "+ New chat",
        use_container_width=True,
        disabled=thread_id is None,
    ):
        try:
            new_thread_id = create_thread(backend_url)
        except Exception as exc:
            st.error(f"New chat failed: {exc}")
        else:
            set_thread(new_thread_id, [])
            st.rerun()

    try:
        threads = fetch_threads(backend_url)
    except Exception as exc:
        threads = []
        st.warning(f"Threads load nahi ho sake: {exc}")

    for info in threads:
        label = f"{info['title'][:26]} · {info['thread_id'][:8]}"
        if info["thread_id"] == current_thread_id():
            label = "• " + label

        open_col, delete_col = st.columns([5, 1])

        with open_col:
            if st.button(
                label,
                key=f"open-{info['thread_id']}",
                use_container_width=True,
            ):
                try:
                    history = fetch_thread_history(backend_url, info["thread_id"])
                except Exception as exc:
                    st.error(f"Thread open nahi ho saka: {exc}")
                else:
                    set_thread(info["thread_id"], history)
                    st.rerun()

        with delete_col:
            if st.button(
                "Del",
                key=f"delete-{info['thread_id']}",
                use_container_width=True,
            ):
                st.session_state.pending_delete = info["thread_id"]
                st.rerun()

        if st.session_state.pending_delete == info["thread_id"]:
            st.warning(f"Delete this chat? {info['thread_id'][:8]}")
            confirm_col, cancel_col = st.columns(2)

            with confirm_col:
                if st.button(
                    "Yes, delete",
                    key=f"confirm-{info['thread_id']}",
                    use_container_width=True,
                ):
                    try:
                        delete_thread(backend_url, info["thread_id"])
                    except Exception as exc:
                        st.error(f"Delete failed: {exc}")
                    else:
                        if info["thread_id"] == current_thread_id():
                            st.session_state.thread_id = None
                            st.session_state.messages = []
                            st.session_state.pending = None
                            st.session_state.auto_source = None
                            st.session_state.history_loaded = False
                            if "thread_id" in st.query_params:
                                del st.query_params["thread_id"]
                        st.session_state.pending_delete = None
                        st.rerun()

            with cancel_col:
                if st.button(
                    "Cancel",
                    key=f"cancel-{info['thread_id']}",
                    use_container_width=True,
                ):
                    st.session_state.pending_delete = None
                    st.rerun()

    if current_thread_id():
        st.caption(f"Thread: {current_thread_id()}")
        if threads:
            updated = next(
                (item["updated_at"] for item in threads if item["thread_id"] == current_thread_id()),
                None,
            )
            if updated:
                st.caption(f"Updated: {format_time(updated)}")

    st.divider()
    st.subheader("Add content")

    url_input = st.text_input(
        "Webpage URL",
        placeholder="https://example.com/job",
    )

    if st.button(
        "Ingest URL",
        use_container_width=True,
        disabled=thread_id is None or not url_input.strip(),
    ):
        try:
            with st.spinner("Scraping, chunking and embedding webpage..."):
                result = scrape_url(backend_url, url_input.strip(), thread_id)
        except Exception as exc:
            st.error(f"URL ingest failed: {exc}")
        else:
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": (
                        f"Indexed {result.get('chunks_stored', 0)} chunk(s) "
                        f"from {result.get('url')} "
                        f"({result.get('characters_extracted', 0)} characters)."
                    ),
                }
            )
            st.rerun()

    st.divider()

    source_filter = st.text_input(
        "Source filter (optional)",
        placeholder="https://example.com or pdf:resume.pdf",
        help="Only retrieve chunks from this exact source within the current thread.",
    )

    st.caption(
        "Start the backend with:\n\n"
        "`uvicorn main:app --reload`"
    )


st.title("AI Job Assistant")
st.caption(
    "Paste a URL or attach a PDF with the + button, then ask questions. "
    "Every chat (thread) keeps its own documents and history."
)

if st.session_state.thread_error:
    st.warning(f"Thread setup issue: {st.session_state.thread_error}")


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

        if message.get("attachments"):
            st.caption("Attached: " + ", ".join(message["attachments"]))

        render_jobs(message.get("jobs") or [])

        if message.get("context"):
            with st.expander("Retrieved context"):
                for index, chunk in enumerate(message["context"], start=1):
                    st.markdown(f"**Chunk {index}**")
                    st.write(chunk)


chat_input = st.chat_input(
    "Paste a URL, attach a PDF, or ask a question...",
    accept_file="multiple",
    file_type=["pdf"],
    disabled=thread_id is None,
)

if chat_input:
    text = (
        chat_input.text.strip()
        if hasattr(chat_input, "text")
        else str(chat_input).strip()
    )
    files = list(chat_input.files) if hasattr(chat_input, "files") else []

    if files:
        uploaded_results: list[dict] = []
        failures: list[str] = []

        with st.spinner(
            "Uploading, chunking and embedding PDF (large PDFs can take a few minutes)..."
        ):
            for uploaded_file in files:
                try:
                    result = upload_pdf(backend_url, uploaded_file, thread_id)
                    uploaded_results.append(result)
                except requests.ConnectionError:
                    failures.append(
                        f"{uploaded_file.name}: backend se connect nahi ho saka."
                    )
                except requests.Timeout:
                    failures.append(
                        f"{uploaded_file.name}: upload time out ho gaya."
                    )
                except Exception as exc:
                    failures.append(f"{uploaded_file.name}: {exc}")

        st.session_state.messages.append(
            {
                "role": "user",
                "content": text or "Uploaded document(s).",
                "attachments": [
                    uploaded_file.name for uploaded_file in files
                ],
            }
        )

        if uploaded_results:
            summary = "\n".join(
                f"- {result.get('filename')} "
                f"({result.get('chunks_stored', 0)} chunks, "
                f"{result.get('characters_extracted', 0)} characters)"
                for result in uploaded_results
            )
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": f"Indexed in this chat:\n\n{summary}",
                }
            )

        if failures:
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "Upload issues:\n\n"
                    + "\n".join(f"- {failure}" for failure in failures),
                }
            )

        if text:
            if len(uploaded_results) == 1 and not source_filter.strip():
                st.session_state.auto_source = uploaded_results[0].get("source")
            st.session_state.pending = text

        st.rerun()

    if text:
        url, question = extract_url(text)

        if url:
            st.session_state.messages.append(
                {"role": "user", "content": text}
            )

            try:
                with st.spinner("Scraping, chunking and embedding URL..."):
                    result = scrape_url(backend_url, url, thread_id)
            except Exception as exc:
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": f"URL ingest failed: {exc}",
                    }
                )
            else:
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            f"Indexed {result.get('chunks_stored', 0)} chunk(s) "
                            f"from {result.get('url')} "
                            f"({result.get('characters_extracted', 0)} characters)."
                        ),
                    }
                )
                if question:
                    st.session_state.pending = question

            st.rerun()

        st.session_state.messages.append({"role": "user", "content": text})
        st.session_state.pending = text
        st.rerun()


if st.session_state.pending:
    question = st.session_state.pending
    query_source = (
        source_filter.strip() or st.session_state.auto_source or None
    )

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                result = ask_backend(
                    backend_url=backend_url,
                    question=question,
                    thread_id=thread_id,
                    source=query_source,
                )

                answer = result.get("answer", "No answer returned.")
                context = result.get("context", [])
                jobs = result.get("jobs", [])

                st.markdown(answer)
                render_jobs(jobs)

                if context:
                    with st.expander("Retrieved context"):
                        for index, chunk in enumerate(context, start=1):
                            st.markdown(f"**Chunk {index}**")
                            st.write(chunk)

                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": answer,
                        "context": context,
                        "jobs": jobs,
                    }
                )

            except requests.ConnectionError:
                error = (
                    "Backend se connect nahi ho saka. "
                    "Check karo ke FastAPI chal raha hai."
                )
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error}
                )

            except requests.Timeout:
                error = "Backend ne time out kar diya. Dobara koshish karo."
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error}
                )

            except RuntimeError as exc:
                st.error(str(exc))
                st.session_state.messages.append(
                    {"role": "assistant", "content": str(exc)}
                )

            except Exception as exc:
                error = f"Unexpected error: {exc}"
                st.error(error)
                st.session_state.messages.append(
                    {"role": "assistant", "content": error}
                )

    st.session_state.pending = None
    st.session_state.auto_source = None
