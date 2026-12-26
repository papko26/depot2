"""The principles' check by a fresh agent: the stage «check» between the build (or the docs) and the acceptance, the
agents' role `check`, and the checker's marks the gates count for priority 1 (`gates.principles_by: check`).

- The rule (`under_rule`): `gates.principles_by` is "check", and the car was not handed in before
  `gates.principles_since` — the day of the move that took it past the build (into the acceptance, the merge queue,
  rolling or arrived) by its stage rows; a car past the build with no such row predates them and keeps the author's
  verdict, as one not yet handed in never does. "author" (the default): the PR body's lines count (marks.py), as before;
  a check filed anyway is shown beside them.
- The checker: `agents start REF --role check` at the stage «check» on a car with a PR (agents.py); its run is new to
  the car (`fresh_unmet`): not a run that built, documented or fixed it, nor one taken over from those, and started
  after the car's last move into the check. It files its marks with `tracks car check REF --agent ag-NNNN --file
  FILE`: the file's «Principles check» section, read by marks.parse (a locomotive's file split as its PR body is,
  marks.split: a part per car it pulls). The marks go on the car (`check`: the agent, its run, when, the PR, its head,
  the PR's own changes, the marks), never into the PR body (its author edits that); a «violated» of priority 1 sends
  the car back to the build with its line for the reason, and the next check is a new agent's.
- Beside the build (`beside`, `gates.check_beside_build`): the car at the stage «check» with its PR on it, the check
  starts though the run that built it still lives; what that run pushes later makes the check stale, as any commit. The
  car's run stays the builder's in every view and for its locomotive (agentsbase.work_first).
- Stale (`staleness`, its rule `stale_of`; the depot's scan of the PR's head goes by it too, headscan.py): a check is
  bound to the PR's own changes against its base — `changes_id`, the rule of `git patch-id --stable` on `gh pr diff`
  (whitespace, line numbers and the files' order ignored). A commit that changes them makes the check stale and the
  gates do not count it; the base merged into the branch with the PR's own changes as they were keeps it (the head
  moved, the changes did not). The gates read it (`stack post`, `merge add`, `tracks car check REF --from-pr`); the
  views do not call GitHub and show the head the check was filed on.
"""

import hashlib

from . import briefs, i18n
from .agentsbase import parse_ts, windows_of
from .i18n import t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .store import now_iso

BY = ("author", "check")
WORKERS = ("build", "docs", "mergefix")  # the roles whose runs never check the car they worked on


def by(cfg):
    """Who sets the priority 1 marks the gates count: "author" (the PR body's lines) or "check" (the checker's)."""
    v = (cfg.get("gates") or {}).get("principles_by") or "author"
    return v if v in BY else "author"


def beside(cfg):
    """Whether a check starts while a run of WORKERS is still live on the car (`gates.check_beside_build`)."""
    return (cfg.get("gates") or {}).get("check_beside_build") is not False


def since(cfg):
    """The rule's day (`gates.principles_since`, YYYY-MM-DD), or None: every car."""
    day = (cfg.get("gates") or {}).get("principles_since")
    return str(day)[:10] if day else None


def handed_day(recs, stage):
    """The day of the hand-in the car is on now: None when it is not past the build; else the day of its latest move
    into a stage past the build from one before it, by the stage rows of its records; "" when no row says it (a car
    from before the rows).
    """
    if stage not in stage_lifecycle.HANDED:
        return None
    days = [
        str(row.get("at") or "")[:10]
        for r in recs
        for row in r.get("stages") or []
        if row.get("stage") in stage_lifecycle.HANDED and row.get("from") not in stage_lifecycle.HANDED
    ]
    return max([d for d in days if d] or [""])


def mem222_since(cfg):
    """The day from which a filed check must carry the sub-section «222» (`gates.mem222_since`, YYYY-MM-DD), or None:
    never required (a sub-section filed anyway is read and counts at the gate).
    """
    day = (cfg.get("gates") or {}).get("mem222_since")
    return str(day)[:10] if day else None


def under_rule(cfg, recs, stage):
    """Whether the checker's marks count for the car's priority 1 (the module's head)."""
    if by(cfg) != "check":
        return False
    day, handed = since(cfg), handed_day(recs, stage)
    return day is None or handed is None or handed >= day


