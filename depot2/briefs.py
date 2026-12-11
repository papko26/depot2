"""A brief is a text of the database (storage/texts.py, kind `brief`): the one place the gates, the locomotive, the web
view and the agents' hand-over read it from. The depot's records keep its path (`brief`), which is also the text's key.

One rule imports: a file of the project enters the database when the depot meets it, and enters again, as a new
version, when it meets it changed. It meets it in the command that names it (`--brief PATH`, `texts put`), in the one
that hands it on (`agents start`, `next`, `role`, `hand`), in `texts sync`, and once in `migrate`. A reading never opens
the file: a brief whose path has no text yet is a gate's «brief not imported: <command>», not a silent pass.
"""

import contextlib
import os
import stat

from . import i18n
from .config import DEFAULTS
from .i18n import t
from .storage.texts import NotText, Texts, key_of

KIND = "brief"
# The tables of records that name a brief by path (storage/rows.py): the cars of the tracks, the stack's objects.
RECORD_TABLES = ("cars", "stack_objects")


def texts(state, cfg=None):
    """The texts of the state's database; None for a state with none (the files of a migration's work folder)."""
    return Texts(state.repository, cfg) if state.is_sqlite and state.repository.available() else None


def read(state, path):
    """The brief's current body from the database, or None: no path, no database, or the file never imported."""
    tx = texts(state) if path else None
    return tx.read(key_of(path)) if tx is not None else None


def read_many(state, paths):
    """{path: body} of the paths that have a text, one query a few hundred at a time (a board's briefs): the bodies
    wait in the unit of work's cache, so the gates' own reads of them cost nothing more.
    """
    tx = texts(state)
    if tx is None:
        return {}
    keys = {p: key_of(p) for p in dict.fromkeys(paths) if p}
    found = tx.read_many(keys.values())
    return {p: found[k] for p, k in keys.items() if k in found}


def head(state, path):
    """The brief's head (version, when, by whom, source...), or None when it is not imported."""
    tx = texts(state) if path else None
    return tx.head(key_of(path)) if tx is not None else None


def import_command(path):
    """The command that imports (or re-imports) the brief at `path`, as it is typed here."""
    return i18n.command("texts put %s --kind %s" % (key_of(path), KIND))  # noqa: UP031


def show_command(path):
    """The command a run types to read a brief or a rule from the database."""
    return i18n.command("texts show " + key_of(path))


def not_imported(path):
    """A gate's words for a brief that is named but has no text."""
    return t("gates.brief_not_imported", path=path, cmd=import_command(path))


def meet(state, cfg, path, by, why=None):
    """The depot meets a brief's file: it enters the database, or enters again when its bytes differ → (the line that
    names the version, or None), None too when there is no such file (the record keeps the path: the gate says it is
    not imported) or no database. A file that is no text (binary, over texts.max_bytes) is refused: ValueError.
    """
    tx = texts(state, cfg)
    if tx is None or not path:
        return None
    try:
        r = tx.import_file(path, KIND, by=by, why=why)
    except FileNotFoundError:
        return t("briefs.no_file", path=path)
    except NotText as e:
        raise ValueError(str(e)) from None
    return t("briefs.imported" if r["changed"] else "briefs.same", path=key_of(path), version=r["version"])


def version_of(state, cfg, path, by, why=None):
    """The version of the brief the depot hands on: it meets the file first (a changed file is a new version), then
    names what the database holds; None when it holds none (no such file, or one that is no text).
    """
    with contextlib.suppress(ValueError):
        meet(state, cfg, path, by, why)
    h = head(state, path)
    return h["version"] if h else None


def owners(state, key):
    """The cars and stack objects that name the brief `key` as their own: their refs (`tr-0001:3`, `st-0004`)."""
    out = []
    if not state.is_sqlite or not state.repository.available():
        return out
    with state.repository.connection() as db:
        for ref in db.execute(
            "SELECT t.id || ':' || c.n FROM cars c JOIN tracks t ON t.record_id=c.track_record_id WHERE c.brief=? "
            "UNION SELECT id FROM stack_objects WHERE brief=? ORDER BY 1",
            (key, key),
        ).fetchall():
            out.append(ref[0])
    return out


def unimported(state):
    """The brief paths the records name that have no text and whose file exists: what `migrate` has yet to import
    (one query, a disk look only at a path with no text: none once they are in). A path whose file is gone has
    nothing to import: the gate says so.
    """
    if not state.is_sqlite or not state.repository.available():
        return []
    with state.repository.connection() as db:
        if not state.repository.keeps_texts():
            return []
        rows = db.execute(
            "SELECT b.brief FROM (SELECT brief FROM cars UNION SELECT brief FROM stack_objects) b "
            "WHERE b.brief IS NOT NULL AND b.brief<>'' AND NOT EXISTS (SELECT 1 FROM texts x WHERE x.key=b.brief) "
            "ORDER BY 1"
        ).fetchall()
    return [r[0] for r in rows if _importable(r[0])]


def _importable(path):
    """The path is a regular file within texts.max_bytes (stat only): one that is not stays a file, and the migration
    must not wait for what the database refuses.
    """
    try:
        st = os.stat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_size <= DEFAULTS["texts"]["max_bytes"]


def named(state):
    """Every brief path the records name, sorted (for `texts sync`: their sources, read again when changed)."""
    if not state.is_sqlite or not state.repository.available():
        return []
    with state.repository.connection() as db:
        return [
            r[0]
            for r in db.execute(
                "SELECT brief FROM (SELECT brief FROM cars UNION SELECT brief FROM stack_objects) "
                "WHERE brief IS NOT NULL AND brief<>'' ORDER BY 1"
            ).fetchall()
        ]
