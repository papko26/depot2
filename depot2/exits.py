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
- The map (`exits`, a list in the settings): every way out with its kind, where it goes and the gate it passes. `exits
  check` fails on a way with no gate, and on a way that has not been logged for `stale_days` (unless it says `logged:
  false`: a gate that leaves no row of its own), and on a path the depot knows (a row in the log, `exits_log.paths`,
  `backup_path`, `head_path`) that the map does not describe: an empty map is no exception.
- An entry with `last: "clean"` is a way whose newest row must be clean (a way that looks again at what already left: a
  dirty or broken run is no gate's normal work); `exits check` fails on any other verdict. It is red where a person
  already looks: the check, the board's section and JSON, the web view's alerts and the top of `stack`. There the same
  way that had rows and fell silent is said too; one with no row yet is only quiet. An entry's own `stale_days` beats
  `exits_log.stale_days`.
- The settings (`exits_log`): `stale_days` (a path in `paths` with no row for this many days is quiet), `paths` (the
  names to watch; none by default), `backup_path`, `head_path` (the names the two writers use).
"""

import contextlib
import re
import sqlite3
from datetime import datetime, timedelta

from .config import RE_EXIT_NAME as RE_NAME
from .i18n import Labels, t
from .store import LockBusy, now_iso

V = 1
STREAM = "exits.jsonl"
VERDICTS = ("clean", "dirty", "error", "skipped")
WHAT_MAX = 200
KINDS = ("git", "gh", "backup", "upload", "deploy")
NO_GATE = ("none", "-", "")  # the words that say a way has no gate
LAST = "clean"  # the one verdict a way's `last` may ask of its newest row
VERDICT_LABELS = Labels("exits.verdict", VERDICTS)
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
    out = list(settings(cfg).get("paths") or [])
    out += [e["name"] for e in exit_map(cfg) if e.get("logged", True) and e["name"] not in out]
    return out


def exit_map(cfg):
    """The map of the ways out: [{name, kind, where, gate[, logged, last, stale_days]}]."""
    return list((cfg or {}).get("exits") or [])


def has_gate(entry):
    g = entry.get("gate")
    return isinstance(g, str) and g.strip().lower() not in NO_GATE


def check_map(cfg):
    """Does the map hold up as a value: a list of entries with a name (unique), a kind, a place, a gate (a word; none
    is a word too) and, if present, `logged` true or false, `last` "clean" and `stale_days` a whole number from 1.
    → the error's text key and its arguments, or None.
    """
    m = (cfg or {}).get("exits", [])
    if not isinstance(m, list):
        return "config.exits_map", {}
    seen = set()
    for e in m:
        if not isinstance(e, dict) or set(e) - {"name", "kind", "where", "gate", "logged", "last", "stale_days"}:
            return "config.exits_map", {}
        name = e.get("name")
        if not isinstance(name, str) or not RE_NAME.match(name) or name in seen:
            return "config.exits_map_name", {"got": repr(name)}
        seen.add(name)
        if e.get("kind") not in KINDS:
            return "config.exits_map_kind", {"name": name, "kinds": ", ".join(KINDS)}
        for k in ("where", "gate"):
            if not isinstance(e.get(k), str) or not e[k].strip() or "\n" in e[k]:
                return "config.exits_map_text", {"name": name, "field": k}
        if not isinstance(e.get("logged", True), bool):
            return "config.exits_map_text", {"name": name, "field": "logged"}
        if e.get("last", LAST) != LAST:
            return "config.exits_map_last", {"name": name}
        days = e.get("stale_days", 1)
        if isinstance(days, bool) or not isinstance(days, int) or days < 1:
            return "config.exits_map_days", {"name": name}
    return None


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


def newest(state):
    """{path: its newest row}, by the row's time; a tie: the later row."""
    out: dict = {}
    for r in entries(state):
        p = r.get("path")
        if p not in out or _key(r) >= _key(out[p]):
            out[p] = r
    return out


def days_of(cfg, path):
    """The silence term of a path: its entry's `stale_days`, else `exits_log.stale_days`."""
    own = [e["stale_days"] for e in exit_map(cfg) if e["name"] == path and "stale_days" in e]
    return own[0] if own else stale_days(cfg)


def quiet(state, cfg, now=None):
    """The watched paths with no row within their term: [{path, last, days}] (last: the newest row's time, or None:
    never).
    """
    now = now or datetime.now().astimezone()
    rows = newest(state)
    out = []
    for p in watched(cfg):
        row, days = rows.get(p), days_of(cfg, p)
        if row is None or _key(row) < (now - timedelta(days=days)).timestamp():
            out.append({"path": p, "last": row and row.get("at"), "days": days})
    return out


def bad_last(state, cfg):
    """The ways whose entry asks for a clean newest row (`last`) and whose newest row is not one. No row at all:
    nothing to judge (such a way is quiet). → [{path, why: "bad_last", verdict, last, where}].
    """
    rows = newest(state)
    return [
        {
            "path": e["name"],
            "why": "bad_last",
            "verdict": rows[e["name"]].get("verdict"),
            "last": rows[e["name"]].get("at"),
            "where": e["where"],
        }
        for e in exit_map(cfg)
        if "last" in e and e["name"] in rows and rows[e["name"]].get("verdict") != e["last"]
    ]


def alarms(state, cfg, now=None):
    """What must not wait to be looked for, of the ways with a `last`: a newest row that is not clean, and rows that
    stopped coming (a way with no row yet is only quiet). → [{path, why, verdict, last, where, line}].
    """
    rows = newest(state)
    out = bad_last(state, cfg)
    said = {a["path"] for a in out}
    silent = {q["path"]: q for q in quiet(state, cfg, now)}
    for e in exit_map(cfg):
        p = e["name"]
        if "last" in e and p not in said and p in silent and p in rows:
            out.append({**silent[p], "why": "quiet", "verdict": rows[p].get("verdict"), "where": e["where"]})
    return [{**a, "line": alarm_line(a)} for a in out]


def alarm_line(a):
    """One alarm in words: the path, the verdict, the time, what the way is and how to read its rows — never what a
    run found.
    """
    verdict = VERDICT_LABELS.get(a["verdict"], a["verdict"])
    key = "exits.bad_last" if a["why"] == "bad_last" else "exits.silent"
    return t(key, path=a["path"], verdict=verdict, at=a["last"], where=a["where"], days=a.get("days"))


def head_lines(state, cfg, now=None):
    """The alarms as the lines that open a view, each followed by an empty one; none: nothing."""
    return [x for a in alarms(state, cfg, now) for x in (t("exits.red", line=a["line"]), "")]


def known(state, cfg):
    """The paths the depot knows by itself: the two writers' names, `exits_log.paths`, every path in the log's rows.
    → {path: the newest row's time, or None}.
    """
    out: dict[str, str | None] = dict.fromkeys((path_name(cfg, "backup"), path_name(cfg, "head")))
    for p in settings(cfg).get("paths") or []:
        out.setdefault(p, None)
    for r in entries(state):
        p = r.get("path")
        if isinstance(p, str) and p and (out.get(p) is None or _key(r) >= _key_of(out[p] or "")):
            out[p] = r.get("at")
    return out


def check(state, cfg, now=None):
    """The ways that do not hold: [{path, why, last}]. why: `no_gate` (the way passes none), `bad_last` (its newest row
    is not the clean one its entry asks for; with `verdict` and `where`), `quiet` (a way that is logged has no row
    within its term) or `unmapped` (the depot knows the path, the map does not describe it).
    """
    quiet_at = {q["path"]: q["last"] for q in quiet(state, cfg, now)}
    red = {b["path"]: b for b in bad_last(state, cfg)}
    bad = []
    mapped = {e["name"] for e in exit_map(cfg)}
    bad += [{"path": p, "why": "unmapped", "last": last} for p, last in known(state, cfg).items() if p not in mapped]
    for e in exit_map(cfg):
        if not has_gate(e):
            bad.append({"path": e["name"], "why": "no_gate", "last": None})
        elif e["name"] in red:
            bad.append(red[e["name"]])
        elif e["name"] in quiet_at and e.get("logged", True):
            bad.append({"path": e["name"], "why": "quiet", "last": quiet_at[e["name"]]})
    return bad


def check_md(map_, bad):
    lines = [t("exits.check_heading"), ""]
    if not map_:
        lines.append(t("exits.map_empty"))
    else:
        lines += [t("exits.map_table"), "|---|---|---|---|"]
        lines += ["| {} |".format(" | ".join(_cell(e.get(k)) for k in ("name", "kind", "where", "gate"))) for e in map_]
    lines.append("")
    lines += [_bad_line(b) for b in bad] or [t("exits.check_ok", n=len(map_))]
    return "\n".join(lines) + "\n"


def _bad_line(b):
    if b["why"] == "no_gate":
        return t("exits.no_gate", path=b["path"])
    if b["why"] == "unmapped":
        return t("exits.unmapped", path=b["path"])
    if b["why"] == "bad_last":
        return "- " + alarm_line(b)
    return t("exits.unlogged", path=b["path"], last=b["last"] or t("exits.never"))


def view(state, cfg, latest=5):
    """What the board shows: the newest rows, the quiet paths, the gaps of the map and the alarms."""
    return {
        "v": V,
        "stale_days": stale_days(cfg),
        "latest": show(state, limit=latest),
        "quiet": quiet(state, cfg),
        "ungated": [b["path"] for b in check(state, cfg) if b["why"] == "no_gate"],
        "unmapped": [b["path"] for b in check(state, cfg) if b["why"] == "unmapped"],
        "alarms": alarms(state, cfg),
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
    """The board's section: the latest rows, then each bad last row and each quiet path on a line."""
    lines = ["", t("exits.board_heading"), ""]
    lines += md(v["latest"], heading=False).rstrip("\n").split("\n")
    red = [a for a in v.get("alarms", []) if a["why"] == "bad_last"]  # a silent one is among the quiet ones
    if red or v["quiet"] or v.get("ungated") or v.get("unmapped"):
        lines.append("")
    lines += ["- " + a["line"] for a in red]
    for q in v["quiet"]:
        days = q.get("days", v["stale_days"])
        lines.append(t("exits.quiet", path=q["path"], days=days, last=q["last"] or t("exits.never")))
    for p in v.get("ungated", []):
        lines.append(t("exits.no_gate", path=p))
    for p in v.get("unmapped", []):
        lines.append(t("exits.unmapped", path=p))
    return "\n".join(lines) + "\n"
