"""A brief is a text of the database (storage/texts.py, kind `brief`): the one place the gates, the locomotive, the web
view and the agents' hand-over read it from. The depot's records keep its key (`brief`: storage.texts.key_of, the one
rule from a path to a key, taken as a command is given the path; a project's file is keyed by its own path). Everything
here takes that key as it is, never as a path again (storage.texts.source_of: a brief born in the depot — a topic, a
round's report, an order's result — has a relative key and no file).

One rule imports: a file of the project enters the database when the depot meets it, and enters again, as a new
version, when it meets it changed (Texts.meet, the one way a rule and a round's input are met too). It meets it in the
command that names it (`--brief PATH`, `texts put`), in the one that hands it on (`agents start`, `next`, `role`,
`hand`), in `texts sync`, and once in `migrate`. A reading never opens
the file: a brief whose path has no text yet is a gate's line why (textsrc.not_imported, the words of every path
with no text), not a silent pass.
"""

from . import i18n
from .i18n import t
from .storage.texts import (
    BRIEF_KIND,
    BRIEF_OWNERS,
    CAR_REF,
    CAR_REFS,
    STEP_TEXTS,
    Texts,
    refusal,
    refused_words,
    shown_key,
    source_of,
    steps_due,
)

KIND = BRIEF_KIND


def texts(state, cfg=None):
    """The texts of the state's database; None for a state with none (the files of a migration's work folder)."""
    return Texts(state.repository, cfg) if state.is_sqlite and state.repository.available() else None


def read(state, key):
    """The brief's current body from the database by the key its record keeps (as it is), or None: no key, no database,
    or no text of it.
    """
    tx = texts(state) if key else None
    return tx.read(key) if tx is not None else None


def head(state, key):
    """The brief's head (version, when, by whom, source...) by its record's key, or None when there is no text of it."""
    tx = texts(state) if key else None
    return tx.head(key) if tx is not None else None


def show_command(target, version=None):
    """The command a run types to read a text from the database: `target` is a car's or an object's ref (its brief) or
    a text's key as a person types it (storage.texts.shown_key: a rule, an order's result); `version` pins the version
    named to the run.
    """
    return i18n.command("texts show %s%s" % (target, " --version %s" % version if version else ""))  # noqa: UP031


def note(state, cfg, key, by, lines):
    """meet(), its line (the version) appended to the command's `lines`."""
    line = meet(state, cfg, key, by)
    if line:
        lines.append(line)


def meet(state, cfg, key, by, why=None):
    """The depot meets a brief by the key its record keeps (Texts.meet, the one way) → the line that names the version
    the database holds, or None when there is no database: a file that enters (again) is a new version; a brief born in
    the depot is the database's alone. No file there, or a file that is no text now (binary, over texts.max_bytes) or
    cannot be read, leaves the last version the database holds, and the line says so in the one phrase
    (refused_words); with no version, a file that is no text is refused as a new brief (ValueError), and no text at
    all says why in the one set of words (textsrc.not_imported: no file there, born with no text) — the record keeps
    the key, and a gate says the same.
    """
    from .textsrc import not_imported  # textsrc imports this module: taken when called

    tx = texts(state, cfg)
    if tx is None or not key:
        return None
    old = tx.head(key)
    h, err = tx.meet(key, KIND, by=by, why=why)
    if h is None:
        if err is not None and not isinstance(err, FileNotFoundError):
            raise ValueError(refusal(err, key))
        return not_imported(key, tx.max_bytes)
    if err is not None:
        return refused_words(err, key)  # the last version stays: the one phrase
    changed = old is None or old["version"] != h["version"]
    return t("briefs.imported" if changed else "briefs.same", path=shown_key(key), version=h["version"])


def version_of(state, cfg, key, by, why=None):
    """The version of the brief the depot hands on, and what the meeting said against it (Texts.meet, the one way the
    rules are handed on too) → (version or None when the database holds none, the refusal's words or None). No file
    there, or a file that stopped being a text, leaves the last version; the words say so (refused_words).
    """
    tx = texts(state, cfg)
    if tx is None or not key:
        return None, None
    h, err = tx.meet(key, KIND, by=by, why=why)
    return (h["version"], refused_words(err, key)) if h else (None, None)  # no version: not_imported says why


