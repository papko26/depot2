"""FTS5 by default; explicitly requested, recoverable embeddings and exact sqlite-vec search."""

import contextlib
import importlib
import json
import math
import os
import shlex
import sqlite3
import struct
import urllib.error
import urllib.request


def embedding_config(cfg):
    settings = (cfg.get("search") or {}).get("embeddings") or {}
    if not settings.get("enabled"):
        raise ValueError("Embeddings are disabled; use FTS5 search or enable search.embeddings.enabled")
    if not settings.get("provider") or not settings.get("model"):
        raise ValueError("Embeddings require a provider and model")
    dims = settings.get("dimensions")
    if isinstance(dims, bool) or not isinstance(dims, int) or not 1 <= dims <= 65536:
        raise ValueError("search.embeddings.dimensions must be an integer between 1 and 65536")
    return settings


def vector_blob(vector, dimensions):
    if len(vector) != dimensions:
        raise ValueError("Embedding provider returned the wrong dimensions")
    values = [float(v) for v in vector]
    if not all(math.isfinite(v) for v in values) or not any(values):
        raise ValueError("Embedding vectors must be finite and nonzero")
    norm = math.hypot(*values)
    if not math.isfinite(norm):
        raise ValueError("Embedding vector magnitude is too large")
    values = [v / norm for v in values]
    try:
        return struct.pack(f"<{dimensions}f", *values)
    except (OverflowError, struct.error):
        raise ValueError("Embedding values must fit float32") from None


def embed(texts, settings):
    provider = settings["provider"]
    if provider == "http":
        endpoint = settings.get("endpoint")
        if not endpoint or not endpoint.startswith(("http://", "https://")):
            raise ValueError("HTTP embeddings require search.embeddings.endpoint")
        headers = {"Content-Type": "application/json"}
        token = os.environ.get(settings.get("api_key_env", "DEPOT2_EMBEDDING_API_KEY"))
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(
            endpoint, json.dumps({"model": settings["model"], "input": texts}).encode(), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=float(settings.get("timeout_s", 30))) as response:
                result = json.load(response)
        except (urllib.error.URLError, TimeoutError, ValueError):
            # Do not persist provider responses, URLs or credentials in indexing errors.
            raise ValueError(
                "Embedding HTTP request failed; check the provider configuration and availability"
            ) from None
        data = sorted(result["data"], key=lambda row: row["index"])
        if [row["index"] for row in data] != list(range(len(texts))):
            raise ValueError("Embedding response indexes do not match the inputs")
        vectors = [row["embedding"] for row in data]
    else:
        module = importlib.import_module(provider)
        vectors = module.embed(texts, settings)
    if len(vectors) != len(texts):
        raise ValueError("Embedding provider returned the wrong number of vectors")
    return [vector_blob(v, settings["dimensions"]) for v in vectors]


def filters(kind, stage):
    sql, args = [], []
    for column, value in (("kind", kind), ("stage", stage)):
        if value is not None:
            sql.append(f"e.{column}=?")
            args.append(value)
    return "".join(" AND " + part for part in sql), args


def search(repo, query, *, kind=None, stage=None, limit=20, offset=0, vector=False, cfg=None):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty")
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError("Search limit must be 1..100 and offset must be nonnegative")
    where, args = filters(kind, stage)
    if vector:
        settings = embedding_config(cfg or {})
        query_vector = embed([query], settings)[0]
        try:
            sqlite_vec = importlib.import_module("sqlite_vec")
        except ImportError:
            raise ValueError("Vector search needs the optional dependency: pip install 'depot2[vector]'") from None
        with repo.snapshot(), repo.connection() as db:
            candidates = db.execute(
                "SELECT e.ref,e.kind,e.stage,e.title,e.body,v.vector FROM entities e JOIN embeddings v ON e.id=v.entity_id "
                "WHERE v.model=? AND v.dimensions=? AND v.content_hash=e.content_hash" + where,
                [settings["model"], settings["dimensions"], *args],
            ).fetchall()
        # A local, transient calculator also supports remote libSQL without server-side extensions.
        with contextlib.closing(sqlite3.connect(":memory:")) as calculator:
            calculator.enable_load_extension(True)
            try:
                sqlite_vec.load(calculator)
            finally:
                calculator.enable_load_extension(False)
            rows = [
                (calculator.execute("SELECT vec_distance_cosine(?,?)", (query_vector, r[5])).fetchone()[0], r)
                for r in candidates
            ]
        rows.sort(key=lambda pair: (pair[0], pair[1][0], pair[1][1]))
        results = [
            {"ref": r[0], "type": r[1], "stage": r[2], "title": r[3], "excerpt": r[4][:300], "distance": distance}
            for distance, r in rows[offset : offset + limit]
        ]
    else:
        tokens = shlex.split(query)
        if not tokens:
            raise ValueError("Search query cannot be empty")
        expression = " AND ".join('"' + token.replace('"', '""') + '"' for token in tokens)
        with repo.snapshot(), repo.connection() as db:
            rows = db.execute(
                "SELECT e.ref,e.kind,e.stage,e.title,snippet(search_fts,2,'[',']',' … ',24),"
                "bm25(search_fts,8.0,4.0,1.0) FROM search_fts JOIN entities e ON e.id=search_fts.rowid "
                "WHERE search_fts MATCH ?" + where + " ORDER BY (e.ref=?) DESC,6,e.ref,e.kind LIMIT ? OFFSET ?",
                [expression, *args, query, limit, offset],
            ).fetchall()
            results = [
                {"ref": r[0], "type": r[1], "stage": r[2], "title": r[3], "excerpt": r[4], "score": -r[5]} for r in rows
            ]
    result = {
        "query": query,
        "mode": "vector" if vector else "fts5",
        "limit": limit,
        "offset": offset,
        "results": results,
    }
    if vector:
        result["index"] = embedding_status(repo, cfg or {})
    return result


