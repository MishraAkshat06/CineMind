import pandas as pd

from src import config
from src.agent.tools import ToolBox
from src.ml.baselines import PopularityRecommender


class _DummyCF:
    def score_all(self, user_id: int):
        return {1: 0.9, 2: 0.8, 3: 0.4} if user_id == 1 else {}

    def recommend(self, user_id: int, k: int = 10, exclude=None):
        if user_id != 1:
            return []
        ex = set(exclude or [])
        return [(m, s) for m, s in [(2, 0.8), (3, 0.4), (1, 0.9)] if m not in ex][:k]


class _DummyRetriever:
    def search(self, query: str, k: int = 40, filters=None, exclude=None):
        ex = set(exclude or [])
        hits = [(2, 0.95), (3, 0.85), (1, 0.70)]
        if filters and filters.get("max_runtime") is not None:
            hits = [(2, 0.95)]
        return [(m, s) for m, s in hits if m not in ex][:k]


def _make_toolbox(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FEEDBACK_PATH", tmp_path / "feedback.json")
    tb = ToolBox.__new__(ToolBox)
    tb.movies = pd.DataFrame([
        {
            "movieId": 1, "title": "Movie One (2010)", "year": 2010, "genres": "Action",
            "overview": "Plot 1", "runtime": 130, "avg_rating": 4.5, "poster_path": "/p1.jpg", "cast": "Actor A",
        },
        {
            "movieId": 2, "title": "Movie Two (2020)", "year": 2020, "genres": "Comedy",
            "overview": "Plot 2", "runtime": 95, "avg_rating": 4.0, "poster_path": "/p2.jpg", "cast": "Actor B",
        },
        {
            "movieId": 3, "title": "Movie Three (2015)", "year": 2015, "genres": "Drama",
            "overview": "Plot 3", "runtime": 140, "avg_rating": 3.5, "poster_path": "/p3.jpg", "cast": "Actor C",
        },
    ])
    tb.meta = tb.movies.set_index("movieId")
    tb.ratings = pd.DataFrame([
        {"userId": 1, "movieId": 1, "rating": 5.0},
        {"userId": 2, "movieId": 2, "rating": 4.0},
    ])
    tb.cf = _DummyCF()
    tb.pop = PopularityRecommender(min_votes=1).fit(tb.ratings)
    tb._retriever = _DummyRetriever()
    tb.feedback = {}
    return tb


def test_all_five_tools_and_feedback_exclusion(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)

    # 1. search_movies with string filter coercion
    res = tb.call("search_movies", {"query": "funny", "filters": {"max_runtime": "100"}}, user_id=1)
    assert [m["movie_id"] for m in res["movies"]] == [2]

    # 2. get_recommendations (known user vs unknown user popularity fallback)
    known = tb.call("get_recommendations", {"k": 2}, user_id=1)
    assert all(m["movie_id"] != 1 for m in known["movies"])
    unknown = tb.call("get_recommendations", {"k": 2}, user_id=999)
    assert "note" in unknown and len(unknown["movies"]) == 2

    # 3. get_movie_details
    details = tb.call("get_movie_details", {"movie_id": 2}, user_id=1)
    assert details["movies"][0]["cast"] == "Actor B"
    assert "error" in tb.call("get_movie_details", {"movie_id": 9999}, user_id=1)

    # 4. save_feedback excludes disliked movie on subsequent recs
    fb = tb.call("save_feedback", {"movie_id": 2, "liked": False}, user_id=1)
    assert fb["status"] == "saved"
    after = tb.call("get_recommendations", {"k": 5}, user_id=1)
    assert all(m["movie_id"] != 2 for m in after["movies"])

    # 5. get_user_history
    hist = tb.call("get_user_history", {"k": 5}, user_id=1)
    assert [m["movie_id"] for m in hist["movies"]] == [1]


def test_toolbox_never_crashes_on_bad_tool_or_args(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    assert "error" in tb.call("nonexistent_tool", {}, user_id=1)
    assert "error" in tb.call("search_movies", {}, user_id=1)  # missing required 'query'
