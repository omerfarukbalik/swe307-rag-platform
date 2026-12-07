"""QUERY PIPELINE: question → qwen3 embedding → ChromaDB similarity search → Llama 3.2 → answer.

Usage:
    python query.py                                   # interactive chat
    python query.py "Derslere devam zorunluluğu nedir?" # one question, then exit
    python query.py --k 8 --mode vector --show-context "..."

Interactive commands:  /k <n>   /mode vector|mmr|hybrid   /context   /help   /exit
"""
from __future__ import annotations

import argparse
import time

import config
from rag_core import build_messages, check_ollama, get_llm, get_vectorstore, retrieve

BANNER = f"""
╔══════════════════════════════════════════════════════════════╗
║  SAÜ Yönetmelik RAG  ·  {config.LLM_MODEL:<12} + {config.EMBED_MODEL:<22}║
╚══════════════════════════════════════════════════════════════╝
Ask in Turkish or English. Type /help for commands, /exit to quit.
"""


def ask(vs, llm, question: str, k: int, mode: str, show_context: bool) -> str:
    t0 = time.perf_counter()
    hits = retrieve(vs, question, k=k, mode=mode)
    t_retrieval = time.perf_counter() - t0

    if show_context:
        print("\n── Retrieved context ─────────────────────────────────────")
        for i, h in enumerate(hits, 1):
            print(f"\n[{i}] {h.doc.page_content}")
        print("──────────────────────────────────────────────────────────")

    print("\n🤖 ", end="", flush=True)
    t1 = time.perf_counter()
    answer = ""
    for part in llm.stream(build_messages(question, hits)):  # stream tokens as they arrive
        print(part.content, end="", flush=True)
        answer += part.content
    t_gen = time.perf_counter() - t1

    print("\n\n📚 Sources:")
    for i, h in enumerate(hits, 1):
        score = f"{h.kind} {h.score:.3f}" if h.score is not None else "mmr  "
        print(f"   [{i}] {score}  {h.label}")
    print(f"⏱  retrieval {t_retrieval:.2f}s · generation {t_gen:.1f}s")
    return answer


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="*", help="ask one question and exit")
    ap.add_argument("--k", type=int, default=config.TOP_K, help=f"chunks to retrieve (default {config.TOP_K})")
    ap.add_argument("--mode", choices=["hybrid", "vector", "mmr"], default=config.RETRIEVAL_MODE,
                    help=f"retrieval strategy (default {config.RETRIEVAL_MODE})")
    ap.add_argument("--show-context", action="store_true", help="print the retrieved chunks")
    args = ap.parse_args()

    check_ollama(config.EMBED_MODEL, config.LLM_MODEL)
    vs = get_vectorstore()
    if vs._collection.count() == 0:
        raise SystemExit("✖ The vector DB is empty. Run  python ingest.py  first.")
    llm = get_llm()

    if args.question:
        ask(vs, llm, " ".join(args.question), args.k, args.mode, args.show_context)
        return

    print(BANNER)
    k, mode, show = args.k, args.mode, args.show_context
    while True:
        try:
            q = input("\n❓ ").strip().lstrip("﻿")  # PowerShell pipes may add a BOM
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not q:
            continue
        if q.startswith("/"):
            cmd, *rest = q.split()
            if cmd in ("/exit", "/quit", "/q"):
                break
            elif cmd == "/k" and rest and rest[0].isdigit():
                k = int(rest[0])
                print(f"top-k = {k}")
            elif cmd == "/mode" and rest and rest[0] in ("hybrid", "vector", "mmr"):
                mode = rest[0]
                print(f"retrieval mode = {mode}")
            elif cmd == "/context":
                show = not show
                print(f"show context {'on' if show else 'off'}")
            else:
                print("Commands: /k <n> · /mode vector|mmr|hybrid · /context · /exit")
            continue
        ask(vs, llm, q, k, mode, show)


if __name__ == "__main__":
    main()