def side(cfg, recs, stage, rec, stale=None, now=None, error=None):
    """The checker's side of a car's verdict (marks.evaluate): whether its rule counts for priority 1, the check filed on
    the record (`check`), the car's stage; at a gate, whether the check is stale, the PR's changes now, or why they
    could not be read.
    """
    return {
        "rule": under_rule(cfg, recs, stage),
        "filed": (rec or {}).get("check"),
        "stage": stage,
        "stale": stale,
        "now": now,
        "error": error,
    }


# --- the PR's own changes ----------------------------------------------------------------------------------------


def changes_id(diff):
    """The PR's own changes as one id, by the rule of `git patch-id --stable`: each file's diff hashed without its
    `index` and hunk-header lines and with every whitespace taken away (a blank line counts for nothing), the files'
    hashes summed (their order does not
    count). None for an empty diff.
    """
    files, cur = [], None
    for line in (diff or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("diff "):
            cur = []
            files.append(cur)
        bare = "".join(line.split())
        if cur is None or not bare or line.startswith(("index ", "@@")):
            continue
        cur.append(bare)
    total = 0
    for lines in files:
        total = (total + int(hashlib.sha1("\n".join(lines).encode(), usedforsecurity=False).hexdigest(), 16)) % (
            1 << 160
        )
    return "%040x" % total if files else None  # noqa: UP031


def pr_head(state, cfg, n, branch=None, repo=None):
    """(the repo PR N is open in, its head SHA): marks.pr_view (repo: where a record keeps it). MarksError when it
    cannot be read.
    """
    from .marks import pr_view

    repo, d = pr_view(state, cfg, n, branch, repo)
    return repo, d.get("headRefOid")


def pr_diff(state, cfg, n, repo):
    """`gh pr diff N -R REPO`: the PR's own changes against its base, as GitHub shows them. MarksError on a failure."""
    from .marks import MarksError
    from .merge import Rider

    code, out, err = Rider(state, cfg).gh("pr", "diff", str(n), "-R", repo)
    if code != 0:
        raise MarksError(t("checks.diff_unread", n=n, error=" ".join(str(err or out or code).split())[:200]))
    return out or ""


def changes_now(state, cfg, n, branch=None, repo=None, head=None):
    """{repo, head, changes} of PR N as it is now (head and repo: what the caller read already; repo alone: where a
    record keeps it, marks.kept_repo — the head is read there).
    """
    if repo is None or head is None:
        repo, head = pr_head(state, cfg, n, branch, repo)
    return {"repo": repo, "head": head, "changes": changes_id(pr_diff(state, cfg, n, repo))}


def stale_of(filed, now):
    """The one rule of freshness for what is bound to a PR's head and own changes — the checker's marks, the depot's
    scan (headscan.py): the same head is fresh; else stale when the PR's own changes now ({head, changes}) differ from
    the ones it was bound to (none read: stale). The base merged in moves the head, not the changes.
    """
    if now.get("head") and now["head"] == filed.get("head"):
        return False
    return now.get("changes") is None or now["changes"] != filed.get("changes")


def staleness(state, cfg, n, filed, branch=None, repo=None, head=None, now=None):
    """(stale, now, error) of `filed` (a check, a scan) against PR N as it is now (stale_of): the same head — fresh,
    with no diff read; else the PR's own changes against the ones it was bound to. now: the PR as the caller read it
    already ({repo, head, changes}: another record's freshness read it), else read here. error: why it could not be
    read (stale None).
    """
    from .marks import MarksError

    if now is not None and now.get("head") and "changes" in now:
        return stale_of(filed, now), now, None
    try:
        if repo is None or head is None:
            repo, head = pr_head(state, cfg, n, branch, repo)
        if head and head == filed.get("head"):
            return False, {"repo": repo, "head": head, "changes": filed.get("changes")}, None
        now = changes_now(state, cfg, n, branch, repo, head)
    except MarksError as e:
        return None, None, str(e)
    return stale_of(filed, now), now, None


# --- the checker: a fresh agent ---------------------------------------------------------------------------------


def rounds(recs):
    """How many times the car moved into the stage «check» (its records' rows): a run started for one round of the check
    files only in that round.
    """
    return max((sum(1 for row in r.get("stages") or [] if row.get("stage") == "check") for r in recs), default=0)


def entered(recs):
    """When the car last moved into the stage «check» (its records' rows), or None."""
    ats = [
        row.get("at") for r in recs for row in r.get("stages") or [] if row.get("stage") == "check" and row.get("at")
    ]
    return max(ats, key=lambda a: parse_ts(a) or 0) if ats else None


def fresh_unmet(ags, ag, ref, refs, recs):
    """Why the run `ag` may not file the check of car `ref` (refs: it and the cars it pulls): its role is the check on
    that car; its run is attached (the depot checks it) and no run that worked on these cars in a role of WORKERS (nor
    the record itself); it was started in the car's current round of the check (at or after its last move into it). []
    when it may.
    """
    out = []
    if ag.get("role") != "check" or ag.get("car") != ref:
        out.append(t("checks.not_check_run", id=ag["id"], role=ag.get("role"), car=ag.get("car"), ref=ref))
    run, path = ag.get("agent_id"), ag.get("transcript")
    if not run:
        out.append(t("checks.no_run", id=ag["id"], cmd=i18n.command("agents attach %s RUN" % ag["id"])))  # noqa: UP031
    refs = set(refs)
    for other in [ag, *[x for x in ags.data["agents"] if x is not ag]]:
        worked = [w for w in windows_of(other) if w["car"] in refs and w["role"] in WORKERS]
        if not worked:
            continue
        if other is ag:
            out.append(t("checks.worked_self", id=ag["id"], car=worked[0]["car"], role=worked[0]["role"]))
        elif (run and other.get("agent_id") == run) or (path and other.get("transcript") == path):
            out.append(
                t("checks.run_worked", run=run or path, id=other["id"], car=worked[0]["car"], role=worked[0]["role"])
            )
    came, given = entered(recs), (ag.get("check") or {}).get("round")
    if came and (
        (given is not None and given != rounds(recs)) or (parse_ts(ag.get("started")) or 0) < (parse_ts(came) or 0)
    ):
        out.append(t("checks.started_before", id=ag["id"], at=str(came)[:16].replace("T", " ")))
    return out


def start_check(state, cfg, c, ref):
    """What a run of the role `check` is given at its start: ({pr, repo, head, changes} of the car's PR as it is now and
    the round of the check, the PR's body, the lines that say why GitHub could not be read — the check then binds to
    the changes when filed).
    """
    from .locomotive import branch_of
    from .marks import MarksError, kept_repo, pr_view
    from .modules.railway.cars.service import CarService
    from .tracks import Tracks

    branch, pr = branch_of(Tracks(state, cfg), c)
    recs = CarService(state, cfg, ref).recs()
    n = rounds(recs)
    try:
        repo, d = pr_view(state, cfg, pr, branch, kept_repo(recs, pr))
        now = changes_now(state, cfg, pr, branch, repo, d.get("headRefOid"))
    except MarksError as e:
        return {"pr": pr, "round": n}, None, [t("checks.start_unread", pr=pr, error=str(e))]
    return dict(now, pr=pr, round=n), str(d.get("body") or ""), []


def start_lines(state, cfg, ag, body):
    """What `agents start REF --role check` prints for the run (the orchestrator gives it on): the PR, its head and how
    to take its own changes, the car's brief, the author's lines, the third check's principles, how to file the marks.
    Not the builder's report: a fresh check reads the changes, the brief and the principles.
    """
    from . import marks
    from .principles import Principles, label
    from .tracks import Tracks

    tr = Tracks(state, cfg)
    _, c = tr.car(ag["car"])
    given = ag.get("check") or {}
    pr, repo = given.get("pr"), given.get("repo") or "OWNER/REPO"
    L = [t("checks.start_head", pr=pr, repo=repo, head=str(given.get("head") or "?")[:12])]
    L.append(t("checks.start_diff", cmd=f"gh pr diff {pr} -R {repo}"))
    if not briefs.of_ref(state, ag["car"])[1]:  # the brief itself is named once, with the rules (cli._texts_given)
        L.append(t("checks.start_no_brief"))
    if c.get("carries"):
        L.append(t("checks.start_carries", cars=", ".join(c["carries"])))
    pl = marks.plist(state, cfg)
    if body is not None:
        p = marks.parse(body, {x["label"] for x in pl})
        L.append(t("checks.start_author", section=marks.section(), n=len(p["marks"])))
        L += [
            "- {}: {}{}".format(k, marks.MARK_LABELS[m["mark"]], " — " + m["text"] if m["text"] else "")
            for k in [x["label"] for x in pl]
            if (m := p["marks"].get(k))
        ]
    L.append(t("checks.start_principles"))
    for e in Principles(state, cfg).checked():
        p1 = next((x["priority"] for x in pl if x["id"] == e["id"]), 2) == 1
        L.append(
            "- {} ({}) {}{}".format(
                label(e),
                t("marks.kind_gate") if p1 else t("marks.kind_score"),
                e.get("title") or "",
                " — " + e["text"] if e.get("text") and e.get("text") != e.get("title") else "",
            )
        )
    L.append(
        t(
            "checks.start_file",
            cmd=i18n.command("tracks car check {} --agent {} --file FILE".format(ag["car"], ag["id"])),
            section=marks.section(),
            format=marks.format_line(),
        )
    )
    L.append(t("checks.start_222", queries=t("marks.m222_head")))
    L.append(t("checks.start_fresh"))
    return L


# --- the filing ---------------------------------------------------------------------------------------------------


def file(state, cfg, ref, aid, body, by="tracks car check"):
    """`tracks car check REF --agent ag-NNNN --file FILE`: the checker's marks on the car (and on every car its
    locomotive pulls), bound to the PR's own changes its run was given at its start (else read now); a priority 1
    «violated» sends the car back to the build. Returns {ref, lines, verdict, back}; MarksError when nothing was written.
    """
    from . import marks
    from .agents import AgentError, Agents
    from .modules.railway.cars.errors import StageError
    from .modules.railway.cars.service import CarService

    car, rec = marks.holder(state, cfg, ref)
    cref = car.car_ref or ref
    if car.car is not None and car.car.get("in"):
        raise marks.MarksError(t("checks.file_rides", ref=cref, lead=car.car["in"]))
    stage = car.stage()
    if stage != "check":
        raise marks.MarksError(
            t(
                "checks.file_stage",
                ref=cref,
                stage=stage_labels.stage_name(stage),
                check=stage_labels.stage_name("check"),
            )
        )
    pr = next((r.get("pr") for r in car.recs() if r.get("pr")), None)
    if not pr:
        raise marks.MarksError(t("checks.no_pr", ref=cref))
    pl = marks.plist(state, cfg)
    if not pl:
        raise marks.MarksError(t("cli.checks_empty"))
    try:
        ags = Agents(state, cfg)
        ag = ags.get(aid)
    except AgentError as e:
        raise marks.MarksError(str(e))  # noqa: B904
    refs = [cref, *((car.car or {}).get("carries") or ())]
    why = fresh_unmet(ags, ag, cref, refs, car.recs())
    if why:
        raise marks.MarksError(t("checks.not_fresh", id=aid, ref=cref, why="; ".join(why)))
    labels = {p["label"] for p in pl}
    mine, carried = marks.split(state, cfg, cref, body, labels)
    if not mine["found"]:
        raise marks.MarksError(t("checks.no_section", section=marks.section(), format=marks.format_line()))
    branch = next((r.get("branch") for r in car.recs() if r.get("branch")), None)
    kept = marks.kept_repo(car.recs(), pr)  # where a record keeps the PR open: read there, never guessed
    given = ag.get("check") or {}
    lines = []
    if given.get("changes") and str(given.get("pr")) == str(pr):
        bound = {k: given.get(k) for k in ("repo", "head", "changes")}
        stale, _, error = staleness(state, cfg, pr, bound, branch, kept)
        if stale:
            lines.append(t("checks.stale_already", id=aid, head=str(bound["head"] or "")[:7]))
        elif error:
            lines.append(t("checks.stale_unread", error=error))
    else:
        try:
            bound = changes_now(state, cfg, pr, branch, kept)
        except marks.MarksError as e:
            raise marks.MarksError(t("checks.bind_unread", pr=pr, error=str(e)))  # noqa: B904
    at = now_iso()
    for parsed in [mine, *[p for p, own in carried.values() if own]]:
        if parsed["m222"]["junk"]:
            no, text = parsed["m222"]["junk"][0]
            raise marks.MarksError(t("checks.junk_222", head=t("marks.m222_head"), no=no, line=text))
    day222 = mem222_since(cfg)
    if day222 and at[:10] >= day222:  # one refusal, one line, before anything is written
        for parsed in [mine, *[p for p, own in carried.values() if own]]:
            if not parsed["m222"]["found"] or not parsed["m222"]["searched"]:
                raise marks.MarksError(t("checks.no_222", head=t("marks.m222_head"), day=day222))

    def filed(parsed, own=None):
        out = {
            "agent": aid,
            "run": ag.get("agent_id"),
            "at": at,
            "pr": int(pr),
            "repo": bound.get("repo"),
            "head": bound.get("head"),
            "changes": bound.get("changes"),
            "marks": {k: {"mark": m["mark"], "text": m["text"]} for k, m in parsed["marks"].items()},
        }
        if parsed["m222"]["found"]:
            out["m222"] = {k: parsed["m222"][k] for k in ("searched", "none", "items")}
        if own is not None:
            out["own"] = own
        return out

    ms = [m["mark"] for m in mine["marks"].values()]
    lines += marks.parsed_lines(
        mine,
        t("checks.read_lines", id=aid, n=len(ms), ok=ms.count("ok"), na=ms.count("na"), bad=ms.count("bad")),
    )
    out = {"ref": cref, "lines": lines, "back": None}

    def violated(r, v):  # the priority 1 «violated» the gate counts from this check (a mark by hand beats it)
        return [
            (r, i["label"], i["text"])
            for i in v["items"]
            if i["priority"] == 1 and i["mark"] == "bad" and i["by"] == aid
        ] + [(r, "222 " + h, None) for h in v["gate"].get("bad222") or ()]

    bad = []
    for r, (parsed, own) in carried.items():
        save(state, cfg, r, filed(parsed, own), by, pl)
        x, xrec = marks.holder(state, cfg, r)
        v = marks.of(xrec, pl, side(cfg, x.recs(), x.stage(), xrec, stale=False))
        bad += violated(r, v)
        lines.append(t("marks.read_carried_own" if own else "marks.read_carried", ref=r, text=v["text"]))
    save(state, cfg, cref, filed(mine), by, pl)
    car, rec = marks.holder(state, cfg, cref)
    out["verdict"] = marks.of(rec, pl, side(cfg, car.recs(), car.stage(), rec, stale=False))
    bad = violated(cref, out["verdict"]) + bad
    lines.append("{}: {}".format(cref, out["verdict"]["text"]))
    if bad:  # the check counts (its rule) and found a gate violated: back to the build, its lines the reason
        why = t(
            "checks.back_why",
            id=aid,
            lines="; ".join(
                ("%s " % r if r != cref else "") + "%s: %s" % (k, x or marks.MARK_LABELS["bad"])  # noqa: UP031
                for r, k, x in bad
            ),
        )
        try:
            CarService(state, cfg, cref).move("build", why=why, by=f"{by} --agent {aid}")
            out["back"] = why
            lines.append(t("checks.back", ref=cref, build=stage_labels.stage_name("build"), why=why))
        except StageError as e:
            lines.append(t("checks.back_refused", ref=cref, error=str(e)))
    elif out["verdict"]["gate"]["passed"] and out["verdict"]["by"] == "check":
        st = car.obj["id"] if car.obj is not None else cref
        lines.append(t("checks.next_post", cmd=i18n.command(f"stack post {st}")))
    return out


def save(state, cfg, ref, filed, by, pl):
    """The check on the car's record (or its stack object's), with its history row."""
    from . import marks

    car, rec = marks.holder(state, cfg, ref)
    rec["check"] = filed
    v = marks.of(rec, pl, side(cfg, car.recs(), car.stage(), rec, stale=False))
    row = {
        "agent": filed["agent"],
        "run": filed.get("run"),
        "pr": filed["pr"],
        "head": filed.get("head"),
        "changes": filed.get("changes"),
        "marks": {k: m["mark"] for k, m in filed["marks"].items()},
        "bad222": [i["id"] for i in (filed.get("m222") or {}).get("items") or () if i.get("mark") == "bad"] or None,
        "own": filed.get("own"),
        "passed": v["gate"]["passed"],
        "by": by,
    }
    car._save_rec("check", **{k: x for k, x in row.items() if x is not None})
    return rec
