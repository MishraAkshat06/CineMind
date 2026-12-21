"""Compare Popularity, CF (SVD), RAG-only, Hybrid (RAG candidates), and Hybrid (union).

Usage: python -m src.ml.eval_hybrid
"""
import pandas as pd

from src import config
from src.ml.baselines import PopularityRecommender
from src.ml.cf import SVDRecommender
from src.ml.evaluate import evaluate, holdout_split
from src.rag.retriever import Retriever
from src.ranker import hybrid_rank

WEIGHT_GRID = [
    {"cf": 0.5, "semantic": 0.4, "popularity": 0.1},
    {"cf": 0.6, "semantic": 0.3, "popularity": 0.1},
    {"cf": 0.7, "semantic": 0.2, "popularity": 0.1},
    {"cf": 0.5, "semantic": 0.3, "popularity": 0.2},
    {"cf": 0.4, "semantic": 0.4, "popularity": 0.2},
    {"cf": 0.3, "semantic": 0.5, "popularity": 0.2},
]


def build_user_queries(train: pd.DataFrame, movies: pd.DataFrame) -> dict[int, str]:
    """Build a natural-language query from each user's top-rated training movies."""
    meta = movies.set_index("movieId")
    queries: dict[int, str] = {}
    for user_id, grp in train.groupby("userId"):
        top = grp.sort_values("rating", ascending=False).head(3)
        titles = [str(meta.loc[m, "title"]) for m in top["movieId"] if m in meta.index]
        genres = []
        for m in top["movieId"]:
            if m in meta.index:
                genres.extend([g.strip() for g in str(meta.loc[m, "genres"]).split(",") if g.strip()])
        top_genres = ", ".join(dict.fromkeys(genres[:4]))
        queries[int(user_id)] = f"movies similar to {', '.join(titles)}; genres: {top_genres}"
    return queries


def precompute_rag(retriever: Retriever, queries: dict[int, str], train_seen: dict[int, set], top_n: int = 40) -> dict[int, dict[int, float]]:
    """Batch-encode user queries and retrieve top_n unseen candidates per user."""
    user_ids = list(queries.keys())
    texts = [queries[u] for u in user_ids]
    embs = retriever.model.encode(texts, batch_size=64, normalize_embeddings=True).astype("float32")
    fetch = min(len(retriever.ids), max(top_n * 3, 150))
    scores, idxs = retriever.index.search(embs, fetch)

    rag_cache: dict[int, dict[int, float]] = {}
    for row_idx, user_id in enumerate(user_ids):
        seen = train_seen.get(user_id, set())
        hits: dict[int, float] = {}
        for sc, idx in zip(scores[row_idx], idxs[row_idx]):
            if idx < 0:
                continue
            mid = retriever.ids[idx]
            if mid not in seen:
                hits[mid] = float(sc)
                if len(hits) == top_n:
                    break
        rag_cache[user_id] = hits
    return rag_cache


def _tune_weights(label: str, make_fn, train_sub: pd.DataFrame, val: pd.DataFrame, k: int) -> tuple[dict, float]:
    best_w, best_ndcg = WEIGHT_GRID[0], -1.0
    for w in WEIGHT_GRID:
        m = evaluate(make_fn(w), train_sub, val, k)
        print(f"Val {label} {w} -> NDCG@{k}={m[f'ndcg@{k}']:.4f}")
        if m[f"ndcg@{k}"] > best_ndcg:
            best_ndcg = m[f"ndcg@{k}"]
            best_w = w
    return best_w, best_ndcg


