"""The project's rules for its builders (`depot2 rules`, the web view's Rules tab): the project's own Markdown files,
named in the config's `rules.files` (each a path from / or ~), shown read only.

depot2 keeps no rules of its own: a project says which of its files are the rules its builders follow, and the depot
shows them. A rule is a text of the database (storage/texts.py, kind `rule`): it enters when `agents start` hands it on
or `texts sync` meets it, again as a new version when it changed, and the list reads the database, never the file. A
file is shown only as a brief is (webui.served_md): a document of web.docs.dirs the web view serves, by the one rule
(textsrc.document and served_extensions: Markdown that texts.extensions take, no dot-folder, no node_modules, no link
out of the dirs), at most webui.MAX_DOC of it (`cut`). Any other is listed with the reason, and nothing of it is read.
No request names a path: the list is the config's alone. `agents start` names the same files by the same check of the
path alone (`named`) and hands them on the one way a brief is (`give`: Texts.meet — what the database holds, the file
met first); the others with the reason.
"""

import os
import re

from .artifacts import iso, size_text, when
from .i18n import t
from .stack import _cell
from .storage.texts import RULE_KIND, settings
from .store import now_iso

KIND = RULE_KIND  # a rule is a text of this kind (storage/texts.py KINDS)
RE_TITLE = re.compile(r"^#\s+(.+?)(?:\s+#+)?\s*$")


def docs_of(cfg):
    """(web.docs.dirs, web.docs.base): where a rule may be (the web view's own, read at its start, are passed in)."""
    d = (cfg.get("web") or {}).get("docs") or {}
    return tuple(d.get("dirs") or ()), d.get("base")


def why_not(path, dirs, extensions):
    """Why a rule's file is not shown (a catalog key: words), by its path alone — the file is never looked at (the
    database holds its text, or textsrc.not_imported says why); None: it is. `extensions`: texts.extensions.
    """
    from .storage.texts import has_extension
    from .textsrc import SERVED_EXTENSION, document, served_extensions

    p = os.path.expanduser(path)
    if not has_extension(p, (SERVED_EXTENSION,)):  # the one check of an extension, case aside (`X.MD` is one)
        return "rules.not_md"
    if not dirs:
        return "rules.no_dirs"
    if not served_extensions(extensions):
        return "rules.not_walked"
    if document(p, dirs, served_extensions(extensions)) is None:  # the documents' one rule (the web's, `texts sync`'s)
        return "rules.outside"
    return None


def words(key):
    """The words of a why_not's catalog key."""
    from .textsrc import SERVED_EXTENSION

    return t(key, ext=SERVED_EXTENSION)


def not_shown(path, dirs, extensions):
    """The words for a path the web view does not show — the one set, for the Rules tab, `agents start`'s line, a
    brief's and a document's 404 (webui.not_served): why_not's reason, by the path alone; a path it passes was refused
    by the form the request gave it (/api/doc takes a path relative to web.docs.base): not a document of web.docs.dirs
    as named.
    """
    return words(why_not(path, dirs, extensions) or "rules.outside")


def title_of(text, path):
    """The first line when it is a `# heading`, else the file's name."""
    for line in text.split("\n"):
        if line.strip():
            m = RE_TITLE.match(line.strip())
            return m.group(1) if m else os.path.basename(path)
    return os.path.basename(path)


def check(path, dirs, base, extensions):
    """(its full path, None) when the file is shown, else (None, why not: not_shown's words); by the path alone."""
    from .webui import served_md

    real = served_md(path, dirs, base, extensions) if why_not(path, dirs, extensions) is None else None
    return (real, None) if real else (None, not_shown(path, dirs, extensions))


