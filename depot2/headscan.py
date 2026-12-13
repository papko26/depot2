"""The depot's own private scan of a car's PR head at the stage «check» (checks.py): under its rule the DoD's item
`scan` counts this scan's verdict, not the words `stack post --scan` hands in.

- The rule (`rule`): the checker's (checks.under_rule: `gates.principles_by: check`, the day `gates.principles_since`)
  — the stage «check» holds both of its independent checks —, `scan` among the DoD's items, and a project's scan that
  is not `false` (`gates.scan: false`: the project goes without one, and the words count as before).
- When (`gate`): as the car moves into the stage «check» (`car stage REF check`) and at the gates (`stack post`,
  `merge add`, `tracks car check REF --from-pr`), when the scan on the car is missing, stale or an error. Stale: the
  rule of the checker's marks (checks.staleness): a commit that changes the PR's own changes; the base merged in keeps
  it. The views read the record only: no GitHub, no scan.
- What: the tree of the PR's head where the PR is open (marks.pr_view: the project's repo or one of `pr_repos`), as
  GitHub archives it (`gh api repos/R/tarball/SHA`, the rule of `git archive`), unpacked into a throwaway folder that
  is removed after the scan: its files and folders only — a link is left out, counted, and the scan's line says so.
  The command: `gates.scan` with `gates.scan_args` ({dir}: the folder), assembled once (`command`), run by one rule
  of the call (`run_scan`); every setting of the scan is read through `gates` (`scan_setting`, `scan_args`, …). Its
  last line exactly CLEAN: clean; a last line that starts with `gates.scan_dirty`: dirty (with none set: any other
  last line with exit 0 or 1); any other end (a scan that failed, the time out, no scan, no tree): an error.
- What it records on the car (its `scan`, a history row): the verdict, the exit code or why it could not run, the PR,
  its head and own changes, when, by which command and gate, how many links of the tree were left out. Never what
  the scan found: the depot's records go into the backup's export, and a finding there would stop the backup's own
  scan; the user gets the verdict and a command to look at the findings in a console (`look`).
- dirty: at the stage «check» the car goes back to the build (as a checker's «violated» does); elsewhere the gate holds.
"""

import os
import shlex
import shutil
import tarfile
import tempfile

from . import checks, i18n
from .config import SCAN_ARGS, SCAN_TIMEOUT_S
from .i18n import t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars.lifecycle import HANDED, ON_SLOT
from .store import now_iso

VERDICTS = ("clean", "dirty", "error")
STATE_LABELS = i18n.Labels("headscan.state", VERDICTS)
# with no `gates.scan_dirty`: a scan that ran and did not say CLEAN; any other exit code is its own failure (an error)
DIRTY_CODES = (0, 1)
# what a user runs to see the findings in a console: the same tree, the same scan (never in the depot's records)
LOOK = (
    'd=$(mktemp -d) && gh api repos/{repo}/tarball/{head} | tar -xz -C "$d" --strip-components=1 && {scan}; rm -rf "$d"'
)


def rule(cfg, recs, stage):
    """Whether the depot's scan counts for the car's DoD item `scan` (the module's head)."""
    from .gates import dod_items

    return scan_setting(cfg) is not False and "scan" in dod_items(cfg) and checks.under_rule(cfg, recs, stage)


def gates(cfg):
    """The settings' `gates` (none: an empty one): the one way every setting of the scan is read."""
    return cfg.get("gates") or {}


def scan_setting(cfg):
    """`gates.scan` as the settings give it: the scan's command, None (not set) or False (the project has none)."""
    return gates(cfg).get("scan")


def scan_args(cfg):
    return list(gates(cfg).get("scan_args") or SCAN_ARGS)


def scan_dirty(cfg):
    """The word the scan's last line starts with when it found something (`gates.scan_dirty`), or None."""
    return gates(cfg).get("scan_dirty") or None


def scan_timeout_s(cfg):
    """Whole seconds (config.check refuses any other), never floored."""
    return gates(cfg).get("scan_timeout_s") or SCAN_TIMEOUT_S


def command(cfg):
    """The scan's command as the config names it, {dir} for the folder: `gates.scan` and `gates.scan_args`. The one
    assembly: the record keeps it (cmd_text), a user's console runs it (look), the depot runs it (run).
    """
    return [str(scan_setting(cfg) or ""), *(str(x) for x in scan_args(cfg))]


def cmd_text(cfg):
    """The command as the record keeps it."""
    return " ".join(command(cfg))


