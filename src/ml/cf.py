"""Collaborative filtering with truncated SVD (matrix factorization)."""
import pickle

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD

from src import config


class SVDRecommender:
    def __init__(self, n_factors: int = 50):
        self.n_factors = n_factors
        self.user_index: dict[int, int] = {}
        self.item_ids: np.ndarray = np.array([])
        self.user_factors = None
        self.item_factors = None
        self.seen: dict[int, set] = {}

    def fit(self, ratings: pd.DataFrame):
        users = ratings["userId"].unique()
        items = ratings["movieId"].unique()
        self.user_index = {u: i for i, u in enumerate(users)}
        item_index = {m: i for i, m in enumerate(items)}
        self.item_ids = items

        # mean-center each user's ratings so SVD learns preferences, not rating habits
        user_mean = ratings.groupby("userId")["rating"].transform("mean")
        centered = ratings["rating"] - user_mean
        rows = ratings["userId"].map(self.user_index)
        cols = ratings["movieId"].map(item_index)
        matrix = csr_matrix((centered, (rows, cols)), shape=(len(users), len(items)))

        k = min(self.n_factors, min(matrix.shape) - 1)
        svd = TruncatedSVD(n_components=k, random_state=config.RANDOM_SEED)
        self.user_factors = svd.fit_transform(matrix)
        self.item_factors = svd.components_.T
        self.seen = ratings.groupby("userId")["movieId"].apply(set).to_dict()
        return self

    def knows_user(self, user_id: int) -> bool:
        return user_id in self.user_index

    def score_all(self, user_id: int) -> dict[int, float]:
        """Raw CF score for every item (empty dict for unknown users)."""
        if not self.knows_user(user_id):
            return {}
        s = self.item_factors @ self.user_factors[self.user_index[user_id]]
        return dict(zip(self.item_ids.tolist(), s.tolist()))

    def score_from_ratings(
        self, ratings: dict[int, float], min_ratings: int = 5
    ) -> dict[int, float]:
        """Fold-in projection for a new web user without retraining SVD."""
        if self.item_factors is None or len(self.item_ids) == 0:
            return {}
        item_index = {int(m): i for i, m in enumerate(self.item_ids.tolist())}
        known = [(item_index[int(m)], float(r)) for m, r in ratings.items() if int(m) in item_index]
        if len(known) < min_ratings:
            return {}
        mean_r = sum(r for _, r in known) / len(known)
        user_vec = np.zeros(self.item_factors.shape[1], dtype=float)
        for idx, r in known:
            user_vec += (r - mean_r) * self.item_factors[idx]
        if np.allclose(user_vec, 0.0, atol=1e-9):
            return {}
        s = self.item_factors @ user_vec
        return dict(zip(self.item_ids.tolist(), s.tolist()))

    def recommend_from_ratings(
        self, ratings: dict[int, float], k: int = 10, exclude=None, min_ratings: int = 5
    ):
        scores = self.score_from_ratings(ratings, min_ratings=min_ratings)
        if not scores:
            return []
        skip = set(exclude or []) | set(int(m) for m in ratings.keys())
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [(m, s) for m, s in ranked if m not in skip][:k]

    def recommend(self, user_id: int, k: int = 10, exclude=None):
        scores = self.score_all(user_id)
        if not scores:
            return []
        skip = set(exclude or []) | self.seen.get(user_id, set())
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [(m, s) for m, s in ranked if m not in skip][:k]

    def save(self, path=None):
        path = path or config.CF_MODEL_PATH
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path=None) -> "SVDRecommender":
        path = path or config.CF_MODEL_PATH
        with open(path, "rb") as f:
            return pickle.load(f)
