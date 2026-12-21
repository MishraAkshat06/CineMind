"""Build the FAISS vector index from movies_enriched.csv.

Usage: python -m src.rag.build_index
"""
import json

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

from src import config


def movie_to_text(row) -> str:
    parts = [
        f"Title: {row['title']}",
        f"Genres: {row['genres']}",
    ]
    for label, col in [("Plot", "overview"), ("Cast", "cast"), ("Keywords", "keywords")]:
        val = row.get(col, "")
        if isinstance(val, str) and val.strip():
            parts.append(f"{label}: {val}")
    return ". ".join(parts)


def main():
    df = pd.read_csv(config.MOVIES_ENRICHED_PATH).fillna(
        {"genres": "", "overview": "", "cast": "", "keywords": ""}
    )
    texts = [movie_to_text(r) for _, r in df.iterrows()]

    model = SentenceTransformer(config.EMBEDDING_MODEL)
    emb = model.encode(texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
    emb = np.asarray(emb, dtype="float32")

    index = faiss.IndexFlatIP(emb.shape[1])  # cosine similarity (vectors are normalized)
    index.add(emb)
    faiss.write_index(index, str(config.FAISS_INDEX_PATH))
    config.FAISS_IDS_PATH.write_text(
        json.dumps(df["movieId"].astype(int).tolist()), encoding="utf-8"
    )
    print(f"Indexed {len(df)} movies -> {config.FAISS_INDEX_PATH}")


if __name__ == "__main__":
    main()