def brief_in(recs):
    """The brief of a car: the one rule. The first of its records (the car's own, then its stack object's) that names one,
    or None; every reader (the gates, the board, the car's view, `of_ref`) asks this.
    """
    return next((r["brief"] for r in recs if r is not None and r.get("brief")), None)


def of_ref(state, ref):
    """(whether `ref` names a car (`tr-0001:3`) or a stack object (`st-0004`), the key of its brief or None), by the
    rule of `brief_in`. `texts show <ref>` and the runs' hand-over use it.
    """
    if not state.is_sqlite or not state.repository.available():
        return False, None
    with state.repository.connection() as db:
        row = db.execute(
            f"SELECT c.brief, o.brief FROM {CAR_REFS} LEFT JOIN stack_objects o ON o.id=c.st WHERE {CAR_REF}=?", (ref,)
        ).fetchone()
        if row is None:
            row = db.execute("SELECT brief, NULL FROM stack_objects WHERE id=?", (ref,)).fetchone()
            if row is None:
                return False, None
        return True, brief_in([{"brief": row[0]}, {"brief": row[1]}])


def rekey(state, db):
    """A record's brief kept by a full path that the one rule from a path to a key (key_of) keys otherwise — a place of
    the depot's own texts below its root (`rounds/<id>/report.md`), as a depot2 of before kept it — is renamed to that
    key, in the cars and the stack objects, in the caller's transaction (migrate's step `tree`). Asked of every brief
    the records keep, whatever the tree holds (a text the database already holds too). → how many briefs it renamed.
    """
    from .storage.texts import key_of

    kept = [r[0] for r in db.execute(f"SELECT DISTINCT brief FROM ({BRIEF_OWNERS})").fetchall()]
    # a brief that names a file (source_of, the one way back from a key: a key of a place names none), keyed anew
    renamed = [(key, b) for b in kept if source_of(b) is not None and (key := key_of(state.root, b)) != b]
    for table in ("cars", "stack_objects"):
        db.executemany(f"UPDATE {table} SET brief=? WHERE brief=?", renamed)
    return len(renamed)


def step_due(state):
    """The data step `texts` is due: it has not run on this database (its mark is missing), whatever the records name:
    the step always leaves its mark, so a depot that has none is not yet migrated. One query, none of the disk; a step
    that ran stays done whatever the records name later (a gate says the rest).
    """
    return state.is_sqlite and STEP_TEXTS in steps_due(state.repository)


def closed(state):
    """{brief: [the cars that name it]} of the briefs only closed cars name — each car merged or dropped (tracks.CAR_DONE),
    no live car and no stack object naming it: the one rule by which such a brief's file that is gone, its text never
    taken, is said and not refused (Texts.sync's `missing`: a warning line, exit 0); a live car's stays refused.
    """
    from .tracks import CAR_DONE

    if not state.is_sqlite or not state.repository.available():
        return {}
    marks = ",".join("?" * len(CAR_DONE))
    with state.repository.connection() as db:
        rows = db.execute(
            f"SELECT c.brief, {CAR_REF}, COALESCE(c.status,'') IN ({marks}) FROM {CAR_REFS} "
            "WHERE c.brief IS NOT NULL AND c.brief<>'' ORDER BY 2",
            CAR_DONE,
        ).fetchall()
        live = {r[0] for r in db.execute("SELECT brief FROM stack_objects WHERE brief IS NOT NULL AND brief<>''")}
    out: dict = {}
    for brief, ref, done in rows:
        if not done:
            live.add(brief)
        out.setdefault(brief, []).append(ref)
    return {b: refs for b, refs in out.items() if b not in live}


def named(state):
    """Every brief path the records name, sorted (textsrc.named: the paths of every record, for `texts sync`)."""
    if not state.is_sqlite or not state.repository.available():
        return []
    with state.repository.connection() as db:
        return [r[0] for r in db.execute(f"SELECT DISTINCT brief FROM ({BRIEF_OWNERS}) ORDER BY 1").fetchall()]
