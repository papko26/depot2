"""Where the depot's project texts come from: the files the settings name, and the one way a command takes one.

A text of the project is a file the depot meets (storage/texts.py): by its path it is the text's key, and by the rule
of briefs.py it enters the database when met and again, as a new version, when met changed. Four settings name such
files, besides the briefs the records name: `rules.files` (kind `rule`), `web.docs.dirs` (its documents: `document`,
the one rule the web view asks too; kind `doc`), the newest file `bundle.decisions_glob` names (kind `decisions`) and
`repair.bugs` (kind `bugs`); the folders of the cars' files (artifacts.py, kind `file`) are the last. `sources` lists
them all, once, for `texts sync`; a command that takes one file takes it with `read` (the one way: Texts.meet, the
way a run's brief and rules are handed on too); a key whose text the database does not hold says why with
`not_imported`, the one set of words. Nothing here decides what is a text: the one rule (`file_text`) does; nor what a
path's key is: the one rule (`key_of`) does, and its way back (`source_of`): a key the records keep is never a path.
"""

import os

from . import briefs, i18n
from .i18n import t
from .storage.texts import (
    BUGS_KIND,
    DECISIONS_KIND,
    DOC_KIND,
    INPUT_KIND,  # noqa: F401  (textsrc.INPUT_KIND: the kind of a round's --input and --context, bundle.py)
    REFUSED,
    WALKED_KINDS,
    Texts,
    file_text,
    full_path,
    key_of,
    refusal,
    refused_words,
    settings,
    source_of,
    walked_file,
    walked_folder,
)

SERVED_EXTENSION = ".md"  # the web view shows Markdown only (a brief, a rule, /api/doc): served_extensions


def served_extensions(extensions):
    """The extensions of the documents the web view shows, from texts.extensions (settings): Markdown, and only when
    they take it — a document `texts sync` walks (document), never one it leaves; () when they do not.
    """
    return tuple(e for e in extensions if e == SERVED_EXTENSION)


def read(state, cfg, path, kind, by, why=None, lines=None):
    """The body of the text a path names (its key: key_of), for a command that takes it: met the one way (Texts.meet:
    a project's file enters, or enters again when its bytes differ; a text born in the depot is the database's alone),
    then what the database holds. None: no text of it (no file and none kept; a text whose file went stays). A file that
    is no text now leaves the last version, its words appended to `lines` when given; with no version kept, they are a
    ValueError. The database is there: a command runs after the migration that makes it (cli._migrate_first).
    """
    tx = Texts(state.repository, cfg)
    key = key_of(state.root, path)
    head, err = tx.meet(key, kind, by=by, why=why)
    words = refused_words(err, key)
    if words and head is None:
        raise ValueError(words)
    if words and lines is not None:
        lines.append(t("texts.last_version", why=words))
    return tx.read(key) if head is not None else None


def stored(state, cfg, path):
    """The body of the text a path names as the database holds it, no file opened; None when it is not there."""
    tx = briefs.texts(state, cfg)
    return tx.read(key_of(state.root, path)) if tx is not None else None


# --- the documents: the one rule of what below web.docs.dirs is one, for the web view and for `texts sync` ----------


def _real_dirs(dirs):
    return tuple(os.path.realpath(full_path(d)) for d in dirs)


def _within(real, rdirs):
    return any(real == r or real.startswith(r + os.sep) for r in rdirs)


def _folder(path, name, real_parent, way, rdirs, link):
    """The real path of a folder a documents' walk goes into (`path`, named `name`, in the folder whose real path is
    real_parent; `link`: it is a symbolic link), or None: a folder walked_folder takes; a link only to a folder inside
    the dirs that is not on its own way down (`way`: the real paths of the folders above it — a link back up is a loop).
    """
    if not walked_folder(name):
        return None
    if not link:
        return os.path.join(real_parent, name)
    real = os.path.realpath(path)
    return real if real not in way and _within(real, rdirs) else None


def _file(path, name, extensions, rdirs, link):
    """Whether a documents' walk takes the file: walked_file takes its name; a link only to a file inside the dirs."""
    return walked_file(name, extensions) and (not link or _within(os.path.realpath(path), rdirs))


