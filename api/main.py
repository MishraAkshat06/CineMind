"""FastAPI backend.  Run: uvicorn api.main:app --reload"""
from contextlib import asynccontextmanager
from functools import lru_cache
import logging

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)
from pydantic import BaseModel, Field
import requests

from api.auth import AuthenticatedUser, get_current_user
from api.rate_limit import SlidingWindowRateLimiter
from api.session_cache import AgentSessionCache
from api.supabase_db import SupabaseStore, admin_delete_user
from src import config
from src.agent.agent import MovieAgent
from src.agent.tools import ToolBox, UserContext

logger = logging.getLogger("cinemind.api")
sessions: AgentSessionCache[MovieAgent] = AgentSessionCache(
    max_size=config.AGENT_CACHE_MAX_SESSIONS,
    ttl_seconds=config.AGENT_CACHE_TTL_SECONDS,
)
chat_limiter = SlidingWindowRateLimiter(
    per_minute=config.CHAT_RATE_LIMIT_PER_MIN,
    per_day=config.CHAT_DAILY_LIMIT,
)


@lru_cache(maxsize=1)
def toolbox() -> ToolBox:
    return ToolBox()


def db_store(access_token: str = "") -> SupabaseStore:
    return SupabaseStore(access_token=access_token)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Warm up ML models and FAISS/embedding retriever once at startup
    logger.info("Starting retriever/model warmup...")
    try:
        tb = toolbox()
        _ = tb.retriever
    except Exception:
        logger.exception("Retriever/model warmup failed; run scripts/fetch_artifacts.py to fetch missing artifacts.")
    else:
        logger.info("Retriever/model warmup complete.")
    yield


app = FastAPI(title="CineMind API", version="1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


class ChatRequest(BaseModel):
    user_id: int
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=config.CHAT_MAX_MESSAGE_CHARS)


class MeChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=config.CHAT_MAX_MESSAGE_CHARS)


class FeedbackRequest(BaseModel):
    user_id: int
    movie_id: int
    liked: bool


class MeFeedbackRequest(BaseModel):
    movie_id: int
    liked: bool


class RatingItem(BaseModel):
    movie_id: int
    rating: float = Field(ge=0.5, le=5.0)


class OnboardingRequest(BaseModel):
    favorite_genres: list[str] = Field(default_factory=list, max_length=20)
    ratings: list[RatingItem] = Field(default_factory=list, max_length=50)


class ProfileUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    favorite_genres: list[str] | None = Field(default=None, max_length=20)


class WatchlistItem(BaseModel):
    movie_id: int


def require_legacy_enabled() -> None:
    """Block legacy unauthenticated integer-user routes when disabled in production."""
    if not config.ALLOW_LEGACY_UNAUTH_ENDPOINTS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Legacy unauthenticated endpoints are disabled.",
        )


def _require_db(user: AuthenticatedUser) -> SupabaseStore:
    store = db_store(user.access_token)
    if not store.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase database is not configured on the server.",
        )
    return store


def _user_context(user: AuthenticatedUser) -> UserContext:
    store = db_store(user.access_token)
    if store.is_configured():
        try:
            return store.load_user_context(user.id)
        except requests.RequestException as exc:
            logger.warning("Failed to load Supabase user context (%s); using empty context.", type(exc).__name__)
    return UserContext(user_id=user.id)


def _get_or_rebuild_agent(
    session_key: str,
    agent_user: int | UserContext,
    store: SupabaseStore | None = None,
    session_id: str | None = None,
) -> MovieAgent:
    agent = sessions.get(session_key)
    if agent is not None:
        agent.user_id = agent_user
        return agent

    agent = MovieAgent(toolbox(), agent_user)
    if store is not None and store.is_configured() and session_id and isinstance(agent_user, UserContext):
        try:
            history = store.get_session_messages(str(agent_user.user_id), session_id)
            for msg in history[-20:]:
                if msg.get("role") in ("user", "assistant") and msg.get("content"):
                    agent.messages.append({"role": msg["role"], "content": msg["content"]})
        except Exception:
            logger.warning("Could not rebuild evicted chat history; starting fresh session.")
    sessions.set(session_key, agent)
    return agent