def entry(tx, path, dirs, base=None):
    """One rule as the list shows it: from the database (tx: its texts); the file is not opened while the database
    holds its text. A rule whose text is not there says why (textsrc.not_imported).
    """
    from .storage.texts import key_of
    from .textsrc import not_imported
    from .webui import cut_md

    out = {
        "path": path,
        "title": os.path.basename(path),
        "shown": False,
        "why": None,
        "bytes": None,
        "size": None,
        "mtime": None,
        "text": None,
        "cut": False,
    }
    real, why = check(path, dirs, base, tx.extensions)
    if real is None:
        out["why"] = why
        return out
    key = key_of(tx.root, path)
    head = tx.head(key)
    text = tx.read(key) if head is not None else None
    if text is None:  # the words say why (no file, a file that is no text, one not brought yet), asked only now
        out["why"] = not_imported(key, tx.max_bytes)
        return out
    shown, cut = cut_md(text.encode("utf-8"))
    out.update(
        title=title_of(shown, path),
        shown=True,
        bytes=head["bytes"],
        size=size_text(head["bytes"]),
        mtime=iso((head["mtime"] or 0) / 1e9) if head["mtime"] else None,
        text=shown,
        cut=cut,
    )
    return out


def listing(state, cfg, dirs=None, base=None):
    """`rules --json` (the web's /api/rules): every file of rules.files in its order, with its text or why not."""
    from .storage.texts import Texts

    if dirs is None:
        dirs, base = docs_of(cfg)
    tx = Texts(state.repository, cfg)  # a reading runs after the migration that makes the database (503 till then)
    files = [entry(tx, p, tuple(dirs), base) for p in (cfg.get("rules") or {}).get("files") or []]
    return {"v": 1, "files": files, "n": len(files), "shown": sum(1 for f in files if f["shown"])}


def named(cfg):
    """`agents start`'s line: the files of rules.files, as the config names them, in its order — ([those the Rules tab
    may show], [(one it may not, why)]); the Rules tab's check (`check`), by the paths alone, nothing of a file read.
    """
    dirs, base = docs_of(cfg)
    extensions = settings(cfg)[1]
    shown, refused = [], []
    for p in (cfg.get("rules") or {}).get("files") or []:
        real, why = check(p, tuple(dirs), base, extensions)
        if real:
            shown.append(p)
        else:
            refused.append((p, why))
    return shown, refused


def sources(cfg):
    """[(path, kind, owner)] for `texts sync`: the files of rules.files the Rules tab may show (named's check)."""
    return [(p, KIND, None) for p in named(cfg)[0]]


def give(state, cfg, by="agents start"):
    """The rules the run is handed, in rules.files' order: each the Rules tab may show (named) met the one way a brief
    is (Texts.meet): its file enters, or enters again as a new version when it changed, and the run reads what the
    database holds with `texts show`; no file there, or one that is no text now, leaves the last version (the one
    phrase says so: refused_words). → ([(path, version, those words or None)], [(path, why)] for a rule not handed:
    named's why, or the words for no text in the database, textsrc.not_imported); a state with no database gives the
    paths bare.
    """
    from .storage.texts import Texts, key_of, refused_words
    from .textsrc import not_imported

    shown, not_shown = named(cfg)
    if not (state.is_sqlite and state.repository.available()):
        return [(p, None, None) for p in shown], not_shown
    tx, why_not, given, not_given = Texts(state.repository, cfg), dict(not_shown), [], []
    for p in (cfg.get("rules") or {}).get("files") or []:
        if p in why_not:
            not_given.append((p, why_not[p]))
            continue
        key = key_of(tx.root, p)
        h, err = tx.meet(key, KIND, by=by)
        if h is None:
            not_given.append((p, not_imported(key, tx.max_bytes)))
        else:
            given.append((p, h["version"], refused_words(err, key)))
    return given, not_given


def listing_md(j):
    L = [t("rules.heading", ts=when(now_iso())), ""]
    if not j["files"]:
        return "\n".join([*L, t("rules.none")]) + "\n"
    L += [t("rules.summary", n=j["n"], shown=j["shown"]), "", t("rules.header"), "|---|---|---|---|"]
    for f in j["files"]:
        if f["shown"]:
            L.append(
                "| %s | `%s` | %s%s | %s |"  # noqa: UP031
                % (
                    _cell(f["title"]),
                    _cell(f["path"]),
                    f["size"],
                    t("rules.cut_mark") if f["cut"] else "",
                    when(f["mtime"]),
                )
            )
        else:
            L.append("| — | `%s` | ⚠ %s | — |" % (_cell(f["path"]), _cell(f["why"])))  # noqa: UP031
    return "\n".join(L) + "\n"
