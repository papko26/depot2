"""The executors' runs, as the depot sees them: `agents start|attach|show|stop|list`.

The depot starts no run itself. The orchestrator asks it first (`agents start`: the gates — the role and the car's
stage, the usage window's stop, one live run per car), starts the run with its own executor, and links it to the run's
log (`agents attach`); the depot reads that log when asked (no daemon, through executors/) and books the spend on the
car by its turns: when the run is over, and again when a run resumed after its hand-back rests — each booking takes
only the turns after the last one booked (`booked_upto`), so nothing is booked twice and nothing is left out. The log's
turns also give the run's context: now (its last turn) and its peak, on the run and on its car.

agents.json          {"schema": 1, "next": n, "agents": [...]}: every run, in the order they started
agents-history.jsonl every change of a run ({"agent": ag-NNNN, "event": start|attach|finish|stop|book, ...})
"""

import collections
import datetime
import glob
import json
import os
import re

from . import effort, executors
from . import gates
from . import i18n
from . import stages
from .i18n import t
from .store import append_jsonl, now_iso, read_json, write_json


def parse_ts(text):
    """An ISO time, '…Z' too -> an aware datetime, or None."""
    if not isinstance(text, str) or not text:
        return None
    t = text.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    m = re.match(r"^(.*T\d\d:\d\d:\d\d)\.(\d+)(.*)$", t)
    if m:  # Python 3.8 takes 3 or 6 digits only
        t = "%s.%s%s" % (m.group(1), (m.group(2) + "000000")[:6], m.group(3))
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
STATES = ("working", "silent", "finished", "stopped", "unattached", "lost")
STATE_RU = i18n.Labels("agents.state", STATES)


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
    return "~" + path[len(home):] if home not in ("", "~", "/") and path.startswith(home + "/") else path


def parse_usage(text):
    """--usage 0.62 | 62 | 62% -> 0.62 (a share of the usage window)."""
    t = str(text).strip().replace(",", ".")
    pct = t.endswith("%")
    try:
        v = float(t.rstrip("%").strip())
    except ValueError:
        raise AgentError("--usage is the usage window's share: 0.62, 62 or 62%%, got %r" % text)
    if pct or v > 1:
        v = v / 100.0
    if not 0 <= v <= 1:
        raise AgentError("--usage is the usage window's share, 0–100 %%, got %r" % text)
    return v


def _pct(u):
    return ("%.1f" % (u * 100)).rstrip("0").rstrip(".") + " %"


# --- the agents ----------------------------------------------------------------------------------------------------

