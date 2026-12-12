"""Where the depot's project texts come from: the files the records and the settings name, and the one way a command
takes one.

A text of the project is a file the depot meets (storage/texts.py): by its path it is the text's key, and by the rule
of briefs.py it enters the database when met and again, as a new version, when met changed. The records name such
files (`named`, the one answer: a brief, a rule handed on, a round's input, contexts and decisions, and the topics and
results a depot2 of before left as files), and so do five settings: `rules.files` (kind `rule`), `web.docs.dirs` (its
documents: `document`, the one rule the web view asks too; kind `doc`), every file `bundle.decisions_glob` names
(kind `decisions`), `brainstorm.topics_dir` (the whole folder: `doc`) and `repair.bugs` (kind `bugs`); the folders
of the cars' files (artifacts.py, kind `file`) are the last. `sources` lists them all, once, for `texts sync` and
`migrate`; a command that takes one file takes it with `read` (the one way: Texts.meet, the way a run's brief and
rules are handed on too); a key whose text the database does not hold says why with `not_imported`, the one set of
words. Nothing here decides what is a text: the one rule
(`file_text`) does; nor what a path's key is: the one rule (`key_of`) does, and its way back (`source_of`): a key the
records keep is never a path (`kept_key`); nor whether a text is born in the depot: the one answer (`born`) does.
"""

import os

from . import briefs, i18n
from .i18n import t
from .storage.texts import (
    BUGS_KIND,
    DECISIONS_KIND,
    DOC_KIND,
    INPUT_KIND,  # also textsrc.INPUT_KIND: a round's --input and --context, a team-stack item's input (bundle.py)
    REFUSED,
    RESULT_KIND,
    RULE_KIND,
    TOPIC_KIND,
    Texts,
    file_text,
    full_path,
    kept_key,
    key_of,
    kind_of,
    refusal,
    refused_words,
    settings,
    shown_key,
    source_of,
    walk,
    walked_file,
    walked_folder,
)

SERVED_EXTENSION = ".md"  # the web view shows Markdown only (a brief, a rule, /api/doc): served_extensions


def served_extensions(extensions):
    """The extensions of the documents the web view shows, from texts.extensions (settings): Markdown, and only when
    they take it — a document `texts sync` walks (document), never one it leaves; () when they do not.
    """
    return tuple(e for e in extensions if e.lower() == SERVED_EXTENSION)


def read(state, cfg, key, kind, by, why=None, lines=None):
    """The body of the text a key names (a record's, or the one key_of makes of a path), for a command that takes it:
    met the one way (Texts.meet: a project's file enters, or enters again when its bytes differ; a text born in the
    depot is the database's alone),
    then what the database holds. None: no text of it (no file and none kept). No file there now, or a file that is no
    text now or cannot be read, leaves the last version, the one phrase that says so (refused_words) appended to
    `lines` when given; with no version kept, a file that is no text is a ValueError. The database is there: a command
    runs after the migration that makes it (cli._migrate_first).
    """
    tx = Texts(state.repository, cfg)
    head, err = tx.meet(key, kind, by=by, why=why)
    if head is None:
        if err is not None and not isinstance(err, FileNotFoundError):
            raise ValueError(refusal(err, key))  # no version to read: the refusal is the error
        return None
    words = refused_words(err, key)  # the last version is read: the one phrase that says so
    if words and lines is not None:
        lines.append(words)
    return tx.read(key)


def stored(state, cfg, key):
    """The body of the text a key names as the database holds it, no file opened; None when it is not there."""
    tx = briefs.texts(state, cfg)
    return tx.read(key) if tx is not None else None


# --- the documents: the one rule of what below web.docs.dirs is one, for the web view and for `texts sync` ----------


def _real_dirs(dirs):
    return tuple(os.path.realpath(full_path(d)) for d in dirs)


