"""Rebuildable entity, relationship and full-text projections of authoritative records."""

import hashlib

from ..i18n import t
from .rows import RowTree, read_stream, snapshot_text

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
    """The source's entities and links brought to these: an entity whose stage, title, body and links are already
    so is left as it is (no row and no full-text update), the rest is written, the ones gone are removed.
    """
    have = {
        (r[1], r[2]): (r[0], r[3], r[4], r[5], r[6])
        for r in db.execute(
            "SELECT id,ref,kind,stage,title,body,content_hash FROM entities WHERE source=?", (source,)
        ).fetchall()
    }
    have_links: dict = {}
    for owner, relation, target in db.execute(
        "SELECT l.owner,l.relation,l.target_ref FROM links l JOIN entities e ON e.id=l.owner WHERE e.source=?",
        (source,),
    ).fetchall():
        have_links.setdefault(owner, set()).add((relation, target))
    refs = set()
    for ref, kind, stage, title, body, digest, links in entities:
        if (ref, kind) in refs:
            raise ValueError(t("storage.duplicate_ref", ref=ref, source=source))
        refs.add((ref, kind))
        known = have.get((ref, kind))
        if known is not None:
            if known[1:] == (stage, title, body, digest) and have_links.get(known[0], set()) == set(links):
                continue
        else:
            previous = db.execute("SELECT source FROM entities WHERE ref=? AND kind=?", (ref, kind)).fetchone()
            if previous is not None and previous[0] != source:
                raise ValueError(t("storage.duplicate_ref_two", ref=ref, source=source, other=previous[0]))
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
    for (ref, kind), known in have.items():
        if (ref, kind) not in refs:
            db.execute("DELETE FROM entities WHERE id=?", (known[0],))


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
                raise ValueError(t("storage.missing_ref", name=key))
            rows.append(entity(str(ref), kind, record))
    else:
        return
    synchronize(db, key, rows)


def index_stream(db, key, bodies=False):
    source = key
    key += ".jsonl" if not key.endswith(".jsonl") else ""
    kinds = {"decisions.jsonl": "decision", "brainstorms.jsonl": "brainstorm", "orders.jsonl": "order"}
    if key not in kinds:
        return
    merged = {}
    for record in read_stream(db, source, bodies):
        if record.get("id"):
            merged.setdefault(record["id"], {}).update(record)
    synchronize(db, key, [entity(ref, kinds[key], record) for ref, record in merged.items()])


def rebuild(repo):
    """The search index, each resource's JSON snapshot (a document's, a history's event bodies) and each text's chunks,
    made anew from the rows and the texts' current versions. → the rows indexed (entities and chunks).
    """
    from .texts import rechunk

    with repo.transaction(), repo.connection(write=True) as db:
        for row in db.execute("SELECT name,root_id FROM resources WHERE mode='object'").fetchall():
            value = RowTree(db, row[0]).record(row[1])
            db.execute("INSERT OR REPLACE INTO snapshots(resource,body) VALUES(?,?)", (row[0], snapshot_text(value)))
            index_document(db, row[0], value)
        for row in db.execute("SELECT name FROM resources WHERE mode='events'").fetchall():
            tree = RowTree(db, row[0])
            db.executemany(
                "UPDATE history_events SET body=? WHERE seq=?",
                [
                    (snapshot_text(tree.record(e[1])), e[0])
                    for e in db.execute(
                        "SELECT seq,record_id FROM history_events WHERE resource=? ORDER BY seq", (row[0],)
                    ).fetchall()
                ],
            )
            db.execute("INSERT OR REPLACE INTO snapshots(resource,body) VALUES(?,NULL)", (row[0],))
            index_stream(db, row[0], bodies=True)
        chunks = rechunk(db)
        db.execute("INSERT INTO search_fts(search_fts) VALUES('rebuild')")
        return db.execute("SELECT count(*) FROM entities").fetchone()[0] + chunks
