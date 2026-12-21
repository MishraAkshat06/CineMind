"""Load MovieLens (CSV format), enrich with TMDB metadata, save processed files.

Usage:
    1. Download ml-latest-small (or ml-25m) from grouplens.org and unzip into data/raw/
       so that data/raw/ml-latest-small/ratings.csv exists.
    2. python -m src.data.prepare_data --dataset ml-latest-small
       (add --limit 500 to enrich only the first 500 movies while testing)
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import re
import threading
import time

import pandas as pd
import requests
from tqdm import tqdm

from src import config

TMDB_URL = "https://api.themoviedb.org/3/movie/{id}"


def extract_year(title: str):
    m = re.search(r"\((\d{4})\)\s*$", title)
    return int(m.group(1)) if m else None


def load_movielens(dataset: str):
    base = config.DATA_RAW / dataset
    ratings = pd.read_csv(base / "ratings.csv")
    movies = pd.read_csv(base / "movies.csv")
    links = pd.read_csv(base / "links.csv")
    return ratings, movies, links


def fetch_tmdb(tmdb_id: int, session: requests.Session, retries: int = 3):
    """Fetch TMDB metadata. Returns (data_or_none, should_cache)."""
    params = {"api_key": config.TMDB_API_KEY, "append_to_response": "credits,keywords"}
    url = TMDB_URL.format(id=tmdb_id)
    for attempt in range(retries):
        try:
            r = session.get(url, params=params, timeout=15)
        except requests.RequestException:
            time.sleep(1.0 * (attempt + 1))
            continue
        if r.status_code == 200:
            d = r.json()
            return {
                "overview": d.get("overview") or "",
                "runtime": d.get("runtime") or 0,
                "language": d.get("original_language") or "",
                "poster_path": d.get("poster_path") or "",
                "cast": [c["name"] for c in d.get("credits", {}).get("cast", [])[:5]],
                "keywords": [k["name"] for k in d.get("keywords", {}).get("keywords", [])[:10]],
            }, True
        if r.status_code == 404:
            return None, True  # permanently missing on TMDB
        if r.status_code in (429, 500, 502, 503, 504):
            wait = float(r.headers.get("Retry-After", 1.0 * (attempt + 1)))
            time.sleep(min(wait, 10.0))
            continue
        return None, False
    return None, False


def enrich(movies: pd.DataFrame, links: pd.DataFrame, limit=None) -> pd.DataFrame:
    df = movies.merge(links[["movieId", "tmdbId"]], on="movieId", how="left")
    df["year"] = df["title"].apply(extract_year)
    df["genres"] = df["genres"].str.replace("|", ", ", regex=False)

    cache = {}
    if config.TMDB_CACHE_PATH.exists():
        cache = json.loads(config.TMDB_CACHE_PATH.read_text(encoding="utf-8"))

    rows = df if limit is None else df.head(limit)
    if config.TMDB_API_KEY:
        config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
        todo = [int(x) for x in rows["tmdbId"].dropna().astype(int) if str(x) not in cache]
        if todo:
            local = threading.local()

            def _worker(tid: int):
                if not hasattr(local, "session"):
                    local.session = requests.Session()
                return tid, fetch_tmdb(tid, local.session)

            with ThreadPoolExecutor(max_workers=8) as pool:
                futures = [pool.submit(_worker, tid) for tid in todo]
                for i, fut in enumerate(tqdm(as_completed(futures), total=len(futures), desc="TMDB"), 1):
                    tid, (data, should_cache) = fut.result()
                    if should_cache:
                        cache[str(tid)] = data
                    if i % 200 == 0:
                        config.TMDB_CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
            config.TMDB_CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    else:
        print("TMDB_API_KEY not set -> skipping enrichment (genres/title only).")

    def get(tmdb_id, field, default):
        if pd.isna(tmdb_id):
            return default
        info = cache.get(str(int(tmdb_id)))
        return info.get(field, default) if info else default

    df["overview"] = df["tmdbId"].apply(lambda x: get(x, "overview", ""))
    df["runtime"] = df["tmdbId"].apply(lambda x: get(x, "runtime", 0))
    df["language"] = df["tmdbId"].apply(lambda x: get(x, "language", ""))
    df["poster_path"] = df["tmdbId"].apply(lambda x: get(x, "poster_path", ""))
    df["cast"] = df["tmdbId"].apply(lambda x: ", ".join(get(x, "cast", [])))
    df["keywords"] = df["tmdbId"].apply(lambda x: ", ".join(get(x, "keywords", [])))
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="ml-latest-small")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    ratings, movies, links = load_movielens(args.dataset)
    df = enrich(movies, links, limit=args.limit)

    stats = ratings.groupby("movieId")["rating"].agg(avg_rating="mean", n_ratings="count")
    df = df.merge(stats, on="movieId", how="left").fillna({"avg_rating": 0, "n_ratings": 0})
    df = df.drop_duplicates("movieId")

    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(config.MOVIES_ENRICHED_PATH, index=False)
    ratings.to_csv(config.RATINGS_PATH, index=False)
    print(f"Saved {len(df)} movies and {len(ratings)} ratings to {config.DATA_PROCESSED}")


if __name__ == "__main__":
    main()
