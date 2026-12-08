"""RAG ENGINE API: exposes the Python RAG pipeline over HTTP for the Spring Boot backend.

    python rag_api.py            # http://127.0.0.1:8001  (docs: /docs)

Only Spring Boot talks to this service (it listens on localhost only); the
browser UI talks to Spring Boot.
"""
from __future__ import annotations

import re
import shutil
import threading
import time
from pathlib import Path
from typing import List, Literal, Optional

import ollama
import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

import config
from ingest import ingest_pdf
from rag_core import Hit, build_messages, get_llm, get_vectorstore, retrieve

app = FastAPI(title="SAÜ RAG Engine", version="1.0")
vs = get_vectorstore()
llm = get_llm()
ingest_lock = threading.Lock()  # one ingestion at a time


def warm_up() -> None:
    """Load both Ollama models and build the BM25 index now, so the first
    question from the UI is as fast as the rest."""
    t = time.perf_counter()
    try:
        if vs._collection.count():
            retrieve(vs, "warm-up", k=1)
        llm.invoke("Hi")
        print(f"✔ engine warmed up in {time.perf_counter() - t:.1f}s")
    except Exception as exc:  # Ollama down etc. — /health will report it
        print(f"⚠ warm-up skipped: {exc}")

Mode = Literal["hybrid", "vector", "mmr"]


# ── Schemas ─────────────────────────────────────────────────────────────────
class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    k: int = Field(default=config.TOP_K, ge=1, le=20)
    mode: Mode = config.RETRIEVAL_MODE


class Source(BaseModel):
    rank: int
    score: Optional[float]
    kind: str
    source: str
    chapter: str
    section: str
    articles: str
    chunk_index: int
    text: str


class AskResponse(BaseModel):
    question: str
    answer: str
    evidence: Optional[str]
    raw: str
    sources: List[Source]
    mode: str
    k: int
    retrieval_ms: int
    generation_ms: int
    model: str
    embed_model: str


class RetrieveResponse(BaseModel):
    question: str
    mode: str
    k: int
    retrieval_ms: int
    sources: List[Source]


# ── Helpers ─────────────────────────────────────────────────────────────────
def to_sources(hits: List[Hit]) -> List[Source]:
    out = []
    for i, h in enumerate(hits, 1):
        m = h.doc.metadata
        out.append(Source(
            rank=i, score=None if h.score is None else round(h.score, 4), kind=h.kind,
            source=m.get("source", ""), chapter=m.get("chapter", ""), section=m.get("section", ""),
            articles=m.get("articles", ""), chunk_index=int(m.get("chunk_index", -1)),
            text=h.doc.page_content,
        ))
    return out


def split_answer(raw: str) -> tuple[str, Optional[str]]:
    """Split the model's 'KANIT: "…" / CEVAP: …' reply into (answer, evidence)."""
    evidence = None
    m = re.search(r"KANIT:\s*(.*?)(?=\n\s*CEVAP:|$)", raw, flags=re.S)
    if m:
        ev = re.sub(r"\s*\((?:GEÇİCİ\s+)?MADDE[^)]*\)\s*$", "", m.group(1).strip(), flags=re.I)
        evidence = ev.strip().strip('"“”').strip() or None
    answer = raw.split("CEVAP:")[-1].strip() if "CEVAP:" in raw else raw.strip()
    return answer, evidence


def require_data() -> None:
    if vs._collection.count() == 0:
        raise HTTPException(409, "The vector database is empty. Ingest a PDF first.")


