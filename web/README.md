# CineMind React Frontend (`frontend-react`)

Standalone React + Vite (JavaScript) frontend for the existing CineMind FastAPI backend.
The existing Streamlit UI (`../cinemind/frontend/app.py`) and FastAPI backend (`../cinemind/api/main.py`) remain untouched.

## Structure

```text
frontend-react/
├── .env.example          # API & Supabase env template
├── vite.config.js        # Vite config with /api -> http://127.0.0.1:8000 dev proxy
└── src/
    ├── config/
    │   ├── api.js        # FastAPI base URL & endpoints
    │   └── supabase.js   # Safe nullable Supabase client
    ├── components/
    │   └── Navbar.jsx    # Primary route navigation
    ├── pages/
    │   ├── HomePage.jsx
    │   ├── DiscoverPage.jsx
    │   └── ProfilePage.jsx
    ├── styles/
    │   └── global.css
    ├── App.jsx           # React Router setup
    └── main.jsx          # Entry point
```

## Setup & Run

1. **Create `.env` from `.env.example`** (optional until Supabase auth is added):
   ```powershell
   Copy-Item .env.example .env
   ```

2. **Start the existing FastAPI backend** (from `D:\projects\movie recommendation system\cinemind`):
   ```powershell
   .\.venv\Scripts\uvicorn api.main:app --reload
   ```

3. **Start the React frontend** (from `D:\projects\movie recommendation system\cineWeb\frontend-react`):
   ```powershell
   npm install
   npm run dev
   ```
   Open the local URL printed by Vite (typically `http://localhost:5173`).

## FastAPI Endpoints Consumed

- `GET /health`
- `POST /chat`
- `GET /recommendations/{user_id}`
- `GET /search`
- `POST /feedback`
- `GET /movies/{movie_id}`
