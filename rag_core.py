"""Shared building blocks used by ingest.py, query.py and evaluate.py."""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from typing import List

import chromadb
import ollama
from chromadb.config import Settings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama, OllamaEmbeddings
from rank_bm25 import BM25Okapi

import config

# Windows consoles default to cp1254/cp1252; force UTF-8 so Turkish prints correctly.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")
    except AttributeError:
        pass


class Qwen3Embeddings(OllamaEmbeddings):
    """OllamaEmbeddings + Qwen3's instruction format for queries.

    Qwen3-Embedding was trained so that *queries* carry a short task description:
        "Instruct: <task>\\nQuery: <question>"
    while *documents* are embedded without any prefix. Doing this measurably
    improves retrieval quality versus embedding the raw question.
    """

    query_instruction: str = config.QUERY_INSTRUCTION

    def embed_query(self, text: str) -> List[float]:
        return super().embed_query(f"Instruct: {self.query_instruction}\nQuery: {text}")


def get_embeddings() -> Qwen3Embeddings:
    return Qwen3Embeddings(model=config.EMBED_MODEL, base_url=config.OLLAMA_URL)


def get_chroma_client() -> chromadb.ClientAPI:
    config.CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(config.CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False, allow_reset=True),
    )


def get_vectorstore(client: chromadb.ClientAPI | None = None) -> Chroma:
    return Chroma(
        client=client or get_chroma_client(),
        collection_name=config.COLLECTION,
        embedding_function=get_embeddings(),
        collection_metadata={"hnsw:space": config.DISTANCE},
    )


def check_ollama(*models: str) -> None:
    """Fail early with a helpful message if Ollama or a model is missing."""
    try:
        client = ollama.Client(host=config.OLLAMA_URL)
        installed = {m.model for m in client.list().models}
    except Exception as exc:  # connection refused, etc.
        sys.exit(
            f"✖ Cannot reach the Ollama server at {config.OLLAMA_URL} ({exc}).\n"
            "  Start it from the Start menu (Ollama app) or run:  ollama serve"
        )
    names = installed | {m.split(":")[0] for m in installed if m.endswith(":latest")}
    missing = [m for m in models if m not in names]
    if missing:
        cmds = "\n".join(f"  ollama pull {m}" for m in missing)
        sys.exit(f"✖ Missing Ollama model(s): {', '.join(missing)}\n  Install with:\n{cmds}")


# ── Retrieval + generation (used by query.py and evaluate.py) ────────────────

SYSTEM_PROMPT = """You are a precise assistant that answers questions about Sakarya University's \
"Ön Lisans ve Lisans Eğitim-Öğretim ve Sınav Yönetmeliği" (education and exam regulation).

Rules:
1. Use ONLY the information in the CONTEXT below. Never use outside knowledge.
2. Answer in the same language as the QUESTION (a Turkish question gets a Turkish answer).
3. Be concise. Copy numbers, percentages, grades (AA, DD, FF…), and deadlines exactly as written.
4. Cite the article(s) you used in parentheses, e.g. (MADDE 17).
5. If the CONTEXT does not contain the answer, reply exactly:
   "Bu bilgi yönetmelikte bulunamadı." (or "This information is not in the regulation." for English questions).
6. Format your reply exactly as:
KANIT: "<copy the one or two sentences from the CONTEXT that answer the question>"
CEVAP: <short answer based only on KANIT> (MADDE n)"""


@dataclass
class Hit:
    doc: Document
    score: float | None  # cosine similarity (vector), RRF score (hybrid), None (MMR)
    kind: str = "sim"

    @property
    def label(self) -> str:
        m = self.doc.metadata
        parts = [m.get("articles") or "—", m.get("section") or ""]
        return " · ".join(p for p in parts if p)


def _key(doc: Document) -> tuple:
    return doc.metadata.get("source"), doc.metadata.get("chunk_index")


