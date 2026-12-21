"""Evaluate MovieAgent on tests/agent_queries.json.

Measures:
1. Tool-selection accuracy (target >= 85%)
2. Filter-extraction accuracy
3. Constraint-satisfaction rate
4. Hallucinated-title count (target 0)

Usage: python -m src.agent.eval_agent
"""
import argparse
import json
from pathlib import Path
import re
import time
import unicodedata

from src import config
from src.agent.agent import MovieAgent
from src.agent.tools import ToolBox

QUERIES_PATH = config.ROOT / "tests" / "agent_queries.json"
OUT_PATH = config.DATA_PROCESSED / "agent_eval_results.json"


def _norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii")
    t = t.replace("**", "").replace("\u202f", " ").replace("\u2011", "-")
    t = re.sub(r"^(?:\d+\.\s*|Title:\s*)", "", t.strip(), flags=re.IGNORECASE)
    t = re.sub(r"\s*\(\d{4}\).*$", "", t)
    t = re.sub(r"\s*\([^)]*\)\s*", " ", t)  # strip alternate/foreign titles in parens
    t = re.sub(r",\s*(The|A|An|Le|La|Les)\s*$", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^(The|A|An|Le|La|Les)\s+", "", t, flags=re.IGNORECASE)
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _extract_candidate_titles(reply: str) -> list[str]:
    """Extract movie-title spans: Title (YYYY) or bolded **Title** (excluding headers/lists)."""
    candidates = re.findall(r"([A-Z0-9][^()\n]{1,65}\(\d{4}\))", reply)
    for b in re.findall(r"\*\*([^*]{2,70}?)\*\*", reply):
        b_clean = b.strip()
        if b_clean.endswith(":") or ("," in b_clean and len(b_clean.split(",")) >= 3):
            continue
        if re.search(r"\b(minutes|picks|movies|recommendations|here are|after\s+\d{4}|before\s+\d{4})\b", b_clean, re.IGNORECASE):
            continue
        if b_clean.lower() in {"sci-fi", "sci‑fi", "action", "comedy", "drama", "thriller", "romance", "horror", "animation"}:
            continue
        candidates.append(b_clean)
    return [c.strip() for c in candidates if len(c.strip()) > 2]


def _check_filters(called_filters: dict, expected: dict) -> bool:
    for k, v in expected.items():
        got = called_filters.get(k)
        if got is None:
            return False
        if isinstance(v, str):
            if str(got).strip().lower() != v.strip().lower():
                return False
        else:
            try:
                if int(got) != int(v):
                    return False
            except (TypeError, ValueError):
                return False
    return True


def _check_constraints(movies: list[dict], must_satisfy: dict, meta) -> bool:
    if not movies:
        return False
    for m in movies:
        mid = m.get("movie_id")
        if mid not in meta.index:
            return False
        row = meta.loc[mid]
        if "max_runtime" in must_satisfy:
            rt = m.get("runtime")
            if rt is None or rt <= 0 or rt > must_satisfy["max_runtime"]:
                return False
        if "year_min" in must_satisfy:
            yr = m.get("year")
            if yr is None or yr < must_satisfy["year_min"]:
                return False
        if "year_max" in must_satisfy:
            yr = m.get("year")
            if yr is None or yr > must_satisfy["year_max"]:
                return False
        if "language" in must_satisfy:
            if str(row.get("language", "")).strip().lower() != must_satisfy["language"].lower():
                return False
        if "genre" in must_satisfy:
            if must_satisfy["genre"].lower() not in str(m.get("genres", "")).lower():
                return False
    return True


def main(queries_path: Path = QUERIES_PATH, out_path: Path = OUT_PATH, sleep_sec: float = 1.5):
    queries = json.loads(queries_path.read_text(encoding="utf-8"))
    tb = ToolBox()
    tb._save_feedback = lambda: None  # keep data/processed/feedback.json clean during eval
    # Warm up retriever once before timing/eval
    _ = tb.retriever

    db_titles = {_norm_title(t) for t in tb.movies["title"].astype(str)}

    tool_hits = 0
    filter_total, filter_hits = 0, 0
    constraint_total, constraint_hits = 0, 0
    hallucinated_titles: list[dict] = []
    failures: list[dict] = []

    for i, item in enumerate(queries, 1):
        agent = MovieAgent(tb, user_id=1)
        res = agent.chat(item["query"])
        calls = res.get("tool_calls", [])
        called_names = [c["name"] for c in calls]

        tool_ok = item["expected_tool"] in called_names
        if tool_ok:
            tool_hits += 1
        else:
            failures.append({"idx": i, "query": item["query"], "expected": item["expected_tool"], "got": called_names})

        if "expected_filters" in item:
            filter_total += 1
            search_calls = [c for c in calls if c["name"] == "search_movies"]
            f_ok = any(_check_filters(c["args"].get("filters") or {}, item["expected_filters"]) for c in search_calls)
            if f_ok:
                filter_hits += 1
            else:
                failures.append({
                    "idx": i, "type": "filter", "query": item["query"],
                    "expected_filters": item["expected_filters"],
                    "got_args": [c["args"] for c in search_calls],
                })

        if "must_satisfy" in item:
            constraint_total += 1
            if _check_constraints(res.get("movies", []), item["must_satisfy"], tb.meta):
                constraint_hits += 1
            else:
                failures.append({
                    "idx": i, "type": "constraint", "query": item["query"],
                    "must_satisfy": item["must_satisfy"],
                    "n_movies": len(res.get("movies", [])),
                })

        # Hallucination check: returned cards + titles mentioned in reply
        for m in res.get("movies", []):
            if m.get("movie_id") not in tb.meta.index:
                hallucinated_titles.append({"idx": i, "title": m.get("title"), "source": "card"})
        for cand in _extract_candidate_titles(res.get("reply", "")):
            norm = _norm_title(cand)
            if norm and norm not in db_titles:
                # Ignore generic bolded labels like "Comedy", "Plot", "Note"
                if len(norm.split()) >= 2 or re.search(r"\(\d{4}\)$", cand):
                    hallucinated_titles.append({"idx": i, "title": cand, "source": "reply"})

        print(f"[{i:02d}/{len(queries)}] tool={called_names} ok={tool_ok}")
        time.sleep(sleep_sec)

    summary = {
        "total_queries": len(queries),
        "tool_selection_accuracy": tool_hits / len(queries),
        "filter_extraction_accuracy": filter_hits / filter_total if filter_total else 1.0,
        "constraint_satisfaction_rate": constraint_hits / constraint_total if constraint_total else 1.0,
        "hallucinated_title_count": len(hallucinated_titles),
        "hallucinated_titles": hallucinated_titles,
        "failures": failures,
    }
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("\n=== Agent Evaluation Summary ===")
    print(f"Tool-selection accuracy     : {tool_hits}/{len(queries)} ({summary['tool_selection_accuracy']:.1%})")
    print(f"Filter-extraction accuracy  : {filter_hits}/{filter_total} ({summary['filter_extraction_accuracy']:.1%})")
    print(f"Constraint-satisfaction rate: {constraint_hits}/{constraint_total} ({summary['constraint_satisfaction_rate']:.1%})")
    print(f"Hallucinated-title count    : {len(hallucinated_titles)}")
    if failures:
        print("\nFailures:")
        for f in failures[:10]:
            print(" ", f)
    if hallucinated_titles:
        print("\nHallucinations:", hallucinated_titles)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", type=Path, default=QUERIES_PATH)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--sleep", type=float, default=1.5)
    args = ap.parse_args()
    main(queries_path=args.queries, out_path=args.out, sleep_sec=args.sleep)
