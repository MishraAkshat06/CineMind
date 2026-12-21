"""Ranking metrics and a simple per-user holdout evaluation."""
import math

import numpy as np
import pandas as pd

from src import config


def precision_at_k(recommended: list, relevant: set, k: int) -> float:
    if k == 0:
        return 0.0
    return len(set(recommended[:k]) & relevant) / k


def recall_at_k(recommended: list, relevant: set, k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(recommended[:k]) & relevant) / len(relevant)


def ndcg_at_k(recommended: list, relevant: set, k: int) -> float:
    dcg = sum(1 / math.log2(i + 2) for i, m in enumerate(recommended[:k]) if m in relevant)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def holdout_split(ratings: pd.DataFrame, test_ratio: float = 0.2):
    """Randomly hold out a fraction of each user's ratings for testing."""
    rng = np.random.default_rng(config.RANDOM_SEED)
    mask = rng.random(len(ratings)) < test_ratio
    return ratings[~mask].copy(), ratings[mask].copy()


def evaluate(recommend_fn, train: pd.DataFrame, test: pd.DataFrame, k: int = 10, threshold: float = 4.0):
    """recommend_fn(user_id, k, exclude) -> list of (movie_id, score).
    A test movie counts as relevant if the user rated it >= threshold."""
    train_seen = train.groupby("userId")["movieId"].apply(set).to_dict()
    relevant = test[test["rating"] >= threshold].groupby("userId")["movieId"].apply(set).to_dict()

    p, r, n = [], [], []
    for user_id, rel in relevant.items():
        recs = recommend_fn(user_id, k, train_seen.get(user_id, set()))
        ids = [m for m, _ in recs]
        p.append(precision_at_k(ids, rel, k))
        r.append(recall_at_k(ids, rel, k))
        n.append(ndcg_at_k(ids, rel, k))
    return {
        f"precision@{k}": float(np.mean(p)) if p else 0.0,
        f"recall@{k}": float(np.mean(r)) if r else 0.0,
        f"ndcg@{k}": float(np.mean(n)) if n else 0.0,
        "users_evaluated": len(p),
    }