def document(path, dirs, extensions):
    """The full path (its key's: key_of) of a document of the depot, else None: the one rule of what below
    web.docs.dirs is a document, for the web view (webui.served_md: served_extensions) and for `texts sync`
    (documents: the walk takes exactly these). A file below one of the dirs by the path as it is named there: no
    folder or file whose name starts with a dot, no node_modules (the rule of every walk: walked_folder, walked_file),
    one of the extensions; a symbolic link (a folder's or the file's) only to a place inside the dirs, and never back
    to a folder on its own way (a loop: not followed). Nothing is opened: the path is only resolved.
    """
    if not isinstance(path, str) or not path or "\0" in path:
        return None
    full, rdirs = full_path(path), _real_dirs(dirs)
    for d in dirs:
        top = full_path(d)
        if not full.startswith(top + os.sep):
            continue
        *folders, name = full[len(top) + 1 :].split(os.sep)
        cur = top
        real: str | None = os.path.realpath(top)
        way = {real}
        for part in folders:
            cur = os.path.join(cur, part)
            real = _folder(cur, part, real, way, rdirs, os.path.islink(cur))
            if real is None:
                break
            way.add(real)
        if real is not None and _file(full, name, extensions, rdirs, os.path.islink(full)):
            return full
    return None


def _walk_documents(folder, real, way, rdirs, extensions):
    try:
        with os.scandir(folder) as it:
            entries = sorted(it, key=lambda e: e.name)
    except OSError:
        return
    for e in entries:
        try:
            link, is_dir = e.is_symlink(), e.is_dir()  # a link to a folder is a folder here
            if is_dir:
                sub = _folder(e.path, e.name, real, way, rdirs, link)
                if sub is not None:
                    yield from _walk_documents(e.path, sub, way | {sub}, rdirs, extensions)
            elif _file(e.path, e.name, extensions, rdirs, link) and e.is_file():
                yield e.path
        except OSError:
            continue


def documents(cfg):
    """[(path, kind, owner)]: the documents of web.docs.dirs (texts.extensions) by the one rule (`document`): a walk
    of each dir that follows a link inside the dirs once on its way and takes exactly what `document` takes; the web
    view serves the Markdown among them.
    """
    from .rules import docs_of

    dirs, extensions = docs_of(cfg)[0], settings(cfg)[1]
    rdirs, out = _real_dirs(dirs), []
    for d in dirs:
        top = full_path(d)  # the key is the path as the settings give it, as a rule's is
        real = os.path.realpath(top)
        out += [(p, DOC_KIND, None) for p in _walk_documents(top, real, frozenset([real]), rdirs, extensions)]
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
    for src in (*documents(cfg), *artifacts.text_sources(cfg)):
        listed[key_of(state.root, src[0])] = src
    tx = briefs.texts(state, cfg)
    if tx is not None and listed:
        with tx.repo.connection() as db:
            for (key,) in db.execute("SELECT key FROM texts WHERE kind NOT IN (?,?)", WALKED_KINDS).fetchall():
                listed.pop(key, None)
    for src in (
        *((key, briefs.KIND, None) for key in briefs.named(state) if source_of(key)),  # a key, its own file
        *rules.sources(cfg),
        *decisions(cfg),
        *bugs(cfg),
    ):
        listed[key_of(state.root, src[0])] = src
    return list(listed.values())


def not_imported(key, max_bytes):
    """The words for a key (key_of's; a record's brief as it keeps it) whose text the database does not hold — a brief,
    a rule, a document, the table of defects: the one set of words. A text born in the depot has no file to bring
    (source_of); else by the one rule (file_text, asked only now, when there is no text): no file there, one that cannot
    be read, a file that is no text (it stays a file: refusal); else `texts sync`, which brings each of them (sources).
    """
    source = source_of(key)
    if source is None:
        return t("texts.no_text", path=key)
    try:
        file_text(source, max_bytes)
    except REFUSED as e:
        return refusal(e, source)
    return t("texts.not_imported", path=key, cmd=i18n.command("texts sync"))
