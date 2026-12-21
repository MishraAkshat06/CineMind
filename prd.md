# PRD: CineMind — Hybrid Movie Recommendation System with RAG and Agentic AI

**Version:** 1.0
**Status:** Draft
**Type:** Academic / Portfolio project
**Estimated effort:** 3–4 weeks (part-time)

---

## 1. Overview

CineMind is a conversational movie recommendation system that combines three layers:

1. **Classical ML** (collaborative filtering) for personalised ranking based on user ratings.
2. **RAG (Retrieval-Augmented Generation)** for semantic search over movie plots, genres, cast and reviews.
3. **Agentic AI** (LLM with tool calling) that understands natural-language requests, decides which tools to call, refines results over multiple turns, and explains each recommendation.

The ML model handles ranking, the RAG layer handles understanding "what the user means", and the agent orchestrates everything.

## 2. Problem Statement

- Traditional recommenders (collaborative filtering) cannot handle free-form requests like *"something like Inception but easier to follow, under 2 hours"*.
- They also suffer from the **cold-start problem**: new users and new movies have no ratings.
- Recommendations usually come without an explanation, so users do not know why a movie was suggested.
- Most student recommender projects stop at a notebook with a single model and no real evaluation or interface.

## 3. Goals

| # | Goal |
|---|------|
| G1 | Build a working ML recommender with measurable offline metrics. |
| G2 | Add a RAG layer that supports natural-language and cold-start movie search. |
| G3 | Build an agent that selects tools, handles multi-turn feedback and explains results. |
| G4 | Compare CF-only vs RAG-only vs Hybrid with real numbers. |
| G5 | Ship a usable chat interface and a documented API. |

## 4. Non-Goals

- Real-time streaming or large-scale production deployment.
- Training or fine-tuning a large language model.
- Video playback, payments, or user authentication beyond a basic user ID.
- Letting the LLM compute ranking scores (ranking stays in the ML/ranker code).

## 5. Target Users

- **Primary:** Movie watchers who want personalised suggestions through a chat interface.
- **Secondary (project context):** Evaluators, recruiters and interviewers reviewing the project as a portfolio piece.

### User stories

1. As a user, I want to describe what I feel like watching in plain language and get relevant movies.
2. As a user, I want recommendations based on my past ratings.
3. As a user, I want to say "I didn't like that" and get better suggestions in the same chat.
4. As a user, I want a short reason for every recommendation.
5. As a user, I want to filter by year, language, genre and runtime.
6. As a user, I want to see poster, cast, rating and plot for each movie.

## 6. Functional Requirements

### 6.1 Data layer
- **FR-1:** Load MovieLens (1M for development, optionally 25M) ratings, movies and links.
- **FR-2:** Enrich movies with TMDB metadata (plot, genres, cast, keywords, runtime, language, poster URL).
- **FR-3:** Join datasets using `links.csv` (`movieId` ↔ `tmdbId`) and clean missing or duplicate records.
- **FR-4:** Store processed data in versioned files (Parquet/CSV) and a lightweight DB (SQLite or MongoDB).

### 6.2 ML recommender
- **FR-5:** Implement a popularity baseline.
- **FR-6:** Implement collaborative filtering (SVD / ALS).
- **FR-7:** Implement content-based similarity (TF-IDF on genres and plot).
- **FR-8 (optional/stretch):** Implement Neural CF or a two-tower model in PyTorch.
- **FR-9:** Expose `get_recommendations(user_id, k)` returning ranked movies with scores.

### 6.3 RAG layer
- **FR-10:** Build one text document per movie (title + genres + plot + cast + keywords).
- **FR-11:** Generate embeddings (e.g. `all-MiniLM-L6-v2` or an API-based embedding model).
- **FR-12:** Store embeddings in a vector store (FAISS or ChromaDB).
- **FR-13:** Expose `search_movies(query, filters, k)` with metadata filtering (year, language, runtime, genre).
- **FR-14:** Support cold-start: movies with zero ratings must still be retrievable.