def look(cfg, repo, head):
    """The command that shows a user the findings in a console: the head's tree into a throwaway folder, the scan."""
    words = []
    for x in command(cfg):
        x = os.path.expanduser(x)
        words.append('"$d"'.join(shlex.quote(p) if p else "" for p in x.split("{dir}")))
    return LOOK.format(repo=repo, head=head, scan=" ".join(words))


# --- the run -----------------------------------------------------------------------------------------------------


def unpack(tgz, dest):
    """GitHub's tarball into dest, its top folder (owner-name-sha) taken away: only folders and files, each inside
    dest. A link (symbolic or hard) is never made: the scan reads what dest holds, and a link could lead it out of
    dest. → how many links were left out (the scan's line says so: its target was not scanned).
    """
    root = os.path.realpath(dest)
    links = 0
    with tarfile.open(tgz, "r:gz") as tar:
        for m in tar:
            rel = os.path.normpath(m.name.partition("/")[2]) if "/" in m.name else ""
            if not rel or rel == "." or os.path.isabs(rel) or rel.split(os.sep)[0] == "..":
                continue
            path = os.path.join(root, rel)
            if m.issym() or m.islnk():
                links += 1
            elif m.isdir():
                os.makedirs(path, exist_ok=True)
            elif m.isfile():
                src = tar.extractfile(m)
                if src is None:
                    continue
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with src, open(path, "wb") as f:
                    shutil.copyfileobj(src, f)
    return links


def run_scan(sh, cmd, timeout, dirty_word=None, **subs):
    """The private scan, one rule of the call (the depot's scan of a PR's head at the stage «check»): cmd — the scan
    and its args (`command`), {name} substituted (merge.argv_of) — run at a low priority from the temp folder.
    → (verdict, argv, exit code): "clean" (its last line exactly CLEAN, push.is_clean), "dirty" (it found something:
    its last line starts with `dirty_word`, gates.scan_dirty; with none set, any other last line with exit 0 or 1,
    DIRTY_CODES), "unsaid" (it ended with neither: it failed, an error), "missing" (no executable file), "timeout".
    Its lines never come back: they name private things.
    """
    from .backup import _nice
    from .merge import argv_of
    from .push import is_clean, last_line

    argv = argv_of(cmd, **subs)
    if not (os.path.isfile(argv[0]) and os.access(argv[0], os.X_OK)):
        return "missing", argv, None
    code, out, _ = sh.run(_nice(argv), cwd=tempfile.gettempdir(), timeout=timeout)
    if code is None:
        return "timeout", argv, None
    if is_clean(out):
        return "clean", argv, code
    said = code in DIRTY_CODES if dirty_word is None else last_line(out).startswith(dirty_word)
    return ("dirty" if said else "unsaid"), argv, code


def scan_folder(sh, cfg, folder):
    """The one scan of a folder by the settings (`command`, `scan_timeout_s`, `scan_dirty`): the PR head's tree here,
    one text's folder in `Texts` (`scan_text`). → (verdict as run_scan gives it, the exit code).
    """
    verdict, _argv, code = run_scan(sh, command(cfg), scan_timeout_s(cfg), dirty_word=scan_dirty(cfg), dir=folder)
    return verdict, code


def scan_text(cfg, name, body):
    """The scan of one text before it is written: a throwaway folder with the one file `name` holding `body`, the
    settings' scan over it. → None: nothing to hold it back (clean, or no scan to run: `gates.scan` null or false —
    the gates of the DoD hold as before); else the word of what stopped it, never what the scan found: "dirty",
    "unsaid" (it failed), "missing", "timeout".
    """
    if not scan_setting(cfg):
        return None
    from .merge import Sh

    d = tempfile.mkdtemp(prefix="depot2-text-scan-")
    try:
        with open(os.path.join(d, os.path.basename(name) or "text"), "w", encoding="utf-8", newline="") as f:
            f.write(body)
        verdict, _ = scan_folder(Sh(), cfg, d)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return None if verdict == "clean" else verdict


def fetch(rider, repo, head, dest, timeout):
    """The tree of `head` in `repo` into dest (unpack). → (None, the links left out), or (why it could not be read,
    None).
    """
    from .merge import clip

    tgz = os.path.join(os.path.dirname(dest), "head.tar.gz")

    def run():
        with open(tgz, "wb") as f:
            return rider.sh.run(["gh", "api", f"repos/{repo}/tarball/{head}"], timeout=timeout, stdout=f)

    code, out, err = rider.net_retry("gh api", run)
    if code is None:
        return t("headscan.why.fetch_timeout", s=timeout), None
    if code != 0:
        return clip(" ".join(str(err or out or code).split()), 200), None
    try:
        os.makedirs(dest)
        return None, unpack(tgz, dest)
    except (OSError, tarfile.TarError) as e:
        return clip(str(e), 200), None
    finally:
        os.unlink(tgz)


