"""Hybrid ranker: combines CF, semantic and popularity scores.

The LLM never touches these numbers; ranking is pure code.
"""
from src import config


def minmax(scores: dict) -> dict:
    if not scores:
        return {}
    lo, hi = min(scores.values()), max(scores.values())
    if hi == lo:
        return {k: 1.0 for k in scores}
    return {k: (v - lo) / (hi - lo) for k, v in scores.items()}


def hybrid_rank(
    cf=None,
    semantic=None,
    popularity=None,
    weights=None,
    exclude=None,
    k: int = 10,
    union_candidates: bool = False,
):
    """Each input is {movie_id: raw_score}. Missing components are ignored and
    the remaining weights are re-normalised. Candidates come from `semantic`
    when given unless `union_candidates=True` (union of all active components)."""
    weights = weights or config.WEIGHTS
    exclude = set(exclude or [])
    components = {"cf": minmax(cf or {}), "semantic": minmax(semantic or {}), "popularity": minmax(popularity or {})}
    active = {name: s for name, s in components.items() if s}
    if not active:
        return []

    total_w = sum(weights[n] for n in active) or 1.0
    if semantic is not None and not union_candidates:
        candidates = set(components["semantic"])
    else:
        candidates = set().union(*[set(s) for s in active.values()])
    candidates -= exclude

    ranked = []
    for movie_id in candidates:
        score = sum(weights[n] / total_w * active[n].get(movie_id, 0.0) for n in active)
        ranked.append((movie_id, score))
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked[:k]