def _tokens(text: str) -> List[str]:
    """Tiny Turkish-aware tokenizer for BM25.

    Turkish lower-casing (I→ı, İ→i), keeps numbers like 3.00 / 3,00 whole, and
    "stems" by truncating to 6 characters, a classic cheap trick for agglutinative
    Turkish (ortalaması / ortalamasına → ortala).
    """
    text = text.replace("I", "ı").replace("İ", "i").lower()
    return [t.replace(",", ".")[:6] if not t[0].isdigit() else t.replace(",", ".")
            for t in re.findall(r"\w+(?:[.,]\d+)?", text)]


_BM25_CACHE: dict = {}


def _bm25(vs: Chroma):
    """Build (once) a BM25 keyword index over every chunk stored in ChromaDB."""
    count = vs._collection.count()
    if _BM25_CACHE.get("count") != count:
        data = vs.get(include=["documents", "metadatas"])
        docs = [Document(page_content=t, metadata=m) for t, m in zip(data["documents"], data["metadatas"])]
        _BM25_CACHE.update(count=count, docs=docs, index=BM25Okapi([_tokens(d.page_content) for d in docs]))
    return _BM25_CACHE["index"], _BM25_CACHE["docs"]


def retrieve(vs: Chroma, question: str, k: int = config.TOP_K, mode: str = config.RETRIEVAL_MODE) -> List[Hit]:
    """Embed the question and pull the k most relevant chunks from ChromaDB.

    mode = "vector": pure semantic search (cosine similarity of qwen3 embeddings)
           "mmr":    Maximal Marginal Relevance (relevant *and* diverse chunks)
           "hybrid": vector search + BM25 keyword search, merged with
                     Reciprocal Rank Fusion: score = Σ 1 / (60 + rank)
    """
    if mode == "mmr":
        docs = vs.max_marginal_relevance_search(question, k=k, fetch_k=config.FETCH_K)
        return [Hit(d, None, "mmr") for d in docs]

    # With hnsw:space=cosine Chroma returns cosine *distance*; similarity = 1 − distance.
    n = config.FETCH_K if mode == "hybrid" else k
    vector_hits = [Hit(d, 1.0 - dist) for d, dist in vs.similarity_search_with_score(question, k=n)]
    if mode == "vector":
        return vector_hits

    index, all_docs = _bm25(vs)
    scores = index.get_scores(_tokens(question))
    bm25_ranked = sorted(range(len(all_docs)), key=lambda i: scores[i], reverse=True)[:n]

    fused: dict = {}
    for rank, h in enumerate(vector_hits, 1):
        fused.setdefault(_key(h.doc), [h.doc, 0.0])[1] += 1 / (60 + rank)
    for rank, i in enumerate(bm25_ranked, 1):
        if scores[i] > 0:
            fused.setdefault(_key(all_docs[i]), [all_docs[i], 0.0])[1] += 1 / (60 + rank)
    best = sorted(fused.values(), key=lambda x: x[1], reverse=True)[:k]
    return [Hit(doc, score, "rrf") for doc, score in best]


def build_messages(question: str, hits: List[Hit]) -> list:
    """Prompt = system rules + retrieved chunks + question.

    Chunks go in *reverse* rank order so the best one sits right next to the
    question: small models attend most to the end of the prompt
    ("lost in the middle" effect). The repeated document-title line is dropped
    from the prompt to save tokens (it is still part of the embedded text).
    """
    def body(h: Hit) -> str:
        return "\n".join(l for l in h.doc.page_content.splitlines() if not l.startswith("Belge:"))

    numbered = list(enumerate(hits, start=1))[::-1]
    context = "\n\n".join(f"[{i}] {body(h)}" for i, h in numbered)
    user = f"CONTEXT:\n{context}\n\nQUESTION: {question}\n\nANSWER:"
    return [SystemMessage(SYSTEM_PROMPT), HumanMessage(user)]


def final_answer(text: str) -> str:
    """The part after 'CEVAP:' (the whole text if the model ignored the format)."""
    return text.split("CEVAP:")[-1].strip()


def get_llm() -> ChatOllama:
    return ChatOllama(
        model=config.LLM_MODEL,
        base_url=config.OLLAMA_URL,
        temperature=config.LLM_TEMPERATURE,
        num_ctx=config.LLM_NUM_CTX,
    )
