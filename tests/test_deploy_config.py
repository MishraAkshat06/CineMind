"""TDD tests for W6 Step 2 deployment configuration, artifact fetcher, and HF API embeddings."""
import json
from pathlib import Path

import faiss
import numpy as np
import pandas as pd

from src import config


def test_vercel_config_has_spa_rewrite():
    vercel_path = Path(config.ROOT) / "web" / "vercel.json"
    assert vercel_path.exists()
    data = json.loads(vercel_path.read_text(encoding="utf-8"))
    rewrites = data.get("rewrites", [])
    assert any(r.get("destination") == "/index.html" for r in rewrites)


def test_dockerfile_runs_single_worker_uvicorn_and_fetch():
    dockerfile = Path(config.ROOT) / "Dockerfile"
    assert dockerfile.exists()
    text = dockerfile.read_text(encoding="utf-8")
    assert "fetch_artifacts.py" in text
    assert "uvicorn api.main:app" in text
    assert "--workers 1" in text


def test_fetch_artifacts_skips_existing_and_downloads_missing(tmp_path, monkeypatch):
    from scripts import fetch_artifacts

    # Create 4 of 5 files; leave ratings.csv missing
    names = [
        "cf_model.pkl",
        "movies.faiss",
        "movies_faiss_ids.json",
        "movies_enriched.csv",
    ]
    for name in names:
        (tmp_path / name).write_bytes(b"ok")

    downloaded = []

    class _FakeResp:
        content = b"ratings-data"

        def raise_for_status(self):
            return None

    def _fake_get(url, headers=None, timeout=None):
        downloaded.append((url, headers))
        return _FakeResp()

    monkeypatch.setattr(fetch_artifacts.requests, "get", _fake_get)
    fetch_artifacts.ensure_artifacts(
        target_dir=tmp_path,
        supabase_url="https://proj.supabase.co",
        service_key="srv-key",
        bucket="cinemind-artifacts",
    )

    assert len(downloaded) == 1
    assert downloaded[0][0].endswith("/storage/v1/object/cinemind-artifacts/ratings.csv")
    assert downloaded[0][1]["Authorization"] == "Bearer srv-key"
    assert (tmp_path / "ratings.csv").read_bytes() == b"ratings-data"


def test_retriever_hf_api_embeds_without_sentence_transformers(tmp_path, monkeypatch):
    from src.rag.retriever import Retriever

    # Build tiny 2-item 4-dim FAISS index on disk
    vecs = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype="float32")
    idx = faiss.IndexFlatIP(4)
    idx.add(vecs)
    faiss_path = tmp_path / "movies.faiss"
    ids_path = tmp_path / "movies_faiss_ids.json"
    faiss.write_index(idx, str(faiss_path))
    ids_path.write_text(json.dumps([10, 20]), encoding="utf-8")

    movies = pd.DataFrame(
        [
            {"movieId": 10, "title": "A", "genres": "Sci-Fi", "language": "en", "year": 2020, "runtime": 100},
            {"movieId": 20, "title": "B", "genres": "Drama", "language": "en", "year": 2021, "runtime": 110},
        ]
    )

    monkeypatch.setattr(config, "FAISS_INDEX_PATH", faiss_path)
    monkeypatch.setattr(config, "FAISS_IDS_PATH", ids_path)
    monkeypatch.setattr(config, "EMBEDDING_PROVIDER", "hf_api")
    monkeypatch.setattr(config, "HF_TOKEN", "hf_test_token")

    class _FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return [1.0, 0.0, 0.0, 0.0]

    monkeypatch.setattr("src.rag.retriever.requests.post", lambda *a, **kw: _FakeResp())
    ret = Retriever(movies=movies, load_resources=True)
    assert ret.model is None
    res = ret.search("space movie", k=1)
    assert res[0][0] == 10
