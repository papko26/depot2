"""Reflection: rewrite the portraits of the characters the owner's actions touched.

Gate: a character reflects only when something changed for it since its last reflection: an
owner payout, refund, forfeit, fine or order settlement for it, or an owner decision about it (or
about everyone). The code's auto refunds and the team's own brainstorm fees and orders do not count.
One call each.
The code stores the new portrait as a new version and keeps every old one. No background loop:
this runs only when called. A reflection's prompts are texts of the depot's database
(reflections/<id>/*.md, storage/texts.py); its raw streams stay files in reflections/<id>/raw/.
"""

import os
import shutil

from . import characters, effort, extras, i18n, prompts, push, schema
from .executors import (
    CallFailed,
    CallSpec,
    FatalError,
    describe,
    run_call,
    total_tokens,
)
from .i18n import t
from .ledger import OWNER_TYPES, Decisions, Ledger
from .persona import Persona, genders
from .round import Guard, RoundStop, round_ids, system_file, to_utc
from .store import now_iso


def changes_since(state, cid, entries=None, decisions=None):
    """The owner's ledger actions and decisions about cid after its last reflection."""
    m = Persona(state, cid).meta()
    ls = m.get("reflected_ledger_seq", 0)
    ds = m.get("reflected_decision_seq", 0)
    entries = Ledger(state).entries() if entries is None else entries
    decisions = Decisions(state).records() if decisions is None else decisions
    owner = [e for e in entries if e["character"] == cid and e["type"] in OWNER_TYPES and e["seq"] > ls]
    dec = [d for d in decisions if d["character"] in (cid, "all") and d["seq"] > ds]
    return owner, dec


def mark_reflected(state, cid):
    Persona(state, cid).update_meta(
        reflected_ledger_seq=Ledger(state).last_seq(),
        reflected_decision_seq=Decisions(state).last_seq(),
        reflected_at=now_iso(),
    )


OUTCOME = i18n.Labels("reflect.outcome", ("moved", "burn", "refund"))


def owner_lines(owner, dec):
    """The owner's acts about a character as (ts, line), oldest first: ledger actions and decisions on one time line."""
    lines = []
    for e in owner:
        where = " ".join(x for x in (e.get("round"), e.get("point")) if x)
        common = {"date": e["ts"][:10], "where": (f" ({where})") if where else "", "reason": e.get("reason") or ""}
        if e["type"] == "forfeit":
            line = t("reflect.forfeit", stake=int(e.get("stake", 0)), **common)
        elif e["type"] == "fine":
            if -e["amount"] == e.get("asked", -e["amount"]):
                line = t("reflect.fine", amount=int(e["amount"]), **common)
            else:
                line = t("reflect.fine_part", amount=int(e["amount"]), asked=int(e["asked"]), **common)
        elif e["type"] == "order_settle":
            line = t(
                "reflect.settle",
                order=e.get("order"),
                outcome=OUTCOME.get(e.get("outcome"), e.get("outcome")),
                amount="%+d" % e["amount"],  # noqa: UP031
                **common,
            )
        else:
            line = t(
                "reflect.payout" if e["type"] == "payout" else "reflect.refund",
                amount="%+d" % e["amount"],  # noqa: UP031
                **common,
            )
        lines.append((e["ts"], line))
    for d in dec:
        where = " ".join(x for x in (d.get("round"), d.get("point")) if x)
        line = t(
            "reflect.decision_all" if d["character"] == "all" else "reflect.decision",
            date=d["ts"][:10],
            where=(f" ({where})") if where else "",
            text=d["text"],
        )
        lines.append((d["ts"], line))
    return sorted(lines, key=lambda x: to_utc(x[0]))  # stable: a ledger action before a decision of the same second


def owner_facts(owner, dec):
    return "\n".join(line for _, line in owner_lines(owner, dec)) or t("prompts.none")


VOTE = i18n.Labels("reflect.vote", ("yes", "no"))


def _said(state, rdir, cid, stage):
    """The character's own answer of one pass (answers/<cid>-<stage>.json) as it gave it; {} when it gave none."""
    return state.load(os.path.join(rdir, "answers", f"{cid}-{stage}.json")) or {}


