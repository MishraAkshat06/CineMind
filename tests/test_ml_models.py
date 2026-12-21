import pandas as pd

from src.ml.baselines import PopularityRecommender
from src.ml.cf import SVDRecommender
from src.ml.content_based import ContentBasedRecommender


def _sample_data():
    movies = pd.DataFrame([
        {"movieId": 1, "genres": "Sci-Fi, Action", "overview": "space ship stars galaxy mission"},
        {"movieId": 2, "genres": "Sci-Fi, Drama", "overview": "astronaut space station orbit earth"},
        {"movieId": 3, "genres": "Comedy, Romance", "overview": "wedding funny love couple dinner"},
        {"movieId": 4, "genres": "Comedy", "overview": "standup joke laugh party friends"},
        {"movieId": 5, "genres": "Horror", "overview": "haunted house ghost dark night"},
    ])
    ratings = pd.DataFrame([
        {"userId": 1, "movieId": 1, "rating": 5.0},
        {"userId": 1, "movieId": 3, "rating": 1.0},
        {"userId": 2, "movieId": 3, "rating": 5.0},
        {"userId": 2, "movieId": 4, "rating": 4.5},
        {"userId": 3, "movieId": 1, "rating": 4.5},
        {"userId": 3, "movieId": 2, "rating": 5.0},
    ])
    return ratings, movies


def test_popularity_excludes_seen():
    ratings, _ = _sample_data()
    pop = PopularityRecommender(min_votes=1).fit(ratings)
    recs = pop.recommend(user_id=1, k=5, exclude={1, 2})
    ids = {m for m, _ in recs}
    assert 1 not in ids and 2 not in ids
    assert len(recs) == 2


def test_svd_known_and_unknown_user():
    ratings, _ = _sample_data()
    svd = SVDRecommender(n_factors=2).fit(ratings)
    assert svd.knows_user(1)
    assert not svd.knows_user(999)
    assert svd.recommend(999, k=5) == []
    recs = svd.recommend(1, k=5)
    assert all(m not in {1, 3} for m, _ in recs)


def test_content_based_prefers_matching_genre_and_plot():
    ratings, movies = _sample_data()
    cb = ContentBasedRecommender().fit(ratings, movies)
    recs = cb.recommend(user_id=1, k=3)
    assert recs[0][0] == 2  # Sci-Fi space movie matches user 1's 5.0 rating on movie 1
    assert all(m not in {1, 3} for m, _ in recs)
    assert cb.recommend(user_id=999, k=3) == []
