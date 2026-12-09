"""The executors' runs, as the depot sees them: `agents start|attach|next|carry|uncarry|role|pause|resume|hand|set|
show|stop|settle|list`.

The depot starts no run itself. The orchestrator asks it first (`agents start`: the gates — the role and the car's
stage, the usage window's stop, one live run per car), starts the run with its own executor, and links it to the run's
log (`agents attach`); the depot reads that log when asked (no daemon, through executors/) and books the spend on the
car by its turns: when the run is over, and again when a run resumed after its hand-back rests — each booking takes
only the turns after the last one booked (`booked_upto`), so nothing is booked twice and nothing is left out. A
booking is written by `agents settle` or by an `agents` command that writes, never by a reading (`agents`, `agents
show`, the web view): a run that is over and not booked yet is shown «not settled», its spend counted in memory. The
log's turns also give the run's context: now (its last turn) and its peak, on the run and on its car.

One run, several cars: the car it starts on is its locomotive (`car`); its queue (`queue`: car and role, in order) is
the work it gets next, one car in its hands at a time. `agents next` closes the window of the car in its hands and
opens the next one's (the gates of a start: the window, the car's role and DoR, the context ceiling
`agents.ctx_max`); after the queue the locomotive is in its hands again, for its tail. Every turn goes to the car that
was in the run's hands at the turn's time (`windows`); a turn outside every window is the locomotive's. A run that
handed in a car and has more to get waits (`waiting`), it has not finished; nor has a run whose turn ended while
background work of its own runs (`background`, by its log: a heavy run, a watch) — it resumes when that work
is done. One rule for every new piece of work:
it is a car, carried into the queue (`agents carry`), or the same car in a new role (`agents role`).

A run can be paused (`agents pause`: it brings the car in its hands to a commit, pushes and hands back; it keeps its
slot and gets nothing) and resumed (`agents resume`: the gates of `agents next`). The rest of a locomotive goes to
another run whole (`agents hand`): a new record on the same locomotive, branch and run folder takes the cars handed
in, the car in the hands and the queue, for a fresh agent or for the run of a record that is over (`--to`); the old
record is stopped with its spend booked. A started car leaves a run only that way: its commits are on the run's
branch.

agents.json          {"schema": 1, "next": n, "agents": [...]}: every run, in the order they started
agents-history.jsonl every change of a run ({"agent": ag-NNNN, "event": start|attach|next|carry|uncarry|role|
                     pause|resume|hand|set|finish|stop|book|pass, ...})
"""

import collections
import contextlib
import datetime
import os
import re

from . import effort, executors, gates, i18n
from .i18n import t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .store import now_iso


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
ROLES = ("sketch", "plan", "build", "docs", "mergefix")
ROLE_RU = i18n.Labels("agents.role", ROLES)
# The stages a role may start from (build and docs: their own rules, above).
ROLE_STAGES = {"sketch": ("bogie", "sketch"), "plan": ("sketch", "project"), "mergefix": ("acceptance", "queued")}
STATES = ("working", "silent", "background", "waiting", "paused", "finished", "stopped", "unattached", "lost")
STATE_RU = i18n.Labels("agents.state", STATES)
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
    t = str(text).strip().replace(",", ".")
    pct = t.endswith("%")
    try:
        v = float(t.rstrip("%").strip())
    except ValueError:
        raise AgentError(f"--usage is the usage window's share: 0.62, 62 or 62%, got {text!r}")  # noqa: B904
    if pct or v > 1:
        v = v / 100.0
    if not 0 <= v <= 1:
        raise AgentError(f"--usage is the usage window's share, 0-100 %, got {text!r}")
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


# --- the agents ----------------------------------------------------------------------------------------------------


