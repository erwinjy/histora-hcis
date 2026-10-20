"""Derived index layer: SQLite FTS5 full text over segments and text layers.

This is a derived projection only: it can be dropped and rebuilt from the truth
tables at any time, and a missing FTS5 module degrades to SQL LIKE rather than
failing the application.
"""
from __future__ import annotations

import re
from typing import Iterable

from sqlalchemy import Engine, text

FTS_TABLE = "hcis_segment_fts"
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\u3000-\u303f]")
_TOKEN_SPLIT = re.compile(r"([^\s]+)")


def cjk_spaced(text_input: str) -> str:
    """Separate CJK codepoints so unicode61 tokenizes them one by one; a phrase
    query over the spaced form gives substring matching, which is what reading
    classical Chinese search actually needs."""
    if not text_input:
        return ""
    out = []
    for ch in text_input:
        out.append(" " + ch + " " if _CJK.match(ch) else ch)
    joined = "".join(out)
    return re.sub(r"\s+", " ", joined).strip()


def query_phrase(query: str) -> str:
    """Turn user text into an FTS5 phrase, escaping FTS5's own operators."""
    spaced = cjk_spaced(query).strip()
    if not spaced:
        return ""
    has_cjk = bool(_CJK.search(query))
    if has_cjk:
        tokens = [t for t in spaced.split(" ") if t]
        if not tokens:
            return ""
        # a quoted sequence of the spaced tokens is what makes substring search work
        return '"' + " ".join(tokens) + '"' if tokens else ""
    cleaned = re.sub(r'["*()\-:]+"', " ", query).strip()
    return f'"{cleaned}"' if cleaned else ""


def fts_available(engine: Engine) -> bool:
    with engine.connect() as conn:
        try:
            conn.execute(text("CREATE TABLE _fts_probe(x)"))
            conn.execute(text("DROP TABLE _fts_probe"))
            conn.execute(text(f"CREATE VIRTUAL TABLE _fts_probe USING fts5(a)"))
            conn.execute(text("DROP TABLE _fts_probe"))
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            return False


def ensure_fts(engine: Engine) -> dict:
    if not fts_available(engine):
        return {"status": "SQL_FALLBACK", "reason": "FTS5 module unavailable"}
    ddl = (f'CREATE VIRTUAL TABLE IF NOT EXISTS {FTS_TABLE} USING fts5('
           'seg_id UNINDEXED, source_version_id UNINDEXED, layer_type UNINDEXED, '
           "search_text, display_text UNINDEXED, tokenize='unicode61 remove_diacritics 0')")
    with engine.begin() as conn:
        conn.execute(text(ddl))
    return {"status": "READY", "table": FTS_TABLE}


def rebuild(engine: Engine, rows: Iterable[tuple] | None = None) -> dict:
    """rows: (seg_id, source_version_id, layer_type, content). Rebuild is
    delete-then-insert so a deleted derived index never leaves ghost hits."""
    ensure = ensure_fts(engine)
    if ensure["status"] != "READY":
        return ensure
    with engine.begin() as conn:
        conn.execute(text(f"DELETE FROM {FTS_TABLE}"))
        if rows is None:
            rows = conn.execute(text(
                "SELECT s.id AS seg_id, l.source_version_id AS source_version_id, "
                "COALESCE(t.layer_type,'ORIGINAL') AS layer_type, s.content AS content "
                "FROM segments s "
                "JOIN source_locations l ON l.id = s.source_location_id "
                "LEFT JOIN text_layers t ON t.id = s.text_layer_id")).mappings().all()
            rows = [(r["seg_id"], r["source_version_id"], r["layer_type"], r["content"]) for r in rows]
        inserted = 0
        batch = []
        for seg_id, sv_id, layer_type, content in rows:
            batch.append({"a": seg_id, "b": sv_id, "c": layer_type,
                          "d": cjk_spaced(content or ""), "e": content or ""})
            if len(batch) >= 500:
                conn.execute(text(f"INSERT INTO {FTS_TABLE} "
                                  "(seg_id, source_version_id, layer_type, search_text, display_text) "
                                  "VALUES (:a,:b,:c,:d,:e)"), batch)
                inserted += len(batch)
                batch = []
        if batch:
            conn.execute(text(f"INSERT INTO {FTS_TABLE} "
                              "(seg_id, source_version_id, layer_type, search_text, display_text) "
                              "VALUES (:a,:b,:c,:d,:e)"), batch)
            inserted += len(batch)
    return {"status": "REBUILT", "indexed": inserted}


def drop(engine: Engine) -> dict:
    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {FTS_TABLE}"))
    return {"status": "DROPPED", "truth_tables_untouched": True}


def _window(content: str, query: str, radius: int = 60) -> str:
    content = content or ""
    needle = query.strip()
    idx = content.find(needle) if needle else -1
    if idx < 0 and needle:
        spaced = cjk_spaced(needle)
        flat = cjk_spaced(content)
        pos = flat.find(spaced)
        idx = len(flat[:pos].replace(" ", "")) if pos >= 0 else -1
    if idx < 0:
        return content[:radius * 2]
    start = max(0, idx - radius)
    end = min(len(content), idx + len(needle) + radius)
    return ("…" if start > 0 else "") + content[start:end] + ("…" if end < len(content) else "")


def search(engine: Engine, query: str, limit: int = 50,
           source_version_id: str | None = None) -> dict:
    phrase = query_phrase(query)
    if not phrase:
        return {"engine": "fts5", "hits": [], "reason": "empty_query"}
    sv_filter = " AND f.source_version_id = :sv" if source_version_id else ""
    params = {"q": phrase, "limit": limit}
    if source_version_id:
        params["sv"] = source_version_id
    with engine.connect() as conn:
        try:
            rows = conn.execute(text(
                f"SELECT f.seg_id, f.source_version_id, f.layer_type, f.display_text, "
                f"bm25({FTS_TABLE}) AS score "
                f"FROM {FTS_TABLE} f JOIN segments s ON s.id = f.seg_id "
                f"WHERE {FTS_TABLE} MATCH :q{sv_filter} ORDER BY score LIMIT :limit"), params).all()
            return {"engine": "fts5", "hits": [
                {"segment_id": r[0], "source_version_id": r[1], "layer_type": r[2],
                 "snippet": _window(r[3], query), "score": r[4]} for r in rows]}
        except Exception as exc:
            conn.rollback()
            like_params = {"like": f"%{query}%", "limit": limit}
            if source_version_id:
                like_params["sv"] = source_version_id
            rows = conn.execute(text(
                "SELECT s.id, l.source_version_id, COALESCE(t.layer_type,'ORIGINAL'), s.content "
                "FROM segments s "
                "JOIN source_locations l ON l.id = s.source_location_id "
                "LEFT JOIN text_layers t ON t.id = s.text_layer_id "
                f"WHERE s.content LIKE :like{sv_filter.replace('f.', 'l.')} "
                "ORDER BY s.id LIMIT :limit"), like_params).all()
            return {"engine": "sql_fallback", "reason": str(exc)[:160], "hits": [
                {"segment_id": r[0], "source_version_id": r[1], "layer_type": r[2],
                 "snippet": _window(r[3], query), "score": 0.0} for r in rows]}
