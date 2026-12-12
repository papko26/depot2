"""FTS5 by default; explicitly requested, recoverable embeddings and exact sqlite-vec search.

The FTS5 search asks one index (search_fts) for the records' entities and the texts' chunks (storage/texts.py) at
once: a text gives one hit, its best chunk; the excerpts are made only for the hits returned.
"""

import contextlib
import importlib
import json
import math
import os
import re
import sqlite3
import struct
import urllib.error
import urllib.request

from ..config import DEFAULTS
from ..i18n import t
from .texts import BRIEF_KIND, BRIEF_OWNERS, rank


def embedding_config(cfg):
    settings = (cfg.get("search") or {}).get("embeddings") or {}
    if not settings.get("enabled"):
        raise ValueError(t("storage.embeddings_off"))
    if not settings.get("provider") or not settings.get("model"):
        raise ValueError(t("storage.embeddings_provider"))
    dims = settings.get("dimensions")
    if isinstance(dims, bool) or not isinstance(dims, int) or not 1 <= dims <= 65536:
        raise ValueError(t("storage.embeddings_dimensions"))
    return settings


def vector_blob(vector, dimensions):
    if len(vector) != dimensions:
        raise ValueError(t("storage.embedding_wrong_dimensions"))
    values = [float(v) for v in vector]
    if not all(math.isfinite(v) for v in values) or not any(values):
        raise ValueError(t("storage.embedding_finite"))
    norm = math.hypot(*values)
    if not math.isfinite(norm):
        raise ValueError(t("storage.embedding_too_large"))
    values = [v / norm for v in values]
    try:
        return struct.pack(f"<{dimensions}f", *values)
    except (OverflowError, struct.error):
        raise ValueError(t("storage.embedding_float32")) from None


def embed(texts, settings):
    provider = settings["provider"]
    if provider == "http":
        endpoint = settings.get("endpoint")
        if not endpoint or not endpoint.startswith(("http://", "https://")):
            raise ValueError(t("storage.embedding_endpoint"))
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
            raise ValueError(t("storage.embedding_http")) from None
        data = sorted(result["data"], key=lambda row: row["index"])
        if [row["index"] for row in data] != list(range(len(texts))):
            raise ValueError(t("storage.embedding_indexes"))
        vectors = [row["embedding"] for row in data]
    else:
        module = importlib.import_module(provider)
        vectors = module.embed(texts, settings)
    if len(vectors) != len(texts):
        raise ValueError(t("storage.embedding_count"))
    return [vector_blob(v, settings["dimensions"]) for v in vectors]


RE_TERM = re.compile(r'"([^"]*)"|\'([^\']*)\'|([^\s"\']+)')
# bm25's weight of a hit in the reference, the title, the body: a record named by the query, then one titled so, first.
BM25_WEIGHTS = "8.0,4.0,1.0"
EXCERPT_TOKENS = 24  # an excerpt (FTS5's snippet) is this many tokens around the hit


def terms(query):
    """[(words, quoted)] of a query: a quoted phrase ("…" or '…') as one, every other word on its own."""
    out = []
    for m in RE_TERM.finditer(query):
        quoted = m.group(3) is None
        words = (m.group(1) if m.group(1) is not None else m.group(2) or "") if quoted else m.group(3)
        if words.strip():
            out.append((words, quoted))
    return out


def expression(query, prefix_min=None):
    """The FTS5 expression of a query: its terms combined with AND; a word without quotes of prefix_min letters or
    more (`search.prefix_min` by default) matched by its beginning.
    """
    prefix_min = prefix_of(None) if prefix_min is None else prefix_min
    parts = []
    for words, quoted in terms(query):
        phrase = '"' + words.replace('"', '""') + '"'
        parts.append(phrase + "*" if prefix_min and not quoted and len(words) >= prefix_min else phrase)
    if not parts:
        raise ValueError(t("storage.search_empty"))
    return " AND ".join(parts)


def prefix_of(cfg):
    """The config's `search.prefix_min` (config.check has checked it), else config.DEFAULTS'."""
    v = ((cfg or {}).get("search") or {}).get("prefix_min")
    return DEFAULTS["search"]["prefix_min"] if v is None else v


LOOKUP_BATCH = 64  # the ranked hits are looked up (a record's or a chunk's head, the filters) this many at a time


def _heads(db, ids, kind, stage):
    """{rowid: head} of the hits that pass the filters: a record's (ref, type, stage, title), a chunk's ("text", its
    body, the chunk's title, [(key, type, owner, version, title)] of the texts that show the body, of the kind when
    one is asked: the strongest kind first, by the one order of a text's kind (storage.texts.rank, kind_of's), then
    by key — the first names the hit).
    """
    out: dict = {}
    marks = ",".join("?" * len(ids))
    for rid, ref, k, st, title in db.execute(
        f"SELECT id,ref,kind,stage,title FROM entities WHERE id IN ({marks})", ids
    ).fetchall():
        if (kind is None or k == kind) and (stage is None or st == stage):
            out[rid] = ("entity", ref, k, st, title)
    if stage is None:
        for rid, body_id, chunk_title, key, k, owner, version, title in db.execute(
            "SELECT c.id,c.body_id,c.title,t.key,t.kind,t.owner,t.version,t.title FROM text_chunks c "
            "JOIN text_bodies b ON b.id=c.body_id JOIN texts t ON t.sha256=b.sha256 "
            f"WHERE c.id IN ({marks})",
            ids,
        ).fetchall():
            if kind is None or k == kind:
                out.setdefault(rid, ("text", body_id, chunk_title, []))[3].append((key, k, owner, version, title))
        for head in out.values():
            if head[0] == "text":
                head[3].sort(key=lambda c: (rank(c[1]), c[0]))
    return out


