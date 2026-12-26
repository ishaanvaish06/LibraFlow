"""Empirical DSA scaling benchmark for Trie and InvertedIndex."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from libflow.core.factory import BookFactory
from libflow.dsa.inverted_index import InvertedIndex
from libflow.dsa.trie import AutocompleteTrie

RESULTS_DIR = Path(__file__).resolve().parent / "results"


def run_scaling(sizes: list[int] | None = None) -> list[dict]:
    sizes = sizes or [100, 1000, 5000]
    results = []
    for n in sizes:
        trie = AutocompleteTrie()
        idx = InvertedIndex()
        t0 = time.perf_counter()
        for i in range(n):
            title = f"Distributed Systems Volume {i}"
            isbn = f"ISBN-{i:06d}"
            trie.insert(title, isbn, title)
            idx.index_book(BookFactory.create_book(format_type="physical", isbn=isbn, title=title, author=f"Author {i % 50}", category="CS", tags=["systems"]))
        insert_ms = (time.perf_counter() - t0) * 1000

        t1 = time.perf_counter()
        for _ in range(100):
            trie.search_prefix("Distributed Systems Volume 1", limit=10)
            idx.search(query="Distributed", category="CS")
        query_ms = ((time.perf_counter() - t1) * 1000) / 100

        results.append({
            "n": n,
            "insert_total_ms": round(insert_ms, 2),
            "avg_query_ms": round(query_ms, 4),
        })
    return results


if __name__ == "__main__":
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    data = run_scaling()
    (RESULTS_DIR / "dsa_scaling.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))
