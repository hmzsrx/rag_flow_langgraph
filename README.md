# AI Job Assistant

Repo: https://github.com/hmzsrx/rag_flow_langgraph

A small, readable RAG + agent app for job hunting. Upload your resume as a PDF or paste a job-page URL, then ask questions in plain language. When the question is about jobs — or your documents have no answer — the assistant searches the live web, reads the listings, and answers with the job title, the link and a short description.

## About this project

You add your documents once per chat, then ask as many questions as you like. Each chat (a "thread") keeps its own documents, its own vector-store chunks and its own conversation history, so two searches never mix.

### What it's for

- Job seekers who want to compare their resume against a job description and also see live openings.
- Learners who want to see a LangGraph RAG flow, a tool-using agent, checkpoints and a vector store in one small codebase.
- Developers or recruiters who want a clickable demo of retrieval + tool calling — not a black box.

### What it can do today

| Capability | Example ask |
| --- | --- |
| Read a PDF (resume, job description, notes) | Attach `resume.pdf`, then ask "What are my strongest skills?" |
| Read a webpage | Paste a job-listing URL; it is scraped and indexed into the current chat |
| Answer from your documents | "Which of my projects used Python?" |
| Search live job openings | "Find AI Engineer jobs in Dubai" |
| List results with links | Matches appear under the answer as title + link + description |
| Keep chats separate | Every chat has its own documents, history and memory |
| Restrict to one source | Use the "Source filter" box to answer only from `pdf:resume.pdf` or a specific URL |
| Remember the conversation | Follow-up questions keep earlier turns through SQLite checkpoints |

All three API keys below are required — there is no offline demo mode.

## How it works (simple flow)

Two things happen in the app: adding content, and asking a question.

**Adding content (PDF or URL):**

```mermaid
flowchart LR
    P["PDF upload"] --> T1["Extract text<br/>PyMuPDF"]
    U["Webpage URL"] --> T2["Extract text<br/>trafilatura"]
    T1 --> C["Split into ~1000-character chunks"]
    T2 --> C
    C --> E["Embed with Gemini<br/>(rate-limited: 90 texts/min)"]
    E --> V[("Chroma vector store<br/>tagged with thread_id + source")]
```

**Asking a question:**

```mermaid
flowchart TD
    Q["Your question"] --> R["Retrieve top 3 chunks<br/>from this chat's documents"]
    R --> D{"Job-related question,<br/>or no document match?"}
    D -- "No" --> G["Write the answer from documents<br/>Groq gpt-oss-120b"]
    D -- "Yes" --> S["Job search agent<br/>LangChain + Groq"]
    S --> X["search_jobs tool → Exa<br/>live listings as JSON"]
    X --> G
    G --> O["Answer + job listings + retrieved chunks"]
    O --> M[("Saved to the chat<br/>SQLite checkpoint")]
```

### Step-by-step inside one request

1. You ask a question in a chat (thread).
2. The graph retrieves the 3 closest chunks from that chat's documents in Chroma. If you set a source filter, it only looks at that one PDF or URL.
3. A router decides the next step: job keywords (`job`, `hiring`, `salary`, `remote`, ...) or no matching chunks go to job search; everything else goes straight to the answer.
4. The job-search branch runs a small LangChain agent. The agent calls `search_jobs`, Exa returns live listings, and the tool hands them back as JSON.
5. The generate node writes the final answer with Groq, using the document chunks, the search results and the previous turns of the chat.
6. The answer, the retrieved chunks and the job listings are saved into the thread, so follow-up questions still have the context.

## Tools available

| Tool | Where | What it does for you |
| --- | --- | --- |
| `search_jobs` | `tools/job_sreach.py` | Searches the live web (Exa) by job title and location; returns up to 10 listings with title, URL, description and publish date |
| `retrieve_chunks` | `rags/rag_workflow.py` | Returns the 3 chunks most similar to your question, limited to the current chat and optionally one source |
| `extract_text_from_pdf` | `app/pdf_loder.py` | Reads text page by page from an uploaded PDF |
| `extract_text_from_url` | `app/web_scrap.py` | Downloads a page and pulls out the readable article text |
| Answer writer | `graph/rag_graph.py` | Groq `openai/gpt-oss-120b` writes the final answer from context + search results |

