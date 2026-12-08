# SWE 307 – Project 4: RAG-AI Platform with a Vector DB

Ask questions about the **Sakarya Üniversitesi Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği**. The answers are grounded in the PDF and cite the article (MADDE) they come from.

```
PDF ─► Docling ─► Markdown ─► LangChain chunks ─► qwen3-embedding ─► ChromaDB
                                                                         │
Question ─► qwen3-embedding (+ BM25) ─► top-k chunks ─────────────────────┘─► Llama 3.2 (Ollama) ─► Answer
```

Everything runs **locally**: no Docker, no cloud, and no API keys. ChromaDB runs *embedded* inside Python and stores its data in `chroma_db/`. Ollama runs as a normal Windows app.

## Architecture (web version)

```
 Browser ──►  React UI (Vite)                       frontend/
   │           served by Spring Boot as static files
   ▼  /api/*
 Spring Boot 4.2 backend  :8080                      backend/
   • REST API + validation + error handling (problem details)
   • question history in H2 (file database, no server)
   • system status (backend + engine + Ollama + ChromaDB)
   │  HTTP (localhost only)
   ▼
 Python RAG engine (FastAPI)  :8001                  rag_api.py
   • Docling → LangChain chunking → qwen3-embedding → ChromaDB
   • hybrid retrieval (vector + BM25) → Llama 3.2 via Ollama :11434
```

The AI work stays in Python: Docling and the LangChain / Chroma tooling are Python libraries. Spring Boot is the application backend the UI talks to.

| Spec | Used |
|---|---|
| Input PDF | `data/SAU-EğitimÖğretimYönetmeliği.pdf` |
| Conversion | Docling 2.156 (layout model + TableFormer, OCR off) |
| Chunking | LangChain `MarkdownHeaderTextSplitter` + `RecursiveCharacterTextSplitter` |
| Embedding | `qwen3-embedding:0.6b` (1024-dim) via Ollama |
| Vector DB | ChromaDB 1.5 (persistent, cosine / HNSW) |
| LLM server | Ollama (`http://localhost:11434`) |
| LLM | `llama3.2` (3B) |

## Setup (once)

```powershell
# 1. Ollama: install from https://ollama.com, then pull the two models
ollama pull llama3.2
ollama pull qwen3-embedding:0.6b

# 2. Python 3.11 virtual environment
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. For the web version: JDK 21 and Node.js
winget install EclipseAdoptium.Temurin.21.JDK
winget install OpenJS.NodeJS.LTS
```

## Run the web version (recommended for the demo)

```powershell
.\start.ps1
```

`start.ps1` ingests the PDF if the vector DB is missing, and builds the React UI and the Spring Boot jar if they are missing. It then starts the Python engine and Spring Boot in two new windows and opens **http://localhost:8080**.

| UI tab | Shows |
|---|---|
| **Ask** | Answer, quoted evidence (KANIT), and the source chunks with scores. The evidence is highlighted inside the chunk |
| **Compare retrieval** | One question through vector, MMR and hybrid search, side by side. The expected article is highlighted |
| **Documents** | Ingested PDFs. Upload a new PDF (runs the full pipeline) or re-ingest one |
| **Chunk explorer** | Every chunk stored in ChromaDB, filterable |
| **History** | Past questions, stored by Spring Boot in H2 |

Rebuild after code changes:

```powershell
cd frontend; npm run build; cd ..                   # React → backend/src/main/resources/static
cd backend; .\mvnw.cmd -DskipTests package; cd ..   # Spring Boot jar (needs JAVA_HOME = JDK 21)
```

For UI development, run `npm run dev` in `frontend/` and open http://localhost:5173. It hot-reloads and proxies `/api` to Spring Boot.

### REST API (Spring Boot, :8080)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/status` | Health of backend, engine, Ollama models, ChromaDB + statistics |
| POST | `/api/ask` | `{question, k, mode}` → answer, evidence, sources, timings (saved to history) |
| POST | `/api/retrieve` | Retrieval only (no LLM) |
| POST | `/api/compare` | Retrieval with vector, MMR and hybrid modes side by side |
| GET / POST | `/api/documents` | List documents / upload a PDF (multipart `file`) |
| POST | `/api/documents/{name}/reingest` | Re-run the pipeline for one PDF |
| GET | `/api/chunks?source=&q=&limit=` | Browse stored chunks |
| GET / DELETE | `/api/history` | Question history |

## Run from the command line (no web UI)

```powershell
.\.venv\Scripts\Activate.ps1

python ingest.py                 # PDF → Markdown → chunks → vectors → ChromaDB
python query.py                  # interactive chat
python query.py "Derslere devam zorunluluğu nedir?"   # one question
python evaluate.py               # score on 11 questions with known answers
```

| Script | Options |
|---|---|
| `ingest.py` | `--reset` (wipe DB) · `--reconvert` (re-run Docling) · `file.pdf …` (specific files; default: all PDFs in `data/`) |
| `query.py` | `--k N` · `--mode hybrid\|vector\|mmr` · `--show-context` · in chat: `/k N`, `/mode …`, `/context`, `/exit` |
| `evaluate.py` | `--retrieval-only` · `--k N` · `--mode …` |

To add more documents, drop more PDFs into `data/` and run `python ingest.py` again. Re-ingesting a file replaces its old chunks, so nothing is duplicated.

## Files

| File | Role |
|---|---|
| `config.py` | All settings (models, chunk size, k, paths). Each can be overridden with an environment variable, e.g. `$env:TOP_K=8` |
| `rag_core.py` | Shared code: Qwen3 query-instruction embeddings, ChromaDB client, hybrid retrieval (vector + BM25 + RRF), prompt |
| `ingest.py` | Ingestion pipeline |
| `query.py` | Query pipeline / chat CLI |
| `evaluate.py` | Test questions → retrieval hit-rate and answer accuracy |
| `rag_api.py` | FastAPI wrapper of the engine for Spring Boot (`python rag_api.py`, :8001, docs at `/docs`) |
| `backend/` | Spring Boot 4.2 (Java 21): `api/` REST controller + error handler, `engine/` engine client + DTOs, `history/` JPA entity + repository |
| `frontend/` | React 19 + Vite: `src/App.jsx`, `src/components/*Tab.jsx` |
| `start.ps1` | One-command start of the whole web platform |
| `data/markdown/` | Docling output (`.md`) and the exact chunks that were embedded (`.chunks.jsonl`) |
| `chroma_db/` | The vector database (created by `ingest.py`) |

## Results (`evaluate.py`, k = 6)

| Retrieval mode | Retrieval hit-rate |
|---|---|
| vector | 10/11 (91%) |
| mmr | 10/11 (91%) |
| **hybrid** (default) | **11/11 (100%)** |

Answer accuracy with Llama 3.2 (3B): **8/11 (73%)**. The remaining errors happen even though the right chunk was retrieved: the 3B model misreads lists such as "AA, BA, … DD" (and Turkish is not one of Llama 3.2's officially supported languages). A larger model, e.g. `$env:LLM_MODEL="llama3.1:8b"`, should fix most of these.
