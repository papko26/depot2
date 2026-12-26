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
- By the fix (`second`, `gates.recheck_by_fix`): a stale check is still a whole one to the gates, but the check after it
  judges only what the fix touches. The fix (`fix_of`): the files whose own changes differ between the two heads, the
  base merged in left out. Judged anew (`due_marks`): what was violated, a line that names a file of the fix, an «ok»
  that names no file of the PR, and whatever else the checker finds the fix touches; its file may leave the rest out,
  and those marks stand on the new check under the name of the run that gave them. A file that leaves out one that is
  due is refused. The marks alone go by this rule: the scan of the PR's head is run anew, whole, when it is stale.
"""

import hashlib
import re
import shlex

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


def by_fix(cfg):
    """Whether a second check judges only what the fix since the last one touches (`gates.recheck_by_fix`)."""
    return (cfg.get("gates") or {}).get("recheck_by_fix") is not False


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


def path_of(header):
    """The path a `diff --git a/P b/P` line gives (a rename: the new one); git quotes one with other than ASCII."""
    if not header.endswith('"'):
        return header.rpartition(" b/")[2]
    raw = header.rpartition('"b/')[2][:-1]
    return (
        raw.encode("latin-1", "replace").decode("unicode_escape").encode("latin-1", "replace").decode(errors="replace")
    )


def changes_of(diff):
    """The PR's own changes as {changes: one id, files: {path: its own}}, by the rule of `git patch-id --stable`: each
    file's diff hashed without its `index` and hunk-header lines and with every whitespace taken away (a blank line
    counts for nothing), the files' hashes summed (their order does not count). An empty diff: None and no files.
    A binary file is hashed with its `index` line: nothing else in the diff tells one version of it from another.
    """
    parts, cur, index = [], None, ""
    for line in (diff or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("diff "):
            cur, index = [], ""
            parts.append((path_of(line), cur))
        elif line.startswith("index "):
            index = line
        elif cur is not None and line.startswith(("Binary files ", "GIT binary patch")):
            cur.append(index)
        bare = "".join(line.split())
        if cur is None or not bare or line.startswith(("index ", "@@")):
            continue
        cur.append(bare)
    total, files = 0, {}
    for path, lines in parts:
        n = int(hashlib.sha1("\n".join(lines).encode(), usedforsecurity=False).hexdigest(), 16)
        total = (total + n) % (1 << 160)
        files[path] = (files.get(path, 0) + n) % (1 << 160)  # (a file that became a link: two parts of one path)
    return {"changes": f"{total:040x}" if parts else None, "files": {p: f"{n:040x}"[:16] for p, n in files.items()}}


def changes_id(diff):
    """The PR's own changes as one id (changes_of)."""
    return changes_of(diff)["changes"]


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
    """{repo, head, changes, files} of PR N as it is now (head and repo: what the caller read already; repo alone: where a
    record keeps it, marks.kept_repo — the head is read there).
    """
    if repo is None or head is None:
        repo, head = pr_head(state, cfg, n, branch, repo)
    return {"repo": repo, "head": head, **changes_of(pr_diff(state, cfg, n, repo))}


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


# --- a second check, by the fix ---------------------------------------------------------------------------------


def fix_of(old, new):
    """The files whose own changes differ between two heads of a PR ({files}: changes_of), sorted; None: not known (a
    check filed before it kept its files, a PR that was not read).
    """
    a, b = old.get("files"), new.get("files")
    if a is None or b is None:
        return None
    return sorted(p for p in {*a, *b} if a.get(p) != b.get(p))


def names(text, path):
    """Whether a mark's line names the file: its path, or its name alone."""
    return re.search(r"(?<!\w)%s(?!\w)" % re.escape(path.rpartition("/")[2]), text or "") is not None  # noqa: UP031


def due_marks(prev, fix, labels):
    """{label: why} — the marks of the check `prev` that the one after it judges anew (labels: today's principles):
    violated; a line that names a file of the fix; an «ok» that names no file of the PR, so nothing says the fix leaves
    it be. An entry of the memory check that was violated goes as «222 <id>».
    """
    out = {}
    for k, m in prev["marks"].items():
        named = sorted(p for p in {*prev["files"], *fix} if names(m.get("text"), p))
        hit = [p for p in named if p in fix]
        if k not in labels:
            continue
        if m["mark"] == "bad":
            out[k] = t("checks.due_bad")
        elif hit:
            out[k] = hit[0]
        elif fix and m["mark"] == "ok" and not named:
            out[k] = t("checks.due_unnamed")
    bad222 = [i["id"] for i in (prev.get("m222") or {}).get("items") or () if i["mark"] == "bad"]
    return {**out, **{"222 " + i: t("checks.due_bad") for i in bad222}}


def second(state, cfg, refs, given, aid=None):
    """{ref: (the check on it, the fix since)} for the cars a second check goes on with: the setting is on, and the
    check on the car is the one the run was given at its start (`over`) or its own (`aid`: it files again), of the same
    PR, its files known. All of them or none: one car with no such check (coupled after it) has no marks to stand, so
    the whole locomotive is checked whole.
    """
    from . import marks

    out = {}
    for r in refs if by_fix(cfg) else ():
        prev = marks.holder(state, cfg, r)[1].get("check") or {}
        fix = fix_of(prev, given)
        same = str(prev.get("pr")) == str(given.get("pr")) and prev.get("repo") == given.get("repo")
        if fix is not None and same and prev.get("agent") in (given.get("over"), aid):
            out[r] = (prev, fix)
    return out if len(out) == len(refs) else {}


