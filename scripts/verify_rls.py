"""Live Supabase RLS verification script using the app's own SupabaseStore path.

Run after applying web/supabase/schema.sql to prove User A's JWT cannot read/write User B's rows.
Required env vars (never printed or committed):
  SUPABASE_URL
  SUPABASE_ANON_KEY
  TEST_USER_A_TOKEN
  TEST_USER_B_TOKEN
"""
import os
import sys

import requests

from api.auth import verify_supabase_token
from api.supabase_db import SupabaseStore


def main() -> int:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "").strip()
    token_a = os.getenv("TEST_USER_A_TOKEN", "").strip()
    token_b = os.getenv("TEST_USER_B_TOKEN", "").strip()

    if not all([url, anon_key, token_a, token_b]):
        print("Missing env vars: SUPABASE_URL, SUPABASE_ANON_KEY, TEST_USER_A_TOKEN, TEST_USER_B_TOKEN")
        return 1

    user_a = verify_supabase_token(token_a, supabase_url=url)
    user_b = verify_supabase_token(token_b, supabase_url=url)

    store_a = SupabaseStore(supabase_url=url, anon_key=anon_key, access_token=token_a)
    store_b = SupabaseStore(supabase_url=url, anon_key=anon_key, access_token=token_b)

    # Seed a watchlist item as User B through SupabaseStore
    store_b.add_to_watchlist(user_b.id, 1)

    # User A queries User B's data through the exact same SupabaseStore methods -> RLS must hide/block
    assert store_a.get_profile(user_b.id) is None, "RLS FAILURE: User A read User B profile"
    assert store_a.get_user_ratings(user_b.id) == {}, "RLS FAILURE: User A read User B ratings"
    assert store_a.get_feedback(user_b.id) == (set(), set()), "RLS FAILURE: User A read User B feedback"
    assert store_a.get_watchlist(user_b.id) == [], "RLS FAILURE: User A read User B watchlist"
    assert store_a.list_sessions(user_b.id) == [], "RLS FAILURE: User A read User B sessions"

    # User A attempts to write into User B's watchlist -> RLS must reject with 401/403
    try:
        store_a.add_to_watchlist(user_b.id, 2)
        raise AssertionError("RLS FAILURE: User A inserted into User B watchlist")
    except requests.HTTPError as exc:
        assert exc.response is not None and exc.response.status_code in (401, 403)

    print(f"All RLS isolation checks passed for {user_a.id[:8]}... vs {user_b.id[:8]}...")
    return 0


if __name__ == "__main__":
    sys.exit(main())