class Agents:
    def __init__(self, state, cfg, tracks=None) -> None:
        self.state = state
        self.cfg = cfg
        self.path = state.path("agents.json")
        self.history_path = state.path("agents-history.jsonl")
        self.data = state.load(self.path) or {"schema": SCHEMA, "next": 1, "agents": []}
        self._tracks = tracks
        self.lines: list[str] = []  # what a command prints besides its table: the spend booked, the stack's lines
        self.files_made = (None, None)  # start: the run's folder for its files, or why it is not there (run_folder)
        self.worktree_made: list[str] = []  # start, role: what was done for the car's worktree (make_worktree)
        self.rules_named: tuple[list, list] = ([], [])  # start: the builders' rules shown, and those not with why
        self.hand_done: list = []  # hand: the cars handed in that go over with the rest (hand_text)
        self.usage_read = False  # the window was read by agents.usage_cmd (usage_now): its history row says so
        self.model_from = None  # start: where the run's model comes from (locomotive.run_model)
        self.usage_why = None  # why agents.usage_cmd gave no reading

    @property
    def tracks(self):
        if self._tracks is None:
            from .tracks import Tracks

            self._tracks = Tracks(self.state, self.cfg)
        return self._tracks

    def agents(self):
        return list(self.data["agents"])

    def get(self, aid):
        for a in self.data["agents"]:
            if a["id"] == aid:
                return a
        raise AgentError(f"no agent {aid} (depot2 agents --all)")

    def _save(self, event, ag, **fields):
        self.state.save(self.path, self.data)
        self.state.touch(self.path)
        rec = {"ts": now_iso(), "event": event, "agent": ag["id"], "car": ag["car"]}
        rec.update({k: v for k, v in fields.items() if v is not None})
        if self.usage_read and rec.get("usage") is not None:  # the reading is agents.usage_cmd's, not typed
            rec["usage_read"] = True
        self.state.append_event(self.history_path, rec)
        self.state.touch(self.history_path)
        return rec

    # --- reading ---------------------------------------------------------------------------------------------------

    def reading(self, ag):
        """The run's log read now; None: not attached, or its run went on in another record (`run_to`), which reads
        it from there. A run that awaits background work of its own (`waits_bg`) with its last line older than
        agents.bg_max_min is over all the same: that work never ended (a lost notice, a watch left armed).
        """
        if not ag.get("transcript") or ag.get("run_to"):
            return None
        rd = read_transcript(ag["transcript"], int(self.cfg["agents"]["tail"]), self.cfg)
        cap = self.cfg["agents"].get("bg_max_min")
        if rd is None or not rd.get("waits_bg") or cap is None:
            return rd
        last = parse_ts(rd["last_at"])
        if last is not None and (datetime.datetime.now().astimezone() - last).total_seconds() < 60 * float(cap):
            return rd
        return dict(rd, finished=True, waits_bg=False)  # a copy: the executor keeps its reading

    def given(self, ag, rd):
        """The window in the run's hands was opened by the depot after the run's hand-back (`agents next|role|hand`, or
        an attach that took the run: GIVEN), or the run was resumed after it (`agents resume`) — the orchestrator's
        message has not resumed it yet.
        """
        since = self.given_at(ag)
        last = parse_ts(rd["last_at"])
        return last is not None and since is not None and last < since[0]

    def given_at(self, ag):
        """(when, by): the newest time the depot gave the run its work — the window in its hands opened by GIVEN, or
        `agents resume`; None: neither.
        """
        h = hands(ag)
        if h is None:
            return None
        out = (parse_ts(h["from"]), h["by"]) if h.get("by") in GIVEN and parse_ts(h["from"]) else None
        r = parse_ts((ag.get("resumed") or {}).get("ts"))
        if r is not None and (out is None or r > out[0]):
            out = (r, "resume")
        return out

    def waits(self, ag, rd):
        """The run handed back and has more to get: a car of its queue still to come (`todo`), the locomotive's tail
        (`tail_due`), the car the depot gave it after that hand-back (`given`), or — a locomotive whose coupled cars
        have all arrived and that can pull more — its next car on a siding (`siding`). A run its user stopped does not
        wait.
        """
        if rd is None or not rd["finished"] or rd["stopped_by_user"]:
            return False
        if ag.get("paused"):  # it handed back at its pause: it keeps its slot and waits for `agents resume`
            return True
        if self.todo(ag) or self.tail_due(ag):
            return True
        return self.given(ag, rd) or self.siding(ag) is not None

    def _arrived(self, ref):
        """The car has arrived (merged, dropped, a terminal stage); a car that is gone has not."""
        from .locomotive import is_terminal

        try:
            _, c = self.tracks.car(ref)
        except ValueError:
            return False
        return is_terminal(self.tracks, c)

    def todo(self, ag):
        """The run's queue but the cars that have arrived meanwhile (with their locomotive, or on their own): no work
        to get.
        """
        return [x for x in ag.get("queue") or () if not self._arrived(x["car"])]

    def tail_due(self, ag):
        """The locomotive's tail is still to come: another car is in the run's hands (or was, at its end), and the
        locomotive has not arrived.
        """
        return (hands(ag) or windows_of(ag)[-1])["car"] != ag["car"] and not self._arrived(ag["car"])

    def siding(self, ag):
        """A locomotive whose coupled cars have all arrived is over only when it can pull no more — its context over
        the ceiling (`agents.ctx_max`) or no room to couple (`locomotive.capacity`); else it stands on a siding, alive
        and ready for its next car (`agents carry`). → the words for its state, or None: not a locomotive, a car of it
        still to come, or it can pull no more.
        """
        from .locomotive import capacity, model_of

        try:
            _, lc = self.tracks.car(ag["car"])
        except ValueError:
            return None
        refs = list(lc.get("carries") or ())
        if not refs or not all(self._arrived(r) for r in refs) or self.ctx_unmet(ag):
            return None
        cap = capacity(self.cfg, model_of(lc, self.cfg)[0])
        if cap is not None and len(refs) >= cap:
            return None
        return t("agents.st_siding", n=len(refs), cap="∞" if cap is None else cap, id=ag["id"])

    def waiting_text(self, ag, rd):
        h = hands(ag)
        if self.given(ag, rd):
            at, by = self.given_at(ag)
            return t("agents.st_given", car=h["car"], at=_hm(at.isoformat()), by=by)
        was = (h or windows_of(ag)[-1])["car"]
        q = self.todo(ag)
        side = None if q or self.tail_due(ag) else self.siding(ag)
        if side:
            return side
        nxt = q[0]["car"] if q else t("agents.lead_tail", car=ag["car"])
        return t("agents.st_waiting", car=was, next=nxt, id=ag["id"])

    def status(self, ag, rd=None, now=None):
        """(state, words): working | silent | background | waiting | paused | finished | stopped | unattached | lost.
        background: its turn ended while background work of its own runs (a heavy run, a watch) — it is not finished,
        it resumes when that work is done (`waits_bg`, by its log); a settle leaves it live.
        """
        if ag.get("state") == "stopped":
            s = ag.get("stopped") or {}
            return "stopped", t(
                "agents.st_handed" if s.get("hand_to") else "agents.st_stopped",
                at=str(s.get("ts") or "")[:16].replace("T", " "),
                why=s.get("why") or "",
                to=s.get("hand_to"),
            )
        if ag.get("state") == "finished":
            return "finished", t("agents.st_finished_at", at=str(ag.get("finished") or "")[:16].replace("T", " "))
        if ag.get("paused"):
            p = ag["paused"]
            now = (
                STATE_RU["unattached"]
                if not ag.get("transcript")
                else STATE_RU["lost"]
                if rd is None
                else t("agents.paused_rests" if rd["finished"] else "agents.paused_works")
            )
            return "paused", t("agents.st_paused", at=_hm(p["ts"]), why=p["why"], id=ag["id"], now=now)
        if not ag.get("transcript"):
            return "unattached", t("agents.st_unattached", id=ag["id"])
        if rd is None:
            return "lost", t("agents.st_lost", path=ag["transcript"])
        if self.waits(ag, rd):
            return "waiting", self.waiting_text(ag, rd)
        if rd["finished"]:  # its record is live: over, not settled — a reading writes nothing (`unsettled`)
            was = t("agents.st_finished_by_user") if rd["stopped_by_user"] else STATE_RU["finished"]
            return "finished", t("agents.st_unsettled", was=was, mtok=effort.fmt(self.new_turns(ag, rd)[2], self.cfg))
        last = parse_ts(rd["last_at"])
        now = now or datetime.datetime.now().astimezone()
        if rd.get("waits_bg"):
            from .stack import age_ru

            return "background", t(
                "agents.st_background", n=rd.get("background"), age=age_ru(last.isoformat(), now) if last else "?"
            )
        mins = int((now - last).total_seconds() // 60) if last else None
        if mins is not None and mins >= float(self.cfg["agents"]["silent_min"]):
            from .stack import age_ru

            return "silent", t("agents.st_silent", age=age_ru(last.isoformat(), now))
        return "working", STATE_RU["working"]

    def unsettled(self, ag, rd):
        """Its record is live, its log says it finished and it waits for no next car: the run is over and not settled.
        A reading (`agents`, `agents show`, the web view) writes nothing: it shows the run so, with the spend not booked
        yet counted from the log in memory; `agents settle`, or any `agents` command that writes, books it.
        """
        return ag.get("state") == "live" and rd is not None and rd["finished"] and not self.waits(ag, rd)

    def handed_back(self, ag, rd):
        """The car in the run's hands is handed back: its log says it finished (its hand-back, not its user's stop),
        it is not paused (a pause hands back a car half done), and the car was not given after that hand-back
        (`given`).
        """
        return (
            rd is not None
            and rd["finished"]
            and not rd["stopped_by_user"]
            and not ag.get("paused")
            and hands(ag) is not None
            and not self.given(ag, rd)
        )

    def is_live(self, ag, rd=None):
        """Not finished and not stopped: by its record, and by its transcript when it has one (a run that waits for
        its next car is live).
        """
        if ag.get("state") in ("finished", "stopped"):
            return False
        return not (rd or {}).get("finished") or self.waits(ag, rd)

    def view(self, ag, now=None, rd=None):
        """An agent as the tables and `--json` show it: its record, its state and what its transcript says now. A run
        taken from another record (`run_from`) counts its own turns alone.
        """
        rd = rd if rd is not None else self.reading(ag)
        state, words = self.status(ag, rd, now)
        booked = ag.get("booked") or {}
        src = rd if rd is not None else booked  # what it spent: its log when read, else what was booked
        mtok, turns = src.get("mtok"), src.get("turns")
        took = int((ag.get("run_from") or {}).get("n") or 0)
        if rd is not None and took:
            per = rd.get("per_turn") or []
            turns = max(len(per) - took, 0)
            mtok = round(round(sum(x["mtok"] for x in per), 4) - round(sum(x["mtok"] for x in per[:took]), 4), 4)
        unsettled = self.unsettled(ag, rd)
        _, left, left_mtok = self.new_turns(ag, rd) if rd is not None and (booked or unsettled) else (0, [], None)
        acts = (rd or {}).get("actions") or []
        h = hands(ag)
        by_car, cap = booked_by_car(ag), self.cfg["agents"].get("ctx_max")
        out = dict(ag)
        # a spend or a context goes out with its text beside it (`*_text`): the tables and the page write what the view
        # says, and none of them formats the numbers again
        out.update(
            state=state,
            state_ru=STATE_RU[state],
            state_text=words,
            live=self.is_live(ag, rd),
            role_ru=ROLE_RU.get(ag["role"], ag["role"]),
            turns=turns,
            spent_mtok=mtok,
            spent_text=effort.fmt(mtok, self.cfg),
            booked_mtok=booked.get("mtok"),
            booked_text=effort.fmt(booked.get("mtok"), self.cfg),
            unbooked_mtok=left_mtok,
            unbooked_text=effort.fmt(left_mtok, self.cfg),
            unbooked_turns=len(left) if booked or unsettled else None,
            unsettled=unsettled,
            ctx=src.get("ctx"),
            ctx_max=src.get("ctx_max"),
            ctx_ceiling=cap,
            ctx_text=ctx_text(src.get("ctx")),
            ctx_max_text=ctx_text(src.get("ctx_max")),
            ctx_ceiling_text=ctx_text(cap),
            ctx_part_text=ctx_part_text(src.get("ctx"), cap),
            last_action=acts[-1] if acts else None,
            last_at=(rd or {}).get("last_at"),
            actions=acts,
            actions_n=(rd or {}).get("actions_n"),
            model=(rd or {}).get("model"),
            effort=(rd or {}).get("effort"),
            slot=self.slot_of(ag),
            windows=windows_of(ag),
            queue=list(ag.get("queue") or []),
            hands={"car": h["car"], "role": h["role"], "since": h["from"]} if h else None,
            by_car=by_car,
            by_car_text={ref: effort.fmt(m, self.cfg) for ref, m in by_car.items()},
        )
        return out

    def slot_of(self, ag):
        try:
            _, c = self.tracks.car(ag["car"])
        except ValueError:
            return None
        st = c.get("st")
        if not st or not self.tracks.stack._dep_open(st):
            return None
        stk = self.tracks.stack
        o = stk.get(st)
        n = None
        if o["where"] == "slot":
            n = t("agents.slot_n", n=[x["id"] for x in stk.in_slots()].index(st) + 1)
        elif o["where"] == "post":
            n = t("agents.post_n", n=[x["id"] for x in stk.posted()].index(st) + 1)
        return {"object": st, "where": o["where"], "n": n}

    def on_car(self, ref, live=True):
        """The runs that hold the car: as their locomotive, in a window or in their queue (cars_of)."""
        return [a for a in self.data["agents"] if ref in cars_of(a) and (not live or self.is_live(a, self.reading(a)))]

    def holding(self, ref):
        """The live runs with the car in their hands now."""
        return [
            a
            for a in self.data["agents"]
            if (hands(a) or {}).get("car") == ref and a.get("state") == "live" and self.is_live(a, self.reading(a))
        ]

    # --- the spend on the car, by the turns not booked yet ------------------------------------------------------------

    def settle(self, by="agents"):
        """`agents settle`, and first thing in every `agents` command that writes (a reading writes nothing):
        every live agent whose transcript says it finished: finished, and its turns booked on its cars — or, when
        it waits for its next car (`waits`), its new turns booked and nothing else; every run booked before whose
        transcript has new turns and rests (`grown`: resumed after its hand-back): those turns booked. One rule for
        every role and every end: a booking takes the turns after `booked_upto` and no other.
        """
        for ag in self.data["agents"]:
            if ag.get("state") == "live":
                rd = self.reading(ag)
                if rd is None or not rd["finished"]:
                    continue
                if self.waits(ag, rd):
                    if self.new_turns(ag, rd)[1]:  # the car it handed in, booked now
                        self._book(ag, rd, by, key="agents.booked_part")
                        self._save("book", ag, booked=ag.get("booked"), upto=ag.get("booked_upto"))
                    continue
                if hands(ag) is not None:  # its hand-back, or its user's stop mid-work (window_handed)
                    self._windows(ag)[-1]["handed"] = self.handed_back(ag, rd)
                ag["state"] = "finished"
                ag["finished"] = now_iso()
                ag.pop("paused", None)  # its user stopped it at its pause: it is over (the pause is in the history)
                self._book(ag, rd, by, key="agents.booked_finished")
                self._close(ag, ag["finished"])
                dropped = self.drop_own(ag)
                self._save("finish", ag, booked=ag.get("booked"), upto=ag.get("booked_upto"), dropped=dropped or None)
            else:
                rd = self.grown(ag)
                if rd is None:
                    continue
                before = dict(ag["booked_upto"])
                self._book(ag, rd, by, key="agents.booked_more")
                if ag["booked_upto"] == before:  # lines but no turn: read up to here, once
                    ag["booked_upto"] = dict(before, bytes=rd.get("bytes"))
                self._save("book", ag, booked=ag.get("booked"), upto=ag["booked_upto"])

    def _windows(self, ag):
        """The record's own windows, written from today's form (windows_of) the first time they change."""
        if not ag.get("windows"):
            ag["windows"] = [dict(w) for w in windows_of(ag)]
        return ag["windows"]

    def _close(self, ag, at):
        """The window in the run's hands closed at `at` (its end, `agents next|role|stop`)."""
        if hands(ag) is not None:
            self._windows(ag)[-1]["to"] = at

    def grown(self, ag, now=None):
        """A finished or stopped run, booked by its turns (`booked_upto`), whose transcript is longer than the bytes
        read at that booking and that rests — it says it finished, or its last line is agents.silent_min old: its
        reading; else None. A file no longer than those bytes is not opened. A booking from before `booked_upto` waits
        for `depot2 migrate`, which books what it left out once (`catch_up`).
        """
        up = ag.get("booked_upto")
        if ag.get("state") not in ("finished", "stopped") or not up or not ag.get("transcript") or ag.get("run_to"):
            return None
        try:
            size = os.path.getsize(os.path.expanduser(ag["transcript"]))
        except OSError:
            return None
        if size <= int(up.get("bytes") or 0):
            return None
        rd = self.reading(ag)
        if (
            rd is None
            or (rd.get("bytes") == up.get("bytes") and rd["turns"] <= int(up["n"]))
            or not self.rests(rd, now)
        ):
            return None
        return rd

    def rests(self, rd, now=None):
        """The run is not working now: its transcript says it finished, or its last line is agents.silent_min old."""
        if rd["finished"]:
            return True
        last = parse_ts(rd["last_at"])
        now = now or datetime.datetime.now().astimezone()
        return last is not None and (now - last).total_seconds() >= 60 * float(self.cfg["agents"]["silent_min"])

    @staticmethod
    def booked_n(ag):
        """How many of its turns are on the car: `booked_upto.n`; a booking from before it took the whole log of
        then — its `turns`; no booking — 0.
        """
        up = ag.get("booked_upto")
        if up:
            return int(up["n"])
        return int((ag.get("booked") or {}).get("turns") or 0)

    def new_turns(self, ag, rd):
        """(booked_n, the turns of the reading after it, their MTok): the sum up to the last turn less the sum up to
        the booked ones, each rounded as a whole booking rounds it — the bookings of a run add up to its log's MTok.
        """
        per = rd.get("per_turn") or []
        n0 = self.booked_n(ag)

        def upto(n):
            return round(sum(x["mtok"] for x in per[:n]), 4)

        return n0, per[n0:], round(upto(len(per)) - upto(n0), 4) if len(per) > n0 else 0.0

    def catch_up(self, dry_run=False, by=None):
        """Once, by `depot2 migrate`: a finished or stopped run with no `booked_upto` (booked before it, once, at its
        first end; or never) gets the turns of its transcript that are not on its car — a run resumed after its
        hand-back — booked by `_book` with its mark (migrate.spend_why: read on from the transcript), and
        `booked_upto`; a run with nothing left out gets `booked_upto` alone. A run with no transcript, a lost or an
        empty one, a file shorter than its booking or a car that is gone is skipped with why; a live run is booked at
        its own end. Every car read gets its context (car_ctx). tracks.json is written once, then the history rows,
        then agents.json: run again, it finds nothing to do. Returns {"cars": [{"car", "title", "mtok", "agents":
        [{"id", "turns", "booked_turns", "mtok"}]}] (the most first), "agents": n, "same": n, "skipped": [{"id",
        "car", "why"}], "mtok": the sum}.
        """
        tr = self.tracks
        why, by = t("migrate.spend_why"), by or t("migrate.spend_by")
        cars, skipped, hist, done, same = collections.OrderedDict(), [], [], [], 0
        for ag in self.data["agents"]:
            if ag.get("state") not in ("finished", "stopped") or ag.get("booked_upto"):
                continue
            if ag.get("run_to"):  # the record that took its run books the rest
                skipped.append({"id": ag["id"], "car": ag["car"], "why": t("migrate.spend_passed", to=ag["run_to"])})
                continue
            rd = self.reading(ag) if ag.get("transcript") else None
            n0 = self.booked_n(ag)
            miss = (
                t("migrate.spend_no_log")
                if not ag.get("transcript")
                else t("migrate.spend_lost", path=ag["transcript"])
                if rd is None
                else t("migrate.spend_empty")
                if not rd["turns"]
                else t("migrate.spend_short", n=rd["turns"], booked=n0)
                if rd["turns"] < n0
                else None
            )
            try:
                _, c = tr.car(ag["car"])
            except ValueError:
                c, miss = None, miss or t("migrate.spend_no_car", car=ag["car"])
            if miss:
                skipped.append({"id": ag["id"], "car": ag["car"], "why": miss})
                continue
            _, new, mtok = self.new_turns(ag, rd)
            if new:
                ref = tr.canon(ag["car"])
                row = cars.setdefault(ref, {"car": ref, "title": c.get("title") or "", "mtok": 0.0, "agents": []})
                row["mtok"] = round(row["mtok"] + mtok, 4)
                row["agents"].append({"id": ag["id"], "turns": len(new), "booked_turns": n0, "mtok": mtok})
            else:
                same += 1
            if dry_run:
                continue
            if new or not ag.get("booked"):
                self._book(ag, rd, by, why=why, hist=hist)
            else:  # nothing left out: today's form alone, and the car's context from this run
                ag["booked"] = dict(ag["booked"], ctx=rd.get("ctx"), ctx_max=rd.get("ctx_max"))
                ag["booked_upto"] = {"n": n0, "at": rd["per_turn"][n0 - 1]["at"] if n0 else None, "bytes": rd["bytes"]}
                car_ctx(c, ag["id"], rd)
            done.append(ag)
        rows = sorted(cars.values(), key=lambda r: -r["mtok"])
        out = {
            "cars": rows,
            "skipped": skipped,
            "same": same,
            "agents": sum(len(r["agents"]) for r in rows),
            "mtok": round(sum(r["mtok"] for r in rows), 4),
        }
        if dry_run or not done:
            return out
        tr.state.save(tr.path, tr.data)  # the cars first, then their rows; agents.json last: the gate of a rerun
        tr.state.touch(tr.path)
        for tid, row in hist:
            tr._hist("agent_spent", tid, **row)
        self.state.save(self.path, self.data)
        self.state.touch(self.path)
        for ag in done:
            self.state.append_event(
                self.history_path,
                {
                    "ts": now_iso(),
                    "event": "book",
                    "agent": ag["id"],
                    "car": ag["car"],
                    "booked": ag["booked"],
                    "upto": ag["booked_upto"],
                    "by": by,
                    "why": why,
                },
            )
        self.state.append_event(
            self.history_path,
            {
                "ts": now_iso(),
                "event": "migrate",
                "agent": None,
                "car": None,
                "by": by,
                "why": why,
                "agents": len(done),
                "booked": out["agents"],
                "mtok": out["mtok"],
                "skipped": [x["id"] for x in skipped] or None,
            },
        )
        self.state.touch(self.history_path)
        return out

    def parts(self, ag, per, n0):
        """The turns per[n0:] by the car that was in the run's hands at each turn's time (turn_windows; outside every
        window: the locomotive): [(car, MTok, its turns, the numbers of its windows)], in the order the cars come.
        Each stretch of one window is the sum up to its end less the sum up to its start, rounded as a whole booking
        is: the parts add up to the booking (new_turns). Nothing new: the locomotive, with nothing.
        """
        ks = turn_windows(ag, per)
        ws = windows_of(ag)

        def upto(n):
            return round(sum(x["mtok"] for x in per[:n]), 4)

        out = collections.OrderedDict()
        i = n0
        while i < len(per):
            j = i
            while j < len(per) and ks[j] == ks[i]:
                j += 1
            k = ks[i]
            row = out.setdefault(ws[k]["car"] if k is not None else ag["car"], [0.0, [], []])
            row[0] = round(row[0] + round(upto(j) - upto(i), 4), 4)
            row[1].extend(per[i:j])
            if k is not None and k + 1 not in row[2]:
                row[2].append(k + 1)
            i = j
        if not out:
            out[ag["car"]] = [0.0, [], []]
        return [(car, m, turns, wins) for car, (m, turns, wins) in out.items()]

    def _book(self, ag, rd, by, why=None, hist=None, key=None):
        """The agent's turns not booked yet, each on the car that was in its hands at the turn's time (`parts`):
        `spent_mtok` += their MTok, `transcript` = its file, the car's context (`car_ctx`, from its own turns); on the
        agent `booked` sums what is on the cars (`by_car`: by car), `booked_upto` is the last turn booked (its number,
        its time, the bytes read). Returns the MTok booked, or None: nothing new on a run booked before, or no car
        there. hist: a list that takes the history rows instead (a migration writes tracks.json once, then the rows).
        key: each car's line (none with `why`: a migration's); by default by the record's state.
        """
        if rd is None:
            return None
        n0, new, mtok = self.new_turns(ag, rd)
        if not new and ag.get("booked"):
            return None
        tr = self.tracks
        upto = {"n": n0 + len(new), "at": new[-1]["at"] if new else None, "bytes": rd.get("bytes")}
        lost = (ag.get("booked_upto") or {}).get("unbooked")
        if lost:  # kept: what an earlier booking could not put on a car
            upto["unbooked"] = lost
        was = ag.get("booked") or {}
        if why is None and key is None:
            key = (
                "agents.booked_more"
                if was
                else "agents.booked_finished"
                if ag.get("state") == "finished"
                else "agents.booked_stopped"
            )
        parts = self.parts(ag, rd.get("per_turn") or [], n0)
        many = len(windows_of(ag)) > 1 or bool(ag.get("queue"))  # a run with several cars
        cars, booked, any_car = booked_by_car(ag), 0.0, False
        for ref, m, turns, wins in parts:
            try:
                trk, c = tr.car(ref)
            except ValueError as e:  # the car is gone: the turns are read, and the record says where they did not go
                lost = upto.get("unbooked") or {"turns": 0, "mtok": 0.0}
                upto["unbooked"] = {
                    "turns": lost["turns"] + len(turns),
                    "mtok": round(lost["mtok"] + m, 4),
                    "why": str(e),
                }
                self.lines.append("⚠ " + t("agents.no_car", id=ag["id"], car=ref, mtok=effort.fmt(m, self.cfg), why=e))
                continue
            any_car = True
            c["spent_mtok"] = round(float(c.get("spent_mtok") or 0) + m, 4)
            if why is None or not c.get("transcript"):  # the newest run's file; a migration's booking keeps it
                c["transcript"] = ag["transcript"]
            car_ctx(c, ag["id"], rd, turns)
            row = {
                "car": c["n"],
                "agent": ag["id"],
                "spent_mtok": m,
                "total_mtok": c["spent_mtok"],
                "turns": len(turns),
                "upto": n0 + len(new),
                "transcript": ag["transcript"],
                "by": by,
                "why": why,
            }
            if many:  # a run with several cars: which of its windows, and the whole booking they are a part of
                row.update(windows=wins or None, of_mtok=mtok)
            if hist is None:
                tr._save("agent_spent", trk["id"], **row)
            else:
                hist.append((trk["id"], row))
            if c.get("st") and tr.stack._dep_open(c["st"]):  # its stack object shows the same spend
                tr.stack.set(c["st"], spent_mtok=c["spent_mtok"])
            booked = round(booked + m, 4)
            cars[ref] = round(cars.get(ref, 0.0) + m, 4)
            if key:
                self.lines.append(
                    t(
                        key,
                        id=ag["id"],
                        car=ref,
                        mtok=effort.fmt(m, self.cfg),
                        turns=len(turns),
                        total=effort.fmt(c["spent_mtok"], self.cfg),
                    )
                )
        if not any_car:
            ag["booked_upto"] = upto
            return None
        ag["booked"] = {
            "ts": now_iso(),
            "mtok": round(float(was.get("mtok") or 0) + booked, 4),
            "turns": n0 + len(new),
            "ctx": rd.get("ctx"),
            "ctx_max": rd.get("ctx_max"),
            "by_car": cars,
        }
        ag["booked_upto"] = upto
        return booked

    # --- writing ---------------------------------------------------------------------------------------------------

    def car_of(self, ref):
        """A car by its ref, or by its live stack object (st-NNNN): (track, car, 'tr-NNNN:N')."""
        tr = self.tracks
        ref = str(ref or "").strip()
        if re.match(r"^st-\d{4}$", ref):
            t, c = tr.car_by_stack(ref)
            if c is None:
                raise AgentError(f"{ref} is no track's car: an agent runs on a car (tr-NNNN:N)")
        else:
            t, c = tr.car(ref)
        return t, c, "{}:{}".format(t["id"], c["n"])

    def start_unmet(self, trk, c, ref, role, usage, me=None):
        """What the gates of `agents start` miss: {"role"|"window"|"agent"|"DoR"|"limit": [text]}; and whether a build
        goes into a slot first. me: the run that takes the role itself (`agents role` on its locomotive).
        """
        tr = self.tracks
        stk = tr.stack
        stage = tr.stage_of(c)
        unmet: dict[str, list[str]] = {"role": [], "window": [], "agent": []}
        to_slot = False
        in_slot = bool(c.get("st")) and any(o["id"] == c["st"] for o in stk.in_slots())
        if role == "build" and c.get("in"):  # a pulled car is built in its locomotive's run (locomotive.py)
            unmet["role"].append(t("agents.rides_build", ref=ref, lead=c["in"]))
        elif role == "build":
            if not in_slot:
                to_slot = True
                if stage not in (*stage_lifecycle.PLANNING, "build"):
                    unmet["role"].append(
                        t("agents.role_build_stage", role=ROLE_RU[role], stage=stage_labels.stage_name(stage))
                    )
                else:
                    obj = stk.get(c["st"]) if c.get("st") and stk._dep_open(c["st"]) else None
                    unmet.update(tr.build_unmet(trk, c, obj, tr.parked(c)))
        elif role == "docs":  # the stage holds the build's slot (railway/cars): the agent works there, takes none
            if stage != "docs":
                unmet["role"].append(
                    t(
                        "agents.role_docs_stage",
                        role=ROLE_RU[role],
                        stage=stage_labels.stage_name(stage),
                        docs=stage_labels.stage_name("docs"),
                        ref=ref,
                    )
                )
            elif not in_slot:  # only a forced `car stage` leaves it there out of a slot
                unmet["role"].append(
                    t(
                        "agents.role_docs_slot",
                        role=ROLE_RU[role],
                        docs=stage_labels.stage_name("docs"),
                        st=c.get("st") or ref,
                        ref=ref,
                    )
                )
        elif stage not in ROLE_STAGES[role]:
            unmet["role"].append(
                t(
                    "agents.role_stages",
                    role=ROLE_RU[role],
                    stage=stage_labels.stage_name(stage),
                    stages=", ".join(f"«{stage_labels.stage_name(s)}»" for s in ROLE_STAGES[role]),
                )
            )
        unmet["window"] = self.window_unmet(usage)
        unmet["agent"] = self.agent_unmet(ref, me)
        return unmet, to_slot

    def usage_now(self, usage):
        """The usage window for a gate: --usage when given (it beats the reading), else agents.usage_cmd's reading
        (said in `lines`; when it gives none, `usage_why` says why), else None.
        """
        if usage is not None:
            return usage
        cmd = self.cfg["agents"].get("usage_cmd")
        if not cmd:
            return None
        got, self.usage_why = read_usage(cmd)
        if got is not None:
            self.usage_read = True
            self.lines.append(t("agents.usage_read", usage=_pct(got)))
        return got

    def window_unmet(self, usage):
        """The usage window's gate: a reading under usage.stop_at."""
        stop = float(self.cfg["usage"]["stop_at"])
        if usage is None and self.usage_why:
            return [t("agents.no_usage_read", why=self.usage_why, stop=_pct(stop))]
        if usage is None:
            return [t("agents.no_usage", stop=_pct(stop))]
        if usage >= stop:
            return [t("agents.over_stop", usage=_pct(usage), stop=_pct(stop))]
        return []

    def agent_unmet(self, ref, me=None, moving=False):
        """The gate «one live run per car»: every other live run that holds the car (on_car); one that has it only in
        its queue, not started, is left out when `moving` (`agents carry` moves it from there).
        """
        out = []
        for other in self.on_car(ref):
            if other is me:
                continue
            queued = ref not in [other["car"]] + [w["car"] for w in windows_of(other)]
            if queued and moving:
                continue
            if queued:
                out.append(t("agents.busy_queued", id=other["id"], ref=ref))
                continue
            _, words = self.status(other, self.reading(other))
            out.append(t("agents.busy", id=other["id"], role=ROLE_RU.get(other["role"], other["role"]), words=words))
        return out

    def ctx_unmet(self, ag, handed=False, to=False):
        """The context ceiling (`agents.ctx_max`; null: off): the run's context now, its last turn's, over it — with the
        command that hands the rest of its locomotive to a fresh agent (`agents hand`; handed: the car in its hands
        was handed in, as `agents next` takes it — `--next`). to: the run that would take it (`agents hand --to`).
        """
        cap = self.cfg["agents"].get("ctx_max")
        rd = self.reading(ag) if cap else None
        now = (rd or {}).get("ctx")
        if now is None or now <= cap:
            return []
        if to:
            return [t("agents.over_ctx_to", now=ctx_text(now), max=ctx_text(cap), id=ag["id"])]
        cmd = "depot2 agents hand %s%s --usage N --why «…»" % (ag["id"], " --next" if handed else "")  # noqa: UP031
        return [t("agents.over_ctx", now=ctx_text(now), max=ctx_text(cap), id=ag["id"], cmd=cmd)]

    def branch_of(self, c):
        """(branch, PR) of a car: its own, else its live stack object's (locomotive.branch_of, the coupling's rule)."""
        from .locomotive import branch_of

        return branch_of(self.tracks, c)

    def branch_unmet(self, ag, ref, c, own_branch=True):
        """One branch and one PR per run, its locomotive's (locomotive.py `lead_branch`, the coupling's rule): a car with
        a branch or a PR of its own is not given to it. own_branch=False (`agents carry`): a branch of its own is no
        reason — the carry gives it the run's (`ride`); a PR of its own and a car that rides another locomotive are.
        """
        try:
            _, lead = self.tracks.car(ag["car"])
            lb, lpr, _ = self.tracks.coupling.lead_branch(ag["car"], lead)
        except ValueError:
            lb, lpr = None, None
        b, pr = self.branch_of(c)
        what = (
            ([t("agents.own_branch_b", branch=b)] if own_branch and b and b != lb else [])
            + (["PR #%s" % pr] if pr and pr != lpr else [])  # noqa: UP031
            + ([t("agents.own_branch_rides", lead=c["in"])] if c.get("in") and c["in"] != ag["car"] else [])
        )
        return [t("agents.own_branch", ref=ref, what=", ".join(what), lead=ag["car"])] if what else []

    def role_unmet(self, trk, c, ref, role):
        """A car given to a run in its queue (no slot of its own: it goes with its locomotive): its stage fits the role,
        and a build's DoR.
        """
        tr = self.tracks
        stage = tr.stage_of(c)
        out = {"role": [], "DoR": []}
        if role == "build":
            if stage not in (*stage_lifecycle.PLANNING, "build"):
                out["role"].append(
                    t("agents.role_build_stage", role=ROLE_RU[role], stage=stage_labels.stage_name(stage))
                )
            else:
                obj = tr.stack.get(c["st"]) if c.get("st") and tr.stack._dep_open(c["st"]) else None
                out["DoR"] = tr.build_unmet(trk, c, obj, tr.parked(c))["DoR"]
        elif role == "docs":
            if stage != "docs":
                out["role"].append(
                    t(
                        "agents.role_docs_stage",
                        role=ROLE_RU[role],
                        stage=stage_labels.stage_name(stage),
                        docs=stage_labels.stage_name("docs"),
                        ref=ref,
                    )
                )
        elif stage not in ROLE_STAGES[role]:
            out["role"].append(
                t(
                    "agents.role_stages",
                    role=ROLE_RU[role],
                    stage=stage_labels.stage_name(stage),
                    stages=", ".join("«%s»" % stage_labels.stage_name(s) for s in ROLE_STAGES[role]),  # noqa: UP031
                )
            )
        return out

    def give_unmet(self, ag, trk, c, ref, role, usage, new, handed=False):
        """The gates of every car given to a run (`agents next|role|resume`), one rule with a start's: the usage window,
        the context ceiling, and for a car new in its hands (not its locomotive) its role and DoR, one live run on it,
        one branch. handed: the car in its hands was handed in (`agents next`): over the ceiling, `agents hand
        --next`.
        """
        unmet = {
            "role": [],
            "DoR": [],
            "window": self.window_unmet(usage),
            "context": self.ctx_unmet(ag, handed=handed),
            "agent": [],
            "branch": [],
        }
        if new:
            unmet.update(self.role_unmet(trk, c, ref, role))
            unmet["agent"] = self.agent_unmet(ref, ag)
            unmet["branch"] = self.branch_unmet(ag, ref, c)
        return unmet

    def start(self, ref, role, by=None, usage=None, force=False, why=None):
        """The gates (soft), then the record; a build not in a slot goes into one first (`tracks car stack --start`).
        Returns the new agent.
        """
        if role not in ROLES:
            raise AgentError("a role is one of {}".format(", ".join(ROLES)))
        self.settle(by="agents start")  # an agent that finished meanwhile no longer holds the car
        trk, c, ref = self.car_of(ref)
        usage = self.usage_now(usage)
        unmet, to_slot = self.start_unmet(trk, c, ref, role, usage)
        cmd = f"depot2 agents start {ref} --role {role}"
        passed = gates.check(unmet, force, why, ref, t("agents.target", role=ROLE_RU[role]), cmd, error=AgentError)
        if to_slot:  # its own gate again, with what --force passed (the stage's history row says forced)
            _, msgs = self.tracks.car_stack(ref, start=True, force=force and bool(passed), why=why)
            self.lines += self.tracks.stack.notes + msgs
        started = now_iso()
        ag = {
            "id": "ag-%04d" % int(self.data["next"]),  # noqa: UP031
            "car": ref,
            "role": role,
            "by": (by or t("agents.by_orchestrator")).strip(),
            "started": started,
            "state": "live",
            "usage": usage,
            "stop_at": float(self.cfg["usage"]["stop_at"]),
            "st": c.get("st"),
            "windows": [{"car": ref, "role": role, "from": started, "to": None, "by": "start"}],
        }
        if passed:
            ag.update(forced=True, why=why.strip(), gates=passed)
        from .locomotive import run_model

        model, effort, self.model_from = run_model(c, role, self.cfg)  # what it is run with: printed, in the history
        ag.update({k: v for k, v in (("model", model), ("effort", effort)) if v})
        if c.get("carries"):  # a locomotive: the cars it pulls are its run's queue, in order
            ag["queue"] = self.lead_queue(ag, c)
        self.files_made = self.run_folder(ag, c)
        self.worktree_made = self.make_worktree(ag, c, role)
        from . import rules

        self.rules_named = rules.named(self.cfg)
        if self.rules_named[0]:
            ag["rules"] = list(self.rules_named[0])
        self.data["next"] = int(self.data["next"]) + 1
        self.data["agents"].append(ag)
        self._save(
            "start",
            ag,
            role=role,
            by=ag["by"],
            usage=usage,
            st=ag["st"],
            forced=ag.get("forced"),
            why=ag.get("why"),
            gates=ag.get("gates"),
            files=ag.get("files"),
            worktree=ag.get("worktree"),
            rules=ag.get("rules"),
            model=ag.get("model"),
            model_from=self.model_from if ag.get("model") else None,
            effort=ag.get("effort"),
            queue=[e["car"] for e in ag.get("queue") or ()] or None,
        )
        return ag

    def delivered(self, lref):
        """{car: (the run, when)} for the cars the earlier runs of the locomotive `lref` handed in (handed_in), by
        their records in order: a newer record that had the car and did not hand it in takes it back out.
        """
        out = {}
        for other in self.data["agents"]:
            if other["car"] != lref:
                continue
            done = handed_in(other)
            for w in windows_of(other):
                x = done.get(w["car"])
                if w["car"] == lref:
                    continue  # the locomotive itself: every run of it has it
                if x is not None:
                    out[w["car"]] = (x.get("agent") or other["id"], x.get("to"))
                else:
                    out.pop(w["car"], None)
        return out

    def lead_queue(self, ag, c):
        """A locomotive's start: the cars it pulls not delivered yet (`delivered`: handed in by its earlier runs, said
        in `lines`), in order, as the run's queue in its role (a car another live run has only in its queue, not
        started, moves here; one another live run works on stays there, said in `lines`).
        """
        q = []
        done = self.delivered(ag["car"])
        for xref in c.get("carries") or ():
            if xref in done:
                by, at = done[xref]
                self.lines.append(
                    t("agents.lead_delivered", ref=xref, by=by, id=ag["id"], at=str(at or "")[:16].replace("T", " "))
                )
                continue
            busy = self.agent_unmet(xref, moving=True)
            if busy:
                self.lines.append(t("agents.lead_not_queued", ref=xref, why="; ".join(busy)))
                continue
            for other in self.data["agents"]:
                if (
                    any(x["car"] == xref for x in other.get("queue") or ())
                    and other.get("state") != "stopped"
                    and not other.get("run_to")
                ):
                    other["queue"] = [x for x in other["queue"] if x["car"] != xref]
                    self._save(
                        "uncarry", other, give=xref, why=t("agents.moved_why", id=ag["id"]), by=ag["by"], to=ag["id"]
                    )
            q.append({"car": xref, "role": ag["role"], "at": ag["started"], "by": "start"})
        return q

    def run_folder(self, ag, c):
        """The run's folder for its files (artifacts.py), made when artifacts.dir is on: its name goes into the record
        (`files`). Returns (the folder as the config names it, None), (None, why it is not there) or (None, None):
        off. A folder that could not be made stops nothing: the start is recorded, its answer says why.
        """
        from . import artifacts

        branch = c.get("branch")
        if not branch and c.get("st"):
            obj = self.tracks.stack.get(c["st"]) if self.tracks.stack._dep_open(c["st"]) else None
            branch = (obj or {}).get("branch")
        name = artifacts.folder_name(ag["car"], ag["role"], branch)
        shown, why = artifacts.ensure(self.cfg, name)
        if shown:
            ag["files"] = name
        return shown, why

    def make_worktree(self, ag, c, role):
        """A build's or a mergefix's worktree on its locomotive's branch (worktree.py, when agents.worktree is on): made
        when it is not there, with the links missing; its path into the record (`worktree`). A worktree that could not
        be made stops nothing: the start is recorded, its answer says why. Returns the lines that say what it did.
        """
        from . import worktree

        if role not in WORKTREE_ROLES or worktree.links_of(self.cfg) is None:
            return []
        branch, _, _ = self.tracks.coupling.lead_branch(ag["car"], c)
        lines, shown = worktree.ensure(self.cfg, branch)
        if shown:
            ag["worktree"] = shown
        return lines

    def drop_own(self, ag):
        """A run that is over: the installs of its own in its worktree removed (worktree.drop_own) — unless another live
        run holds that worktree (`agents hand` gives it on). Says so in `lines`; returns the folders removed.
        """
        from . import worktree

        wt = ag.get("worktree")
        if not wt or any(
            o is not ag and o.get("state") == "live" and o.get("worktree") == wt for o in self.data["agents"]
        ):
            return []
        gone, kept = worktree.drop_own(self.cfg, wt)
        if gone:
            self.lines.append(t("worktree.own_removed", id=ag["id"], dirs=", ".join(gone), path=wt))
        for d, why in kept:
            self.lines.append(t("worktree.own_kept", id=ag["id"], dir=d, path=wt, why=why))
        return gone

    def attach(self, aid, agent_id, transcript=None):
        ag = self.get(aid)
        if ag.get("state") != "live":
            raise AgentError(
                "{} is {}: only a live agent is attached".format(aid, STATE_RU.get(ag.get("state"), ag.get("state")))
            )
        m = RE_AGENT_ID.match(str(agent_id or "").strip())
        if not m:
            raise AgentError(f"a run id is letters and digits (the executor's run id), got {agent_id!r}")
        agent_id = m.group(1)
        if transcript:
            path = os.path.abspath(os.path.expanduser(transcript))
            if not os.path.isfile(path):
                raise AgentError(f"no file {transcript}")
        else:
            path = find_transcript(self.cfg, agent_id)
        path = _tilde(path)
        if ag.get("agent_id") and (ag["agent_id"], ag.get("transcript")) != (agent_id, path):
            raise AgentError("{} is attached to {} already ({})".format(aid, ag["agent_id"], ag.get("transcript")))
        if ag.get("agent_id"):
            return ag
        took = None
        for other in self.data["agents"]:
            if (
                other is ag
                or other.get("run_to")
                or not (other.get("agent_id") == agent_id or other.get("transcript") == path)
            ):
                continue  # a record that passed its run on holds it no more
            took = self.may_take(ag, other, agent_id)
        ag.update(agent_id=agent_id, transcript=path, attached=now_iso())
        if took is not None:  # one run, one record booking it: this one from the turn that one booked up to
            n = self.booked_n(took)
            up = took.get("booked_upto") or {}
            ag["run_from"] = {"agent": took["id"], "n": n}
            ag["booked_upto"] = {"n": n, "at": up.get("at"), "bytes": up.get("bytes")}
            took["run_to"] = ag["id"]
            if hands(ag) is not None:  # given to a run that rests: it waits for the orchestrator's message
                self._windows(ag)[-1]["by"] = "attach"
            self._save("pass", took, to=ag["id"], n=n)
            self.lines.append(
                t("agents.took", id=ag["id"], other=took["id"], state=STATE_RU[took["state"]], car=ag["car"], n=n)
            )
        self._save(
            "attach",
            ag,
            agent_id=agent_id,
            transcript=path,
            took=took["id"] if took else None,
            n=ag["run_from"]["n"] if took else None,
        )
        self.settle(by="agents attach")
        return ag

    def may_take(self, ag, other, agent_id):
        """A run another record holds: taken when that record is over (finished or stopped) and it was on the same car
        — a sketch and its build by one run (or `agents role`, the same record); else AgentError.
        """
        if other.get("state") not in ("finished", "stopped"):
            raise AgentError(
                "%s is %s's, and %s is live: stop it first (depot2 agents stop %s --why «…») or give it "  # noqa: UP031
                "the new role itself (depot2 agents role %s ROLE)"
                % (agent_id, other["id"], other["id"], other["id"], other["id"])
            )
        if ag["car"] not in cars_of(other):
            raise AgentError(
                "%s is %s's, on another car (%s): a run takes another car through its queue (depot2 agents "  # noqa: UP031
                "carry %s %s)" % (agent_id, other["id"], other["car"], other["id"], ag["car"])
            )
        return other

    def stop(self, aid, why, by=None):
        """The orchestrator stopped it (or will): recorded; the spend so far booked on the car."""
        ag = self.get(aid)
        if not (why or "").strip():
            raise AgentError("agents stop needs a reason: --why «…»")
        if ag.get("state") != "live":
            raise AgentError("%s is %s already" % (aid, STATE_RU.get(ag.get("state"), ag.get("state"))))  # noqa: UP031
        rd = self.reading(ag)
        if hands(ag) is not None:  # the car in its hands handed in before the stop, or stopped mid-work (window_handed)
            self._windows(ag)[-1]["handed"] = self.handed_back(ag, rd)
        ag["state"] = "stopped"
        ag["stopped"] = {"ts": now_iso(), "why": why.strip(), "by": (by or t("agents.by_orchestrator")).strip()}
        ag.pop("paused", None)  # its pause is in the history
        self._book(ag, rd, "agents stop", key="agents.booked_stopped")
        self._close(ag, ag["stopped"]["ts"])
        self._save("stop", ag, why=why.strip(), by=ag["stopped"]["by"], booked=ag.get("booked"))
        return ag

    # --- the run's queue: one car in its hands at a time ------------------------------------------------------------

    def _may_give(self, ag):
        """A run that gets work: live, or finished (its run resumes by the orchestrator's message). A stopped one does
        not; a record whose run went on in another one does not either.
        """
        if ag.get("run_to"):
            raise AgentError("%s passed its run on to %s: give the work there" % (ag["id"], ag["run_to"]))  # noqa: UP031
        if ag.get("state") == "stopped":
            raise AgentError(
                "%s is stopped: a new record takes its run — depot2 agents start %s --role R, then "  # noqa: UP031
                "depot2 agents attach ag-N %s" % (ag["id"], ag["car"], ag.get("agent_id") or "<run id>")
            )

    def _not_paused(self, ag, cmd):
        """A paused run gets no work but by `agents resume` (its queue may change: carry, uncarry)."""
        if ag.get("paused"):
            raise AgentError(
                "%s is paused (%s): depot2 agents resume %s --usage N first, then agents %s"  # noqa: UP031
                % (ag["id"], ag["paused"]["why"], ag["id"], cmd)
            )

    def _reopen(self, ag):
        """A finished run that gets work again: live (its end stays in the history)."""
        if ag.get("state") == "finished":
            ag["state"] = "live"
            ag.pop("finished", None)
            return True
        return None

    def carry(self, aid, ref, role=None, at=None, by=None, force=False, why=None):
        """A car into the run's queue (at `at`, 1 = next; default: last), in `role` (default: the run's role now).
        Gates (soft): one live run per car (a car another live run has only in its queue, not started, moves here) and
        one PR per run; a branch of its own gives way to the run's (`carry_branch`, the coupling's rule). The car's own
        gates come when it is given (`agents next`). Returns (the run, its queue's
        entry, the runs whose queue it left).
        """
        self.settle(by="agents carry")
        ag = self.get(aid)
        self._may_give(ag)
        trk, c, ref = self.car_of(ref)
        role = role or ag["role"]
        if role not in ROLES:
            raise AgentError("a role is one of %s" % ", ".join(ROLES))  # noqa: UP031
        if ref == ag["car"]:
            raise AgentError("%s is the locomotive of %s: it comes back into its hands after its queue" % (ref, aid))  # noqa: UP031
        q = list(ag.get("queue") or [])
        if any(x["car"] == ref for x in q):
            raise AgentError("%s is in the queue of %s already" % (ref, aid))  # noqa: UP031
        if (hands(ag) or {}).get("car") == ref:
            raise AgentError("%s is in the hands of %s now" % (ref, aid))  # noqa: UP031
        if at is not None and not 1 <= int(at) <= len(q) + 1:
            raise AgentError("--at is a place in the queue, 1-%d" % (len(q) + 1))  # noqa: UP031
        unmet = {
            "agent": self.agent_unmet(ref, ag, moving=True),
            "branch": self.branch_unmet(ag, ref, c, own_branch=False),
        }
        passed = gates.check(
            unmet,
            force,
            why,
            ref,
            t("agents.target_carry", id=aid),
            "depot2 agents carry %s %s" % (aid, ref),  # noqa: UP031
            error=AgentError,
        )
        who = (by or t("agents.by_orchestrator")).strip()
        entry = {"car": ref, "role": role, "at": now_iso(), "by": who}
        if passed:
            entry.update(forced=True, why=why.strip(), gates=passed)
        ride = self.carry_branch(ag, trk, c, ref, who, pr="branch" in (passed or {}))
        entry.update({k: ride[k] for k in ("branch_was", "pr_was") if ride[k]})
        left = []
        for other in self.data["agents"]:
            if (
                other is not ag
                and any(x["car"] == ref for x in other.get("queue") or ())
                and other.get("state") != "stopped"
                and not other.get("run_to")
            ):
                other["queue"] = [x for x in other["queue"] if x["car"] != ref]
                left.append(other["id"])
                self._save("uncarry", other, give=ref, why=t("agents.moved_why", id=aid), by=who, to=aid)
        q.insert(len(q) if at is None else int(at) - 1, entry)
        ag["queue"] = q
        reopened = self._reopen(ag)
        self._save(
            "carry",
            ag,
            give=ref,
            role=role,
            at=q.index(entry) + 1,
            by=who,
            reopened=reopened,
            moved_from=left or None,
            forced=entry.get("forced"),
            why=entry.get("why"),
            gates=passed,
            branch=ride["branch"],
            branch_was=ride["branch_was"],
            pr_was=ride["pr_was"],
            branch_named=ride["branch_named"],
        )
        return ag, entry, left

    def carry_branch(self, ag, trk, c, ref, by, pr=False):
        """`agents carry`: the car rides the run's branch, its locomotive's — the coupling's code (locomotive.py `ride`):
        a branch of its own gives way (pr: a PR of its own forced past the gate too), the locomotive with none takes
        the name rule's; what it had goes into its queue entry and the history rows, a line for each change. A car that
        rides another locomotive keeps that one's. → {"branch", "branch_was", "pr_was", "branch_named"}, None each
        when nothing changed.
        """
        out = dict.fromkeys(("branch", "branch_was", "pr_was", "branch_named"))
        if c.get("in") and c["in"] != ag["car"]:
            return out
        tr = self.tracks
        try:
            _lt, lc = tr.car(ag["car"])
        except ValueError:
            return out
        lb, _, was, named = tr.coupling.ride(ag["car"], lc, [(trk, c)], pr=pr)
        w = was[ref]
        if not w:
            return out
        out.update(branch=lb, branch_was=w.get("branch"), pr_was=w.get("pr"), branch_named=named)
        tr._save(
            "car_branch",
            trk["id"],
            car=c["n"],
            lead=ag["car"],
            branch=lb if "branch" in w else None,
            branch_was=w.get("branch"),
            pr_was=w.get("pr"),
            by=by,
            agent=ag["id"],
            branch_named=named,
        )
        self.lines += tr.coupling.ride_lines(ag["car"], lb, was, named)
        return out

    def uncarry(self, aid, ref, why, by=None):
        """A car not started out of the run's queue, with why; a started one (it was in its hands) stays: its turns
        are on it, and its work is on the run's branch.
        """
        if not (why or "").strip():
            raise AgentError("agents uncarry needs a reason: --why «…»")
        ag = self.get(aid)
        names = {str(ref or "").strip()}
        with contextlib.suppress(ValueError):  # a car that is gone leaves the queue all the same
            names.add(self.car_of(ref)[2])  # its ref now too: a car moved since it was carried
        q = list(ag.get("queue") or [])
        hit = [x for x in q if x["car"] in names]
        ref = hit[0]["car"] if hit else str(ref or "").strip()
        if not hit:
            if names & set(cars_of(ag)):
                raise AgentError(
                    "%s was in the hands of %s: a started car stays with its run (its turns are on it, its "  # noqa: UP031
                    "work on the run's branch)" % (ref, aid)
                )
            raise AgentError("%s is not in the queue of %s" % (ref, aid))  # noqa: UP031
        ag["queue"] = [x for x in q if x is not hit[0]]
        self._save("uncarry", ag, give=ref, why=why.strip(), by=(by or t("agents.by_orchestrator")).strip())
        return ag

    def next(self, aid, usage=None, by=None, force=False, why=None):
        """The car in the run's hands handed in (its window closed, its turns booked) and the next one given: the
        first of its queue still to come (`todo`: the cars that arrived meanwhile leave the queue with it), or after
        the queue its locomotive again (its tail, unless it arrived). The gates of a start (give_unmet). Returns (the
        run, the car handed in, the text for the orchestrator's message to the run).
        """
        self.settle(by="agents next")
        ag = self.get(aid)
        self._may_give(ag)
        self._not_paused(ag, "next")
        h = hands(ag)
        q, todo = list(ag.get("queue") or []), self.todo(ag)
        arrived = [x["car"] for x in q if x not in todo]
        was = (h or windows_of(ag)[-1])["car"]  # in its hands, or handed in at its end (a finished run)
        if todo:
            give, new = todo[0], True
        elif self.tail_due(ag):
            give, new = {"car": ag["car"], "role": lead_role(ag)}, False
        else:
            why = (
                "the cars of its queue have arrived (%s)" % ", ".join(arrived)  # noqa: UP031
                if arrived
                else "its queue is empty"
            )
            where = "has arrived" if self._arrived(ag["car"]) else "is in its hands"
            raise AgentError(
                "nothing to give %s: %s and its locomotive %s %s — depot2 agents carry %s REF first, or the run "  # noqa: UP031
                "ends by its hand-back" % (aid, why, ag["car"], where, aid)
            )
        trk, c, ref = self.car_of(give["car"])
        usage = self.usage_now(usage)
        unmet = self.give_unmet(ag, trk, c, ref, give["role"], usage, new, handed=True)
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_give", ref=ref, role=ROLE_RU.get(give["role"], give["role"])),
            "depot2 agents next %s" % aid,  # noqa: UP031
            error=AgentError,
        )
        self._book(ag, self.reading(ag), "agents next", key="agents.booked_part")
        w = self._open(ag, give["car"], give["role"], "next", usage, passed, why)
        if new or arrived:
            ag["queue"] = [x for x in todo if x is not give]
        reopened = self._reopen(ag)
        self._save(
            "next",
            ag,
            give=give["car"],
            role=give["role"],
            handed=was,
            arrived=arrived or None,
            usage=usage,
            reopened=reopened,
            booked=ag.get("booked"),
            forced=w.get("forced"),
            why=w.get("why"),
            gates=passed,
        )
        return ag, was, self.say(ag, ref, c, give["role"], "next" if new else "tail")

    def role(self, aid, role, usage=None, by=None, force=False, why=None):
        """The same run, the same car (the one in its hands; a finished run: its last), a new role — a sketch, then its
        build. The gates of that role: on the locomotive a start's (a build goes into a slot first), on a car of its
        queue a given car's (give_unmet); and the context ceiling. Returns (the run, the role before, the text for the
        orchestrator's message).
        """
        if role not in ROLES:
            raise AgentError("a role is one of %s" % ", ".join(ROLES))  # noqa: UP031
        self.settle(by="agents role")
        ag = self.get(aid)
        self._may_give(ag)
        self._not_paused(ag, "role")
        w0 = hands(ag) or windows_of(ag)[-1]
        if w0["role"] == role:
            raise AgentError("%s has %s as %s already" % (aid, w0["car"], ROLE_RU[role]))  # noqa: UP031
        trk, c, ref = self.car_of(w0["car"])
        lead = w0["car"] == ag["car"]
        usage = self.usage_now(usage)
        if lead:
            unmet, to_slot = self.start_unmet(trk, c, ref, role, usage, me=ag)
            unmet["context"] = self.ctx_unmet(ag)
        else:
            unmet, to_slot = self.give_unmet(ag, trk, c, ref, role, usage, True), False
        passed = gates.check(
            unmet,
            force,
            why,
            ref,
            t("agents.target_role", id=aid, role=ROLE_RU[role]),
            "depot2 agents role %s %s" % (aid, role),  # noqa: UP031
            error=AgentError,
        )
        if to_slot:  # its own gate again, with what --force passed (the stage's history row says forced)
            _, msgs = self.tracks.car_stack(ref, start=True, force=force and bool(passed), why=why)
            self.lines += self.tracks.stack.notes + msgs
        self._book(ag, self.reading(ag), "agents role", key="agents.booked_part")
        w = self._open(ag, w0["car"], role, "role", usage, passed, why)
        if lead:  # its stack object (a build's slot), its run's folder and worktree, as a start of that role gives them
            ag["st"] = c.get("st")
            self.files_made = self.run_folder(ag, c)
            self.worktree_made = self.make_worktree(ag, c, role)
        reopened = self._reopen(ag)
        self._save(
            "role",
            ag,
            give=w0["car"],
            role=role,
            was=w0["role"],
            usage=usage,
            reopened=reopened,
            st=ag.get("st"),
            files=ag.get("files") if lead else None,
            worktree=ag.get("worktree") if lead else None,
            booked=ag.get("booked"),
            forced=w.get("forced"),
            why=w.get("why"),
            gates=passed,
        )
        return ag, w0["role"], self.say(ag, w0["car"], c, role, "role")

    def set_usage(self, aid, usage, why, by=None):
        """`agents set ag-N --usage X --why`: the window at the run's start corrected on its record (a reading typed
        wrong); its history row keeps the one before. Returns (the run, the window before).
        """
        if not (why or "").strip():
            raise AgentError("agents set needs a reason: --why «…»")
        self.settle(by="agents set")
        ag = self.get(aid)
        was = ag.get("usage")
        ag["usage"] = usage
        self._save("set", ag, usage=usage, was=was, why=why.strip(), by=(by or t("agents.by_orchestrator")).strip())
        return ag, was

    # --- a pause; the rest of a locomotive handed to another run --------------------------------------------------

    def pause(self, aid, why, by=None):
        """The run gets nothing until `agents resume`: it brings the car in its hands to a commit, pushes it and hands
        back (the orchestrator's message, when it has not handed back yet); its record stays live and its slot its own
        (a hand-back at its pause is no end: `waits`). Returns (the run, whether it works now — the message is sent —,
        the text of that message).
        """
        if not (why or "").strip():
            raise AgentError("agents pause needs a reason: --why «…»")
        self.settle(by="agents pause")
        ag = self.get(aid)
        self._may_give(ag)
        if ag.get("state") != "live":
            raise AgentError("%s is %s: nothing to pause" % (aid, STATE_RU.get(ag.get("state"), ag.get("state"))))  # noqa: UP031
        if ag.get("paused"):
            raise AgentError("%s is paused already (%s): depot2 agents resume %s" % (aid, ag["paused"]["why"], aid))  # noqa: UP031
        rd = self.reading(ag)
        h = hands(ag)
        ag["paused"] = {"ts": now_iso(), "why": why.strip(), "by": (by or t("agents.by_orchestrator")).strip()}
        works = rd is not None and not rd["finished"]
        self._save("pause", ag, give=h["car"], why=ag["paused"]["why"], by=ag["paused"]["by"], works=works)
        return ag, works, t("agents.say_pause", ref=h["car"], title=self._title(h["car"]), why=ag["paused"]["why"])

    def resume(self, aid, usage=None, by=None, force=False, why=None):
        """A paused run gets its work again — the car in its hands — through the gates of `agents next` (give_unmet:
        the usage window, the context ceiling; a car of its queue in its hands: its role and DoR, one live run, one
        branch). Its turns so far booked. Returns (the run, its pause, the text for the orchestrator's message).
        """
        self.settle(by="agents resume")
        ag = self.get(aid)
        self._may_give(ag)
        if not ag.get("paused"):
            raise AgentError("%s is not paused (depot2 agents pause %s --why «…»)" % (aid, aid))  # noqa: UP031
        h = hands(ag)
        trk, c, ref = self.car_of(h["car"])
        usage = self.usage_now(usage)
        unmet = self.give_unmet(ag, trk, c, ref, h["role"], usage, h["car"] != ag["car"])
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_resume", ref=ref, role=ROLE_RU.get(h["role"], h["role"])),
            "depot2 agents resume %s" % aid,  # noqa: UP031
            error=AgentError,
        )
        self._book(ag, self.reading(ag), "agents resume", key="agents.booked_part")
        p = ag.pop("paused")
        who = (by or t("agents.by_orchestrator")).strip()
        ag["resumed"] = {"ts": now_iso(), "by": who}
        if usage is not None:
            ag["resumed"]["usage"] = usage
        if passed:
            ag["resumed"].update(forced=True, why=why.strip(), gates=passed)
        self._save(
            "resume",
            ag,
            give=h["car"],
            paused=p,
            usage=usage,
            by=who,
            booked=ag.get("booked"),
            forced=ag["resumed"].get("forced"),
            why=ag["resumed"].get("why"),
            gates=passed,
        )
        return ag, p, self.say(ag, ref, c, h["role"], "resume")

    def hand(self, aid, why, to=None, usage=None, by=None, handed=False, force=False):
        """The rest of the run's locomotive to another run, whole (a started car leaves a run no other way: its commits
        are on the run's branch): a new record on the same locomotive — its branch and PR, its stack object (its slot),
        its run's folder, its model — with the cars handed in (the old record's windows, each marked with the run that
        had it), the car in its hands (or, `handed` — `--next` —, that car handed in and the next one, as `agents next`
        gives it) and the rest of its queue. The new record is for a fresh agent, attached later; or, `to`, it takes the
        run of that record — over (finished or stopped) and resting — from the turn it booked up to (`run_from`).
        Gates (soft), give_unmet's: the usage window, the ceiling on the run that takes it, a car of the queue its role
        and DoR, one live run, one branch; and the old run rests (else it still works on the branch). The old record is
        stopped, its turns booked, its window closed. Returns (the old run, the new record, «the hand-over»: the text
        for the run that takes it).
        """
        if not (why or "").strip():
            raise AgentError("agents hand needs a reason: --why «…»")
        why = why.strip()
        self.settle(by="agents hand")
        ag = self.get(aid)
        self._may_give(ag)
        if ag.get("state") != "live":
            raise AgentError(
                "%s is %s: nothing to hand — a new run on its locomotive: depot2 agents start %s --role R"  # noqa: UP031
                % (aid, STATE_RU.get(ag.get("state"), ag.get("state")), ag["car"])
            )
        h = hands(ag)
        q = list(ag.get("queue") or [])
        if not handed:
            give, rest = {"car": h["car"], "role": h["role"]}, q
        elif q:
            give, rest = q[0], q[1:]
        elif h["car"] != ag["car"]:
            give, rest = {"car": ag["car"], "role": lead_role(ag)}, []
        else:
            raise AgentError(
                "nothing to hand with --next: the queue of %s is empty and its locomotive %s is in its "  # noqa: UP031
                "hands (without --next it goes over in the hands)" % (aid, ag["car"])
            )
        trk, c, ref = self.car_of(give["car"])
        other = self._taker(ag, to) if to else None
        usage = self.usage_now(usage)
        unmet = {
            "role": [],
            "DoR": [],
            "window": self.window_unmet(usage),
            "context": self.ctx_unmet(other, to=True) if other is not None else [],
            "agent": [],
            "branch": [],
        }
        if give["car"] != ag["car"]:  # a car of its queue in the hands: as agents next gives it
            unmet.update(self.role_unmet(trk, c, ref, give["role"]))
            unmet["agent"] = self.agent_unmet(ref, ag)
            unmet["branch"] = self.branch_unmet(ag, ref, c)
        rd = self.reading(ag)
        if rd is not None and not self.rests(rd):
            unmet["agent"].append(t("agents.hand_works", id=aid, at=_hm(rd["last_at"])))
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_hand", ref=ag["car"], to=other["id"] if other else t("agents.fresh")),
            "depot2 agents hand %s%s%s" % (aid, " --to " + other["id"] if other else "", " --next" if handed else ""),  # noqa: UP031
            error=AgentError,
        )
        ts, who, nid = now_iso(), (by or t("agents.by_orchestrator")).strip(), "ag-%04d" % int(self.data["next"])  # noqa: UP031
        ag["state"] = "stopped"
        ag["stopped"] = {"ts": ts, "why": why, "by": who, "hand_to": nid}
        ag.pop("paused", None)
        self._book(ag, rd, "agents hand", key="agents.booked_handed")
        if hands(ag) is not None:  # --next: handed in; else it goes over in the hands (window_handed)
            self._windows(ag)[-1]["handed"] = bool(handed)
        self._close(ag, ts)
        w = {"car": give["car"], "role": give["role"], "from": ts, "to": None, "by": "hand"}
        if usage is not None:
            w["usage"] = usage
        if passed:
            w.update(forced=True, why=why, gates=passed)
        nag = {
            "id": nid,
            "car": ag["car"],
            "role": give["role"],
            "by": who,
            "started": ts,
            "state": "live",
            "usage": usage,
            "stop_at": float(self.cfg["usage"]["stop_at"]),
            "st": ag.get("st"),
            "windows": [dict(x, agent=x.get("agent") or aid) for x in windows_of(ag)] + [w],
            "queue": [dict(x) for x in rest],
            "hand_from": {"agent": aid, "why": why},
        }
        if passed:
            nag.update(forced=True, why=why, gates=passed)
        for k in ("model", "effort", "files", "worktree"):
            if ag.get(k):
                nag[k] = ag[k]
        if nag.get("files"):  # the same run's folder (made again when it is gone)
            from . import artifacts

            self.files_made = artifacts.ensure(self.cfg, nag["files"])
        else:
            with contextlib.suppress(ValueError):
                self.files_made = self.run_folder(nag, self.tracks.car(ag["car"])[1])
        from . import rules

        self.rules_named = rules.named(self.cfg)
        if self.rules_named[0]:
            nag["rules"] = list(self.rules_named[0])
        n = None
        if other is not None:
            n = self.booked_n(other)
            up = other.get("booked_upto") or {}
            nag.update(
                agent_id=other["agent_id"],
                transcript=other["transcript"],
                attached=ts,
                run_from={"agent": other["id"], "n": n},
                booked_upto={"n": n, "at": up.get("at"), "bytes": up.get("bytes")},
            )
            other["run_to"] = nid
            self.lines.append(t("agents.hand_took", id=nid, other=other["id"], state=STATE_RU[other["state"]], n=n))
        self.data["next"] = int(self.data["next"]) + 1
        self.data["agents"].append(nag)
        self._save(
            "hand",
            ag,
            to=nid,
            give=give["car"],
            why=why,
            by=who,
            next=handed or None,
            booked=ag.get("booked"),
            upto=ag.get("booked_upto"),
        )
        if other is not None:
            self._save("pass", other, to=nid, n=n)
        self._save(
            "hand",
            nag,
            why=why,
            by=who,
            give=give["car"],
            role=give["role"],
            usage=usage,
            st=nag["st"],
            queue=[x["car"] for x in rest] or None,
            took=other["id"] if other else None,
            n=n,
            files=nag.get("files"),
            rules=nag.get("rules"),
            model=nag.get("model"),
            effort=nag.get("effort"),
            forced=nag.get("forced"),
            gates=passed,
            **{"from": aid},
        )
        return ag, nag, self.hand_text(ag, nag, c, ref, handed)

    def _taker(self, ag, to):
        """`agents hand --to`: the record whose run takes the rest — another one, over (finished or stopped), attached,
        its run not passed on yet and resting; else AgentError.
        """
        other = self.get(str(to).strip())
        if other is ag:
            raise AgentError("--to is another agent's record, not %s itself" % ag["id"])  # noqa: UP031
        if other.get("run_to"):
            raise AgentError("%s passed its run on to %s: --to %s" % (other["id"], other["run_to"], other["run_to"]))  # noqa: UP031
        if other.get("state") not in ("finished", "stopped"):
            raise AgentError(
                "%s is live, with work of its own: --to takes the run of a record that is over (finished "  # noqa: UP031
                "or stopped)" % other["id"]
            )
        if not other.get("agent_id"):
            raise AgentError("%s has no run: it was never attached" % other["id"])  # noqa: UP031
        rd = self.reading(other)
        if rd is None:
            raise AgentError("%s: its transcript is not found (%s)" % (other["id"], other.get("transcript")))  # noqa: UP031
        if not self.rests(rd):
            raise AgentError(
                "the run of %s works now (its last line %s): it takes the rest when it rests"  # noqa: UP031
                % (other["id"], _hm(rd["last_at"]))
            )
        return other

    def _title(self, ref):
        try:
            return self.tracks.car(ref)[1].get("title") or ""
        except ValueError:
            return ""

    def _item(self, ref, role):
        return t("agents.hand_item", ref=ref, title=self._title(ref), role=ROLE_RU.get(role, role))

    def hand_text(self, old, nag, c, ref, handed):
        """«The hand-over»: what the run that takes a locomotive's rest is told — the locomotive, its brief, its branch
        and PR, the run's folder; the cars handed in (their commits on the branch, each with its ref in its title); the
        car in its hands now; the rest of the queue and the locomotive's tail; how to go on.
        """
        lead = nag["car"]
        try:
            lc = self.tracks.car(lead)[1]
        except ValueError:
            lc = {}
        b, pr = self.branch_of(lc) if lc else (None, None)
        w = nag["windows"][-1]
        L = [t("agents.hand_head", lead=lead, title=lc.get("title") or "", id=old["id"], why=nag["hand_from"]["why"])]
        if lc.get("brief"):
            L.append(t("agents.hand_brief", path=lc["brief"]))
        L.append(t("agents.hand_branch", branch=b or "—", pr=" · PR #%s" % pr if pr else ""))  # noqa: UP031
        if nag.get("files"):
            L.append(t("agents.hand_files", folder=self.files_made[0] or nag["files"]))
        if nag.get("worktree"):
            L.append(t("agents.hand_worktree", path=nag["worktree"]))
        done = []
        for x in nag["windows"][:-1]:
            if x["car"] != lead and (handed or x["car"] != w["car"]) and x["car"] not in [d[0] for d in done]:
                done.append((x["car"], x["role"]))
        self.hand_done = [r for r, _ in done]
        L.append(
            t("agents.hand_done", cars=", ".join(self._item(r, ro) for r, ro in done))
            if done
            else t("agents.hand_done_none")
        )
        brief = t("agents.say_brief", path=c["brief"]) if c.get("brief") and c["brief"] != lc.get("brief") else ""
        key = "agents.hand_on" if not handed else "agents.hand_next" if w["car"] != lead else "agents.hand_tail"
        L.append(t(key, car=self._item(ref, w["role"]), brief=brief, id=old["id"]))
        rest = [self._item(x["car"], x["role"]) for x in nag["queue"]]
        if rest or w["car"] != lead:
            L.append(t("agents.hand_rest", cars=", ".join([*rest, t("agents.hand_lead_tail", lead=lead)])))
        L.append(t("agents.hand_how"))
        return "\n".join(L)

    def _open(self, ag, ref, role, cmd, usage, passed, why):
        """The window in the run's hands closed now, and a new one opened: `ref` in `role`."""
        at = now_iso()
        self._close(ag, at)
        w = {"car": ref, "role": role, "from": at, "to": None, "by": cmd}
        if usage is not None:
            w["usage"] = usage
        if passed:
            w.update(forced=True, why=why.strip(), gates=passed)
        self._windows(ag).append(w)
        ag["role"] = role
        return w

    def say(self, ag, ref, c, role, kind):
        """What the orchestrator sends the run (its message, SendMessage): the car given, its brief, what to do at its
        end. kind: next (a car of its queue), tail (its locomotive again), role (the same car, a new role).
        """
        brief = t("agents.say_brief", path=c["brief"]) if c.get("brief") else ""
        left = len(ag.get("queue") or [])
        return t(
            "agents.say_" + kind,
            ref=ref,
            title=c.get("title") or "",
            role=ROLE_RU.get(role, role),
            brief=brief,
            left=left,
            lead=ag["car"],
        )

    # --- the tables ------------------------------------------------------------------------------------------------

    def views(self, include_all=False, now=None):
        """The agents as the tables show them. Without include_all only the live ones and those over, not settled
        (`unsettled`), and only their transcripts are read: one whose record says finished or stopped is not live
        (is_live), so its log is never opened (a depot with hundreds of finished runs would read every one of them on
        each listing).
        """
        ags = (
            self.data["agents"]
            if include_all
            else [a for a in self.data["agents"] if a.get("state") not in ("finished", "stopped")]
        )
        out = [self.view(a, now) for a in ags]
        return out if include_all else [v for v in out if v["live"] or v["unsettled"]]

    def md(self, include_all=False, now=None):
        rows = self.views(include_all, now)
        L = [t("agents.heading"), ""]
        if not rows:
            L.append(t("agents.none") if include_all else t("agents.none_live"))
        else:
            L.append(t("agents.table"))
            L.append("|---|---|---|---|---|---|---|---|---|---|")
            for v in rows:
                L.append(
                    "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                        v["id"],
                        _cell(car_cell(v)),
                        v["role_ru"],
                        _cell(v["by"]),
                        _when(v["started"], now),
                        _cell(v["state_text"] + (" · " + t("agents.forced_mark") if v.get("forced") else "")),
                        v["turns"] if v["turns"] is not None else "—",
                        v["spent_text"],
                        _cell(action_text(v["last_action"])),
                        _cell(slot_text(v["slot"])),
                    )
                )
        L.append("")
        L.append(t("agents.legend", means=state_means()))
        return "\n".join(L) + "\n"

    def show_md(self, aid, now=None):
        v = self.view(self.get(aid), now)
        L = ["## {} — {}, {}".format(v["id"], v["role_ru"], v["car"]), ""]
        L.append(
            t(
                "agents.show_who_usage",
                by=v["by"],
                at=_when(v["started"], now),
                usage=_pct(v["usage"]),
                stop=_pct(v["stop_at"]),
            )
            if v.get("usage") is not None
            else t("agents.show_who", by=v["by"], at=_when(v["started"], now))
        )
        if v.get("forced"):
            L.append(t("agents.show_forced", why=v.get("why"), gates=gates.gates_text(v.get("gates"))))
        L.append(t("agents.show_state", text=v["state_text"]))
        if v.get("agent_id"):
            L.append(
                t("agents.show_agent", agent=v["agent_id"], path=v["transcript"])
                + (
                    (", {} {}".format(v.get("model") or "", v.get("effort") or "")).rstrip(", ")
                    if v.get("model")
                    else ""
                )
            )
        turns = v["turns"] if v["turns"] is not None else "—"
        if v.get("unbooked_turns") and v.get("booked"):  # turns after the booking, not booked yet: a run resumed
            # after its hand-back, or one over and not settled (`unsettled`: its state line says how much)
            L.append(
                t(
                    "agents.show_turns_part",
                    turns=turns,
                    spent=v["spent_text"],
                    booked=v["booked_text"],
                    n=v["unbooked_turns"],
                    left=v["unbooked_text"],
                )
            )
        else:
            L.append(
                t(
                    "agents.show_turns_booked" if v.get("booked") else "agents.show_turns",
                    turns=turns,
                    spent=v["spent_text"],
                )
            )
        if v.get("ctx") is not None:
            L.append(
                t(
                    "agents.show_ctx_cap" if v.get("ctx_ceiling") else "agents.show_ctx",
                    now=v["ctx_text"],
                    max=v["ctx_max_text"],
                    cap=v["ctx_ceiling_text"],
                )
            )
        if len(v["windows"]) > 1 or v["queue"]:
            L.append(t("agents.show_queue", lead=v["car"], items=queue_text(v)))
        if v.get("paused"):
            L.append(
                t(
                    "agents.show_paused",
                    at=_when(v["paused"]["ts"], now),
                    why=v["paused"]["why"],
                    by=v["paused"]["by"],
                    id=v["id"],
                )
            )
        if v.get("hand_from"):
            L.append(t("agents.show_hand_from", other=v["hand_from"]["agent"], why=v["hand_from"]["why"]))
        if (v.get("stopped") or {}).get("hand_to"):
            L.append(t("agents.show_hand_to", to=v["stopped"]["hand_to"]))
        if v.get("run_from"):
            L.append(t("agents.show_took", other=v["run_from"]["agent"], n=v["run_from"]["n"]))
        if v.get("run_to"):
            L.append(t("agents.show_passed", to=v["run_to"]))
        if v["slot"]:
            L.append(t("agents.show_stack", slot=slot_text(v["slot"])))
        if v.get("files"):
            L.append(t("agents.show_files", folder=v["files"]))
        if v.get("worktree"):
            L.append(t("agents.show_worktree", path=v["worktree"]))
        if v.get("rules"):
            L.append(t("agents.show_rules", paths=", ".join(v["rules"])))
        if v["actions"]:
            L.append("")
            L.append(t("agents.show_actions", n=len(v["actions"]), total=v.get("actions_n")))
            for x in v["actions"]:
                L.append("- {} {}".format(_hm(x.get("at")), action_text(x)))
        return "\n".join(L) + "\n"

    def to_json(self, include_all=False, now=None):
        return {
            "v": 1,
            "generated": now_iso(),
            "all": bool(include_all),
            "silent_min": self.cfg["agents"]["silent_min"],
            "stop_at": self.cfg["usage"]["stop_at"],
            "ctx_max": self.cfg["agents"].get("ctx_max"),
            "ctx_max_text": ctx_text(self.cfg["agents"].get("ctx_max")),
            "roles": [{"role": r, "ru": ROLE_RU[r]} for r in ROLES],
            "agents": self.views(include_all, now),
        }


