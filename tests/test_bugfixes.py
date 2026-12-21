"""Regression tests for bugs found during W5 code audit."""
from types import SimpleNamespace

import pytest

from api.rate_limit import SlidingWindowRateLimiter
from api.session_cache import AgentSessionCache
from api.supabase_db import SupabaseStore
from src.agent.agent import MovieAgent
from tests.test_tools import _make_toolbox


def test_movie_agent_rolls_back_messages_on_llm_error(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    agent = MovieAgent(tb, 1)
    initial_len = len(agent.messages)

    def _boom(*_args, **_kwargs):
        raise RuntimeError("transient LLM timeout")

    monkeypatch.setattr(agent, "_create_completion", _boom)
    with pytest.raises(RuntimeError):
        agent.chat("recommend sci-fi")

    # Dangling user message must be rolled back so next turn isn't poisoned
    assert len(agent.messages) == initial_len


def test_toolbox_skips_missing_movie_ids_in_meta(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    # Inject a movie_id in popularity/CF that is missing from movies_enriched.csv
    monkeypatch.setattr(tb.pop, "recommend", lambda k=8, exclude=None: [(999999, 5.0), (1, 4.0)])
    res = tb.get_recommendations(0, k=2)
    ids = [m["movie_id"] for m in res["movies"]]
    assert 999999 not in ids
    assert 1 in ids


def test_rate_limiter_and_cache_have_locks():
    limiter = SlidingWindowRateLimiter(per_minute=5, per_day=10)
    cache = AgentSessionCache(max_size=5, ttl_seconds=60)
    assert hasattr(limiter, "_lock")
    assert hasattr(cache, "_lock")


def test_ensure_session_uses_upsert_no_409(monkeypatch):
    calls = []
    store = SupabaseStore(
        supabase_url="https://proj.supabase.co",
        anon_key="anon",
        access_token="jwt",
    )

    def _fake_request(method, table, *, params=None, json_body=None, prefer=None):
        calls.append((method, table, params, prefer))
        return [{"id": "sess-1", "title": "hi"}]

    monkeypatch.setattr(store, "_request", _fake_request)
    res = store.ensure_session("user-a", "sess-1", "hi")
    assert res["id"] == "sess-1"
    # Single atomic POST upsert (not GET+POST race)
    assert len(calls) == 1
    assert calls[0][0] == "POST"
    assert calls[0][2] == {"on_conflict": "id"}


def test_me_chat_survives_supabase_persist_error_and_returns_llm_fallback(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from openai import APIConnectionError
    import httpx2
    import requests
    from api import auth, main
    from api.rate_limit import SlidingWindowRateLimiter
    from api.session_cache import AgentSessionCache

    tb = _make_toolbox(tmp_path, monkeypatch)

    class _FailingDBStore(SupabaseStore):
        def __init__(self):
            super().__init__(supabase_url="https://fake.supabase.co", anon_key="anon", access_token="jwt")

        def load_user_context(self, user_id: str):
            raise requests.HTTPError("404 table missing")

        def ensure_session(self, user_id: str, session_id: str, title: str | None = None):
            raise requests.HTTPError("500 db write error")

    class _FailingLLMAgent:
        def __init__(self, toolbox, user_id):
            self.messages = []

        def chat(self, _message: str):
            raise APIConnectionError(request=httpx2.Request("POST", "https://api.groq.com/openai/v1"))

    monkeypatch.setattr(main, "toolbox", lambda: tb)
    monkeypatch.setattr(main, "db_store", lambda _token="": _FailingDBStore())
    monkeypatch.setattr(main, "MovieAgent", _FailingLLMAgent)
    monkeypatch.setattr(main, "chat_limiter", SlidingWindowRateLimiter(per_minute=10, per_day=50))
    monkeypatch.setattr(main, "sessions", AgentSessionCache(max_size=10, ttl_seconds=60))

    user_a = auth.AuthenticatedUser(id="user-a", email="a@example.com", access_token="tok-a")
    main.app.dependency_overrides[auth.get_current_user] = lambda: user_a
    client = TestClient(main.app)

    try:
        res = client.post("/me/chat", json={"session_id": "11111111-1111-4111-8111-111111111111", "message": "hi"})
        assert res.status_code == 200
        body = res.json()
        assert body["fallback"] is True
        assert len(body["movies"]) > 0
    finally:
        main.app.dependency_overrides.clear()
