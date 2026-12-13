"""The depot's data, brought to today's form once: the schema migrations (1 → 6) and the move of a depot's files of
before into its SQLite database, run by `migrate` or before the first command that writes (cli._migrate_first).

The steps of the schemas read and write the files of before (FileState), on a copy in a work folder: a depot's files of
before, or its database's export (an older schema), brought to today's form there and loaded into a new database that
takes its place, each read back and compared first. A file migrate moved leaves the disk by one rule (take_off): only
one the depot wrote itself, whose very bytes a commit of its own holds there; any other stays, named in one line, and a
depot with no git keeps every one. Once the database is there, a file of before beside it is a copy (held), never read
or taken again.

Then the data steps, each once, each leaving its mark in the database (storage.texts.DATA_STEPS), which `pending` reads
and never the disk: `tree`, the texts a depot2 of before left in the depot's tree as files (storage.depot_text: a
round's and a reflection's Markdown, a character's spec and portrait with the versions of its history/, a merge
resolution that is UTF-8, the archives of before), each becoming its text (storage/texts.py), read back and compared
byte for byte, before it leaves the tree by the same rule (the raw streams and a resolution that is not a text stay
files); `texts`, the files the records and the settings name (textsrc.sources, as `texts sync` takes them).

Each step reads the data of one schema and writes the next, with a history row that keeps what it moved; a step that
has nothing to move says so. A reading never migrates: the web view answers 503 and a reading command says «the depot
waits for migrate», until a command that writes (or `migrate`) does it.
"""

import contextlib
import hashlib
import os
import shutil
import sqlite3
import tempfile

from . import briefs, i18n, textsrc
from . import priority as pri
from .i18n import t
from .modules.railway.cars import lifecycle as stage_lifecycle
from .modules.railway.cars import queries as car_queries
from .modules.railway.cars import transitions as car_transitions
from .storage.sqlite import READABLE as STORAGE_READABLE
from .storage.sqlite import SCHEMA_VERSION as STORAGE_SCHEMA
from .store import (
    DEPOT_EMAIL,
    FileState,
    append_jsonl,
    atomic_write,
    atomic_write_bytes,
    depot_env,
    dumps_line,
    json_text,
    now_iso,
    read_json,
    read_jsonl,
    read_text,
    write_json,
    write_new,
)
from .tracks import CAR_BUSY, CAR_DONE, SCHEMA

ARCHIVE_HISTORY = "trains-history-v1.jsonl"
ARCHIVE_TRAINS = "trains-v1.json"
TRACK_FIELDS = ("id", "title", "notes", "cars", "added", "est_mtok")
PLANNING_FIELDS = ("status", "start", "slots", "started", "finished")
# Cyrillic → latin for the names (a plain table: the names are handles, not spelling). The keys: the Russian lower-case
# alphabet in its order (a..ye, yo, zh..ya), written as code points.
CYRILLIC_ABC = "".join(chr(c) for c in range(0x430, 0x436)) + chr(0x451) + "".join(chr(c) for c in range(0x436, 0x450))
TRANSLIT = dict(
    zip(
        CYRILLIC_ABC,
        [
            "a",
            "b",
            "v",
            "g",
            "d",
            "e",
            "yo",
            "zh",
            "z",
            "i",
            "y",
            "k",
            "l",
            "m",
            "n",
            "o",
            "p",
            "r",
            "s",
            "t",
            "u",
            "f",
            "kh",
            "ts",
            "ch",
            "sh",
            "shch",
            "",
            "y",
            "",
            "e",
            "yu",
            "ya",
        ],
        strict=False,
    )
)
NAME_WORDS = 3
OLD_STATUS = i18n.Labels("migrate.old_status", ("paused", "done"))  # a schema-1 train's status, in the step's lines
NAME_CHARS = 32


class MigrateError(ValueError):
    pass


def version_of(state):
    """(the depot's data format, the file that tells it). Every step stamps its schema on both trains.json and
    tracks.json, trains.json last (the gate): its schema first (1: from before the tracks); a depot with no trains.json
    (no train ever written) by tracks.json's (2: the first it had) — but while the queues of before are still there,
    their step is due (schema 5 at most: a run of it cut short wrote tracks.json before it took them away); a depot
    with neither, by those queues alone (schema 5). (None, None): none of these files — no data to tell by.
    """
    from .queues import OLD_QUEUES

    old = [q[0] + ".json" for q in OLD_QUEUES if _exists(state, q[0] + ".json")]
    d = _head(state, "trains.json")
    if d is not None:
        return d.get("schema", 1), "trains.json"
    d = _head(state, "tracks.json")
    if d is not None and not (old and d.get("schema", 2) >= 5):
        return d.get("schema", 2), "tracks.json"
    return (5, old[0]) if old else (None, None)


def version(state):
    """The depot's data format: 1 for a trains.json from before the tracks, SCHEMA for today's; None: no data yet
    (version_of: by which file).
    """
    return version_of(state)[0]


def version_text(state):
    """The depot's schema as a waiting reading names it: «6, in files» while its state is still in the files of before;
    «6, in a database of storage schema 2» while its database is of an older storage schema.
    """
    v = version(state)
    if files_to_move(state):
        return t("migrate.in_files", v=v)
    old = db_behind(state)
    if old:
        return t("migrate.in_old_db", v=v, db=old, now=STORAGE_SCHEMA)
    from .storage.texts import STEP_TREE

    due = () if pending_schema(state) else steps_due(state)
    if STEP_TREE in due:
        return t("migrate.in_tree", v=v)
    return t("migrate.in_briefs", v=v) if due else v


def db_behind(state):
    """The storage schema of the depot's database when it is older than this depot2's (it reads it, writes only
    today's: migrate moves it), else None.
    """
    if not state.is_sqlite:
        return None
    stored = state.repository.stored_schema()
    return stored if stored in STORAGE_READABLE and stored < STORAGE_SCHEMA else None


def steps_due(state):
    """The data steps (storage.texts.DATA_STEPS) whose mark the depot's database lacks: the one rule, by the marks alone,
    none of the disk.
    """
    from .storage.texts import steps_due as due

    return due(state.repository) if state.is_sqlite else ()


def pending_schema(state):
    """The schema steps or the move into the database are due (not the data steps: steps_due)."""
    if files_to_move(state) or db_behind(state):
        return True
    v = version(state)
    return v is not None and v < SCHEMA


def pending(state):
    with state.snapshot():  # its checks in one read transaction: one connection, not one per check
        return pending_schema(state) or bool(steps_due(state))


def _exists(state, name):
    """A document of the state: in its database once there is one (held: a file of before beside it is a copy), else
    a file of before in the depot's directory (or a FileState's).
    """
    if held(state):
        return state.path_exists(state.path(name))
    return os.path.isfile(state.path(name)) or state.path_exists(state.path(name))


def _head(state, name):
    """A document's head fields (its `schema`), without reading its records: the database's from the document's head
    row once there is one (held); before that, a file of before (in the depot's directory, or a FileState's) read whole.
    """
    if not held(state):
        return read_json(state.path(name))
    with state.repository.connection() as db:
        row = db.execute(
            "SELECT c.schema, EXISTS(SELECT 1 FROM record_fields f WHERE f.record_id=r.root_id AND f.name='schema') "
            "FROM resources r JOIN collection_heads c ON c.record_id=r.root_id WHERE r.name=?",
            (name.removesuffix(".json"),),
        ).fetchone()
    if row is None:
        return None
    return {"schema": int(row[0])} if row[1] else {}


# --- the files of before → the database -------------------------------------------------------------------------

STATE_DIRS = ("rounds", "reflections", ".backup", "characters")


def held(state):
    """The depot's state is in its database (a SQLite file is there, of any schema). The files of before still beside it
    are copies — the move left them (a depot with no git, a person's file), or a person laid them there: never read,
    taken or removed again (copies_differ names one that differs).
    """
    return not isinstance(state, FileState) and state.is_sqlite and state.repository.available()


def files_to_move(state):
    """legacy's files while the depot has no database yet; none once it has one (held)."""
    return {} if held(state) else legacy(state)


