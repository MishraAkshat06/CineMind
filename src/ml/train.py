"""Train baselines, tune SVD on a validation split, evaluate on test, and save CF model.

Usage: python -m src.ml.train
"""
import pandas as pd

from src import config
from src.ml.baselines import PopularityRecommender
from src.ml.cf import SVDRecommender
from src.ml.content_based import ContentBasedRecommender
from src.ml.evaluate import evaluate, holdout_split


def main(k: int = 10, factor_grid: tuple[int, ...] = (20, 50, 100)):
    ratings = pd.read_csv(config.RATINGS_PATH)
    movies = pd.read_csv(config.MOVIES_ENRICHED_PATH)
    train_full, test = holdout_split(ratings, test_ratio=0.2)
    train_sub, val = holdout_split(train_full, test_ratio=0.125)

    # Tune n_factors on validation split only (never touch test during tuning)
    best_n, best_val_ndcg = factor_grid[0], -1.0
    for n_factors in factor_grid:
        svd_val = SVDRecommender(n_factors=n_factors).fit(train_sub)
        val_metrics = evaluate(lambda u, kk, ex, m=svd_val: m.recommend(u, kk, ex), train_sub, val, k)
        print(f"Val SVD (n={n_factors}): NDCG@{k}={val_metrics[f'ndcg@{k}']:.4f}")
        if val_metrics[f"ndcg@{k}"] > best_val_ndcg:
            best_val_ndcg = val_metrics[f"ndcg@{k}"]
            best_n = n_factors

    pop = PopularityRecommender().fit(train_full)
    svd = SVDRecommender(n_factors=best_n).fit(train_full)
    cb = ContentBasedRecommender().fit(train_full, movies)

    results = {
        "Popularity": evaluate(lambda u, kk, ex: pop.recommend(u, kk, ex), train_full, test, k),
        f"SVD (CF, n={best_n})": evaluate(lambda u, kk, ex: svd.recommend(u, kk, ex), train_full, test, k),
        "Content-Based (TF-IDF)": evaluate(lambda u, kk, ex: cb.recommend(u, kk, ex), train_full, test, k),
    }
    table = pd.DataFrame(results).T
    print("\nTest Set Results:")
    print(table.to_string(float_format=lambda x: f"{x:.4f}"))
    table.to_csv(config.DATA_PROCESSED / "ml_results.csv")

    # Final model uses all data with the validation-tuned n_factors
    SVDRecommender(n_factors=best_n).fit(ratings).save()
    print(f"Best SVD n_factors={best_n} (val NDCG@{k}={best_val_ndcg:.4f})")
    print(f"Saved CF model to {config.CF_MODEL_PATH}")


if __name__ == "__main__":
    main()