def _positions(points, answer):
    """An answer's positions, stakes and comments in point order, every comment whole."""
    by_id = {}
    for it in answer.get("points") or []:
        by_id.setdefault(it["id"], it)
    return prompts.compact_answer(points, by_id, max_comment=None)


def _order(o, stage):
    return t("reflect.order", stage=stage, **{k: o.get(k, "") for k in extras.ORDER_FIELDS})


def own_round(rj, rdir, state, cid, gender_of):
    """Everything this character said in one round, whole, and nothing anybody else said but the rebuttals aimed
    at it: its answer of every pass (positions with stakes and comments, main point, verdict, new points, brainstorm
    proposal and votes, orders, lock) and its rebuttals. No clip here: a round goes into the facts whole or not at
    all (facts_text). gender_of: {cid: gender}.
    """
    points = rj.get("points") or []
    a1, a2, a3 = (_said(state, rdir, cid, s) for s in ("r1", "r2", "r3"))
    lines = [_positions(points, a1)]
    if a1.get("main_point"):
        lines.append(t("reflect.main_point", text=a1["main_point"]))
    if a1.get("verdict"):
        lines.append(t("reflect.verdict", verdict=prompts.VERDICT_LABELS.get(a1["verdict"], a1["verdict"])))
    new_ids = [p["id"] for p in points if p.get("source") == "proposal" and p.get("author") == cid]
    for i, p in enumerate(a1.get("proposals") or []):
        pid = new_ids[i] if i < len(new_ids) else "—"
        lines.append(
            t("reflect.proposal", id=pid, title=p["title"], question=p["question"], stake=int(p.get("stake") or 0))
        )
    bp = a1.get("brainstorm_proposal") or {}
    if bp.get("topic") or bp.get("why") or bp.get("questions"):
        lines.append(t("reflect.bs_proposal", topic=bp.get("topic", ""), why=bp.get("why", "")))
        lines += ["  %d. %s" % (i, q) for i, q in enumerate(bp.get("questions") or [], 1)]  # noqa: UP031
    if a1.get("order"):
        lines.append(_order(a1["order"], 1))
    if a2.get("points"):
        lines += [t("reflect.r2_positions"), _positions(points, a2)]
    for v in a2.get("brainstorm_votes") or []:
        lines.append(
            t("reflect.vote_line", proposal=v["proposal"], vote=VOTE.get(v["vote"], v["vote"]), line=v["line"])
        )
    if a2.get("order"):
        lines.append(_order(a2["order"], 2))
    for rb in rj.get("rebuttals") or []:
        if rb.get("from") == cid and rb.get("to") == cid:
            key, other, g = "reflect.rebuttal_self", cid, gender_of.get(cid)
        elif rb.get("from") == cid:
            key, other, g = "reflect.rebuttal_from", rb.get("to"), gender_of.get(cid)
        elif rb.get("to") == cid:
            key, other, g = "reflect.rebuttal_to", rb.get("from"), gender_of.get(rb.get("from"))
        else:
            continue
        lines.append(t(key, gender=g, name=characters.name(other), point=rb.get("point", ""), text=rb.get("text", "")))
    lock = a3.get("lock")
    if lock:
        lines.append(t("reflect.lock", object=lock["object"], condition=lock["condition"], why=lock["why"]))
    return lines


def rounds_since(state, cid, since_iso):
    """This character's own words in the rounds after its last reflection, oldest round first (own_round)."""
    rd = state.rounds_dir()
    out = []
    since = to_utc(since_iso) if since_iso else None
    gs = genders(state)
    found = []
    for d in round_ids(state):
        rj = state.load(os.path.join(rd, d, "round.json"))
        if not rj or rj.get("status") != "done":
            continue
        made = to_utc(rj["created"])
        if since and made <= since:
            continue
        found.append((made, d, rj))
    for _, d, rj in sorted(
        found, key=lambda f: f[:2]
    ):  # by creation time, not id: -2 before -10, discuss before ballot
        lines = own_round(rj, os.path.join(rd, d), state, cid, gs)
        out.append("### {}\n{}".format(rj["id"], "\n".join(lines)))
    return out