def legacy(state):
    """{key: path}: the state's files of before SQLite in the depot's directory (the keys the database keeps,
    storage.managed). A depot that has none is read from its database alone; one with its database reads them never
    (held).
    """
    from .storage import managed

    root = state.root
    out = {}
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        p = os.path.join(root, name)
        if managed(name) and os.path.isfile(p):
            out[name] = p
    for top in STATE_DIRS:
        base = os.path.join(root, top)
        if not os.path.isdir(base):
            continue
        for d, dirs, names in os.walk(base):
            prefix = os.path.relpath(d, root).replace(os.sep, "/") + "/"
            # Every command asks this: the folders managed() never takes are not walked (a round's raw/, anything
            # below characters/<id>/), each folder's key prefix made once.
            if top in ("rounds", "reflections"):
                dirs[:] = [x for x in dirs if x != "raw"]
            elif top == "characters" and prefix.count("/") > 1:
                dirs[:] = []
            dirs.sort()
            for n in sorted(names):
                key = prefix + n
                if managed(key):
                    p = os.path.join(d, n)
                    if os.path.isfile(p):
                        out[key] = p
    from .storage.texts import export_files as text_files

    out.update(text_files(root))  # the texts of an export laid in the depot's top (a restore): the database takes them
    return out


def tree_scan(state, cfg=None):
    """({key: path}, [(key, why)]): the texts born in the depot that its tree holds as files (storage.repository.
    tree_texts, the one walk of the tree: a place of storage.depot_text and a portrait's versions in history/) whose
    bytes are texts by the one rule (storage.texts.file_text), and the files at such a path that are not (the reason:
    the rule's own words). A merge resolution or an order's result that is not a text is a picture, a file by design,
    and is neither (CONTENT_KINDS). The data step `tree` moves them (pending reads its mark).
    """
    from .storage import depot_text
    from .storage.repository import tree_texts
    from .storage.texts import CONTENT_KINDS, REFUSED, file_text, settings

    out, refused = {}, []
    max_bytes = settings(cfg)[0]
    for key, p in tree_texts(state.root).items():
        found = depot_text(key)
        try:
            file_text(p, max_bytes)
        except REFUSED as e:
            if not (found and found[0] in CONTENT_KINDS):
                refused.append((key, str(e)))
        else:
            out[key] = p
    return out, refused


def tree_files(state, cfg=None):
    """{key: path} of the tree's texts (tree_scan's first)."""
    return tree_scan(state, cfg)[0]


def _items(files):
    """[(key, value)] of the files: a JSON document's value, a JSONL history's rows (the texts' files apart)."""
    from .storage.texts import is_export_key

    return [
        (k, read_jsonl(p) if k.endswith(".jsonl") else read_json(p))
        for k, p in sorted(files.items())
        if not is_export_key(k)
    ]


def _counts(items):
    streams = [v for k, v in items if k.endswith(".jsonl")]
    return {"docs": len(items) - len(streams), "streams": len(streams), "rows": sum(len(v) for v in streams)}


def _load_checked(items, db_path, texts_from=None, tree=None, cfg=None):
    """A new database at db_path with the items in it, each read back and compared, the texts of an export in the
    folder texts_from, written out again and compared byte for byte with its files, and the texts of tree ({key: path},
    the archives the steps wrote) by load_tree; on any difference it is removed and the move refused.
    """
    from .storage import SQLiteRepository
    from .storage import texts as texts_
    from .storage.rows import equivalent

    repo = SQLiteRepository.create(db_path)
    try:
        repo.load_files(items)
        for key, value in items:
            back = repo.records(key) if key.endswith(".jsonl") else repo.read(key)
            # Both ways of reading: the JSON snapshot (or event bodies) and the rows themselves.
            if not equivalent(back, value) or not equivalent(repo.rows(key), value):
                raise MigrateError(t("migrate.err.read_back", name=key))
        if texts_from is not None:
            files = texts_.export_files(texts_from)
            if files:
                texts_.load_export(repo, texts_from)
                with repo.snapshot():
                    back = dict(texts_.export_items(repo))
                for rel in sorted(set(files) | set(back)):
                    data = back.get(rel)
                    data = data.encode("utf-8") if isinstance(data, str) else data
                    same = False
                    if rel in files and data is not None:
                        with open(files[rel], "rb") as f:
                            same = f.read() == data
                    if not same:
                        raise MigrateError(t("migrate.err.read_back", name=rel))
        if tree:
            load_tree(repo, cfg, tree)
        repo.check()
        repo.enable_wal()
    except BaseException:
        for p in (db_path, db_path + "-wal", db_path + "-shm"):
            with contextlib.suppress(FileNotFoundError):
                os.unlink(p)
        raise
    return repo


def load_tree(repo, cfg, tree):
    """The texts of the depot's tree (tree: {key: path}) into the database: each file its key's text (storage.depot_text:
    its kind and owner), a portrait's version file of before a version of its text (storage.portrait_version), a
    version the same as the one before it none of its own; then every file read back from the database, the version
    written for it, and compared byte for byte (MigrateError on a difference). Inside the caller's transaction, the
    reading back too: a difference leaves nothing written; so does a text the depot's scan holds back (Texts.vet: the
    tree scanned at once, before any write). → {key: (the text's key, version)}.
    """
    from .storage import depot_text, portrait_version
    from .storage.repository import tree_order
    from .storage.texts import Texts

    texts = Texts(repo, cfg)
    written = {}
    bodies = []  # (key, its target, its body): the tree scanned at once (vet), before anything is written
    for key in sorted(tree, key=tree_order):
        with open(tree[key], "rb") as f:
            data = f.read()
        pv = portrait_version(key)
        bodies.append((key, pv[0] if pv else key, data.decode("utf-8")))
    texts.vet([(target, body) for _, target, body in bodies], strict=True)
    with repo.transaction():
        for key, target, body in bodies:
            kind, owner = depot_text(target)
            r = texts.write(target, body, kind, owner, by="migrate")
            written[key] = (target, r["version"], hashlib.sha256(body.encode("utf-8")).hexdigest())
    with repo.snapshot():
        for key, (target, version, digest) in written.items():
            body = texts.read(target, version)
            if body is None or hashlib.sha256(body.encode("utf-8")).hexdigest() != digest:
                raise MigrateError(t("migrate.err.read_back", name=key))
    return {k: w[:2] for k, w in written.items()}


def _prune_tree(state, gone):
    """The folders the tree's texts (gone: their paths) left empty (rounds/<id>/prompts/, characters/<id>/history/,
    exports/, …), taken away up to the depot's top: a round's raw/ keeps its folder, a command makes one it needs.
    """
    tops = {state.root, state.path(".backup")}
    for d in sorted({os.path.dirname(p) for p in gone}, key=len, reverse=True):
        while d not in tops and d.startswith(state.root + os.sep):
            try:
                os.rmdir(d)
            except OSError:  # a folder something else still holds stays
                break
            d = os.path.dirname(d)


def export_texts(state, skip=(), skip_kinds=()):
    """(key, text) of every resource of the depot's database, by name, as the files of before hold it: a document as
    JSON (json_text: keys sorted, indent 2), a history as JSONL (a record a line, keys sorted, in the order written);
    then its texts (storage/texts.py export_items): texts.json, and each version's body as bytes, as it is kept.
    The same data give the same bytes. skip: key prefixes left out; skip_kinds: the texts' kinds left out. Read inside one
    snapshot for a consistent whole.
    """
    from .storage.texts import export_items

    if not state.repository.available():
        return
    with state.repository.connection() as db:
        rows = db.execute("SELECT name, mode FROM resources ORDER BY name").fetchall()
    for name, mode in rows:
        key = name + (".jsonl" if mode == "events" else ".json")
        if skip and key.startswith(tuple(skip)):
            continue
        if mode == "events":
            yield key, "".join(dumps_line(r) + "\n" for r in state.repository.records(key))
        else:
            yield key, json_text(state.repository.read(key))
    for key, data in export_items(state.repository, skip_kinds):
        if not (skip and key.startswith(tuple(skip))):
            yield key, data


def export_files(state, dest):
    """Every resource of the depot's database written into dest as the files of before (a document as JSON, a history
    as JSONL, the same names) and its texts (texts.json, texts/, texts-versions/): the way back from the database,
    and what `db export` writes. → the keys written.
    """
    written = []
    for key, data in export_texts(state):
        path = os.path.join(dest, *key.split("/"))
        if isinstance(data, bytes):
            atomic_write_bytes(path, data)
        else:
            atomic_write(path, data)
        written.append(key)
    return written


def _quiet(db_path):
    """The database's WAL folded into it and switched off, so the file alone is the whole database."""
    with contextlib.closing(sqlite3.connect(db_path, isolation_level=None)) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.execute("PRAGMA journal_mode=DELETE")