def _run_chat(
    session_key: str,
    agent_user: int | UserContext,
    message: str,
    store: SupabaseStore | None = None,
    session_id: str | None = None,
) -> dict:
    agent = _get_or_rebuild_agent(session_key, agent_user, store=store, session_id=session_id)
    try:
        res = agent.chat(message)
        res.setdefault("fallback", False)
        if not res.get("movies"):
            try:
                found = toolbox().search_movies(agent_user, message, None, 8)
                res["movies"] = found.get("movies", [])
            except Exception:
                pass
        if not str(res.get("reply") or "").strip() or "couldn't finish" in str(res.get("reply")):
            titles = [m.get("title","") for m in res.get("movies", [])[:5]]
            res["reply"] = ("Here are movies matching your request: " + ", ".join(titles) + ".") if titles else "Try asking with a genre or mood, like sci-fi, comedy, or thriller."
        return res
    except (AuthenticationError, RateLimitError, APIConnectionError, APITimeoutError, APIStatusError) as e:
        logger.warning("Chat LLM error (%s); falling back to ML recommendations.", type(e).__name__)
        rec = toolbox().search_movies(agent_user, message, None, 8)
        return {
            "reply": (
                "LLM assistant is currently unavailable (check API key, model, or rate limit). "
                "Showing personalised ML recommendations instead."
            ),
            "movies": rec.get("movies", []),
            "fallback": True,
            "error": type(e).__name__,
        }
    except Exception as e:
        logger.warning("Chat unexpected error (%s); falling back to ML recommendations.", type(e).__name__)
        rec = toolbox().search_movies(agent_user, message, None, 8)
        return {
            "reply": "Something went wrong with the assistant. Showing personalised ML recommendations instead.",
            "movies": rec.get("movies", []),
            "fallback": True,
            "error": type(e).__name__,
        }


def _build_filters(
    year_min: int | None,
    year_max: int | None,
    max_runtime: int | None,
    language: str | None,
    genre: str | None,
) -> dict | None:
    filters = {
        key: val
        for key, val in {
            "year_min": year_min,
            "year_max": year_max,
            "max_runtime": max_runtime,
            "language": language,
            "genre": genre,
        }.items()
        if val is not None
    }
    return filters or None


@app.get("/health")
def health():
    return {"status": "ok"}


# ---- Authenticated endpoints (/me/*) — user_id comes strictly from verified JWT ----


@app.get("/me")
def me(user: AuthenticatedUser = Depends(get_current_user)):
    return {"user_id": user.id, "email": user.email, "role": user.role}


@app.get("/me/profile")
def me_profile(user: AuthenticatedUser = Depends(get_current_user)):
    store = db_store(user.access_token)
    if not store.is_configured():
        return {
            "email": user.email,
            "display_name": user.email,
            "favorite_genres": [],
            "onboarded": False,
            "rated_count": 0,
        }
    profile = store.get_profile(user.id) or {}
    ratings = store.get_user_ratings(user.id)
    return {
        "email": user.email,
        "display_name": profile.get("display_name") or user.email,
        "avatar_url": profile.get("avatar_url"),
        "favorite_genres": profile.get("favorite_genres", []),
        "onboarded": bool(profile.get("onboarded", False)),
        "rated_count": len(ratings),
    }