### 6.4 Hybrid ranker
- **FR-15:** Combine scores:
  `final_score = w1 * cf_score + w2 * semantic_score + w3 * popularity`
- **FR-16:** Weights must be configurable and tunable via a config file.
- **FR-17:** Filter out movies the user has already rated or marked as disliked.

### 6.5 Agent layer
- **FR-18:** The agent uses an LLM with tool calling (LangGraph or plain function calling).
- **FR-19:** Tools available to the agent:

| Tool | Purpose |
|------|---------|
| `search_movies(query, filters)` | Semantic search via RAG |
| `get_recommendations(user_id, k)` | Personalised list from ML model |
| `get_movie_details(movie_id)` | Metadata from TMDB or local DB |
| `save_feedback(user_id, movie_id, like/dislike)` | Update user preferences |
| `get_user_history(user_id)` | Fetch rated/liked movies |

- **FR-20:** The agent parses a user message into intent and structured filters (genre, runtime, language, mood).
- **FR-21:** The agent maintains session memory (disliked genres, seen movies, stated preferences).
- **FR-22:** The agent generates a short grounded explanation for each recommendation, using only retrieved data.
- **FR-23:** The agent must self-correct: if results contain already-seen movies or violate filters, it re-queries.

### 6.6 API
- **FR-24:** REST API (FastAPI) with endpoints:
  - `POST /chat` — send a message, receive recommendations and explanation
  - `GET /recommendations/{user_id}` — ML-only recommendations
  - `GET /search?q=` — RAG-only search
  - `POST /feedback` — save like/dislike
  - `GET /movies/{id}` — movie details

### 6.7 Frontend
- **FR-25:** Chat interface (React or Streamlit) with message history.
- **FR-26:** Movie cards showing poster, title, year, rating, genres and "why recommended".
- **FR-27:** Like/dislike buttons on each card that call the feedback endpoint.
- **FR-28:** Filter panel (optional): year, language, runtime.

## 7. Non-Functional Requirements

| Area | Requirement |
|------|-------------|
| Performance | Chat response within ~5 seconds for typical queries; ML-only recommendation under 500 ms |
| Reliability | Graceful fallback to ML-only or popularity results if the LLM or vector store fails |
| Reproducibility | Fixed random seeds, `requirements.txt`, config-driven experiments |
| Cost | Prefer free tiers or local models (Gemini free tier, Groq, Ollama) |
| Security | API keys in environment variables, never committed to the repo |
| Maintainability | Modular code, type hints, docstrings, README with setup steps |

## 8. System Architecture

```
            ┌────────────────────┐
            │   Chat Frontend    │
            └─────────┬──────────┘
                      │ HTTP
            ┌─────────▼──────────┐
            │   FastAPI Backend  │
            └─────────┬──────────┘
                      │
            ┌─────────▼──────────┐
            │    Agent (LLM +    │
            │    tool calling)   │
            └──┬──────┬───────┬──┘
               │      │       │
     ┌─────────▼┐  ┌──▼─────┐ ┌▼──────────┐
     │ ML Model │  │  RAG   │ │ TMDB API /│
     │ (CF/NCF) │  │ Vector │ │ Local DB  │
     │          │  │ Store  │ │           │
     └─────────┬┘  └──┬─────┘ └───────────┘
               │      │
            ┌──▼──────▼──┐
            │  Hybrid    │
            │  Ranker    │
            └────────────┘
```

### Request flow
1. User sends a message.
2. Agent parses intent and filters.
3. Agent calls `get_recommendations` and/or `search_movies`.
4. Hybrid ranker merges and re-ranks candidates, removing seen/disliked movies.
5. Agent generates explanations grounded in retrieved metadata.
6. Frontend renders movie cards; feedback is stored and used in the next turn.

## 9. Tech Stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.10+ |
| ML | scikit-learn, scikit-surprise or implicit, PyTorch (optional NCF) |
| Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) or API embeddings |
| Vector store | FAISS or ChromaDB |
| LLM | Gemini / Groq / OpenAI API or local model via Ollama |
| Agent framework | LangGraph (or LangChain / plain tool calling) |
| Backend | FastAPI |
| Frontend | React or Streamlit |
| Database | SQLite or MongoDB |
| Data sources | MovieLens, TMDB API |
| Tooling | Git, pytest, python-dotenv, Docker (optional) |