def _within(real, rdirs, exact=False):
    """Whether a real path is one of the dirs (their real paths: _real_dirs) or, unless `exact`, lies below one: the one
    comparison of a path with web.docs.dirs (a document's dir, a link's target), by real paths, so a path through a
    link to a dir, or a dir named through a link, compares as the same.
    """
    return any(real == r or (not exact and real.startswith(r + os.sep)) for r in rdirs)


def _tops(full, dirs, rdirs):
    """[(folder, its real path, the dir as the settings name it)]: where a document's walk down the rest of a full path
    starts — each folder on the path's own way that is one of the dirs: as the settings name it (the walk's own top:
    documents), or by its real path where the way enters the dirs there (its parent's real path is not within them: a
    path through a link to a dir, or a dir named through a link; _within, the one comparison). A folder the way meets
    once inside the dirs is the walk's to judge (a dot-folder is not walked, a link back up is a loop), never a top of
    its own. The third is where the walk names the file (its key).
    """
    named: dict = {}
    for d in dirs:
        named.setdefault(os.path.realpath(full_path(d)), full_path(d))
    names = {full_path(d) for d in dirs}
    way, cur = [], os.path.dirname(full)
    while True:
        way.append(cur)
        up = os.path.dirname(cur)
        if up == cur:
            break
        cur = up
    way.reverse()  # the root first
    reals = [os.path.realpath(p) for p in way]
    return [
        (p, real, p if p in names else named[real])
        for i, (p, real) in enumerate(zip(way, reals, strict=True))
        if p in names or (_within(real, rdirs, exact=True) and not (i and _within(reals[i - 1], rdirs)))
    ]


def _walked_target(real, rdirs, extensions=None):
    """Whether a link's target (its real path) lies inside the dirs where the walk itself would take it: below one of
    them, by the rule of every walk (walked_folder for each folder on its way down from that dir, and for a file its
    name by walked_file, `extensions` given; a folder's own name by walked_folder) — so a link never leads into
    node_modules or a folder or file whose name starts with a dot.
    """
    for r in rdirs:
        if real == r and extensions is None:
            return True
        if real.startswith(r + os.sep):
            *folders, name = real[len(r) + 1 :].split(os.sep)
            last = walked_folder(name) if extensions is None else walked_file(name, extensions)
            if last and all(walked_folder(f) for f in folders):
                return True
    return False


def _folder(path, name, real_parent, way, rdirs, link):
    """The real path of a folder a documents' walk goes into (`path`, named `name`, in the folder whose real path is
    real_parent; `link`: it is a symbolic link), or None: a folder walked_folder takes; a link only to a folder inside
    the dirs that the walk takes there (_walked_target) and that is not on its own way down (`way`: the real paths of
    the folders above it — a link back up is a loop).
    """
    if not walked_folder(name):
        return None
    if not link:
        return os.path.join(real_parent, name)
    real = os.path.realpath(path)
    return real if real not in way and _walked_target(real, rdirs) else None


def _file(path, name, extensions, rdirs, link):
    """Whether a documents' walk takes the file: walked_file takes its name; a link only to a file inside the dirs
    that the walk takes there (_walked_target).
    """
    return walked_file(name, extensions) and (not link or _walked_target(os.path.realpath(path), rdirs, extensions))


