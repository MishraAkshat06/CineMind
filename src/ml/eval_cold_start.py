"""Cold-start evaluation: hide all training ratings for 10% of movies.

CF cannot recommend unseen items; RAG and Hybrid can.
Usage: python -m src.ml.eval_cold_start
"""
import numpy as np
import pandas as pd

from src import config
from src.ml.baselines import PopularityRecommender
from src.ml.cf import SVDRecommender
from src.ml.eval_hybrid import build_user_queries, precompute_rag
from src.ml.evaluate import holdout_split, recall_at_k
from src.rag.retriever import Retriever
from src.ranker import hybrid_rank


def main(k: int = 10, cold_frac: float = 0.1, threshold: float = 4.0):
    ratings = pd.read_csv(config.RATINGS_PATH)
    movies = pd.read_csv(config.MOVIES_ENRICHED_PATH).fillna({"genres": "", "title": ""})
    train, test = holdout_split(ratings, test_ratio=0.2)

    rng = np.random.default_rng(config.RANDOM_SEED)
    all_movies = ratings["movieId"].unique()
    cold_movies = set(rng.choice(all_movies, size=int(len(all_movies) * cold_frac), replace=False).tolist())

    # Remove all ratings for cold-start movies from training
    train_cold = train[~train["movieId"].isin(cold_movies)].copy()
    test_cold = test[(test["movieId"].isin(cold_movies)) & (test["rating"] >= threshold)]
    relevant = test_cold.groupby("userId")["movieId"].apply(set).to_dict()

    pop = PopularityRecommender().fit(train_cold)
    svd = SVDRecommender(n_factors=50).fit(train_cold)
    retriever = Retriever(movies)
    train_seen = train_cold.groupby("userId")["movieId"].apply(set).to_dict()
    queries = build_user_queries(train_cold, movies)
    rag_cache = precompute_rag(retriever, queries, train_seen, top_n=40)
    cf_top = {u: dict(svd.recommend(u, k=100)) for u in train_seen}

    def run_eval(rec_fn):
        recalls = []
        for u, rel in relevant.items():
            recs = [m for m, _ in rec_fn(u, k, train_seen.get(u, set()))]
            recalls.append(recall_at_k(recs, rel, k))
        return float(np.mean(recalls)) if recalls else 0.0

    def hybrid_rag_cand(u, kk, ex):
        sem = rag_cache.get(u, {})
        cf = {m: s for m, s in svd.score_all(u).items() if m in sem}
        pop_s = {m: pop.scores.get(m, 0.0) for m in sem}
        return hybrid_rank(cf=cf, semantic=sem, popularity=pop_s, exclude=ex, k=kk)

    def hybrid_union(u, kk, ex):
        sem = rag_cache.get(u, {})
        cf = cf_top.get(u, {})
        union_ids = set(cf) | set(sem)
        pop_s = {m: pop.scores.get(m, 0.0) for m in union_ids}
        return hybrid_rank(
            cf=cf, semantic=sem, popularity=pop_s, exclude=ex, k=kk, union_candidates=True
        )

    rows = {
        "Popularity": run_eval(lambda u, kk, ex: pop.recommend(u, kk, ex)),
        "CF (SVD, n=50)": run_eval(lambda u, kk, ex: svd.recommend(u, kk, ex)),
        "RAG only": run_eval(lambda u, kk, ex: sorted(
            [(m, s) for m, s in rag_cache.get(u, {}).items() if m not in ex],
            key=lambda x: x[1], reverse=True
        )[:kk]),
        "Hybrid (RAG candidates)": run_eval(hybrid_rag_cand),
        "Hybrid (union)": run_eval(hybrid_union),
    }

    df = pd.DataFrame(
        [{"cold_start_recall@10": v, "cold_movies": len(cold_movies), "users_evaluated": len(relevant)} for v in rows.values()],
        index=rows.keys(),
    )
    print(df.to_string(float_format=lambda x: f"{x:.4f}"))
    df.to_csv(config.DATA_PROCESSED / "cold_start_results.csv")


if __name__ == "__main__":
    main()
