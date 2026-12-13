"""The log of the ways out: every time something leaves the depot's reach, one row — when, by which path, what left,
the verdict, who. `depot2 exits log` writes a row, `depot2 exits show` reads them, the board shows the latest and the
paths that have been quiet too long.

- A row (exits.jsonl, append-only): `at`, `path` (a name, as the project calls the way), `what` (the range, the ref or
  the id of the text that left: one line, short), `verdict` (clean, dirty, error, skipped), `by`.
- Never what a scan found, never a text: a scan's verdict is all the log takes (`sink`: the callable a scan is given,
  scan.scan_folder). The backup's git export leaves the log out (its own scans write it after the export: each push
  would carry the rows of the one before); the database's snapshot keeps it.
- Who writes by itself: the backup (push.py: each of its two scans) and the scan of a PR's head (headscan.py), both
  through the one scan of a folder (scan.py), under the names `exits_log.backup_path` and `exits_log.head_path`.
- The settings (`exits_log`): `stale_days` (a path in `paths` with no row for this many days is quiet), `paths` (the
  names to watch; none by default), `backup_path`, `head_path` (the names the two writers use).
"""

import contextlib
import re
import sqlite3
from datetime import datetime, timedelta

from .config import RE_EXIT_NAME as RE_NAME
from .i18n import t
from .store import LockBusy, now_iso

V = 1
STREAM = "exits.jsonl"
VERDICTS = ("clean", "dirty", "error", "skipped")
WHAT_MAX = 200
# what the one scan of a folder says (scan.scan_folder), as a row says it: a scan that did not say CLEAN or dirty is
# an error
SCAN_VERDICTS = {"clean": "clean", "dirty": "dirty", "unsaid": "error", "missing": "error", "timeout": "error"}


class ExitError(ValueError):
    pass


def settings(cfg):
    return (cfg or {}).get("exits_log") or {}


def stale_days(cfg):
    return settings(cfg).get("stale_days", 7)


def watched(cfg):
    return list(settings(cfg).get("paths") or [])


def path_name(cfg, which):
    """The name a writer logs under: `exits_log.<which>_path` (which: backup, head)."""
    return settings(cfg).get(f"{which}_path") or which


def clean_what(what):
    """One line, whitespace folded, at most WHAT_MAX characters; empty: refused."""
    s = " ".join(str(what or "").split())
    if not s:
        raise ExitError(t("exits.what_empty"))
    if len(s) > WHAT_MAX:
        raise ExitError(t("exits.what_long", n=WHAT_MAX))
    return s


def log(state, path, what, verdict, by=None, at=None):
    """One row more. The caller holds the state's lock (a command does; `sink` takes it where none is held)."""
    if not isinstance(path, str) or not RE_NAME.match(path):
        raise ExitError(t("exits.bad_path", got=repr(path)))
    if verdict not in VERDICTS:
        raise ExitError(t("exits.bad_verdict", got=repr(verdict), verdicts=", ".join(VERDICTS)))
    rec = {
        "v": V,
        "at": at or now_iso(),
        "path": path,
        "what": clean_what(what),
        "verdict": verdict,
        "by": " ".join(str(by or state.by or "depot2").split())[:80],
    }
    return state.append_event(state.path(STREAM), rec)


def sink(state, cfg, which, what, by=None, locked=True):
    """The callable that books one scan's verdict for the path `which` (scan.scan_folder's `journal`): it maps the
    scan's word to a row's, and never raises — a log that cannot be written must not stop the way it is logging.
    locked: the caller holds the state's lock (a command); false: the writer takes it (the backup runs on its own).
    """

    def book(word):
        verdict = word if word in VERDICTS else SCAN_VERDICTS.get(word, "error")
        try:
            if locked:
                log(state, path_name(cfg, which), what, verdict, by)
            else:
                with state.lock(wait_s=30, database=False), state.transaction():
                    log(state, path_name(cfg, which), what, verdict, by)
        except (ValueError, OSError, sqlite3.Error, LockBusy, RuntimeError):
            return False
        return True

    return book


def entries(state):
    return state.events(state.path(STREAM))


def parse_since(text, now=None):
    """`--since`: a date (2026-12-01), a moment (ISO), or a count of days back (`7d`). → an ISO string to compare."""
    s = str(text).strip()
    m = re.fullmatch(r"(\d{1,5})d", s)
    if m:
        now = now or datetime.now().astimezone()
        return (now - timedelta(days=int(m.group(1)))).isoformat(timespec="seconds")
    with contextlib.suppress(ValueError):
        datetime.fromisoformat(s)
        return s
    raise ExitError(t("exits.bad_since", got=repr(s)))


def show(state, since=None, path=None, limit=None, now=None):
    """The rows, newest first: from `since` on, of one path, at most `limit`."""
    low = parse_since(since, now) if since else None
    rows = [r for r in entries(state) if (not path or r.get("path") == path) and (not low or _key(r) >= _key_of(low))]
    rows = [
        r for _, r in sorted(enumerate(rows), key=lambda x: (_key(x[1]), x[0]), reverse=True)
    ]  # a tie: the later row
    return rows[:limit] if limit else rows


def _key_of(iso):
    try:
        return datetime.fromisoformat(iso).timestamp()
    except ValueError:
        return 0.0


def _key(row):
    return _key_of(row.get("at") or "")


def quiet(state, cfg, now=None):
    """The watched paths with no row within `exits_log.stale_days`: [{path, last}] (last: the newest row's time, or
    None: never).
    """
    now = now or datetime.now().astimezone()
    edge = (now - timedelta(days=stale_days(cfg))).timestamp()
    last: dict[str, float] = {}
    when: dict[str, str] = {}
    for r in entries(state):
        k = _key(r)
        if k >= last.get(r.get("path"), -1.0):
            last[r.get("path")], when[r.get("path")] = k, r.get("at")
    return [{"path": p, "last": when.get(p)} for p in watched(cfg) if last.get(p, -1.0) < edge]


def view(state, cfg, latest=5):
    """What the board shows: the newest rows and the quiet paths."""
    return {
        "v": V,
        "stale_days": stale_days(cfg),
        "latest": show(state, limit=latest),
        "quiet": quiet(state, cfg),
    }


def row_line(r):
    return "{} · {} · {} · {} · {}".format(
        r.get("at") or "?", r.get("path") or "?", r.get("what") or "?", r.get("verdict") or "?", r.get("by") or "?"
    )


def md(rows, heading=True):
    lines = [t("exits.heading"), ""] if heading else []
    if not rows:
        return "\n".join([*lines, t("exits.empty")]) + "\n"
    lines += [t("exits.table"), "|---|---|---|---|---|"]
    lines += ["| {} |".format(" | ".join(_cell(c) for c in _cells(r))) for r in rows]
    return "\n".join(lines) + "\n"


def _cells(r):
    return [r.get("at"), r.get("path"), r.get("what"), r.get("verdict"), r.get("by")]


def _cell(x):
    return str(x if x is not None else "—").replace("|", "\\|")


def board_md(v):
    """The board's section: the latest rows, then each quiet path on a line."""
    lines = ["", t("exits.board_heading"), ""]
    lines += md(v["latest"], heading=False).rstrip("\n").split("\n")
    if v["quiet"]:
        lines.append("")
    for q in v["quiet"]:
        lines.append(t("exits.quiet", path=q["path"], days=v["stale_days"], last=q["last"] or t("exits.never")))
    return "\n".join(lines) + "\n"
