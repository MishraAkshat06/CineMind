"""Download missing processed artifacts from a private Supabase Storage bucket on boot."""
import os
from pathlib import Path

import requests

from src import config

REQUIRED_ARTIFACTS = (
    "cf_model.pkl",
    "movies.faiss",
    "movies_faiss_ids.json",
    "movies_enriched.csv",
    "ratings.csv",
)


def ensure_artifacts(
    target_dir: Path | None = None,
    supabase_url: str | None = None,
    service_key: str | None = None,
    bucket: str | None = None,
    timeout: float = 30.0,
) -> None:
    out_dir = target_dir or config.DATA_PROCESSED
    out_dir.mkdir(parents=True, exist_ok=True)
    missing = [name for name in REQUIRED_ARTIFACTS if not (out_dir / name).exists()]
    if not missing:
        return

    url = (supabase_url if supabase_url is not None else config.SUPABASE_URL).rstrip("/")
    key = (service_key if service_key is not None else config.SUPABASE_SERVICE_ROLE_KEY).strip()
    bucket_name = (bucket if bucket is not None else os.getenv("ARTIFACTS_BUCKET", "cinemind-artifacts")).strip()
    if not url or not key or not bucket_name:
        print(f"Skipping artifact download ({len(missing)} missing); Supabase storage env not set.")
        return

    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"
    for name in missing:
        endpoint = f"{url}/storage/v1/object/{bucket_name}/{name}"
        resp = requests.get(endpoint, headers=headers, timeout=timeout)
        resp.raise_for_status()
        (out_dir / name).write_bytes(resp.content)
        print(f"Downloaded {name} ({len(resp.content)} bytes).")


if __name__ == "__main__":
    ensure_artifacts()
