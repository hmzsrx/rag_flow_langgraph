# AI Job Assistant

Repo: https://github.com/hmzsrx/rag_flow_langgraph

A small, production-shaped RAG application for job hunting. Upload a resume or
job description as a PDF, or paste a job-page URL, then ask questions in plain
language. When a question is about jobs — or the documents have no answer — the
assistant searches the live web, reads the listings, and answers with the job
title, link and a short description.

The backend is a layered FastAPI service; the frontend is a Streamlit chat UI
that talks to it over HTTP. Every chat ("thread") keeps its own documents,
vector-store chunks and conversation memory.

## Features

| Capability | Example ask |
| --- | --- |
| Read a PDF (resume, job description, notes) | Attach `resume.pdf`, then ask "What are my strongest skills?" |
| Read a webpage | Paste a job-listing URL; it is scraped and indexed into the current chat |
| Answer from your documents | "Which of my projects used Python?" |
| Search live job openings | "Find AI Engineer jobs in Dubai" |
| Show listings with links | Matches appear under the answer as title + link + description |
| Keep chats separate | Each chat has its own documents, history and memory |
| Restrict to one source | The "Source filter" box limits retrieval to `pdf:resume.pdf` or one URL |
| Remember the conversation | Follow-ups keep earlier turns through SQLite checkpoints |
| Override routing | Choose Auto / Force on / Force off for web job search in the sidebar |

There is no offline demo mode. `GROQ_API_KEY` and `GOOGLE_API_KEY` are required;
`EXA_API_KEY` is optional (without it, document Q&A still works and job search
reports that it is unavailable).

## Architecture

The project follows a dependency rule: the transport layer never contains
business logic, and infrastructure never imports the API.

```
app/api          HTTP routes, schemas, dependencies, error handlers
   │
   ▼
app/services     use cases: threads, ingestion, queries
   │
   ├──────────────► app/workflow   LangGraph state, routing, nodes, graph
   │                    │
   │                    ├──────► app/rag       chunking, embeddings, Chroma
   │                    └──────► app/agents    job-search agent + tool
   │
   ▼
app/infrastructure  SQLite repository, checkpointer, PDF/URL extractors,
                    Gemini/Groq/Exa factories
```

- `app/config.py` — the only place configuration is read (`pydantic-settings`,
  `SecretStr` credentials, validated numeric ranges).
- `app/container.py` — composition root. Builds adapters, services and the
  compiled graph once inside the FastAPI lifespan. Tests build the same
  container with fakes.
- `app/workflow` — the graph is built from injected dependencies, so it has no
  module-level clients and can be tested with an in-memory checkpointer.
- `app/core` — dataclass models and domain exceptions with no framework
  dependencies.

### Ingestion flow

```mermaid
flowchart LR
    P["PDF upload"] --> T1["Extract text<br/>PyMuPDF"]
    U["Webpage URL"] --> T2["Extract text<br/>trafilatura"]
    T1 --> C["Split into ~1000-character chunks"]
    T2 --> C
    C --> E["Embed with Gemini<br/>(rate-limited: 90 texts/min)"]
    E --> V[("Chroma vector store<br/>tagged with thread_id + source")]
```

### Query flow

```mermaid
flowchart TD
    Q["Question"] --> R["Retrieve top 3 chunks<br/>from this chat's documents"]
    R --> D{"Job-related question,<br/>or no document match?"}
    D -- "No" --> G["Generate the answer<br/>Groq gpt-oss-120b"]
    D -- "Yes" --> S["Job-search agent<br/>LangChain + Groq"]
    S --> X["search_jobs tool → Exa<br/>live listings as JSON"]
    X --> G
    G --> O["Answer + job listings + retrieved chunks"]
    O --> M[("Saved to the thread<br/>SQLite checkpoint")]
```

The router can be overridden per request with `use_web_search` (the UI exposes
this as Auto / Force on / Force off).

## Project structure