def main(k: int = 10):
    ratings = pd.read_csv(config.RATINGS_PATH)
    movies = pd.read_csv(config.MOVIES_ENRICHED_PATH).fillna({"genres": "", "title": ""})
    train_full, test = holdout_split(ratings, test_ratio=0.2)
    train_sub, val = holdout_split(train_full, test_ratio=0.125)

    retriever = Retriever(movies)

    # 1. Tune weights on validation split only
    pop_val = PopularityRecommender().fit(train_sub)
    svd_val = SVDRecommender(n_factors=50).fit(train_sub)
    val_seen = train_sub.groupby("userId")["movieId"].apply(set).to_dict()
    val_rag = precompute_rag(retriever, build_user_queries(train_sub, movies), val_seen, top_n=40)
    val_cf_top = {u: dict(svd_val.recommend(u, k=100)) for u in val_seen}

    def make_rag_val(w):
        def _fn(u, kk, ex):
            sem = val_rag.get(u, {})
            cf = {m: s for m, s in svd_val.score_all(u).items() if m in sem}
            pop_s = {m: pop_val.scores.get(m, 0.0) for m in sem}
            return hybrid_rank(cf=cf, semantic=sem, popularity=pop_s, weights=w, exclude=ex, k=kk)
        return _fn

    def make_union_val(w):
        def _fn(u, kk, ex):
            sem = val_rag.get(u, {})
            cf = val_cf_top.get(u, {})
            union_ids = set(cf) | set(sem)
            pop_s = {m: pop_val.scores.get(m, 0.0) for m in union_ids}
            return hybrid_rank(
                cf=cf, semantic=sem, popularity=pop_s, weights=w, exclude=ex, k=kk, union_candidates=True
            )
        return _fn

    best_w_rag, best_val_rag = _tune_weights("Hybrid (RAG candidates)", make_rag_val, train_sub, val, k)
    best_w_union, best_val_union = _tune_weights("Hybrid (union)", make_union_val, train_sub, val, k)

    # 2. Final evaluation on untouched test split
    pop = PopularityRecommender().fit(train_full)
    svd = SVDRecommender(n_factors=50).fit(train_full)
    train_seen = train_full.groupby("userId")["movieId"].apply(set).to_dict()
    test_rag = precompute_rag(retriever, build_user_queries(train_full, movies), train_seen, top_n=40)
    test_cf_top = {u: dict(svd.recommend(u, k=100)) for u in train_seen}

    def rag_only(u, kk, ex):
        hits = [(m, s) for m, s in test_rag.get(u, {}).items() if m not in ex]
        return sorted(hits, key=lambda x: x[1], reverse=True)[:kk]

    def hybrid_rag_cand(u, kk, ex):
        sem = test_rag.get(u, {})
        cf = {m: s for m, s in svd.score_all(u).items() if m in sem}
        pop_s = {m: pop.scores.get(m, 0.0) for m in sem}
        return hybrid_rank(cf=cf, semantic=sem, popularity=pop_s, weights=best_w_rag, exclude=ex, k=kk)

    def hybrid_union(u, kk, ex):
        sem = test_rag.get(u, {})
        cf = test_cf_top.get(u, {})
        union_ids = set(cf) | set(sem)
        pop_s = {m: pop.scores.get(m, 0.0) for m in union_ids}
        return hybrid_rank(
            cf=cf, semantic=sem, popularity=pop_s, weights=best_w_union, exclude=ex, k=kk, union_candidates=True
        )

    results = {
        "Popularity": evaluate(lambda u, kk, ex: pop.recommend(u, kk, ex), train_full, test, k),
        "CF (SVD, n=50)": evaluate(lambda u, kk, ex: svd.recommend(u, kk, ex), train_full, test, k),
        "RAG only": evaluate(rag_only, train_full, test, k),
        "Hybrid (RAG candidates)": evaluate(hybrid_rag_cand, train_full, test, k),
        "Hybrid (union)": evaluate(hybrid_union, train_full, test, k),
    }
    table = pd.DataFrame(results).T
    print(f"\nBest Hybrid (RAG candidates) weights (val NDCG@{k}={best_val_rag:.4f}): {best_w_rag}")
    print(f"Best Hybrid (union) weights (val NDCG@{k}={best_val_union:.4f}): {best_w_union}")
    print("\nTest Set Comparison:")
    print(table.to_string(float_format=lambda x: f"{x:.4f}"))
    table.to_csv(config.DATA_PROCESSED / "hybrid_results.csv")


if __name__ == "__main__":
    main()