def facts_text(state, cid, owner, dec, cap):
    """The owner's acts, the character's rounds, its open stakes. One rule gives them room, in this order:
    1. the newest round, whole, even over cap; the open stakes always (a short line each);
    2. older rounds, newest first, each whole while the text stays within cap; the first that does not fit goes, and
       every older one with it (a line counts them);
    3. the owner's acts get what is left, newest first, each line whole; those left out are named in one line.
    Nothing is cut inside a round or an act.
    """
    open_st = Ledger(state).open_stakes(cid=cid)
    stakes = [
        "\n".join("- %s %s: %d" % (e.get("round"), e.get("point"), -e["amount"]) for e in open_st)  # noqa: UP031
        or t("prompts.none")
    ]
    rounds = rounds_since(state, cid, Persona(state, cid).meta().get("reflected_at"))
    acts = owner_lines(owner, dec)

    def text(n_rounds, n_acts):
        left_r, left_a = len(rounds) - n_rounds, acts[: len(acts) - n_acts]
        own = [line for _, line in acts[len(left_a) :]]
        if left_a:
            note = t("reflect.owner_left_out", n=len(left_a), first=left_a[0][0][:10], last=left_a[-1][0][:10])
            own.insert(0, note)
        said = rounds[left_r:]
        if left_r:
            said.insert(0, t("reflect.rounds_left_out", n=left_r))
        return "\n".join(
            [t("reflect.facts_owner"), "\n".join(own) or t("prompts.none"), "", t("reflect.facts_rounds")]
            + (said or [t("prompts.none")])
            + ["", t("reflect.facts_stakes")]
            + stakes
        )

    n_rounds = min(1, len(rounds))
    while n_rounds < len(rounds) and len(text(n_rounds + 1, 0)) <= cap:
        n_rounds += 1
    n_acts = 0
    while n_acts < len(acts) and len(text(n_rounds, n_acts + 1)) <= cap:
        n_acts += 1
    return text(n_rounds, n_acts)