```
.
├── app/
│   ├── main.py                     # create_app(), lifespan, middleware
│   ├── container.py                # composition root
│   ├── config.py                   # Settings (pydantic-settings)
│   ├── logging_config.py           # text/JSON logs + request IDs
│   ├── core/
│   │   ├── exceptions.py           # domain error hierarchy
│   │   └── models.py               # JobListing, ThreadRecord, QueryResult, ...
│   ├── api/
│   │   ├── router.py               # /api/v1 router + legacy aliases
│   │   ├── deps.py                 # container and auth dependencies
│   │   ├── errors.py               # consistent error responses
│   │   ├── middleware.py           # request ID + access logging
│   │   ├── routes/                 # health, threads, documents, queries
│   │   └── schemas/                # Pydantic request/response models
│   ├── services/
│   │   ├── threads.py              # create/list/history/delete use cases
│   │   ├── ingestion.py            # extract → chunk → embed → store
│   │   └── queries.py              # ask a question
│   ├── workflow/
│   │   ├── state.py                # RAGState
│   │   ├── prompts.py              # answer prompt
│   │   ├── routing.py              # job keywords + conditional edge
│   │   ├── nodes.py                # retrieve / web-search / generate
│   │   └── graph.py                # build_graph + RagWorkflow facade
│   ├── rag/
│   │   ├── chunking.py             # text splitter
│   │   ├── embeddings.py           # rate-limited Gemini embeddings
│   │   └── vector_store.py         # Chroma adapter + metadata filters
│   ├── agents/
│   │   ├── job_search.py           # LangChain agent factory
│   │   └── tools.py                # search_jobs tool
│   └── infrastructure/
│       ├── thread_repository.py    # SQLite repository (existing schema)
│       ├── checkpointer.py         # SqliteSaver lifecycle
│       ├── llm.py                  # Groq chat-model factory
│       ├── exa_client.py           # Exa job search (lazy client)
│       └── extractors/             # PDF + webpage extraction (SSRF guard)
├── frontend/
│   ├── app.py                      # Streamlit UI
│   ├── api_client.py               # HTTP client + ApiError
│   └── url_utils.py                # URL detection in chat text
├── tests/
│   ├── conftest.py                 # in-memory container + TestClient
│   ├── unit/                       # chunking, embeddings, filters, routing,
│   │                               # repository, settings, SSRF, API client
│   └── integration/                # API endpoints, auth, health, workflow
├── main.py                         # ASGI shim: uvicorn main:app
├── pyproject.toml                  # ruff / pytest / mypy configuration
├── requirements.txt                # pinned runtime dependencies
├── requirements-dev.txt            # test, lint and type-check tools
├── Dockerfile
├── docker-compose.yml
├── .github/workflows/ci.yml
└── .env.example
```

## Requirements

- Python 3.11 or newer (the container uses 3.11)
- Groq API key (answer generation and the job-search agent)
- Google AI Studio API key (Gemini embeddings)
- Exa API key (optional; live job search)

## Local setup

```powershell
git clone https://github.com/hmzsrx/rag_flow_langgraph.git
cd rag_flow_langgraph
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

On macOS/Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set at least:

```env
GROQ_API_KEY=...
GOOGLE_API_KEY=...
EXA_API_KEY=...
```

Start the API:

```powershell
uvicorn main:app --reload
```

Start the UI in a second terminal:

```powershell
streamlit run frontend/app.py
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- UI: http://localhost:8501

The UI reads `BACKEND_URL` (default `http://127.0.0.1:8000`) and
`BACKEND_API_TOKEN` from the environment; the sidebar also lets you edit the
backend URL.

### First five minutes

1. Click **+ New chat** in the sidebar.
2. Attach your resume PDF with the **+** button and wait for "Indexed ... chunks".
3. Ask: *"Summarise my experience in three lines."*
4. Ask a job question: *"Find remote Python jobs"*.
5. Paste a job URL, then ask: *"How well does my resume fit this job?"*

PDFs are limited to 10 MB (`MAX_PDF_BYTES`) and must contain real text; scanned
images without an OCR layer will not work.

## Configuration

All settings are environment variables, loaded from `.env` by
`pydantic-settings`. Relative storage paths resolve against `DATA_DIR`.
Defaults match the original layout, so existing databases and the existing
Chroma collection keep working.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | — | Required. Chat model + job agent |
| `GOOGLE_API_KEY` | — | Required. Gemini embeddings |
| `EXA_API_KEY` | — | Optional. Live job search |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model name |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model |
| `GROQ_TIMEOUT_SECONDS` | `60` | Groq request timeout |
| `GROQ_MAX_RETRIES` | `1` | Groq retries |
| `DATA_DIR` | `.` | Base directory for relative storage paths |
| `CHROMA_DIR` | `chroma_db` | Chroma persistence directory |
| `CHROMA_COLLECTION` | `website_rag` | Chroma collection name |
| `THREAD_DB_PATH` | `app_state.sqlite` | Thread metadata database |
| `CHECKPOINT_DB_PATH` | `checkpoints.sqlite` | LangGraph checkpoints |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `150` | Chunk overlap |
| `RETRIEVAL_TOP_K` | `3` | Chunks retrieved per question |
| `EMBEDDING_MAX_TEXTS_PER_MINUTE` | `90` | Embedding quota guard |
| `EMBEDDING_BATCH_SIZE` | `90` | Embedding batch size |
| `EMBEDDING_MAX_RETRIES` | `6` | Embedding retries |
| `MAX_PDF_BYTES` | `10485760` | PDF upload limit (10 MB) |
| `SCRAPE_TIMEOUT_SECONDS` | `20` | Webpage download timeout |
| `SCRAPE_MAX_BYTES` | `5242880` | Webpage size limit (5 MB) |
| `ALLOW_PRIVATE_URLS` | `false` | Allow scraping localhost/private IPs (dev only) |
| `API_TOKEN` | — | If set, require `Authorization: Bearer <token>` |
| `CORS_ORIGINS` | — | Comma-separated allowed browser origins |
| `LOG_LEVEL` | `INFO` | Log level |
| `LOG_JSON` | `false` | Emit JSON logs |
| `LOG_FILE` | — | Optional rotating file log (5 MB × 3) |
| `STREAM_CONSOLE` | `true` | Print generated tokens to the backend console |
| `BACKEND_URL` | `http://127.0.0.1:8000` | Frontend → API base URL |
| `BACKEND_API_TOKEN` | — | Frontend token when `API_TOKEN` is set |