class Agents(object):
    def __init__(self, state, cfg, tracks=None):
        self.state = state
        self.cfg = cfg
        self.path = state.path("agents.json")
        self.history_path = state.path("agents-history.jsonl")
        self.data = read_json(self.path) or {"schema": SCHEMA, "next": 1, "agents": []}
        self._tracks = tracks
        self.lines = []  # what a command prints besides its table: the spend booked, the stack's lines
        self.files_made = (None, None)  # start: the run's folder for its files, or why it is not there (run_folder)
        self.rules_named = ([], [])  # start: the builders' rules shown, and those not with why (rules.named)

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
        raise AgentError("no agent %s (depot2 agents --all)" % aid)

    def _save(self, event, ag, **fields):
        write_json(self.path, self.data)
        self.state.touch(self.path)
        rec = {"ts": now_iso(), "event": event, "agent": ag["id"], "car": ag["car"]}
        rec.update({k: v for k, v in fields.items() if v is not None})
        append_jsonl(self.history_path, rec)
        self.state.touch(self.history_path)
        return rec

    # --- reading ---------------------------------------------------------------------------------------------------

    def reading(self, ag):
        return read_transcript(ag["transcript"], int(self.cfg["agents"]["tail"]), self.cfg) if ag.get("transcript") else None

    def status(self, ag, rd=None, now=None):
        """(state, words): working | silent | finished | stopped | unattached | lost."""
        if ag.get("state") == "stopped":
            s = ag.get("stopped") or {}
            return "stopped", t("agents.st_stopped", at=str(s.get("ts") or "")[:16].replace("T", " "),
                                why=s.get("why") or "")
        if ag.get("state") == "finished":
            return "finished", t("agents.st_finished_at", at=str(ag.get("finished") or "")[:16].replace("T", " "))
        if not ag.get("transcript"):
            return "unattached", t("agents.st_unattached", id=ag["id"])
        if rd is None:
            return "lost", t("agents.st_lost", path=ag["transcript"])
        if rd["finished"]:
            return "finished", t("agents.st_finished_by_user") if rd["stopped_by_user"] else STATE_RU["finished"]
        last = parse_ts(rd["last_at"])
        now = now or datetime.datetime.now().astimezone()
        mins = int((now - last).total_seconds() // 60) if last else None
        if mins is not None and mins >= float(self.cfg["agents"]["silent_min"]):
            from .stack import age_ru
            return "silent", t("agents.st_silent", age=age_ru(last.isoformat(), now))
        return "working", STATE_RU["working"]

    def is_live(self, ag, rd=None):
        """Not finished and not stopped: by its record, and by its transcript when it has one."""
        if ag.get("state") in ("finished", "stopped"):
            return False
        return not (rd or {}).get("finished")

    def view(self, ag, now=None, rd=None):
        """An agent as the tables and `--json` show it: its record, its state and what its transcript says now."""
        rd = rd if rd is not None else self.reading(ag)
        state, words = self.status(ag, rd, now)
        booked = ag.get("booked") or {}
        src = rd if rd is not None else booked  # what it spent: its log when read, else what was booked
        mtok, turns = src.get("mtok"), src.get("turns")
        _, left, left_mtok = self.new_turns(ag, rd) if rd is not None and booked else (0, [], None)
        acts = (rd or {}).get("actions") or []
        out = dict(ag)
        out.update(state=state, state_ru=STATE_RU[state], state_text=words, live=self.is_live(ag, rd),
                   role_ru=ROLE_RU.get(ag["role"], ag["role"]), turns=turns, spent_mtok=mtok,
                   spent_text=effort.fmt(mtok, self.cfg) if mtok is not None else "—",
                   booked_mtok=booked.get("mtok"), unbooked_mtok=left_mtok,
                   unbooked_turns=len(left) if booked else None, ctx=src.get("ctx"), ctx_max=src.get("ctx_max"),
                   last_action=acts[-1] if acts else None, last_at=(rd or {}).get("last_at"),
                   actions=acts, actions_n=(rd or {}).get("actions_n"), model=(rd or {}).get("model"),
                   effort=(rd or {}).get("effort"), slot=self.slot_of(ag))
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
        return [a for a in self.data["agents"] if a["car"] == ref and (not live or self.is_live(a, self.reading(a)))]

    # --- the spend on the car, by the turns not booked yet ------------------------------------------------------------

    def to_settle(self):
        """Something for `settle` to book, read without the state's lock (a reading command takes it only for that
        write): a live agent whose transcript says it finished, or a run booked before with new turns that rests
        (`grown`)."""
        for ag in self.data["agents"]:
            if ag.get("state") == "live":
                if ag.get("transcript") and (self.reading(ag) or {}).get("finished"):
                    return True
            elif self.grown(ag) is not None:
                return True
        return False

    def settle(self, by="agents"):
        """Every live agent whose transcript says it finished: finished, and its turns booked on its car; every run
        booked before whose transcript has new turns and rests (`grown`: resumed after its hand-back): those turns
        booked. One rule for every role and every end: a booking takes the turns after `booked_upto` and no other."""
        for ag in self.data["agents"]:
            if ag.get("state") == "live":
                rd = self.reading(ag) if ag.get("transcript") else None
                if rd is not None and rd["finished"]:
                    ag["state"] = "finished"
                    ag["finished"] = now_iso()
                    self._book(ag, rd, by)
                    self._save("finish", ag, booked=ag.get("booked"), upto=ag.get("booked_upto"))
            else:
                rd = self.grown(ag)
                if rd is None:
                    continue
                before = dict(ag["booked_upto"])
                self._book(ag, rd, by)
                if ag["booked_upto"] == before:  # lines but no turn: read up to here, once
                    ag["booked_upto"] = dict(before, bytes=rd.get("bytes"))
                self._save("book", ag, booked=ag.get("booked"), upto=ag["booked_upto"])

    def grown(self, ag, now=None):
        """A finished or stopped run, booked by its turns (`booked_upto`), whose transcript is longer than the bytes
        read at that booking and that rests — it says it finished, or its last line is agents.silent_min old: its
        reading; else None. A file no longer than those bytes is not opened. A booking from before `booked_upto` waits
        for `depot2 migrate`, which books what it left out once (`catch_up`)."""
        up = ag.get("booked_upto")
        if ag.get("state") not in ("finished", "stopped") or not up or not ag.get("transcript"):
            return None
        try:
            size = os.path.getsize(os.path.expanduser(ag["transcript"]))
        except OSError:
            return None
        if size <= int(up.get("bytes") or 0):
            return None
        rd = self.reading(ag)
        if rd is None or rd.get("bytes") == up.get("bytes") and rd["turns"] <= int(up["n"]) or not self.rests(rd, now):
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
        then — its `turns`; no booking — 0."""
        up = ag.get("booked_upto")
        if up:
            return int(up["n"])
        return int((ag.get("booked") or {}).get("turns") or 0)

    def new_turns(self, ag, rd):
        """(booked_n, the turns of the reading after it, their MTok): the sum up to the last turn less the sum up to
        the booked ones, each rounded as a whole booking rounds it — the bookings of a run add up to its log's MTok."""
        per = rd.get("per_turn") or []
        n0 = self.booked_n(ag)
        upto = lambda n: round(sum(x["mtok"] for x in per[:n]), 4)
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
        "car", "why"}], "mtok": the sum}."""
        tr = self.tracks
        why, by = t("migrate.spend_why"), by or t("migrate.spend_by")
        cars, skipped, hist, done, same = collections.OrderedDict(), [], [], [], 0
        for ag in self.data["agents"]:
            if ag.get("state") not in ("finished", "stopped") or ag.get("booked_upto"):
                continue
            rd = self.reading(ag) if ag.get("transcript") else None
            n0 = self.booked_n(ag)
            miss = (t("migrate.spend_no_log") if not ag.get("transcript") else
                    t("migrate.spend_lost", path=ag["transcript"]) if rd is None else
                    t("migrate.spend_empty") if not rd["turns"] else
                    t("migrate.spend_short", n=rd["turns"], booked=n0) if rd["turns"] < n0 else None)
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
        out = {"cars": rows, "skipped": skipped, "same": same, "agents": sum(len(r["agents"]) for r in rows),
               "mtok": round(sum(r["mtok"] for r in rows), 4)}
        if dry_run or not done:
            return out
        write_json(tr.path, tr.data)  # the cars first, then their rows; agents.json last: the gate of a rerun
        tr.state.touch(tr.path)
        for tid, row in hist:
            tr._hist("agent_spent", tid, **row)
        write_json(self.path, self.data)
        self.state.touch(self.path)
        for ag in done:
            append_jsonl(self.history_path, {"ts": now_iso(), "event": "book", "agent": ag["id"], "car": ag["car"],
                                             "booked": ag["booked"], "upto": ag["booked_upto"], "by": by, "why": why})
        append_jsonl(self.history_path, {"ts": now_iso(), "event": "migrate", "agent": None, "car": None, "by": by,
                                         "why": why, "agents": len(done), "booked": out["agents"], "mtok": out["mtok"],
                                         "skipped": [x["id"] for x in skipped] or None})
        self.state.touch(self.history_path)
        return out

    def _book(self, ag, rd, by, why=None, hist=None):
        """The agent's turns not booked yet, on its car: `spent_mtok` += their MTok, `transcript` = its file, the car's
        context (`car_ctx`); on the agent `booked` sums what is on the car, `booked_upto` is the last turn booked (its
        number, its time, the bytes read). Returns the MTok booked, or None: nothing new on a run booked before.
        hist: a list that takes the history row instead (a migration writes tracks.json once, then the rows)."""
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
        try:
            trk, c = tr.car(ag["car"])
        except ValueError as e:  # the car is gone: the turns are read, and the record says where they did not go
            lost = lost or {"turns": 0, "mtok": 0.0}
            ag["booked_upto"] = dict(upto, unbooked={"turns": lost["turns"] + len(new),
                                                     "mtok": round(lost["mtok"] + mtok, 4), "why": str(e)})
            self.lines.append("⚠ " + t("agents.no_car", id=ag["id"], car=ag["car"], mtok=effort.fmt(mtok, self.cfg),
                                       why=e))
            return None
        c["spent_mtok"] = round(float(c.get("spent_mtok") or 0) + mtok, 4)
        if why is None or not c.get("transcript"):  # the newest run's file; a migration's booking keeps it
            c["transcript"] = ag["transcript"]
        car_ctx(c, ag["id"], rd)
        row = dict(car=c["n"], agent=ag["id"], spent_mtok=mtok, total_mtok=c["spent_mtok"], turns=len(new),
                   upto=n0 + len(new), transcript=ag["transcript"], by=by, why=why)
        if hist is None:
            tr._save("agent_spent", trk["id"], **row)
        else:
            hist.append((trk["id"], row))
        if c.get("st") and tr.stack._dep_open(c["st"]):  # its stack object shows the same spend
            tr.stack.set(c["st"], spent_mtok=c["spent_mtok"])
        was = ag.get("booked") or {}
        ag["booked"] = {"ts": now_iso(), "mtok": round(float(was.get("mtok") or 0) + mtok, 4), "turns": n0 + len(new),
                        "ctx": rd.get("ctx"), "ctx_max": rd.get("ctx_max")}
        ag["booked_upto"] = upto
        if why is None:
            key = ("agents.booked_more" if was else
                   "agents.booked_finished" if ag.get("state") == "finished" else "agents.booked_stopped")
            self.lines.append(t(key, id=ag["id"], car=ag["car"], mtok=effort.fmt(mtok, self.cfg), turns=len(new),
                                total=effort.fmt(c["spent_mtok"], self.cfg)))
        return mtok

    # --- writing ---------------------------------------------------------------------------------------------------

    def car_of(self, ref):
        """A car by its ref, or by its live stack object (st-NNNN): (track, car, 'tr-NNNN:N')."""
        tr = self.tracks
        ref = str(ref or "").strip()
        if re.match(r"^st-\d{4}$", ref):
            t, c = tr.car_by_stack(ref)
            if c is None:
                raise AgentError("%s is no track's car: an agent runs on a car (tr-NNNN:N)" % ref)
        else:
            t, c = tr.car(ref)
        return t, c, "%s:%s" % (t["id"], c["n"])

    def start_unmet(self, trk, c, ref, role, usage):
        """What the gates of `agents start` miss: {"role"|"window"|"agent"|"DoR"|"limit": [text]}; and whether a build
        goes into a slot first."""
        tr = self.tracks
        stk = tr.stack
        stage = tr.stage_of(c)
        unmet = {"role": [], "window": [], "agent": []}
        to_slot = False
        in_slot = bool(c.get("st")) and any(o["id"] == c["st"] for o in stk.in_slots())
        if role == "build":
            if not in_slot:
                to_slot = True
                if stage not in stages.PLANNING + ("build",):
                    unmet["role"].append(t("agents.role_build_stage", role=ROLE_RU[role], stage=stages.ru(stage)))
                else:
                    obj = stk.get(c["st"]) if c.get("st") and stk._dep_open(c["st"]) else None
                    unmet.update(tr.build_unmet(trk, c, obj, tr.parked(c)))
        elif role == "docs":  # the stage holds the build's slot (stages.py): the agent works there, takes none
            if stage != "docs":
                unmet["role"].append(t("agents.role_docs_stage", role=ROLE_RU[role], stage=stages.ru(stage),
                                       docs=stages.ru("docs"), ref=ref))
            elif not in_slot:  # only a forced `car stage` leaves it there out of a slot
                unmet["role"].append(t("agents.role_docs_slot", role=ROLE_RU[role], docs=stages.ru("docs"),
                                       st=c.get("st") or ref, ref=ref))
        elif stage not in ROLE_STAGES[role]:
            unmet["role"].append(t("agents.role_stages", role=ROLE_RU[role], stage=stages.ru(stage),
                                   stages=", ".join("«%s»" % stages.ru(s) for s in ROLE_STAGES[role])))
        stop = float(self.cfg["usage"]["stop_at"])
        if usage is None:
            unmet["window"].append(t("agents.no_usage", stop=_pct(stop)))
        elif usage >= stop:
            unmet["window"].append(t("agents.over_stop", usage=_pct(usage), stop=_pct(stop)))
        for other in self.on_car(ref):
            _, words = self.status(other, self.reading(other))
            unmet["agent"].append(t("agents.busy", id=other["id"], role=ROLE_RU.get(other["role"], other["role"]),
                                    words=words))
        return unmet, to_slot

    def start(self, ref, role, by=None, usage=None, force=False, why=None):
        """The gates (soft), then the record; a build not in a slot goes into one first (`tracks car stack --start`).
        Returns the new agent."""
        if role not in ROLES:
            raise AgentError("a role is one of %s" % ", ".join(ROLES))
        self.settle(by="agents start")  # an agent that finished meanwhile no longer holds the car
        trk, c, ref = self.car_of(ref)
        unmet, to_slot = self.start_unmet(trk, c, ref, role, usage)
        cmd = "depot2 agents start %s --role %s" % (ref, role)
        passed = gates.check(unmet, force, why, ref, t("agents.target", role=ROLE_RU[role]), cmd, error=AgentError)
        if to_slot:  # its own gate again, with what --force passed (the stage's history row says forced)
            _, msgs = self.tracks.car_stack(ref, start=True, force=force and bool(passed), why=why)
            self.lines += self.tracks.stack.notes + msgs
        ag = {"id": "ag-%04d" % int(self.data["next"]), "car": ref, "role": role,
              "by": (by or t("agents.by_orchestrator")).strip(), "started": now_iso(), "state": "live", "usage": usage, "stop_at": float(self.cfg["usage"]["stop_at"]),
              "st": c.get("st")}
        if passed:
            ag.update(forced=True, why=why.strip(), gates=passed)
        self.files_made = self.run_folder(ag, c)
        from . import rules
        self.rules_named = rules.named(self.cfg)
        if self.rules_named[0]:
            ag["rules"] = list(self.rules_named[0])
        self.data["next"] = int(self.data["next"]) + 1
        self.data["agents"].append(ag)
        self._save("start", ag, role=role, by=ag["by"], usage=usage, st=ag["st"], forced=ag.get("forced"),
                   why=ag.get("why"), gates=ag.get("gates"), files=ag.get("files"), rules=ag.get("rules"))
        return ag

    def run_folder(self, ag, c):
        """The run's folder for its files (artifacts.py), made when artifacts.dir is on: its name goes into the record
        (`files`). Returns (the folder as the config names it, None), (None, why it is not there) or (None, None):
        off. A folder that could not be made stops nothing: the start is recorded, its answer says why."""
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

    def attach(self, aid, agent_id, transcript=None):
        ag = self.get(aid)
        if ag.get("state") != "live":
            raise AgentError("%s is %s: only a live agent is attached" % (aid, STATE_RU.get(ag.get("state"), ag.get("state"))))
        m = RE_AGENT_ID.match(str(agent_id or "").strip())
        if not m:
            raise AgentError("a run id is letters and digits (the executor's run id), got %r" % agent_id)
        agent_id = m.group(1)
        if transcript:
            path = os.path.abspath(os.path.expanduser(transcript))
            if not os.path.isfile(path):
                raise AgentError("no file %s" % transcript)
        else:
            path = find_transcript(self.cfg, agent_id)
        path = _tilde(path)
        for other in self.data["agents"]:
            if other is not ag and (other.get("agent_id") == agent_id or other.get("transcript") == path):
                raise AgentError("%s is %s's already" % (agent_id, other["id"]))
        if ag.get("agent_id") and (ag["agent_id"], ag.get("transcript")) != (agent_id, path):
            raise AgentError("%s is attached to %s already (%s)" % (aid, ag["agent_id"], ag.get("transcript")))
        if ag.get("agent_id"):
            return ag
        ag.update(agent_id=agent_id, transcript=path, attached=now_iso())
        self._save("attach", ag, agent_id=agent_id, transcript=path)
        self.settle(by="agents attach")
        return ag

    def stop(self, aid, why, by=None):
        """The orchestrator stopped it (or will): recorded; the spend so far booked on the car."""
        ag = self.get(aid)
        if not (why or "").strip():
            raise AgentError("agents stop needs a reason: --why «…»")
        if ag.get("state") != "live":
            raise AgentError("%s is %s already" % (aid, STATE_RU.get(ag.get("state"), ag.get("state"))))
        ag["state"] = "stopped"
        ag["stopped"] = {"ts": now_iso(), "why": why.strip(), "by": (by or t("agents.by_orchestrator")).strip()}
        self._book(ag, self.reading(ag), "agents stop")
        self._save("stop", ag, why=why.strip(), by=ag["stopped"]["by"], booked=ag.get("booked"))
        return ag

    # --- the tables ------------------------------------------------------------------------------------------------

    def views(self, include_all=False, now=None):
        """The agents as the tables show them. Without include_all only the live ones, and only their transcripts are
        read: one whose record says finished or stopped is not live (is_live), so its log is never opened (a depot
        with hundreds of finished runs would read every one of them on each listing)."""
        ags = self.data["agents"] if include_all else [a for a in self.data["agents"]
                                                       if a.get("state") not in ("finished", "stopped")]
        out = [self.view(a, now) for a in ags]
        return out if include_all else [v for v in out if v["live"]]

    def md(self, include_all=False, now=None):
        rows = self.views(include_all, now)
        L = [t("agents.heading"), ""]
        if not rows:
            L.append(t("agents.none") if include_all else t("agents.none_live"))
        else:
            L.append(t("agents.table"))
            L.append("|---|---|---|---|---|---|---|---|---|---|")
            for v in rows:
                L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                    v["id"], v["car"], v["role_ru"], _cell(v["by"]), _when(v["started"], now),
                    _cell(v["state_text"] + (" · " + t("agents.forced_mark") if v.get("forced") else "")),
                    v["turns"] if v["turns"] is not None else "—", v["spent_text"], _cell(action_text(v["last_action"])),
                    _cell(slot_text(v["slot"]))))
        L.append("")
        L.append(t("agents.legend", means=state_means()))
        return "\n".join(L) + "\n"

    def show_md(self, aid, now=None):
        v = self.view(self.get(aid), now)
        L = ["## %s — %s, %s" % (v["id"], v["role_ru"], v["car"]), ""]
        L.append(t("agents.show_who_usage", by=v["by"], at=_when(v["started"], now), usage=_pct(v["usage"]),
                   stop=_pct(v["stop_at"])) if v.get("usage") is not None else
                 t("agents.show_who", by=v["by"], at=_when(v["started"], now)))
        if v.get("forced"):
            L.append(t("agents.show_forced", why=v.get("why"), gates=gates.gates_text(v.get("gates"))))
        L.append(t("agents.show_state", text=v["state_text"]))
        if v.get("agent_id"):
            L.append(t("agents.show_agent", agent=v["agent_id"], path=v["transcript"]) + ((", %s %s" % (
                v.get("model") or "", v.get("effort") or "")).rstrip(", ") if v.get("model") else ""))
        turns = v["turns"] if v["turns"] is not None else "—"
        if v.get("unbooked_turns"):  # turns after the booking: a run resumed after its hand-back, not booked yet
            L.append(t("agents.show_turns_part", turns=turns, spent=v["spent_text"],
                       booked=effort.fmt(v["booked_mtok"], self.cfg), n=v["unbooked_turns"],
                       left=effort.fmt(v["unbooked_mtok"], self.cfg)))
        else:
            L.append(t("agents.show_turns_booked" if v.get("booked") else "agents.show_turns", turns=turns,
                       spent=v["spent_text"]))
        if v.get("ctx") is not None:
            L.append(t("agents.show_ctx", now=ctx_text(v["ctx"]), max=ctx_text(v["ctx_max"])))
        if v["slot"]:
            L.append(t("agents.show_stack", slot=slot_text(v["slot"])))
        if v.get("files"):
            L.append(t("agents.show_files", folder=v["files"]))
        if v.get("rules"):
            L.append(t("agents.show_rules", paths=", ".join(v["rules"])))
        if v["actions"]:
            L.append("")
            L.append(t("agents.show_actions", n=len(v["actions"]), total=v.get("actions_n")))
            for x in v["actions"]:
                L.append("- %s %s" % (_hm(x.get("at")), action_text(x)))
        return "\n".join(L) + "\n"

    def to_json(self, include_all=False, now=None):
        return {"v": 1, "generated": now_iso(), "all": bool(include_all), "silent_min": self.cfg["agents"]["silent_min"],
                "stop_at": self.cfg["usage"]["stop_at"], "roles": [{"role": r, "ru": ROLE_RU[r]} for r in ROLES],
                "agents": self.views(include_all, now)}


def live_by_object(state, cfg, places):
    """{st: the newest live agent on that object's car, short} for `stack --json` (places: Stack.car_places()).
    Read only: a finished one is booked by the next `agents` command."""
    if not os.path.exists(state.path("agents.json")):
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
        out[st] = {"id": a["id"], "role": a["role"], "role_ru": ROLE_RU.get(a["role"], a["role"]), "state": state_,
                   "state_ru": STATE_RU[state_], "state_text": words, "turns": (rd or {}).get("turns"),
                   "spent_mtok": (rd or {}).get("mtok"), "last_action": acts[-1] if acts else None,
                   "last_at": (rd or {}).get("last_at")}
    return out


def car_ctx(c, aid, rd):
    """A car's context, from a reading of one of its runs (`ctx` on the car): the largest of any turn booked on it
    (`max`, `max_by`: the run) and the newest booked turn's (`last`, `last_by`, `last_at`)."""
    per = rd.get("per_turn") or []
    if not per or rd.get("ctx_max") is None:
        return
    cx = dict(c.get("ctx") or {})
    if rd["ctx_max"] > (cx.get("max") or 0):
        cx.update(max=rd["ctx_max"], max_by=aid)
    at, prev = parse_ts(per[-1]["at"]), parse_ts(cx.get("last_at"))
    if prev is None or (at is not None and at >= prev):
        cx.update(last=per[-1]["ctx"], last_by=aid, last_at=per[-1]["at"])
    c["ctx"] = cx


def ctx_text(n):
    """A context in tokens -> thousands, in the run's language (agents.ctx_k); None -> «—»."""
    return t("agents.ctx_k", k=int(round(n / 1000.0))) if n is not None else "—"


def action_text(act):
    if not act:
        return "—"
    return "%s: %s" % (act["name"], act["arg"]) if act.get("arg") else act["name"]


def agent_cell(a):
    if not a:
        return ""
    last = a.get("last_action")
    if last:
        return t("agents.cell_last", id=a["id"], role=a["role_ru"], state=a["state_text"], action=action_text(last),
                 at=_hm(last.get("at")))
    return t("agents.cell", id=a["id"], role=a["role_ru"], state=a["state_text"])


def slot_text(slot):
    if not slot:
        return "—"
    where = t("agents.where_queue") if slot["where"] == "queue" else slot["where"]
    return "%s %s" % (slot["n"] or where, slot["object"])


def _hm(iso):
    d = parse_ts(iso)
    return d.astimezone().strftime("%H:%M") if d else "--:--"


def _when(iso, now=None):
    from .stack import age_ru
    d = parse_ts(iso)
    if d is None:
        return "—"
    return "%s (%s)" % (d.astimezone().strftime("%Y-%m-%d %H:%M"), age_ru(d.isoformat(), now))


def _cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ")
