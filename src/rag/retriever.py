"""Semantic retriever over the FAISS index with strict metadata filtering."""
import json

import faiss
import numpy as np
import pandas as pd
import requests

from src import config

HF_INFERENCE_URL = "https://router.huggingface.co/hf-inference/models/{model}/pipeline/feature-extraction"


class Retriever:
    def __init__(self, movies: pd.DataFrame | None = None, load_resources: bool = True):
        if movies is None:
            movies = pd.read_csv(config.MOVIES_ENRICHED_PATH)
        self.movies = movies.copy()
        for col in ("genres", "language", "overview", "cast", "keywords", "title"):
            if col in self.movies.columns:
                self.movies[col] = self.movies[col].fillna("").astype(str)
        for col in ("year", "runtime"):
            if col in self.movies.columns:
                self.movies[col] = pd.to_numeric(self.movies[col], errors="coerce")
        self.meta = self.movies.set_index("movieId")

        if load_resources:
            self.index = faiss.read_index(str(config.FAISS_INDEX_PATH))
            self.ids = json.loads(config.FAISS_IDS_PATH.read_text(encoding="utf-8"))
            if config.EMBEDDING_PROVIDER == "hf_api":
                self.model = None
            else:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer(config.EMBEDDING_MODEL)
        else:
            self.index = None
            self.ids = []
            self.model = None

    def _encode_query(self, query: str) -> np.ndarray:
        if self.model is not None:
            return self.model.encode([query], normalize_embeddings=True).astype("float32")

        headers = {"Authorization": f"Bearer {config.HF_TOKEN}"} if config.HF_TOKEN else {}
        url = HF_INFERENCE_URL.format(model=config.EMBEDDING_MODEL)
        resp = requests.post(url, headers=headers, json={"inputs": query}, timeout=15)
        resp.raise_for_status()
        vec = np.asarray(resp.json(), dtype="float32").reshape(1, -1)
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec

    def _passes(self, movie_id: int, f: dict) -> bool:
        if not f:
            return True
        if movie_id not in self.meta.index:
            return False
        row = self.meta.loc[movie_id]

        year = row.get("year")
        has_year = pd.notna(year)
        if f.get("year_min") is not None:
            if not has_year or float(year) < int(f["year_min"]):
                return False
        if f.get("year_max") is not None:
            if not has_year or float(year) > int(f["year_max"]):
                return False

        runtime = row.get("runtime")
        has_runtime = pd.notna(runtime) and float(runtime) > 0
        if f.get("max_runtime") is not None:
            if not has_runtime or float(runtime) > int(f["max_runtime"]):
                return False

        if f.get("language"):
            lang = str(row.get("language", "")).strip().lower()
            if not lang or lang != str(f["language"]).strip().lower():
                return False

        if f.get("genre"):
            if str(f["genre"]).strip().lower() not in str(row.get("genres", "")).lower():
                return False

        return True

    def _collect(self, q, fetch: int, k: int, filters: dict, exclude: set) -> list[tuple[int, float]]:
        scores, idxs = self.index.search(q, fetch)
        results = []
        for score, i in zip(scores[0], idxs[0]):
            if i < 0:
                continue
            movie_id = self.ids[i]
            if movie_id in exclude or not self._passes(movie_id, filters):
                continue
            results.append((movie_id, float(score)))
            if len(results) == k:
                break
        return results

    def search(self, query: str, k: int = 10, filters: dict | None = None, exclude=None):
        """Return [(movie_id, similarity)] after strict filtering with two-stage over-fetch."""
        if not self.ids or self.index is None:
            return []
        exclude = set(exclude or [])
        filters = filters or {}
        q = self._encode_query(query)

        fetch = min(len(self.ids), max(k * 20, 200))
        results = self._collect(q, fetch, k, filters, exclude)
        if len(results) < k and fetch < len(self.ids):
            results = self._collect(q, len(self.ids), k, filters, exclude)
        return results
