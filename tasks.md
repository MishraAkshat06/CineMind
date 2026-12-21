# Build Checklist

Work phase by phase. Each phase should run on its own before you move on.

## Phase 0 — Setup
- [x] Create venv, install `requirements.txt`
- [x] Copy `.env.example` to `.env`, add LLM + TMDB keys
- [x] Download MovieLens (CSV) into `data/raw/`
- [x] `git init`, first commit

## Phase 1 — Data (Week 1)
- [x] Run `python -m src.data.prepare_data --limit 500` (sanity check)
- [x] Run full enrichment, verify `data/processed/movies_enriched.csv`
- [x] EDA notebook: rating distribution, long-tail, missing plots
- [x] Decide how to treat movies with no TMDB data

## Phase 2 — ML (Week 1)
- [x] Run `python -m src.ml.train`, record Popularity vs SVD metrics
- [x] Tune `n_factors`, try ALS or content-based (TF-IDF) as extra baselines
- [ ] (Stretch) Neural CF / two-tower model in PyTorch
- [x] Paste results into README table

## Phase 3 — RAG (Week 2)
- [x] Run `python -m src.rag.build_index`
- [x] Test `Retriever.search()` with 10 sample queries in a notebook
- [x] Verify filters (year, runtime, language, genre)
- [x] Cold-start check: a movie with zero ratings must still be retrievable

## Phase 4 — Hybrid + Evaluation (Week 2)
- [x] Tune weights in `.env` (`W_CF`, `W_SEMANTIC`, `W_POPULARITY`)
- [x] Write `src/ml/eval_hybrid.py` comparing CF-only vs RAG-only vs Hybrid
- [x] Add cold-start evaluation (hide all ratings for a sample of movies)
- [x] Fill the full results table in README

## Phase 5 — Agent (Week 3)
- [x] Test each tool directly through `ToolBox` before using the LLM
- [x] Run the agent in a notebook with 5 sample conversations
- [x] Create `tests/agent_queries.json` (30-50 queries with expected tool + filters)
- [x] Measure tool-selection accuracy and constraint satisfaction
- [x] Check for hallucinated titles (should be zero)

## Phase 6 — API + UI (Week 3-4)
- [x] Start API, test every endpoint at `http://localhost:8000/docs`
- [x] Run Streamlit UI end to end (chat, cards, like/dislike)
- [x] Add graceful fallback when the LLM call fails

## Phase 7 — Polish (Week 4)
- [x] `pytest -q` passes
- [x] README results table filled with real numbers
- [x] Screenshots / short demo video (screenshots captured; 2-min demo script ready)
- [x] Test the whole setup from a fresh clone

## Stretch goals
- [ ] Multi-agent: Retriever, Ranker, Explainer, Critic
- [ ] Group recommendations (merge 2-4 users)
- [ ] Mood mode
- [ ] Diversity / novelty re-ranking
- [ ] Docker setup
