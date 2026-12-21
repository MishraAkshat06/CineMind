"""W5 tests: rate limiting, bounded LRU/TTL session cache, eviction rebuild, profile & account deletion."""
from fastapi.testclient import TestClient

from api import auth, main
from api.rate_limit import SlidingWindowRateLimiter
from api.session_cache import AgentSessionCache
from src import config
from tests.test_rls_and_db import _InMemoryPostgrestStore
from tests.test_tools import _make_toolbox


class _StubAgent:
    def __init__(self, toolbox, user_id):
        self.toolbox = toolbox
        self.user_id = user_id
        self.messages = [{"role": "system", "content": "stub"}]

    def chat(self, message: str):
        self.messages.append({"role": "user", "content": message})
        return {"reply": f"history={len(self.messages)}", "movies": []}


def test_rate_limiter_rpm_and_daily_caps():
    now = [100.0]
    limiter = SlidingWindowRateLimiter(per_minute=2, per_day=3, clock=lambda: now[0])

    assert limiter.check("u1")[0] is True
    assert limiter.check("u1")[0] is True
    allowed, retry_after, reason = limiter.check("u1")
    assert allowed is False
    assert retry_after >= 1
    assert "minute" in reason.lower()

    # Different user still allowed
    assert limiter.check("u2")[0] is True

    # Advance 61s -> minute window resets, 3rd daily request succeeds, 4th hits daily cap
    now[0] += 61.0
    assert limiter.check("u1")[0] is True
    allowed, retry_after, reason = limiter.check("u1")
    assert allowed is False
    assert retry_after >= 60
    assert "daily" in reason.lower()


def test_session_cache_lru_eviction_and_ttl():
    now = [10.0]
    cache = AgentSessionCache(max_size=2, ttl_seconds=30, clock=lambda: now[0])
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.get("a") == 1  # refreshes 'a', 'b' is now LRU
    cache.set("c", 3)  # evicts 'b'
    assert cache.get("b") is None
    assert cache.get("a") == 1
    assert cache.get("c") == 3

    now[0] += 31.0  # past TTL
    assert cache.get("a") is None
    assert len(cache) == 0


def test_me_chat_429_message_length_and_eviction_rebuild(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    store = _InMemoryPostgrestStore()
    monkeypatch.setattr(main, "toolbox", lambda: tb)
    monkeypatch.setattr(main, "db_store", lambda _token="": store)
    monkeypatch.setattr(main, "MovieAgent", _StubAgent)
    monkeypatch.setattr(main, "chat_limiter", SlidingWindowRateLimiter(per_minute=2, per_day=10))
    monkeypatch.setattr(main, "sessions", AgentSessionCache(max_size=1, ttl_seconds=60))

    user_a = auth.AuthenticatedUser(id="user-a", email="a@example.com", access_token="tok-a")
    main.app.dependency_overrides[auth.get_current_user] = lambda: user_a
    client = TestClient(main.app)

    try:
        # Message > max length -> 422
        too_long = "x" * (config.CHAT_MAX_MESSAGE_CHARS + 1)
        assert client.post("/me/chat", json={"session_id": "s1", "message": too_long}).status_code == 422

        # Turn 1 in s1
        r1 = client.post("/me/chat", json={"session_id": "s1", "message": "sci-fi movies"})
        assert r1.status_code == 200

        # Force eviction of s1 from cache, then send Turn 2 -> rebuilds history from DB
        main.sessions.clear()
        r2 = client.post("/me/chat", json={"session_id": "s1", "message": "shorter ones"})
        assert r2.status_code == 200
        # Rebuilt system + 2 stored msgs (user+assistant from Turn 1) + new user msg = 4
        assert r2.json()["reply"] == "history=4"

        # 3rd request in same minute -> 429 with Retry-After header
        r3 = client.post("/me/chat", json={"session_id": "s1", "message": "third"})
        assert r3.status_code == 429
        assert "Retry-After" in r3.headers
        assert "detail" in r3.json()
    finally:
        main.app.dependency_overrides.clear()


def test_delete_account_auth_and_isolation(monkeypatch):
    deleted_ids = []
    monkeypatch.setattr(main, "admin_delete_user", lambda uid: deleted_ids.append(uid))

    client = TestClient(main.app)
    # Unauthenticated -> 401
    assert client.delete("/me/account").status_code == 401

    # Authenticated User A -> deletes only User A's sub ID
    user_a = auth.AuthenticatedUser(id="uuid-user-a", email="a@example.com", access_token="tok-a")
    main.app.dependency_overrides[auth.get_current_user] = lambda: user_a
    try:
        res = client.delete("/me/account")
        assert res.status_code == 200
        assert res.json() == {"status": "deleted"}
        assert deleted_ids == ["uuid-user-a"]
    finally:
        main.app.dependency_overrides.clear()


def test_profile_patch_ratings_and_delete_session(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    store = _InMemoryPostgrestStore()
    monkeypatch.setattr(main, "toolbox", lambda: tb)
    monkeypatch.setattr(main, "db_store", lambda _token="": store)

    user_a = auth.AuthenticatedUser(id="user-a", email="a@example.com", access_token="tok-a")
    main.app.dependency_overrides[auth.get_current_user] = lambda: user_a
    client = TestClient(main.app)

    try:
        store.upsert_ratings("user-a", [(1, 4.5)])
        store.ensure_session("user-a", "sess-1", "My chat")

        p = client.patch("/me/profile", json={"display_name": "Aarav", "favorite_genres": ["Sci-Fi", "Drama"]})
        assert p.status_code == 200
        assert p.json()["display_name"] == "Aarav"
        assert p.json()["favorite_genres"] == ["Sci-Fi", "Drama"]

        ratings = client.get("/me/ratings").json()["ratings"]
        assert len(ratings) == 1 and ratings[0]["user_rating"] == 4.5

        assert client.delete("/me/sessions/sess-1").status_code == 200
        assert store.list_sessions("user-a") == []
    finally:
        main.app.dependency_overrides.clear()