Invalid ranges (for example `CHUNK_OVERLAP >= CHUNK_SIZE`) fail fast with a
validation error at startup.

## API

The canonical routes are under `/api/v1`. The original unprefixed paths remain
as hidden aliases for backwards compatibility.

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/v1/threads` | Create a thread (`201`) |
| `GET` | `/api/v1/threads?limit=50` | List threads, newest first |
| `GET` | `/api/v1/threads/{thread_id}/messages` | Load message history |
| `DELETE` | `/api/v1/threads/{thread_id}` | Delete thread + chunks + checkpoints |
| `POST` | `/api/v1/upload-pdf` | Multipart `file` + `thread_id` |
| `POST` | `/api/v1/scrape-url` | `{"url": "...", "thread_id": "..."}` |
| `POST` | `/api/v1/query-rag` | `{"question", "thread_id", "source"?, "use_web_search"?}` |
| `GET` | `/health` | Liveness + version |
| `GET` | `/health/ready` | SQLite, Chroma and key checks (`503` when degraded) |

Responses use the existing field names (`answer`, `context`, `jobs`, ...).
Errors share one shape:

```json
{
  "detail": "Thread not found.",
  "code": "thread_not_found",
  "request_id": "6f0c..."
}
```

`X-Request-ID` is returned on every response and included in logs.

When `API_TOKEN` is set, all API routes require
`Authorization: Bearer <token>` (or `X-API-Key`). Health endpoints stay public.

## Data and persistence

- `chroma_db/` — embedded document chunks (collection `website_rag`)
- `app_state.sqlite` — thread titles, timestamps and sources
- `checkpoints.sqlite` — LangGraph conversation state

The SQLite schema and Chroma metadata keys are unchanged from the original
implementation, so existing data is read as-is. SQLite runs in WAL mode with a
busy timeout for safer concurrent access.

## Docker

```bash
cp .env.example .env   # fill in the keys
docker compose up --build
```

- API: http://localhost:8000
- UI: http://localhost:8501
- Data: named volume `job_assistant_data` mounted at `/data`

The API container is non-root and has a health check; the UI waits for the API
to become healthy. The image is built from `python:3.11-slim` and installs the
pinned runtime requirements. Docker starts with an empty data volume; copy an
existing `chroma_db/`, `app_state.sqlite` and `checkpoints.sqlite` into the
volume if you want to keep local history.

## Testing and quality

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
mypy app main.py frontend
```

The suite runs fully offline: unit tests cover chunking, the embedding rate
limiter, Chroma filters, routing, job extraction, the SQLite repository,
settings, SSRF guarding and the HTTP client; integration tests cover the API,
authentication, health checks and the LangGraph workflow with fake models and
tools. No live provider calls are made.

GitHub Actions runs the same commands on every push and pull request.

## Security notes

- URL ingestion resolves the hostname and rejects private, loopback, link-local
  and reserved addresses on every redirect hop. Set `ALLOW_PRIVATE_URLS=true`
  only for local development.
- Webpage downloads are capped at 5 MB and 20 seconds by default.
- Uploads are limited to 10 MB, must end in `.pdf` and must start with the PDF
  magic bytes.
- Secrets use `SecretStr`; they are never logged.
- The API has no authentication by default because it is designed to run
  locally. Set `API_TOKEN` (and `BACKEND_API_TOKEN` for the UI) before exposing
  it to a network.
- Swagger is public; disable it at the reverse proxy if that is a concern.

## Limitations

- SQLite and Chroma are single-node stores. The app is built for one instance;
  horizontal scaling would need Postgres/pgvector and a Postgres checkpoint
  saver.
- Ingestion is synchronous. A large PDF can take minutes because embeddings are
  deliberately rate-limited; there is no background job queue.
- The job-search agent depends on Exa; when the key is missing or the service
  fails, job search degrades gracefully but document Q&A still works.
- The UI is a Streamlit app intended for personal/local use, not a
  multi-tenant frontend.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `GROQ_API_KEY is not configured` at startup | Fill `.env`; the container builds clients during startup |
| UI warns it cannot reach the backend | Start `uvicorn main:app --reload`; verify `BACKEND_URL` |
| 401 on every API call | `API_TOKEN` is set; send the same value as `BACKEND_API_TOKEN` |
| PDF upload rejected | File must be a real text PDF, ≤ `MAX_PDF_BYTES` |
| URL scrape rejected | Default policy blocks localhost/private hosts; see `ALLOW_PRIVATE_URLS` |
| Job search unavailable | Set `EXA_API_KEY`; document Q&A does not need it |
| Readiness is degraded | `/health/ready` shows which check failed |

## Built with

Python · FastAPI · LangGraph · LangChain · Chroma · Google Gemini embeddings ·
Groq · Exa · Streamlit · SQLite · Docker
