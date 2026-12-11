"""Where the depot's project texts come from: the files the settings name, and the one way a command takes one.

A text of the project is a file the depot meets (storage/texts.py): by its path it is the text's key, and by the rule
of briefs.py it enters the database when met and again, as a new version, when met changed. Four settings name such
files, besides the briefs the records name: `rules.files` (kind `rule`), `web.docs.dirs` (the Markdown below them, kind
`doc`), the newest file `bundle.decisions_glob` names (kind `decisions`) and `repair.bugs` (kind `bugs`); the folders of
the cars' files (artifacts.py, kind `file`) are the last. `sources` lists them all, once, for `texts sync`; a command
that takes one file takes it with `read`. Nothing here decides what is a text: the one rule (`file_text`) does.
"""

import os

from . import briefs, i18n
from .i18n import t
from .storage.texts import REFUSED, key_of, walk

DOC_KIND = "doc"
DECISIONS_KIND = "decisions"
BUGS_KIND = "bugs"
INPUT_KIND = "input"  # a round's --input and --context
DOC_EXTENSIONS = (".md",)  # the web view serves Markdown only (webui.served_md)
# A kind that never takes over a text another kind holds: a folder walked for its files may meet a brief or a rule.
WEAK_KINDS = (DOC_KIND, "file")


def read(state, cfg, path, kind, by, why=None):
    """The body of a project's file for a command that takes it: the file enters the database (or enters again when its
    bytes differ), then the body is read from the database. None: no such file and no text of it. A file that is no text
    (binary, over texts.max_bytes) is a ValueError. A state with no database (a migration's work folder) reads the file.
    """
    tx = briefs.texts(state, cfg)
    if tx is None:
        from .store import read_text

        return read_text(os.path.expanduser(path))
    found = state.text_key(path)  # a text born in the depot: the database alone (its file is gone, or never was)
    if found:
        return tx.read(found[0])
    try:
        tx.import_file(path, kind, by=by, why=why)
    except FileNotFoundError:
        return tx.read(key_of(path))  # a text from before its file went stays
    except REFUSED as e:
        raise ValueError(str(e)) from None
    return tx.read(key_of(path))


def stored(state, cfg, path):
    """The body of a project's file as the database holds it, no file opened; None when it is not there."""
    tx = briefs.texts(state, cfg)
    if tx is None:
        return None
    found = state.text_key(path)
    return tx.read(found[0] if found else key_of(path))


def doc_dirs(cfg):
    """(web.docs.dirs, as given)."""
    return tuple((((cfg.get("web") or {}).get("docs") or {}).get("dirs")) or ())


def docs(cfg):
    """[(path, kind, owner)]: the Markdown files below web.docs.dirs that the web view may serve (webui.served_md)."""
    from .webui import inside

    dirs, out = doc_dirs(cfg), []
    for d in dirs:
        top = os.path.abspath(os.path.expanduser(d))  # the key is the path as the settings give it, as a rule's is
        for p in walk(top, DOC_EXTENSIONS):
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
        listed[key_of(src[0])] = src
    tx = briefs.texts(state, cfg)
    if tx is not None and listed:
        with tx.repo.connection() as db:
            for (key,) in db.execute("SELECT key FROM texts WHERE kind NOT IN (?,?)", WEAK_KINDS).fetchall():
                listed.pop(key, None)
    for src in (
        *((p, briefs.KIND, None) for p in briefs.named(state)),
        *rules.sources(cfg),
        *decisions(cfg),
        *bugs(cfg),
    ):
        listed[key_of(src[0])] = src
    return list(listed.values())


def not_imported(path):
    """The words for a file the settings name that the database does not hold yet, with the command that brings it."""
    return t("texts.not_imported", path=path, cmd=i18n.command("texts sync"))
