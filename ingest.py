"""INGESTION PIPELINE: PDF → Markdown (Docling) → chunks (LangChain) → vectors (qwen3) → ChromaDB.

Usage:
    python ingest.py                 # ingest every PDF in data/
    python ingest.py --reset         # wipe the vector DB first
    python ingest.py --reconvert     # ignore cached Markdown, run Docling again
    python ingest.py path/to/a.pdf   # ingest specific files
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from typing import List

import config
from rag_core import check_ollama, get_chroma_client, get_vectorstore

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter


# ── 1. CONVERSION: PDF → Markdown with Docling ──────────────────────────────
def convert_pdf(pdf: Path, reconvert: bool = False) -> str:
    """Convert one PDF to Markdown. Results are cached in data/markdown/."""
    config.MARKDOWN_DIR.mkdir(parents=True, exist_ok=True)
    md_path = config.MARKDOWN_DIR / f"{pdf.stem}.md"
    if md_path.exists() and not reconvert:
        print(f"  ↺ using cached Markdown: {md_path.relative_to(config.ROOT)}")
        return md_path.read_text(encoding="utf-8")

    # Imported lazily: Docling pulls in PyTorch and takes a few seconds to load.
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions()
    options.do_ocr = False              # the PDF has a real text layer; OCR is only for scans
    options.do_table_structure = True   # TableFormer rebuilds the grading table
    converter = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )

    t = time.perf_counter()
    print("  ⧗ converting with Docling (layout analysis + TableFormer)…")
    markdown = converter.convert(str(pdf)).document.export_to_markdown()
    md_path.write_text(markdown, encoding="utf-8")
    print(f"  ✔ {len(markdown):,} characters of Markdown in {time.perf_counter() - t:.1f}s "
          f"→ {md_path.relative_to(config.ROOT)}")
    return markdown


# ── 2. CHUNKING: structure-aware splitting with LangChain ───────────────────
CHAPTER_RE = re.compile(r"\bBÖLÜM\b")
ARTICLE_RE = re.compile(r"(?:GEÇİCİ\s+)?MADDE\s+\d+")


def chunk_markdown(markdown: str, source: str) -> List[Document]:
    """Split by Markdown headings first, then by size; enrich every chunk.

    Each chunk gets a "contextual header" (document › chapter › section ›
    articles) prepended to its text. That header gets embedded too, so a
    question about "harf notu" also matches chunks whose body never repeats
    the section title. This fixes the retrieval miss seen in the smoke test.
    """
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "h1"), ("##", "h2"), ("###", "h3")],
        strip_headers=False,  # some Docling "headings" are real article text; keep them
    )
    size_splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", "; ", " ", ""],
    )

    sections = header_splitter.split_text(markdown)
    title = next((s.metadata.get("h1") or s.metadata.get("h2") for s in sections), source)

    chunks: List[Document] = []
    chapter, current_article, pending_chapter = "", "", False
    for sec in sections:
        heading = sec.metadata.get("h3") or sec.metadata.get("h2") or sec.metadata.get("h1") or ""
        body = re.sub(r"^#+\s.*$", "", sec.page_content, flags=re.M).strip()

        # Track the chapter ("İKİNCİ BÖLÜM …"). Docling sometimes puts the chapter's
        # name in the *next* heading ("BİRİNCİ BÖLÜM" / "Amaç, Kapsam, …"), so join them.
        if CHAPTER_RE.search(heading):
            chapter, pending_chapter = heading, len(heading.split()) <= 2
        elif pending_chapter:
            chapter, pending_chapter = f"{chapter} – {heading}", False

        if not body and not ARTICLE_RE.search(heading):
            continue  # heading-only section: nothing to embed

        for piece in size_splitter.split_text(sec.page_content):
            found = list(dict.fromkeys(ARTICLE_RE.findall(piece)))
            # Does this piece open a new article (ignoring a leading "## heading" line)?
            text_start = re.sub(r"^(?:#+\s.*\n\s*)+", "", piece.lstrip())
            starts_new = bool(re.match(r"^\W*(?:GEÇİCİ\s+)?MADDE\s+\d+", text_start))
            articles = ([current_article] if current_article and not starts_new else []) + found
            articles = list(dict.fromkeys(articles))
            if found:
                current_article = found[-1]

            header = f"Belge: {title}\nBölüm: {chapter or '—'}\nBaşlık: {heading or '—'}"
            if articles:
                header += f"\nMadde: {', '.join(articles)}"
            chunks.append(Document(
                page_content=f"{header}\n\n{piece.strip()}",
                metadata={
                    "source": source,
                    "chapter": chapter,
                    "section": heading,
                    "articles": ", ".join(articles),
                    "chunk_index": len(chunks),
                },
            ))
    return chunks


# ── 3+4. EMBEDDING & INGESTION into ChromaDB ────────────────────────────────
def ingest_chunks(vs, chunks: List[Document], source: str, batch: int = 16) -> None:
    # Re-ingesting the same file replaces its old chunks (no duplicates).
    old = vs.get(where={"source": source}, include=[])["ids"]
    if old:
        vs.delete(ids=old)
        print(f"  ↺ removed {len(old)} old chunks of {source}")

    ids = [hashlib.sha1(f"{source}:{c.metadata['chunk_index']}".encode()).hexdigest() for c in chunks]
    t = time.perf_counter()
    for i in range(0, len(chunks), batch):
        vs.add_documents(chunks[i:i + batch], ids=ids[i:i + batch])
        print(f"\r  ⧗ embedding with {config.EMBED_MODEL}: {min(i + batch, len(chunks))}/{len(chunks)}",
              end="", flush=True)
    print(f"\n  ✔ stored {len(chunks)} vectors in {time.perf_counter() - t:.1f}s")


def ingest_pdf(pdf: Path, vs, reconvert: bool = False) -> dict:
    """Run the whole ingestion pipeline for one PDF and return timing stats."""
    print(f"\n▶ {pdf.name}")
    t0 = time.perf_counter()
    markdown = convert_pdf(pdf, reconvert)
    t1 = time.perf_counter()
    chunks = chunk_markdown(markdown, source=pdf.name)
    if not chunks:
        raise ValueError(f"No text could be extracted from {pdf.name}")
    sizes = [len(c.page_content) for c in chunks]
    print(f"  ✔ {len(chunks)} chunks (avg {sum(sizes) // len(sizes)} chars, max {max(sizes)})")

    # Save the chunks so you can inspect exactly what was embedded.
    preview = config.MARKDOWN_DIR / f"{pdf.stem}.chunks.jsonl"
    with preview.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps({"metadata": c.metadata, "text": c.page_content}, ensure_ascii=False) + "\n")

    t2 = time.perf_counter()
    ingest_chunks(vs, chunks, source=pdf.name)
    t3 = time.perf_counter()
    return {
        "source": pdf.name,
        "markdown_chars": len(markdown),
        "chunks": len(chunks),
        "conversion_ms": round((t1 - t0) * 1000),
        "embedding_ms": round((t3 - t2) * 1000),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdfs", nargs="*", type=Path, help="PDF files (default: every *.pdf in data/)")
    ap.add_argument("--reset", action="store_true", help="delete the whole collection before ingesting")
    ap.add_argument("--reconvert", action="store_true", help="re-run Docling even if Markdown is cached")
    args = ap.parse_args()

    pdfs = args.pdfs or sorted(config.DATA_DIR.glob("*.pdf"))
    if not pdfs:
        raise SystemExit(f"No PDFs found. Put them in {config.DATA_DIR}")
    check_ollama(config.EMBED_MODEL)

    client = get_chroma_client()
    if args.reset:
        try:
            client.delete_collection(config.COLLECTION)
            print(f"✖ collection '{config.COLLECTION}' deleted")
        except Exception:
            pass
    vs = get_vectorstore(client)

    for pdf in pdfs:
        ingest_pdf(pdf, vs, args.reconvert)

    print(f"\n✔ Done. Collection '{config.COLLECTION}' now holds {vs._collection.count()} vectors "
          f"in {config.CHROMA_DIR.relative_to(config.ROOT)}/")


if __name__ == "__main__":
    main()
