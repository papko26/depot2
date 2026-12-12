"""SQLite state and file artifacts.

State routes operational records through SQL repositories, and the texts born in the depot (storage.depot_text: a
round's, a reflection's, a character's, a merge resolution, an archive of before) through its texts
(storage/texts.py), by their path in the depot. JSON file helpers are used only for configuration and external API
inputs; Git tracks file artifacts (a raw stream, a resolution that is not a text).
"""

import contextlib
import fcntl
import hashlib
import json
import math
import os
import subprocess
import time

from .i18n import t
from .storage import DATABASE, Repository, SQLiteRepository, depot_text, managed


class WriteCheckError(RuntimeError):
    """A write did not read back as written."""


class LockBusy(RuntimeError):
    pass


# fsync every write. The unit tests turn it off (DEPOT2_FSYNC=0) to stay fast; the read-back
# checks still run.
FSYNC = os.environ.get("DEPOT2_FSYNC", "1") != "0"
# How long a command waits for the state's lock before it fails.
LOCK_WAIT_S = 10.0
# The author and committer of every commit the depot makes in its own git (a command's, migrate's, the backup's
# export), as depot2 has named them from its start: how its own commits are told from a person's
# (migrate.depot_written). Set in the commit's environment (depot_env), which no git setting and no GIT_AUTHOR_* or
# GIT_COMMITTER_* of the caller's overrides.
DEPOT_EMAIL = "depot2@localhost"
DEPOT_IDENT = {
    "GIT_AUTHOR_NAME": "depot2",
    "GIT_AUTHOR_EMAIL": DEPOT_EMAIL,
    "GIT_COMMITTER_NAME": "depot2",
    "GIT_COMMITTER_EMAIL": DEPOT_EMAIL,
}


def _sync(f):
    f.flush()
    if FSYNC:
        os.fsync(f.fileno())


def depot_env():
    """The environment of a commit the depot makes itself: its own name and address (DEPOT_IDENT)."""
    return {**os.environ, **DEPOT_IDENT}


def now_iso():
    t = time.localtime()
    off = time.strftime("%z", t)  # +0200
    return time.strftime("%Y-%m-%dT%H:%M:%S", t) + off[:3] + ":" + off[3:]


