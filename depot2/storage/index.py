"""Rebuildable entity, relationship and full-text projections of authoritative records."""

import hashlib

from .rows import read_record

COLLECTIONS = {
    "trains.json": ("trains", "train"),
    "stack.json": ("objects", "stack"),
    "team-stack.json": ("objects", "team-stack"),
    "wishes.json": ("entries", "wish"),
    "think.json": ("entries", "think"),
    "todo.json": ("entries", "todo"),
    "principles.json": ("entries", "principle"),
    "agents.json": ("agents", "agent"),
}
TEXT_FIELDS = (
    "text",
    "description",
    "topic",
    "question",
    "recommendation",
    "brief",
    "note",
    "notes",
    "words",
    "reason",
    "why",
    "where",
    "area",
    "sub",
    "owner",
)


def text(value):
    if value is None:
        return ""
    if isinstance(value, dict):
        return "\n".join(text(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return "\n".join(text(v) for v in value)
    return str(value)


def entity(ref, kind, record, parent=None):
    title = str(record.get("title") or record.get("topic") or record.get("text") or record.get("name") or ref)
    body = "\n".join(text(record.get(k)) for k in TEXT_FIELDS if record.get(k))
    stage = record.get("stage")
    if not stage and kind == "car":
        stage = {"dropped": "scrapped", "merged": "arrived", "running": "build", "pr": "build"}.get(
            record.get("status"), "sketch" if record.get("brief") else "bogie"
        )
    if not stage and kind in ("wish", "think"):
        stage = "bogie"
    if not stage and kind == "stack":
        stage = {"slot": "build", "post": "acceptance"}.get(record.get("where"))
        stage = stage or (
            "build"
            if record.get("started") or record.get("pr") or record.get("parked")
            else "sketch"
            if record.get("brief")
            else "bogie"
        )
    if not stage and kind in ("train", "agent", "principle", "todo", "order", "brainstorm"):
        stage = record.get("status") or record.get("state")
    content_hash = hashlib.sha256((title + "\n" + body).encode()).hexdigest()
    links = [("depends-on", str(v)) for v in record.get("depends_on", record.get("after")) or []]
    if parent:
        links.append(("track", parent))
    for key in ("st", "from", "to", "car"):
        if isinstance(record.get(key), str):
            links.append((key, record[key]))
    if kind == "train":
        links += [("car", str(v)) for v in record.get("cars") or []]
    return (ref, kind, stage, title, body, content_hash, links)


def synchronize(db, source, entities):
    refs = set()
    for ref, kind, stage, title, body, digest, links in entities:
        if (ref, kind) in refs:
            raise ValueError(f"Duplicate entity reference {ref} in {source}")
        refs.add((ref, kind))
        previous = db.execute("SELECT source FROM entities WHERE ref=? AND kind=?", (ref, kind)).fetchone()
        if previous is not None and previous[0] != source:
            raise ValueError(f"Duplicate entity reference {ref} in {source} and {previous[0]}")
        db.execute(
            "INSERT INTO entities(ref,source,kind,stage,title,body,content_hash) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(ref,kind) DO UPDATE SET stage=excluded.stage,title=excluded.title,body=excluded.body,"
            "content_hash=excluded.content_hash",
            (ref, source, kind, stage, title, body, digest),
        )
        eid = db.execute("SELECT id FROM entities WHERE ref=? AND kind=?", (ref, kind)).fetchone()[0]
        db.execute("DELETE FROM links WHERE owner=?", (eid,))
        db.executemany(
            "INSERT OR IGNORE INTO links(owner,relation,target_ref) VALUES(?,?,?)",
            [(eid, relation, target) for relation, target in links],
        )
    for row in db.execute("SELECT id,ref,kind FROM entities WHERE source=?", (source,)).fetchall():
        if (row[1], row[2]) not in refs:
            db.execute("DELETE FROM entities WHERE id=?", (row[0],))


def index_document(db, key, value):
    key += ".json" if not key.endswith(".json") else ""
    rows = []
    if key == "tracks.json":
        for track in value.get("tracks") or []:
            rows.append(entity(track["id"], "track", track))
            rows += [entity(f"{track['id']}:{c['n']}", "car", c, track["id"]) for c in track.get("cars") or []]
            rows += [entity(f"{track['id']}:{p['n']}", "alias", p, track["id"]) for p in track.get("moved_out") or []]
    elif key in COLLECTIONS:
        collection, kind = COLLECTIONS[key]
        for record in value.get(collection) or []:
            ref = record.get("id") or record.get("name")
            if not ref:
                raise ValueError(f"Missing entity reference in {key}")
            rows.append(entity(str(ref), kind, record))
    else:
        return
    synchronize(db, key, rows)


def index_stream(db, key):
    source = key
    key += ".jsonl" if not key.endswith(".jsonl") else ""
    kinds = {"decisions.jsonl": "decision", "brainstorms.jsonl": "brainstorm", "orders.jsonl": "order"}
    if key not in kinds:
        return
    merged = {}
    for row in db.execute("SELECT record_id FROM history_events WHERE resource=? ORDER BY seq", (source,)).fetchall():
        record = read_record(db, row[0])
        if record.get("id"):
            merged.setdefault(record["id"], {}).update(record)
    synchronize(db, key, [entity(ref, kinds[key], record) for ref, record in merged.items()])


def rebuild(repo):
    with repo.transaction(), repo.connection(write=True) as db:
        for row in db.execute("SELECT name,root_id FROM resources WHERE mode='object'").fetchall():
            index_document(db, row[0], read_record(db, row[1]))
        for row in db.execute("SELECT name FROM resources WHERE mode='events'").fetchall():
            index_stream(db, row[0])
        db.execute("INSERT INTO search_fts(search_fts) VALUES('rebuild')")
        return db.execute("SELECT count(*) FROM entities").fetchone()[0]
