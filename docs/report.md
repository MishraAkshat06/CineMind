# CineMind — Project Report

## 1. Problem Statement
Traditional collaborative filtering (CF) recommenders rely purely on historical user-item interactions. They cannot answer free-form natural-language requests (*"emotional space movie under 2 hours"*), fail completely on cold-start items with zero ratings, and provide no explanation for why a movie was recommended. CineMind addresses all three gaps by combining classical ML, FAISS-backed RAG, and a tool-calling LLM agent behind a FastAPI + Streamlit application.

## 2. Dataset & Exploratory Analysis
- **Source**: MovieLens `ml-latest-small` (`100,836` ratings, `9,742` movies, `610` users) enriched via the TMDB API (`src/data/prepare_data.py`).
- **Sparsity**: `~98.3%` sparse user-item matrix; strong long-tail popularity distribution.
- **Metadata coverage**: `9,618 / 9,742` (**98.73%**) movies have a TMDB plot overview; `124` (`1.27%`) have empty overviews and `123` (`1.26%`) have `runtime == 0`.
- **Missing-metadata policy**: Keep all `9,742` movies in `movies_enriched.csv` so CF scores all rated items; RAG falls back to title + genres when plot is empty; strict metadata filters (`max_runtime`, `year_min`, `year_max`, `language`) exclude records with `0` or missing values so constraints are never violated.

## 3. Modeling & Hybrid Approach
- **Popularity**: Bayesian damped average rating (`min_votes=20`).
- **Collaborative Filtering (`src/ml/cf.py`)**: Mean-centered `TruncatedSVD` (`n_factors` tuned over `{20, 50, 100}` on a `12.5%` validation split; `n=50` selected with val `NDCG@10=0.0980`).
- **Content-Based (`src/ml/content_based.py`)**: TF-IDF (`genres + overview`, `1-2` n-grams, `max_features=10000`) with rating-weighted user profiles (`rating >= 4.0`).
- **RAG (`src/rag/`)**: `sentence-transformers/all-MiniLM-L6-v2` embeddings in `faiss.IndexFlatIP` with two-stage over-fetching.
- **Hybrid Ranker (`src/ranker.py`)**: Min-max normalized linear blend with validation-tuned weights (`W_CF=0.7, W_SEMANTIC=0.2, W_POPULARITY=0.1`). Evaluated in two modes:
  - `Hybrid (RAG candidates)`: re-ranks top-40 RAG hits (search mode).
  - `Hybrid (union)`: ranks CF top-100 ∪ RAG top-40.

## 4. Offline Evaluation Results (`ml-latest-small`, `596` test users)

| Model | Precision@10 | Recall@10 | NDCG@10 |
|-------|--------------|-----------|---------|
| Popularity | 0.0977 | 0.0776 | 0.1272 |
| CF (SVD, n=50) | 0.1164 | 0.1040 | 0.1628 |
| Content-Based (TF-IDF) | 0.0059 | 0.0111 | 0.0102 |
| RAG only | 0.0143 | 0.0154 | 0.0226 |
| Hybrid (RAG candidates, 0.7/0.2/0.1) | 0.0215 | 0.0241 | 0.0441 |
| **Hybrid (union, 0.7/0.2/0.1)** | **0.1183** | **0.1057** | **0.1663** |

### Cold-Start Evaluation (`972` hidden movies, `353` users)

| Model | Cold-Start Recall@10 |
|-------|----------------------|
| Popularity | 0.0000 |
| CF (SVD, n=50) | 0.0000 |
| **RAG only** | **0.0078** |
| Hybrid (RAG candidates) | 0.0035 |
| Hybrid (union) | 0.0035 |

**Key takeaway**: `Hybrid (union)` achieves the highest warm-start metrics (`0.1663` NDCG@10 vs `0.1628` for CF), while `Hybrid (RAG candidates)` nearly doubles RAG-only (`0.0441` vs `0.0226`). On cold-start items, CF and Popularity drop to `0.0000`, whereas RAG and Hybrid still retrieve relevant unrated movies.

## 5. Agent Evaluation (`src/agent/eval_agent.py`)

| Eval Set | Model | Tool Acc | Filter Acc | Constraint Sat | Hallucinated Titles |
|----------|-------|----------|------------|----------------|---------------------|
| 40-query dev (`agent_queries.json`) | `openai/gpt-oss-120b` | **40/40 (100.0%)** | **12/14 (85.7%)** | **14/14 (100.0%)** | **0** *(post-`_norm_title`)* |
| 10-query held-out (`agent_queries_heldout.json`) | `openai/gpt-oss-20b` | **10/10 (100.0%)** | **3/4 (75.0%)** | **4/4 (100.0%)** | **0** |

- All 3 filter "misses" across both sets were strict inequality interpretations (`"after 2014"` → `2015`, `"before 2000"` → `1999`, `"after 2012"` → `2013`), and `100%` of returned movies satisfied all `must_satisfy` constraints.
- Multi-turn scenarios in `notebooks/04_agent_demo.ipynb` verified session memory, negative feedback exclusion, `get_movie_details`, and Hinglish responses.

## 6. Limitations & Future Work
- **Dataset scale**: Experiments used `ml-latest-small` (`100k` ratings); `ml-25m` would strengthen CF and cold-start recall.
- **Persistence**: User feedback and agent sessions are stored in JSON / memory rather than a multi-user database.
- **Future work**: Neural CF (`ncf.py`), diversity/MMR re-ranking in `ranker.py`, and Dockerized deployment.
