"""Optional direct libSQL connections, without a local replica or file sharing."""

import contextlib
import importlib
import os
import sqlite3

from ..i18n import t
from .rows import DOMAIN_TABLES
from .sqlite import APPLICATION_ID, SCHEMA, SCHEMA_VERSION, SQLiteRepository
from .texts import CHUNK_BASE


def statements(script):
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            yield statement
            statement = ""
    if statement.strip():
        raise ValueError(t("storage.incomplete_statement"))


class RemoteRepository(SQLiteRepository):
    """libSQL implements SQLite's SQL dialect and DB-API transaction semantics."""

    def __init__(self, url, token_env="DEPOT2_DB_AUTH_TOKEN", timeout=10.0) -> None:
        super().__init__(url, timeout)
        self.token_env = token_env
        self._initialized = False

    def raw_connect(self):
        try:
            libsql = importlib.import_module("libsql")
        except ImportError:
            raise ValueError(t("storage.remote_dependency")) from None
        return libsql.connect(
            self.path, auth_token=os.environ.get(self.token_env, ""), timeout=self.timeout, isolation_level=None
        )

    def connect(self, write=False):
        db = self.raw_connect()
        try:
            db.execute("PRAGMA foreign_keys=ON")
            identity = db.execute("SELECT value FROM metadata WHERE key='application_id'").fetchone()
            if identity is None or identity[0] != str(APPLICATION_ID):
                raise ValueError(t("storage.remote_not_initialized"))
            version = db.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()
            if version is None or version[0] != str(SCHEMA_VERSION):
                raise ValueError(t("storage.remote_schema"))
        except BaseException:
            db.close()
            raise
        self._local.schema = SCHEMA_VERSION
        return db

    def stored_schema(self):
        return SCHEMA_VERSION  # connect() refuses any other: a remote database has no migrate path

    def available(self):
        return True

    def ensure(self):
        if not self._initialized:
            self.initialize()

    def initialize(self):
        with contextlib.closing(self.raw_connect()) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='metadata'").fetchone():
                self.check()
                self._initialized = True
                return False
            db.execute("BEGIN IMMEDIATE")
            try:
                if db.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone():
                    raise ValueError(t("storage.remote_not_empty"))
                for sql in statements(SCHEMA):
                    db.execute(sql)
                db.execute("INSERT INTO metadata(key,value) VALUES('application_id',?)", (str(APPLICATION_ID),))
                db.execute("INSERT INTO metadata(key,value) VALUES('schema_version',?)", (str(SCHEMA_VERSION),))
                db.commit()
            except BaseException:
                db.rollback()
                raise
        self._initialized = True
        return True

    def enable_wal(self):
        # Journal mode and server files are managed by the libSQL server.
        pass

    def backup(self, target):
        """A portable local SQLite snapshot from one remote read transaction."""
        self.ensure()
        destination = SQLiteRepository.create(target)
        try:
            with self.snapshot(), self.connection() as source, destination.connection(write=True) as db:
                tables = (
                    "resources",
                    "records",
                    *DOMAIN_TABLES,
                    "record_fields",
                    "attributes",
                    "dependencies",
                    "record_notes",
                    "train_cars",
                    "history_events",
                    "command_log",
                    "entities",
                    "links",
                    "embeddings",
                    "embedding_errors",
                    "metadata",
                    "snapshots",
                    "texts",
                    "text_versions",
                    "text_chunks",
                )
                for table in tables:
                    for row in source.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall():
                        placeholders = ",".join("?" for _ in row)
                        db.execute(f"INSERT INTO {table} VALUES({placeholders})", tuple(row))
                # The entities came into the index by their triggers; the texts' chunks go in once, all together.
                db.execute(
                    "INSERT INTO search_fts(rowid,ref,title,body) SELECT rid,ref,title,body FROM search_rows "
                    "WHERE rid >= ?",
                    (CHUNK_BASE,),
                )
            destination.check()
        except BaseException:
            os.unlink(target)
            raise