# ── Endpoints ───────────────────────────────────────────────────────────────
@app.get("/health")
def health():
    try:
        installed = sorted(m.model for m in ollama.Client(host=config.OLLAMA_URL).list().models)
        ollama_ok = True
    except Exception:
        installed, ollama_ok = [], False

    def has(name: str) -> bool:
        return name in installed or f"{name}:latest" in installed

    return {
        "status": "UP" if ollama_ok else "DEGRADED",
        "ollama": {"url": config.OLLAMA_URL, "up": ollama_ok, "models": installed},
        "llm": {"model": config.LLM_MODEL, "available": has(config.LLM_MODEL)},
        "embedding": {"model": config.EMBED_MODEL, "available": has(config.EMBED_MODEL)},
        "vector_db": {"engine": "ChromaDB", "collection": config.COLLECTION,
                      "distance": config.DISTANCE, "vectors": vs._collection.count()},
        "settings": {"top_k": config.TOP_K, "mode": config.RETRIEVAL_MODE,
                     "chunk_size": config.CHUNK_SIZE, "chunk_overlap": config.CHUNK_OVERLAP},
    }


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    require_data()
    t0 = time.perf_counter()
    hits = retrieve(vs, req.question, k=req.k, mode=req.mode)
    t1 = time.perf_counter()
    try:
        raw = llm.invoke(build_messages(req.question, hits)).content
    except Exception as exc:
        raise HTTPException(503, f"LLM call failed: {exc}") from exc
    t2 = time.perf_counter()
    answer, evidence = split_answer(raw)
    return AskResponse(
        question=req.question, answer=answer, evidence=evidence, raw=raw,
        sources=to_sources(hits), mode=req.mode, k=req.k,
        retrieval_ms=round((t1 - t0) * 1000), generation_ms=round((t2 - t1) * 1000),
        model=config.LLM_MODEL, embed_model=config.EMBED_MODEL,
    )


@app.post("/retrieve", response_model=RetrieveResponse)
def retrieve_only(req: AskRequest):
    """Retrieval without the LLM: handy for comparing vector / mmr / hybrid."""
    require_data()
    t0 = time.perf_counter()
    hits = retrieve(vs, req.question, k=req.k, mode=req.mode)
    return RetrieveResponse(question=req.question, mode=req.mode, k=req.k,
                            retrieval_ms=round((time.perf_counter() - t0) * 1000),
                            sources=to_sources(hits))


@app.get("/documents")
def documents():
    metas = vs.get(include=["metadatas"])["metadatas"]
    counts: dict[str, int] = {}
    for m in metas:
        counts[m.get("source", "?")] = counts.get(m.get("source", "?"), 0) + 1
    pdfs = {p.name: p.stat().st_size for p in config.DATA_DIR.glob("*.pdf")}
    names = sorted(set(counts) | set(pdfs))
    return [{"source": n, "chunks": counts.get(n, 0), "size_bytes": pdfs.get(n),
             "ingested": n in counts} for n in names]


@app.get("/chunks")
def chunks(source: Optional[str] = None, q: Optional[str] = None, limit: int = 200):
    data = vs.get(where={"source": source} if source else None, include=["documents", "metadatas"])
    rows = [{"text": t, **m} for t, m in zip(data["documents"], data["metadatas"])]
    if q:
        needle = q.casefold()
        rows = [r for r in rows if needle in r["text"].casefold()]
    rows.sort(key=lambda r: (r.get("source", ""), r.get("chunk_index", 0)))
    return {"total": len(rows), "chunks": rows[:limit]}


@app.post("/documents")
def upload(file: UploadFile = File(...)):
    """Save an uploaded PDF into data/ and run the full ingestion pipeline on it."""
    name = Path(file.filename or "").name
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "Only .pdf files are accepted.")
    if not ingest_lock.acquire(blocking=False):
        raise HTTPException(409, "Another ingestion is running. Try again in a moment.")
    try:
        dest = config.DATA_DIR / name
        with dest.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        return ingest_pdf(dest, vs, reconvert=True)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        ingest_lock.release()


@app.post("/documents/{name}/reingest")
def reingest(name: str):
    pdf = config.DATA_DIR / Path(name).name
    if not pdf.exists():
        raise HTTPException(404, f"{name} not found in data/")
    if not ingest_lock.acquire(blocking=False):
        raise HTTPException(409, "Another ingestion is running. Try again in a moment.")
    try:
        return ingest_pdf(pdf, vs)
    finally:
        ingest_lock.release()


if __name__ == "__main__":
    warm_up()
    uvicorn.run(app, host="127.0.0.1", port=8001)
