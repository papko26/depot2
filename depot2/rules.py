"""The project's rules for its builders (`depot2 rules`, the web view's Rules tab): the project's own Markdown files,
named in the config's `rules.files` (each a path from / or ~), shown read only.

depot2 keeps no rules of its own: a project says which of its files are the rules its builders follow, and the depot
shows them. A rule is a text of the database (storage/texts.py, kind `rule`): it enters when `agents start` hands it on
or `texts sync` meets it, again as a new version when it changed, and the list reads the database, never the file. A
file is shown only as a brief is (webui.served_md): a .md file whose real path is inside web.docs.dirs, at most
webui.MAX_DOC of it (`cut`). Any other is listed with the reason, and nothing of it is read. No request names a path:
the list is the config's alone. `agents start` names the same files (`named`): the ones shown, for the orchestrator to
hand to the run, and the others with the reason — by the same check.
"""

import os
import re

from .artifacts import iso, size_text, when
from .i18n import t
from .stack import _cell
from .storage.texts import RULE_KIND
from .store import now_iso

KIND = RULE_KIND  # a rule is a text of this kind (storage/texts.py KINDS)
RE_TITLE = re.compile(r"^#\s+(.+?)(?:\s+#+)?\s*$")


def docs_of(cfg):
    """(web.docs.dirs, web.docs.base): where a rule may be (the web view's own, read at its start, are passed in)."""
    d = (cfg.get("web") or {}).get("docs") or {}
    return tuple(d.get("dirs") or ()), d.get("base")


def why_not(path, dirs, on_disk=True):
    """Why a rule's file is not shown (a catalog key), looked at before anything of it is read; None: it is. on_disk
    False: the path alone (the database holds the file's text; the file may be gone).
    """
    from .webui import inside

    p = os.path.expanduser(path)
    if not p.endswith(".md"):
        return "rules.not_md"
    if not dirs:
        return "rules.no_dirs"
    real = os.path.realpath(p)
    if not real.endswith(".md"):
        return "rules.not_md"
    if not inside(real, dirs):
        return "rules.outside"
    if on_disk and not os.path.isfile(real):
        return "rules.no_file"
    return None


def title_of(text, path):
    """The first line when it is a `# heading`, else the file's name."""
    for line in text.split("\n"):
        if line.strip():
            m = RE_TITLE.match(line.strip())
            return m.group(1) if m else os.path.basename(path)
    return os.path.basename(path)


def check(path, dirs, base=None, on_disk=True):
    """(its real path, None) when the file is shown, else (None, why not: a catalog key); nothing of it is read."""
    from .webui import served_md

    key = why_not(path, dirs, on_disk)
    real = served_md(path, dirs, base) if key is None else None  # the briefs' own check, last
    return (real, None) if real else (None, key or "rules.no_file")


def entry(tx, path, dirs, base=None):
    """One rule as the list shows it: from the database (tx: the texts, None for a state with none); the file is not
    opened. A rule whose text is not there yet says which command brings it.
    """
    from .storage.texts import key_of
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
    real, key = check(path, dirs, base, on_disk=False)
    if real is None:
        out["why"] = t(key)
        return out
    head = tx.head(key_of(path)) if tx is not None else None
    text = tx.read(key_of(path)) if head is not None else None
    if text is None:
        from .storage.texts import settings
        from .textsrc import not_imported

        # the file is only looked for (not opened), to tell a rule not brought yet from a path with nothing at it
        out["why"] = (
            not_imported(path, tx.max_bytes if tx is not None else settings(None)[0])
            if os.path.isfile(os.path.expanduser(path))
            else t("rules.no_file")
        )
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
    from . import briefs

    if dirs is None:
        dirs, base = docs_of(cfg)
    tx = briefs.texts(state, cfg)
    files = [entry(tx, p, tuple(dirs), base) for p in (cfg.get("rules") or {}).get("files") or []]
    return {"v": 1, "files": files, "n": len(files), "shown": sum(1 for f in files if f["shown"])}


def named(cfg):
    """`agents start`'s line: the files of rules.files, as the config names them, in its order — ([those shown],
    [(one not shown, why)]); the Rules tab's check (`check`), nothing of a file read.
    """
    dirs, base = docs_of(cfg)
    shown, not_shown = [], []
    for p in (cfg.get("rules") or {}).get("files") or []:
        real, key = check(p, tuple(dirs), base)
        if real:
            shown.append(p)
        else:
            not_shown.append((p, t(key)))
    return shown, not_shown


def sources(cfg):
    """[(path, kind, owner)] for `texts sync`: the files of rules.files the Rules tab may show (by their paths alone)."""
    dirs, base = docs_of(cfg)
    return [(p, KIND, None) for p in (cfg.get("rules") or {}).get("files") or [] if check(p, dirs, base, False)[0]]


def give(state, cfg, shown, by="agents start"):
    """The rules the run is handed: each shown file (named) enters the database, or as a new version when it changed
    (storage/texts.py, kind `rule`), so the run reads it with `texts show`. → ([(path, version)], [(path, why)] for a
    file the database refuses: a binary, one over texts.max_bytes); a state with no database gives the paths bare.
    """
    from .storage.texts import REFUSED, Texts

    if not (state.is_sqlite and state.repository.available()):
        return [(p, None) for p in shown], []
    tx, given, refused = Texts(state.repository, cfg), [], []
    for p in shown:
        try:
            given.append((p, tx.import_file(p, KIND, by=by)["version"]))
        except REFUSED as e:
            refused.append((p, str(e)))
    return given, refused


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