@app.patch("/me/profile")
def me_update_profile(req: ProfileUpdateRequest, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    updates = {}
    if req.display_name is not None:
        updates["display_name"] = req.display_name.strip()
    if req.favorite_genres is not None:
        updates["favorite_genres"] = req.favorite_genres
    if updates:
        store.upsert_profile(user.id, updates)
    profile = store.get_profile(user.id) or {}
    return {
        "email": user.email,
        "display_name": profile.get("display_name") or user.email,
        "favorite_genres": profile.get("favorite_genres", []),
        "onboarded": bool(profile.get("onboarded", False)),
    }


@app.get("/me/ratings")
def me_ratings(user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    tb = toolbox()
    ratings = store.get_user_ratings(user.id)
    items = []
    for mid, rating in ratings.items():
        if mid in tb.meta.index:
            card = tb._card(mid)
            card["user_rating"] = rating
            items.append(card)
    return {"ratings": items}


@app.get("/me/onboarding/movies")
def me_onboarding_movies(_user: AuthenticatedUser = Depends(get_current_user)):
    tb = toolbox()
    recs = tb.pop.recommend(k=20)
    return {"movies": [tb._card(m, s) for m, s in recs]}


@app.post("/me/onboarding")
def me_onboarding(req: OnboardingRequest, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    store.upsert_ratings(user.id, [(r.movie_id, r.rating) for r in req.ratings])
    store.upsert_profile(
        user.id,
        {"favorite_genres": req.favorite_genres, "onboarded": True},
    )
    ctx = store.load_user_context(user.id)
    recs = toolbox().get_recommendations(ctx, k=10)
    return {"status": "onboarded", "recommendations": recs.get("movies", [])}


@app.post("/me/chat")
def me_chat(req: MeChatRequest, user: AuthenticatedUser = Depends(get_current_user)):
    allowed, retry_after, reason = chat_limiter.check(user.id)
    if not allowed:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": reason, "retry_after": retry_after},
            headers={"Retry-After": str(retry_after)},
        )

    store = db_store(user.access_token)
    ctx = _user_context(user)
    res = _run_chat(
        f"me:{user.id}:{req.session_id}",
        ctx,
        req.message,
        store=store,
        session_id=req.session_id,
    )
    if store.is_configured():
        try:
            store.ensure_session(user.id, req.session_id, title=req.message[:60] or "Movie chat")
            store.append_message(req.session_id, "user", req.message)
            store.append_message(req.session_id, "assistant", res.get("reply", ""), res.get("movies"))
        except requests.RequestException as exc:
            logger.warning("Failed to persist chat messages (%s).", type(exc).__name__)
    return res


@app.get("/me/recommendations")
def me_recommendations(k: int = 10, user: AuthenticatedUser = Depends(get_current_user)):
    ctx = _user_context(user)
    return toolbox().get_recommendations(ctx, k)


@app.get("/me/search")
def me_search(
    q: str,
    k: int = 8,
    year_min: int | None = None,
    year_max: int | None = None,
    max_runtime: int | None = None,
    language: str | None = None,
    genre: str | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
):
    ctx = _user_context(user)
    filters = _build_filters(year_min, year_max, max_runtime, language, genre)
    return toolbox().search_movies(ctx, q, filters, k)


@app.get("/me/feedback")
def me_get_feedback(user: AuthenticatedUser = Depends(get_current_user)):
    store = db_store(user.access_token)
    if not store.is_configured():
        return {"liked": [], "disliked": []}
    liked, disliked = store.get_feedback(user.id)
    return {"liked": sorted(liked), "disliked": sorted(disliked)}


@app.post("/me/feedback")
def me_feedback(req: MeFeedbackRequest, user: AuthenticatedUser = Depends(get_current_user)):
    ctx = _user_context(user)
    return toolbox().save_feedback(ctx, req.movie_id, req.liked)


@app.get("/me/movies/{movie_id}")
def me_movie(movie_id: int, _user: AuthenticatedUser = Depends(get_current_user)):
    result = toolbox().get_movie_details(movie_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.get("/me/watchlist")
def me_watchlist(user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    tb = toolbox()
    ids = store.get_watchlist(user.id)
    return {"movies": [tb._card(mid) for mid in ids if mid in tb.meta.index]}


@app.post("/me/watchlist")
def me_watchlist_add(req: WatchlistItem, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    store.add_to_watchlist(user.id, req.movie_id)
    return {"status": "added", "movie_id": req.movie_id}


@app.delete("/me/watchlist/{movie_id}")
def me_watchlist_remove(movie_id: int, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    store.remove_from_watchlist(user.id, movie_id)
    return {"status": "removed", "movie_id": movie_id}


@app.get("/me/sessions")
def me_sessions(user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    return {"sessions": store.list_sessions(user.id)}


@app.get("/me/sessions/{session_id}/messages")
def me_session_messages(session_id: str, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    return {"messages": store.get_session_messages(user.id, session_id)}


@app.delete("/me/sessions/{session_id}")
def me_delete_session(session_id: str, user: AuthenticatedUser = Depends(get_current_user)):
    store = _require_db(user)
    store.delete_session(user.id, session_id)
    sessions.delete(f"me:{user.id}:{session_id}")
    return {"status": "deleted", "session_id": session_id}


@app.delete("/me/account")
def me_delete_account(user: AuthenticatedUser = Depends(get_current_user)):
    try:
        admin_delete_user(user.id)
    except RuntimeError as exc:
        msg = str(exc)
        code = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if "not configured" in msg.lower()
            else status.HTTP_502_BAD_GATEWAY
        )
        raise HTTPException(status_code=code, detail=msg)
    return {"status": "deleted"}


# ---- Legacy integer-user endpoints (for Streamlit, eval scripts, and local dev) ----


@app.post("/chat", dependencies=[Depends(require_legacy_enabled)])
def chat(req: ChatRequest):
    return _run_chat(f"{req.user_id}:{req.session_id}", req.user_id, req.message)


@app.get("/recommendations/{user_id}", dependencies=[Depends(require_legacy_enabled)])
def recommendations(user_id: int, k: int = 10):
    return toolbox().get_recommendations(user_id, k)


@app.get("/search", dependencies=[Depends(require_legacy_enabled)])
def search(
    q: str,
    user_id: int = 0,
    k: int = 8,
    year_min: int | None = None,
    year_max: int | None = None,
    max_runtime: int | None = None,
    language: str | None = None,
    genre: str | None = None,
):
    filters = _build_filters(year_min, year_max, max_runtime, language, genre)
    return toolbox().search_movies(user_id, q, filters, k)


@app.post("/feedback", dependencies=[Depends(require_legacy_enabled)])
def feedback(req: FeedbackRequest):
    return toolbox().save_feedback(req.user_id, req.movie_id, req.liked)


@app.get("/movies/{movie_id}", dependencies=[Depends(require_legacy_enabled)])
def movie(movie_id: int):
    result = toolbox().get_movie_details(movie_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result
