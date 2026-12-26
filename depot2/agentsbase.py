"""The runs' shared ground (agents.py and its parts import it): the roles and states, the run's log read through the
executor, the usage window, and the cars in a run's hands — its windows.
"""

import datetime
import os
import re

from . import executors, i18n
from .i18n import t


def parse_ts(text):
    """An ISO time, '…Z' too -> an aware datetime, or None."""
    if not isinstance(text, str) or not text:
        return None
    t = text.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    m = re.match(r"^(.*T\d\d:\d\d:\d\d)\.(\d+)(.*)$", t)
    if m:  # Python 3.8 takes 3 or 6 digits only
        t = "{}.{}{}".format(m.group(1), (m.group(2) + "000000")[:6], m.group(3))
    try:
        d = datetime.datetime.fromisoformat(t)
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


SCHEMA = 1
ROLES = ("sketch", "plan", "build", "docs", "mergefix", "check")
ROLE_LABELS = i18n.Labels("agents.role", ROLES)
# The stages a role may start from (build, docs and check: their own rules, agents.py `start_unmet`).
ROLE_STAGES = {"sketch": ("bogie", "sketch"), "plan": ("sketch", "project"), "mergefix": ("acceptance", "queued")}
STATES = ("working", "silent", "background", "waiting", "paused", "finished", "stopped", "unattached", "lost")
STATE_LABELS = i18n.Labels("agents.state", STATES)
GIVEN = ("next", "role", "attach", "hand")  # the windows the depot opens for a run that rests: it waits for its message
WORKTREE_ROLES = ("build", "mergefix")  # the roles `agents start` makes the car's worktree for (worktree.py)


def state_means():
    """What each state word means, in one line (the agents table's legend)."""
    return t("agents.state_means")


RE_AGENT = re.compile(r"^ag-\d{4}$")
RE_AGENT_ID = re.compile(r"^(?:agent-)?([A-Za-z0-9_-]{4,64})$")


class AgentError(ValueError):
    pass


# --- the run's log: the executor's (executors/) ------------------------------------------------------------------


def read_transcript(path, tail=10, cfg=None):
    """The run's log read by the executor: {turns, mtok, first_at, last_at, actions, actions_n, finished, ...} or None."""
    return executors.read_transcript(cfg, path, tail)


def find_transcript(cfg, agent_id):
    """The run's log by the executor's id of the run: one path, or AgentError."""
    return executors.find_transcript(cfg, agent_id)


def _tilde(path):
    home = os.path.expanduser("~")
    path = os.path.abspath(os.path.expanduser(path))
    return "~" + path[len(home) :] if home not in ("", "~", "/") and path.startswith(home + "/") else path


def parse_usage(text):
    """--usage 0.62 | 62 | 62% -> 0.62 (a share of the usage window)."""
    s = str(text).strip().replace(",", ".")
    pct = s.endswith("%")
    try:
        v = float(s.rstrip("%").strip())
    except ValueError:
        raise AgentError(t("agents.usage_bad", text=repr(text)))  # noqa: B904
    if pct or v > 1:
        v = v / 100.0
    if not 0 <= v <= 1:
        raise AgentError(t("agents.usage_range", text=repr(text)))
    return v


def _pct(u):
    return ("%.1f" % (u * 100)).rstrip("0").rstrip(".") + " %"


RE_NUMBER = re.compile(r"\d+(?:[.,]\d+)?\s*%?")
USAGE_TIMEOUT_S = 60


def read_usage(cmd):
    """The usage window read by `agents.usage_cmd`: its first number, as --usage reads it (parse_usage). → (the share,
    None) or (None, why not).
    """
    import subprocess

    def line(text, n=160):
        return " ".join(str(text or "").split())[:n]

    argv = [os.path.expanduser(str(x)) for x in cmd]
    try:
        p = subprocess.run(
            argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=USAGE_TIMEOUT_S, check=False
        )
    except subprocess.TimeoutExpired:
        return None, t("agents.usage_cmd_timeout", s=USAGE_TIMEOUT_S)
    except OSError as e:
        return None, t("agents.usage_cmd_failed", why=line(e))
    if p.returncode != 0:
        return None, t("agents.usage_cmd_failed", why=line(p.stderr or p.stdout) or f"exit {p.returncode}")
    m = RE_NUMBER.search(p.stdout or "")
    if not m:
        return None, t("agents.usage_cmd_no_number", out=line(p.stdout, 80) or "—")
    try:
        return parse_usage(m.group(0).replace(" ", "")), None
    except AgentError as e:
        return None, t("agents.usage_cmd_failed", why=str(e))