def embedding_status(repo, cfg):
    settings = (cfg.get("search") or {}).get("embeddings") or {}
    model, dims = settings.get("model"), settings.get("dimensions")
    with repo.connection() as db:
        total = db.execute("SELECT count(*) FROM entities").fetchone()[0]
        ready = db.execute(
            "SELECT count(*) FROM entities e JOIN embeddings v ON e.id=v.entity_id "
            "AND e.content_hash=v.content_hash WHERE v.model=? AND v.dimensions=?",
            (model, dims),
        ).fetchone()[0]
        errors = db.execute(
            "SELECT e.ref,j.error FROM embedding_errors j JOIN entities e ON e.id=j.entity_id "
            "AND e.content_hash=j.content_hash WHERE j.model=? ORDER BY e.ref",
            (model,),
        ).fetchall()
    return {
        "enabled": bool(settings.get("enabled")),
        "model": model,
        "dimensions": dims,
        "ready": ready,
        "pending": total - ready,
        "errors": [{"ref": r[0], "error": r[1]} for r in errors],
    }


def refresh_embeddings(repo, cfg):
    settings = embedding_config(cfg)
    model, dims = settings["model"], settings["dimensions"]
    with repo.snapshot(), repo.connection() as db:
        pending = db.execute(
            "SELECT e.id,e.content_hash,e.title,e.body FROM entities e LEFT JOIN embeddings v "
            "ON v.entity_id=e.id AND v.model=? AND v.dimensions=? AND v.content_hash=e.content_hash "
            "WHERE v.entity_id IS NULL ORDER BY e.ref",
            (model, dims),
        ).fetchall()
    updated = failed = 0
    for start in range(0, len(pending), 32):
        batch = pending[start : start + 32]
        try:
            vectors = embed([r[2] + "\n" + r[3] for r in batch], settings)
        except Exception as exc:  # noqa: BLE001 - custom providers must not break ordinary depot operations
            # A custom provider may include credentials in its exception message.
            error = f"Embedding provider failed ({type(exc).__name__}); check configuration and retry"
            with repo.connection(write=True) as db:
                for eid, digest, *_ in batch:
                    db.execute(
                        "INSERT INTO embedding_errors(entity_id,model,content_hash,error) "
                        "SELECT id,?,?,? FROM entities WHERE id=? AND content_hash=? "
                        "ON CONFLICT(entity_id,model) DO UPDATE SET content_hash=excluded.content_hash,error=excluded.error",
                        (model, digest, error, eid, digest),
                    )
            failed += len(batch)
            continue
        with repo.connection(write=True) as db:
            for record, value in zip(batch, vectors, strict=True):
                eid, digest = record[:2]
                if db.execute("SELECT 1 FROM entities WHERE id=? AND content_hash=?", (eid, digest)).fetchone():
                    db.execute(
                        "INSERT INTO embeddings(entity_id,model,dimensions,content_hash,vector) VALUES(?,?,?,?,?) "
                        "ON CONFLICT(entity_id,model,dimensions) DO UPDATE SET content_hash=excluded.content_hash,vector=excluded.vector",
                        (eid, model, dims, digest, value),
                    )
                    db.execute("DELETE FROM embedding_errors WHERE entity_id=? AND model=?", (eid, model))
                    updated += 1
    return {"updated": updated, "failed": failed}