def _briefs_named(db, keys):
    """{brief key: [the refs of the cars and stack objects that name it]}: a brief's hit says whose it is."""
    out: dict = {}
    for i in range(0, len(keys), LOOKUP_BATCH):
        part = keys[i : i + LOOKUP_BATCH]
        marks = ",".join("?" * len(part))
        for key, ref in db.execute(
            f"SELECT brief, ref FROM ({BRIEF_OWNERS}) WHERE brief IN ({marks}) ORDER BY 1, 2", part
        ).fetchall():
            out.setdefault(key, []).append(ref)
    return out


def fts(db, query, kind=None, stage=None, limit=20, offset=0, prefix_min=None):
    """The FTS5 hits, best first (a record whose reference is the query itself before all): one per record, one per
    text's body (its best chunk), which names every path that holds it (`keys`, when more than one). The index ranks
    every hit alone (bm25, no join); the heads are looked up a batch at a time only until the page is full, and the
    excerpts made only for the page returned.
    """
    match = expression(query, prefix_min)
    hits = db.execute(
        f"SELECT rowid,bm25(search_fts,{BM25_WEIGHTS}) AS score FROM search_fts WHERE search_fts MATCH ? "
        "ORDER BY score,rowid",
        (match,),
    ).fetchall()  # (id, score) only; a libSQL cursor is not iterable either
    exact = {r[0] for r in db.execute("SELECT id FROM entities WHERE ref=?", (query,)).fetchall()}
    if exact:
        hits.sort(key=lambda h: h[0] not in exact)  # stable: the score's order kept on both sides
    picked, seen = [], set()
    for i in range(0, len(hits), LOOKUP_BATCH):
        batch = hits[i : i + LOOKUP_BATCH]
        heads = _heads(db, [h[0] for h in batch], kind, stage)
        for rid, score in batch:
            head = heads.get(rid)
            if head is None:
                continue
            one = ("text", head[1]) if head[0] == "text" else ("entity", rid)  # a text: its body
            if one in seen:
                continue
            seen.add(one)
            picked.append((rid, score, head))
            if len(picked) == offset + limit:
                break
        if len(picked) == offset + limit:
            break
    picked = picked[offset:]
    excerpts = {}
    if picked:
        ids = [r[0] for r in picked]
        excerpts = dict(
            db.execute(
                f"SELECT rowid,snippet(search_fts,2,'[',']',' \u2026 ',{EXCERPT_TOKENS}) FROM search_fts "
                "WHERE search_fts MATCH ? "
                # +rowid: one pass over the match, the page's rows kept by SQLite (a rowid constraint would have
                # FTS5 evaluate the whole match again for each of them)
                f"AND +rowid IN ({','.join('?' * len(ids))})",
                [match, *ids],
            ).fetchall()
        )
    named = _briefs_named(db, [r[2][3][0][0] for r in picked if r[2][0] == "text" and r[2][3][0][1] == BRIEF_KIND])
    out = []
    for rid, score, head in picked:
        if head[0] == "entity":
            out.append({"ref": head[1], "type": head[2], "stage": head[3], "title": head[4],
                        "excerpt": excerpts.get(rid, ""), "score": -score})  # fmt: skip
        else:
            (key, kind_, owner, version, title), *more = head[3]  # the first text that shows the body says the hit
            refs = named.get(key, [])  # a brief: the cars and objects that name it
            out.append({"ref": owner or (refs[0] if refs else key), "type": kind_, "stage": None,
                        "title": head[2] or title, "excerpt": excerpts.get(rid, ""), "score": -score, "key": key,
                        "version": version, **({"refs": refs} if refs else {}),
                        **({"keys": [key, *(m[0] for m in more)]} if more else {})})  # fmt: skip
    return out


def search(repo, query, *, kind=None, stage=None, limit=20, offset=0, vector=False, cfg=None):
    if not isinstance(query, str) or not query.strip():
        raise ValueError(t("storage.search_empty"))
    if not 1 <= limit <= 100 or offset < 0:
        raise ValueError(t("storage.search_limit"))
    if vector:
        named = [(c, v) for c, v in (("kind", kind), ("stage", stage)) if v is not None]
        where, args = "".join(f" AND e.{c}=?" for c, _ in named), [v for _, v in named]
        settings = embedding_config(cfg or {})
        query_vector = embed([query], settings)[0]
        try:
            sqlite_vec = importlib.import_module("sqlite_vec")
        except ImportError:
            raise ValueError(t("storage.vector_dependency")) from None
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
        prefix_min = prefix_of(cfg)
        expression(query, prefix_min)  # an empty query is refused before the database is opened
        with repo.snapshot(), repo.connection() as db:
            results = fts(db, query, kind, stage, limit, offset, prefix_min)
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