def document(path, dirs, extensions):
    """The full path of a document of the depot as the documents' walk names it (its text's key: key_of), else None:
    the one rule of what below web.docs.dirs is a document, for the web view (webui.served_md: served_extensions) and
    for `texts sync` (documents: the walk takes exactly these, below the dirs as the settings name them). A file below
    one of the dirs — its folder on the path's way as named, or by its real path (_tops: a path through a link to a
    dir, or a dir named through one, is below it all the same, and named below the dir as the settings name it) —,
    below it no folder or file whose name starts with a dot, no node_modules (the rule of every walk: walked_folder,
    walked_file), one of the extensions; a symbolic link (a folder's or the file's) only to a place inside the dirs
    that the same rule takes there (_walked_target: no node_modules, no dot-folder or dot-file on its way), and never
    back to a folder on its own way (a loop: not followed). Nothing is opened: the path is only resolved.
    """
    if not isinstance(path, str) or not path or "\0" in path:
        return None
    full, rdirs = full_path(path), _real_dirs(dirs)
    for top, top_real, key_top in _tops(full, dirs, rdirs):
        *folders, name = full[len(top) :].lstrip(os.sep).split(os.sep)
        cur = top
        real: str | None = top_real
        way = {real}
        for part in folders:
            cur = os.path.join(cur, part)
            real = _folder(cur, part, real, way, rdirs, os.path.islink(cur))
            if real is None:
                break
            way.add(real)
        if real is not None and _file(full, name, extensions, rdirs, os.path.islink(full)):
            return os.path.join(key_top, *folders, name)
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
    """[(path, kind, owner)]: every file the decisions' mask names (bundle.decisions_files) — the round reads the newest
    (bundle.latest_decisions), a file older or not read by any round is a text of the depot all the same.
    """
    from .bundle import decisions_files

    return [(p, DECISIONS_KIND, None) for p in decisions_files(cfg)]


def topics(cfg):
    """[(path, kind, owner)]: the files of the brainstorms' topics folder (brainstorm.topics_dir), the whole folder as
    the one walk takes a folder (storage.texts.walk: texts.extensions, no dot-folder, no node_modules, no link), whether
    a record names a file or not. A topic the depot writes (extras.write_topic) is born in the database and leaves no
    file there, so a file there is a person's: a document (kind `doc`, as web.docs.dirs' are: its source kept, met again
    when it changed, a file that is no text counted, not refused); one a record names as a brainstorm's topic keeps the
    stronger kind (kind_of). In the depot's own folder (its default) a Markdown file lies at a place of the depot
    (topics/<name>.md), which no file is the source of (source_of): sync takes it as the place's text when the database
    holds none, and names it when the two differ (Texts.meet_born, migrate's rule too); any other file there is a
    document as anywhere.
    """
    folder = cfg["brainstorm"].get("topics_dir")
    return [(p, DOC_KIND, None) for p in walk(full_path(folder), settings(cfg)[1])] if folder else []


def bugs(cfg):
    """[(path, kind, owner)]: the table of defects (repair.bugs), when the settings name one."""
    from .claims import bugs_path

    path = bugs_path(cfg)
    return [(path, BUGS_KIND, None)] if path else []


def _paths(value):
    """The paths a record's field keeps: a string, or each string of a list."""
    items = value if isinstance(value, list) else [value]
    return [p for p in items if isinstance(p, str) and p]


