# CineMind — Resume & Interview Reference (`details.md`)

## 1. One-Line Summary
**CineMind** is an end-to-end, full-stack hybrid movie recommendation system combining **SVD Collaborative Filtering**, **FAISS Semantic RAG**, and a **Tool-Calling LLM Agent**, served via **FastAPI** and a **React + Vite + Supabase** web application (with a legacy **Streamlit** demo UI).

---

## 2. Resume Bullet Points (Copy-Paste Ready)

- **Architected a hybrid recommendation engine** blending mean-centered `TruncatedSVD` collaborative filtering (`n_factors=50`), `all-MiniLM-L6-v2` + FAISS (`IndexFlatIP`) semantic search, and Bayesian popularity over `9,742` MovieLens/TMDB-enriched films (`100,836` ratings), improving warm-start **NDCG@10** to **0.1663** (vs. `0.1628` SVD-only and `0.1272` popularity) while enabling cold-start retrieval (`0.0078` Recall@10 vs. `0.0000` CF/popularity).
- **Built a hallucination-free, tool-calling LLM agent** (`MovieAgent` + `ToolBox`, OpenAI-compatible client for Groq/Gemini/Ollama) with deterministic code-only ranking (`src/ranker.py`), achieving **100% tool-selection accuracy** (`40/40` dev, `10/10` held-out), **100% constraint satisfaction** (`14/14` dev, `4/4` held-out), and **0 hallucinated titles**.
- **Engineered production web auth, persistence, and safety** using **React 19 + Vite + React Router**, **Supabase Auth** (asymmetric JWKS JWT verification in FastAPI), and **Postgres Row Level Security (RLS)**, adding new-user SVD fold-in (`>= 5` ratings), per-user sliding-window/daily rate limiting (`429 + Retry-After`), a thread-safe LRU+TTL session cache with DB history rebuild, and an LLM-offline ML fallback (`44` pytest + `15` Vitest tests).

---

## 3. Tech Stack

- **ML / Ranking**: `scikit-learn` (`TruncatedSVD`, `TfidfVectorizer`), `scipy` (sparse CSR), `numpy`, `pandas`
- **RAG / Vector Search**: `sentence-transformers/all-MiniLM-L6-v2` (`local` or HF Inference API `hf_api` mode), `faiss-cpu` (`IndexFlatIP` with two-stage metadata over-fetching)
- **LLM Agent**: `openai` SDK (provider-agnostic via `.env`), 5 JSON-schema tools (`search_movies`, `get_recommendations`, `save_feedback`, `get_movie_details`, `get_user_history`)
- **Backend API**: `FastAPI`, `uvicorn`, `PyJWT` + `cryptography` (asymmetric `ES256`/`RS256` JWKS), `pydantic`
- **Auth & Database**: `Supabase` Auth + Postgres with RLS (`profiles`, `user_ratings`, `feedback`, `watchlist`, `chat_sessions`, `chat_messages`), `web/supabase/schema.sql`
- **Frontend**: `React`, `Vite`, `React Router`, `Framer Motion`, `Lucide React`, `@supabase/supabase-js`, `@fontsource/sora` & `@fontsource/inter`, CSS variables (glassmorphism surfaces + neumorphic controls)
- **Testing & Tooling**: `pytest`, `vitest`, `@testing-library/react`, `oxlint`, Docker (`Dockerfile`), Vercel SPA config (`web/vercel.json`)

---

## 4. Architecture & Request Flow

```text
Browser (React + Vite, Supabase Auth)
   │  Authorization: Bearer <access_token>
   ▼
FastAPI (api/main.py)
   ├─► api/auth.py (JWKS ES256/RS256 verify: sig, exp, iss, aud="authenticated", sub -> user_id)
   ├─► api/rate_limit.py (per-user RPM & daily sliding-window cap -> 429 + Retry-After)
   ├─► api/session_cache.py (thread-safe LRU + TTL MovieAgent cache; rebuilds from DB on eviction)
   ├─► src/agent/agent.py (MovieAgent: tool-calling loop, rollback messages on transient LLM error)
   │      └─► src/agent/tools.py (ToolBox + UserContext)
   │             ├─► src/ml/cf.py (SVD scores + new-user fold-in)
   │             ├─► src/rag/retriever.py (FAISS semantic search + year/runtime/lang/genre filters)
   │             └─► src/ranker.py (min-max normalized blend: 0.7 CF + 0.2 Semantic + 0.1 Pop)
   └─► api/supabase_db.py (PostgREST with anon key + user JWT so Postgres RLS enforces isolation)
```