def run(state, cfg, pr, now, by):
    """The scan of PR N's head (now: {repo, head, changes}) → the record (`scan` on the car): the verdict and how it
    came, never the scan's lines.
    """
    from .merge import Rider

    rec = {
        "verdict": "error",
        "code": None,
        "why": None,
        "error": None,
        "pr": int(pr),
        "repo": now.get("repo"),
        "head": now.get("head"),
        "changes": now.get("changes"),
        "at": now_iso(),
        "by": by,
        "cmd": cmd_text(cfg),
    }
    if not scan_setting(cfg):
        return dict(rec, why="not_set")
    scan = os.path.expanduser(str(scan_setting(cfg)))
    if not (os.path.isfile(scan) and os.access(scan, os.X_OK)):
        return dict(rec, why="missing")
    rider, timeout = Rider(state, cfg), scan_timeout_s(cfg)
    d = tempfile.mkdtemp(prefix="depot2-head-scan-")
    try:
        tree = os.path.join(d, "tree")
        error, links = fetch(rider, rec["repo"], rec["head"], tree, timeout)
        if error is not None:
            return dict(rec, why="fetch", error=error)
        if links:  # none: no word of it
            rec["links"] = links
        word = scan_dirty(cfg)
        verdict, code = scan_folder(rider.sh, cfg, tree)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if verdict in ("missing", "timeout"):
        return dict(rec, why=verdict)
    if verdict == "unsaid":  # it failed: neither CLEAN nor dirty («exit» kept by a record of before)
        return dict(rec, code=code, why="exit" if word is None else "unsaid")
    return dict(rec, verdict=verdict, code=code)


def save(state, cfg, ref, record):
    """The scan on the car's record (or its stack object's), with its history row (no finding: there is none in it)."""
    from . import marks

    car, rec = marks.holder(state, cfg, ref)
    rec["scan"] = record
    car._save_rec("scan", **{k: v for k, v in record.items() if v is not None})


# --- the gate ----------------------------------------------------------------------------------------------------


def side(cfg, recs, stage, rec, stale=None, now=None, error=None):
    """The scan's side of a car: whether its rule counts, the scan filed on the record, at a gate whether it is stale
    against the PR now (None in a view: no GitHub read) or why that could not be read.
    """
    return {
        "rule": rule(cfg, recs, stage),
        "filed": (rec or {}).get("scan"),
        "stage": stage,
        "stale": stale,
        "now": now,
        "error": error,
    }


def of_car(cfg, rec, recs=None, stage=None):
    """The side as a view shows it, with no read of the PR."""
    return side(cfg, recs or [rec or {}], stage or (rec or {}).get("stage"), rec)


def gate(state, cfg, ref, pr, by, repo=None, head=None, now=None):
    """At the entry into the stage «check» and at a gate: the scan on the car, fresh against PR N now (repo, head,
    now: what the caller read already); scanned anew when there is none, it is stale or it was an error. A dirty one
    at the stage «check» sends the car back to the build. → {side, verdict, lines, wrote, back}; None when the car is
    not under the rule.
    """
    from . import marks
    from .modules.railway.cars.errors import StageError
    from .modules.railway.cars.service import CarService

    car, rec = marks.holder(state, cfg, ref)
    if car.car is not None and car.car.get("in"):  # a pulled car's PR is its locomotive's: the scan is the locomotive's
        return gate(state, cfg, car.car["in"], pr, by, repo, head, now)
    recs, stage = car.recs(), car.stage()
    if not rule(cfg, recs, stage):
        return None
    cref = car.car_ref or ref
    branch = next((r.get("branch") for r in recs if r.get("branch")), None)
    pr = pr or next((r.get("pr") for r in recs if r.get("pr")), None)
    repo = repo or marks.kept_repo(recs, pr)  # where a record keeps it open: read there, never guessed
    filed, stale, error, wrote = rec.get("scan"), None, None, False
    if not pr:
        error = t("checks.no_pr", ref=cref)
    elif filed is not None:
        stale, now, error = checks.staleness(state, cfg, pr, filed, branch, repo, head, now=now)
    if pr and (filed is None or stale or error or filed.get("verdict") == "error"):
        try:
            if now is None or "changes" not in now:
                if repo is None or head is None:
                    repo, head = checks.pr_head(state, cfg, pr, branch, repo)
                now = checks.changes_now(state, cfg, pr, branch, repo, head)
        except marks.MarksError as e:
            error = str(e)
        else:
            filed, stale, error, wrote = run(state, cfg, pr, now, by), False, None, True
            for r in [cref, *((car.car or {}).get("carries") or ())]:  # a locomotive's PR: the cars it pulls too
                save(state, cfg, r, filed)
    sd = {"rule": True, "filed": filed, "stage": stage, "stale": stale, "now": now, "error": error}
    v = verdict(sd, cref)
    lines, back = [line(sd, cref, cfg)], None
    if v["dirty"] and stage == "check":
        back = t("headscan.back_why", head=str(filed.get("head") or "?")[:7])
        try:
            CarService(state, cfg, cref).move("build", why=back, by=by)
            lines.append(t("checks.back", ref=cref, build=stage_labels.stage_name("build"), why=back))
            wrote = True
        except StageError as e:
            lines.append(t("checks.back_refused", ref=cref, error=str(e)))
            back = None
    return {"side": sd, "verdict": v, "lines": lines, "wrote": wrote, "back": back}