def stand(prev, fix, parsed, labels):
    """(the marks of `prev` that stand beside the file's, each with the run, the time and the head that gave it; what the
    file leaves out though it is due).
    """
    due, got = due_marks(prev, fix, labels), parsed["marks"]
    ids = [i["id"] for i in parsed["m222"]["items"]]

    def judged(k):
        return k in got or (k.startswith("222 ") and any(k[4:].startswith(i) or i.startswith(k[4:]) for i in ids))

    left = [f"{k} ({why})" for k, why in due.items() if not judged(k)]
    who = {k: prev.get(k) for k in ("agent", "at", "head")}
    return {k: {**who, **m} for k, m in prev["marks"].items() if k in labels and k not in got and k not in due}, left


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
    """What a run of the role `check` is given at its start: ({pr, repo, head, changes, files} of the car's PR as it is
    now, the round of the check and `over`: the run whose check it goes on from (second); the PR's body; the lines that
    say why GitHub could not be read — the check then binds to the changes when filed).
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
    given = dict(now, pr=pr, round=n, over=(recs[0].get("check") or {}).get("agent"))
    if not second(state, cfg, [ref, *(c.get("carries") or ())], given):
        given.pop("over")
    return given, str(d.get("body") or ""), []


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
    L += second_lines(state, cfg, [ag["car"], *(c.get("carries") or ())], given, {x["label"] for x in pl})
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


def second_lines(state, cfg, refs, given, labels):
    """The start's lines of a second check: the fix, what is judged anew, what stands."""
    over = second(state, cfg, refs, given) if given.get("over") else {}
    if refs[0] not in over:
        return []
    prev, fix = over[refs[0]]
    due = [
        ("" if r == refs[0] else r + " ") + f"{k} ({why})"
        for r, (p, f) in over.items()
        if r == refs[0] or p.get("own")
        for k, why in due_marks(p, f, labels).items()
    ]
    cmd = "git diff {} {} -- {}".format(prev["head"], given["head"], " ".join(shlex.quote(p) for p in fix))
    return [
        t("checks.start_fix", id=prev["agent"], head=str(prev["head"])[:7], n=len(fix), cmd=cmd)
        if fix
        else t("checks.start_no_fix", id=prev["agent"], head=str(prev["head"])[:7]),
        t("checks.start_due", id=prev["agent"], due="; ".join(due) or "—"),
    ]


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
        bound = {k: given.get(k) for k in ("repo", "head", "changes", "files", "over")}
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

    over = second(state, cfg, refs, dict(bound, pr=pr), aid)
    stood, left = {}, []
    for r, (parsed, own) in {cref: (mine, True), **carried}.items():
        if r in over:
            # a pulled car that had a section of its own is answered in one: the lead's lines do not clear its marks
            apart = r != cref and (own or over[r][0].get("own"))
            said = parsed if own or not apart else {"marks": {}, "m222": {"items": []}}
            stood[r], miss = stand(*over[r], said, labels)
            left += [f"{r} {x}" if apart else x for x in miss]
    if cref in over and over[cref][1] and not mine["marks"] and not left:
        left = [t("checks.due_any")]
    if left:
        prev = next(iter(over.values()))[0]
        what = "; ".join(dict.fromkeys(left))
        raise marks.MarksError(t("checks.due", id=prev["agent"], head=str(prev.get("head") or "?")[:7], what=what))

    def filed(r, parsed, own=None):
        out = {
            "agent": aid,
            "run": ag.get("agent_id"),
            "at": at,
            "pr": int(pr),
            "repo": bound.get("repo"),
            "head": bound.get("head"),
            "changes": bound.get("changes"),
            "files": bound.get("files"),
            "marks": {k: {"mark": m["mark"], "text": m["text"]} for k, m in parsed["marks"].items()} | stood.get(r, {}),
        }
        if parsed["m222"]["found"]:
            out["m222"] = {k: parsed["m222"][k] for k in ("searched", "none", "items")}
        elif r in over and over[r][0].get("m222"):  # none of it violated: stand said so
            out["m222"] = over[r][0]["m222"]
        if own is not None:
            out["own"] = own
        return out

    ms = [m["mark"] for m in mine["marks"].values()]
    lines += marks.parsed_lines(
        mine,
        t("checks.read_lines", id=aid, n=len(ms), ok=ms.count("ok"), na=ms.count("na"), bad=ms.count("bad")),
    )
    if stood.get(cref):
        prev = over[cref][0]
        lines.append(t("checks.stood", id=prev["agent"], head=str(prev["head"])[:7], labels=", ".join(stood[cref])))
    out = {"ref": cref, "lines": lines, "back": None}

    def violated(r, v):  # the priority 1 «violated» the gate counts from this check (a mark by hand beats it)
        return [
            (r, i["label"], i["text"])
            for i in v["items"]
            if i["priority"] == 1 and i["mark"] == "bad" and i["by"] == aid
        ] + [(r, "222 " + h, None) for h in v["gate"].get("bad222") or ()]

    bad = []
    for r, (parsed, own) in carried.items():
        save(state, cfg, r, filed(r, parsed, own), by, pl)
        x, xrec = marks.holder(state, cfg, r)
        v = marks.of(xrec, pl, side(cfg, x.recs(), x.stage(), xrec, stale=False))
        bad += violated(r, v)
        lines.append(t("marks.read_carried_own" if own else "marks.read_carried", ref=r, text=v["text"]))
    save(state, cfg, cref, filed(cref, mine), by, pl)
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
        "stood": {k: m["agent"] for k, m in filed["marks"].items() if m.get("agent")} or None,
        "bad222": [i["id"] for i in (filed.get("m222") or {}).get("items") or () if i.get("mark") == "bad"] or None,
        "own": filed.get("own"),
        "passed": v["gate"]["passed"],
        "by": by,
    }
    car._save_rec("check", **{k: x for k, x in row.items() if x is not None})
    return rec
