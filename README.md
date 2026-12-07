# SWE 307 – Project 4: RAG-AI Platform with a Vector DB

Ask questions about the **Sakarya Üniversitesi Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği**. The answers are grounded in the PDF and cite the article (MADDE) they come from.

```
PDF ─► Docling ─► Markdown ─► LangChain chunks ─► qwen3-embedding ─► ChromaDB
                                                                         │
Question ─► qwen3-embedding (+ BM25) ─► top-k chunks ─────────────────────┘─► Llama 3.2 (Ollama) ─► Answer
```

Everything runs **locally**: no Docker, no cloud, and no API keys. ChromaDB runs *embedded* inside Python and stores its data in `chroma_db/`. Ollama runs as a normal Windows app.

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
```

## Run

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
| `data/markdown/` | Docling output (`.md`) and the exact chunks that were embedded (`.chunks.jsonl`) |
| `chroma_db/` | The vector database (created by `ingest.py`) |
| `REPORT.md` / `REPORT.pdf` | Explain-like-I'm-5 technical report |

## Results (`evaluate.py`, k = 6)

| Retrieval mode | Retrieval hit-rate |
|---|---|
| vector | 10/11 (91%) |
| mmr | 10/11 (91%) |
| **hybrid** (default) | **11/11 (100%)** |

Answer accuracy with Llama 3.2 (3B): **8/11 (73%)**. The remaining errors happen even though the right chunk was retrieved: the 3B model misreads lists such as "AA, BA, … DD" (and Turkish is not one of Llama 3.2's officially supported languages). A larger model, e.g. `$env:LLM_MODEL="llama3.1:8b"`, should fix most of these.