def live_by_object(state, cfg, places):
    """{st: the newest live agent on that object's car, short} for `stack --json` (places: Stack.car_places()).
    Read only: a finished one is booked by `agents settle` or the next `agents` command that writes.
    """
    if not state.path_exists(state.path("agents.json")):
        return {}
    ags = Agents(state, cfg)
    by_car = {}
    for a in ags.data["agents"]:
        if a.get("state") == "live":
            by_car[a["car"]] = a  # the newest wins
    out = {}
    for st, pl in places.items():
        a = by_car.get(pl.get("car"))
        if a is None:
            continue
        rd = ags.reading(a)
        if not ags.is_live(a, rd):
            continue
        state_, words = ags.status(a, rd)
        acts = (rd or {}).get("actions") or []
        out[st] = {
            "id": a["id"],
            "role": a["role"],
            "role_ru": ROLE_RU.get(a["role"], a["role"]),
            "state": state_,
            "state_ru": STATE_RU[state_],
            "state_text": words,
            "turns": (rd or {}).get("turns"),
            "spent_mtok": (rd or {}).get("mtok"),
            "last_action": acts[-1] if acts else None,
            "last_at": (rd or {}).get("last_at"),
        }
    return out


def booked_by_car(ag):
    """What the run booked, by car: {ref: MTok}. A booking from before `by_car` was all its car's."""
    b = ag.get("booked") or {}
    if b.get("by_car") is not None:
        return dict(b["by_car"])
    return {ag["car"]: b["mtok"]} if b.get("mtok") is not None else {}


