import faiss
import numpy as np
import pandas as pd

from src.rag.retriever import Retriever


class _DummyModel:
    def encode(self, texts, normalize_embeddings=True):
        return np.array([[1.0, 0.0]], dtype="float32")


def _make_retriever():
    movies = pd.DataFrame([
        {"movieId": 1, "title": "Short Sci-Fi (2020)", "genres": "Sci-Fi, Action", "year": 2020, "runtime": 95, "language": "en"},
        {"movieId": 2, "title": "Long Drama (2021)", "genres": "Drama", "year": 2021, "runtime": 155, "language": "en"},
        {"movieId": 3, "title": "Hindi Comedy (2018)", "genres": "Comedy", "year": 2018, "runtime": 110, "language": "hi"},
        {"movieId": 4, "title": "Missing Meta", "genres": "Sci-Fi", "year": None, "runtime": 0, "language": ""},
    ])
    ret = Retriever(movies=movies, load_resources=False)
    index = faiss.IndexFlatIP(2)
    vecs = np.array([[1.0, 0.0], [0.9, 0.1], [0.8, 0.2], [0.95, 0.05]], dtype="float32")
    index.add(vecs)
    ret.index = index
    ret.ids = [1, 2, 3, 4]
    ret.model = _DummyModel()
    return ret


def test_strict_filters_exclude_missing_and_violating():
    ret = _make_retriever()
    # max_runtime=120 must exclude movie 2 (155m) AND movie 4 (runtime=0)
    res = ret.search("space", k=5, filters={"max_runtime": 120})
    assert [m for m, _ in res] == [1, 3]

    # year_min=2019 must exclude movie 3 (2018) AND movie 4 (year=NaN)
    res_yr = ret.search("space", k=5, filters={"year_min": 2019})
    assert [m for m, _ in res_yr] == [1, 2]


def test_language_genre_and_exclude():
    ret = _make_retriever()
    assert [m for m, _ in ret.search("funny", k=5, filters={"language": "hi"})] == [3]
    assert [m for m, _ in ret.search("space", k=5, filters={"genre": "sci-fi"})] == [1, 4]
    assert [m for m, _ in ret.search("space", k=5, exclude={1, 4})] == [2, 3]