def slug(title):
    head = (title or "").split(":", 1)[0].split("(", 1)[0].split(" — ", 1)[0].lower()
    out = "".join(TRANSLIT.get(ch, ch if ("a" <= ch <= "z" or "0" <= ch <= "9") else " ") for ch in head)
    words = out.split()[:NAME_WORDS]
    name = ""
    for w in words:
        if len(name) + len(w) + (1 if name else 0) > NAME_CHARS:
            break
        name = name + "-" + w if name else w
    return name or "train"


def unique(name, taken):
    n, i = name, 2
    while n in taken:
        n = "%s-%d" % (name, i)  # noqa: UP031
        i += 1
    taken.add(n)
    return n


def has_build(c):
    """A car with a build or a PR: in work or a PR, a PR number, or a stage past the sketch."""
    s = c.get("stage")
    return (
        c["status"] in CAR_BUSY
        or bool(c.get("pr"))
        or (bool(s) and s not in stage_lifecycle.PLANNING and s not in stage_lifecycle.TERMINAL)
    )


def plan(old, names=None):
    """(tracks.json, trains.json, the new trains' history rows, the migration row, lines) from an old trains.json.
    names: {tr-NNNN: name} to use instead of the slugs.
    """
    names = names or {}
    tracks, trains, rows, skipped = [], [], [], []
    taken: set[str] = set()
    planning = {}
    now = now_iso()
    for old_t in old["trains"]:
        tracks.append({k: old_t.get(k) for k in TRACK_FIELDS})
        tracks[-1]["notes"] = list(old_t.get("notes") or [])
        planning[old_t["id"]] = {k: old_t.get(k) for k in PLANNING_FIELDS}
        open_ = [c for c in old_t["cars"] if c["status"] not in CAR_DONE]
        if old_t.get("status") not in ("running", "waiting"):
            skipped.append(
                t(
                    "migrate.skip_status",
                    id=old_t["id"],
                    title=old_t["title"],
                    status=OLD_STATUS.get(old_t.get("status"), old_t.get("status")),
                )
            )
            continue
        if not open_:
            skipped.append(t("migrate.skip_no_open", id=old_t["id"], title=old_t["title"]))
            continue
        name = unique(names.get(old_t["id"]) or slug(old_t["title"]), taken)
        state = "impl" if any(has_build(c) for c in open_) else "design"
        st = old_t.get("start") or {}
        tn = {
            "name": name,
            "title": old_t["title"],
            "state": state,
            "cars": ["{}:{}".format(old_t["id"], c["n"]) for c in open_],
            "start": {
                "after": list(st.get("after") or []),
                "not_before": st.get("not_before"),
                "owner": bool(st.get("owner")),
                "note": st.get("note"),
            },
            "slots": old_t.get("slots") or {"policy": "max", "n": 1},
            "est_mtok": None,
            "notes": [],
            "added": now,
            "started": old_t.get("started") if state == "impl" else None,
            "finished": None,
            "states": [
                {
                    "state": state,
                    "at": now,
                    "by": "migrate",
                    "why": t("migrate.why_from_train", id=old_t["id"], status=old_t.get("status")),
                }
            ],
        }
        trains.append(tn)
        rows.append(
            {"ts": now, "event": "migrate", "train": name, "from": old_t["id"], "state": state, "cars": tn["cars"]}
        )
    track_data = {"schema": 2, "next": old.get("next", len(tracks) + 1), "tracks": tracks}
    train_data = {"schema": 2, "trains": trains}
    mig = {
        "ts": now,
        "event": "migrate",
        "track": None,
        "schema": 2,
        "from": "trains.json (schema 1)",
        "archive": [ARCHIVE_TRAINS, ARCHIVE_HISTORY],
        "tracks": len(tracks),
        "cars": sum(len(trk["cars"]) for trk in tracks),
        "trains": {tn["name"]: tn["cars"][0].split(":")[0] for tn in trains},
        "planning": planning,
    }
    from .trains import STATE_LABELS

    L = [
        t("migrate.head_2"),
        t("migrate.tracks_count", tracks=len(tracks), trains=len(old["trains"]), cars=mig["cars"]),
        t("migrate.trains_count", n=len(trains)),
    ]
    L += [
        "  "
        + t(
            "migrate.train_line",
            name=tn["name"],
            track=tn["cars"][0].split(":")[0],
            title=tn["title"],
            state=STATE_LABELS[tn["state"]],
            cars=len(tn["cars"]),
        )
        for tn in trains
    ]
    if skipped:
        L.append(t("migrate.no_train", n=len(skipped)))
        L += ["  " + s for s in skipped]
    return track_data, train_data, rows, mig, L


def cars_of(tracks_or_trains):
    """{ref: (status, stage, pr)} over the tracks (or an old trains.json's trains)."""
    return {
        "{}:{}".format(t["id"], c["n"]): (c["status"], c.get("stage"), c.get("pr"))
        for t in tracks_or_trains
        for c in t["cars"]
    }


def verify(old, track_data, train_data):
    """The tracks hold every car as it was (status, stage, PR); every train's car is an open car of a track, in one
    train at most.
    """
    before, after = cars_of(old["trains"]), cars_of(track_data["tracks"])
    if before != after:
        lost = sorted(set(before) - set(after))
        odd = sorted(r for r in set(before) & set(after) if before[r] != after[r])
        raise MigrateError(t("migrate.err.cars_differ", lost=lost[:5], changed=odd[:5]))
    seen = set()
    for tn in train_data["trains"]:
        for r in tn["cars"]:
            if r not in after or after[r][0] in CAR_DONE or r in seen:
                raise MigrateError(t("migrate.err.train_car", name=tn["name"], ref=r))
            seen.add(r)


def history_rows(state):
    """The old history (the archive when an earlier run made it), each row with `train` read as `track`."""
    arch = state.path(ARCHIVE_HISTORY)
    src = arch if os.path.exists(arch) else state.path("trains-history.jsonl")
    out = []
    for h in read_jsonl(src):
        h = dict(h)
        if "train" in h:
            h["track"] = h.pop("train")
        if "trains" in h:
            h["tracks"] = h.pop("trains")
        out.append(h)
    return out


def run(state, cfg, dry_run=False, names=None):
    """The schemas' steps and the move into the database, as far as they are due, then the data steps, each once: `tree`
    (the texts of the depot's tree), `texts` (the files the records and the settings name). → (lines, 1 when it wrote).
    """
    lines, n = _run_schemas(state, cfg, dry_run, names)
    planned = dry_run and bool(n)
    tree, moved = step_tree(state, cfg, dry_run=dry_run, planned=planned)
    more, wrote = step_texts(state, cfg, dry_run=dry_run, planned=planned)
    return lines + tree + more, 1 if n or moved or wrote else 0


def step_tree(state, cfg, dry_run=False, planned=False):
    """The data step `tree` (storage.texts.STEP_TREE), once: the texts a depot2 of before left in the depot's tree as
    files (tree_files) come into the database, read back and compared (load_tree) in the transaction that leaves the
    step's mark, and a record's brief kept by a full path of such a place (a brief of before) names its key, by the one
    rule asked of every brief the records keep (briefs.rekey: key_of; a text the database already holds too), as a
    round's record of before names its decisions file in a field of its own (round_decisions); only then do the files
    leave the tree by the one rule (take_off): one the depot wrote itself goes, one commit in its git; any other stays,
    its text in the database the same, named in one line. `pending` reads the mark, never the disk. Once it has run, a
    file of the tree where a text of the depot is kept (a person's, one git brought back, a move cut short after its
    commit) is met as `texts sync` meets it (_tree_met), and stays. planned: the schema steps above are not on the disk
    yet (a dry run): it only counts. Returns (lines, whether it wrote).
    """
    from .storage import portrait_version
    from .storage import texts as texts_

    repo = state.repository
    ready = not planned and state.is_sqlite and repo.available()  # no database: nothing to hold them yet
    if ready:
        with repo.connection():  # asked inside a connection: an older storage schema's move comes first
            ready = repo.keeps_texts()
    if ready and texts_.STEP_TREE not in steps_due(state):
        return _tree_met(state, cfg, dry_run)
    files, refused = tree_scan(state, cfg)
    if refused:  # a file at a text's path no command could read: never left behind unseen
        raise MigrateError(t("migrate.err.not_text", name=refused[0][0], why=refused[0][1], n=len(refused)))
    db = os.path.relpath(state.database_path, state.root)
    said = t("migrate.tree_texts", db=db, files=len(files), n=len({(portrait_version(k) or (k,))[0] for k in files}))
    if planned:
        return ([said] if files else []), False
    if not ready:
        return [], False
    _queue_idle(state)
    leave, stay = take_off(state, files)
    if dry_run:
        return [said, *stay], False
    with state.transaction():  # the texts, their reading back and the mark: all of it or nothing
        load_tree(repo, cfg, files)
        named = round_decisions(state, cfg)  # a round's decisions file: its record's own field
        keyed = record_keys(state)  # a topic, a result, a run's rules kept by a path of before: now by its key
        with repo.connection(write=True) as conn:
            briefs.rekey(state, conn)  # a brief kept by a full path of a place of the depot: now by its key (key_of)
            texts_.mark_step(conn, (texts_.STEP_TREE,))
    if leave:
        _leave_tree(state, leave, "team: migrate: the depot's texts left the tree for the database")
    return [
        said,
        *stay,
        *([t("migrate.round_decisions", n=named)] if named else []),
        *([t("migrate.record_keys", n=keyed)] if keyed else []),
    ], True


