"""Transactional SQLite state, with a connection per operation or per thread-local unit of work."""

import contextlib
import json
import marshal
import os
import sqlite3
import threading
from urllib.parse import quote_from_bytes

from ..i18n import t
from .rows import DATA_SCHEMA, STREAM_TABLES, RowTree, canonical, equivalent, read_stream, save_record, snapshot_text
from .texts import CHUNK_BASE, mark_step

SCHEMA_VERSION = 5
# Read only, for `depot2 migrate`, which moves them to today's: 2, before the JSON snapshots beside the rows; 3, before
# the texts (storage/texts.py) and the one search index over the records and the texts' chunks; 4, before each body
# was kept once by its bytes (a version kept its own body).
READABLE = (2, 3, 4, SCHEMA_VERSION)
APPLICATION_ID = 0x44505432  # DPT2


def _uri(path, mode):
    """The database's file: URI, as pathlib's as_uri() makes it (pathlib itself costs every command its import)."""
    return "file://" + quote_from_bytes(os.fsencode(os.path.join(os.getcwd(), path))) + "?mode=" + mode


# The texts (storage/texts.py): a head per text (`texts`: what it is, its current version, no body), its versions
# (`text_versions`, append-only), each body once by its bytes' sha256 (`text_bodies`, append-only: a copy of a text at
# another path is a head of its own over the same body), and each body some head shows now cut into chunks for the
# search (`text_chunks`, derived: UTF-8 byte offsets into that body, sliced as a blob — a character offset would scan
# the body from its start for each chunk — rebuilt by `search --rebuild`). Their ids lie at and above 2^40, as they are
# (never an expression over another id), so the one search index (`search_fts`) reads its rows through the view
# `search_rows` by a key lookup: the records' entities below, the chunks above. A chunk's ref is the owner and the name
# of every head that shows its body (texts_sha256 finds them, in their order): a copy is found by its owner and name,
# and a write that changes a body's heads takes its chunks out before and puts them back after (storage/texts.py write).
SCHEMA = (
    DATA_SCHEMA
    + f"""
CREATE TABLE entities (
    id INTEGER PRIMARY KEY, ref TEXT NOT NULL,
    source TEXT NOT NULL, kind TEXT NOT NULL, stage TEXT,
    title TEXT NOT NULL, body TEXT NOT NULL, content_hash TEXT NOT NULL,
    UNIQUE(ref, kind)
);
CREATE INDEX entities_source ON entities(source);
CREATE INDEX entities_filter ON entities(kind, stage);
CREATE TABLE links (
    owner INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    relation TEXT NOT NULL, target_ref TEXT NOT NULL,
    PRIMARY KEY(owner, relation, target_ref)
);
CREATE TABLE texts (
    id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, owner TEXT, source TEXT,
    version INTEGER NOT NULL CHECK(version >= 1), sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, lines INTEGER NOT NULL,
    title TEXT NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL, gone TEXT, mtime INTEGER
);
CREATE INDEX texts_owner ON texts(owner, kind);
CREATE INDEX texts_kind ON texts(kind);
CREATE INDEX texts_sha256 ON texts(sha256);
CREATE TABLE text_bodies (
    id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, body TEXT NOT NULL
);
CREATE TRIGGER text_bodies_no_update BEFORE UPDATE ON text_bodies
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TRIGGER text_bodies_no_delete BEFORE DELETE ON text_bodies
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TABLE text_versions (
    text_id INTEGER NOT NULL REFERENCES texts(id), version INTEGER NOT NULL,
    sha256 TEXT NOT NULL REFERENCES text_bodies(sha256), bytes INTEGER NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL,
    why TEXT,
    PRIMARY KEY(text_id, version)
);
CREATE TRIGGER text_versions_no_update BEFORE UPDATE ON text_versions
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TRIGGER text_versions_no_delete BEFORE DELETE ON text_versions
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TABLE text_chunks (
    id INTEGER PRIMARY KEY CHECK(id >= {CHUNK_BASE}),
    body_id INTEGER NOT NULL REFERENCES text_bodies(id), n INTEGER NOT NULL,
    start INTEGER NOT NULL, length INTEGER NOT NULL, title TEXT NOT NULL,
    UNIQUE(body_id, n)
);
CREATE VIEW search_rows AS
    SELECT id AS rid, ref, title, body FROM entities
    UNION ALL
    SELECT c.id, (SELECT group_concat(coalesce(t.owner || ' ', '') || substr(t.key,
            length(rtrim(t.key, replace(t.key, '/', ''))) + 1), ' ') FROM texts t WHERE t.sha256 = b.sha256),
        c.title, CAST(substr(CAST(b.body AS BLOB), c.start + 1, c.length) AS TEXT)
    FROM text_chunks c JOIN text_bodies b ON b.id = c.body_id;
CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='search_rows', content_rowid='rid', tokenize='unicode61');
CREATE TRIGGER entities_insert AFTER INSERT ON entities BEGIN
    INSERT INTO search_fts(rowid,ref,title,body) VALUES(new.id,new.ref,new.title,new.body);
END;
CREATE TRIGGER entities_delete AFTER DELETE ON entities BEGIN
    INSERT INTO search_fts(search_fts,rowid,ref,title,body) VALUES('delete',old.id,old.ref,old.title,old.body);
END;
CREATE TRIGGER entities_update AFTER UPDATE ON entities BEGIN
    INSERT INTO search_fts(search_fts,rowid,ref,title,body) VALUES('delete',old.id,old.ref,old.title,old.body);
    INSERT INTO search_fts(rowid,ref,title,body) VALUES(new.id,new.ref,new.title,new.body);
END;
CREATE TABLE embeddings (
    entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    model TEXT NOT NULL, dimensions INTEGER NOT NULL CHECK(dimensions > 0), content_hash TEXT NOT NULL,
    vector BLOB NOT NULL CHECK(length(vector) = dimensions * 4),
    PRIMARY KEY(entity_id, model, dimensions)
);
CREATE TABLE embedding_errors (
    entity_id INTEGER NOT NULL REFERENCES entities(id) ON DELETE CASCADE,
    model TEXT NOT NULL, content_hash TEXT NOT NULL, error TEXT NOT NULL,
    PRIMARY KEY(entity_id, model)
);
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""
)


class SQLiteRepository:
    def __init__(self, path, timeout=10.0) -> None:
        self.path = os.fspath(path)
        self.timeout = timeout
        self._local = threading.local()

    def connect(self, write=False):
        # mode=rw must never create a fresh database during an ordinary read.
        db = sqlite3.connect(_uri(self.path, "rw"), uri=True, timeout=self.timeout, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            "PRAGMA synchronous=OFF" if os.environ.get("DEPOT2_FSYNC", "1") == "0" else "PRAGMA synchronous=FULL"
        )
        if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
            db.close()
            raise ValueError(t("storage.not_a_database"))
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in READABLE:
            db.close()
            raise ValueError(t("storage.unsupported_schema", version=version, want=SCHEMA_VERSION))
        if write and version != SCHEMA_VERSION:
            db.close()
            raise ValueError(t("storage.older_schema", version=version, want=SCHEMA_VERSION))
        self._local.schema = version
        return db

    def stored_schema(self):
        """The database file's storage schema (PRAGMA user_version), None without one; nothing is checked or written."""
        if not self.available():
            return None
        with contextlib.closing(sqlite3.connect(_uri(self.path, "ro"), uri=True)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]

    def _snapshots(self):
        """The open database keeps JSON snapshots and event bodies (storage schema 3 on)."""
        return getattr(self._local, "schema", SCHEMA_VERSION) >= 3

    def keeps_texts(self):
        """The open database keeps texts (storage schema 4 on); asked inside a connection."""
        return getattr(self._local, "schema", SCHEMA_VERSION) >= 4

    def keeps_bodies(self):
        """The open database keeps each text's body once, apart from its versions (storage schema 5 on); asked inside
        a connection (the export of a schema-4 database reads a version's own body).
        """
        return getattr(self._local, "schema", SCHEMA_VERSION) >= 5

    def unit_cache(self):
        """The unit of work's cache (a dict while a command or a web request runs, else None): the texts keep their
        bodies there (storage/texts.py), the documents their copies (_cached).
        """
        return getattr(self._local, "cache", None)

    @classmethod
    def create(cls, path):
        # Exclusive creation protects existing depots and backup files.
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with contextlib.closing(sqlite3.connect(path, isolation_level=None)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + SCHEMA
                    + f"\nPRAGMA application_id={APPLICATION_ID};\nPRAGMA user_version={SCHEMA_VERSION};\nCOMMIT;"
                )
        except BaseException:
            os.unlink(path)
            raise
        return cls(path)

    @contextlib.contextmanager
    def connection(self, write=False):
        if write:
            self.ensure()
        current = getattr(self._local, "db", None)
        if current is not None:
            if write and self._local.readonly:
                raise ValueError(t("storage.read_snapshot"))
            if not current.in_transaction:
                current.execute("BEGIN" if self._local.readonly else "BEGIN IMMEDIATE")
            yield current
            return
        with contextlib.closing(self.connect(write)) as db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                if write:
                    db.commit()
            except BaseException:
                db.rollback()
                raise

    @contextlib.contextmanager
    def unit(self, readonly):
        if not readonly:
            self.ensure()
        elif not self.available():
            yield
            return
        if getattr(self._local, "db", None) is not None:
            if not readonly and self._local.readonly:
                raise ValueError(t("storage.read_snapshot"))
            yield
            return
        with contextlib.closing(self.connect(not readonly)) as db:
            self._local.db, self._local.readonly, self._local.cache = db, readonly, {}
            if readonly:
                db.execute("BEGIN")
            try:
                yield
                db.commit()
            except BaseException:
                db.rollback()
                raise
            finally:
                self._local.db = self._local.cache = None

    def transaction(self):
        return self.unit(False)

    def snapshot(self):
        return self.unit(True)

    def checkpoint(self):
        db = getattr(self._local, "db", None)
        if db is not None and not self._local.readonly:
            db.commit()
            self._local.cache = {}  # past the commit other writers may come in: read anew

    def _cached(self, key, token, load):
        """A resource's value read once per unit of work (a command, a web request): later reads in the same unit
        get their own copy of it while its token holds (a document's snapshot id, which any change to its rows drops;
        else the resource's revision). The cache keeps a serialized copy, so a caller that changes the value it got
        cannot change what the next reader gets; it lives as long as the unit's transaction, which no other writer
        can change under it (a checkpoint's commit, or a rollback, ends it).
        """
        cache = getattr(self._local, "cache", None)
        if cache is None:
            return load()
        hit = cache.get(key)
        if hit is not None and hit[0] == token:
            return marshal.loads(hit[1])
        value = load()
        cache[key] = (token, marshal.dumps(value))
        return value

    @contextlib.contextmanager
    def _reading(self):
        """A connection inside one read transaction: a value's queries all see the same database, also outside a
        unit of work (where each statement would otherwise see whatever was committed by then).
        """
        with self.connection() as db:
            if db.in_transaction:
                yield db
                return
            db.execute("BEGIN")
            try:
                yield db
            finally:
                db.rollback()

    def _document(self, db, key):
        """(the cache's token, a loader of the value) of a document: its JSON snapshot while the rows are as it was
        written with them, else its rows. None: no such document.
        """
        if self._snapshots():
            row = db.execute(
                "SELECT r.revision,r.root_id,s.id FROM resources r "
                "LEFT JOIN snapshots s ON s.resource=r.name AND s.body IS NOT NULL WHERE r.name=? AND r.mode='object'",
                (key,),
            ).fetchone()
        else:
            row = db.execute(
                "SELECT revision,root_id,NULL FROM resources WHERE name=? AND mode='object'", (key,)
            ).fetchone()
        if row is None:
            return None
        if row[2] is None:
            return ("rows", row[0]), lambda: RowTree(db, key).record(row[1])
        return ("snapshot", row[2]), lambda: json.loads(
            db.execute("SELECT body FROM snapshots WHERE id=?", (row[2],)).fetchone()[0]
        )

    def _forget(self, key):
        cache = getattr(self._local, "cache", None)
        if cache is not None:
            cache.pop(key, None)

    def available(self):
        return os.path.isfile(self.path)

    def ensure(self):
        if not self.available():
            self.initialize()

    def initialize(self):
        if self.available():
            self.check()
            return False
        root = getattr(self, "state_root", None)
        if root:
            from .repository import DOCUMENTS, STREAMS

            files = sorted(n for n in DOCUMENTS | STREAMS if os.path.isfile(os.path.join(root, n)))
            if files:
                raise ValueError(t("storage.still_in_files", file=files[0]))
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.create(self.path)
        self.enable_wal()
        with self.connection(write=True) as db:  # born at today's storage schema: no brief of before to import
            mark_step(db)
        return True

    def read(self, key, default=None):
        if not self.available():
            return default
        key = canonical(key)
        with self._reading() as db:
            found = self._document(db, key)
            return default if found is None else self._cached(key, *found)

    def write(self, key, value):
        from .index import index_document

        key = canonical(key)
        with self.connection(write=True) as db:
            old = None
            if db.execute("SELECT mode FROM resources WHERE name=?", (key,)).fetchone() is not None:
                # What the rows hold now: this unit's copy while its token holds, else the snapshot, else the rows;
                # compared and diffed in memory, the tree is not read again record by record.
                found = self._document(db, key)
                if found is None:
                    raise ValueError(t("storage.missing_record"))
                old = self._cached(key, *found)
                if equivalent(old, value):
                    return
            self._forget(key)
            db.execute("INSERT OR IGNORE INTO resources(name,mode) VALUES(?,'object')", (key,))
            rid = save_record(db, key, "collection_heads", "$", value, old=old)
            db.execute("UPDATE resources SET root_id=?,revision=revision+1 WHERE name=?", (rid, key))
            db.execute("INSERT OR REPLACE INTO snapshots(resource,body) VALUES(?,?)", (key, snapshot_text(value)))
            index_document(db, key, value)

    def records(self, key):
        if not self.available():
            return []
        key = canonical(key)
        with self._reading() as db:
            if self._snapshots():
                row = db.execute(
                    "SELECT r.revision,s.id FROM resources r LEFT JOIN snapshots s ON s.resource=r.name WHERE r.name=?",
                    (key,),
                ).fetchone()
            else:
                row = db.execute("SELECT revision,NULL FROM resources WHERE name=?", (key,)).fetchone()
            if row is None:
                return []
            # The events' bodies while its snapshot row says they are its rows, else the rows.
            return self._cached(key, ("events", *row), lambda: read_stream(db, key, row[1] is not None))

    def rows(self, key):
        """A resource's value read from its rows alone (not its snapshot or bodies): what a check compares with."""
        key = canonical(key)
        with self._reading() as db:
            row = db.execute("SELECT mode,root_id FROM resources WHERE name=?", (key,)).fetchone()
            if row is None:
                return None
            return read_stream(db, key, bodies=False) if row[0] == "events" else RowTree(db, key).record(row[1])

    def append(self, key, record):
        from .index import index_stream

        key = canonical(key)
        with self.connection(write=True) as db:
            self._forget(key)
            # The events' bodies stay its rows by this append only if they were before (none tampered with).
            valid = db.execute(
                "SELECT EXISTS(SELECT 1 FROM snapshots WHERE resource=?) "
                "OR NOT EXISTS(SELECT 1 FROM history_events WHERE resource=?)",
                (key, key),
            ).fetchone()[0]
            self._append(db, key, record)
            if valid:
                db.execute("INSERT OR REPLACE INTO snapshots(resource,body) VALUES(?,NULL)", (key,))
            index_stream(db, key, bodies=bool(valid))
        return record

    def _append(self, db, key, record):
        db.execute("INSERT OR IGNORE INTO resources(name,mode) VALUES(?,'events')", (key,))
        seq = db.execute("SELECT coalesce(max(seq),0)+1 FROM history_events").fetchone()[0]
        table = STREAM_TABLES.get(
            key,
            "portrait_versions"
            if key.endswith("/portraits")
            else "character_thoughts"  # history only: old thoughts; written only when an old depot is imported
            if key.endswith("/thoughts")
            else "history_records",
        )
        rid = save_record(db, key, table, str(seq), record, position=seq)
        db.execute(
            "INSERT INTO history_events(seq,resource,record_id,body) VALUES(?,?,?,?)",
            (seq, key, rid, snapshot_text(record)),
        )
        db.execute(
            "WITH RECURSIVE tree(id) AS (SELECT ? UNION ALL SELECT r.id FROM records r JOIN tree t ON r.parent_id=t.id) "
            "UPDATE records SET immutable=1 WHERE id IN (SELECT id FROM tree)",
            (rid,),
        )
        db.execute("UPDATE resources SET revision=revision+1 WHERE name=?", (key,))

    def load_files(self, items):
        """A depot's files of before, into this new database in one transaction: items are (key, value) for a JSON
        document and (key, [rows]) for a JSONL history, each kept as it is (no row changed, the order kept); the search
        index is built once per resource at the end, not per row.
        """
        from .index import index_document, index_stream

        with self.connection(write=True) as db:
            if db.execute("SELECT count(*) FROM resources").fetchone()[0]:
                raise ValueError(t("storage.files_into_empty"))
            streams = []
            for key, value in items:
                key = canonical(key)
                if isinstance(value, list):
                    db.execute("INSERT OR IGNORE INTO resources(name,mode) VALUES(?,'events')", (key,))
                    for record in value:
                        self._append(db, key, record)
                    streams.append(key)
                else:
                    db.execute("INSERT INTO resources(name,mode) VALUES(?,'object')", (key,))
                    rid = save_record(db, key, "collection_heads", "$", value)
                    db.execute("UPDATE resources SET root_id=?,revision=revision+1 WHERE name=?", (rid, key))
                    db.execute("INSERT INTO snapshots(resource,body) VALUES(?,?)", (key, snapshot_text(value)))
                    index_document(db, key, value)
            for key in streams:
                db.execute("INSERT INTO snapshots(resource,body) VALUES(?,NULL)", (key,))
                index_stream(db, key, bodies=True)

    def exists(self, key):
        if not self.available():
            return False
        with self.connection() as db:
            return db.execute("SELECT 1 FROM resources WHERE name=?", (canonical(key),)).fetchone() is not None

    def revision(self, key):
        if not self.available():
            return None
        with self.connection() as db:
            row = db.execute("SELECT revision FROM resources WHERE name=?", (canonical(key),)).fetchone()
            return row[0] if row is not None else None

    def keys(self, prefix=""):
        if not self.available():
            return []
        with self.connection() as db:
            return [
                r[0]
                for r in db.execute(
                    "SELECT name FROM resources WHERE substr(name,1,?)=? ORDER BY name", (len(prefix), prefix)
                ).fetchall()
            ]

    def audit(self, at, message):
        with self.connection(write=True) as db:
            db.execute("INSERT INTO command_log(at,message) VALUES(?,?)", (at, message))

    def check(self):
        with self._reading() as db:
            result = [r[0] for r in db.execute("PRAGMA integrity_check").fetchall()]
            if result != ["ok"] or db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError(t("storage.integrity", result=result))
            if self._snapshots():
                # Each snapshot and event body read in place of its rows says what they say (the rows are the state).
                for name, mode, root, body in db.execute(
                    "SELECT r.name,r.mode,r.root_id,s.body FROM resources r JOIN snapshots s ON s.resource=r.name "
                    "ORDER BY r.name"
                ).fetchall():
                    if mode == "events":
                        same = equivalent(read_stream(db, name), read_stream(db, name, bodies=False))
                    else:
                        same = body is None or equivalent(json.loads(body), RowTree(db, name).record(root))
                    if not same:
                        raise ValueError(t("storage.integrity_snapshot", name=name))
            if self.keeps_texts():
                from .texts import check_texts

                check_texts(db)
        return "ok"

    def backup(self, target):
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        try:
            with contextlib.closing(self.connect()) as source, contextlib.closing(sqlite3.connect(target)) as dest:
                source.backup(dest)
            SQLiteRepository(target).check()
        except BaseException:
            os.unlink(target)
            raise

    def enable_wal(self):
        with contextlib.closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
