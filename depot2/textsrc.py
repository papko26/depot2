"""Where the depot's project texts come from: the files the settings name, and the one way a command takes one.

A text of the project is a file the depot meets (storage/texts.py): by its path it is the text's key, and by the rule
of briefs.py it enters the database when met and again, as a new version, when met changed. Four settings name such
files, besides the briefs the records name: `rules.files` (kind `rule`), `web.docs.dirs` (the files below them a walk
takes by `texts.extensions`, kind `doc`), the newest file `bundle.decisions_glob` names (kind `decisions`) and
`repair.bugs` (kind `bugs`); the folders of the cars' files (artifacts.py, kind `file`) are the last. `sources` lists
them all, once, for `texts sync`; a command that takes one file takes it with `read`. Nothing here decides what is a
text: the one rule (`file_text`) does; nor what a path's key is: the one rule (`key_of`) does.
"""

import os

from . import briefs, i18n
from .i18n import t
from .storage import depot_text
from .storage.texts import (
    BUGS_KIND,
    DECISIONS_KIND,
    DOC_KIND,
    INPUT_KIND,  # noqa: F401  (textsrc.INPUT_KIND: the kind of a round's --input and --context, bundle.py)
    REFUSED,
    WALKED_KINDS,
    file_text,
    key_of,
    settings,
    walk,
)


def read(state, cfg, path, kind, by, why=None):
    """The body of the text a path names, for a command that takes it: a file of the project enters the database first
    (or enters again when its bytes differ); a text born in the depot at its place is the database's alone. None: no
    file and no text of it (a text whose file went, or the depot wrote with none — a topic —, stays). A file that is no
    text (binary, over texts.max_bytes) is a ValueError. A state with no database (a migration's work folder) reads the
    file.
    """
    tx = briefs.texts(state, cfg)
    if tx is None:
        from .store import read_text

        return read_text(os.path.expanduser(path))
    key = key_of(state.root, path)
    if not depot_text(key):
        try:
            tx.import_file(path, kind, by=by, why=why)
        except FileNotFoundError:
            pass
        except REFUSED as e:
            raise ValueError(str(e)) from None
    return tx.read(key)


def stored(state, cfg, path):
    """The body of the text a path names as the database holds it, no file opened; None when it is not there."""
    tx = briefs.texts(state, cfg)
    return tx.read(key_of(state.root, path)) if tx is not None else None


def docs(cfg):
    """[(path, kind, owner)]: the files below web.docs.dirs a walk takes (texts.extensions, as every walk over a folder
    the depot does not own); the web view serves the Markdown among them (webui.served_md).
    """
    from .rules import docs_of
    from .webui import inside

    dirs, extensions, out = docs_of(cfg)[0], settings(cfg)[1], []
    for d in dirs:
        top = os.path.abspath(os.path.expanduser(d))  # the key is the path as the settings give it, as a rule's is
        for p in walk(top, extensions):
            if os.path.islink(p) and not inside(os.path.realpath(p), dirs):  # a link out of the dirs is never served
                continue
            out.append((p, DOC_KIND, None))
    return out


def decisions(cfg):
    """[(path, kind, owner)]: the file the round reads as the decisions (bundle.latest_decisions), when there is one."""
    from .bundle import latest_decisions

    path = latest_decisions(cfg)
    return [(path, DECISIONS_KIND, None)] if path else []


def bugs(cfg):
    """[(path, kind, owner)]: the table of defects (repair.bugs), when the settings name one."""
    from .claims import bugs_path

    path = bugs_path(cfg)
    return [(path, BUGS_KIND, None)] if path else []


def sources(state, cfg):
    """[(path, kind, owner)] of every project file the settings name, for `texts sync`: the briefs the records name, the
    rules, the documents, the decisions, the table of defects, the cars' folders. A text of a stronger kind keeps its kind
    where a walked folder meets it too.
    """
    from . import artifacts, rules

    listed: dict = {}
    for src in (*docs(cfg), *artifacts.text_sources(cfg)):
        listed[key_of(state.root, src[0])] = src
    tx = briefs.texts(state, cfg)
    if tx is not None and listed:
        with tx.repo.connection() as db:
            for (key,) in db.execute("SELECT key FROM texts WHERE kind NOT IN (?,?)", WALKED_KINDS).fetchall():
                listed.pop(key, None)
    for src in (
        *((p, briefs.KIND, None) for p in briefs.named(state)),
        *rules.sources(cfg),
        *decisions(cfg),
        *bugs(cfg),
    ):
        listed[key_of(state.root, src[0])] = src
    return list(listed.values())


def not_imported(path, max_bytes):
    """The words for a path the settings name whose text the database does not hold, by the one rule (file_text, asked
    only now, when there is no text): no file there; a file that is no text (the rule's words: it stays a file); else
    the command that brings it.
    """
    try:
        file_text(os.path.expanduser(path), max_bytes)
    except FileNotFoundError:
        return t("texts.missing", where=path)
    except REFUSED as e:
        return str(e)
    return t("texts.not_imported", path=path, cmd=i18n.command("texts sync"))