# --- the cars in a run's hands: its windows -------------------------------------------------------------------------


def _ended_at(ag):
    if ag.get("state") not in ("finished", "stopped"):
        return None
    return ag.get("finished") or (ag.get("stopped") or {}).get("ts")


def windows_of(ag):
    """The cars the run had in its hands, in order: [{car, role, from, to, by, ...}]; the last one with no `to` is in
    its hands now (none: the run is over). A record from before the windows had its car in its hands from its start
    to its end: one window.
    """
    return ag.get("windows") or [{"car": ag["car"], "role": ag["role"], "from": ag["started"], "to": _ended_at(ag)}]


def hands(ag):
    """The window open now: the car in the run's hands; None when every window is closed."""
    ws = windows_of(ag)
    return ws[-1] if ws and not ws[-1].get("to") else None


def work_first(runs):
    """The runs of one car (in their records' order), the newest first and a checker after every other: a check beside
    the build (checks.beside) never takes the builder's place as the car's run.
    """
    runs = list(runs)[::-1]
    return [a for a in runs if a["role"] != "check"] + [a for a in runs if a["role"] == "check"]


def window_handed(ag, i):
    """The run's window i is handed in (✓): a later window follows it (the run moved on: `agents next|role`, `agents
    hand --next`), or it is the last one and the run handed that car back at its end — `handed`, marked at its stop,
    its finish and its hand-over (`Agents.handed_back`); a record from before the mark: a run that finished did. A
    window its stop or its end closed with the car unfinished is not: ○, the car waits for the next run. The one rule
    of the runs' tables (queue_text), the locomotive's marks and its next run's queue (handed_in, Agents.delivered).
    """
    ws = windows_of(ag)
    if i + 1 < len(ws):
        return True
    if "handed" in ws[i]:
        return bool(ws[i]["handed"])
    return ag.get("state") == "finished"


def handed_in(ag):
    """{car: its window} for the cars the run handed in: a car whose last window is handed in (window_handed); a car
    given again later waits for that later window.
    """
    ws = windows_of(ag)
    out = {}
    for i, w in enumerate(ws):
        if any(x["car"] == w["car"] for x in ws[i + 1 :]):
            continue  # given again later: its last window decides
        if window_handed(ag, i):
            out[w["car"]] = w
    return out


def lead_role(ag):
    """The locomotive's role: the role of its newest window."""
    for w in reversed(windows_of(ag)):
        if w["car"] == ag["car"]:
            return w["role"]
    return ag["role"]


def cars_of(ag):
    """Every car the run holds: its locomotive, the cars it had in its hands, its queue."""
    out = [ag["car"]]
    for x in windows_of(ag) + list(ag.get("queue") or ()):
        if x["car"] not in out:
            out.append(x["car"])
    return out


def turn_windows(ag, per):
    """For every turn of a reading, the index of the window that held its time, or None: outside every window (before
    the first, after one closed and before the next opened) — the locomotive's. A turn with no time goes where the
    turn before it went.
    """
    bounds = [(parse_ts(w["from"]), parse_ts(w.get("to"))) for w in windows_of(ag)]
    out, prev = [], None
    for x in per:
        at = parse_ts(x.get("at"))
        if at is None:
            out.append(prev)
            continue
        k = None
        for j, (start, _) in enumerate(bounds):
            if start is None or start > at:
                break
            k = j
        if k is not None and bounds[k][1] is not None and at >= bounds[k][1]:
            k = None
        out.append(k)
        prev = k
    return out
