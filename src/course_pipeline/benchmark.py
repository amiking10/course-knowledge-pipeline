"""Measure local page retrieval against author-reviewed evidence groups."""
from __future__ import annotations
import json
from statistics import median, mean
from time import perf_counter
from pathlib import Path
from .prepared_retrieval import PreparedRetrievalIndex
from .core import Store


def score(case, hits):
    """Each required group is satisfied by any member. Flat expected means all for coverage."""
    groups = case.get("required_groups")
    if groups is None:
        groups = [[p] for p in case["expected"]]
    if not groups or any(not g for g in groups):
        raise ValueError("Provide at least one page per evidence group")
    targets = [{(p["source"], int(p["page"])) for p in group} for group in groups]
    actual = [(h["source"], h["page"]) for h in hits]
    expected = set.union(*targets)
    first = next((i for i, hit in enumerate(actual, 1) if hit in expected), None)
    missing = [sorted(group) for group in targets if group.isdisjoint(actual)]
    return {"question": case["question"], "hit": first is not None, "rank": first,
            "top": actual[:3], "recall": 1 - len(missing) / len(targets),
            "complete": not missing, "missing": missing,
            "excerpt_chars": sum(len(h.get("excerpt", "")) for h in hits)}


def evaluate(store: Store, dataset: Path, k: int = 5, *, search=None) -> dict:
    cases = json.loads(Path(dataset).read_text(encoding="utf-8"))
    if not cases or k < 1:
        raise ValueError("Benchmark dataset cannot be empty and k must be positive")
    started = perf_counter()
    if search is None:
        search = PreparedRetrievalIndex(store).search
    build_ms = (perf_counter() - started) * 1000
    timings, results = [], []
    for case in cases:
        started = perf_counter()
        hits = search(case["question"], limit=k)
        timings.append((perf_counter() - started) * 1000)
        results.append(score(case, hits))
    return {"count": len(cases), "k": k, "cases": results,
            "hit_at_k": mean(r["hit"] for r in results),
            "recall_at_k": mean(r["recall"] for r in results),
            "complete_evidence_at_k": mean(r["complete"] for r in results),
            "mean_excerpt_chars": mean(r["excerpt_chars"] for r in results),
            "mrr": mean(1 / r["rank"] if r["rank"] else 0 for r in results),
            "index_build_ms": round(build_ms, 3),
            "median_search_ms": round(median(timings), 3)}
