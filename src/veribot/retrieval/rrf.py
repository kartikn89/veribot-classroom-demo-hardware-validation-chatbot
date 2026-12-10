"""Reciprocal Rank Fusion: score(d) = sum over lists of 1 / (k + rank_in_list), rank from 1.

A document absent from a list contributes 0 for that list. Ties are broken by the stable
key (source_type, source_id) ascending so results are deterministic (T-RETR-01).
"""
from __future__ import annotations

from typing import Hashable, Mapping, Sequence

DEFAULT_K = 60


def rrf_fuse(ranked_lists: Mapping[str, Sequence[Hashable]], k: int = DEFAULT_K) -> list[dict]:
    scores: dict = {}
    ranks: dict = {}
    for name, items in ranked_lists.items():
        seen = set()
        pos = 0
        for item in items:
            if item in seen:          # a repeated id keeps its best (first) rank only
                continue
            seen.add(item)
            pos += 1
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + pos)
            ranks.setdefault(item, {})[name] = pos
    ordered = sorted(scores, key=lambda i: (-scores[i], i))
    return [{"id": i, "score": scores[i], "ranks": ranks[i]} for i in ordered]
