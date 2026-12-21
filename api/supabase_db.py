"""Supabase PostgREST data access layer using anon key + user's Bearer JWT (RLS-enforced)."""
from typing import Any

import requests

from src import config
from src.agent.tools import UserContext


class SupabaseStore:
    """Per-user Postgres persistence via Supabase REST API with user JWT so RLS applies."""

    def __init__(
        self,
        supabase_url: str | None = None,
        anon_key: str | None = None,
        access_token: str = "",
        timeout: float = 10.0,
    ):
        self.url = (supabase_url if supabase_url is not None else config.SUPABASE_URL).rstrip("/")
        self.anon_key = (anon_key if anon_key is not None else config.SUPABASE_ANON_KEY).strip()
        self.access_token = access_token.strip()
        self.timeout = timeout
        self.session = requests.Session()

    def is_configured(self) -> bool:
        return bool(self.url and self.anon_key and self.access_token)

    def _headers(self, prefer: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.anon_key,
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _request(
        self,
        method: str,
        table: str,
        *,
        params: dict[str, str] | None = None,
        json_body: Any = None,
        prefer: str | None = None,
    ) -> Any:
        endpoint = f"{self.url}/rest/v1/{table}"
        resp = self.session.request(
            method,
            endpoint,
            params=params,
            json=json_body,
            headers=self._headers(prefer),
            timeout=self.timeout,
        )
        resp.raise_for_status()
        if not resp.text:
            return None
        return resp.json()

    def get_profile(self, user_id: str) -> dict | None:
        rows = self._request(
            "GET",
            "profiles",
            params={"id": f"eq.{user_id}", "select": "id,display_name,avatar_url,favorite_genres,onboarded,created_at"},
        )
        return rows[0] if rows else None

    def upsert_profile(self, user_id: str, fields: dict) -> dict:
        payload = {"id": user_id, **fields}
        rows = self._request(
            "POST",
            "profiles",
            params={"on_conflict": "id"},
            json_body=payload,
            prefer="resolution=merge-duplicates,return=representation",
        )
        return rows[0] if rows else payload

    def get_user_ratings(self, user_id: str) -> dict[int, float]:
        rows = self._request(
            "GET",
            "user_ratings",
            params={"user_id": f"eq.{user_id}", "select": "movie_id,rating"},
        )
        return {int(r["movie_id"]): float(r["rating"]) for r in (rows or [])}

    def upsert_ratings(self, user_id: str, ratings: list[tuple[int, float]]) -> None:
        if not ratings:
            return
        payload = [
            {"user_id": user_id, "movie_id": int(mid), "rating": float(rating)}
            for mid, rating in ratings
        ]
        self._request(
            "POST",
            "user_ratings",
            params={"on_conflict": "user_id,movie_id"},
            json_body=payload,
            prefer="resolution=merge-duplicates",
        )

    def get_feedback(self, user_id: str) -> tuple[set[int], set[int]]:
        rows = self._request(
            "GET",
            "feedback",
            params={"user_id": f"eq.{user_id}", "select": "movie_id,liked"},
        )
        liked = {int(r["movie_id"]) for r in (rows or []) if r.get("liked")}
        disliked = {int(r["movie_id"]) for r in (rows or []) if not r.get("liked")}
        return liked, disliked

    def upsert_feedback(self, user_id: str, movie_id: int, liked: bool) -> None:
        self._request(
            "POST",
            "feedback",
            params={"on_conflict": "user_id,movie_id"},
            json_body={"user_id": user_id, "movie_id": int(movie_id), "liked": bool(liked)},
            prefer="resolution=merge-duplicates",
        )

    def get_watchlist(self, user_id: str) -> list[int]:
        rows = self._request(
            "GET",
            "watchlist",
            params={"user_id": f"eq.{user_id}", "select": "movie_id,added_at", "order": "added_at.desc"},
        )
        return [int(r["movie_id"]) for r in (rows or [])]

    def add_to_watchlist(self, user_id: str, movie_id: int) -> None:
        self._request(
            "POST",
            "watchlist",
            params={"on_conflict": "user_id,movie_id"},
            json_body={"user_id": user_id, "movie_id": int(movie_id)},
            prefer="resolution=merge-duplicates",
        )

    def remove_from_watchlist(self, user_id: str, movie_id: int) -> None:
        self._request(
            "DELETE",
            "watchlist",
            params={"user_id": f"eq.{user_id}", "movie_id": f"eq.{int(movie_id)}"},
        )

    def list_sessions(self, user_id: str) -> list[dict]:
        rows = self._request(
            "GET",
            "chat_sessions",
            params={"user_id": f"eq.{user_id}", "select": "id,title,created_at", "order": "created_at.desc"},
        )
        return rows or []

    def delete_session(self, user_id: str, session_id: str) -> None:
        self._request(
            "DELETE",
            "chat_sessions",
            params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}"},
        )

    def ensure_session(self, user_id: str, session_id: str, title: str | None = None) -> dict:
        payload = {"id": session_id, "user_id": user_id, "title": title or "Movie chat"}
        rows = self._request(
            "POST",
            "chat_sessions",
            params={"on_conflict": "id"},
            json_body=payload,
            prefer="resolution=ignore-duplicates,return=representation",
        )
        return rows[0] if rows else payload

    def get_session_messages(self, user_id: str, session_id: str) -> list[dict]:
        owned = self._request(
            "GET",
            "chat_sessions",
            params={"id": f"eq.{session_id}", "user_id": f"eq.{user_id}", "select": "id"},
        )
        if not owned:
            return []
        rows = self._request(
            "GET",
            "chat_messages",
            params={"session_id": f"eq.{session_id}", "select": "id,role,content,movies,created_at", "order": "id.asc"},
        )
        return rows or []

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        movies: list[dict] | None = None,
    ) -> None:
        self._request(
            "POST",
            "chat_messages",
            json_body={"session_id": session_id, "role": role, "content": content, "movies": movies},
        )

    def load_user_context(self, user_id: str) -> UserContext:
        profile = self.get_profile(user_id) or {}
        ratings = self.get_user_ratings(user_id)
        liked_ids, disliked_ids = self.get_feedback(user_id)
        return UserContext(
            user_id=user_id,
            ratings=ratings,
            liked_ids=liked_ids,
            disliked_ids=disliked_ids,
            favorite_genres=list(profile.get("favorite_genres") or []),
            persist_feedback=lambda movie_id, liked: self.upsert_feedback(user_id, movie_id, liked),
        )


def admin_delete_user(user_id: str, timeout: float = 10.0) -> None:
    """Admin-only helper for W5 account deletion (DELETE /me/account).

    Deleting a user from auth.users requires the Supabase Auth Admin API, which
    only accepts the service-role key. Foreign keys cascade all user data.
    Never logs or surfaces the key in error messages.
    """
    url = config.SUPABASE_URL.rstrip("/")
    service_key = config.SUPABASE_SERVICE_ROLE_KEY.strip()
    if not url or not service_key:
        raise RuntimeError("Account deletion is not configured on the server.")
    resp = requests.delete(
        f"{url}/auth/v1/admin/users/{user_id}",
        headers={"apikey": service_key, "Authorization": f"Bearer {service_key}"},
        timeout=timeout,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Account deletion failed (status {resp.status_code}).")