---

## 5. Evaluation Metrics (Observed)

### Warm-Start Offline Evaluation (`ml-latest-small`, `596` test users)
| Model | Precision@10 | Recall@10 | NDCG@10 |
|-------|--------------|-----------|---------|
| Popularity | 0.0977 | 0.0776 | 0.1272 |
| CF (SVD, `n=50`) | 0.1164 | 0.1040 | 0.1628 |
| Content-Based (TF-IDF) | 0.0059 | 0.0111 | 0.0102 |
| RAG only | 0.0143 | 0.0154 | 0.0226 |
| Hybrid (RAG candidates, `0.7/0.2/0.1`) | 0.0215 | 0.0241 | 0.0441 |
| **Hybrid (union: CF top-100 ∪ RAG top-40)** | **0.1183** | **0.1057** | **0.1663** |

### Cold-Start Evaluation (`972` hidden movies, `353` users)
| Model | Cold-Start Recall@10 |
|-------|----------------------|
| Popularity | 0.0000 |
| CF (SVD, `n=50`) | 0.0000 |
| **RAG only** | **0.0078** |
| Hybrid (RAG candidates) | 0.0035 |
| Hybrid (union) | 0.0035 |

### Agent Evaluation (`src/agent/eval_agent.py`)
| Eval Set | Model | Tool Acc | Filter Acc | Constraint Sat | Hallucinated Titles |
|----------|-------|----------|------------|----------------|---------------------|
| 40-query dev (`tests/agent_queries.json`) | `openai/gpt-oss-120b` | **100.0% (40/40)** | **85.7% (12/14)** | **100.0% (14/14)** | **0** |
| 10-query held-out (`tests/agent_queries_heldout.json`) | `openai/gpt-oss-20b` | **100.0% (10/10)** | **75.0% (3/4)** | **100.0% (4/4)** | **0** |

- **Automated Test Suites**: `44` backend tests (`pytest -q`) + `15` frontend tests (`npm test`), `0` `oxlint` warnings/errors.

---

## 6. Key Interview Talking Points & Trade-Offs

1. **Why does the LLM never compute or alter ranking scores?**
   - Determinism, reproducibility, and zero token waste: `src/ranker.py` scores candidates in milliseconds using validation-tuned weights (`0.7 / 0.2 / 0.1`). The LLM handles intent/constraint parsing, multi-turn memory, and grounded 1-sentence explanations from tool results only (`0` hallucinated titles).
2. **How do you handle cold-start users and cold-start movies?**
   - **New users**: Onboarding collects favorite genres + ratings; `SVDRecommender.score_from_ratings()` computes an online fold-in vector (`sum((r - mean) * item_factors)`) without retraining SVD. If `< 5` ratings or flat/identical ratings (zero centered vector), it falls back cleanly to Bayesian Popularity.
   - **Unrated movies**: CF scores `0.0000`, while FAISS RAG retrieves them via TMDB plot + genre embeddings.
3. **How are user identity and data isolated across services?**
   - FastAPI verifies Supabase JWTs locally via cached **JWKS** (`ES256`/`RS256`, checking signature, `exp`, `iss`, `aud="authenticated"`, rejecting `alg: none`) and extracts `sub` strictly from the verified token.
   - `SupabaseStore` queries PostgREST using the **anon key + user's Bearer JWT** (never trusting client `user_id` params, and keeping Postgres RLS active). The `SUPABASE_SERVICE_ROLE_KEY` is isolated strictly to `admin_delete_user()` (`DELETE /me/account`) and `scripts/fetch_artifacts.py`.
4. **How did you handle metadata filtering in FAISS?**
   - `IndexFlatIP` has no native SQL filter, so `Retriever.search()` uses **two-stage over-fetching** (`max(k*20, 200)` first, falling back to full scan if needed) and excludes records with `0` or missing `runtime`/`year` so constraints like *"under 2 hours"* are never violated.
5. **What production/reliability safeguards did you implement?**
   - **Memory optimization**: Measured backend RSS at `638.9 MB` with local PyTorch/MiniLM (`219.3 MB` base without `torch`), so added optional `EMBEDDING_PROVIDER=hf_api` to fit `512 MB` free-tier hosts.
   - **Resilience**: Thread-safe (`RLock`) sliding-window rate limiter (`429` + `Retry-After`), LRU+TTL `MovieAgent` cache with DB history rebuild on eviction, message rollback on mid-loop LLM failure, and automatic ML fallback (`fallback: true`) if Groq errors/rate-limits.