def _tree_met(state, cfg, dry_run=False):
    """Once the step `tree` has run, the files of the depot's tree where its texts are kept (storage.repository.
    tree_texts, the one walk) are met by `texts sync`'s one rule (Texts.meet_born): one comes in when the database
    holds no text there, is that text when its bytes are a version of it, and is named otherwise, a line with the
    command that takes it; none is ever removed. → (lines, whether it wrote).
    """
    from .storage.repository import tree_texts

    files = tree_texts(state.root)
    if not files:
        return [], False
    tx = briefs.texts(state, cfg)
    if dry_run:
        met = tx.meet_born(files, dry_run=True, by="migrate")
    else:
        _queue_idle(state)
        with state.transaction():
            met = tx.meet_born(files, by="migrate")
    lines = [t("migrate.tree_met", n=len(met["changed"]))] if met["changed"] else []
    return lines + _refused_lines(met), bool(met["changed"]) and not dry_run


def round_decisions(state, cfg):
    """A round's record of before names the decisions file it read in a field of its own (`decisions`, as `input` and
    `contexts`; textsrc.named reads it): a depot2 of before kept it only among its `sources`, the words that also name
    the commands it read (each a full path or words). It is the one of them the decisions' mask names
    (bundle.decisions_mask: taken once, from the settings at the step — a record of before keeps no mask; by the mask
    alone, bundle.decisions_named, so a file since gone is named too; the round put it after its input and contexts:
    the last such), by its key; None when none is. Once, in migrate's step `tree`, in its transaction; a record that
    has the field keeps it. → how many name one.
    """
    from .bundle import decisions_mask, decisions_named
    from .round import round_ids
    from .storage.texts import key_of

    mask = decisions_mask(cfg)
    named = 0
    for rid in round_ids(state):
        path = os.path.join(state.rounds_dir(), rid, "round.json")
        rec = state.load(path)
        if not isinstance(rec, dict) or "decisions" in rec:
            continue
        words = [s for s in rec.get("sources") or [] if isinstance(s, str) and s]
        found = [key_of(state.root, s) for s in words if mask and decisions_named(mask, s)]
        rec["decisions"] = found[-1] if found else None
        state.save(path, rec)
        named += bool(found)
    return named


def record_keys(state):
    """A record of before keeps a text by a path where a record now keeps its key (kept_key takes a key alone): a
    brainstorm's `topic_file` and a round's record of it (its brainstorm's proposals) — a path in
    brainstorm.topics_dir, as a depot2 of before wrote the topic's file —, an order's `results` (a file copied into
    orders.results_dir) and a run's `rules` (the words of rules.files, `~/…`). Each is keyed once by the one rule
    (key_of: a relative path from the current folder, as the command of before took it): a topic and a rule by its
    key; a result by its full path (a file copied stays one, kept_key keys it). A brainstorm and an order by an event
    of the status they have (an event log only grows: the item is the merge of its events), a round's and a run's
    record in place. Once, in migrate's step `tree`, in its transaction, before the step `texts` reads them
    (textsrc.named); a record that keeps a key already is left. → how many records it keyed.
    """
    from .extras import Brainstorms, Orders
    from .round import round_ids
    from .storage.texts import full_path, kept_key, key_of

    root = state.root

    def keyed(value):  # a key as it is; a path of before by the one rule
        if not isinstance(value, str) or not value:
            return value
        try:
            return kept_key(root, value)
        except ValueError:  # relative, `~/…`: a path from the current folder, as it was taken then
            return key_of(root, value)

    def kept_file(value):  # a result: a key as it is (a text), a file of before by its full path
        if not isinstance(value, str) or not value:
            return value
        try:
            kept_key(root, value)
        except ValueError:
            return full_path(value)
        return value

    n = 0
    logs = ((Brainstorms(state), "topic_file", keyed), (Orders(state), "results", kept_file))
    for log, field, rule in logs:
        for e in log.items():
            old = e.get(field)
            new = [rule(v) for v in old] if isinstance(old, list) else rule(old)
            if new != old:
                log.add(e["id"], e["status"], **{field: new})
                n += 1
    for rid in round_ids(state):
        path = os.path.join(state.rounds_dir(), rid, "round.json")
        rec = state.load(path)
        proposals = ((rec.get("brainstorm") or {}).get("proposals") or []) if isinstance(rec, dict) else []
        found = [p for p in proposals if isinstance(p, dict) and keyed(p.get("topic_file")) != p.get("topic_file")]
        for p in found:
            p["topic_file"] = keyed(p["topic_file"])
        if found:
            state.save(path, rec)
            n += 1
    agents = state.load(state.path("agents.json")) or {}
    found = [ag for ag in agents.get("agents") or [] if isinstance(ag.get("rules"), list)
             and [keyed(r) for r in ag["rules"]] != ag["rules"]]  # fmt: skip
    for ag in found:
        ag["rules"] = [keyed(r) for r in ag["rules"]]
    if found:
        state.save(state.path("agents.json"), agents)
    return n + len(found)


def depot_written(state, files):
    """{key: path} of the files (files: {key: path}) the depot wrote itself: a commit of its own (its author, store.
    DEPOT_EMAIL) in its git's history wrote each one's very bytes at its path. Any other file is not — a person's, even
    one the person committed; one changed since; a link; every file of a depot with no git.
    """
    if not files or not state.is_git():
        return {}
    form = state.git("rev-parse", "--show-object-format", check=False).stdout.strip() or "sha1"
    if form not in ("sha1", "sha256"):
        return {}
    rels = {k: os.path.relpath(p, state.root).replace(os.sep, "/") for k, p in files.items()}
    tops = sorted({r.split("/", 1)[0] for r in rels.values()})  # the walk of the log: the folders asked of it alone
    log = state.git(
        "--literal-pathspecs", "log", "-z", "--raw", "--no-renames", "--no-abbrev", "-F", f"--author=<{DEPOT_EMAIL}>",
        "--format=%x01%ae", "HEAD", "--", *tops, check=False,
    )  # fmt: skip
    if log.returncode:  # no commit yet
        return {}
    wrote = {}  # path → the blobs the depot's commits wrote there
    for commit in log.stdout.split("\x01")[1:]:
        email, _, raw = commit.partition("\0")
        if email != DEPOT_EMAIL:
            continue
        parts = raw.split("\0")
        for meta, rel in zip(parts[::2], parts[1::2], strict=False):
            fields = meta.strip().lstrip(":").split()  # src mode, dst mode, src blob, dst blob, status
            if len(fields) == 5 and fields[1] != "120000":  # a link's blob is its target's name, not the bytes read
                wrote.setdefault(rel, set()).add(fields[3])
    out = {}
    for key, p in files.items():
        blobs = wrote.get(rels[key])
        if not blobs or os.path.islink(p):
            continue
        with open(p, "rb") as f:
            data = f.read()
        if hashlib.new(form, b"blob %d\0" % len(data) + data).hexdigest() in blobs:
            out[key] = p
    return out


