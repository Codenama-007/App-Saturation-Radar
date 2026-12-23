import json
import os
import sqlite3
import difflib
from datetime import datetime, timezone
from pathlib import Path

from Embeddings import cosine_similarity, embed_passage, embed_query

# Run This programm on my laptop 
# DB_DIR = os.path.expanduser("~/.app_saturation")
# DB_PATH = os.path.join(DB_DIR, "memory.db")

# Run this programm on the College Computer 
DB_DIR = Path(__file__).resolve().parent / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)      # create the folder if missing
DB_PATH = str(DB_DIR / "memory.db")

def init_db():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS idea_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idea TEXT NOT NULL,
            normalized_idea TEXT NOT NULL,
            canonical_idea TEXT,
            normalized_canonical TEXT,
            search_query TEXT,
            search_queries TEXT,
            competitor_analysis TEXT,
            competitor_evidence TEXT,
            scoring TEXT,
            embedding TEXT,
            result TEXT,
            features TEXT,
            created_at TEXT
        )
    """)
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(idea_cache)").fetchall()
    }
    for col, col_type in (
        ("canonical_idea", "TEXT"),
        ("normalized_canonical", "TEXT"),
        ("search_queries", "TEXT"),
        ("competitor_analysis", "TEXT"),
        ("competitor_evidence", "TEXT"),
        ("scoring", "TEXT"),
        ("embedding", "TEXT"),
    ):
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE idea_cache ADD COLUMN {col} {col_type}")
    conn.commit()
    conn.close()


init_db()


def _normalize(text: str) -> str:
    return " ".join(text.lower().strip().split())


def _loads_json(val, default):
    if not val:
        return default
    try:
        return json.loads(val)
    except (TypeError, json.JSONDecodeError):
        return default


def _parse_embedding(val) -> list[float] | None:
    vec = _loads_json(val, None)
    if not isinstance(vec, list) or not vec:
        return None
    try:
        return [float(x) for x in vec]
    except (TypeError, ValueError):
        return None


def find_similar_idea(idea: str, threshold: float | None = None):
    """Return (row_dict, score) for the closest past idea if above threshold, else (None, best_score)."""
    if threshold is None:
        threshold = float(os.getenv("CACHE_SIMILARITY_THRESHOLD", "0.78"))

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM idea_cache").fetchall()
    conn.close()

    if not rows:
        return None, 0.0

    query_vec = embed_query(idea)
    normalized_input = _normalize(idea)
    best_match, best_score = None, 0.0

    for row in rows:
        stored_vec = _parse_embedding(row["embedding"]) if "embedding" in row.keys() else None
        if stored_vec is not None:
            score = cosine_similarity(query_vec, stored_vec)
        else:
            target = row["normalized_canonical"] or row["normalized_idea"]
            score = difflib.SequenceMatcher(None, normalized_input, target).ratio()
        if score > best_score:
            best_score = score
            best_match = row

    if best_match and best_score >= threshold:
        data = dict(best_match)
        data["search_queries"] = _loads_json(data.get("search_queries"), [])
        data["competitor_analysis"] = _loads_json(data.get("competitor_analysis"), [])
        data["competitor_evidence"] = _loads_json(data.get("competitor_evidence"), [])
        data["scoring"] = _loads_json(data.get("scoring"), {})
        return data, best_score
    return None, best_score


def backfill_embeddings(batch_size: int = 50) -> int:
    """Populate missing embeddings for legacy idea_cache rows in batches."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, canonical_idea, idea FROM idea_cache WHERE embedding IS NULL OR embedding = '' LIMIT ?",
        (batch_size,),
    ).fetchall()
    updated = 0
    for row in rows:
        text = (row["canonical_idea"] or row["idea"] or "").strip()
        if not text:
            continue
        vec = embed_passage(text)
        conn.execute(
            "UPDATE idea_cache SET embedding = ? WHERE id = ?",
            (json.dumps(vec), row["id"]),
        )
        updated += 1
    conn.commit()
    conn.close()
    return updated


def save_idea(
    idea: str,
    search_query: str,
    result: str,
    features: str,
    canonical_idea: str = "",
    search_queries: list | None = None,
    competitor_analysis: list | None = None,
    competitor_evidence: list | None = None,
    scoring: dict | None = None,
):
    canonical = (canonical_idea or search_query or idea).strip()
    embedding_vec = embed_passage(canonical)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """INSERT INTO idea_cache
           (idea, normalized_idea, canonical_idea, normalized_canonical,
            search_query, search_queries, competitor_analysis,
            competitor_evidence, scoring, embedding, result, features, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            canonical,
            _normalize(canonical),
            canonical,
            _normalize(canonical),
            search_query,
            json.dumps(search_queries or [], ensure_ascii=False),
            json.dumps(competitor_analysis or [], ensure_ascii=False),
            json.dumps(competitor_evidence or [], ensure_ascii=False),
            json.dumps(scoring or {}, ensure_ascii=False),
            json.dumps(embedding_vec),
            result,
            features,
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()
    conn.close()


init_db()


# I added the changes from the college compiuter 
init_db()   # runs on import, so any machine that imports memory gets a ready database