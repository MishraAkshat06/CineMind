"""Tests for CF fold-in, ToolBox UserContext, per-user isolation, and /me DB endpoints."""
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pandas as pd

from api import auth, main
from api.supabase_db import SupabaseStore
from src.agent.tools import UserContext
from src.ml.cf import SVDRecommender
from tests.test_tools import _make_toolbox


class _InMemoryPostgrestStore(SupabaseStore):
    """Fake SupabaseStore backed by per-user dicts to verify strict user scoping."""

    def __init__(self):
        super().__init__(
            supabase_url="https://fake.supabase.co",
            anon_key="fake-anon-key",
            access_token="fake-user-jwt",
        )
        self.profiles: dict[str, dict] = {}
        self.ratings: dict[str, dict[int, float]] = {}
        self.feedback: dict[str, dict[int, bool]] = {}
        self.watchlists: dict[str, list[int]] = {}
        self.sessions: dict[str, dict] = {}
        self.messages: dict[str, list[dict]] = {}

    def get_profile(self, user_id: str) -> dict | None:
        return self.profiles.get(user_id)

    def upsert_profile(self, user_id: str, fields: dict) -> dict:
        cur = self.profiles.get(user_id, {"id": user_id})
        cur.update(fields)
        self.profiles[user_id] = cur
        return cur

    def get_user_ratings(self, user_id: str) -> dict[int, float]:
        return dict(self.ratings.get(user_id, {}))

    def upsert_ratings(self, user_id: str, ratings: list[tuple[int, float]]) -> None:
        bucket = self.ratings.setdefault(user_id, {})
        for mid, rating in ratings:
            bucket[int(mid)] = float(rating)

    def get_feedback(self, user_id: str) -> tuple[set[int], set[int]]:
        fb = self.feedback.get(user_id, {})
        liked = {m for m, val in fb.items() if val}
        disliked = {m for m, val in fb.items() if not val}
        return liked, disliked

    def upsert_feedback(self, user_id: str, movie_id: int, liked: bool) -> None:
        self.feedback.setdefault(user_id, {})[int(movie_id)] = bool(liked)

    def get_watchlist(self, user_id: str) -> list[int]:
        return list(self.watchlists.get(user_id, []))

    def add_to_watchlist(self, user_id: str, movie_id: int) -> None:
        wl = self.watchlists.setdefault(user_id, [])
        if int(movie_id) not in wl:
            wl.append(int(movie_id))

    def remove_from_watchlist(self, user_id: str, movie_id: int) -> None:
        wl = self.watchlists.setdefault(user_id, [])
        if int(movie_id) in wl:
            wl.remove(int(movie_id))

    def list_sessions(self, user_id: str) -> list[dict]:
        return [s for s in self.sessions.values() if s["user_id"] == user_id]

    def delete_session(self, user_id: str, session_id: str) -> None:
        sess = self.sessions.get(session_id)
        if sess and sess["user_id"] == user_id:
            del self.sessions[session_id]
            self.messages.pop(session_id, None)

    def ensure_session(self, user_id: str, session_id: str, title: str | None = None) -> dict:
        if session_id not in self.sessions:
            self.sessions[session_id] = {"id": session_id, "user_id": user_id, "title": title or "Movie chat"}
        return self.sessions[session_id]

    def get_session_messages(self, user_id: str, session_id: str) -> list[dict]:
        sess = self.sessions.get(session_id)
        if not sess or sess["user_id"] != user_id:
            return []
        return list(self.messages.get(session_id, []))

    def append_message(self, session_id: str, role: str, content: str, movies=None) -> None:
        self.messages.setdefault(session_id, []).append(
            {"role": role, "content": content, "movies": movies}
        )


def test_cf_fold_in_requires_five_ratings_and_projects():
    rows = []
    for u in range(1, 12):
        for m in range(1, 12):
            rows.append({"userId": u, "movieId": m, "rating": float((u + m) % 5 + 1)})
    df = pd.DataFrame(rows)
    cf = SVDRecommender(n_factors=4).fit(df)

    # Fewer than 5 ratings -> empty (triggers popularity fallback)
    assert cf.score_from_ratings({1: 5.0, 2: 4.0, 3: 3.0, 4: 2.0}) == {}
    assert cf.recommend_from_ratings({1: 5.0, 2: 4.0}) == []

    # 5 identical ratings -> zero centered user vector -> empty (triggers popularity fallback)
    assert cf.score_from_ratings({1: 5.0, 2: 5.0, 3: 5.0, 4: 5.0, 5: 5.0}) == {}
    assert cf.recommend_from_ratings({1: 5.0, 2: 5.0, 3: 5.0, 4: 5.0, 5: 5.0}) == []

    # 5+ ratings -> returns scores and excludes rated items
    recs = cf.recommend_from_ratings({1: 5.0, 2: 4.5, 3: 1.0, 4: 2.0, 5: 5.0}, k=5)
    assert len(recs) == 5
    rec_ids = {m for m, _ in recs}
    assert rec_ids.isdisjoint({1, 2, 3, 4, 5})