def named(state):
    """[(key, kind, owner)] of every text the depot's records name — the one answer to «which texts do the records
    name», for `texts sync` and `migrate` alike (both take `sources`). Each by its key as the record keeps it
    (kept_key: a key as it is, never a path from the current folder; a full path a depot2 of before kept by key_of):
    - a car's and a stack object's `brief` (brief);
    - the rules a run was handed, its agent's `rules` (rule);
    - a round's `input` and `contexts` and a team-stack object's `input` (input: a file a person named, whatever the
      round's or the object's kind; a topic the depot wrote keeps its kind and no source — born, asked by write), and
      its `decisions` (decisions): each a field of its own, as the round read it; its `sources` are words to show (the
      commands, the PRs) and never read for a path;
    - a brainstorm's `topic_file` (topic: the one the depot wrote, extras.write_topic) and an order's `results`
      (result, owner the order): born in the depot, so one a depot2 of before left as a file is read once and kept
      with no source (born: Texts.write), as the depot's own place keeps one (migrate's step `tree`); an order's
      result that is no text (a picture) stays a file.
    A word that is no key (kept_key: a record of before migrate did not key) goes on as it is: sync refuses it, named.
    Nothing for a state with no database (the files of a migration's work folder).
    """
    from .extras import Brainstorms, Orders
    from .round import round_ids

    if not state.is_sqlite or not state.repository.available():
        return []
    root = state.root
    out = [(key, briefs.KIND, None) for key in briefs.named(state)]
    for ag in (state.load(state.path("agents.json")) or {}).get("agents") or []:
        out += [(p, RULE_KIND, None) for p in _paths(ag.get("rules"))]
    for rid in round_ids(state):
        rec = state.load(os.path.join(state.rounds_dir(), rid, "round.json")) or {}
        out += [(p, INPUT_KIND, None) for p in _paths(rec.get("input")) + _paths(rec.get("contexts"))]
        out += [(p, DECISIONS_KIND, None) for p in _paths(rec.get("decisions"))]
    for o in (state.load(state.path("team-stack.json")) or {}).get("objects") or []:
        out += [(p, INPUT_KIND, None) for p in _paths(o.get("input"))]
    out += [(p, TOPIC_KIND, None) for e in Brainstorms(state).items() for p in _paths(e.get("topic_file"))]
    out += [(p, RESULT_KIND, o["id"]) for o in Orders(state).items() for p in _paths(o.get("results"))]

    def kept(p):
        try:
            return kept_key(root, p)
        except ValueError:
            return p  # no key: Texts.sync names it (kept_key's words), the others go on

    return [(kept(p), kind, owner) for p, kind, owner in out]


def sources(state, cfg):
    """[(key, kind, owner)] of every text the records and the settings name, for `texts sync` and `migrate`'s step
    `texts`: the texts the records name (named: briefs, rules handed on, a round's input, contexts and decisions,
    topics, results — each by its key: sync asks source_of whether a file names it), and the paths the settings name,
    keyed by key_of: the rules, the documents, the decisions, the topics' folder, the table of defects, the cars'
    folders. A file two of them name is listed once, by the stronger (kind_of, the one rule; Texts.write decides with
    it against what the database holds).
    """
    from . import artifacts, rules

    root = state.root
    listed: dict = {}
    for src in (
        *[(key_of(root, p), kind, owner) for p, kind, owner in documents(cfg)],
        *[(key_of(root, p), kind, owner) for p, kind, owner in artifacts.text_sources(cfg)],
        *named(state),
        *[
            (key_of(root, p), kind, owner)
            for p, kind, owner in (*rules.sources(cfg), *decisions(cfg), *topics(cfg), *bugs(cfg))
        ],
    ):
        key = src[0]
        if key not in listed or kind_of(listed[key][1:], src[1:]) == src[1:]:
            listed[key] = src
    return list(listed.values())


def sync(state, cfg, tx, **kw):
    """`texts sync`'s one way, for the command and `migrate`'s step `texts`: every source (`sources`) met by Texts.sync,
    a closed car's brief (briefs.closed) allowed to be gone. → (its answer, the warning lines of those gone: missing).
    """
    closed = briefs.closed(state)
    r = tx.sync(sources(state, cfg), may_miss=closed, **kw)
    return r, [t("texts.missing_closed", text=shown_key(k), cars=", ".join(closed[k])) for k in r["missing"]]


def not_imported(key, max_bytes):
    """The words for a key (key_of's; a record's brief as it keeps it) whose text the database does not hold — a brief,
    a rule, a document, the table of defects: the one set of words, the key as a person types it (shown_key). A text
    born in the depot has no file to bring
    (source_of); else by the one rule (file_text, asked only now, when there is no text): no file there, one that cannot
    be read, a file that is no text (it stays a file: refusal); else `texts sync`, which brings each of them (sources).
    """
    source = source_of(key)
    if source is None:
        return t("texts.no_text", path=shown_key(key))
    try:
        file_text(source, max_bytes)
    except REFUSED as e:
        return refusal(e, source)
    return t("texts.not_imported", path=shown_key(key), cmd=i18n.command("texts sync"))
