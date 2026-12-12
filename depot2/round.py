"""One team round: prep → round 1 (independent) → round 2 (the debate) → the stakes debited and
at once returned → the report. Calls run one after another, all on the same model, effort and
--add-dir list; reading and thinking cost the characters nothing. A round a fatal error aborted goes on with
`round --resume` (its saved answers stay), and so does one whose process died while it ran: a pass saves its progress
call by call through rounds 1 and 2, and from its first debit to its end it is one unit (`keep`); every call's raw
stream passes the private scan first (push.gate_raw). A brainstorm is never resumed: its fee comes back when it aborts,
and `round --resume` of one whose process died returns it (brainstorm_died).

A round's texts (its bundle, prompts and report: rounds/<id>/…/*.md) are texts of the depot's database (storage/texts.py,
through State); its raw streams stay files in rounds/<id>/raw/. The executor reads a system prompt from a file: a copy
of its text in a folder of the pass's own, removed when the round ends (system_file).
"""

import copy
import datetime
import json
import os
import shutil
import subprocess
import tempfile

from . import bundle as bundle_mod
from . import characters, effort, extras, prompts, push, schema
from . import stack as stack_mod
from .config import repo as config_repo
from .executors import CallFailed, CallSpec, FatalError, describe, run_call
from .i18n import t
from .ledger import AUTO_REASON, Ledger
from .persona import Persona
from .persona import genders as personas_genders
from .report import render as render_report
from .storage.texts import key_of
from .store import (
    atomic_write,
    now_iso,
    sha256_text,
    today,
)

DIED_REASON = "its process died in {id}"  # the ledger's reason of a dead brainstorm's refunds (data, not a message)


class RoundStop(RuntimeError):
    pass


class RoundAborted(RuntimeError):
    pass


