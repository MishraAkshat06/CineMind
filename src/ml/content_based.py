"""Content-based recommender using TF-IDF on movie genres and plot overviews."""
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer


class ContentBasedRecommender:
    """Recommends movies similar to a user's liked items via TF-IDF cosine similarity."""

    def __init__(self, min_rating: float = 4.0, max_features: int = 10000):
        self.min_rating = min_rating
        self.max_features = max_features
        self.vectorizer = TfidfVectorizer(
            stop_words="english", max_features=max_features, ngram_range=(1, 2)
        )
        self.item_ids: np.ndarray = np.array([])
        self.item_index: dict[int, int] = {}
        self.item_matrix: csr_matrix | None = None
        self.user_profiles: dict[int, np.ndarray] = {}
        self.seen: dict[int, set] = {}

    def fit(self, ratings: pd.DataFrame, movies: pd.DataFrame):
        df = movies.drop_duplicates("movieId").reset_index(drop=True)
        self.item_ids = df["movieId"].astype(int).to_numpy()
        self.item_index = {int(m): i for i, m in enumerate(self.item_ids)}

        texts = (
            df["genres"].fillna("").astype(str) + " " + df["overview"].fillna("").astype(str)
        ).tolist()
        self.item_matrix = self.vectorizer.fit_transform(texts)
        self.seen = ratings.groupby("userId")["movieId"].apply(set).to_dict()

        self.user_profiles = {}
        for user_id, group in ratings.groupby("userId"):
            liked = group[group["rating"] >= self.min_rating]
            if liked.empty:
                liked = group
            pairs = [
                (self.item_index[int(m)], float(r))
                for m, r in zip(liked["movieId"], liked["rating"])
                if int(m) in self.item_index
            ]
            if not pairs:
                continue
            idxs = [p[0] for p in pairs]
            weights = np.array([p[1] for p in pairs], dtype=np.float32)
            # Weighted sum of L2-normalized item vectors, then re-normalized to unit length
            profile = self.item_matrix[idxs].T.dot(weights)
            norm = np.linalg.norm(profile)
            if norm > 0:
                profile = profile / norm
            self.user_profiles[int(user_id)] = np.asarray(profile, dtype=np.float32)
        return self

    def recommend(self, user_id: int, k: int = 10, exclude=None) -> list[tuple[int, float]]:
        profile = self.user_profiles.get(int(user_id))
        if profile is None or self.item_matrix is None:
            return []
        scores = self.item_matrix.dot(profile)
        skip = set(exclude or []) | self.seen.get(user_id, set())
        order = np.argsort(-scores)
        recs = []
        for idx in order:
            mid = int(self.item_ids[idx])
            if mid not in skip:
                recs.append((mid, float(scores[idx])))
                if len(recs) == k:
                    break
        return recs
