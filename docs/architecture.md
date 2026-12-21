# CineMind — System Architecture

## Overview

CineMind is a three-layer conversational movie recommendation system:

1. **Classical ML (`src/ml/`)**: TruncatedSVD collaborative filtering (`n_factors=50`), Bayesian Popularity baseline, and TF-IDF Content-Based baseline.
2. **RAG (`src/rag/`)**: Sentence-transformer embeddings (`all-MiniLM-L6-v2`) indexed in FAISS (`IndexFlatIP`) with strict metadata filtering (`year_min`, `year_max`, `max_runtime`, `language`, `genre`).
3. **Agentic Layer (`src/agent/`)**: OpenAI-compatible tool-calling agent (`MovieAgent` + `ToolBox`) that parses intent, selects tools, remembers session feedback, and generates grounded explanations.

## Architecture Diagram

```mermaid
flowchart TD
    UI["Streamlit Chat UI (frontend/app.py)"] -->|HTTP| API["FastAPI Backend (api/main.py)"]
    API -->|"POST /chat"| Agent["MovieAgent (LLM + Tool Calling)"]
    API -->|"LLM error fallback"| Tools
    Agent -->|"Tool calls"| Tools["ToolBox (src/agent/tools.py)"]
    Tools -->|"CF scores"| ML["SVD + Popularity (src/ml/)"]
    Tools -->|"Semantic + filters"| RAG["FAISS + MiniLM Retriever (src/rag/)"]
    Tools -->|"Metadata & feedback"| DB["movies_enriched.csv & feedback.json"]
    ML --> Ranker["Hybrid Ranker (src/ranker.py)"]
    RAG --> Ranker
    Ranker -->|"Ranked movie_ids"| Tools
    Tools -->|"Grounded movie cards"| Agent
    Agent -->|"1-sentence explanations"| UI
```

## Request Flow (`POST /chat`)

1. User sends a message in English or Hinglish (`user_id`, `session_id`, `message`).
2. `MovieAgent` (with `SYSTEM_PROMPT` and `TOOL_SPECS`) decides which tool(s) to call:
   - `search_movies(query, filters, k)` for descriptive queries, *"like X"*, or metadata constraints.
   - `get_recommendations(k)` for generic *"recommend something"* requests (falls back to Popularity for unknown users).
   - `save_feedback(movie_id, liked)` to persist likes/dislikes in `feedback.json` and exclude seen/disliked items.
   - `get_movie_details(movie_id)` or `get_user_history(k)` for follow-up questions.
3. `ToolBox` executes the tool, calls `hybrid_rank(...)` in `src/ranker.py` (`w_cf * norm(cf) + w_sem * norm(sem) + w_pop * norm(pop)`), and returns structured movie cards from `movies_enriched.csv`.
4. `MovieAgent` formats one-sentence grounded explanations using only fields from the tool output.
5. If the LLM raises an auth, rate-limit, connection, or unexpected error, `/chat` logs only the exception type and returns `get_recommendations` cards (`HTTP 200`, `fallback: true`).

## Key Design Decisions

### Why the LLM Never Computes Ranking Scores
- **Determinism & reproducibility**: `src/ranker.py` uses fixed min-max normalization and tunable weights (`0.7 / 0.2 / 0.1`), allowing offline validation-split tuning (`eval_hybrid.py`).
- **Latency & cost**: Scoring `9,742` movies in NumPy/FAISS takes milliseconds without burning LLM tokens.
- **Zero hallucinations**: Every recommended movie ID and title originates from `movies_enriched.csv` via `ToolBox`.

### Why Hybrid (CF + RAG)?
- **Warm-start**: `Hybrid (union)` (`0.1663` NDCG@10) outperforms CF-only (`0.1628`) and Popularity (`0.1272`) on `ml-latest-small`.
- **Cold-start**: CF and Popularity score `0.0000` Recall@10 on movies with zero training ratings, while RAG (`0.0078`) and Hybrid (`0.0035`) still retrieve them.
- **Natural-language & constraints**: CF alone cannot interpret *"a comedy under 100 minutes"* or *"2015 ke baad ki thriller"*.
