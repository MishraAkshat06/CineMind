"""Central configuration: paths, env vars and ranker weights."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = Path(os.getenv("CINEMIND_DATA_DIR", ROOT / "data" / "processed"))

# Files produced by the pipeline
MOVIES_ENRICHED_PATH = DATA_PROCESSED / "movies_enriched.csv"
RATINGS_PATH = DATA_PROCESSED / "ratings.csv"
TMDB_CACHE_PATH = DATA_PROCESSED / "tmdb_cache.json"
CF_MODEL_PATH = DATA_PROCESSED / "cf_model.pkl"
FAISS_INDEX_PATH = DATA_PROCESSED / "movies.faiss"
FAISS_IDS_PATH = DATA_PROCESSED / "movies_faiss_ids.json"
FEEDBACK_PATH = DATA_PROCESSED / "feedback.json"

# External services
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-120b")
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
HF_TOKEN = os.getenv("HF_TOKEN", "").strip()

# Hybrid ranker weights
WEIGHTS = {
    "cf": float(os.getenv("W_CF", 0.5)),
    "semantic": float(os.getenv("W_SEMANTIC", 0.4)),
    "popularity": float(os.getenv("W_POPULARITY", 0.1)),
}

# Agent limits
MAX_AGENT_STEPS = 5
RANDOM_SEED = 42

# Web auth & CORS (W2/W3)
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "").strip()
# Admin-only key (only for isolated admin operations like W5 account deletion; not used by /me/*)
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip() and origin.strip() != "*"
]
ALLOW_LEGACY_UNAUTH_ENDPOINTS = (
    os.getenv("ALLOW_LEGACY_UNAUTH_ENDPOINTS", "false").strip().lower() in ("1", "true", "yes")
)

# W5 rate limiting & bounded agent cache (in-memory, single server process)
CHAT_RATE_LIMIT_PER_MIN = int(os.getenv("CHAT_RATE_LIMIT_PER_MIN", 10))
CHAT_DAILY_LIMIT = int(os.getenv("CHAT_DAILY_LIMIT", 100))
CHAT_MAX_MESSAGE_CHARS = int(os.getenv("CHAT_MAX_MESSAGE_CHARS", 1000))
AGENT_CACHE_MAX_SESSIONS = int(os.getenv("AGENT_CACHE_MAX_SESSIONS", 100))
AGENT_CACHE_TTL_SECONDS = int(os.getenv("AGENT_CACHE_TTL_SECONDS", 1800))
