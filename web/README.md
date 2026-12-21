# CineMind Web App

React + Vite frontend for CineMind, the hybrid movie recommender. It talks
to the FastAPI backend in the repo root (`api/`, `src/`) and uses Supabase
for login and user data. Login is required for every useful page, so the
`.env` files below are not optional.

## Setup (in this order)

1. **Root `.env`** (repo root, copy from `.env.example`) filled with:
   `LLM_API_KEY`, `TMDB_API_KEY`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`.
2. **`web/.env`** (copy from `web/.env.example`) filled with:
   `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, and
   `VITE_API_BASE_URL=/api`.
3. **Data artifacts** present in `data/processed/` — run the data
   pipeline from the root README, or fetch them with
   `python scripts/fetch_artifacts.py`.
4. **Backend first**, from the repo root:

   ```bash
   uvicorn api.main:app --reload
   ```

   Wait for the model warmup to finish, then check that
   http://127.0.0.1:8000/health returns `{"status":"ok"}`.
5. **Frontend**, in a second terminal:

   ```bash
   cd web
   npm install
   npm run dev
   ```

   Open http://localhost:5173. In dev, Vite proxies `/api` to the
   backend at `http://127.0.0.1:8000` (see `vite.config.js`).

If the backend is not running, the app shows a red banner saying so;
start the backend and the banner clears on its own.

## API endpoints used

Defined in `src/config/api.js`; all `/me/*` routes require the Supabase
login token.

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Backend health check |
| GET | `/me` | Current user |
| GET, PATCH | `/me/profile` | Read / update profile |
| GET | `/me/ratings` | User's movie ratings |
| GET | `/me/onboarding/movies` | Movies to rate during onboarding |
| POST | `/me/onboarding` | Submit onboarding ratings |
| POST | `/me/chat` | Chat with the recommender agent |
| GET | `/me/recommendations?k=10` | Personalised recommendations |
| GET | `/me/search` | Search movies |
| GET, POST | `/me/feedback` | Read / save like-dislike feedback |
| GET | `/me/movies/{movie_id}` | Movie details |
| GET, POST | `/me/watchlist` | Read / add to watchlist |
| DELETE | `/me/watchlist/{movie_id}` | Remove from watchlist |
| GET | `/me/sessions` | Chat sessions |
| GET | `/me/sessions/{session_id}/messages` | Messages in a session |
| DELETE | `/me/sessions/{session_id}` | Delete a session |
| DELETE | `/me/account` | Delete account |

## Scripts

```bash
npm run dev      # dev server on http://localhost:5173
npm run build    # production build
npm run lint     # oxlint
npm test         # vitest
```