def take_off(state, files):
    """The one rule of a file migrate takes off the disk, for each step that moves files into the database (the move of
    the files of before, the step `tree`); files: {key: path}, every one the database now holds, read back and
    compared. Only a file the depot wrote itself goes (depot_written): its git keeps those very bytes. Any other stays
    where it is, named in one line with why (no git; no commit of the depot's holds it so). → ({key: path} that go,
    the lines).
    """
    from .storage.repository import tree_order

    leave = depot_written(state, files)
    why = t("migrate.stays_not_depot") if state.is_git() else t("migrate.stays_no_git")
    stay = [t("migrate.stays", where=files[k], why=why) for k in sorted(files, key=tree_order) if k not in leave]
    return leave, ([t("migrate.files_left", n=len(leave))] if leave else []) + stay


def _leave_tree(state, files, message):
    """The files take_off lets go (files: {key: path}) leave the tree: unlinked, the folders they leave empty taken
    away, one commit in the depot's git (with what the move touched).
    """
    for p in files.values():
        os.unlink(p)
    _prune_tree(state, files.values())
    _commit_files(state, sorted(files.values()), message)


def step_texts(state, cfg, dry_run=False, planned=False, by="migrate"):
    """The data step `texts` (storage schema 4), once: every file the records and the settings name (textsrc.sources,
    the one list `texts sync` takes: the paths the records name — briefs, rules handed on, a round's input, contexts
    and decisions, topics, results — and the files of the settings) is met by `texts sync`'s one way (Texts.sync): a
    file that is a text comes in, by the kind its source gives (a topic or a result a depot2 of before left as a file:
    born in the depot, no source); a file that is gone or is no text is said and left. The step leaves its mark in the
    database (`storage.texts.STEP_TEXTS`), and `pending` reads that mark, never the disk. planned: the schema steps
    above are not on the disk yet (a dry run): it only says so; a dry run counts what would come in.
    Returns (lines, whether it wrote).
    """
    if planned:
        return [t("migrate.texts_planned")], False
    if not briefs.step_due(state):
        return [], False
    from .storage import texts as texts_

    tx = briefs.texts(state, cfg)
    if dry_run:
        met, missing = textsrc.sync(state, cfg, tx, dry_run=True, by=by)
        return [t("migrate.texts_due", n=len(met["changed"])), *_refused_lines(met), *missing], False
    with state.transaction():  # one write for all of them, and the mark with them
        met, missing = textsrc.sync(state, cfg, tx, by=by)
        with state.repository.connection(write=True) as db:
            texts_.mark_step(db, (texts_.STEP_TEXTS,))
    return [t("migrate.texts_done", n=len(met["changed"])), *_refused_lines(met), *missing], True


def _refused_lines(met):
    """The lines of the files `texts sync` could not take (Texts.sync's `refused`), each with why."""
    from .storage.texts import shown_key

    return [t("migrate.texts_refused", path=shown_key(k), why=w) for k, w in met["refused"]]


def _queue_idle(state):
    """The merge queue does not ride (its old code would write the files of before): else MigrateError."""
    from .merge import lock_held

    pid = lock_held(state)
    if pid:
        raise MigrateError(t("migrate.err.queue_riding", pid=pid))


def _run_schemas(state, cfg, dry_run=False, names=None):
    """The schemas' steps and the move into the database (`run`'s first part).

    One way for every depot: its database (if any) exported to a work folder, or, with none yet, its files of before
    laid there; the steps run there, the whole loaded into a new database (the archives the steps write as its texts),
    read back and compared, which then takes the old one's place (kept beside it as depot.sqlite3-schema-N). Only then
    do the files of before leave the tree, by the one rule (take_off): a file the depot wrote itself goes; any other
    stays, named. Cut short anywhere, the depot is as it was. Once the database is there, a file of before beside it is
    a copy (held): never laid over its export, read or taken again; one that differs from it is named (copies_differ).
    """
    found = legacy(state)
    has_db = held(state)
    files, copies = ({}, found) if has_db else (found, {})
    v, by = version_of(state)
    behind = db_behind(state)
    differ = copies_differ(state, copies)
    if not files and (v is None or v >= SCHEMA) and not behind:
        return [t("migrate.nothing", v=v, file=by) if v is not None else t("migrate.nothing_no_data"), *differ], 0
    if not state.is_sqlite:
        raise MigrateError(t("migrate.err.not_sqlite"))
    _queue_idle(state)
    work = tempfile.mkdtemp(prefix="depot2-migrate-")
    try:
        if has_db:
            export_files(state, work)
        for key, path in files.items():
            dest = os.path.join(work, *key.split("/"))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy2(path, dest)
        db_name = os.path.basename(state.database_path)
        for name in os.listdir(state.root):  # the files beside the state the steps read too (the archives of before)
            p = os.path.join(state.root, name)
            skip = name.startswith((db_name, ".sqlite-import-", ".lock")) or name in copies
            if os.path.isfile(p) and not skip and not os.path.exists(os.path.join(work, name)):
                shutil.copy2(p, os.path.join(work, name))
        fs = FileState(work)
        L, _n = steps(fs, cfg, dry_run, names)
        moved = legacy(fs)
        items = _items(moved)
        db = os.path.relpath(state.database_path, state.root)
        if files:
            L.append(t("migrate.import_head", db=db, **_counts(items)))
        if behind:
            what = ", ".join(t(f"migrate.storage_{n}") for n in range(behind + 1, STORAGE_SCHEMA + 1))
            L.append(t("migrate.db_schema", db=db, old=behind, new=STORAGE_SCHEMA, what=what, **_counts(items)))
        from .storage import depot_text
        from .storage.texts import counts as text_counts

        n_texts, n_versions = text_counts(work)
        if n_texts:
            L.append(t("migrate.texts", db=db, n=n_texts, versions=n_versions))
        leave, stay = take_off(state, files)
        if dry_run:
            return [t("migrate.dry_run"), *L, *stay, *differ], 1
        wrote = {}  # what the steps wrote beside the state: the archives, texts of the new database, never the tree's
        for d, _dirs, names_ in os.walk(work):
            for name in names_:
                rel = os.path.relpath(os.path.join(d, name), work).replace(os.sep, "/")
                if rel not in moved and not os.path.exists(state.path(*rel.split("/"))):
                    wrote[rel] = os.path.join(d, name)
        archives = {k: p for k, p in wrote.items() if depot_text(k)}
        tmp = os.path.join(os.path.dirname(state.database_path), ".sqlite-import-%d" % os.getpid())  # noqa: UP031
        _load_checked(items, tmp, work, archives, cfg)
        for rel in sorted(set(wrote) - set(archives)):  # none a step writes today; kept a file, as it was written
            os.makedirs(os.path.dirname(state.path(rel)), exist_ok=True)
            shutil.copy2(wrote[rel], state.path(rel))
            state.touch(state.path(rel))
        if has_db:
            kept = state.database_path + "-schema-%s" % (v or 0) + ("-storage-%d" % behind if behind else "")  # noqa: UP031
            _quiet(state.database_path)
            os.replace(state.database_path, kept)
            L.append(t("migrate.db_kept", kept=os.path.basename(kept)))
        os.replace(tmp, state.database_path)
        if files:
            L.append(t("migrate.import_checked"))
        _leave_tree(state, leave, f"team: migrate the depot to schema {SCHEMA}, its state in {db}")
        return [*L, *stay, *differ], 1
    finally:
        shutil.rmtree(work, ignore_errors=True)


def copies_differ(state, copies):
    """The lines of the files of before beside the database (copies: {key: path}; held: never read, taken or removed)
    that differ from what it holds at their key, or that it holds nothing at — a person's file, an older copy, one a
    step of migrate changed. One the same says nothing.
    """
    if not copies:
        return []
    from .storage import texts as texts_
    from .storage.rows import equivalent

    repo, out, exported = state.repository, [], None
    with repo.snapshot():
        for key, path in sorted(copies.items()):
            try:
                if texts_.is_export_key(key):
                    if exported is None:
                        exported = {
                            k: v.encode("utf-8") if isinstance(v, str) else v for k, v in texts_.export_items(repo)
                        }
                    with open(path, "rb") as f:
                        same = f.read() == exported.get(key)
                elif key.endswith(".jsonl"):
                    same = repo.exists(key) and equivalent(read_jsonl(path), repo.records(key))
                else:
                    same = repo.exists(key) and equivalent(read_json(path), repo.read(key))
            except (OSError, ValueError):  # unreadable, or no JSON: not what the database holds
                same = False
            if not same:
                out.append(t("migrate.copy_differs", where=path, cmd=i18n.command("db export DIR")))
    return out