def car_ctx(c, aid, rd, turns=None):
    """A car's context, from a reading of one of its runs (`ctx` on the car): the largest of any turn booked on it
    (`max`, `max_by`: the run) and the newest booked turn's (`last`, `last_by`, `last_at`). turns: the turns of the
    reading booked on this car (a run with several cars); default: all of them.
    """
    per = turns if turns is not None else rd.get("per_turn") or []
    if not per:
        return
    top = max(x["ctx"] for x in per)
    cx = dict(c.get("ctx") or {})
    if top > (cx.get("max") or 0):
        cx.update(max=top, max_by=aid)
    at, prev = parse_ts(per[-1]["at"]), parse_ts(cx.get("last_at"))
    if prev is None or (at is not None and at >= prev):
        cx.update(last=per[-1]["ctx"], last_by=aid, last_at=per[-1]["at"])
    c["ctx"] = cx


def ctx_text(n):
    """A context in tokens -> thousands, in the run's language (agents.ctx_k); None -> «—»."""
    return t("agents.ctx_k", k=round(n / 1000.0)) if n is not None else "—"


def ctx_part_text(n, cap):
    """A context's share of the ceiling (agents.ctx_max) in whole percent, in the run's language (agents.ctx_part): the
    words inside the web view's ring; no context or no ceiling -> None.
    """
    if n is None or not cap:
        return None
    return t("agents.ctx_part", pct=round(100.0 * n / cap))


