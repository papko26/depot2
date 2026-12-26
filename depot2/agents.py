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

Here: a run's record, its reading, its spend and its start (`class Agents`). Its parts: agentsbase.py (the roles and
states, the run's log, its windows), agentsqueue.py (its queue), agentshand.py (a pause, a hand-over), agentstables.py
(the tables).
"""

import collections
import contextlib
import datetime
import os
import re

from . import artifacts, effort, gates, i18n
from .agentsbase import (
    GIVEN,
    RE_AGENT_ID,
    ROLE_LABELS,
    ROLE_STAGES,
    ROLES,
    SCHEMA,
    STATE_LABELS,
    WORKTREE_ROLES,
    AgentError,
    _pct,
    _tilde,
    cars_of,
    find_transcript,
    handed_in,
    hands,
    parse_ts,
    parse_usage,  # noqa: F401 (cli.py and the tests import it from here)
    read_transcript,
    read_usage,
    turn_windows,
    windows_of,
    work_first,
)
from .agentshand import HandMixin
from .agentsqueue import QueueMixin
from .agentstables import (
    TablesMixin,
    _hm,
    agent_cell,  # noqa: F401 (stack.py imports it from here)
    booked_by_car,
    car_ctx,
    ctx_part_text,
    ctx_text,
)
from .i18n import t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .store import now_iso

# --- the agents ----------------------------------------------------------------------------------------------------


class Agents(QueueMixin, HandMixin, TablesMixin):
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
        self.rules_named: tuple[list, list] = ([], [])  # start: the builders' rules handed on, and those not with why
        self.rules_given: list = []  # start: the rules handed on, [(path, version in the database, refusal's words)]
        self.brief_given = (
            None  # start: the car's brief handed on, (ref, path, version in the database, the refusal's words), or None
        )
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
        raise AgentError(t("agents.no_agent", id=aid))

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
        (`tail_due`) or the car the depot gave it after that hand-back (`given`). One rule for a single car and a
        locomotive: a run whose queue holds only cars that arrived (with its locomotive — built in its one PR — or on
        their own) has nothing to get, and its settle finishes it; `agents carry` and `agents next` still give it a car
        (it reopens). A run its user stopped does not wait.
        """
        if rd is None or not rd["finished"] or rd["stopped_by_user"]:
            return False
        if ag.get("paused"):  # it handed back at its pause: it keeps its slot and waits for `agents resume`
            return True
        return bool(self.todo(ag)) or self.tail_due(ag) or self.given(ag, rd)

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

    def waiting_text(self, ag, rd):
        h = hands(ag)
        if self.given(ag, rd):
            at, by = self.given_at(ag)
            return t("agents.st_given", car=h["car"], at=_hm(at.isoformat()), by=by)
        was = (h or windows_of(ag)[-1])["car"]
        q = self.todo(ag)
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
                STATE_LABELS["unattached"]
                if not ag.get("transcript")
                else STATE_LABELS["lost"]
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
            was = t("agents.st_finished_by_user") if rd["stopped_by_user"] else STATE_LABELS["finished"]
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
        return "working", STATE_LABELS["working"]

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
            state_ru=STATE_LABELS[state],
            state_text=words,
            live=self.is_live(ag, rd),
            role_ru=ROLE_LABELS.get(ag["role"], ag["role"]),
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
                self._files_in(ag)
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

    def _files_in(self, ag):
        """The run leaves its folder — it is over (`finish`, `agents stop`), or a new role gives it another (`agents
        role`): the text files of the folder (artifacts.py) enter the database, or enter again when they changed. A file
        that cannot be taken is left as it is (`texts sync` says it); the run never waits for it.
        """
        if ag.get("files") and self.state.is_sqlite:
            with contextlib.suppress(OSError):
                artifacts.import_folder(self.state, self.cfg, ag["files"])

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
                raise AgentError(i18n.t("agents.stack_no_car", ref=ref))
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
                        t("agents.role_build_stage", role=ROLE_LABELS[role], stage=stage_labels.stage_name(stage))
                    )
                else:
                    obj = stk.get(c["st"]) if c.get("st") and stk._dep_open(c["st"]) else None
                    unmet.update(tr.build_unmet(trk, c, obj, tr.parked(c)))
        elif role == "docs":  # the stage holds the build's slot (railway/cars): the agent works there, takes none
            if stage != "docs":
                unmet["role"].append(
                    t(
                        "agents.role_docs_stage",
                        role=ROLE_LABELS[role],
                        stage=stage_labels.stage_name(stage),
                        docs=stage_labels.stage_name("docs"),
                        ref=ref,
                    )
                )
            elif not in_slot:  # only a forced `car stage` leaves it there out of a slot
                unmet["role"].append(
                    t(
                        "agents.role_docs_slot",
                        role=ROLE_LABELS[role],
                        docs=stage_labels.stage_name("docs"),
                        st=c.get("st") or ref,
                        ref=ref,
                    )
                )
        elif role == "check":  # a fresh run at the stage «check», on a car with a PR (checks.py); it takes no slot
            unmet["role"] += self.check_unmet(c, ref, stage, me)
        elif stage not in ROLE_STAGES[role]:
            unmet["role"].append(
                t(
                    "agents.role_stages",
                    role=ROLE_LABELS[role],
                    stage=stage_labels.stage_name(stage),
                    stages=", ".join(f"«{stage_labels.stage_name(s)}»" for s in ROLE_STAGES[role]),
                )
            )
        unmet["window"] = self.window_unmet(usage)
        from .checks import beside

        aside = role == "check" and not unmet["role"] and beside(self.cfg)  # at its stage, its PR on the car
        unmet["agent"] = self.agent_unmet(ref, me, aside=aside)
        return unmet, to_slot

    def check_unmet(self, c, ref, stage, me=None):
        """The role `check`'s own gate: a new record (`agents start`, never a run's new role or a car in its queue), a
        car of its own (a pulled car is checked in its locomotive's check), at the stage «check», with a PR.
        """
        if me is not None:
            return [t("agents.check_own_run", ref=ref, cmd=i18n.command(f"agents start {ref} --role check"))]
        if c.get("in"):
            return [t("agents.check_rides", ref=ref, lead=c["in"])]
        out = []
        if stage != "check":
            out.append(
                t(
                    "agents.role_check_stage",
                    role=ROLE_LABELS["check"],
                    stage=stage_labels.stage_name(stage),
                    check=stage_labels.stage_name("check"),
                    ref=ref,
                )
            )
        if not self.branch_of(c)[1]:
            out.append(t("agents.check_no_pr", ref=ref))
        return out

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

    def agent_unmet(self, ref, me=None, moving=False, aside=False):
        """The gate «one live run per car»: every other live run that holds the car (on_car); one that has it only in
        its queue, not started, is left out when `moving` (`agents carry` moves it from there). aside: for the car's
        checker, the runs that work on it (checks.WORKERS) are no reason — another check, a sketch, a plan still are.
        """
        from .checks import WORKERS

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
            if aside and other["role"] in WORKERS:
                continue
            _, words = self.status(other, self.reading(other))
            out.append(
                t("agents.busy", id=other["id"], role=ROLE_LABELS.get(other["role"], other["role"]), words=words)
            )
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
        cmd = i18n.command("agents hand %s%s --usage N --why «…»" % (ag["id"], " --next" if handed else ""))  # noqa: UP031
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
                    t("agents.role_build_stage", role=ROLE_LABELS[role], stage=stage_labels.stage_name(stage))
                )
            else:
                obj = tr.stack.get(c["st"]) if c.get("st") and tr.stack._dep_open(c["st"]) else None
                out["DoR"] = tr.build_unmet(trk, c, obj, tr.parked(c))["DoR"]
        elif role == "docs":
            if stage != "docs":
                out["role"].append(
                    t(
                        "agents.role_docs_stage",
                        role=ROLE_LABELS[role],
                        stage=stage_labels.stage_name(stage),
                        docs=stage_labels.stage_name("docs"),
                        ref=ref,
                    )
                )
        elif role == "check":  # a check is a run of its own (`agents start`), never a car given to a run
            out["role"] += self.check_unmet(c, ref, stage, me=True)
        elif stage not in ROLE_STAGES[role]:
            out["role"].append(
                t(
                    "agents.role_stages",
                    role=ROLE_LABELS[role],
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
            raise AgentError(t("agents.role_one_of", roles=", ".join(ROLES)))
        self.settle(by="agents start")  # an agent that finished meanwhile no longer holds the car
        trk, c, ref = self.car_of(ref)
        usage = self.usage_now(usage)
        unmet, to_slot = self.start_unmet(trk, c, ref, role, usage)
        cmd = i18n.command(f"agents start {ref} --role {role}")
        passed = gates.check(unmet, force, why, ref, t("agents.target", role=ROLE_LABELS[role]), cmd, error=AgentError)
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
        self.check_given = None
        if role == "check":  # what it checks: the PR, its head and its own changes now (checks.py); no queue of cars
            from .checks import start_check

            ag["check"], body, warn = start_check(self.state, self.cfg, c, ref)
            self.lines += ["⚠ " + w for w in warn]
            self.check_given = body
        elif c.get("carries"):  # a locomotive: the cars it pulls are its run's queue, in order
            ag["queue"] = self.lead_queue(ag, c)
        self.files_made = self.run_folder(ag, c)
        self.worktree_made = self.make_worktree(ag, c, role)
        self.give_texts(ref, role)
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
            check={k: v for k, v in ag["check"].items() if k != "files"} if ag.get("check") else None,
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
            raise AgentError(t("agents.attach_live", id=aid, state=STATE_LABELS.get(ag.get("state"), ag.get("state"))))
        m = RE_AGENT_ID.match(str(agent_id or "").strip())
        if not m:
            raise AgentError(t("agents.run_id", id=repr(agent_id)))
        agent_id = m.group(1)
        if transcript:
            path = os.path.abspath(os.path.expanduser(transcript))
            if not os.path.isfile(path):
                raise AgentError(t("agents.no_file", path=transcript))
        else:
            path = find_transcript(self.cfg, agent_id)
        path = _tilde(path)
        if ag.get("agent_id") and (ag["agent_id"], ag.get("transcript")) != (agent_id, path):
            raise AgentError(t("agents.attached_already", id=aid, run=ag["agent_id"], path=ag.get("transcript")))
        if ag.get("agent_id"):
            return ag
        took = None
        for other in self.data["agents"]:
            if (
                other is not ag
                and ag["role"] == "check"
                and (other.get("agent_id") == agent_id or other.get("transcript") == path)
            ):
                raise AgentError(
                    t("agents.check_run_new", run=agent_id, id=other["id"], car=other["car"], ref=ag["car"])
                )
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
                t("agents.took", id=ag["id"], other=took["id"], state=STATE_LABELS[took["state"]], car=ag["car"], n=n)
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
            raise AgentError(t("agents.run_held_live", run=agent_id, id=other["id"]))
        if ag["car"] not in cars_of(other):
            raise AgentError(t("agents.run_held_car", run=agent_id, id=other["id"], car=other["car"], ref=ag["car"]))
        return other

    def stop(self, aid, why, by=None):
        """The orchestrator stopped it (or will): recorded; the spend so far booked on the car."""
        ag = self.get(aid)
        if not (why or "").strip():
            raise AgentError(t("agents.why_needed", cmd="agents stop"))
        if ag.get("state") != "live":
            raise AgentError(
                t("agents.state_already", id=aid, state=STATE_LABELS.get(ag.get("state"), ag.get("state")))
            )
        rd = self.reading(ag)
        if hands(ag) is not None:  # the car in its hands handed in before the stop, or stopped mid-work (window_handed)
            self._windows(ag)[-1]["handed"] = self.handed_back(ag, rd)
        ag["state"] = "stopped"
        ag["stopped"] = {"ts": now_iso(), "why": why.strip(), "by": (by or t("agents.by_orchestrator")).strip()}
        ag.pop("paused", None)  # its pause is in the history
        self._book(ag, rd, "agents stop", key="agents.booked_stopped")
        self._close(ag, ag["stopped"]["ts"])
        self._files_in(ag)
        self._save("stop", ag, why=why.strip(), by=ag["stopped"]["by"], booked=ag.get("booked"))
        return ag


def live_by_object(state, cfg, places):
    """{st: the newest live agent on that object's car, short; its checker only when no other lives there (work_first)}
    for `stack --json` (places: Stack.car_places()).
    Read only: a finished one is booked by `agents settle` or the next `agents` command that writes.
    """
    if not state.path_exists(state.path("agents.json")):
        return {}
    ags = Agents(state, cfg)
    by_car = {}
    for a in ags.data["agents"]:
        if a.get("state") == "live":
            by_car.setdefault(a["car"], {})[a["role"] == "check"] = a  # the newest wins, a checker beside it
    out = {}
    for st, pl in places.items():
        runs = [(a, ags.reading(a)) for a in work_first(by_car.get(pl.get("car"), {}).values())]
        a, rd = next(((a, rd) for a, rd in runs if ags.is_live(a, rd)), (None, None))
        if a is None:
            continue
        state_, words = ags.status(a, rd)
        acts = (rd or {}).get("actions") or []
        out[st] = {
            "id": a["id"],
            "role": a["role"],
            "role_ru": ROLE_LABELS.get(a["role"], a["role"]),
            "state": state_,
            "state_ru": STATE_LABELS[state_],
            "state_text": words,
            "turns": (rd or {}).get("turns"),
            "spent_mtok": (rd or {}).get("mtok"),
            "last_action": acts[-1] if acts else None,
            "last_at": (rd or {}).get("last_at"),
        }
    return out