def _commit_files(state, gone, message):
    """The depot's git: the files that left staged as removed, what the move touched added, the database's names in
    .gitignore; one commit, the depot's own (store.depot_env).
    """
    if not state.is_git():
        state.touched.clear()
        return
    state.init_git()  # the database's names in .gitignore
    rel = sorted({os.path.relpath(p, state.root) for p in [*gone, *state.touched]} | {".gitignore"})
    present = [r for r in rel if os.path.exists(state.path(r))]
    tracked_gone = [r for r in state.git("ls-files", "--", *rel).stdout.splitlines() if r and r not in present]
    if present:
        state.git("add", "--", *present)
    if tracked_gone:
        state.git("rm", "-q", "--cached", "--ignore-unmatch", "--", *tracked_gone)
    state.touched.clear()
    if state.git("diff", "--cached", "--name-only").stdout.strip():
        state.git("commit", "-q", "-m", message, env=depot_env())


def steps(state, cfg, dry_run=False, names=None):
    """The schemas' steps on a depot's files (FileState), from its schema to today's. → (lines, 1 when due)."""
    v, _by = version_of(state)
    if v is None or v >= SCHEMA:
        return [], 0
    L = []
    if v < 2:
        L += step_tracks_trains(state, dry_run, names)
    if v < 3:
        L += step_marks(state, dry_run, planned=v < 2)
    if v < 4:
        L += step_priority(state, dry_run, planned=dry_run and v < 2)
    if v < 5:
        L += step_arrivals(state, cfg, dry_run, planned=dry_run and v < 4)
    L += step_queues(state, cfg, dry_run, planned=dry_run and v < 2)
    return L, 1


def step_tracks_trains(state, dry_run=False, names=None):
    """Schema 1 → 2: the old trains become the tracks and the trains (the module's head)."""
    old = read_json(state.path("trains.json"))
    arch = state.path(ARCHIVE_TRAINS)
    if os.path.exists(arch):  # a run cut short: the trains.json of before is the archive's
        old = read_json(arch)
    track_data, train_data, rows, mig, L = plan(old, names)
    verify(old, track_data, train_data)
    hist = history_rows(state)
    L.append(t("migrate.history", n=len(hist), hist=ARCHIVE_HISTORY, trains=ARCHIVE_TRAINS))
    if dry_run:
        return L
    if not os.path.exists(arch):
        write_new(arch, read_text(state.path("trains.json")))
        state.touch(arch)
    harch = state.path(ARCHIVE_HISTORY)
    if not os.path.exists(harch) and os.path.exists(state.path("trains-history.jsonl")):
        write_new(harch, read_text(state.path("trains-history.jsonl")))
        state.touch(harch)
    from .store import dumps_line

    atomic_write(state.path("tracks-history.jsonl"), "".join(dumps_line(h) + "\n" for h in hist))
    append_jsonl(state.path("tracks-history.jsonl"), mig)
    write_json(state.path("tracks.json"), track_data)
    atomic_write(state.path("trains-history.jsonl"), "".join(dumps_line(r) + "\n" for r in rows))
    write_json(state.path("trains.json"), train_data)  # the gate flips last
    for f in ("tracks-history.jsonl", "tracks.json", "trains-history.jsonl", "trains.json"):
        state.touch(state.path(f))
    return L


def legacy_words(stack_data):
    return {
        o["id"]: ((o.get("dod") or {}).get("legacy_check") or {}).get("state")
        for o in (stack_data or {}).get("objects") or []
        if "legacy_check" in (o.get("dod") or {})
    }


def step_marks(state, dry_run=False, planned=False):
    stack_data = read_json(state.path("stack.json"))
    words = legacy_words(stack_data)
    L = [
        t("migrate.head_3"),
        t("migrate.legacy_words", words=", ".join(f"{k} ({v})" for k, v in sorted(words.items())))
        if words
        else t("migrate.legacy_none"),
        t("migrate.marks_empty"),
    ]
    if dry_run:
        return L
    if words:
        for o in stack_data["objects"]:
            if "legacy_check" in (o.get("dod") or {}):
                o["dod"].pop("legacy_check")
        write_json(state.path("stack.json"), stack_data)
        state.touch(state.path("stack.json"))
    append_jsonl(
        state.path("tracks-history.jsonl"),
        {
            "ts": now_iso(),
            "event": "migrate",
            "track": None,
            "schema": 3,
            "from": "schema 2",
            "legacy_check": words or None,
        },
    )
    for f in ("tracks.json", "trains.json"):  # the gate flips last
        d = read_json(state.path(f))
        if d is not None:
            d["schema"] = 3
            write_json(state.path(f), d)
    for f in ("tracks-history.jsonl", "tracks.json", "trains.json"):
        state.touch(state.path(f))
    return L


QUEUE_FILES = ("wishes", "think", "todo")
QUEUE_WORDS = i18n.Labels("migrate.queue", QUEUE_FILES)  # a queue's name in the step's lines
STACK_FILES = ("stack.json", "team-stack.json")


def queue_priority(entries):
    from .queues import note_prio

    out = {}
    for e in entries:
        if "priority" in e and "prio" not in e:
            continue
        word = e.get("prio") if e.get("prio") in pri.WORDS else None
        note = None if word else note_prio(e)
        p = e["priority"] if "priority" in e else pri.WORDS[word or note] if (word or note) else pri.DEFAULT
        out[e["id"]] = (word or note, bool(note), p)
    return out


def step_priority(state, dry_run=False, planned=False):
    """Schema 3 → 4: the priority 1-10 (the module's head). planned: a dry run of the steps before came first (the
    tracks and the trains on the disk are not today's yet).
    """
    L = [t("migrate.head_4")]
    rows, counts = [], {}
    for name in QUEUE_FILES:
        path = state.path(name + ".json")
        d = read_json(path)
        got = queue_priority((d or {}).get("entries") or [])
        counts[name] = len(got)
        notes = sorted(k for k, v in got.items() if v[1])
        by = pri.counts([{"priority": v[2]} for v in got.values()])
        L.append(
            t("migrate.queue_prio", queue=QUEUE_WORDS[name], n=len(got))
            + (": " + pri.counts_cell(by) if got else "")
            + ("; " + t("migrate.prio_notes", ids=", ".join(notes)) if notes else "")
        )
        if got and not dry_run:
            for e in d["entries"]:
                if e["id"] in got:
                    e["priority"] = got[e["id"]][2]
                    e.pop("prio", None)
            rows.append(
                (
                    path,
                    d,
                    state.path(name + "-history.jsonl"),
                    {
                        "ts": now_iso(),
                        "event": "migrate_priority",
                        "entry": None,
                        "schema": 4,
                        "prio": {k: v[0] for k, v in got.items()},
                        "from_notes": notes or None,
                    },
                )
            )
    for path, d, hpath, row in rows:  # the queues first: a run cut short finds them done and goes on
        write_json(path, d)
        append_jsonl(hpath, row)
        state.touch(path)
        state.touch(hpath)
    tracks = read_json(state.path("tracks.json")) if not planned else None
    cars = {
        "{}:{}".format(trk["id"], c["n"]): c
        for trk in (tracks or {}).get("tracks") or []
        for c in trk.get("cars") or []
    }
    by_st = {c["st"]: c for c in cars.values() if c.get("st")}
    for f in STACK_FILES:
        d = read_json(state.path(f))
        objs = [o for o in (d or {}).get("objects") or [] if "priority" not in o]
        counts[f.split(".")[0]] = len(objs)
        if objs and not dry_run:
            for o in objs:
                o["priority"] = pri.of(by_st.get(o["id"])) if o["id"] in by_st else pri.DEFAULT
            write_json(state.path(f), d)
            state.touch(state.path(f))
    if planned:
        L.append(t("migrate.prio_planned"))
    else:
        trains = read_json(state.path("trains.json")) or {}
        miss_c = [c for c in cars.values() if "priority" not in c]
        miss_t = [tn for tn in trains.get("trains") or [] if "priority" not in tn]
        counts.update(cars=len(miss_c), trains=len(miss_t))
        L.append(
            t(
                "migrate.prio_default",
                trains=len(miss_t),
                cars=len(miss_c),
                stack=counts["stack"],
                tstack=counts["team-stack"],
            )
        )
        if not dry_run:
            for c in miss_c:
                c["priority"] = pri.DEFAULT
            for tn in miss_t:
                tn["priority"] = pri.DEFAULT
            append_jsonl(
                state.path("tracks-history.jsonl"),
                {
                    "ts": now_iso(),
                    "event": "migrate",
                    "track": None,
                    "schema": 4,
                    "from": "schema 3",
                    "priority": counts,
                },
            )
            for f, d in (("tracks.json", tracks), ("trains.json", trains)):  # the gate flips last
                if d:
                    d["schema"] = 4
                    write_json(state.path(f), d)
            for f in ("tracks-history.jsonl", "tracks.json", "trains.json"):
                state.touch(state.path(f))
    return L