def to_utc(ts):
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    d = datetime.datetime.fromisoformat(ts)
    if d.tzinfo is None:
        d = d.astimezone()  # local time
    return d.astimezone(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_round_id(state, kind, pr=None, only=None):
    base = f"{today()}-{kind}" + ("-pr%d" % int(pr) if pr is not None else "") + (f"-solo-{only}" if only else "")  # noqa: UP031
    rid, n = base, 2
    taken = set(round_ids(state))
    while rid in taken or os.path.exists(os.path.join(state.rounds_dir(), rid)):
        rid = "%s-%d" % (base, n)  # noqa: UP031
        n += 1
    return rid


def round_ids(state):
    """The ids of the depot's rounds, by their records (rounds/<id>/round.json in the database), sorted: a round's
    folder holds only its raw streams, if any.
    """
    return sorted(
        k.split("/")[1] for k in state.repository.keys("rounds/") if k.count("/") == 2 and k.endswith("/round")
    )


def last_review_since(state):
    rd = state.rounds_dir()
    best = None
    for d in round_ids(state):
        rj = state.load(os.path.join(rd, d, "round.json"))
        if (
            rj and rj.get("kind") == "review" and rj.get("status") in ("done", "imported") and not rj.get("pr")
        ):  # a one-PR review does not move the merge window
            ts = to_utc(rj["created"])
            best = ts if best is None or ts > best else best
    return best


def window_now(cfg):
    """The usage window before a pass's first call, read as `agents start` reads it: by `agents.usage_cmd`
    (agents.read_usage). → (the share, None), or (None, why it was not read).
    """
    cmd = (cfg.get("agents") or {}).get("usage_cmd")
    if not cmd:
        return None, t("round.window_no_cmd")
    from .agents import read_usage

    return read_usage(cmd)


class Guard:
    """The fuse stays a share: a call stops the round when any window it saw is round.stop_at_utilization
    full. Before each call it also adds, to the window's last reading, the spend since that reading and
    call when that would reach the stop. The first call of a pass has no reading of its own yet: the window is read
    for it once (`read_window`, by `window`: window_now); without a reading it goes unchecked, and the line says why.
    """

    def __init__(self, cfg, window=None) -> None:
        self.cfg = cfg
        self.window = window  # () -> (share, None) | (None, why): the window read before the pass's first call
        self.budget = float(cfg["round"]["budget_mtok"])
        self.max_calls = int(cfg["round"]["max_calls"])
        self.stop_at = float(cfg["round"]["stop_at_utilization"])
        self.spent = 0.0  # MTok
        self.calls = 0
        self.stopped = None
        self.util_first = None
        self.util_last = None  # ... and after its last one
        self.week = None  # the usage window's last reading (a share) ...
        self.since = 0.0  # ... and the MTok spent from the call that read it on

    def check(self, call_cap):
        """call_cap: the next call's cap, MTok."""

        def f(x):
            return effort.fmt(x, self.cfg)

        if self.stopped:
            raise RoundStop(self.stopped)
        if self.calls >= self.max_calls:
            raise RoundStop(t("round.cap_calls", n=self.max_calls))
        if self.spent + call_cap > self.budget + 1e-9:
            raise RoundStop(t("round.cap_budget", spent=f(self.spent), call=f(call_cap), budget=f(self.budget)))
        if self.week is not None:
            ahead = self.week * 100 + (self.since + call_cap) / effort.per_pct(self.cfg)
            if ahead >= self.stop_at * 100:
                raise RoundStop(
                    t(
                        "round.fuse",
                        window=f"{self.week * 100:.1f}%UW",
                        since=f(self.since),
                        call=f(call_cap),
                        ahead=f"{ahead:.2f}",
                        stop=f"{self.stop_at * 100:.0f}%UW",
                    )
                )

    def read_window(self):
        """Once, before the pass's first call: the window by `window`, so the first call is checked against it too.
        → the line that says the reading, or why the first call is not checked (None: read already, or no reader).
        """
        if self.window is None or self.week is not None:
            return None
        got, why = self.window()
        self.window = None
        if got is None:
            return t("round.window_unread", why=why)
        self.week, self.since = got, 0.0
        return t("round.window_read", usage=f"{got * 100:.1f}%UW")

    def record(self, res):
        self.calls += 1
        m = res.get("mtok")
        m = effort.call_mtok(res, self.cfg) if m is None else m
        self.spent += m
        w = res.get("week_utilization")
        if w is not None:
            self.week, self.since = w, m  # the window was read as the call began: its spend comes after
        else:
            self.since += m
        u = res.get("utilization")
        if u is not None:
            self.util_first = u if self.util_first is None else self.util_first
            self.util_last = u
        if u is not None and u >= self.stop_at:
            self.stopped = t("round.window_full", pct=f"{u * 100:.0f}", stop=f"{self.stop_at * 100:.0f}")


def repo_snapshot(cfg, out=print, commit_wanted=None):
    """A fresh read-only copy of origin/main (or, for a one-PR review, the PR's head commit) for
    every pass: git fetch, then git archive into a temp dir. Returns (dir, commit), or
    (None, None) when there is no clone.
    """
    r = cfg.get("deep_repo") or {}
    clone = os.path.expanduser(r.get("clone") or "")
    if not clone or not os.path.isdir(clone):
        return None, None

    def git(*args, **kw):
        return subprocess.run(["git", "-C", clone, *list(args)], capture_output=True, timeout=120, **kw)  # noqa: PLW1510

    if r.get("fetch"):
        f = git("fetch", "-q", "origin", commit_wanted or "main")
        if f.returncode != 0:
            out(t("round.fetch_failed", error=f.stderr.decode("utf-8", "replace").strip()[:200]))
    rev = git("rev-parse", "--verify", (commit_wanted or r.get("ref", "origin/main")) + "^{commit}")
    if rev.returncode != 0:
        return None, None
    commit = rev.stdout.decode().strip()
    d = tempfile.mkdtemp(prefix="team-repo-")
    arch = subprocess.Popen(["git", "-C", clone, "archive", "--format=tar", commit], stdout=subprocess.PIPE)
    tar = subprocess.run(["tar", "-x", "-C", d], stdin=arch.stdout, stderr=subprocess.PIPE, timeout=300)  # noqa: PLW1510
    arch.stdout.close()
    if arch.wait(timeout=60) != 0 or tar.returncode != 0:
        shutil.rmtree(d, ignore_errors=True)
        raise RuntimeError(t("round.archive_failed", commit=commit, error=tar.stderr.decode("utf-8", "replace")[:200]))
    return d, commit


def positions_from(answer, point_ids, free_max):
    out, notes = {}, []
    for item in (answer or {}).get("points") or []:
        pid = item["id"]
        if pid not in point_ids:
            notes.append(t("round.unknown_point", id=pid))
            continue
        if pid in out:
            continue
        comment = (item.get("comment") or "").strip()
        stake = max(0, int(item.get("stake") or 0))
        if stake == 0:
            comment = _one_line(comment, free_max)
        out[pid] = {"position": item["position"], "stake": stake, "comment": comment}
    return out, notes


def trim_to(positions, available, order, free_max):
    """Keep the total stake within the balance: cut the smallest stakes first (the later point
    first on a tie). Returns notes of what the code cut.
    """
    total = sum(a["stake"] for a in positions.values())
    excess = total - max(0, available)
    notes: list[str] = []
    if excess <= 0:
        return notes
    staked = [pid for pid in positions if positions[pid]["stake"] > 0]
    staked.sort(key=lambda pid: (positions[pid]["stake"], -order.index(pid)))
    for pid in staked:
        if excess <= 0:
            break
        a = positions[pid]
        cut = min(a["stake"], excess)
        notes.append("%s: %d → %d" % (pid, a["stake"], a["stake"] - cut))  # noqa: UP031
        a["stake"] -= cut
        excess -= cut
        if a["stake"] == 0:
            a["comment"] = _one_line(a["comment"], free_max)
    return notes


def _one_line(text, n):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


SOLO_KINDS = ("ballot", "review", "discuss")


def solo_caps(cfg, lock_calls):
    """A solo round's caps, scaled to one character: solo.budget_mtok, or round.budget_mtok / 5 raised
    to the caps of the calls it plans (round 1 + the lock pass), so the scaling never refuses a
    planned call; and one call per pass. MTok.
    """
    planned = float(cfg["free"]["budget_mtok_r1"]) + (float(cfg["lock"]["budget_mtok"]) if lock_calls else 0.0)
    given = cfg["solo"]["budget_mtok"]
    budget = (
        float(given) if given is not None else max(float(cfg["round"]["budget_mtok"]) / len(characters.IDS), planned)
    )
    return round(budget, 4), min(int(cfg["round"]["max_calls"]), 1 + lock_calls)


def read_dirs(cfg):
    """The dirs every pass reads besides the snapshot: config read_dirs that exist."""
    return [os.path.expanduser(d) for d in cfg["read_dirs"] if os.path.isdir(os.path.expanduser(d))]


def run_round(
    state,
    cfg,
    kind,
    input_path=None,
    contexts=(),
    since=None,
    dry_run=False,
    runner=None,
    out=print,
    gh=None,
    snapshot=None,
    pr=None,
    brainstorm=None,
    only=None,
    resume=None,
):
    snapshot = snapshot or repo_snapshot
    if resume is not None:
        rec = resumable(state, resume)
        if rec.get("brainstorm_of"):
            return brainstorm_died(state, rec, out, dry_run)
        holder = {"pr": rec.get("pr"), "only": rec.get("only"), "resume": rec}
        try:
            return _run_round(
                state,
                cfg,
                rec["kind"],
                rec.get("input"),
                rec.get("contexts") or (),
                rec.get("since"),
                dry_run,
                runner,
                out,
                gh,
                snapshot,
                holder,
            )
        finally:
            _cleanup(holder)
    holder = {"pr": pr, "only": only}
    if only is not None:
        if only not in characters.IDS:
            raise ValueError(t("ledger.unknown_character", id=repr(only)))
        if kind not in SOLO_KINDS:
            raise ValueError(t("round.solo_kinds", kinds="/".join(SOLO_KINDS)))
    if (kind == "brainstorm") != bool(brainstorm):
        raise ValueError(t("round.brainstorm_kind"))
    if brainstorm:
        entry = extras.Brainstorms(state).get(brainstorm)
        if entry["status"] != "approved":
            raise ValueError(t("round.brainstorm_not_approved", id=brainstorm, status=entry["status"]))
        if input_path:
            raise ValueError(t("round.brainstorm_input", file=entry["topic_file"]))
        input_path = entry["topic_file"]
        holder["brainstorm"] = entry
    try:
        return _run_round(state, cfg, kind, input_path, contexts, since, dry_run, runner, out, gh, snapshot, holder)
    finally:
        _cleanup(holder)


def _cleanup(holder):
    """The pass's own folders: the snapshot of the repo, the executor's copies of the system prompts."""
    for name in ("dir", "prompts"):
        if holder.get(name):
            shutil.rmtree(holder[name], ignore_errors=True)


def resumable(state, rid):
    """The saved round `round --resume` goes on with: an aborted one, or one still «running» whose process died. Both
    stopped in round 1 or 2, before any stake, order or lock was debited (a fatal error in the lock pass keeps the
    round, done; a pass saves nothing from its first debit until its end, `keep`, so a death after it leaves the round
    as it was before the debits), so going on debits nothing twice. «Running» is a dead pass when the caller holds the
    state's lock, as `round --resume` does: a round's command holds it for the round's whole run, so no live pass is
    «running» while another command has it. A brainstorm is not resumed: its fee came back when it aborted
    (`_brainstorm_failed`); one whose process died comes back as it is, for brainstorm_died to return its fee.
    """
    rdir = os.path.join(state.rounds_dir(), rid)
    rec = state.load(os.path.join(rdir, "round.json"))
    if rec is None:
        raise ValueError(t("round.no_round", id=rid, dir=state.rounds_dir()))
    status = rec.get("status")
    if status not in ("aborted", "running"):
        raise ValueError(t("round.resume_status", id=rid, status=status))
    brainstorm = rec.get("kind") == "brainstorm" or rec.get("brainstorm_of")
    if brainstorm and (status == "aborted" or not (rec.get("brainstorm_of") or {}).get("id")):
        raise ValueError(t("round.resume_brainstorm_aborted", id=rid))
    paid = [e["id"] for e in Ledger(state).entries() if e.get("round") == rid] if status == "running" else []
    if paid:  # a pass of before kept its debits before its end: going on would pay them again
        raise ValueError(t("round.resume_paid", id=rid, paid=", ".join(paid)))
    if brainstorm:
        return rec
    if not state.path_exists(os.path.join(rdir, "bundle.md")):
        raise ValueError(t("round.resume_no_bundle", id=rid))
    return rec


def brainstorm_died(state, rec, out=print, dry_run=False):
    """`round --resume` of a brainstorm whose process died (resumable): it is not resumed. Its fee comes back as an
    abort's does (_brainstorm_failed: a refund per fee, each once, the brainstorm failed), the round reads aborted and
    the dead pass's files are committed with it. A brainstorm no longer approved has nothing to return.
    """
    rid = rec["id"]
    rdir = os.path.join(state.rounds_dir(), rid)
    bid = rec["brainstorm_of"]["id"]
    entry = extras.Brainstorms(state).get(bid)
    if entry["status"] != "approved":
        raise ValueError(t("round.brainstorm_died_settled", id=rid, bs=bid, status=entry["status"]))
    if dry_run:
        out(t("round.brainstorm_died_plan", id=rid, bs=bid, fees=", ".join(entry.get("fees") or [])))
        return
    refunds = _brainstorm_failed(state, Ledger(state), entry, rid, DIED_REASON.format(id=rid))
    rec = dict(rec, status="aborted", reason=t("round.died"), finished=now_iso(), brainstorm_refunds=refunds)
    touch_dir(state, rdir)
    _wj(state, os.path.join(rdir, "round.json"), rec)
    state.commit(f"team: round {rid}: a dead brainstorm, its fee returned")
    out(t("round.brainstorm_died_refunded", id=rid, bs=bid, refunds=", ".join(refunds)))


def touch_dir(state, rdir):
    """A dead pass's raw streams (rounds/<id>/raw/, files): this command commits them. Its texts and records are in the
    database already.
    """
    for d, _, names in os.walk(os.path.join(rdir, "raw")):
        for name in names:
            if ".tmp-" not in name:
                state.touch(os.path.join(d, name))


def system_file(state, folder, text, holder):
    """The system prompt as the pass's text (<folder>/system-<sha256>.md, written once) and as a file for the executor
    (--system-prompt-file): a copy in a folder of the pass's own (holder["prompts"], made at its first call), which
    the pass removes when it ends. → that file's path.
    """
    name = f"system-{sha256_text(text)}.md"
    key = os.path.join(folder, name)
    if not state.path_exists(key):
        state.atomic_write(key, text)
    if not holder.get("prompts"):
        holder["prompts"] = tempfile.mkdtemp(prefix="depot2-prompts-")
    path = os.path.join(holder["prompts"], name)
    if not os.path.exists(path):
        atomic_write(path, text)
    return path


def quarantine_note(q):
    """The report's line for a raw stream the private scan sent to the quarantine (push.gate_raw)."""
    return t("round.quarantine", file=q["file"], why=q["why"], to=q["to"])


def saved_answers(state, rdir):
    """{(character, "r1"|"r2"): the answer} the round saved in answers/ (the lock pass's are never resumed)."""
    d = os.path.join(rdir, "answers")
    out = {}
    for f in state.record_names(d):
        cid, _, stage = f[: -len(".json")].rpartition("-") if f.endswith(".json") else ("", "", "")
        if cid in characters.IDS and stage in ("r1", "r2"):
            out[(cid, stage)] = state.load(os.path.join(d, f))
    return out


def _run_round(state, cfg, kind, input_path, contexts, since, dry_run, runner, out, gh, snapshot, holder):
    if runner is None:

        def runner(spec):
            return run_call(spec, cfg, validate=schema.validate)

    ledger = Ledger(state)
    pr = holder.get("pr")
    only = holder.get("only")
    resume = holder.get("resume")  # the aborted round's record (`round --resume`), else None
    cast = [only] if only else list(characters.IDS)  # who answers in this round
    stk = stack_mod.Stack(state, cfg)
    if resume is None:
        if kind == "review" and since is None and pr is None:
            since = last_review_since(state)
        since_utc = to_utc(since) if since else None
        b = bundle_mod.build(
            kind, cfg, input_path, contexts, since_utc, pr=pr, state=state, **({"gh": gh} if gh else {})
        )
        # The results of the orders done since they were last shown: the characters read the facts.
        shown = extras.Orders(state).unshown_done()
        if shown:
            b.add(
                t("round.orders_results"),
                _orders_text(shown),
                cfg["bundle"]["context_max_chars"],
                t("round.orders_results_what"),
            )
        # The stack (with its ids and locks) and the owner's ballot queue: what the team works within.
        b.add(t("round.stack"), stk.md(heading=False), cfg["bundle"]["context_max_chars"], t("round.stack_what"))
        b.add(
            t("round.ballots"),
            stack_mod.Ballots(state).md(heading=False),
            cfg["bundle"]["context_max_chars"],
            t("round.ballots_what"),
        )
        points = [dict(p) for p in b.points] + extras.standing_points(cfg)  # X1, X2 after the input's own
        bundle_mod.check_unique(points)
        context = b.text(cfg["bundle"]["max_chars"])
    else:  # the saved bundle and points: the answers kept were given to exactly these
        b = None
        shown = [o for o in extras.Orders(state).unshown_done() if o["id"] in (resume.get("orders_shown") or ())]
        points = [dict(p) for p in resume["points"] if not (p.get("source") == "proposal" and p.get("author"))]
        context = state.read_text(os.path.join(state.rounds_dir(), resume["id"], "bundle.md"), "")
    lifted = _locks_lifted_since_last_round(state, stk)
    balances = ledger.balances()
    personas = {cid: Persona(state, cid) for cid in characters.IDS}
    genders = personas_genders(state)
    rules = prompts.rules(cfg, kind, genders)
    sch1 = schema.round1(kind, [p["id"] for p in points], cfg, solo=bool(only))
    if only:
        cfg = copy.deepcopy(cfg)
        cfg["round"]["budget_mtok"], cfg["round"]["max_calls"] = solo_caps(cfg, 0 if stk.empty() else 1)
    dirs = read_dirs(cfg)
    free = cfg["free"]
    free_max = cfg["round"]["free_comment_max_chars"]
    model, effort_level, tools = cfg["model"], cfg["effort"], list(cfg["tools"])

    def r1_prompts(readable):
        task1 = prompts.task_r1(kind, points, cfg, free["max_tool_turns_r1"], readable, solo=bool(only))
        out_ = {}
        for cid in cast:
            ident = prompts.identity(personas[cid], cid, balances[cid], cfg["thoughts_in_prompt"])
            out_[cid] = prompts.layout(cfg, rules, context, ident, task1)
        return out_

    if dry_run and resume is not None:
        _print_resume_plan(out, state, cfg, resume, cast, stk)
        return None
    if dry_run:
        planned = [t("round.snapshot_of", what=t("round.pr_head", pr=pr) if pr else cfg["deep_repo"].get("ref")), *dirs]
        _print_plan(
            out,
            cfg,
            kind,
            b,
            points,
            r1_prompts(planned),
            balances,
            sch1,
            planned,
            only=only,
            lock_pass=not stk.empty(),
        )
        if holder.get("brainstorm"):
            e = holder["brainstorm"]
            out(
                t(
                    "round.plan_brainstorm",
                    id=e["id"],
                    who=characters.name(e["initiator"]),
                    round=e["round"],
                    file=e["topic_file"],
                )
            )
        out(t("round.plan_orders", n=len(shown), ids=(": " + ", ".join(o["id"] for o in shown)) if shown else ""))
        out(
            t(
                "round.plan_stack",
                slots=len(stk.in_slots()),
                queue=len(stk.queue()),
                lock=t("round.plan_lock_skipped")
                if stk.empty()
                else t(
                    "round.plan_lock" if len(cast) == 1 else "round.plan_lock_n",
                    n=len(cast),
                    turns=cfg["lock"]["max_tool_turns"],
                    cap=effort.fmt(cfg["lock"]["budget_mtok"], cfg),
                    price=cfg["lock"]["price"],
                ),
            )
        )
        out(t("round.plan_ballots", n=len(stack_mod.Ballots(state).entries(open_only=True))))
        return None

    settings = {
        "model": model,
        "effort": effort_level,
        "tools": tools,
        "free": free,
        "layout": cfg["prompt_layout"],
        "round": cfg["round"],
        "brainstorm": cfg["brainstorm"],
        "orders": cfg["orders"],
        "lock": cfg["lock"],
        "stack": cfg["stack"],
        "usage": {k: cfg["usage"][k] for k in ("mtok_per_pct", "usd_per_mtok")},
    }
    guard = Guard(cfg, window=lambda: window_now(cfg))
    debited = False  # the first debit is made: nothing of the pass is saved from there until the round is done

    def keep():
        """The pass's progress saved as it goes, through rounds 1 and 2 (its record, answers, thoughts and costs; the
        command's one transaction committed so far): a pass whose process dies stays «running» with them, and
        `round --resume` goes on from there (resumable). From the first debit to the end the round is one unit.
        """
        if not debited:
            state.repository.checkpoint()

    costs = []
    notes = []  # what the report should say about the process
    quarantined = []  # the raw streams the private scan sent to the quarantine (push.gate_raw)
    saved = {}  # (character, stage) -> the answer an aborted pass saved (`round --resume`)
    if resume is None:
        rid = new_round_id(state, kind, pr, only)
        rdir = os.path.join(state.rounds_dir(), rid)
        os.makedirs(os.path.join(rdir, "raw"), exist_ok=True)  # the raw streams: files (the executor's cwd: rdir)
        _w(state, os.path.join(rdir, "bundle.md"), context)
        rec = {
            "id": rid,
            "kind": kind,
            "created": now_iso(),
            "status": "running",
            "input": os.path.abspath(os.path.expanduser(input_path)) if input_path else None,
            "contexts": [os.path.abspath(os.path.expanduser(c)) for c in contexts or ()],
            "since": since_utc,
            "pr": pr,
            "pr_title": (b.pr or {}).get("title"),
            "sources": b.sources,
            "cuts": b.cuts,
            "points": points,
            "balances_before": balances,
            "settings": settings,
            "orders_shown": [o["id"] for o in shown],
        }
        if only:
            rec["only"] = only
        if b.pr_repo and b.pr_repo != config_repo(cfg):  # another repo's PR (pr_repos)
            rec["pr_repo"] = b.pr_repo
        if holder.get("brainstorm"):
            e = holder["brainstorm"]
            rec["brainstorm_of"] = {"id": e["id"], "initiator": e["initiator"], "round": e["round"]}
        # a PR's head is the project's clone's when the PR is the project's; another repo's: origin/main
        commit_wanted, snap_cfg = (None if rec.get("pr_repo") else (b.pr or {}).get("headRefOid")), cfg
    else:
        # The same dir, bundle and points; today's caps (the owner may raise them with --set before going on).
        # The calls already made count against them: all their spend, and in the call cap those whose answers stay
        # (a failed or fatal call is asked again, so it takes no planned call's place: a solo round keeps its lock).
        rid = resume["id"]
        rdir = os.path.join(state.rounds_dir(), rid)
        os.makedirs(os.path.join(rdir, "raw"), exist_ok=True)
        touch_dir(state, rdir)
        saved = saved_answers(state, rdir)
        old = state.load(os.path.join(rdir, "costs.json")) or {}
        costs.extend(old.get("items") or [])
        guard.spent = sum(c.get("mtok") or 0.0 for c in costs)
        guard.calls = sum(1 for c in costs if c.get("status") == "ok")
        guard.util_first = (old.get("utilization") or {}).get("before")
        quarantined.extend(resume.get("quarantined") or [])
        notes += [quarantine_note(q) for q in quarantined]
        rec = dict(resume)
        why = rec.pop("reason", None)
        died = resume.get("status") == "running"  # its process died while it ran (resumable)
        if died:
            why = t("round.died")
        rec.setdefault("resumed", []).append(
            {
                "at": now_iso(),
                "aborted": rec.pop("finished", None),
                "reason": why,
                "kept": ["{}-{}".format(*k) for k in sorted(saved)],
                "repo_commit": resume.get("repo_commit"),
            }
        )
        rec.update(status="running", points=points, settings=settings)
        notes.append(
            t(
                "round.resumed_died" if died else "round.resumed",
                why=(why or "—")[:200],
                n=len(saved),
                kept=", ".join("{}-{}".format(*k) for k in sorted(saved)) or "—",
            )
        )
        # the tree the kept answers read, without a fetch: it was fetched for them
        commit_wanted = resume.get("repo_commit")
        snap_cfg = dict(cfg, deep_repo=dict(cfg["deep_repo"], fetch=False))
    _wj(state, os.path.join(rdir, "round.json"), rec)
    keep()

    # Every pass reads the same fresh snapshot (origin/main, or the PR's head), made once, and
    # the same read_dirs: round 1 and the debate get one --add-dir list.
    snap_dir, rec["repo_commit"] = snapshot(snap_cfg, out, commit_wanted)
    holder["dir"] = snap_dir  # removed when the round ends
    readable = ([snap_dir] if snap_dir else []) + dirs
    rec["readable"] = readable

    def call(cid, stage, system_text, user_text, sch, budget, timeout, max_tool_turns):
        keep()  # what the calls before gave
        said = guard.read_window()  # the pass's first call: the window read for it
        if said:
            out(said)
        guard.check(budget)
        sys_path = system_file(state, os.path.join(rdir, "prompts"), system_text, holder)
        _w(state, os.path.join(rdir, "prompts", f"{cid}-{stage}.user.md"), user_text)
        raw_path = os.path.join(rdir, "raw", f"{cid}-{stage}.jsonl")
        spec = CallSpec(
            f"{rid}/{cid}-{stage}",
            model,
            effort_level,
            sys_path,
            user_text,
            sch,
            tools=tools,
            max_tool_turns=max_tool_turns,
            budget_mtok=budget,
            budget_usd=effort.to_usd(budget, cfg),
            timeout_s=timeout,
            cwd=rdir,
            add_dirs=readable,
            deny=cfg["deny_read"],
            raw_path=raw_path,
            system=system_text,
        )
        res = None
        try:
            res = runner(spec)
            return res
        except (CallFailed, FatalError) as e:
            res = e.result or {
                "call": spec.call_id,
                "model": model,
                "effort": effort_level,
                "status": "fatal" if isinstance(e, FatalError) else "failed",
                "reason": str(e),
                "cost_usd": None,
            }
            raise
        finally:
            if res is not None:
                q = push.gate_raw(state, cfg, raw_path, out)
                if q:
                    quarantined.append(q)
                    notes.append(quarantine_note(q))
                state.touch(raw_path)
                res["mtok"] = round(effort.call_mtok(res, cfg), 6)
                costs.append({k: v for k, v in res.items() if k not in ("structured", "rate_limit")})
                guard.record(res)
                out(describe(res, cfg))
                _wj(state, os.path.join(rdir, "costs.json"), _cost_summary(costs, guard))

    point_ids = [p["id"] for p in points]
    answers = {}  # cid -> the round-1 answer
    finals = {}  # cid -> {pid: position}
    rebuttals = []
    trims = {}
    proposals, invalid = [], []  # the brainstorm proposals of round 1, and the ones the code refused
    votes, took_part = {}, {}  # cid -> {proposal: (vote, line)}; cid -> its debate call succeeded
    order_asks = []  # (cid, stage, the order as asked)
    context2 = context
    try:
        # --- round 1: independent ------------------------------------------------------------
        # A resume after round 2 had begun keeps round 1 as it was: the debate's answers saw its table.
        r1_closed = any(stage == "r2" for _, stage in saved)
        for cid, (system_text, user_text) in r1_prompts(readable).items():
            if (cid, "r1") in saved:  # kept from the aborted pass: no call; its thought was kept then
                a1 = saved[(cid, "r1")]
            elif r1_closed:
                notes.append(t("round.r1_unasked", name=characters.name(cid)))
                continue
            else:
                try:
                    res = call(
                        cid,
                        "r1",
                        system_text,
                        user_text,
                        sch1,
                        free["budget_mtok_r1"],
                        free["timeout_s"],
                        free["max_tool_turns_r1"],
                    )
                except CallFailed as e:
                    notes.append(t("round.r1_failed", name=characters.name(cid), error=e))
                    continue
                except RoundStop as e:
                    notes.append(t("round.r1_skipped", name=characters.name(cid), error=e))
                    continue
                a1 = res["structured"]
                _wj(state, os.path.join(rdir, "answers", f"{cid}-r1.json"), a1)
                personas[cid].add_thought(a1.get("inner_thought"), rid, res["call"])
            answers[cid] = a1
            prop, why_not = extras.check_proposal(a1.get("brainstorm_proposal"), cfg)
            if prop:
                prop.update(id="BR%d" % (len(proposals) + 1), initiator=cid)  # noqa: UP031
                proposals.append(prop)
            elif why_not:
                invalid.append(
                    {
                        "initiator": cid,
                        "status": "failed",
                        "reasons": [t("round.proposal_refused", why=why_not)],
                        "topic": (a1.get("brainstorm_proposal") or {}).get("topic") or "",
                    }
                )
            if a1.get("order"):
                order_asks.append((cid, "r1", a1["order"]))

        # --- positions after round 1, and the new points --------------------------------------
        for cid in characters.IDS:
            pos, pnotes = positions_from(answers.get(cid), point_ids, free_max)
            finals[cid] = pos
            notes += [f"{characters.name(cid)}: {n}" for n in pnotes]
        n = 0
        for cid in characters.IDS:
            for prop in (answers.get(cid) or {}).get("proposals") or []:
                n += 1
                pid = "N%d" % n  # noqa: UP031
                points.append(
                    {
                        "id": pid,
                        "title": prop["title"].strip(),
                        "question": prop["question"].strip(),
                        "recommendation": "",
                        "source": "proposal",
                        "author": cid,
                    }
                )
                finals[cid][pid] = {"position": "agree", "stake": max(0, int(prop.get("stake") or 0)), "comment": ""}
        point_ids = [p["id"] for p in points]
        for cid in characters.IDS:
            cut = trim_to(finals[cid], ledger.balance(cid), point_ids, free_max)
            if cut:
                trims.setdefault(cid, []).extend(cut)

        # --- round 2: the debate (none in a solo round: nobody to debate with) ---------------------
        if point_ids and not only:
            context2 = context + "\n\n" + prompts.r1_table(points, finals)
            if proposals:
                context2 += "\n\n" + prompts.proposals_table(proposals, cfg)
            pids = [p["id"] for p in proposals]
            sch2 = schema.round2(point_ids, cfg, characters.IDS, pids)
            for cid in characters.IDS:
                bal = ledger.balance(cid)
                if (cid, "r2") in saved:  # kept from the aborted pass: no call; its thought was kept then
                    a2 = saved[(cid, "r2")]
                else:
                    ident = prompts.identity(personas[cid], cid, bal, cfg["thoughts_in_prompt"])
                    task = prompts.task_r2(
                        cid, finals[cid], points, bal, cfg, free["max_tool_turns_r2"], readable, pids
                    )
                    system_text, user_text = prompts.layout(cfg, rules, context2, ident, task)
                    try:
                        res = call(
                            cid,
                            "r2",
                            system_text,
                            user_text,
                            sch2,
                            free["budget_mtok_r2"],
                            free["timeout_s"],
                            free["max_tool_turns_r2"],
                        )
                    except CallFailed as e:
                        notes.append(t("round.r2_failed", name=characters.name(cid), error=e))
                        continue
                    except RoundStop as e:
                        notes.append(t("round.r2_skipped", name=characters.name(cid), error=e))
                        continue
                    a2 = res["structured"]
                    _wj(state, os.path.join(rdir, "answers", f"{cid}-r2.json"), a2)
                    personas[cid].add_thought(a2.get("inner_thought"), rid, res["call"])
                took_part[cid] = True
                for v in a2.get("brainstorm_votes") or []:
                    votes.setdefault(cid, {}).setdefault(v["proposal"], (v["vote"], " ".join(v["line"].split())))
                if a2.get("order"):
                    order_asks.append((cid, "r2", a2["order"]))
                pos2, pnotes = positions_from(a2, point_ids, free_max)
                finals[cid].update(pos2)
                notes += [f"{characters.name(cid)}: {x}" for x in pnotes]
                cut = trim_to(finals[cid], bal, point_ids, free_max)
                if cut:
                    trims.setdefault(cid, []).extend(cut)
                for rb in a2.get("rebuttals") or []:
                    if rb["to"] != cid:
                        rebuttals.append(
                            {"from": cid, "to": rb["to"], "point": rb["point"], "text": rb["text"].strip()}
                        )
    except FatalError as e:
        rec.update(status="aborted", reason=str(e), finished=now_iso(), points=points, quarantined=quarantined)
        if holder.get("brainstorm"):  # the brainstorm died: its fee comes back, the one exception
            rec["brainstorm_refunds"] = _brainstorm_failed(
                state, ledger, holder["brainstorm"], rid, f"fatal error in {rid}: {str(e)[:200]}"
            )
        _wj(state, os.path.join(rdir, "round.json"), rec)
        state.commit(f"team: round {rid} ABORTED: {str(e)[:120]}")
        raise RoundAborted(  # noqa: B904
            t(
                "round.aborted",
                id=rid,
                fee=t("round.aborted_fee") if holder.get("brainstorm") else "",
                error=e,
                resume="" if holder.get("brainstorm") else t("round.aborted_resume", id=rid),
            )
        )

    keep()  # rounds 1 and 2 as they ended; from here to the end, one unit
    debited = True
    stake_txs = []
    for cid in characters.IDS:
        for pid in point_ids:
            a = finals[cid].get(pid)
            if a and a["stake"] > 0:
                title = next(p["title"] for p in points if p["id"] == pid)
                stake_txs.append(ledger.stake(cid, a["stake"], rid, pid, reason=title))
    back_txs = ledger.auto_refund_round(rid, AUTO_REASON)
    # The team's own brainstorm, then the orders, then the locks: each paid from what is left after
    # the stakes came back, in this order.
    bs = _brainstorm_check(state, cfg, ledger, rid, proposals, invalid, votes, took_part, genders)
    orders = _place_orders(state, cfg, ledger, rid, order_asks, snap_dir)

    # --- round 3: the lock pass ------------------------------------------------------------
    # Each character decides alone, after the debate and the round's debits, with the stack in
    # the bundle. No calls when the stack is empty. It counts against the round's caps.
    fatal = None
    locks = {
        "pass": "skipped",
        "why": t("round.stack_empty"),
        "calls": 0,
        "placed": [],
        "refused": [],
        "lifted": lifted,
    }
    lock_asks = []
    if not stk.empty():
        locks.update(**{"pass": "ran", "why": None})
        lc = cfg["lock"]
        context3 = context2 + "\n\n" + prompts.outcome_text(points, finals, bs, orders)
        sch3 = schema.lock_pass([o["id"] for o in stk.objects()])
        for cid in cast:
            bal = ledger.balance(cid)
            if bal < int(lc["price"]):
                locks["refused"].append(
                    {
                        "character": cid,
                        "object": None,
                        "reason": t("round.lock_cannot_pay", bal=int(bal), price=int(lc["price"])),
                    }
                )
                continue
            ident = prompts.identity(personas[cid], cid, bal, cfg["thoughts_in_prompt"])
            system_text, user_text = prompts.layout(
                cfg, rules, context3, ident, prompts.task_r3(bal, cfg, lc["max_tool_turns"], readable)
            )
            try:
                res = call(
                    cid,
                    "r3",
                    system_text,
                    user_text,
                    sch3,
                    float(lc["budget_mtok"]),
                    float(lc["timeout_s"]),
                    int(lc["max_tool_turns"]),
                )
            except CallFailed as e:
                notes.append(t("round.r3_failed", name=characters.name(cid), error=e))
                continue
            except RoundStop as e:
                notes.append(t("round.r3_skipped", name=characters.name(cid), error=e))
                continue
            except FatalError as e:
                fatal = t("round.lock_pass_stopped", error=e)
                notes.append(t("round.r3_stopped", error=e))
                break
            locks["calls"] += 1
            a3 = res["structured"]
            _wj(state, os.path.join(rdir, "answers", f"{cid}-r3.json"), a3)
            personas[cid].add_thought(a3.get("inner_thought"), rid, res["call"])
            if a3.get("lock"):
                lock_asks.append((cid, a3["lock"]))
        placed, refused = _place_locks(state, cfg, ledger, stk, rid, lock_asks)
        locks["placed"] += placed
        locks["refused"] += refused
    for o in shown:
        extras.Orders(state).add(o["id"], o["status"], shown_in=rid)
    if holder.get("brainstorm"):
        extras.Brainstorms(state).add(holder["brainstorm"]["id"], "done", ran_in=rid)
    balances_after = ledger.balances()
    summary = _cost_summary(costs, guard)
    rec.update(
        mtok=summary["mtok"],
        status="done",
        finished=now_iso(),
        points=points,
        finals=finals,
        rebuttals=rebuttals,
        trims=trims,
        notes=notes,
        stakes=[x["id"] for x in stake_txs],
        auto_refunds=[x["id"] for x in back_txs],
        brainstorm=bs,
        orders=orders,
        locks=locks,
        stack_history_n=len(stk.history()),
        balances_after=balances_after,
        quarantined=quarantined,
        cost_usd=summary["total_usd"],
        tokens=summary["tokens"],
        calls=summary["calls"],
        utilization=summary["utilization"],
        genders=genders,
        ledger_seq=ledger.last_seq(),
    )
    _wj(state, os.path.join(rdir, "round.json"), rec)
    _wj(state, os.path.join(rdir, "costs.json"), summary)
    # The report reads only what was just saved, so `depot2 report --round` rebuilds it exactly.
    report = render_report(state, rid, cfg)
    _w(state, os.path.join(rdir, "report.md"), report)
    add_to_ballots(state, rec)  # the owner's ballot queue: every finished round, as waiting
    state.commit("team: round %s (%d calls, %s)" % (rid, summary["calls"], effort.fmt(summary["mtok"], cfg)))  # noqa: UP031
    out("")
    out(
        t(
            "round.done",
            id=rid,
            calls=summary["calls"],
            turns=summary["tool_turns"],
            tokens=summary["tokens"]["total"],
            s=f"{summary['duration_s']:.0f}",
            spend=effort.fmt(summary["mtok"], cfg),
            window=_window(summary["utilization"]),
            report=key_of(state.root, os.path.join(rdir, "report.md")),
        )
    )
    return {"id": rid, "dir": rdir, "report": report, "costs": summary, "fatal": fatal}


def add_to_ballots(state, rec):
    """Append a finished round to the owner's ballot queue, its points in the report's order."""
    from .report import order_points

    order = [p["id"] for p, _ in order_points(rec.get("points") or [], rec.get("finals") or {})]
    return stack_mod.Ballots(state).add(rec, order, stack_mod.round_title(rec, state))


def _locks_lifted_since_last_round(state, stk):
    """The unlocks since the last finished round (each round saves how long stack-history.jsonl
    was when it ended): the report lists them.
    """
    seen = 0
    rd = state.rounds_dir()
    for d in round_ids(state):
        rj = state.load(os.path.join(rd, d, "round.json")) or {}
        if rj.get("status") == "done":
            seen = max(seen, rj.get("stack_history_n") or 0)
    out = []
    for h in stk.history()[seen:]:
        if h["event"] == "unlock":
            lk = h["lock"]
            out.append(
                {
                    "object": h["object"],
                    "id": lk["id"],
                    "by": lk["by"],
                    "condition": lk["condition"],
                    "how": h.get("how"),
                    "reason": h.get("reason"),
                }
            )
    return out


def _place_locks(state, cfg, ledger, stk, rid, asks):
    """Validate the locks by code, then debit the price (not returned): one per object, one per
    character per round, only on an object in the stack, only with the money.
    """
    price = int(cfg["lock"]["price"])
    placed, refused, seen = [], [], set()
    for cid, ask in asks:
        item = {
            "character": cid,
            "object": (ask.get("object") or "").strip(),
            "condition": " ".join((ask.get("condition") or "").split()),
            "why": " ".join((ask.get("why") or "").split()),
        }
        why_not = None
        if cid in seen:
            why_not = t("round.lock_second")
        elif not item["object"] or not item["condition"] or not item["why"]:
            why_not = t(
                "round.lock_unfilled", fields=", ".join(k for k in ("object", "condition", "why") if not item[k])
            )
        elif not any(o["id"] == item["object"] for o in stk.objects()):
            why_not = t("round.lock_no_object", id=item["object"])
        elif stk.get(item["object"]).get("lock"):
            why_not = t("round.lock_taken", id=item["object"], lock=stk.get(item["object"])["lock"]["id"])
        elif ledger.balance(cid) < price:
            why_not = t("round.no_tokens", bal=int(ledger.balance(cid)), price=price)
        seen.add(cid)
        if why_not:
            item["reason"] = why_not
            refused.append(item)
            continue
        tx = ledger.lock(
            cid, price, rid, item["object"], "lock on {}: {}".format(item["object"], item["condition"][:80])
        )
        lock = stk.lock(item["object"], cid, item["condition"], item["why"], rid, tx["id"], price)
        item.update(id=lock["id"], tx=tx["id"], price=price, title=stk.get(item["object"])["title"])
        placed.append(item)
    return placed, refused


def _orders_text(orders):
    out = []
    for o in orders:
        out.append(t("round.order_head", id=o["id"], name=characters.name(o["character"]), round=o["round"]))
        out += [
            t("round.order_command", command=o["command"], seeds=o["seeds"], hardware=o["hardware"]),
            t("round.order_threshold", text=o["threshold"]),
            t("round.order_forecast", text=o["forecast"]),
            t("round.order_why", text=o["why"]),
        ]
        out += [t("round.order_result", text=r) for r in o.get("results") or []]
        if o.get("note"):
            out.append(t("round.order_note", text=o["note"]))
    return "\n".join(out)


def _brainstorm_check(state, cfg, ledger, rid, proposals, invalid, votes, took_part, genders):
    """The quorum decides every proposal; the one approved is paid at once (the fee is not
    returned), its topic file written and its entry queued. Returns what the report shows.
    """
    if not proposals and not invalid:
        return None
    log = extras.Brainstorms(state)
    history: dict[str, int] = {}
    for it in log.items():
        history[it["initiator"]] = history.get(it["initiator"], 0) + 1
    results = extras.evaluate(proposals, votes, took_part, ledger.balances(), cfg, history, genders)
    out = {"quorum": cfg["brainstorm"]["quorum"], "proposals": [], "approved": None}
    for r in results:
        item = {k: r[k] for k in ("id", "initiator", "topic", "why", "questions", "status", "reasons", "fees")}
        item["votes"] = {cid: list(v) if v else None for cid, v in r["votes"].items()}
        item["took_part"] = {cid: bool(took_part.get(cid)) for cid in characters.IDS}
        if r["status"] == "approved":
            bid = log.next_id()
            txs = [
                ledger.brainstorm_fee(
                    cid,
                    r["fees"][cid],
                    rid,
                    bid,
                    "initiator" if cid == r["initiator"] else "member",
                    "the team's brainstorm {}: «{}»".format(bid, r["topic"][:80]),
                )
                for cid in characters.IDS
                if r["fees"][cid] > 0
            ]
            entry = {
                "id": bid,
                "round": rid,
                "initiator": r["initiator"],
                "topic": r["topic"],
                "why": r["why"],
                "questions": r["questions"],
            }
            path = extras.write_topic(state, cfg, entry, genders.get(r["initiator"]))
            log.add(
                bid,
                "approved",
                round=rid,
                initiator=r["initiator"],
                topic=r["topic"],
                why=r["why"],
                questions=r["questions"],
                topic_file=path,
                votes=item["votes"],
                fees=[x["id"] for x in txs],
            )
            item.update(brainstorm=bid, topic_file=path, fee_txs=[x["id"] for x in txs])
            out["approved"] = bid
        out["proposals"].append(item)
    out["proposals"] += invalid
    return out


def _brainstorm_failed(state, ledger, entry, rid, reason):
    """The brainstorm round died on a fatal error (or never ran): every fee comes back."""
    entries = ledger.entries()
    refunds = [
        ledger.brainstorm_refund(ledger.get(x, entries), reason, round_id=rid)["id"] for x in entry.get("fees") or []
    ]
    extras.Brainstorms(state).add(
        entry["id"], "failed" if rid else "cancelled", reason=reason, refunds=refunds, ran_in=rid
    )
    return refunds


def _place_orders(state, cfg, ledger, rid, asks, snap_dir):
    """Validate the orders by code, then debit the price: one per character per round."""
    if not asks:
        return None
    log = extras.Orders(state)
    price = int(cfg["orders"]["price"])
    placed, refused, seen = [], [], set()
    for cid, stage, ask in asks:
        o, why_not = extras.check_order(ask, snap_dir, cfg)
        if o is None and why_not is None:
            continue  # left empty
        item = {"character": cid, "stage": stage, "command": " ".join(str(ask.get("command") or "").split())}
        second = cid in seen
        if second:
            why_not = t("round.order_second")
        elif o is not None and ledger.balance(cid) < price:
            why_not = t("round.no_tokens", bal=int(ledger.balance(cid)), price=price)
        if why_not:
            item["reason"] = why_not
            refused.append(item)
            if not second:
                seen.add(cid)
            continue
        seen.add(cid)
        oid = log.next_id()
        tx = ledger.order(cid, price, rid, oid, "order {}: {}".format(oid, o["command"][:80]))
        log.add(
            oid,
            "queued",
            character=cid,
            round=rid,
            stage=stage,
            tx=tx["id"],
            price=price,
            **{k: o[k] for k in (*extras.ORDER_FIELDS, "script")},
        )
        item.update(id=oid, tx=tx["id"], price=price, **{k: o[k] for k in extras.ORDER_FIELDS})
        placed.append(item)
    return {"placed": placed, "refused": refused}


def _calls(n):
    return t("round.n_call" if n == 1 else "round.n_calls", n=n)


def _window(u):
    if not u or u.get("before") is None:
        return t("round.window_na")
    return "{:.0f}% → {:.0f}%".format(u["before"] * 100, u["after"] * 100)


def _cost_summary(costs, guard=None):
    total = sum(c.get("cost_usd") or 0.0 for c in costs)
    tok = {"input": 0, "cache_read": 0, "cache_write": 0, "output": 0}
    for c in costs:
        for k in tok:
            tok[k] += (c.get("usage") or {}).get(k, 0)
    tok["total"] = sum(tok.values())
    return {
        "calls": len(costs),
        "mtok": round(sum(c.get("mtok") or 0.0 for c in costs), 6),
        "mtok_from_cost_calls": sum(1 for c in costs if effort.by_cost_only(c)),
        "stream_calls": sum(1 for c in costs if c.get("usage_from_stream")),
        "total_usd": round(total, 6),
        "unknown_cost_calls": sum(1 for c in costs if c.get("cost_usd") is None),
        "duration_s": round(sum(c.get("duration_s") or 0.0 for c in costs), 1),
        "turns": sum(c.get("num_turns") or 0 for c in costs),
        "tool_turns": sum(c.get("tool_turns") or 0 for c in costs),
        "tokens": tok,
        "utilization": {"before": guard.util_first, "after": guard.util_last} if guard else None,
        "by_model": _by(costs, "model"),
        "items": costs,
    }


def _by(costs, key):
    out = {}
    for c in costs:
        k = c.get(key)
        d = out.setdefault(k, {"calls": 0, "mtok": 0.0, "usd": 0.0})
        d["calls"] += 1
        d["mtok"] = round(d["mtok"] + (c.get("mtok") or 0.0), 6)
        d["usd"] = round(d["usd"] + (c.get("cost_usd") or 0.0), 6)
    return out


def _w(state, path, text):
    state.atomic_write(path, text)  # a text of the round (storage/texts.py): a new version when its bytes differ


def _wj(state, path, obj):
    state.save(path, obj)
    state.touch(path)


def _print_resume_plan(out, state, cfg, rec, cast, stk):
    """`round --resume R --dry-run`: what the aborted pass kept, the calls still to make, the spend so far."""
    rdir = os.path.join(state.rounds_dir(), rec["id"])
    saved = saved_answers(state, rdir)
    old = state.load(os.path.join(rdir, "costs.json")) or {}

    def names(ids):
        return ", ".join(characters.name(c) for c in ids)

    out(t("round.dry_run"))
    out(
        t("round.resume_died", id=rec["id"], kind=rec["kind"])
        if rec.get("status") == "running"
        else t(
            "round.resume_aborted",
            id=rec["id"],
            kind=rec["kind"],
            at=rec.get("finished") or "?",
            reason=(rec.get("reason") or "—")[:200],
        )
    )
    out(t("round.resume_kept", calls=", ".join("{}-{}".format(*k) for k in sorted(saved)) or t("round.nothing")))
    r1_closed = any(stage == "r2" for _, stage in saved)
    r1 = [] if r1_closed else [c for c in cast if (c, "r1") not in saved]
    out(
        t("round.resume_r1_calls", names=names(r1))
        if r1
        else t("round.resume_r1_closed")
        if r1_closed
        else t("round.resume_r1_none")
    )
    if rec.get("only"):
        out(t("round.resume_r2_solo"))
    else:
        r2 = [c for c in characters.IDS if (c, "r2") not in saved]
        out(t("round.resume_r2_calls", names=names(r2)) if r2 else t("round.resume_r2_none"))
    out(
        t("round.resume_lock_skipped")
        if stk.empty()
        else t("round.resume_lock", cap=effort.fmt(cfg["lock"]["budget_mtok"], cfg))
    )
    out(
        t(
            "round.resume_spent",
            calls=len(old.get("items") or []),
            spend=effort.fmt(old.get("mtok") or 0.0, cfg),
            budget=effort.fmt(cfg["round"]["budget_mtok"], cfg),
            max=cfg["round"]["max_calls"],
        )
    )


def _print_plan(out, cfg, kind, b, points, r1_prompts, balances, sch1, readable, only=None, lock_pass=True):
    out(t("round.dry_run"))
    if only:
        out(t("round.plan_solo", name=characters.name(only)))
    out(t("round.plan_kind", kind=kind))
    for s in b.sources:
        out(f"  - {s}")
    for c in b.cuts:
        out(t("round.plan_cut", cut=c))
    out(
        t(
            "round.plan_points",
            n=len(points),
            ids=", ".join(p["id"] for p in points[:20]) + (" …" if len(points) > 20 else ""),
        )
    )
    out(t("round.plan_layout", layout=cfg["prompt_layout"], n=len(json.dumps(sch1))))
    sys_sizes = {len(s) for s, _ in r1_prompts.values()}
    for cid, (s, u) in r1_prompts.items():
        out(
            t(
                "round.plan_prompt",
                name=f"{characters.name(cid):<17}",
                balance=f"{balances[cid]:3d}",
                system=f"{len(s):6d}",
                system_tok=len(s) // 3,
                user=f"{len(u):6d}",
                user_tok=len(u) // 3,
            )
        )
    if len(sys_sizes) == 1 and cfg["prompt_layout"] == "cache" and not only:
        out(t("round.plan_cached"))
    f = cfg["free"]
    tools = ",".join(cfg["tools"]) or t("round.none")
    out(t("round.plan_pass", model=cfg["model"], effort=cfg["effort"] or t("round.not_passed"), tools=tools))
    out(t("round.plan_dirs"))
    for d in readable:
        out(f"  --add-dir {d}")
    missing = [d for d in cfg["read_dirs"] if not os.path.isdir(os.path.expanduser(d))]
    for d in missing:
        out(t("round.plan_dir_missing", dir=d))
    out(t("round.plan_deny", n=len(cfg["deny_read"])))
    out(t("round.plan_calls", per_pct=f"{effort.per_pct(cfg):g}", usd=f"{effort.usd_per_mtok(cfg):g}"))
    n = len(r1_prompts)
    out(
        t(
            "round.plan_r1",
            calls=_calls(n),
            turns=f["max_tool_turns_r1"],
            cap=effort.fmt(f["budget_mtok_r1"], cfg),
            s=f["timeout_s"],
        )
    )
    if only:
        out(t("round.plan_r2_solo"))
    else:
        out(
            t(
                "round.plan_r2",
                calls=_calls(n),
                turns=f["max_tool_turns_r2"],
                cap=effort.fmt(f["budget_mtok_r2"], cfg),
                s=f["timeout_s"],
            )
        )
    out(
        t(
            "round.plan_caps",
            budget=effort.fmt(cfg["round"]["budget_mtok"], cfg),
            max=cfg["round"]["max_calls"],
            scaled=t("round.plan_scaled") if only else "",
        )
    )
    out(
        t(
            "round.plan_fuse",
            pct=f"{cfg['round']['stop_at_utilization'] * 100:.0f}",
            share=effort.share(cfg["round"]["stop_at_utilization"], cfg),
        )
    )
    out(t("round.plan_stakes"))
    bc, oc = cfg["brainstorm"], cfg["orders"]
    out(
        t(
            "round.plan_standing",
            list=", ".join("{} «{}»".format(q["id"], q["title"]) for q in cfg["standing_questions"]) or t("round.none"),
        )
    )
    if only:
        out(t("round.plan_brainstorm_solo"))
    else:
        out(t("round.plan_brainstorm_team", quorum=bc["quorum"], initiator=bc["fee_initiator"], other=bc["fee_other"]))
    out(t("round.plan_orders_line", price=oc["price"], hardware="/".join(oc["hardware"])))
