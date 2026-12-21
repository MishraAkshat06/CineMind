from fastapi.testclient import TestClient
import httpx2
from openai import APIConnectionError
import pytest

from api import main
from src import config
from tests.test_tools import _make_toolbox


@pytest.fixture(autouse=True)
def _enable_legacy_routes_for_api_tests(monkeypatch):
    """Legacy endpoints default to disabled; opt in explicitly for legacy API tests."""
    monkeypatch.setattr(config, "ALLOW_LEGACY_UNAUTH_ENDPOINTS", True)


class _FailingAgent:
    def __init__(self, toolbox, user_id):
        pass

    def chat(self, message: str):
        raise RuntimeError("Unexpected internal failure")


def test_real_toolbox_dislike_never_reappears(tmp_path, monkeypatch):
    """Use the real ToolBox (SVD + FAISS + movies DB) with tmp feedback file."""
    monkeypatch.setattr(config, "FEEDBACK_PATH", tmp_path / "feedback.json")
    main.toolbox.cache_clear()
    client = TestClient(main.app)

    recs_before = client.get("/recommendations/1?k=5").json()["movies"]
    assert len(recs_before) == 5
    disliked_id = recs_before[0]["movie_id"]

    fb = client.post("/feedback", json={"user_id": 1, "movie_id": disliked_id, "liked": False})
    assert fb.status_code == 200 and fb.json()["status"] == "saved"

    recs_after = client.get("/recommendations/1?k=10").json()["movies"]
    assert all(m["movie_id"] != disliked_id for m in recs_after)

    search_after = client.get("/search?q=drama&user_id=1&k=10").json()["movies"]
    assert all(m["movie_id"] != disliked_id for m in search_after)
    main.toolbox.cache_clear()


def test_api_endpoints_and_chat_fallback(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    monkeypatch.setattr(main, "toolbox", lambda: tb)
    monkeypatch.setattr(main, "MovieAgent", _FailingAgent)
    main.sessions.clear()

    client = TestClient(main.app)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/movies/2").json()["movies"][0]["title"] == "Movie Two (2020)"
    assert client.get("/movies/9999").status_code == 404

    chat_res = client.post("/chat", json={"user_id": 1, "session_id": "s1", "message": "hi"})
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert body["fallback"] is True
    assert "Something went wrong" in body["reply"]
    assert len(body["movies"]) >= 1

    class _ConnFailAgent:
        def __init__(self, toolbox, user_id):
            pass

        def chat(self, message: str):
            raise APIConnectionError(request=httpx2.Request("POST", "https://api.groq.com"))

    monkeypatch.setattr(main, "MovieAgent", _ConnFailAgent)
    main.sessions.clear()
    auth_res = client.post("/chat", json={"user_id": 1, "session_id": "s2", "message": "hi"}).json()
    assert auth_res["fallback"] is True
    assert "LLM assistant is currently unavailable" in auth_res["reply"]
