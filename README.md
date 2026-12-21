# 🎬 CineMind — Hybrid Movie Recommender (ML + RAG + Agentic AI)

A conversational movie recommender that combines:

- **Collaborative filtering** (SVD) for personalised ranking
- **RAG** (sentence-transformers + FAISS) for natural-language and cold-start search
- **An LLM agent** with tool calling for intent parsing, multi-turn feedback and explanations

See [`prd.md`](prd.md) for the full product requirements and [`tasks.md`](tasks.md) for the build checklist.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in your keys
```

You need:
- an **LLM key** from any OpenAI-compatible provider (Groq / Gemini free tiers, or run Ollama locally)
- a free **TMDB API key** (themoviedb.org) for plots, cast and posters

## Run the pipeline (in order)

```bash
# 1. Download MovieLens (CSV version) and unzip into data/raw/
#    https://grouplens.org/datasets/movielens/  -> ml-latest-small for development
#    Expected: data/raw/ml-latest-small/ratings.csv

# 2. Prepare + enrich data  (use --limit 500 first to test quickly)
python -m src.data.prepare_data --dataset ml-latest-small

# 3. Train ML models and print baseline metrics
python -m src.ml.train

# 4. Build the vector index for RAG
python -m src.rag.build_index

# 5. Start the backend (terminal 1)
uvicorn api.main:app --reload

# 6. Start the legacy Streamlit chat UI (terminal 2; requires ALLOW_LEGACY_UNAUTH_ENDPOINTS=true in .env)
streamlit run frontend/app.py
```

## Project structure

```
cinemind/
├── data/                 # raw + processed (git-ignored)
├── notebooks/            # EDA and experiments
├── src/
│   ├── config.py         # paths, env vars, ranker weights
│   ├── data/             # MovieLens + TMDB preparation
│   ├── ml/               # baselines, SVD CF, metrics, training
│   ├── rag/              # index builder + retriever
│   ├── agent/            # tools + tool-calling agent
│   └── ranker.py         # hybrid scoring (pure code, no LLM)
├── api/main.py           # FastAPI endpoints
├── frontend/app.py       # Streamlit chat UI
├── tests/                # pytest unit tests
├── prd.md
└── tasks.md
```

## API

| Endpoint | Purpose |
|----------|---------|
| `POST /chat` | Chat with the agent `{user_id, session_id, message}` |
| `GET /recommendations/{user_id}` | ML-only recommendations |
| `GET /search?q=...` | RAG + hybrid search |
| `POST /feedback` | Save like/dislike |
| `GET /movies/{id}` | Movie details |

## Tests

```bash
pytest -q
```

## Results (ml-latest-small, holdout split, 596 users)

| Model | Precision@10 | Recall@10 | NDCG@10 |
|-------|--------------|-----------|---------|
| Popularity | 0.0977 | 0.0776 | 0.1272 |
| CF (SVD, n=50) | 0.1164 | 0.1040 | 0.1628 |
| Content-Based (TF-IDF) | 0.0059 | 0.0111 | 0.0102 |
| RAG only | 0.0143 | 0.0154 | 0.0226 |
| Hybrid (RAG candidates, 0.7/0.2/0.1) | 0.0215 | 0.0241 | 0.0441 |
| **Hybrid (union, 0.7/0.2/0.1)** | **0.1183** | **0.1057** | **0.1663** |

### Cold-Start Evaluation (10% movies = 972 items hidden from training, 353 users)

| Model | Cold-Start Recall@10 |
|-------|----------------------|
| Popularity | 0.0000 |
| CF (SVD, n=50) | 0.0000 |
| RAG only | 0.0078 |
| Hybrid (RAG candidates) | 0.0035 |
| Hybrid (union) | 0.0035 |

> `Hybrid (union)` (CF top-100 ∪ RAG top-40) achieves `0.1663` NDCG@10 vs `0.1628` for CF-only, while `Hybrid (RAG candidates)` scores `0.0441` vs `0.0226` for RAG-only. RAG and Hybrid also recommend unrated cold-start movies (`0.0078` / `0.0035` Recall@10 where Popularity and CF score `0.0000`) and handle natural-language queries with metadata filters.

### Agent Evaluation

| Eval Set | Model | Tool Accuracy | Filter Accuracy | Constraint Satisfaction | Hallucinated Titles |
|----------|-------|---------------|-----------------|-------------------------|---------------------|
| 40-query dev (`tests/agent_queries.json`) | `openai/gpt-oss-120b` | 100.0% (40/40) | 85.7% (12/14) | 100.0% (14/14) | 0 |
| 10-query held-out (`tests/agent_queries_heldout.json`) | `openai/gpt-oss-20b` | 100.0% (10/10) | 75.0% (3/4) | 100.0% (4/4) | 0 |

## Documentation & Screenshots

- [Architecture (`docs/architecture.md`)](docs/architecture.md)
- [Project Report (`docs/report.md`)](docs/report.md)
- Screenshots: [API Docs](docs/screenshots/api_docs.png) · [Chat & Cards](docs/screenshots/ui_chat_cards.png) · [LLM Fallback](docs/screenshots/ui_fallback.png)

## Design notes

- The LLM **never** computes ranking scores; it parses intent, picks tools and explains results.
- Every recommended title comes from a tool result, so the agent cannot invent movies.
- Unknown users fall back to popularity; new movies are still findable through RAG (cold start).

## Attribution

This product uses the TMDB API but is not endorsed or certified by TMDB.