def car_cell(v):
    """The agents table's car: the locomotive, ▶ the car in its hands when it is another one, ○ n: its queue."""
    out = v["car"]
    h = v.get("hands")
    if h and h["car"] != v["car"]:
        out += " ▶ " + h["car"]
    if v.get("queue"):
        out += " ○ %d" % len(v["queue"])  # noqa: UP031
    return out


def queue_text(v):
    """A run's windows in order — ✓ handed in (window_handed), ▶ in its hands, ○ stopped or ended mid-work — then ○
    its queue; a window another run had (taken over by `agents hand`) names it; a car's spend by this run at its last
    window (the view's `by_car_text`).
    """
    by_car = v.get("by_car_text") or {}
    ws, h = v["windows"], v.get("hands")
    last = {w["car"]: i for i, w in enumerate(ws)}
    items = []
    for i, w in enumerate(ws):
        spent = by_car.get(w["car"]) if last[w["car"]] == i else None
        sign = "▶" if h is not None and i == len(ws) - 1 else "✓" if window_handed(v, i) else "○"
        items.append(
            "%s %s (%s%s%s)"  # noqa: UP031
            % (
                sign,
                w["car"],
                ROLE_RU.get(w["role"], w["role"]),
                ", " + w["agent"] if w.get("agent") and w["agent"] != v["id"] else "",
                ", " + spent if spent is not None else "",
            )
        )
    items += ["○ %s (%s)" % (x["car"], ROLE_RU.get(x["role"], x["role"])) for x in v.get("queue") or []]  # noqa: UP031
    return " · ".join(items)


def action_text(act):
    if not act:
        return "—"
    return "{}: {}".format(act["name"], act["arg"]) if act.get("arg") else act["name"]


def agent_cell(a):
    if not a:
        return ""
    last = a.get("last_action")
    if last:
        return t(
            "agents.cell_last",
            id=a["id"],
            role=a["role_ru"],
            state=a["state_text"],
            action=action_text(last),
            at=_hm(last.get("at")),
        )
    return t("agents.cell", id=a["id"], role=a["role_ru"], state=a["state_text"])


def slot_text(slot):
    if not slot:
        return "—"
    where = t("agents.where_queue") if slot["where"] == "queue" else slot["where"]
    return "{} {}".format(slot["n"] or where, slot["object"])


def _hm(iso):
    d = parse_ts(iso)
    return d.astimezone().strftime("%H:%M") if d else "--:--"


def _when(iso, now=None):
    from .stack import age_ru

    d = parse_ts(iso)
    if d is None:
        return "—"
    return "{} ({})".format(d.astimezone().strftime("%Y-%m-%d %H:%M"), age_ru(d.isoformat(), now))


def _cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ")