def failure(f):
    """Why a scan ended in an error, in words."""
    why = f.get("why")
    if why in ("exit", "unsaid"):
        return t("headscan.why." + why, code=f.get("code"))
    if why == "fetch":
        return t("headscan.why.fetch", error=f.get("error") or "?")
    return t("headscan.why." + (why if why in ("not_set", "missing", "timeout") else "unknown"))


def state_word(f):
    if f.get("verdict") == "error":
        return t("headscan.state_error", what=failure(f))
    return STATE_LABELS.get(f.get("verdict"), str(f.get("verdict")))


def verdict(sd, ref=None):
    """The DoD's item `scan` by the depot's scan: {passed, dirty, why (what holds it), cell}."""
    f = sd.get("filed")
    head = str((f or {}).get("head") or "?")[:7]
    why, dirty = None, False
    if f is None:
        why = t("headscan.gate_none", check=stage_labels.stage_name("check"))
    elif sd.get("error"):
        why = t("headscan.gate_unread", error=sd["error"])
    elif sd.get("stale"):
        why = t("headscan.gate_stale", head=head, now=str((sd.get("now") or {}).get("head") or "?")[:7])
    elif f.get("verdict") == "dirty":
        dirty = True
        why = t("headscan.gate_dirty", head=head, cmd=i18n.command(f"car show {ref}") if ref else "")
    elif f.get("verdict") != "clean":
        why = t("headscan.gate_error", head=head, what=failure(f))
    cell = t("headscan.cell", state=state_word(f), head=head) if f else t("headscan.cell_none")
    return {"passed": why is None, "dirty": dirty, "why": why, "cell": cell}


def line(sd, ref=None, cfg=None):
    """The scan's line in `car show`, `tracks car check` and at a gate: the verdict, the PR and its head, when, by
    which gate, and whether it counts; for a dirty one or an error, the command that shows a user what it found.
    """
    f = sd.get("filed")
    if f is None:
        return t("headscan.line_none", check=stage_labels.stage_name("check"))
    v = verdict(sd, ref)
    if not sd.get("rule"):
        tail = t("headscan.tail_beside")
    elif v["passed"]:
        tail = t("headscan.tail_counts")
    elif sd.get("stale") or sd.get("error"):
        tail = "; " + v["why"]
    else:
        tail = t("headscan.tail_held")
    out = t(
        "headscan.line",
        state=state_word(f),
        pr=f.get("pr"),
        head=str(f.get("head") or "?")[:7],
        at=str(f.get("at") or "?")[:16].replace("T", " "),
        by=f.get("by") or "?",
        tail=tail,
    )
    if f.get("links"):
        out += " " + t("headscan.links", n=f["links"])
    if f.get("verdict") != "clean" and cfg is not None and f.get("repo") and f.get("head"):
        out += " " + t("headscan.look", cmd=look(cfg, f["repo"], f["head"]))  # the command last: nothing after it
    return out


def view(sd, ref=None, cfg=None):
    """The scan as `car show --json`, the board and the web view show it; None: none filed, and not under the rule or
    not yet built (a planning stage, scrapped before its PR).
    """
    f = sd.get("filed")
    if f is None and (not sd.get("rule") or sd.get("stage") not in (*ON_SLOT, *HANDED)):
        return None
    v = verdict(sd, ref)
    return {
        "rule": bool(sd.get("rule")),
        "verdict": (f or {}).get("verdict"),
        "pr": (f or {}).get("pr"),
        "head": (f or {}).get("head"),
        "at": (f or {}).get("at"),
        "by": (f or {}).get("by"),
        "code": (f or {}).get("code"),
        "stale": sd.get("stale"),
        "passed": v["passed"] if sd.get("rule") else None,
        "cell": v["cell"],
        "line": line(sd, ref, cfg),
    }
