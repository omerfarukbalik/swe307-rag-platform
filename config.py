"""Central configuration for the RAG platform (SWE 307 – Project 4).

Every script imports its settings from here, so you can change a model or a
chunking parameter in one place. Any value can also be overridden with an
environment variable of the same name, e.g.  $env:LLM_MODEL="llama3.2:1b"
"""
import os
from pathlib import Path

# Silence the harmless Hugging Face "symlinks on Windows" warning (Docling models).
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
# Turn off ChromaDB's anonymous usage telemetry.
os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")


def _env(name: str, default):
    value = os.getenv(name)
    if value is None:
        return default
    return type(default)(value)


ROOT = Path(__file__).resolve().parent

# ── Paths ──────────────────────────────────────────────────────────────────
DATA_DIR = ROOT / "data"                 # put input PDFs here
MARKDOWN_DIR = DATA_DIR / "markdown"     # Docling output (cache)
CHROMA_DIR = ROOT / "chroma_db"          # persistent vector database

# ── Ollama (LLM server) ────────────────────────────────────────────────────
OLLAMA_URL = _env("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = _env("EMBED_MODEL", "qwen3-embedding:0.6b")
LLM_MODEL = _env("LLM_MODEL", "llama3.2")
LLM_TEMPERATURE = _env("LLM_TEMPERATURE", 0.0)
LLM_NUM_CTX = _env("LLM_NUM_CTX", 8192)  # context window given to Llama 3.2

# ── Chunking (LangChain) ───────────────────────────────────────────────────
CHUNK_SIZE = _env("CHUNK_SIZE", 1200)        # characters
CHUNK_OVERLAP = _env("CHUNK_OVERLAP", 200)   # characters shared by neighbours

# ── Vector DB (ChromaDB) ───────────────────────────────────────────────────
COLLECTION = _env("COLLECTION", "sau_yonetmelik")
DISTANCE = "cosine"                          # hnsw:space → cosine | l2 | ip

# ── Retrieval ──────────────────────────────────────────────────────────────
TOP_K = _env("TOP_K", 6)                     # chunks sent to the LLM
FETCH_K = _env("FETCH_K", 20)                # candidates considered by MMR / hybrid
RETRIEVAL_MODE = _env("RETRIEVAL_MODE", "hybrid")  # vector | mmr | hybrid
# Qwen3-Embedding is instruction-aware: queries get a task instruction,
# documents are embedded as-is.
QUERY_INSTRUCTION = _env(
    "QUERY_INSTRUCTION",
    "Given a question about university regulations, retrieve the regulation "
    "passages that answer the question",
)