def run_portrait_calls(state, cfg, jobs, label, out=print, runner=None, dry_run=False, source="reflect"):
    """jobs: [(cid, system_text, user_text)] → one call each; the code swaps the portrait.

    Returns {cid: "ok" | "failed: …"}; raises FatalError after recording what it did.
    """
    if runner is None:

        def runner(spec):
            return run_call(spec, cfg, validate=schema.validate)

    rc = cfg["reflect"]
    sch = schema.reflection(cfg)
    if dry_run:
        out(t("round.dry_run"))
        for cid, s, u in jobs:
            out(
                t(
                    "reflect.plan_prompt",
                    name=f"{characters.name(cid):<17}",
                    system=f"{len(s):6d}",
                    system_tok=len(s) // 3,
                    user=f"{len(u):6d}",
                    user_tok=len(u) // 3,
                )
            )
        out(
            t(
                "reflect.planned",
                n=len(jobs),
                model=cfg["model"],
                effort=cfg["effort"] or t("round.not_passed"),
                cap=effort.fmt(rc["budget_mtok"], cfg),
                chars=rc["portrait_max_chars"],
            )
        )
        return {}
    if not jobs:
        return {}
    base = os.path.join(state.path("reflections"), "{}-{}".format(now_iso()[:19].replace(":", ""), label))
    d, n = base, 2
    while os.path.exists(d):
        d, n = "%s-%d" % (base, n), n + 1  # noqa: UP031
    os.makedirs(os.path.join(d, "raw"))
    guard = Guard(cfg)
    costs, status, quarantined = [], {}, []
    own = {}  # the pass's own folder: the executor's copies of the system prompts (system_file)
    try:
        for cid, system_text, user_text in jobs:
            try:
                guard.check(float(rc["budget_mtok"]))
            except RoundStop as e:
                status[cid] = f"skipped: {e}"
                continue
            sys_path = system_file(state, d, system_text, own)
            state.atomic_write(os.path.join(d, f"{cid}.user.md"), user_text)
            raw = os.path.join(d, "raw", f"{cid}.jsonl")
            spec = CallSpec(
                f"{os.path.basename(d)}/{cid}",
                cfg["model"],
                cfg["effort"],
                sys_path,
                user_text,
                sch,
                budget_mtok=rc["budget_mtok"],
                budget_usd=effort.to_usd(rc["budget_mtok"], cfg),
                timeout_s=rc["timeout_s"],
                cwd=d,
                raw_path=raw,
                system=system_text,
            )
            res = None
            try:
                res = runner(spec)
            except CallFailed as e:
                res = e.result or {"call": spec.call_id, "status": "failed", "reason": str(e)}
                status[cid] = f"failed: {e}"
                continue
            except FatalError as e:
                res = e.result or {"call": spec.call_id, "status": "fatal", "reason": str(e)}
                status[cid] = f"fatal: {e}"
                raise
            finally:
                if res is not None:
                    q = push.gate_raw(state, cfg, raw, out)
                    if q:
                        quarantined.append(q)
                    state.touch(raw)
                    res["mtok"] = round(effort.call_mtok(res, cfg), 6)
                    costs.append({k: v for k, v in res.items() if k not in ("structured", "rate_limit")})
                    guard.record(res)
                    out(describe(res, cfg))
            ans = res["structured"]
            p = Persona(state, cid)
            v = p.replace_portrait(
                ans["portrait"],
                source=source,
                cap=rc["portrait_max_chars"],
                call_id=res["call"],
                note=ans.get("what_changed"),
                summary_en=ans.get("summary_en"),
                summary_cap=rc["summary_en_max_chars"],
            )
            mark_reflected(state, cid)
            status[cid] = "ok: v%04d (%d chars%s)" % (  # noqa: UP031
                v["version"],
                v["chars"],
                ", truncated" if v["truncated"] else "",
            )
            out(
                t(
                    "reflect.portrait_line",
                    name=characters.name(cid),
                    v=f"{v['version']:04d}",
                    chars=v["chars"],
                    what=ans.get("what_changed", ""),
                )
            )
    finally:
        if own.get("prompts"):  # the calls are over: the executor's copies go first, whatever follows
            shutil.rmtree(own["prompts"], ignore_errors=True)
        total = sum(c.get("cost_usd") or 0.0 for c in costs)
        tokens = sum(total_tokens(c.get("usage")) for c in costs)
        mtok = sum(c.get("mtok") or 0.0 for c in costs)
        cpath = os.path.join(d, "costs.json")
        state.save(
            cpath,
            {
                "calls": len(costs),
                "mtok": round(mtok, 6),
                "total_usd": round(total, 6),
                "tokens": tokens,
                "duration_s": round(sum(c.get("duration_s") or 0 for c in costs), 1),
                "items": costs,
                "status": status,
                "quarantined": quarantined,
            },
        )
        state.touch(cpath)
        out("%s: %d calls, %d tokens, %s" % (label, len(costs), tokens, effort.fmt(mtok, cfg)))  # noqa: UP031
    return status


def reflect(state, cfg, only=None, dry_run=False, out=print, runner=None):
    led = Ledger(state)
    entries = led.entries()
    decisions = Decisions(state).records()
    balances = led.balances(entries)
    rules = prompts.reflect_rules(cfg, genders(state))
    jobs, skipped = [], []
    for cid in [only] if only else characters.IDS:
        owner, dec = changes_since(state, cid, entries, decisions)
        if not owner and not dec:
            skipped.append(cid)
            continue
        p = Persona(state, cid)
        ident = prompts.identity(p, cid, balances[cid])
        facts = facts_text(state, cid, owner, dec, cfg["reflect"]["facts_max_chars"])
        task = t("reflect.task")
        jobs.append((cid, rules, ident + "\n\n" + facts + "\n\n" + task))
    for cid in skipped:
        out(t("reflect.skipped", name=characters.name(cid)))
    status = run_portrait_calls(state, cfg, jobs, "reflect", out=out, runner=runner, dry_run=dry_run)
    return status, skipped