def today():
    return time.strftime("%Y-%m-%d")


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_text(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return f.read()


def atomic_write(path, text):
    """Write a text as UTF-8 via a temp file and rename, then read back and compare (atomic_write_bytes)."""
    atomic_write_bytes(path, text.encode("utf-8"))


def atomic_write_bytes(path, data):
    """Bytes written as they are (a text's body: its CRLF, its BOM kept), via a temp file and rename, then read back
    and compared.
    """
    path = os.fsdecode(path)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = "%s.tmp-%d" % (path, os.getpid())  # noqa: UP031
    with open(tmp, "wb") as f:
        f.write(data)
        _sync(f)
    os.replace(tmp, path)
    with open(path, "rb") as f:
        if f.read() != data:
            raise WriteCheckError(t("store.read_back", path=path))


def write_new(path, text):
    """Create a file that must not exist yet (history is never overwritten)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
        _sync(f)
    if read_text(path) != text:
        raise WriteCheckError(t("store.read_back", path=path))


def json_text(obj):
    """A document as its file holds it: keys sorted, indent 2, a newline at the end (the same data, the same bytes)."""
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def write_json(path, obj):
    atomic_write(path, json_text(obj))


def read_json(path, default=None):
    text = read_text(path)
    return default if text is None else json.loads(text)


def dumps_line(rec):
    line = json.dumps(rec, ensure_ascii=False, sort_keys=True)
    if "\n" in line:
        raise ValueError(t("store.jsonl_newline"))
    return line


def read_jsonl(path):
    """The rows of a JSONL file of before (a depot's files before SQLite, an archive); none when it is missing."""
    text = read_text(path)
    return [] if text is None else [json.loads(line) for line in text.splitlines() if line.strip()]


def append_jsonl(path, rec):
    """One row more in a JSONL file of before (only `migrate` writes them, on a depot's files before SQLite)."""
    line = dumps_line(rec) + "\n"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line)
        _sync(f)
    return rec


class State:
    """SQLite unit of work, SQL command audit, and Git commits for file artifacts."""

    def __init__(self, root) -> None:
        self.root = os.path.abspath(os.path.expanduser(root))
        self.touched: set[str] = set()
        self._repository: Repository = SQLiteRepository(self.path(DATABASE))
        self._repository.state_root = self.root  # type: ignore[attr-defined]
        self.database_path = self.path(DATABASE)
        self._storage_signature = None
        self._storage_timeout = LOCK_WAIT_S
        self.cfg = None  # the config the texts' rule reads (texts.max_bytes), once configure_storage has it
        self.by = "depot2"  # what writes a text: the command (cli.main names it)

    def configure_storage(self, cfg):
        from .storage.remote import RemoteRepository

        self.cfg = cfg
        storage = cfg.get("storage") or {}
        backend = storage.get("backend", "auto")
        path = os.environ.get("DEPOT2_DB_PATH") or storage.get("path") or DATABASE
        url = os.environ.get("DEPOT2_DB_URL") or storage.get("url")
        if not isinstance(path, str) or (url is not None and not isinstance(url, str)):
            raise ValueError(t("store.path_url_strings"))
        if backend not in ("auto", "sqlite", "libsql"):
            raise ValueError(t("store.backend"))
        if backend == "libsql" and not url:
            raise ValueError(t("store.libsql_url"))
        if url and not url.startswith(("libsql://", "https://", "http://")):
            raise ValueError(t("store.remote_url"))
        timeout = float(storage.get("timeout_s", LOCK_WAIT_S))
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError(t("store.timeout"))
        self._storage_timeout = timeout
        self.database_path = os.path.abspath(os.path.join(self.root, os.path.expanduser(path)))
        signature = backend, self.database_path, url, storage.get("token_env", "DEPOT2_DB_AUTH_TOKEN"), timeout
        if self._storage_signature == signature:
            return
        self._storage_signature = signature
        if url:
            self._repository = RemoteRepository(url, signature[3], timeout)
        else:
            self._repository = SQLiteRepository(self.database_path, timeout)
        self._repository.state_root = self.root  # type: ignore[attr-defined]

    @property
    def is_sqlite(self):
        return isinstance(self._repository, SQLiteRepository)

    @property
    def repository(self):
        return self._repository

    def depot_key(self, path):
        """The path's place in the depot, as a record's key names it ('tracks.json'; '../…' outside it)."""
        return os.path.relpath(os.path.abspath(os.fspath(path)), self.root).replace(os.sep, "/")

    def storage_key(self, path):
        key = self.depot_key(path)
        return key if managed(key) else None

    def text_key(self, path):
        """(key, kind, owner) of a text born in the depot that the database keeps at its place (the path's key by the
        one rule, storage.texts.key_of, is that place: storage.depot_text), else None.
        """
        from .storage.texts import key_of

        key = key_of(self.root, path)
        found = depot_text(key)
        return (key, *found) if found else None

    @property
    def texts(self):
        """The database's texts (storage/texts.py), with the config's rule (their bodies cached per unit of work)."""
        from .storage.texts import Texts

        return Texts(self._repository, self.cfg)

    def load(self, path, default=None):
        key = self.storage_key(path)
        return self.repository.read(key, default) if key else read_json(path, default)

    def save(self, path, value):
        key = self.storage_key(path)
        if key:
            self.repository.write(key, value)
            self.touch(path)
        else:
            write_json(path, value)

    def events(self, path):
        key = self.storage_key(path)
        if not key:
            raise ValueError(t("store.not_events", path=path))
        return self.repository.records(key)

    def append_event(self, path, record):
        key = self.storage_key(path)
        if not key:
            raise ValueError(t("store.not_events", path=path))
        result = self.repository.append(key, record)
        self.touch(path)
        return result

    def path_exists(self, path):
        text = self.text_key(path)
        if text:
            return self.repository.available() and self.texts.head(text[0]) is not None
        key = self.storage_key(path)
        return self.repository.exists(key) if key else os.path.exists(path)

    def revision(self, path):
        key = self.storage_key(path)
        if not key:
            raise ValueError(t("store.not_record", path=path))
        return self.repository.revision(key)

    def read_text(self, path, default=None):
        text = self.text_key(path)
        if text:  # a text of the database: never its file (none is left once migrate moved them)
            body = self.texts.read(text[0]) if self.repository.available() else None
            return default if body is None else body
        key = self.storage_key(path)
        if not key or not self.is_sqlite:
            return read_text(path, default)
        if not self.repository.exists(key):
            return default
        if key.endswith(".jsonl"):
            return "".join(dumps_line(r) + "\n" for r in self.repository.records(key))
        return json.dumps(self.repository.read(key), ensure_ascii=False, indent=2, sort_keys=True) + "\n"

    def atomic_write(self, path, text):
        found = self.text_key(path)
        if found:  # a new version of the text when its bytes differ (storage/texts.py), never a file
            key, kind, owner = found
            return self.texts.write(key, text, kind, owner, by=self.by)
        key = self.storage_key(path)
        if not key or not self.is_sqlite:
            return atomic_write(path, text)
        if key.endswith(".json"):
            return self.save(path, json.loads(text))
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        with self.transaction():
            old = self.events(path)
            if rows[: len(old)] != old:
                raise ValueError(t("store.append_only"))
            for row in rows[len(old) :]:
                self.append_event(path, row)
        return None

    def record_names(self, directory):
        prefix = os.path.relpath(directory, self.root).replace(os.sep, "/") + "/"
        return [key[len(prefix) :] + ".json" for key in self.repository.keys(prefix) if "/" not in key[len(prefix) :]]

    def transaction(self):
        return self.repository.transaction()

    def snapshot(self):
        return self.repository.snapshot()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    @property
    def ledger_path(self):
        return self.path("ledger.jsonl")

    @property
    def pending_path(self):
        return self.path("pending.jsonl")

    @property
    def decisions_path(self):
        return self.path("decisions.jsonl")

    def char_dir(self, cid):
        return self.path("characters", cid)

    def rounds_dir(self):
        return self.path("rounds")

    def touch(self, path):
        self.touched.add(os.path.abspath(path))

    def exists(self):
        return os.path.isdir(self.root)

    @contextlib.contextmanager
    def lock(self, wait_s=None, on_busy=None, database=True):
        """The state's lock. A command waits up to LOCK_WAIT_S for it (the backup's snapshot holds
        it for about a second), then fails; the merge runner and the backup's snapshot wait longer
        (wait_s). on_busy(path): called once when the first try finds it held, for a line in a log.
        """
        os.makedirs(self.root, exist_ok=True)
        fd = os.open(self.path(".lock"), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            deadline = time.time() + (LOCK_WAIT_S if wait_s is None else wait_s)
            told = on_busy is None
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if not told:
                        told = True
                        on_busy(self.path(".lock"))
                    if time.time() >= deadline:
                        raise LockBusy(  # noqa: B904
                            t(
                                "store.lock_busy",
                                path=self.path(".lock"),
                                s=f"{LOCK_WAIT_S if wait_s is None else wait_s:g}",
                            )
                        )
                    time.sleep(0.2)
            try:
                with self.transaction() if database else contextlib.nullcontext():
                    yield
            except BaseException:
                if self.is_sqlite:
                    self.touched.clear()
                raise
        finally:
            os.close(fd)

    def is_git(self):
        return os.path.isdir(self.path(".git"))

    def git(self, *args, check=True, env=None):
        return subprocess.run(
            ["git", "-C", self.root, *list(args)], check=check, capture_output=True, text=True, env=env
        )

    def init_git(self):
        os.makedirs(self.root, exist_ok=True)
        if not self.is_git():
            self.git("init", "-q")
        gi = self.path(".gitignore")
        if not os.path.exists(gi):
            atomic_write(gi, ".lock\n*.tmp-*\n")
        if self.is_sqlite:
            text = read_text(gi, "")
            db_relative = os.path.relpath(self.database_path, self.root)
            patterns = [".sqlite-import-*"]
            if not db_relative.startswith(".." + os.sep):
                patterns += [db_relative, db_relative + "-*"]
            for pattern in patterns:
                if pattern not in text.splitlines():
                    text += ("" if not text or text.endswith("\n") else "\n") + pattern + "\n"
            atomic_write(gi, text)
        self.touch(gi)

    def commit(self, message):
        """git add exactly the touched paths (never -A) and commit: a touched path that is gone is staged as removed
        when git has it (an archived file of before). Returns the commit id or None.
        """
        if self.touched:
            self.repository.audit(now_iso(), message)
        self.repository.checkpoint()
        self.touched = {p for p in self.touched if not self.storage_key(p)}
        if not self.is_git() or not self.touched:
            return None
        rel = sorted(os.path.relpath(p, self.root) for p in self.touched if os.path.exists(p))
        gone = sorted(os.path.relpath(p, self.root) for p in self.touched if not os.path.exists(p))
        if gone:
            rel = sorted(rel + [g for g in self.git("ls-files", "--", *gone).stdout.splitlines() if g])
        if not rel:
            return None
        self.git("add", "--", *rel)
        staged = self.git("diff", "--cached", "--name-only").stdout.strip()
        if not staged:
            self.touched.clear()
            return None
        self.git("commit", "-q", "-m", message, env=depot_env())
        left = self.git("status", "--porcelain", "--", *rel).stdout.strip()
        if left:
            raise WriteCheckError(t("store.commit_left", left=left))
        self.touched.clear()
        return self.git("rev-parse", "HEAD").stdout.strip()


class FileState(State):
    """A depot's state as the files of before SQLite: JSON documents and JSONL histories in its directory. Only
    `migrate` (migrate.py) uses it: it brings such files to today's form, then moves them into the database.
    """

    @property
    def is_sqlite(self):
        return False

    def load(self, path, default=None):
        return read_json(path, default)

    def save(self, path, value):
        write_json(path, value)
        self.touch(path)

    def events(self, path):
        return read_jsonl(path)

    def append_event(self, path, record):
        append_jsonl(path, record)
        self.touch(path)
        return record

    def path_exists(self, path):
        return os.path.exists(path)

    def revision(self, path):
        return (os.stat(path).st_mtime_ns, os.stat(path).st_size) if os.path.exists(path) else None

    def read_text(self, path, default=None):
        return read_text(path, default)

    def atomic_write(self, path, text):
        return atomic_write(path, text)

    def record_names(self, directory):
        if not os.path.isdir(directory):
            return []
        return sorted(n for n in os.listdir(directory) if n.endswith(".json"))

    def transaction(self):
        return contextlib.nullcontext()

    def snapshot(self):
        return contextlib.nullcontext()

    def commit(self, message):
        """git add exactly the touched paths (gone ones as removed) and commit; no database here."""
        if not self.is_git() or not self.touched:
            self.touched.clear()
            return None
        rel = sorted(os.path.relpath(p, self.root) for p in self.touched if os.path.exists(p))
        gone = sorted(os.path.relpath(p, self.root) for p in self.touched if not os.path.exists(p))
        if gone:
            rel = sorted(rel + [g for g in self.git("ls-files", "--", *gone).stdout.splitlines() if g])
        self.touched.clear()
        if not rel:
            return None
        self.git("add", "--", *rel)
        if not self.git("diff", "--cached", "--name-only").stdout.strip():
            return None
        self.git("commit", "-q", "-m", message, env=depot_env())
        return self.git("rev-parse", "HEAD").stdout.strip()
