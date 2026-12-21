"""Popularity baseline using a Bayesian (damped) average rating."""
import pandas as pd


class PopularityRecommender:
    def __init__(self, min_votes: int = 20):
        self.min_votes = min_votes
        self.scores: dict[int, float] = {}

    def fit(self, ratings: pd.DataFrame):
        g = ratings.groupby("movieId")["rating"].agg(["mean", "count"])
        global_mean = ratings["rating"].mean()
        v, m = g["count"], self.min_votes
        weighted = (v / (v + m)) * g["mean"] + (m / (v + m)) * global_mean
        self.scores = weighted.to_dict()
        return self

    def recommend(self, user_id=None, k: int = 10, exclude=None):
        exclude = set(exclude or [])
        ranked = sorted(self.scores.items(), key=lambda x: x[1], reverse=True)
        return [(m, s) for m, s in ranked if m not in exclude][:k]