The job agent defaults to location **Pakistan** when you do not mention one, and it is instructed never to invent listings.

## Try it

There is no hosted demo — the app uses your own free API keys.

Get the keys:

- **Groq** — https://console.groq.com/keys (answer writing + job agent)
- **Google AI Studio** — https://aistudio.google.com/apikey (Gemini embeddings)
- **Exa** — https://dashboard.exa.ai (live job search)

On your PC (PowerShell):

```powershell
git clone https://github.com/hmzsrx/rag_flow_langgraph.git
cd rag_flow_langgraph
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

On macOS/Linux, activate with `source .venv/bin/activate` and use `cp .env.example .env` instead.

Fill in `.env`:

```env
GOOGLE_API_KEY=...
GROQ_API_KEY=...
EXA_API_KEY=...
```

Start the backend (terminal 1):

```powershell
uvicorn main:app --reload
```

Start the chat UI (terminal 2):

```powershell
streamlit run frontend/app.py
```

Open http://localhost:8501 — the sidebar points at `http://127.0.0.1:8000` by default.

### First five minutes

1. Click **+ New chat** in the sidebar.
2. Attach your resume PDF with the **+** button in the message box and wait for "Indexed ... chunks".
3. Ask: *"Summarise my experience in three lines."*
4. Ask a job question: *"Find remote Python jobs"* — the router switches to the job-search branch and shows listings under the answer.
5. Paste a job URL in the chat box, then ask: *"How well does my resume fit this job?"*

Notes: PDFs are limited to 10 MB and must contain real text (scanned images will not work). The backend terminal prints the answer token by token while it is generated.

### API quick reference

| Method | Endpoint | What it does |
| --- | --- | --- |
| `POST` | `/threads` | Create a chat |
| `GET` | `/threads` | List chats, most recently updated first |
| `GET` | `/threads/{thread_id}/messages` | Load a chat's history |
| `DELETE` | `/threads/{thread_id}` | Delete a chat, its chunks and its checkpoint |
| `POST` | `/upload-pdf` | Multipart: `file` + `thread_id` |
| `POST` | `/scrape-url` | Body: `{"url", "thread_id"}` |
| `POST` | `/query-rag` | Body: `{"question", "thread_id", "source"?, "use_web_search"?}` |

`source` limits retrieval to one exact source, and `use_web_search` (`true`/`false`) overrides the automatic routing decision.

## Project layout

```
main.py                     FastAPI app entry point
api/routes.py               HTTP endpoints
api/schema.py               Request/response models
graph/rag_graph.py          LangGraph flow: retrieve → route → search → generate
agent/job_sreach_Agent.py   LangChain agent that owns the search_jobs tool
tools/job_sreach.py         Exa-powered live job search
rags/rag_workflow.py        Chunking, Chroma storage, retrieval, deletion
rags/embeddings.py          Gemini embeddings behind a 90-text/min limiter
app/pdf_loder.py            PDF → text (PyMuPDF)
app/web_scrap.py            URL → text (trafilatura)
app/thread_store.py         Chat metadata and sources (SQLite)
frontend/app.py             Streamlit chat UI
```

Where data lives at runtime:

- `chroma_db/` — embedded document chunks
- `app_state.sqlite` — chat titles, timestamps and sources
- `checkpoints.sqlite` — LangGraph conversation memory

All three are local files and are ignored by git.

## Learning path

1. Ask one question in the UI and watch the backend terminal — it prints every streamed token.
2. Read `graph/rag_graph.py`; the whole request loop is in that one file (retrieve, route, search, generate).
3. Read `tools/job_sreach.py`, then `agent/job_sreach_Agent.py` — see how one tool is defined and handed to the agent.
4. Add a new tool (for example, a salary lookup) and teach the router when to use it.

## Built with

Python · FastAPI · LangGraph · LangChain · Chroma · Google Gemini embeddings · Groq · Exa · Streamlit · SQLite