def test_toolbox_user_context_isolation_and_fallback(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)

    # Cold-start web user (< 5 ratings) -> popularity fallback
    ctx_a = UserContext(user_id="uuid-a", ratings={1: 5.0})
    cold_recs = tb.get_recommendations(ctx_a, k=2)
    assert cold_recs.get("note") == "new user, showing popular movies"
    assert all(m["movie_id"] != 1 for m in cold_recs["movies"])

    # Dislike in User A does not affect User B
    saved = []
    ctx_a.persist_feedback = lambda mid, liked: saved.append((mid, liked))
    tb.save_feedback(ctx_a, 2, False)
    assert saved == [(2, False)]

    recs_a = tb.get_recommendations(ctx_a, k=5)["movies"]
    assert all(m["movie_id"] != 2 for m in recs_a)

    ctx_b = UserContext(user_id="uuid-b")
    recs_b = tb.get_recommendations(ctx_b, k=5)["movies"]
    assert any(m["movie_id"] == 2 for m in recs_b)


def test_supabase_store_uses_anon_key_and_user_jwt(monkeypatch):
    """Ensure /me/* store sends anon key + user JWT so Postgres RLS applies."""
    captured = {}

    class _FakeResp:
        text = "[]"

        def raise_for_status(self):
            return None

        def json(self):
            return []

    store = SupabaseStore(
        supabase_url="https://proj.supabase.co",
        anon_key="public-anon-key",
        access_token="user-access-jwt",
    )

    def _fake_request(method, url, params=None, json=None, headers=None, timeout=None):
        captured["headers"] = headers
        captured["url"] = url
        return _FakeResp()

    monkeypatch.setattr(store.session, "request", _fake_request)
    store.get_watchlist("user-a")
    assert captured["headers"]["apikey"] == "public-anon-key"
    assert captured["headers"]["Authorization"] == "Bearer user-access-jwt"


def test_me_onboarding_watchlist_and_isolation(tmp_path, monkeypatch):
    tb = _make_toolbox(tmp_path, monkeypatch)
    store = _InMemoryPostgrestStore()
    monkeypatch.setattr(main, "toolbox", lambda: tb)
    monkeypatch.setattr(main, "db_store", lambda _token="": store)

    current_user = {
        "user": auth.AuthenticatedUser(id="user-a", email="a@example.com", access_token="tok-a")
    }
    main.app.dependency_overrides[auth.get_current_user] = lambda: current_user["user"]
    client = TestClient(main.app)

    try:
        # User A onboards with 2 ratings + Sci-Fi preference
        res = client.post(
            "/me/onboarding",
            json={
                "favorite_genres": ["Sci-Fi"],
                "ratings": [{"movie_id": 1, "rating": 5.0}, {"movie_id": 2, "rating": 4.0}],
            },
        )
        assert res.status_code == 200
        assert res.json()["status"] == "onboarded"
        assert store.get_profile("user-a")["onboarded"] is True

        # User A adds movie 3 to watchlist
        assert client.post("/me/watchlist", json={"movie_id": 3}).status_code == 200
        assert [m["movie_id"] for m in client.get("/me/watchlist").json()["movies"]] == [3]

        # User A creates a chat session & saves feedback
        store.ensure_session("user-a", "sess-a", "User A chat")
        store.append_message("sess-a", "user", "hi")
        assert client.post("/me/feedback", json={"movie_id": 1, "liked": True}).status_code == 200
        assert client.post("/me/feedback", json={"movie_id": 2, "liked": False}).status_code == 200
        assert client.get("/me/feedback").json() == {"liked": [1], "disliked": [2]}

        # Switch to User B -> cannot see User A's profile, watchlist, feedback, or chat messages
        current_user["user"] = auth.AuthenticatedUser(
            id="user-b", email="b@example.com", access_token="tok-b"
        )
        assert client.get("/me/profile").json()["onboarded"] is False
        assert client.get("/me/watchlist").json()["movies"] == []
        assert client.get("/me/feedback").json() == {"liked": [], "disliked": []}
        assert client.get("/me/sessions/sess-a/messages").json()["messages"] == []
    finally:
        main.app.dependency_overrides.clear()