def arrivals_by():
    """Who moved the cars of schema 5 (a car's history row), in the run's language."""
    return t("migrate.arrivals_by")


def step_arrivals(state, cfg, dry_run=False, planned=False):
    from .merge import epoch, hhmm

    L = [t("migrate.head_5")]
    if planned:
        L.append(t("migrate.arr_planned"))
        return L
    rides = car_queries.rides(state)
    rolling = [it["ref"] for it in _rolling(state, cfg)]
    cars = car_queries.rolled_before(state, cfg, rides[-1][0]) if rides else []
    if rides:
        last = rides[-1][1]
        L.append(t("migrate.arr_last", pr=last["pr"], id=last["id"], at=hhmm(rides[-1][0]), n=len(cars)))
    else:
        L.append(t("migrate.arr_none"))
    moved = {}
    for car, at in cars:
        ts, ride = next((r for r in rides if epoch(r[0]) > epoch(at)), rides[-1])
        why = t("migrate.arr_why", pr=ride["pr"], id=ride["id"], at=hhmm(ts))
        L.append(t("migrate.arr_line", car=car.label, title=clip_title(car.title()), at=hhmm(at), why=why))
        if not dry_run:
            car.move("arrived", why=why, by=arrivals_by())
        moved[car.car_ref or car.ref] = ride["id"]
    left = [r for r in rolling if r not in moved]
    if left:
        L.append(t("migrate.arr_left", n=len(left), refs=", ".join(left)))
    if dry_run:
        return L
    append_jsonl(
        state.path("tracks-history.jsonl"),
        {
            "ts": now_iso(),
            "event": "migrate",
            "track": None,
            "schema": 5,
            "from": "schema 4",
            "arrived": moved or None,
            "last_ride": rides[-1][1]["id"] if rides else None,
        },
    )
    for f in ("tracks.json", "trains.json"):  # the gate flips last
        d = read_json(state.path(f))
        if d is not None:
            d["schema"] = 5
            write_json(state.path(f), d)
    for f in ("tracks-history.jsonl", "tracks.json", "trains.json"):
        state.touch(state.path(f))
    return L


# --- schema 5 → 6: the queues of before become tracks ------------------------------------------------------------


def title_head(title):
    """A track's name as its title gives it: the part before the first colon, folded («todo: leftovers» is todo)."""
    return i18n.fold((title or "").split(":", 1)[0])


def _neg_date(d):
    """Newest first: a sort key that reverses YYYY-MM-DD; no date sorts last."""
    if not d:
        return "~"
    return "".join(chr(ord("9") - ord(ch) + ord("0")) if ch.isdigit() else ch for ch in d)


def queue_order(name, entries):
    """The open entries in the order their queue's table showed them: the most important first; the wishes then the
    newest first, the others in the file's order.
    """
    if name == "wishes":
        return sorted(entries, key=lambda e: (-pri.of(e), _neg_date(e.get("date")), e["id"]))
    return sorted(entries, key=lambda e: -pri.of(e))


TODO_KIND = i18n.Labels("queues.kind", ("bug", "perf", "text", "cleanup", "reminder"))  # a todo's kind, in words


def entry_text(name, e):
    """What an entry said, on one line: its words, questions, version, place, source (the note of its car)."""

    def one(x):
        return " ".join(str(x or "").split())

    if name == "wishes":
        words, text = one(e.get("words")), one(e.get("text"))
        out = (
            one(e.get("title"))
            + (t("queues.wishes.take_words", words=words) if words else "")
            + ("; %s" % text if text else "")  # noqa: UP031
        )
    elif name == "think":
        qs = [one(q) for q in e.get("questions") or [] if one(q)]
        text = one(e.get("text"))
        out = (
            one(e.get("topic"))
            + (
                t("queues.think.take_questions", list="; ".join("%d) %s" % (i, q) for i, q in enumerate(qs, 1)))  # noqa: UP031
                if qs
                else ""
            )
            + ("; %s" % text if text else "")  # noqa: UP031
        )
        bits = [
            t("migrate.bit_by", v=one(e["by"])) if e.get("by") else None,
            t("migrate.bit_related", v=", ".join(e["related"])) if e.get("related") else None,
            t("migrate.bit_round", v=e["round"]) if e.get("status") == "in_round" and e.get("round") else None,
        ]
        out += "".join(" (%s)" % b for b in bits if b)  # noqa: UP031
    else:
        title, text = one(e.get("title")), one(e.get("text"))
        out = "%s: %s" % (title, text) if title and text and not text.startswith(title) else (text or title)  # noqa: UP031
        bits = [
            x
            for x in (
                t("queues.todo.bit_kind", v=TODO_KIND.get(e["kind"], e["kind"])) if e.get("kind") else None,
                t("queues.todo.bit_version", v=e["version"]) if e.get("version") else None,
                t("queues.todo.bit_where", v=", ".join(e["where"])) if e.get("where") else None,
                t("queues.todo.bit_source", v=e["source"]) if e.get("source") else None,
                t("queues.todo.bit_when", v=e["trigger"]) if e.get("trigger") else None,
                t("migrate.bit_in_pr", v=e["pr"]) if e.get("status") == "in_pr" and e.get("pr") else None,
            )
            if x
        ]
        out += " (%s)" % "; ".join(bits) if bits else ""  # noqa: UP031
    if e.get("links"):
        out += " " + t("migrate.bit_links", v=", ".join(str(x) for x in e["links"]))
    return out


def entry_car(tr, trk, name, e, n, by):
    """The car an open entry becomes on its track: its title, priority, date, notes, and — a wish's and a to-think
    entry's — its stage, its history of stages and its open questions; `from` names the entry.
    """
    from .queues import SOURCE_KIND, SOURCE_LABELS, _clip

    head = e.get("title") or e.get("topic") or e.get("text") or e["id"]
    note = (
        "%s: %s"  # noqa: UP031
        % (
            now_iso()[:10],
            t(
                "queues.take_note",
                id=e["id"],
                kind=SOURCE_LABELS[SOURCE_KIND[e["id"][:2]]],
                date=e.get("date") or (e.get("added") or "")[:10],
                text=entry_text(name, e),
            ),
        )
    )
    c = tr._new_car(trk, _clip(head, 100), n=n, by=by, src=e["id"], priority=pri.of(e), note=note)
    c["notes"] += [x for x in e.get("notes") or [] if isinstance(x, str) and x.strip()]
    c["added"] = e.get("added") or c["added"]
    if e.get("stage") in stage_lifecycle.PLANNING and e.get("stages"):
        c["stage"], c["stages"] = e["stage"], list(e["stages"])
    else:
        car_transitions.initialize_stage(c, "bogie", by, t("migrate.queue_why", id=e["id"]))
    for k in ("asks", "needs_project"):
        if e.get(k):
            c[k] = e[k]
    return c


