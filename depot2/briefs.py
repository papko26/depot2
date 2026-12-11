"""A brief is a text of the database (storage/texts.py, kind `brief`): the one place the gates, the locomotive, the web
view and the agents' hand-over read it from. The depot's records keep its path (`brief`), which is also the text's key.

One rule imports: a file of the project enters the database when the depot meets it, and enters again, as a new
version, when it meets it changed. It meets it in the command that names it (`--brief PATH`, `texts put`), in the one
that hands it on (`agents start`, `next`, `role`, `hand`), in `texts sync`, and once in `migrate`. A reading never opens
the file: a brief whose path has no text yet is a gate's «brief not imported: <command>», not a silent pass.
"""

import os

from . import i18n
from .i18n import t
from .storage.texts import REFUSED, STEP_TEXTS, Texts, key_of

KIND = "brief"


def texts(state, cfg=None):
    """The texts of the state's database; None for a state with none (the files of a migration's work folder)."""
    return Texts(state.repository, cfg) if state.is_sqlite and state.repository.available() else None


def read(state, path):
    """The brief's current body from the database, or None: no path, no database, or the file never imported."""
    tx = texts(state) if path else None
    return tx.read(key_of(path)) if tx is not None else None


def head(state, path):
    """The brief's head (version, when, by whom, source...), or None when it is not imported."""
    tx = texts(state) if path else None
    return tx.head(key_of(path)) if tx is not None else None


def import_command(path):
    """The command that imports (or re-imports) the brief at `path`, as it is typed here."""
    return i18n.command("texts put %s --kind %s" % (key_of(path), KIND))  # noqa: UP031


def show_command(target, version=None):
    """The command a run types to read a text from the database: `target` is a car's or an object's ref (its brief) or
    a path (a rule); `version` pins the version named to the run.
    """
    return i18n.command("texts show %s%s" % (target, " --version %s" % version if version else ""))  # noqa: UP031


def not_imported(path):
    """A gate's words for a brief that is named but has no text: no such file (looked at only now, when there is no
    text), or a file the depot has not met yet, with the command that imports it.
    """
    if not os.path.isfile(os.path.expanduser(path)):
        return t("gates.brief_not_found", path=path)
    return t("gates.brief_not_imported", path=path, cmd=import_command(path))


def note(state, cfg, path, by, lines):
    """meet(), its line (the version) appended to the command's `lines`. A file that is no text is refused as a new
    brief; one the database already holds keeps its last version, and the line says the file stopped being a text.
    """
    try:
        line = meet(state, cfg, path, by)
    except ValueError as e:
        if head(state, path) is None:
            raise
        line = t("briefs.refused", path=key_of(path), why=e)
    if line:
        lines.append(line)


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
    except REFUSED as e:  # not a text, or unreadable: one rule for every importer (storage/texts.py)
        raise ValueError(str(e)) from None
    return t("briefs.imported" if r["changed"] else "briefs.same", path=key_of(path), version=r["version"])


def version_of(state, cfg, path, by, why=None):
    """The version of the brief the depot hands on, and what the meeting said against it: it meets the file first (a
    changed file is a new version), then names what the database holds → (version or None when it holds none, the
    refusal's words or None). A file that stopped being a text leaves the last version, and the words say so.
    """
    refused = None
    try:
        meet(state, cfg, path, by, why)
    except ValueError as e:
        refused = str(e)
    h = head(state, path)
    return (h["version"] if h else None), refused


def of_ref(state, ref):
    """(whether `ref` names a car (`tr-0001:3`) or a stack object (`st-0004`), the key of its brief or None): the one
    rule of «a car's brief» — the car's own, else its live stack object's. `texts show <ref>` and the check's start use it.
    """
    if not state.is_sqlite or not state.repository.available():
        return False, None
    with state.repository.connection() as db:
        row = db.execute(
            "SELECT c.brief, c.st FROM cars c JOIN tracks t ON t.record_id=c.track_record_id WHERE t.id || ':' || c.n=?",
            (ref,),
        ).fetchone()
        if row is None:
            row = db.execute("SELECT brief, NULL FROM stack_objects WHERE id=?", (ref,)).fetchone()
            return row is not None, (row[0] or None) if row else None
        brief, st = row
        if not brief and st:
            obj = db.execute("SELECT brief FROM stack_objects WHERE id=?", (st,)).fetchone()
            brief = obj[0] if obj else None
    return True, brief or None


def step_done(db):
    """The data step `texts` has run on this database (its metadata key); asked inside a connection."""
    return db.execute("SELECT 1 FROM metadata WHERE key=?", (STEP_TEXTS,)).fetchone() is not None


def unimported(state):
    """The brief paths the records name that have no text, from the database alone (no disk look)."""
    if not state.is_sqlite or not state.repository.available():
        return []
    with state.repository.connection() as db:
        if not state.repository.keeps_texts():
            return []
        return [
            r[0]
            for r in db.execute(
                "SELECT b.brief FROM (SELECT brief FROM cars UNION SELECT brief FROM stack_objects) b "
                "WHERE b.brief IS NOT NULL AND b.brief<>'' "
                "AND NOT EXISTS (SELECT 1 FROM texts x WHERE x.key=b.brief) ORDER BY 1"
            ).fetchall()
        ]


def step_due(state):
    """The data step `texts` is due: it has not run on this database, and a record names a brief with no text. Two
    queries, none of the disk; a step that ran stays done whatever the records name later (a gate says the rest).
    """
    if not state.is_sqlite or not state.repository.available():
        return False
    with state.repository.connection() as db:
        if not state.repository.keeps_texts() or step_done(db):
            return False
    return bool(unimported(state))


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
