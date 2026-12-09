"""Transactional SQLite state, with a connection per operation or per thread-local unit of work."""

import contextlib
import os
import sqlite3
import threading
from pathlib import Path

from .rows import DATA_SCHEMA, STREAM_TABLES, canonical, equivalent, read_record, save_record

SCHEMA_VERSION = 2
APPLICATION_ID = 0x44505432  # DPT2
SCHEMA = (
    DATA_SCHEMA
    + """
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
CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='entities', content_rowid='id', tokenize='unicode61');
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

    def connect(self):
        # mode=rw must never create a fresh database during an ordinary read.
        db = sqlite3.connect(
            Path(self.path).absolute().as_uri() + "?mode=rw", uri=True, timeout=self.timeout, isolation_level=None
        )
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            "PRAGMA synchronous=OFF" if os.environ.get("DEPOT2_FSYNC", "1") == "0" else "PRAGMA synchronous=FULL"
        )
        if db.execute("PRAGMA application_id").fetchone()[0] != APPLICATION_ID:
            db.close()
            raise ValueError("Not a depot2 database")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version != SCHEMA_VERSION:
            db.close()
            raise ValueError(f"Unsupported depot2 database schema {version}; expected {SCHEMA_VERSION}")
        return db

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
                raise ValueError("Cannot write during a read snapshot")
            if not current.in_transaction:
                current.execute("BEGIN" if self._local.readonly else "BEGIN IMMEDIATE")
            yield current
            return
        with contextlib.closing(self.connect()) as db:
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
                raise ValueError("Cannot write during a read snapshot")
            yield
            return
        with contextlib.closing(self.connect()) as db:
            self._local.db, self._local.readonly = db, readonly
            if readonly:
                db.execute("BEGIN")
            try:
                yield
                db.commit()
            except BaseException:
                db.rollback()
                raise
            finally:
                self._local.db = None

    def transaction(self):
        return self.unit(False)

    def snapshot(self):
        return self.unit(True)

    def checkpoint(self):
        db = getattr(self._local, "db", None)
        if db is not None and not self._local.readonly:
            db.commit()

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
                raise ValueError(
                    f"the depot's state is still in files ({files[0]} …): run `depot2 migrate` to move it into the "
                    "database; no new database is made beside them"
                )
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.create(self.path)
        self.enable_wal()
        return True

    def read(self, key, default=None):
        if not self.available():
            return default
        with self.connection() as db:
            row = db.execute(
                "SELECT root_id FROM resources WHERE name=? AND mode='object'", (canonical(key),)
            ).fetchone()
            return read_record(db, row[0]) if row is not None else default

    def write(self, key, value):
        from .index import index_document

        key = canonical(key)
        with self.connection(write=True) as db:
            row = db.execute("SELECT root_id FROM resources WHERE name=?", (key,)).fetchone()
            if row is not None and equivalent(read_record(db, row[0]), value):
                return
            db.execute("INSERT OR IGNORE INTO resources(name,mode) VALUES(?,'object')", (key,))
            rid = save_record(db, key, "collection_heads", "$", value)
            db.execute("UPDATE resources SET root_id=?,revision=revision+1 WHERE name=?", (rid, key))
            index_document(db, key, value)

    def records(self, key):
        if not self.available():
            return []
        with self.connection() as db:
            return [
                read_record(db, row[0])
                for row in db.execute(
                    "SELECT record_id FROM history_events WHERE resource=? ORDER BY seq", (canonical(key),)
                ).fetchall()
            ]

    def append(self, key, record):
        from .index import index_stream

        key = canonical(key)
        with self.connection(write=True) as db:
            self._append(db, key, record)
            index_stream(db, key)
        return record

    def _append(self, db, key, record):
        db.execute("INSERT OR IGNORE INTO resources(name,mode) VALUES(?,'events')", (key,))
        seq = db.execute("SELECT coalesce(max(seq),0)+1 FROM history_events").fetchone()[0]
        table = STREAM_TABLES.get(
            key,
            "portrait_versions"
            if key.endswith("/portraits")
            else "character_thoughts"
            if key.endswith("/thoughts")
            else "history_records",
        )
        rid = save_record(db, key, table, str(seq), record, position=seq)
        db.execute("INSERT INTO history_events(seq,resource,record_id) VALUES(?,?,?)", (seq, key, rid))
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
                raise ValueError("files go only into an empty database")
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
                    index_document(db, key, value)
            for key in streams:
                index_stream(db, key)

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
        with self.connection() as db:
            result = [r[0] for r in db.execute("PRAGMA integrity_check").fetchall()]
            if result != ["ok"] or db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError(f"Database integrity check failed: {result}")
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