def queue_plan(state, cfg):
    """What the step does, read only: [{name, path (the file it reads), data, track (or None: a new one), others
    (more tracks of the name), cars [(entry, the car's name)], found {id: the car's ref of a run cut short}}].
    """
    from .queues import ARCHIVE, OLD_QUEUES
    from .tracks import Tracks

    tr = Tracks(state, cfg)
    out = []
    for name, prefix, track_name, _, open_ in OLD_QUEUES:
        path = state.path(name + ".json")
        if not os.path.exists(path):
            path = state.path(ARCHIVE % name)
        d = read_json(path)
        if d is None:
            continue
        named = [trk for trk in tr.tracks() if title_head(trk["title"]) == i18n.fold(track_name)]
        live = [trk for trk in named if not tr.done(trk)]
        trk = (live or named or [None])[0]
        opened = [e for e in d.get("entries") or [] if e.get("status") in open_]
        ids, found = {e["id"] for e in opened}, {}
        if trk is not None:  # an open entry a car names already: a run cut short wrote it
            for c in trk["cars"]:
                for src in c.get("from") or ():
                    if src in ids:
                        found.setdefault(src, "%s:%s" % (trk["id"], c["n"]))  # noqa: UP031
        rows = queue_order(name, [e for e in opened if e["id"] not in found])
        taken = {c["n"] for c in trk["cars"]} | {p["n"] for p in trk.get("moved_out") or ()} if trk else set()
        own = {}
        for e in rows:  # an entry keeps its number as the car's name where the track has it free
            n = str(int(e["id"].split("-", 1)[1]))
            if n not in taken:
                own[e["id"]] = n
                taken.add(n)
        nxt = max([int(x) for x in taken if x.isdigit()] or [0]) + 1
        cars = []
        for e in rows:
            if e["id"] not in own:
                own[e["id"]], nxt = str(nxt), nxt + 1
            cars.append((e, own[e["id"]]))
        out.append(
            {
                "name": name,
                "prefix": prefix,
                "track_name": track_name,
                "path": path,
                "data": d,
                "track": trk,
                "others": [x for x in named if x is not trk],
                "cars": cars,
                "found": found,
                "entries": d.get("entries") or [],
                "open": open_,
            }
        )
    return tr, out


def step_queues(state, cfg, dry_run=False, planned=False):
    """Schema 5 → 6: the queues of before (wishes, to-think, todo) become tracks of the same name (queues.py's head).
    Each open entry is a car on its track — named by the entry's number where that is free, `from` the entry, its
    text in the car's note; a closed or a taken one stays in the archive, which keeps every entry as it was and, on
    a moved one, `moved_to`: its car. A track whose title (before a colon) is the name is used, else one is added.
    planned: the steps before are not on the disk yet (a dry run): the tracks are read as they are.
    """
    from .queues import ARCHIVE, ARCHIVE_HISTORY

    by = t("migrate.queue_by")
    L = [t("migrate.head_6")]
    tr, plan_ = queue_plan(state, cfg)
    if not plan_:
        L.append(t("migrate.queues_none"))
    moved_all, track_of, added = {}, {}, []
    for p in plan_:
        name, trk = p["name"], p["track"]
        n_open = len(p["cars"]) + len(p["found"])
        closed = [e for e in p["entries"] if e.get("status") not in p["open"]]
        new = trk is None and bool(p["cars"])
        if new and not dry_run:
            trk = tr._new_track(p["track_name"])
            trk["notes"].append(
                "%s: %s" % (now_iso()[:10], t("migrate.queue_track_note", queue=QUEUE_WORDS[name], prefix=p["prefix"]))  # noqa: UP031
            )
            tr._place(trk, None)
            added.append(trk)
        track_of[name] = trk["id"] if trk is not None else None
        moved = dict(p["found"])
        for e, n in p["cars"]:
            if trk is None:  # a dry run's new track
                moved[e["id"]] = "%s:%s" % (t("migrate.new_track"), n)  # noqa: UP031
                continue
            c = entry_car(tr, trk, name, e, n, by)
            if not dry_run:
                tr._place_car(trk, c, None)
            moved[e["id"]] = "%s:%s" % (trk["id"], n)  # noqa: UP031
        moved_all[name] = moved
        where = (
            t("migrate.queue_new_track", name=p["track_name"])
            if trk is None or new
            else t("migrate.queue_old_track", id=trk["id"], title=clip_title(trk["title"], 50))
        )
        prio = pri.counts_cell(pri.counts([e for e, _ in p["cars"]]))
        L.append(
            t(
                "migrate.queue_line",
                queue=QUEUE_WORDS[name],
                total=len(p["entries"]),
                n=n_open,
                where=where,
                prio=prio if p["cars"] else "—",
                closed=len(closed),
                archive=ARCHIVE % name,
            )
        )
        if p["found"]:
            L.append("  " + t("migrate.queue_found", n=len(p["found"])))
        if p["others"]:
            L.append("  " + t("migrate.queue_others", ids=", ".join(x["id"] for x in p["others"])))
        if dry_run and p["cars"]:
            L.append(
                "  "
                + t(
                    "migrate.queue_first",
                    list=", ".join("%s → %s" % (e["id"], moved[e["id"]]) for e, _ in p["cars"][:3]),  # noqa: UP031
                )
            )
    if planned:
        L.append(t("migrate.queues_planned"))
    if dry_run:
        return L
    write_json(tr.path, tr.data)  # the cars first: a run cut short finds them by their `from`, and goes on
    state.touch(tr.path)
    for trk in added:
        tr._hist("add", trk["id"], title=trk["title"], by=by, at=tr.data["tracks"].index(trk) + 1)
    tr._hist(
        "migrate",
        None,
        schema=6,
        **{
            "from": "schema 5",
            "queues": {
                p["name"]: {
                    "track": track_of[p["name"]],
                    "moved": moved_all[p["name"]] or None,
                    "archive": ARCHIVE % p["name"],
                }
                for p in plan_
            },
        },
    )
    for p in plan_:  # the archive: every entry as it was, a moved one with its car
        name, d = p["name"], p["data"]
        for e in d.get("entries") or []:
            if e["id"] in moved_all[name]:
                e["moved_to"] = moved_all[name][e["id"]]
        arch, harch = state.path(ARCHIVE % name), state.path(ARCHIVE_HISTORY % name)
        write_json(arch, d)
        state.touch(arch)
        hist = state.path(name + "-history.jsonl")
        if not os.path.exists(harch):
            write_new(harch, read_text(hist, ""))
        append_jsonl(
            harch, {"ts": now_iso(), "event": "migrate", "entry": None, "schema": 6, "moved": moved_all[name] or None}
        )
        state.touch(harch)
        for f in (state.path(name + ".json"), hist):  # the files of before go: the archive is theirs now
            if os.path.exists(f):
                os.remove(f)
                state.touch(f)
    for f in ("tracks.json", "trains.json"):  # the gate flips last
        d = read_json(state.path(f))
        if d is not None:
            d["schema"] = 6
            write_json(state.path(f), d)
    for f in ("tracks-history.jsonl", "tracks.json", "trains.json"):
        state.touch(state.path(f))
    return L


def clip_title(text, n=60):
    t = " ".join((text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _rolling(state, cfg):
    from .board import Board

    return [it for it in Board(state, cfg).items(with_gates=False) if it["stage"] == "rolling"]


# --- the spend the bookings of before left out: `depot2 migrate` alone runs it, never another command -------------


def step_spend(state, cfg, dry_run=False, planned=False):
    """The turns of the runs' transcripts that are not on their cars yet — a run resumed after its first hand-back,
    which the bookings of before (once, at its first end) left out — booked once with the mark «read on from the
    transcript» (migrate.spend_why; agents.Agents.catch_up). Not a schema step: no other command runs it, `migrate`
    does, and a dry run prints by car what it would add. planned: the schema steps above are not on the disk yet (a
    dry run).
    Returns (lines, whether it wrote).
    """
    if not state.path_exists(state.path("agents.json")):  # no run ever: nothing to say
        return [], False
    L = [t("migrate.spend_head")]
    if planned:
        return [*L, t("migrate.spend_planned")], False
    from .agents import Agents
    from .effort import fmt

    out = Agents(state, cfg).catch_up(dry_run=dry_run)
    if not out["cars"]:
        L.append(t("migrate.spend_same", same=out["same"]) if out["same"] else t("migrate.spend_none"))
    else:
        L.append(
            t(
                "migrate.spend_total",
                cars=len(out["cars"]),
                agents=out["agents"],
                mtok=fmt(out["mtok"], cfg),
                same=out["same"],
                skipped=len(out["skipped"]),
            )
        )
        for r in out["cars"]:
            who = ", ".join(
                t("migrate.spend_agent", id=a["id"], n=a["turns"], booked=a["booked_turns"], mtok=fmt(a["mtok"], cfg))
                for a in r["agents"]
            )
            L.append(
                t(
                    "migrate.spend_car",
                    car=r["car"],
                    title=clip_title(r["title"], 50),
                    mtok=fmt(r["mtok"], cfg),
                    agents=who,
                )
            )
    if out["skipped"]:
        L.append(t("migrate.spend_skipped", n=len(out["skipped"])))
        L += [t("migrate.spend_skip", id=x["id"], car=x["car"], why=x["why"]) for x in out["skipped"]]
    return L, not dry_run and bool(out["cars"] or out["same"])