## 10. Evaluation Plan

### 10.1 ML metrics (offline)
- Precision@K, Recall@K, NDCG@K, MAP@K (K = 5, 10)
- RMSE / MAE for rating-prediction models
- Coverage and diversity of recommendations

### 10.2 Comparison experiments

| Model | Precision@10 | Recall@10 | NDCG@10 | Cold-start performance |
|-------|--------------|-----------|---------|------------------------|
| Popularity | – | – | – | – |
| CF only | – | – | – | – |
| RAG only | – | – | – | – |
| **Hybrid** | – | – | – | – |

(Table to be filled with real results and included in the README and report.)

### 10.3 Agent evaluation
- Build a test set of 30–50 natural-language queries with expected filters/tools.
- Measure **tool-selection accuracy**, **filter-extraction accuracy**, and **constraint satisfaction rate** (e.g. runtime < 120 min is respected).
- Manual rating of explanation quality (grounded vs hallucinated) on a sample.

## 11. Success Metrics

- Hybrid model outperforms the CF-only baseline on NDCG@10 or cold-start recall.
- At least 85% tool-selection accuracy on the agent test set.
- Zero hallucinated movie titles in agent responses (all titles must exist in the database).
- End-to-end demo runs from a clean setup using the README instructions.

## 12. Milestones and Timeline

| Week | Milestone | Deliverables |
|------|-----------|--------------|
| 1 | Data + ML baseline | Cleaned dataset, EDA notebook, popularity/CF/content baselines, evaluation script |
| 2 | RAG layer + hybrid ranker | Embeddings, vector store, `search_movies`, hybrid scoring, comparison table |
| 3 | Agent + API | Tools, LangGraph flow, session memory, FastAPI endpoints, agent test set |
| 4 | Frontend + polish | Chat UI, movie cards, README, demo video/screenshots, final report |

## 13. Proposed Folder Structure

```
cinemind/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/            # EDA and experiments
├── src/
│   ├── ml/               # CF, content-based, NCF, evaluation
│   ├── rag/              # embeddings, vector store, retriever
│   ├── agent/            # tools, prompts, LangGraph flow, memory
│   ├── ranker.py         # hybrid scoring
│   └── config.py
├── api/                  # FastAPI app
├── frontend/             # React or Streamlit app
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

## 14. Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| LLM hallucinates movies or facts | Wrong recommendations | Ground responses only in retrieved data; validate titles against DB |
| API rate limits / cost | Development blocked | Use free tiers, caching, local models via Ollama |
| TMDB data missing for some movies | Weak RAG documents | Drop or down-weight movies with no plot; fall back to genres/tags |
| Scope creep | Project unfinished | Build in phases; each phase must work on its own; treat NCF and multi-agent as stretch goals |
| Slow response from agent loops | Poor UX | Limit max tool-call steps; cache embeddings and popular queries |
| Weak evaluation of agent | Hard to prove quality | Create a fixed test query set early |

## 15. Stretch Goals

- Multi-agent setup: Retriever, Ranker, Explainer and Critic agents.
- Group recommendation: merge preferences of 2–4 users.
- Mood-based recommendation mode.
- Diversity and novelty re-ranking.
- Review summarisation per movie.
- Streaming availability lookup.
- Dockerised deployment.

## 16. Open Questions

1. Which LLM provider will be used (cloud free tier vs local Ollama)?
2. MovieLens 1M or 25M as the final dataset?
3. React or Streamlit for the frontend?
4. Will a neural model (NCF/two-tower) be included or kept as a stretch goal?

## 17. Definition of Done

- All Week 1–4 deliverables are complete and committed.
- Evaluation table is filled with real numbers.
- README explains setup, architecture, and how to run the demo.
- The app runs end-to-end locally from a fresh clone.
