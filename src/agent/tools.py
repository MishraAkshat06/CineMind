"""Tools the agent can call + their JSON schemas.

All tools return JSON-serialisable dicts. Movie titles in answers always come
from the database, which prevents hallucinated titles.
"""
from dataclasses import dataclass, field
import json
from typing import Callable

import pandas as pd

from src import config
from src.ml.baselines import PopularityRecommender
from src.ml.cf import SVDRecommender
from src.ranker import hybrid_rank


@dataclass
class UserContext:
    """Per-user state for web users (UUID + Supabase ratings/feedback)."""

    user_id: str | int
    ratings: dict[int, float] = field(default_factory=dict)
    liked_ids: set[int] = field(default_factory=set)
    disliked_ids: set[int] = field(default_factory=set)
    favorite_genres: list[str] = field(default_factory=list)
    persist_feedback: Callable[[int, bool], None] | None = None


class ToolBox:
    def __init__(self):
        self.movies = pd.read_csv(config.MOVIES_ENRICHED_PATH).fillna(
            {"genres": "", "overview": "", "language": "", "poster_path": "", "cast": "", "keywords": "", "title": ""}
        )
        self.meta = self.movies.set_index("movieId")
        self.ratings = pd.read_csv(config.RATINGS_PATH)
        self.cf = SVDRecommender.load()
        self.pop = PopularityRecommender().fit(self.ratings)
        self._retriever = None  # lazy: loading the embedding model is slow
        self.feedback = self._load_feedback()

    # ---------- helpers ----------
    @property
    def retriever(self):
        if self._retriever is None:
            from src.rag.retriever import Retriever
            self._retriever = Retriever(self.movies)
        return self._retriever

    def _load_feedback(self):
        if config.FEEDBACK_PATH.exists():
            return json.loads(config.FEEDBACK_PATH.read_text(encoding="utf-8"))
        return {}

    def _save_feedback(self):
        config.FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
        config.FEEDBACK_PATH.write_text(json.dumps(self.feedback), encoding="utf-8")

    def _seen(self, user: int | UserContext) -> set:
        if isinstance(user, UserContext):
            return set(user.ratings.keys()) | set(user.liked_ids) | set(user.disliked_ids)
        rated = set(self.ratings.loc[self.ratings["userId"] == user, "movieId"])
        fb = self.feedback.get(str(user), {})
        return rated | set(fb.get("liked", [])) | set(fb.get("disliked", []))

    def _cf_scores(self, user: int | UserContext) -> dict[int, float]:
        if isinstance(user, UserContext):
            fn = getattr(self.cf, "score_from_ratings", None)
            return fn(user.ratings) if fn is not None else {}
        return self.cf.score_all(user)

    def _cf_recommend(self, user: int | UserContext, k: int, exclude: set):
        if isinstance(user, UserContext):
            fn = getattr(self.cf, "recommend_from_ratings", None)
            return fn(user.ratings, k=k, exclude=exclude) if fn is not None else []
        return self.cf.recommend(user, k=k, exclude=exclude)

    def _card(self, movie_id: int, score: float | None = None) -> dict:
        r = self.meta.loc[movie_id]
        year_val = pd.to_numeric(r["year"], errors="coerce")
        rt_val = pd.to_numeric(r["runtime"], errors="coerce")
        avg_val = pd.to_numeric(r["avg_rating"], errors="coerce")
        card = {
            "movie_id": int(movie_id),
            "title": str(r["title"]),
            "year": int(year_val) if pd.notna(year_val) else None,
            "genres": str(r["genres"]),
            "overview": str(r["overview"]),
            "runtime": int(rt_val) if pd.notna(rt_val) and rt_val > 0 else None,
            "avg_rating": round(float(avg_val), 2) if pd.notna(avg_val) else 0.0,
            "poster_path": str(r["poster_path"]),
        }
        if score is not None:
            card["score"] = round(float(score), 4)
        return card

    @staticmethod
    def _clean_filters(filters: dict | None) -> dict | None:
        if not filters:
            return None
        cleaned = {}
        for key in ("year_min", "year_max", "max_runtime"):
            if filters.get(key) is not None and str(filters[key]).strip() != "":
                cleaned[key] = int(filters[key])
        for key in ("language", "genre"):
            if filters.get(key) is not None and str(filters[key]).strip():
                cleaned[key] = str(filters[key]).strip()
        return cleaned or None

    # ---------- tools ----------
    def _keyword_search(self, query: str, filters: dict | None, exclude: set, k: int = 40) -> dict:
        import re
        stop = {"movie","movies","film","films","suggest","recommend","like","watch","next","loved","love","want","some","good","best","the","a","an","i","me","to","of","for","in","on","and","or","with","what","should"}
        terms = [t for t in re.findall(r"[a-z0-9-]+", query.lower()) if t not in stop and len(t) > 2]
        genre_map = {"sci-fi":"sci-fi","scifi":"sci-fi","science":"sci-fi","space":"sci-fi","action":"action","comedy":"comedy","funny":"comedy","horror":"horror","scary":"horror","romance":"romance","romantic":"romance","thriller":"thriller","crime":"crime","drama":"drama","animation":"animation","animated":"animation","adventure":"adventure","fantasy":"fantasy","mystery":"mystery","war":"war","western":"western","documentary":"documentary","children":"children","kids":"children","musical":"musical"}
        wanted = {genre_map[t] for t in terms if t in genre_map}
        if filters and filters.get("genre"):
            wanted.add(str(filters["genre"]).lower())
        scores = {}
        for mid, row in self.meta.iterrows():
            if mid in exclude:
                continue
            genres = str(row.get("genres","")).lower()
            if wanted and not any(g in genres for g in wanted):
                continue
            text = f"{row.get('title','')} {genres} {row.get('overview','')} {row.get('keywords','')}".lower()
            hits = sum(2.0 if t in str(row.get('title','')).lower() else 1.0 for t in terms if t in text)
            genre_bonus = 3.0 * sum(1 for g in wanted if g in genres)
            rating = float(row.get("avg_rating") or 0)
            n = float(row.get("n_ratings") or 0) if "n_ratings" in row else 0
            score = hits + genre_bonus + rating + min(n,300)/300
            if score > rating:
                scores[int(mid)] = score
        return dict(sorted(scores.items(), key=lambda x: -x[1])[:k])

    def search_movies(self, user_id: int | UserContext, query: str, filters: dict | None = None, k: int = 8) -> dict:
        exclude = self._seen(user_id)
        clean_f = self._clean_filters(filters)
        try:
            sem = dict(self.retriever.search(query, k=40, filters=clean_f, exclude=exclude))
            if not sem:
                raise ValueError("empty semantic results")
        except Exception:
            sem = self._keyword_search(query, clean_f, exclude, k=40)
        cf = {m: s for m, s in self._cf_scores(user_id).items() if m in sem}
        pop = {m: self.pop.scores.get(m, 0.0) for m in sem}
        ranked = hybrid_rank(cf=cf, semantic=sem, popularity=pop, exclude=exclude, k=k)
        return {"movies": [self._card(m, s) for m, s in ranked if m in self.meta.index]}

    def get_recommendations(self, user_id: int | UserContext, k: int = 8) -> dict:
        exclude = self._seen(user_id)
        cf = dict(self._cf_recommend(user_id, k=100, exclude=exclude))
        if not cf:  # unknown user or <5 ratings -> popularity fallback
            recs = self.pop.recommend(k=k, exclude=exclude)
            return {
                "movies": [self._card(m, s) for m, s in recs if m in self.meta.index],
                "note": "new user, showing popular movies",
            }
        pop = {m: self.pop.scores.get(m, 0.0) for m in cf}
        ranked = hybrid_rank(cf=cf, popularity=pop, exclude=exclude, k=k)
        return {"movies": [self._card(m, s) for m, s in ranked if m in self.meta.index]}

    def get_movie_details(self, movie_id: int) -> dict:
        if movie_id not in self.meta.index:
            return {"error": f"movie {movie_id} not found"}
        card = self._card(movie_id)
        card["cast"] = self.meta.loc[movie_id]["cast"]
        return {"movies": [card]}

    def save_feedback(self, user_id: int | UserContext, movie_id: int, liked: bool) -> dict:
        if isinstance(user_id, UserContext):
            if liked:
                user_id.liked_ids.add(movie_id)
                user_id.disliked_ids.discard(movie_id)
            else:
                user_id.disliked_ids.add(movie_id)
                user_id.liked_ids.discard(movie_id)
            if user_id.persist_feedback is not None:
                user_id.persist_feedback(movie_id, liked)
            return {"status": "saved", "movie_id": movie_id, "liked": liked}

        fb = self.feedback.setdefault(str(user_id), {"liked": [], "disliked": []})
        key, other = ("liked", "disliked") if liked else ("disliked", "liked")
        if movie_id not in fb[key]:
            fb[key].append(movie_id)
        if movie_id in fb[other]:
            fb[other].remove(movie_id)
        self._save_feedback()
        return {"status": "saved", "movie_id": movie_id, "liked": liked}

    def get_user_history(self, user_id: int | UserContext, k: int = 10) -> dict:
        if isinstance(user_id, UserContext):
            top = sorted(user_id.ratings.items(), key=lambda x: x[1], reverse=True)[:k]
            liked = [self._card(int(m)) for m, _ in top if int(m) in self.meta.index]
            return {"movies": liked}
        top = self.ratings[self.ratings["userId"] == user_id].sort_values("rating", ascending=False).head(k)
        liked = [self._card(int(m)) for m in top["movieId"] if m in self.meta.index]
        return {"movies": liked}

    # ---------- dispatcher ----------
    def call(self, name: str, args: dict, user_id: int | UserContext) -> dict:
        try:
            if name == "search_movies":
                return self.search_movies(user_id, args["query"], args.get("filters"), args.get("k", 8))
            if name == "get_recommendations":
                return self.get_recommendations(user_id, args.get("k", 8))
            if name == "get_movie_details":
                return self.get_movie_details(int(args["movie_id"]))
            if name == "save_feedback":
                return self.save_feedback(user_id, int(args["movie_id"]), bool(args["liked"]))
            if name == "get_user_history":
                return self.get_user_history(user_id, args.get("k", 10))
            return {"error": f"unknown tool {name}"}
        except Exception as e:  # tools must never crash the agent loop
            return {"error": str(e)}


TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "search_movies",
        "description": "Semantic search for movies from a natural-language description (mood, plot, 'like X'). Results are personalised for the user.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "What the user is looking for, in plain language"},
            "filters": {"type": "object", "properties": {
                "year_min": {"type": "integer"}, "year_max": {"type": "integer"},
                "max_runtime": {"type": "integer", "description": "minutes"},
                "language": {"type": "string", "description": "ISO code, e.g. en, hi, fr, es"},
                "genre": {"type": "string", "description": "Single MovieLens genre: Action, Adventure, Animation, Children, Comedy, Crime, Documentary, Drama, Fantasy, Horror, Mystery, Romance, Sci-Fi, Thriller, War, Western"}}},
            "k": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_recommendations",
        "description": "Personalised recommendations from the user's rating history. Use when the user gives no specific request.",
        "parameters": {"type": "object", "properties": {"k": {"type": "integer"}}}}},
    {"type": "function", "function": {
        "name": "get_movie_details",
        "description": "Get full details (plot, cast, runtime) for one movie by id.",
        "parameters": {"type": "object", "properties": {"movie_id": {"type": "integer"}}, "required": ["movie_id"]}}},
    {"type": "function", "function": {
        "name": "save_feedback",
        "description": "Record that the user liked or disliked a movie so future results improve.",
        "parameters": {"type": "object", "properties": {
            "movie_id": {"type": "integer"}, "liked": {"type": "boolean"}}, "required": ["movie_id", "liked"]}}},
    {"type": "function", "function": {
        "name": "get_user_history",
        "description": "Get the movies the user rated highest in the past.",
        "parameters": {"type": "object", "properties": {"k": {"type": "integer"}}}}},
]
