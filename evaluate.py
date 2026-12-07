"""EVALUATION: run questions with known answers and score retrieval + generation.

    python evaluate.py                    # retrieval + LLM answers
    python evaluate.py --retrieval-only   # fast: only checks the vector search
    python evaluate.py --mode vector      # compare: vector | mmr | hybrid

Retrieval hit = the expected MADDE is among the retrieved chunks.
Answer hit    = every expected keyword appears in the LLM's answer.
"""
from __future__ import annotations

import argparse
import re

import config
from rag_core import build_messages, check_ollama, final_answer, get_llm, get_vectorstore, retrieve

# (question, expected article, keywords that must appear in the answer)
TESTS = [
    ("Bir dersten başarılı sayılmak için harf notu en az ne olmalıdır?", "MADDE 16", ["DD"]),
    ("Teorik derslerde devam zorunluluğu yüzde kaçtır?", "MADDE 14", ["70"]),
    ("Uygulamalı derslerde devam zorunluluğu yüzde kaçtır?", "MADDE 14", ["80"]),
    ("Üst sınıftan ders alabilmek için genel ağırlıklı not ortalaması en az kaç olmalıdır?", "MADDE 7", ["3.00"]),
    ("Bir yarıyıl en az kaç haftadır?", "MADDE 11", ["14"]),
    ("Derslerin öğretim dili nedir?", "MADDE 13", ["Türkç"]),  # accepts Türkçe / Türkçedir
    ("Sınav sonuçlarına kaç iş günü içinde itiraz edilebilir?", "MADDE 19", ["5"]),
    ("Yüksek onur öğrencisi olmak için dönem not ortalaması en az kaç olmalıdır?", "MADDE 21", ["3.50"]),
    ("FF notunun katsayısı nedir?", "MADDE 16", ["0.00"]),
    ("What grade means a student failed due to absence?", "MADDE 16", ["DZ"]),
    ("Dönem not ortalaması (DNO) nasıl hesaplanır?", "MADDE 17", ["AKTS"]),
]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace(",", ".")).casefold()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--k", type=int, default=config.TOP_K)
    ap.add_argument("--mode", choices=["hybrid", "vector", "mmr"], default=config.RETRIEVAL_MODE)
    ap.add_argument("--retrieval-only", action="store_true")
    args = ap.parse_args()

    check_ollama(config.EMBED_MODEL, *([] if args.retrieval_only else [config.LLM_MODEL]))
    vs = get_vectorstore()
    llm = None if args.retrieval_only else get_llm()

    r_hits = a_hits = 0
    for i, (q, article, keywords) in enumerate(TESTS, 1):
        hits = retrieve(vs, q, k=args.k, mode=args.mode)
        ranks = [n for n, h in enumerate(hits, 1)
                 if article in [a.strip() for a in h.doc.metadata.get("articles", "").split(",")]]
        r_ok = bool(ranks)
        r_hits += r_ok
        line = f"{i:>2}. {'✔' if r_ok else '✖'} retrieval (rank {ranks[0] if ranks else '-'})"

        if llm:
            answer = final_answer(llm.invoke(build_messages(q, hits)).content)
            a_ok = all(norm(kw) in norm(answer) for kw in keywords)
            a_hits += a_ok
            line += f"  {'✔' if a_ok else '✖'} answer"
        print(f"{line}  │ {q}")
        if llm:
            print(f"      → {answer[:220]}")

    n = len(TESTS)
    print(f"\nRetrieval hit-rate @k={args.k} ({args.mode}): {r_hits}/{n} = {r_hits / n:.0%}")
    if llm:
        print(f"Answer accuracy:                  {a_hits}/{n} = {a_hits / n:.0%}")


if __name__ == "__main__":
    main()
