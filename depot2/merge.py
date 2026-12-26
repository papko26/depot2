"""The merge queue, `depot2 merge`.

A PR goes in only on the owner's word, kept verbatim (`merge add <PR> --word "…"`). One runner (`merge run`, its own
lock) takes the PRs one at a time, in the order they were added, so each PR is tested on top of the one before:
  1. sync: the branch's worktree (merge.worktrees/<branch>) gets the fresh base as a merge commit, made in a throwaway
     worktree and fast-forwarded; conflicts: a prepared resolution (`merge resolve add`) or the queue's own rules
     (mergeauto.py, merge.auto); then merge.after_resolve, the push;
  2. ci: the PR's run of merge.ci_workflow on its new head, green, and the full run of its tree on its trial
     (pushed with the sync's push, mergetrials.trial_with_push, or here, mergetrials.own_trial: one rule, a PR merges
     only when that run is green), green;
  3. merge: `gh pr merge`, the car and its stack object done;
  4. deploy: the base's run of the merge commit, its deploy job (merge.deploy_job, or none), the site
     (merge.site_check, or none);
  5. smoke: the main clone fast-forwarded, merge.smoke run in it; its verdict: the plugins' smoke_verdict, else the
     exit code (only when something was deployed);
  6. usage: the plugins' after_merge lines.
While a PR waits for its CI or the deploy, the next ones are tried on top of it (mergetrials.py). A runner pool that is
offline can be swapped through a repository variable (merge.cd_fallback, merge.ci_fallback). A transient failure of git
or gh — the network's, or GitHub's own (a 50x, GraphQL's «Something went wrong») — is tried again (merge.net_retries,
merge.net_retry_s; the merge looks at the PR first; past the last try the stop names the tries and the pause); after
the merge the PR is looked at for its merge commit, and after a push for its new head, by single calls (MERGED_LOOKS,
HEAD_LOOKS); a CI run that failed only on the network is rerun (merge.ci_net_patterns); a merge GitHub holds in progress
for ever after such a failure gets the PR a fresh head, CI on it and the merge again (Rider.nudge, merge.merge_nudges).
A write of the runner waits for the state's lock another command holds up to merge.lock_wait_s (Rider.state_lock).
A failure stops the queue until `merge resume` or `merge drop`, any error of the runner's inside a ride too (it is
never left «riding» with no runner); GitHub not starting a job is no failure.

merge-queue.json         {"next": n, "entries": [...]}: in the order added (merged and dropped ones stay)
merge-history.jsonl      every change
merge-resolutions.json   the prepared resolutions' index; merge-resolutions/<ours>-<theirs> their bodies: a text of
                         the database (UTF-8, its bytes as they are), else a file (a picture)
.merge/                  git-ignored: the runner's lock (run.lock) and its log (run.log, `--ensure`)
"""

import contextlib
import datetime
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

from . import hooks, i18n, mergeauto
from .mergetrials import TrialsMixin, trial_brief, trial_cell
from .mergewt import WorktreesMixin, size_text, wt_text
from .modules.railway.cars import views as car_views
from .storage.repository import BLOB, RESOLUTION_DIR
from .storage.texts import key_of
from .store import LockBusy
from .worktree import link_dirs

FILE = "merge-queue.json"
HISTORY = "merge-history.jsonl"
RES_INDEX = "merge-resolutions.json"
RES_DIR = RESOLUTION_DIR
RUN_DIR = ".merge"
RUN_LOCK = "run.lock"
RUN_LOCK_TRIES = (10, 0.1)
RUN_LOG = "run.log"  # `merge run --ensure`'s runner writes here (.merge/: git ignores it)
RUN_LOG_MAX = 4 * 1024 * 1024  # past it, run.log becomes run.log.1 at the next start
ENSURE_WAIT_S = 10.0  # `--ensure` watches its runner start this long: the lock taken, or its exit and the log's tail

OPEN = ("waiting", "riding", "github", "stopped")
SHOWN = ("riding", "github", "stopped", "waiting")  # the counts' order: what rides first
STATUSES = ("waiting", "riding", "github", "stopped", "merged", "dropped")
STATUS_LABELS = i18n.Labels("merge.status", STATUSES)
STEPS = ("sync", "ci", "merge", "deploy", "smoke", "usage")
STEP_LABELS = i18n.Labels("merge.step", STEPS)
WHERE_LABELS = i18n.Labels("merge.where", ("slot", "post", "queue"))  # a stack object's place, in the dry run
SMOKE_LABELS = i18n.Labels("merge.smoke", ("ok", "skipped", "bad"))
OK_CONCLUSIONS = ("success", "skipped", "neutral")
BAD_CONCLUSIONS = ("failure", "timed_out", "cancelled", "startup_failure", "action_required", "stale")
NOT_STARTED = ("queued", "waiting", "pending", "requested")
BLOB_RE = re.compile(rf"^{BLOB}$")
RE_LOG_MERGED = re.compile(i18n.rx("in.merge.log_merged"))  # a log line of a car marked merged, in any language


def means(cap=False):
    """What the merge queue is, in one line (cap: its first letter a capital)."""
    m = i18n.t("merge.means")
    return m[:1].upper() + m[1:] if cap else m


CLOCK = time.time
SLEEP = time.sleep


def stamp(t=None):
    """The queue clock's time as the depot writes it (store.now_iso's format: local, with its offset)."""
    lt = time.localtime(CLOCK() if t is None else t)
    off = time.strftime("%z", lt)
    return time.strftime("%Y-%m-%dT%H:%M:%S", lt) + off[:3] + ":" + off[3:]


class MergeError(ValueError):
    """A refused command: nothing changed."""


class Stop(Exception):
    """The PR's ride failed: the queue stops here. files: the conflicting files no rule resolved (a conflict)."""

    def __init__(self, reason, files=None) -> None:
        Exception.__init__(self, reason)
        self.reason = reason
        self.files = list(files or [])


class GithubExit(Exception):
    """GitHub has not started the job for merge.github_wait_max_min: the runner leaves it waiting."""


class Dropped(Exception):
    """`merge drop` took the entry out while it rode."""


# --- small helpers -------------------------------------------------------------------------------------


def epoch(iso):
    try:
        return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()  # noqa: FURB162
    except (AttributeError, ValueError):
        return None


def hhmm(iso):
    return (iso or "?")[:16].replace("T", " ")


def age(iso, now=None):
    from .stack import age_ru

    return age_ru(iso, now)


def clip(text, n=160):
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def expand(p):
    return os.path.expanduser(p) if isinstance(p, str) else p


def argv_of(cmd, **subs):
    out = []
    for x in cmd:
        x = expand(str(x))
        for k, v in subs.items():
            x = x.replace(f"{{{k}}}", v)
        out.append(x)
    return out


class Sh:
    def __init__(self, env=None) -> None:
        self.env = env

    def run(self, argv, cwd=None, timeout=None, env_extra=None, input_text=None, stdout=None):
        """→ (exit code or None on a timeout, stdout, stderr); stdout: a binary file the output goes to instead."""
        from .push import run_group

        env = dict(os.environ if self.env is None else self.env)
        env.update(env_extra or {})
        try:
            return run_group(list(argv), env, timeout, cwd=cwd, stdout=stdout)
        except OSError as e:
            return 127, "", f"{argv[0]}: {e}"


# --- the queue's file ----------------------------------------------------------------------------------


class MergeQueue:
    def __init__(self, state) -> None:
        self.state = state
        self.path = state.path(FILE)
        self.history_path = state.path(HISTORY)
        self.data = state.load(self.path) or {"next": 1, "entries": []}

    def entries(self, open_only=False):
        return [e for e in self.data["entries"] if not open_only or e["status"] in OPEN]

    def get(self, ref):
        """mq-NNNN, or a PR (#N or N): its open entry, else its latest."""
        ref = str(ref).strip()
        if ref.startswith("mq-"):
            for e in self.data["entries"]:
                if e["id"] == ref:
                    return e
            raise MergeError(i18n.t("merge.no_entry", id=ref))
        try:
            n = int(ref.lstrip("#"))
        except ValueError:
            raise MergeError(i18n.t("merge.bad_entry", ref=repr(ref)))  # noqa: B904
        mine = [e for e in self.data["entries"] if e["pr"] == n]
        if not mine:
            raise MergeError(i18n.t("merge.pr_not_queued", n=n))
        live = [e for e in mine if e["status"] in OPEN]
        return (live or mine)[-1]

    def stopped(self):
        for e in self.data["entries"]:
            if e["status"] == "stopped":
                return e
        return None

    def head(self):
        """The entry the runner takes next: the first open one; None when the queue is stopped or empty."""
        for e in self.data["entries"]:
            if e["status"] == "stopped":
                return None
            if e["status"] in ("riding", "github", "waiting"):
                return e
        return None

    def save(self, event, eid, **fields):
        self.state.save(self.path, self.data)
        self.state.touch(self.path)
        rec = {"ts": stamp(), "event": event, "entry": eid}
        rec.update({k: v for k, v in fields.items() if v is not None})
        self.state.append_event(self.history_path, rec)
        self.state.touch(self.history_path)
        return rec

    def new_id(self):
        eid = "mq-%04d" % self.data["next"]  # noqa: UP031
        self.data["next"] += 1
        return eid

    def history(self):

        return self.state.events(self.history_path)


def log_line(e, text):
    e.setdefault("log", []).append(f"{stamp()[:19]} {clip(text, 400)}")


# --- prepared conflict resolutions ---------------------------------------------------------------------


class Resolutions:
    """A conflict is resolved only from a resolution worked out and tested beforehand, keyed by the two
    sides' blobs (ours = the branch's, theirs = main's) and checked against the file's path. Its body is a text of the
    depot's database when its bytes are one by the texts' rule (strict UTF-8: a BOM and CRLF kept as they are), else a
    file merge-resolutions/<key> (a picture); applied, it writes exactly the bytes it was added with (body()).
    """

    def __init__(self, state) -> None:
        self.state = state
        self.path = state.path(RES_INDEX)
        self.dir = state.path(RES_DIR)
        self.data = state.load(self.path) or {"items": []}

    def items(self):
        return list(self.data["items"])

    def find(self, ours, theirs):
        key = f"{ours}-{theirs}"
        for it in self.data["items"]:
            if it["key"] == key:
                return it
        return None

    def file_of(self, it):
        """merge-resolutions/<key>: the key of its text, or the path of its file (a picture)."""
        return os.path.join(self.dir, it["key"])

    def body(self, it):
        """The bytes the resolution was added with (their sha256 in the index): its text's, else its file's; None
        when neither holds them.
        """
        import hashlib

        path = self.file_of(it)
        text = self.state.read_text(path) if self.state.text_key(path) else None
        if text is not None and hashlib.sha256(text.encode("utf-8")).hexdigest() == it["sha256"]:
            return text.encode("utf-8")
        if os.path.isfile(path):
            with open(path, "rb") as f:
                data = f.read()
            if hashlib.sha256(data).hexdigest() == it["sha256"]:
                return data
        return None

    def _save(self):
        self.state.save(self.path, self.data)
        self.state.touch(self.path)

    def add(self, file, ours, theirs, src, note=None, replace=False):
        file = (file or "").strip()
        while file.startswith("./"):
            file = file[2:]
        if not file or file.startswith("/") or ".." in file.split("/"):
            raise MergeError(i18n.t("merge.res_bad_file", file=repr(file)))
        for name, b in (("--ours", ours), ("--theirs", theirs)):
            if not BLOB_RE.match(b or ""):
                raise MergeError(
                    i18n.t(
                        "merge.res_bad_blob", flag=name, stage="2" if name == "--ours" else "3", file=file, got=repr(b)
                    )
                )
        src = expand(src)
        if not os.path.isfile(src):
            raise MergeError(i18n.t("merge.res_no_file", path=src))
        with open(src, "rb") as f:
            body = f.read()
        if b"<<<<<<<" in body or b">>>>>>>" in body:
            raise MergeError(i18n.t("merge.res_markers", path=src))
        old = self.find(ours, theirs)
        if old is not None and not replace:
            raise MergeError(
                i18n.t(
                    "merge.res_exists", file=old["file"], ours=ours[:12], theirs=theirs[:12], added=old["added"][:16]
                )
            )
        import hashlib

        from .storage.texts import NotText, as_text

        it = {
            "key": f"{ours}-{theirs}",
            "file": file,
            "ours": ours,
            "theirs": theirs,
            "sha256": hashlib.sha256(body).hexdigest(),
            "bytes": len(body),
            "from": os.path.abspath(src),
            "note": (note or "").strip() or None,
            "added": stamp(),
        }
        dest = self.file_of(it)
        texts = self.state.texts
        try:
            text = as_text(body, texts.max_bytes, src)
        except NotText:
            text = None
        if text is not None:  # a text: a new version of merge-resolutions/<key> when its bytes differ
            self.state.atomic_write(dest, text)
            if self.body(it) != body:
                raise MergeError(i18n.t("merge.res_read_back", path=key_of(self.state.root, dest)))
            if os.path.exists(dest):  # a picture it replaces: the text is the body now
                os.remove(dest)
                self.state.touch(dest)
        else:  # a file, as a picture stays
            os.makedirs(self.dir, exist_ok=True)
            tmp = "%s.tmp-%d" % (dest, os.getpid())  # noqa: UP031
            with open(tmp, "wb") as f:
                f.write(body)
            os.replace(tmp, dest)
            with open(dest, "rb") as f:
                if f.read() != body:
                    raise MergeError(i18n.t("merge.res_read_back", path=dest))
            self.state.touch(dest)
        self.data["items"] = [x for x in self.data["items"] if x["key"] != it["key"]] + [it]
        self._save()
        return it, old is not None

    def drop(self, key):
        found = [x for x in self.data["items"] if x["key"] == key or (len(key) >= 12 and x["key"].startswith(key))]
        if not found:
            raise MergeError(i18n.t("merge.res_none", name=key))
        if len(found) > 1:
            raise MergeError(i18n.t("merge.res_many", name=key, n=len(found)))
        it = found[0]
        self.data["items"] = [x for x in self.data["items"] if x is not it]
        self._save()
        p = self.file_of(it)
        if os.path.exists(p):
            os.remove(p)
            self.state.touch(p)
        return it


# --- the CI runs: what a set of runs says ----------------------------------------------------------------


def _ran(j):
    return bool(j.get("runner_name")) or bool(j.get("steps"))


def classify(runs, jobs_of, now, queued_max_min):
    """The CI/CD runs of one sha → (kind, text, run id, rerunnable, code). kind: none (no run yet), pending, green,
    failed, github (GitHub did not start a job: a job left queued in a finished run, a job that failed or
    was cancelled without ever running, a startup failure, or a job queued with no runner for
    queued_max_min). jobs_of(run id) gives a run's jobs (the REST API's: runner_name, steps, created_at). code: a
    wait for GitHub's reason in no language and with no clock in it (wait_code), the text's for the others.
    """
    if not runs:
        return "none", i18n.t("merge.ci_no_run"), None, False, None
    verdicts = []
    for r in runs:
        rid = r.get("databaseId")
        jobs = jobs_of(rid) or []
        status, concl = r.get("status"), r.get("conclusion") or ""
        if status != "completed":
            stuck = [
                j
                for j in jobs
                if j.get("status") in NOT_STARTED
                and not _ran(j)
                and (epoch(j.get("created_at") or "") or now) <= now - queued_max_min * 60
            ]
            if stuck:
                verdicts.append(
                    (
                        "github",
                        i18n.t(
                            "merge.ci_stuck",
                            job=stuck[0].get("name"),
                            min=int((now - epoch(stuck[0]["created_at"])) // 60),
                        ),
                        rid,
                        False,
                        wait_code("stuck", stuck[0].get("name")),
                    )
                )
            else:
                verdicts.append(("pending", i18n.t("merge.ci_running", status=status), rid, False, None))
            continue
        if concl in OK_CONCLUSIONS:
            verdicts.append(("green", concl, rid, False, None))
            continue
        ran_bad = [
            j for j in jobs if j.get("status") == "completed" and j.get("conclusion") in BAD_CONCLUSIONS and _ran(j)
        ]
        never = [
            j
            for j in jobs
            if j.get("status") in NOT_STARTED or (j.get("conclusion") in BAD_CONCLUSIONS and not _ran(j))
        ]
        if ran_bad:
            verdicts.append(
                (
                    "failed",
                    "{}: {}".format(
                        concl or "?", ", ".join("{} {}".format(j.get("name"), j.get("conclusion")) for j in ran_bad)
                    ),
                    rid,
                    False,
                    None,
                )
            )
        elif never or concl == "startup_failure":
            what = ", ".join(
                "«{}» ({})".format(
                    j.get("name"), j.get("status") if j.get("status") != "completed" else j.get("conclusion")
                )
                for j in never
            ) or i18n.t("merge.ci_the_run")
            verdicts.append(
                (
                    "github",
                    i18n.t("merge.ci_not_started", what=what, conclusion=concl),
                    rid,
                    True,
                    wait_code("not_started", concl, *(j.get("name") for j in never)),
                )
            )
        else:
            verdicts.append(("failed", i18n.t("merge.ci_failed_no_job", conclusion=concl or "?"), rid, False, None))
    for kind in ("failed", "github", "pending"):
        for v in verdicts:
            if v[0] == kind:
                return v
    return "green", ", ".join(sorted({v[1] for v in verdicts})), verdicts[0][2], False, None


def wait_code(why, *what):
    """A wait for GitHub's reason as the entry keeps it to know the same wait on the next poll: why it waits and
    on what (a job's name, a fallback's key), never its words (a run in another language reads the same wait) nor
    the minutes it has waited.
    """
    return ":".join([why, *(str(x or "") for x in what)])


def labels_json(labels):
    return json.dumps(list(labels), separators=(",", ":"))


def label_names(labels):
    return "+".join(x for x in labels or [] if x.lower() != "self-hosted") or "+".join(labels or [])


def net_who(text):
    """Who failed a transient failure, in the reader's words: GitHub or the network (mergeauto.net_who)."""
    return i18n.t("merge.net_who." + mergeauto.net_who(text))


def exit_text(code):
    """A command's end for a line: its exit code, or the timeout (None)."""
    return i18n.t("merge.timeout") if code is None else i18n.t("merge.exit", code=code)


def stage_error(ex, stage_error_type):
    """The line of a stage's move that failed (a record: it never stops the queue)."""
    return i18n.t(
        "merge.stage_error", why=("" if isinstance(ex, stage_error_type) else type(ex).__name__ + ": ") + str(ex)
    )


JOURNAL = {  # the merge commit's own lines (git history: English in every language), and the log's how
    "golden": "{file}: main's side{how}",
    "golden_push": "; re-recorded after the push (`{cmd}`)",
    "golden_turn": "; re-recorded at the PR's own turn",
    "union": "{file}: both sides only added ({n} place{s}): the branch's lines, then main's",
    "snapshot": "{file}: main's side, then `{cmd}`",
    "snapshot_green": "{file}: main's side, then `{cmd}`: green",
    "rebuilt": "{file}: main's side, rebuilt (`{cmd}`)",
    "kept": "{file}: `{cmd}` failed ({why}): git's merge of it kept",
    "stale": "{file}: git's merge of it was stale, rebuilt (`{cmd}`)",
}
SIMULATED = "  → "  # the dry run's last line of a PR merged on the simulated main (its sha the last word)
CI_KINDS = ("green", "failed", "github", "pending", "none")


STACK_LINES = (
    "merge.stack_done",
    "merge.left_stack",
    "merge.no_stack_object",
    "merge.done_locked",
    "merge.link_failed",
)


def is_stack_line(x):
    """A log line of the entry's stack done (or why there was none): in any language, or an older English one."""
    text = x.split(" ", 1)[-1]
    return (
        " stack done " in x
        or "no stack" in x
        or RE_LOG_MERGED.search(x) is not None
        or any(i18n.matches(text, k) for k in STACK_LINES)
    )


def back_command(fb):
    return "gh variable set {} --body '{}'{}".format(
        fb.get("var"), labels_json(fb.get("back_to") or []), " -R {}".format(fb["repo"]) if fb.get("repo") else ""
    )


FALLBACKS = {"ci": "ci_fallback", "cd": "cd_fallback"}  # the config's key; the shown words: merge.fb_what.<key>


def fb_spent(fb, r):
    """The run r's attempt had its fallback already: the attempt the fallback cancelled, and its rerun on the spare
    once the queue made it (a later attempt, a failed job rerun, waits for a runner again: a fallback of its own).
    """
    if not fb or fb.get("run") != r.get("databaseId"):
        return False
    return int(r.get("attempt") or 1) <= int(fb.get("attempt") or 1) + (1 if fb.get("rerun") else 0)


def fb_reason(fb, key):
    return i18n.t(
        "merge.fb_reason",
        main=label_names(fb.get("back_to")),
        what=i18n.t("merge.fb_what." + key),
        spare=label_names(fb.get("to")),
        run=fb.get("run"),
    )


def runner_line(fb, key):
    var, main, spare = fb.get("var"), label_names(fb.get("back_to")), label_names(fb.get("to"))
    what, waits = i18n.t("merge.fb_what." + key), i18n.t("merge.fb_waits." + key)
    if fb.get("var_refused"):
        return i18n.t(
            "merge.fb_var_refused",
            var=var,
            main=main,
            job=fb.get("job"),
            waited=fb.get("waited_min"),
            to=labels_json(fb.get("to") or []),
            error=fb["var_refused"],
            waits=waits,
        )
    if fb.get("cancel_refused"):
        head = i18n.t(
            "merge.fb_cancel_refused",
            var=var,
            main=main,
            job=fb.get("job"),
            waited=fb.get("waited_min"),
            run=fb.get("run"),
            error=fb["cancel_refused"],
            waits=waits,
        )
    else:
        head = i18n.t(
            "merge.fb_switched",
            var=var,
            main=main,
            job=fb.get("job"),
            waited=fb.get("waited_min"),
            what=what,
            spare=spare,
            run=fb.get("run"),
        )
    if fb.get("back"):
        tail = i18n.t("merge.fb_back", var=var, back_to=labels_json(fb.get("back_to") or []), at=hhmm(fb["back"]))
    elif fb.get("back_error"):
        tail = i18n.t("merge.fb_back_error", var=var, error=fb["back_error"], cmd=back_command(fb))
    else:
        tail = i18n.t(
            "merge.fb_back_later",
            var=var,
            to=labels_json(fb.get("to") or []),
            back_to=labels_json(fb.get("back_to") or []),
        )
    return head + "; " + tail


def json_objects(text):
    """Every JSON object in a text (one per line or pretty-printed), in order."""
    dec, i, out = json.JSONDecoder(), 0, []
    while True:
        j = text.find("{", i)
        if j < 0:
            return out
        try:
            obj, end = dec.raw_decode(text, j)
            if isinstance(obj, dict):
                out.append(obj)
            i = end
        except ValueError:
            i = j + 1


def smoke_verdict(cfg, code, out):
    """The smoke check's verdict → (ok, summary): the first plugin's smoke_verdict that answers, else its exit code
    (0 passes) with its last line of output.
    """
    got = hooks.call_first(cfg, "smoke_verdict", code, out)
    if got is not None:
        return bool(got[0]), str(got[1])
    last = ([ln.strip() for ln in (out or "").splitlines() if ln.strip()] or [""])[-1]
    if code is None:
        return False, i18n.t("merge.smoke_timeout") + (": " + clip(last, 120) if last else "")
    return code == 0, ("exit %d" % code) + (": " + clip(last, 120) if last else "")  # noqa: UP031


# --- the runner: one PR's ride ---------------------------------------------------------------------------


def git_subcommand(args):
    """git's subcommand among its arguments (past -c NAME=V, -C DIR and the other leading options)."""
    i = 0
    while i < len(args) and str(args[i]).startswith("-"):
        i += 2 if args[i] in ("-c", "-C") else 1
    return args[i] if i < len(args) else None


NET_GIT = ("fetch", "push", "ls-remote")
# GitHub may lag: the PR is looked at until it shows the head just pushed (HEAD_LOOKS looks at most) and, after `gh pr
# merge` went through, its merge commit (MERGED_LOOKS). The looks are LOOK_S seconds apart at most (merge.poll_s when
# it is shorter), and each is one call with no tries of its own (Rider.look_until): a GitHub that fails then stops
# the ride in a minute or less, never after looks × merge.net_retries tries; `merge resume` goes on from there.  # noqa: RUF003
HEAD_LOOKS = 6
MERGED_LOOKS = 12
LOOK_S = 5.0


class Rider(TrialsMixin, WorktreesMixin):
    def __init__(self, state, cfg, sh=None, out=None, clock=None, sleep=None) -> None:
        self.state, self.cfg = state, cfg
        self.m = cfg["merge"]
        self.repo = cfg.get("repo") or ""
        self.base = self.m["base"]
        self.remote = self.m["remote"]
        self.clone = expand(self.m["clone"]) if self.m.get("clone") else ""
        self.sh = sh or Sh()
        self.out = out or (lambda line: print(line, flush=True))
        self.clock, self.sleep = clock or CLOCK, sleep or SLEEP

    # --- outside commands ---
    def net_tries(self):
        """merge.net_retries and merge.net_retry_s: how many more tries a transient failure gets, and the pause."""
        return int(self.m.get("net_retries") or 0), float(self.m.get("net_retry_s") or 0)

    def net_again(self, what, code, out, err, i, tries, pause, looked=""):
        """The line that says a transient failure is tried again: who failed it (the network or GitHub), the text."""
        text = "%s\n%s" % (err or "", out or "")  # noqa: UP031
        self.out(
            i18n.t(
                "merge.net_again",
                who=net_who(text) if code is not None else i18n.t("merge.net_who.network"),
                what=what,
                why=clip(err or out, 140) if code is not None else i18n.t("merge.no_answer"),
                s=f"{pause:g}",
                looked=looked,
                i=i + 1,
                n=tries,
            )
        )

    def net_gave_up(self, what, code, out, err):
        """Why a transient failure past its last try (net_retry's) stops: the tries, the pause, who failed it (the
        network or GitHub), the text. None when the failure is not transient, or merge.net_retries is 0.
        """
        tries, pause = self.net_tries()
        text = "%s\n%s" % (err or "", out or "")  # noqa: UP031
        if not tries or not mergeauto.is_net(code, text):
            return None
        return i18n.t(
            "merge.net_gave_up",
            what=what,
            n=tries + 1,
            s=f"{pause:g}",
            who=net_who(text),
            why=clip(err or out, 200) if code is not None else i18n.t("merge.no_answer"),
        )

    def net_retry(self, what, fn):
        """One rule for every transient failure (mergeauto.is_net: the network's or GitHub's own): a pause, another
        try, a line that says so; the last try's answer goes back as it is.
        """
        tries, pause = self.net_tries()
        for i in range(tries + 1):
            code, out, err = fn()
            if code == 0 or i == tries or not mergeauto.is_net(code, "{}\n{}".format(err or "", out or "")):
                return code, out, err
            self.net_again(what, code, out, err, i, tries, pause)
            self.sleep(pause)
        return code, out, err

    def git(self, cwd, *args, timeout=600, env=None):
        extra = {"GIT_EDITOR": "true", "GIT_MERGE_AUTOEDIT": "no", "GIT_TERMINAL_PROMPT": "0"}
        extra.update(env or {})
        sub = git_subcommand(args)

        def run():
            return self.sh.run(["git", *list(args)], cwd=cwd, timeout=timeout, env_extra=extra)

        return self.net_retry(f"git {sub}", run) if sub in NET_GIT else run()

    def unmerged(self, cwd):
        return self.git(cwd, "diff", "--name-only", "--diff-filter=U")[1].split()

    def rev(self, cwd, ref):
        code, out, _ = self.git(
            cwd, "rev-parse", "--verify", "-q", ref + "^{commit}" if not ref.startswith(":") else ref
        )
        return out.strip() if code == 0 and out.strip() else None

    def is_ancestor(self, cwd, a, b):
        return self.git(cwd, "merge-base", "--is-ancestor", a, b)[0] == 0

    def dirty(self, wt, eid=None, said=None):
        """What keeps a worktree from being clean, one rule for the sync, the main clone's fast-forward and the dry run
        (`merge run --dry-run`): its `git status --porcelain` lines, untracked files aside. A submodule whose checkout
        only lags the commit its index records is no edit (`lagging`): the run (eid) brings it to the index, `git
        submodule update -- PATH`, and says so; the dry run (said: a list) only says what the run will do. → (the
        dirty lines, their causes: for each submodule that stays, why and the command to look).
        """

        def status():
            return [
                ln for ln in self.git(wt, "status", "--porcelain")[1].splitlines() if ln and not ln.startswith("??")
            ]

        lines = status()
        if not lines:
            return [], []
        lag, causes = self.lagging(wt)
        for path, (head, want) in sorted(lag.items()):
            if said is not None:
                said.append(i18n.t("merge.sub_lags_check", path=path, head=head[:7], want=want[:7]))
                continue
            code, _, err = self.git(wt, "submodule", "update", "--no-fetch", "-q", "--", path, timeout=300)
            if code != 0:
                causes.append(i18n.t("merge.sub_update_failed", path=path, err=clip(err, 160), wt=wt))
                continue
            self.say(eid, i18n.t("merge.sub_synced", path=path, head=head[:7], want=want[:7], wt=wt))
        if said is not None:
            return [ln for ln in lines if ln[3:] not in lag], causes
        return (status() if lag else lines), causes

    def lagging(self, wt):
        """The submodules of a worktree whose checkout only lags its index: `git status --porcelain=v2` says their
        commit changed and nothing else (no edit, no untracked file inside, nothing staged), and their HEAD is an
        ancestor of the commit the index records (fetched into the submodule when it lacks it). → ({path: (its HEAD,
        the index's commit)}, the causes of the other changed submodules: why, and the command to look).
        """
        lag, causes = {}, []
        for ln in self.git(wt, "status", "--porcelain=v2")[1].splitlines():
            f = ln.split(" ", 8)
            if f[0] != "1" or len(f) < 9 or not f[2].startswith("S") or f[2] == "S...":
                continue
            xy, sub, want, path = f[1], f[2], f[7], f[8]
            d = os.path.join(wt, path)
            if xy[0] != ".":
                causes.append(i18n.t("merge.sub_staged", path=path, wt=wt))
                continue
            if sub != "SC..":
                causes.append(i18n.t("merge.sub_edits", path=path, wt=wt))
                continue
            head = self.rev(d, "HEAD")
            if head and not self.rev(d, want):
                self.git(d, "fetch", "-q", timeout=300)
            if not (head and self.rev(d, want)):
                causes.append(i18n.t("merge.sub_unknown", path=path, want=want[:7], wt=wt))
            elif self.is_ancestor(d, head, want):
                lag[path] = (head, want)
            else:
                causes.append(i18n.t("merge.sub_own", path=path, head=head[:7], want=want[:7], wt=wt))
        return lag, causes

    def gh(self, *args, timeout=120, net=True):
        """gh; a network failure is tried again (net_retry), but never `pr merge` (step_merge looks first)."""

        def run():
            return self.sh.run(["gh", *list(args)], timeout=timeout)

        if not net or tuple(args[:2]) == ("pr", "merge"):
            return run()
        return self.net_retry("gh {}".format(" ".join(args[:2])), run)

    def gh_json(self, *args):
        what = "gh %s" % " ".join(args[:2])  # noqa: UP031
        code, out, err = self.gh(*args)
        if code != 0:
            raise MergeError(self.net_gave_up(what, code, out, err) or "%s: exit %s: %s" % (what, code, clip(err, 200)))  # noqa: UP031
        try:
            return json.loads(out or "null")
        except ValueError:
            raise MergeError(i18n.t("merge.gh_not_json", cmd=" ".join(args[:2]), out=clip(out, 120)))  # noqa: B904

    def pr_view(self, n):
        return self.gh_json(
            "pr",
            "view",
            str(n),
            "-R",
            self.repo,
            "--json",
            "number,title,state,headRefName,headRefOid,baseRefName,isDraft,mergeCommit,url",
        )

    def runs(self, branch, sha):
        return (
            self.gh_json(
                "run",
                "list",
                "-R",
                self.repo,
                "--workflow",
                self.m["ci_workflow"],
                "--branch",
                branch,
                "--commit",
                sha,
                "--limit",
                "20",
                "--json",
                "databaseId,status,conclusion,headSha,event,createdAt,attempt,url",
            )
            or []
        )

    def jobs(self, run_id):
        data = self.gh_json(
            "api", "--paginate", "--slurp", f"repos/{self.repo}/actions/runs/{run_id}/jobs?per_page=100"
        )
        pages = data if isinstance(data, list) else [data]
        return [j for p in pages for j in (p or {}).get("jobs") or []]

    def runners(self):
        """The repository's self-hosted runners → [(name, status, {its labels, lower-case})]."""
        data = self.gh_json("api", "--paginate", "--slurp", f"repos/{self.repo}/actions/runners?per_page=100")
        pages = data if isinstance(data, list) else [data]
        return [
            (
                r.get("name"),
                r.get("status"),
                {str(x.get("name") if isinstance(x, dict) else x).lower() for x in r.get("labels") or []},
            )
            for p in pages
            for r in (p or {}).get("runners") or []
        ]

    # --- the state ---
    @contextlib.contextmanager
    def state_lock(self):
        """The state's lock for one of the runner's writes. Another command may hold it past the 10 s a command waits
        (store.LOCK_WAIT_S; a team round holds it for its whole run): the runner waits for it up to
        merge.lock_wait_s, with a line in its log when it starts waiting and one when it goes on, rather than leaving
        the queue standing. Past that it leaves (LockBusy) with a line, and `merge run --ensure` goes on from the step.
        """
        limit = float(self.m["lock_wait_s"])
        t0 = time.monotonic()
        busy = []

        def waiting(path):
            busy.append(path)
            self.out(i18n.t("merge.lock_waits", path=path, s=f"{limit:g}"))

        got = False
        try:
            with self.state.lock(wait_s=limit, on_busy=waiting):
                got = True
                if busy:
                    self.out(i18n.t("merge.lock_free", s="%d" % (time.monotonic() - t0)))  # noqa: UP031
                yield
        except LockBusy:
            if busy and not got:
                self.out(i18n.t("merge.lock_left", s="%d" % (time.monotonic() - t0)))  # noqa: UP031
            raise

    @contextlib.contextmanager
    def edit(self):
        """A short write under the state's lock: the file read fresh (another command may have added to it)."""
        with self.state_lock():
            q = MergeQueue(self.state)
            yield q

    def entry(self, eid):
        return MergeQueue(self.state).get(eid)

    COMMIT_ON = (
        "start",
        "stop",
        "github",
        "github_over",
        "rerun",
        "merged_pr",
        "merged",
        "cd_runner",
        "cd_runner_back",
        "ci_runner",
        "ci_runner_back",
    )

    def update(self, eid, event, say=None, **fields):
        """Every change is written and in the history at once; the state's git commits at the status changes
        (COMMIT_ON) and when the run ends.
        """
        with self.edit() as q:
            e = q.get(eid)
            if e["status"] == "dropped":
                raise Dropped
            e.update(fields)
            if say:
                log_line(e, say)
            q.save(
                event,
                eid,
                **{k: v for k, v in fields.items() if k in ("status", "step", "head", "reason", "sha", "wt")},
            )
            if event in self.COMMIT_ON:
                self.state.commit("team: merge %s #%d %s" % (eid, e["pr"], event))  # noqa: UP031
        if say:
            self.out(say)
        return e

    def say(self, eid, line):
        """A line printed and kept in the entry's log (no status change; the next change commits it)."""
        with self.edit() as q:
            e = q.get(eid)
            log_line(e, line)
            self.state.save(q.path, q.data)
            self.state.touch(q.path)
        self.out(line)

    def alive(self, eid):
        if self.entry(eid)["status"] == "dropped":
            raise Dropped

    # --- the runner's lock ---
    def lock_held(self):
        return lock_held(self.state)

    def lock_path(self):
        return os.path.join(run_dir(self.state), RUN_LOCK)

    @contextlib.contextmanager
    def run_lock(self):
        fd = os.open(self.lock_path(), os.O_RDWR | os.O_CREAT, 0o644)
        try:
            tries, pause = RUN_LOCK_TRIES
            for left in range(tries, 0, -1):
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if left == 1:
                        pid = (os.pread(fd, 32, 0) or b"?").decode(errors="replace").strip()
                        raise MergeError(i18n.t("merge.run_held", pid=pid))  # noqa: B904
                    time.sleep(pause)
            os.ftruncate(fd, 0)
            os.write(fd, ("%d\n" % os.getpid()).encode())  # noqa: UP031
            yield
        finally:
            os.close(fd)

    # --- the loop ---
    def run(self, once=False):
        """0: the queue is empty (or `--once` rode one); 1: stopped; 3: waiting for GitHub, the runner left."""
        with self.run_lock():
            left = False
            try:
                return self._run(once)
            except LockBusy:
                left = True  # the lock is still held: the log is on disk, the runner's next commit takes it
                raise
            finally:
                if not left:
                    with self.state_lock():
                        self.state.commit("team: merge run: the log")

    def _run(self, once):
        while True:
            q = MergeQueue(self.state)
            st = q.stopped()
            if st is not None:
                self.out(
                    i18n.t("merge.run_stopped", id=st["id"], pr=st["pr"], reason=(st.get("stop") or {}).get("reason"))
                )
                self.out(after_fix(self.cfg, st, "merge.run_after_fix"))
                return 1
            e = q.head()
            if e is None:
                self.out(i18n.t("merge.queue_empty"))
                return 0
            rc = self.ride(e["id"])
            if rc == "stopped":
                return 1
            if rc == "github":
                return 3
            if once:
                return 0

    def ride(self, eid):
        e = self.entry(eid)
        if e["status"] == "waiting":
            start = e.get("step") or ("deploy" if e.get("merged") else "sync")
            e = self.update(
                eid,
                "start",
                status="riding",
                step=start,
                step_since=stamp(self.clock()),
                stop=None,
                say=i18n.t(
                    "merge.ride_start",
                    pr=e["pr"],
                    branch=e["branch"],
                    start=i18n.t("merge.ride_from", step=start) if start != "sync" else "",
                ),
            )
        try:
            while True:
                e = self.entry(eid)
                if e["status"] == "dropped":
                    raise Dropped
                step = e.get("step")
                if step is None:
                    break
                nxt = getattr(self, "step_" + step)(e)
                if nxt is None:
                    break
                self.update(eid, "step", step=nxt, step_since=stamp(self.clock()))
        except Stop as s:
            self.stop(eid, s.reason)
            return "stopped"
        except GithubExit:
            g = self.entry(eid).get("github") or {}
            self.out(
                i18n.t(
                    "merge.github_left",
                    since=hhmm(g.get("since")),
                    reason=g.get("reason"),
                    id=eid,
                    pr=self.entry(eid)["pr"],
                )
            )
            return "github"
        except Dropped:
            self.out(i18n.t("merge.dropped_riding", id=eid))
            return "dropped"
        except LockBusy:
            raise  # the state's lock held past merge.lock_wait_s: the runner leaves, `--ensure` goes on from the step
        except Exception as ex:  # noqa: BLE001 (gh's error, a bug: stopped with its reason, never «riding» unattended)
            self.stop(
                eid,
                i18n.t(
                    "merge.runner_error",
                    step=self.entry(eid).get("step") or "?",
                    kind=type(ex).__name__,
                    why=clip(ex, 240),
                ),
            )
            return "stopped"
        e = self.update(eid, "merged", status="merged", step=None, say=i18n.t("merge.ride_done", pr=e["pr"]))
        for line in self.arrive(e):
            self.say(eid, line)
        try:  # its own trial's branch, and any the queue left behind
            for line in self.sweep_trials():
                self.say(eid, line)
        except Exception as ex:  # noqa: BLE001
            self.out(i18n.t("merge.trials_not_swept", kind=type(ex).__name__, why=clip(ex, 160)))
        for line in report_entry(e):
            self.out(line)
        return "merged"

    def arrive(self, e):
        return self.arrive_own(e) + self.arrive_earlier(e)

    def arrive_own(self, e):
        from .modules.railway.cars.errors import StageError
        from .modules.railway.cars.service import CarService

        ref = e.get("car") or e.get("st")
        if not ref:
            return [i18n.t("merge.stage_none")]
        with self.state_lock():
            try:
                car = CarService(self.state, self.cfg, ref)
                if car.obj is not None:
                    return [i18n.t("merge.stage_in_stack", st=car.obj["id"])]
                was, rows = car.move(
                    "arrived",
                    why=i18n.t(
                        "merge.why_arrived", pr=e["pr"], outcome=outcome_text(e) or i18n.t("merge.deploy_passed")
                    ),
                    by="merge run ({})".format(e["id"]),
                    force=car.stage() != "rolling",
                )
            except Exception as ex:  # the stage is a record: it never stops the queue after a merge  # noqa: BLE001
                return [stage_error(ex, StageError)]
            self.state.commit("team: merge %s #%d: arrived" % (e["id"], e["pr"]))  # noqa: UP031
        from .modules.railway.cars.labels import stage_name

        return (
            ["{}: {} → {}".format(car.label, stage_name(was), stage_name("arrived"))] if rows else []
        ) + car.tracks.pop_follow_lines()  # a locomotive's cars arrive with it

    def arrive_earlier(self, e):
        from .modules.railway.cars.errors import StageError
        from .modules.railway.cars.labels import hand_why, stage_name
        from .modules.railway.cars.queries import rolled_before
        from .modules.railway.cars.service import CarService

        out = []
        with self.state_lock():
            q = MergeQueue(self.state)
            mine = q.get(e["id"])
            for h in q.entries():
                if h is mine or h["status"] != "merged" or not h.get("handoff") or h["handoff"].get("arrived"):
                    continue
                if q.data["entries"].index(h) > q.data["entries"].index(mine):  # it merged after this one
                    continue
                h["handoff"]["arrived"] = {"with": e["id"], "pr": e["pr"], "ts": stamp(self.clock())}
                log_line(h, i18n.t("merge.rode_out_with", pr=e["pr"], id=e["id"]))
                q.save("handoff_arrived", h["id"], with_entry=e["id"])
                ref = h.get("car") or h.get("st")
                if not ref:
                    out.append(i18n.t("merge.rode_out", pr=h["pr"], id=h["id"], with_pr=e["pr"]))
                    continue
                try:
                    car = CarService(self.state, self.cfg, ref)
                    if car.obj is None and car.stage() == "rolling":
                        car.move(
                            "arrived",
                            why=i18n.t("merge.why_arrived_next", pr=e["pr"], id=e["id"]),
                            by="merge run ({}, handoff {})".format(e["id"], h["id"]),
                        )
                        out.append(
                            i18n.t(
                                "merge.arrived_with",
                                car=car.label,
                                was=stage_name("rolling"),
                                now=stage_name("arrived"),
                                pr=e["pr"],
                            )
                        )
                except Exception as ex:  # a record: it never stops the queue  # noqa: BLE001
                    out.append(stage_error(ex, StageError))
            try:
                hand = rolled_before(self.state, self.cfg, (e.get("merged") or {}).get("ts"))
            except Exception as ex:  # noqa: BLE001
                hand = []
                out.append(i18n.t("merge.stage_by_hand_error", kind=type(ex).__name__, why=clip(ex, 160)))
            for car, at in hand:
                try:
                    car.move("arrived", why=hand_why(e), by=i18n.t("merge.by_hand_merged", id=e["id"]))
                    out.append(
                        i18n.t(
                            "merge.arrived_by_hand",
                            car=car.label,
                            was=stage_name("rolling"),
                            now=stage_name("arrived"),
                            at=hhmm(at),
                            pr=e["pr"],
                        )
                    )
                except Exception as ex:  # a record: it never stops the queue  # noqa: BLE001
                    out.append(stage_error(ex, StageError))
            self.state.commit("team: merge %s #%d: the earlier merges arrived" % (e["id"], e["pr"]))  # noqa: UP031
        return out

    def stop(self, eid, reason):
        e = self.entry(eid)
        self.update(
            eid,
            "stop",
            status="stopped",
            stop={"ts": stamp(self.clock()), "reason": reason, "step": e.get("step")},
            github=None,
            reason=reason,
            say=i18n.t("merge.stop_say", reason=reason),
        )
        self.out(after_fix(self.cfg, e, "merge.stop_after_fix"))
        try:  # the trials stood on it: thrown away (mergetrials.py); its own stays for its resume
            self.discard_trials(i18n.t("merge.pr_stopped", pr=e["pr"]), keep=eid)
        except Exception as ex:  # noqa: BLE001 (the stop is recorded already)
            self.out(i18n.t("merge.trials_not_discarded", kind=type(ex).__name__, why=clip(ex, 160)))

    # --- the gates: a lock, a car's `after` ---
    def gates(self, e):
        from .stack import Stack
        from .tracks import Tracks

        stk = Stack(self.state, self.cfg)
        if e.get("st") and stk._dep_open(e["st"]):
            o = stk.get(e["st"])
            if o.get("lock"):
                raise Stop(i18n.t("merge.locked", st=e["st"], lock=o["lock"]["id"], condition=o["lock"]["condition"]))
        tr = Tracks(self.state, self.cfg)
        t, c = tr.car_by_stack(e["st"]) if e.get("st") else (None, None)
        if c is None and e.get("car"):
            t, c = tr.car(e["car"])
        if c is not None:
            b = tr.coupling_blockers(t, c)  # a locomotive's: the cars it pulls merge with it
            if b:
                raise Stop(i18n.t("merge.waits_for", ref="{}:{}".format(t["id"], c["n"]), cars=", ".join(b)))

    def check_pr(self, e, pr):
        if pr["state"] == "MERGED":
            return
        if pr["state"] != "OPEN":
            raise Stop(i18n.t("merge.pr_state", n=e["pr"], state=pr["state"]))
        if pr.get("isDraft"):
            raise Stop(i18n.t("merge.pr_draft", n=e["pr"]))
        if pr.get("baseRefName") != self.base:
            raise Stop(i18n.t("merge.pr_base", n=e["pr"], base=pr.get("baseRefName"), want=self.base))
        if pr.get("headRefName") != e["branch"]:
            raise Stop(i18n.t("merge.pr_branch", n=e["pr"], branch=pr.get("headRefName"), want=e["branch"]))

    # --- step 1: main into the branch ---
    def merge_in(self, wt, base_ref, br, label, mode="real", env=None):
        pre = self.rev(wt, "HEAD")
        none = {"head": pre, "push": False, "resolved": [], "auto": [], "golden": False}
        if self.is_ancestor(wt, base_ref, "HEAD"):
            return dict(none, note=i18n.t("merge.in_already", what=label, branch=br))
        m7 = (self.rev(wt, base_ref) or base_ref)[:7]
        code, out, err = self.git(wt, "merge", "--no-ff", "--no-commit", base_ref, env=env)
        files = self.unmerged(wt)
        if code != 0 and not files:
            self.git(wt, "merge", "--abort")
            raise Stop(i18n.t("merge.git_merge_failed", what=label, branch=br, why=clip(err or out, 200)))
        try:
            got = self.resolve(wt, files, mode)
            got["auto"] += self.regenerate(wt, got, mode)
            if got["prepared"] and mode == "real":
                self.after_resolve(wt, br)
            left = self.unmerged(wt)
            if left:
                raise Stop(i18n.t("merge.conflicts_left", files=", ".join(left)), files=left)
            msg = f"Merge {label} ({m7}) into {br}"
            if got["auto"]:
                msg += "\n\nResolved by the merge queue:\n" + "\n".join(f"- {x}" for x in got["auto"])
            fd, mfile = tempfile.mkstemp(prefix="merge-msg-")  # (a file: the message has lines of its own)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(msg + "\n")
                code, out, err = self.git(wt, "commit", "-q", "-F", mfile, env=env)
            finally:
                os.remove(mfile)
            if code != 0:
                raise Stop(i18n.t("merge.commit_failed", why=clip(err or out, 200)))
        except Stop:
            self.git(wt, "merge", "--abort")
            raise
        if self.git(wt, "diff", "--quiet", pre, "HEAD")[0] == 0:  # a chain: the branch holds main's content already
            self.git(wt, "reset", "-q", "--hard", pre)
            what = "main" if label == f"{self.remote}/{self.base}" else label
            return dict(none, note=i18n.t("merge.adds_nothing", what=what, branch=br), resolved=got["prepared"])
        return {
            "head": self.rev(wt, "HEAD"),
            "push": True,
            "note": i18n.t("merge.merged_into", what=label, sha=m7, branch=br),
            "resolved": got["prepared"],
            "auto": got["auto"],
            "golden": got["golden"],
        }

    def resolve(self, wt, files, mode="real"):
        res = Resolutions(self.state)
        auto = self.m.get("auto") or {}
        got = {"prepared": [], "auto": [], "golden": False, "snapshots": [], "generated": False}
        stops = []
        for f in files:
            o, t = self.rev(wt, ":2:" + f), self.rev(wt, ":3:" + f)
            if not o or not t:
                stops.append(
                    (
                        f,
                        i18n.t("merge.conflict_deleted", file=f, ours=(o or "—")[:12], theirs=(t or "—")[:12]),
                    )
                )
                continue
            it = res.find(o, t)
            if it is not None:
                if it["file"] != f:
                    stops.append((f, i18n.t("merge.res_other_file", name=it["key"][:25], its=it["file"], file=f)))
                    continue
                body = res.body(it)
                if body is None:
                    stops.append((f, i18n.t("merge.res_body", name=it["key"][:25], file=f)))
                    continue
                with open(os.path.join(wt, f), "wb") as out:  # the bytes it was added with, exactly
                    out.write(body)
                if self.git(wt, "add", "--", f)[0] != 0:
                    raise Stop(i18n.t("merge.add_failed_res", file=f), files=[f])
                got["prepared"].append(f)
                continue
            rule = mergeauto.rule_of(f, auto, self.cfg)
            why = None
            if rule == "union":
                why, part = self.union_file(wt, f)
                if why is None:
                    got["auto"].append(part)
            elif rule in ("generated", "snapshot", "golden"):
                test = mergeauto.snapshot_test(f, self.cfg) if rule == "snapshot" else None
                if rule == "snapshot" and not os.path.isfile(os.path.join(wt, test)):
                    why = i18n.t("merge.no_snapshot_test", test=test)
                elif (
                    self.git(wt, "checkout", "-q", "--theirs", "--", f)[0] != 0 or self.git(wt, "add", "--", f)[0] != 0
                ):
                    why = i18n.t("merge.theirs_failed", file=f)
                elif rule == "generated":
                    got["generated"] = True
                elif rule == "snapshot":
                    got["snapshots"].append((f, test))
                else:
                    got["golden"] = True
                    g = auto["golden"]
                    got["auto"].append(
                        JOURNAL["golden"].format(
                            file=f,
                            how=JOURNAL["golden_push"].format(
                                cmd=" ".join(argv_of(g["cmd"], remote=self.remote, branch="<branch>", out="<dir>"))
                            )
                            if mode != "trial"
                            else JOURNAL["golden_turn"],
                        )
                    )
            else:
                why = ""
            if why is not None:
                stops.append(
                    (
                        f,
                        i18n.t(
                            "merge.no_resolution",
                            file=f,
                            o=o[:12],
                            th=t[:12],
                            ours=o,
                            theirs=t,
                            why=f" ({why})" if why else "",
                        ),
                    )
                )
        if stops:
            more = i18n.t("merge.also", more="; ".join(r for _, r in stops[1:])) if len(stops) > 1 else ""
            raise Stop(stops[0][1] + more, files=[f for f, _ in stops])
        return got

    def union_file(self, wt, f):
        """A doc both sides only added to (mergeauto.union): joined, written, added. → (None, the journal's part) or
        (why not, None).
        """
        code, out, err = self.git(wt, "checkout-index", "--stage=all", "--temp", "--", f)
        names = out.split("\t")[0].split() if code == 0 else []
        tmps = [os.path.join(wt, x) for x in names if x != "."]
        try:
            if code != 0:
                return i18n.t("merge.union_index", why=clip(err, 120)), None
            if len(names) != 3 or "." in names:
                return i18n.t("merge.union_side"), None
            b, o, t = (os.path.join(wt, x) for x in names)
            code, out, err = self.git(
                wt,
                "merge-file",
                "--diff3",
                "--marker-size=%d" % mergeauto.MARK,  # noqa: UP031
                "-L",
                mergeauto.TAG + "ours",
                "-L",
                mergeauto.TAG + "base",
                "-L",
                mergeauto.TAG + "theirs",
                o,
                b,
                t,
            )
            if code is None or code >= 128:
                return i18n.t("merge.union_merge_file", why=clip(err or out, 120)), None
            with open(o, "rb") as fh:
                raw = fh.read()
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                return i18n.t("merge.union_utf8"), None
            joined, n = mergeauto.union(text)
            if joined is None:
                return n, None
            if mergeauto.TAG in joined or (code < 127 and n != code):  # markers it did not read (CRLF, …): never kept
                return i18n.t("merge.union_markers", n=n, of=code), None
            with open(os.path.join(wt, f), "wb") as fh:
                fh.write(joined.encode("utf-8"))
            if self.git(wt, "add", "--", f)[0] != 0:
                return i18n.t("merge.add_failed", file=f), None
            return None, JOURNAL["union"].format(file=f, n=n, s="" if n == 1 else "s")
        finally:
            for p in tmps:
                if os.path.exists(p):
                    os.remove(p)

    def regenerate(self, wt, got, mode):
        auto = self.m.get("auto") or {}
        parts = []
        s = auto.get("snapshots") or {}
        for snap, test in got["snapshots"]:
            argv = argv_of(s.get("cmd") or [], test=test)
            if mode == "plan":
                parts.append(JOURNAL["snapshot"].format(file=snap, cmd=" ".join(argv)))
                continue
            code, out, err = self.sh.run(argv, cwd=wt, timeout=int(self.m.get("generate_timeout_s") or 1800))
            if code != 0:
                raise Stop(
                    i18n.t(
                        "merge.snapshot_red",
                        file=snap,
                        cmd=" ".join(argv),
                        how=exit_text(code),
                        why=clip((out + err)[-300:], 200),
                    ),
                    files=[snap],
                )
            self.git(wt, "add", "--", snap)
            parts.append(JOURNAL["snapshot_green"].format(file=snap, cmd=" ".join(argv)))
        c = auto.get("generated") or {}
        if c.get("file") and os.path.isfile(os.path.join(wt, c["file"])):
            argv = argv_of(c.get("cmd") or [])
            if mode == "plan":
                if got["generated"]:
                    parts.append(JOURNAL["rebuilt"].format(file=c["file"], cmd=" ".join(argv)))
                return parts
            code, out, err = self.sh.run(argv, cwd=wt, timeout=int(self.m.get("generate_timeout_s") or 1800))
            if code != 0:
                if got["generated"]:
                    raise Stop(
                        i18n.t(
                            "merge.generated_fails",
                            file=c["file"],
                            cmd=" ".join(argv),
                            how=exit_text(code),
                            why=clip((out + err)[-300:], 200),
                        ),
                        files=[c["file"]],
                    )
                self.git(wt, "checkout", "-q", "--", c["file"])
                parts.append(JOURNAL["kept"].format(file=c["file"], cmd=" ".join(argv), why=clip(err or out, 80)))
                return parts
            stale = self.git(wt, "diff", "--quiet", "--", c["file"])[0] != 0
            self.git(wt, "add", "--", c["file"])
            if got["generated"]:
                parts.append(JOURNAL["rebuilt"].format(file=c["file"], cmd=" ".join(argv)))
            elif stale:
                parts.append(JOURNAL["stale"].format(file=c["file"], cmd=" ".join(argv)))
        return parts

    @contextlib.contextmanager
    def scratch(self, repo, sha, what="merge"):
        tmp = tempfile.mkdtemp(prefix=f"merge-{what}-")
        tw = os.path.join(tmp, "wt")
        code, out, err = self.git(repo, "worktree", "add", "-q", "--detach", tw, sha)
        if code != 0:
            shutil.rmtree(tmp, ignore_errors=True)
            raise Stop(i18n.t("merge.no_scratch", what=what, sha=(sha or "?")[:7], why=clip(err or out, 160)))
        made = []  # the links to the main clone's dependency folders (worktree.link_dirs), for the generators
        for d in link_dirs(self.cfg):
            src = next((p for p in (os.path.join(self.clone, d), os.path.join(repo, d)) if os.path.isdir(p)), None)
            link = os.path.join(tw, d)
            if src and not os.path.lexists(link) and os.path.isdir(os.path.dirname(link)):
                os.symlink(os.path.realpath(src), link)
                made.append(link)
        try:
            yield tw
        finally:
            for link in made:
                if os.path.islink(link):
                    os.unlink(link)
            self.git(repo, "worktree", "remove", "--force", tw)
            shutil.rmtree(tmp, ignore_errors=True)

    def sync(self, wt, br, main_ref):
        """Main into the branch checked out in wt: merged in a throwaway worktree of its head (merge_in), then
        fast-forwarded into wt. → merge_in's result.
        """
        pre = self.rev(wt, "HEAD")
        if self.is_ancestor(wt, main_ref, "HEAD"):
            return {
                "head": pre,
                "push": False,
                "note": i18n.t("merge.in_already", what=main_ref, branch=br),
                "resolved": [],
                "auto": [],
                "golden": False,
            }
        with self.scratch(wt, pre) as tw:
            res = self.merge_in(tw, main_ref, br, main_ref, "real")
        if res["push"]:
            code, out, err = self.git(wt, "merge", "-q", "--ff-only", res["head"])
            if code != 0:
                raise Stop(i18n.t("merge.ff_failed", branch=br, sha=res["head"][:7], why=clip(err or out, 200)))
        return res

    def after_resolve(self, wt, br):
        for cmd in self.m.get("after_resolve") or []:
            argv = argv_of(cmd)
            code, out, err = self.sh.run(argv, cwd=wt, timeout=int(self.m["after_resolve_timeout_s"]))
            if code != 0:
                raise Stop(
                    i18n.t(
                        "merge.after_resolve_fails",
                        branch=br,
                        cmd=" ".join(argv),
                        how=exit_text(code),
                        why=clip((err or out)[-300:], 200),
                    )
                )

    def step_sync(self, e):
        eid, br, wt = e["id"], e["branch"], e["worktree"]
        pr = self.pr_view(e["pr"])
        self.check_pr(e, pr)
        if pr["state"] == "MERGED":
            self.say(
                eid,
                i18n.t("merge.merged_already", pr=e["pr"], sha=((pr.get("mergeCommit") or {}).get("oid") or "?")[:7]),
            )
            return "merge"
        self.gates(e)
        if self.bors():
            return self.step_probe(e, pr)
        if not os.path.isdir(wt):
            raise Stop(i18n.t("merge.no_worktree", wt=wt, clone=self.clone, branch=br))
        cur = self.git(wt, "symbolic-ref", "--short", "-q", "HEAD")[1].strip()
        if cur != br:
            raise Stop(i18n.t("merge.wt_on_other", wt=wt, on=cur or i18n.t("merge.detached"), branch=br))
        dirty, causes = self.dirty(wt, eid)
        if dirty:
            raise Stop(
                i18n.t(
                    "merge.wt_dirty",
                    branch=br,
                    files=clip("; ".join(dirty), 160),
                    causes="".join(" — " + c for c in causes),
                )
            )
        code, _, err = self.git(wt, "fetch", "-q", self.remote, timeout=300)
        if code != 0:
            raise Stop(i18n.t("merge.fetch_failed", wt=wt, why=clip(err, 160)))
        head, ob = self.rev(wt, "HEAD"), self.rev(wt, f"{self.remote}/{br}")
        if not ob:
            raise Stop(i18n.t("merge.no_remote_branch", ref=f"{self.remote}/{br}"))
        if pr.get("headRefOid"):
            shown, why = self.pr_head(e["pr"], ob, pr)
            if shown != ob:
                raise Stop(
                    i18n.t(
                        "merge.head_on_github",
                        pr=e["pr"],
                        shown=(shown or "?")[:7],
                        ref=f"{self.remote}/{br}",
                        sha=ob[:7],
                        looks=i18n.t("merge.looks_failed", n=HEAD_LOOKS, s=f"{self.look_s():g}", why=why)
                        if why
                        else "",
                    )
                )
        ahead = []
        if head != ob:
            if self.is_ancestor(wt, head, ob):
                if self.git(wt, "merge", "-q", "--ff-only", f"{self.remote}/{br}")[0] != 0:
                    raise Stop(i18n.t("merge.ff_only_failed", ref=f"{self.remote}/{br}", wt=wt))
                self.say(eid, i18n.t("merge.fast_forwarded", branch=br, ref=f"{self.remote}/{br}", sha=ob[:7]))
            elif self.is_ancestor(wt, ob, head):
                ahead = self.git(wt, "log", "--first-parent", "--format=%h %s", f"{self.remote}/{br}..HEAD")[
                    1
                ].splitlines()
                self.say(
                    eid,
                    i18n.t(
                        "merge.local_ahead",
                        branch=br,
                        head=head[:7],
                        n=len(ahead),
                        ref=f"{self.remote}/{br}",
                        commits=clip("; ".join(ahead), 200),
                    ),
                )
            else:
                raise Stop(i18n.t("merge.diverged", branch=br, ref=f"{self.remote}/{br}", head=head[:7], sha=ob[:7]))
        main_ref = f"{self.remote}/{self.base}"
        res = self.sync(wt, br, main_ref)
        if e.get("nudge_due") and not (res["push"] or ahead):  # a merge GitHub holds of this head: a fresh head
            code, _, err = self.git(
                wt, "commit", "--allow-empty", "-q", "-m", "Empty commit: a fresh head for the merge GitHub holds"
            )
            if code != 0:
                raise Stop(i18n.t("merge.empty_commit_failed", branch=br, why=clip(err, 200)))
            res = dict(res, head=self.rev(wt, "HEAD"), note=i18n.t("merge.empty_commit"))
            ahead = [res["head"]]
        for f in res["resolved"]:
            self.say(eid, i18n.t("merge.resolved_prepared", file=f))
        if res["auto"]:  # the journal's line: what the queue resolved by itself, and how (one merge commit)
            self.say(
                eid,
                i18n.t(
                    "merge.resolved_auto",
                    what=main_ref,
                    sha=(self.rev(wt, main_ref) or "?")[:7],
                    branch=br,
                    how="; ".join(res["auto"]),
                ),
            )
        if res.get("golden"):  # kept before the push: a stop at the push re-records it on the resume
            self.update(eid, "golden", golden_pending=res["head"])
        g = (self.m.get("auto") or {}).get("golden") or {}
        pend = self.entry(eid).get("golden_pending")
        regolden = bool(pend) and (  # a re-record follows the push: its own push takes the trial
            bool(res.get("golden"))
            or (
                self.is_ancestor(wt, pend, res["head"])
                and self.git(wt, "diff", "--quiet", pend, res["head"], "--", g.get("file") or ".")[0] == 0
            )
        )
        pushing = bool(res["push"] or ahead)
        line = self.trial_tree_line(e, wt, res["head"], with_push=pushing and not regolden)
        if line:
            self.say(eid, line)
        if pushing:
            self.wait_trial_run(e, wt, res["head"])  # its trial's run of the same tree, still going: that run first
            self.push(
                eid,
                wt,
                br,
                res["head"],
                i18n.t(
                    "merge.ci_anew",
                    what=i18n.t(
                        "merge.pushed_main",
                        what=main_ref,
                        sha=(self.rev(wt, main_ref) or "?")[:7],
                        branch=br,
                        head=res["head"][:7],
                    )
                    if res["push"]
                    else i18n.t("merge.pushed_local", branch=br, head=res["head"][:7], note=res["note"]),
                ),
                trial=not regolden,
            )
            if e.get("nudge_due"):  # the fresh head is on GitHub
                self.update(eid, "nudged", nudge_due=None)
        else:
            self.update(eid, "head", head=res["head"], pushed=False, say=res["note"])
        if regolden:
            self.golden(eid, wt, br, res["head"])
        elif pend:
            self.update(
                eid,
                "golden_done",
                golden_pending=None,
                say=i18n.t("merge.golden_own", branch=br, file=g.get("file"), sha=pend[:7]),
            )
        return "ci"

    # --- merge.mode bors: the trial is the only gate, main fast-forwards to it, the PR's branch is never touched ---
    def bors(self):
        return self.m.get("mode") == "bors"

    def only_checked(self, e, sha):
        """Only the head `merge add` took in rides (`checked_head`): the gates read the check and the private scan
        against that one. Another head — a commit pushed after it — is a stop, and so is an entry that keeps none (from
        before the queue kept it). A new head goes in by a new `merge add`, which asks the gates about it.
        """
        want = e.get("checked_head")
        if want and sha == want:
            return
        raise Stop(
            i18n.t(
                "merge.head_unchecked" if want else "merge.head_unkept",
                n=e["pr"],
                sha=(sha or "?")[:7],
                want=(want or "?")[:7],
                id=e["id"],
            )
        )

    def step_probe(self, e, pr):
        """The sync step in bors mode: main merged into the PR's checked head (only_checked) in a throwaway worktree of
        the main clone (the same merge and auto-resolution as the sync's), the result pushed to
        `<merge.trial_prefix><PR>` and recorded as the entry's head and trial; the PR's branch gets no push and no
        commit. A head main already holds needs no merge: the PR's head is the probe. → the next step (ci).
        """
        eid, br, n = e["id"], e["branch"], e["pr"]
        if not os.path.isdir(self.clone):
            raise Stop(i18n.t("merge.no_clone", clone=self.clone))
        code, _, err = self.git(self.clone, "fetch", "-q", self.remote, timeout=300)
        if code != 0:
            raise Stop(i18n.t("merge.fetch_failed", wt=self.clone, why=clip(err, 160)))
        own = self.rev(self.clone, f"{self.remote}/{br}")
        if not own:
            raise Stop(i18n.t("merge.no_remote_branch", ref=f"{self.remote}/{br}"))
        if pr.get("headRefOid"):
            shown, why = self.pr_head(n, own, pr)
            if shown != own:
                raise Stop(
                    i18n.t(
                        "merge.head_on_github",
                        pr=n,
                        shown=(shown or "?")[:7],
                        ref=f"{self.remote}/{br}",
                        sha=own[:7],
                        looks=i18n.t("merge.looks_failed", n=HEAD_LOOKS, s=f"{self.look_s():g}", why=why)
                        if why
                        else "",
                    )
                )
        self.only_checked(e, own)
        main_ref = f"{self.remote}/{self.base}"
        main = self.rev(self.clone, main_ref)
        if self.is_ancestor(self.clone, main_ref, own):
            tree, note, merged = self.tree(self.clone, own), i18n.t("merge.in_already", what=main_ref, branch=br), None
        else:
            with self.scratch(self.clone, own, "probe") as tw:
                res = self.merge_in(tw, main_ref, br, main_ref, "real")
            if res.get("golden"):
                raise Stop(i18n.t("merge.probe_golden", n=n))
            tree, note, merged = self.tree(self.clone, res["head"]), res["note"], res["head"]
            for f in res["resolved"]:
                self.say(eid, i18n.t("merge.resolved_prepared", file=f))
            if res["auto"]:
                self.say(
                    eid,
                    i18n.t(
                        "merge.resolved_auto",
                        what=main_ref,
                        sha=(main or "?")[:7],
                        branch=br,
                        how="; ".join(res["auto"]),
                    ),
                )
        if not tree or not main:
            raise Stop(i18n.t("merge.commit_failed", why="?"))
        if tree == self.tree(self.clone, main):  # the probe would be main's own tree: nothing to land
            raise Stop(i18n.t("merge.nothing_to_merge", n=n, base=self.base))
        # one rule: the probe is always a new commit, main its first parent and the PR's head the second
        probe = self.main_first(tree, main, own, merged)
        name = self.trial_branch(n)
        ok, why = self.push_trial(self.clone, name, probe)
        if not ok:
            raise Stop(i18n.t("merge.probe_not_pushed", name=name, n=n, head=probe[:7], why=why))
        main = self.rev(self.clone, main_ref)
        rec = {
            "branch": name,
            "own": own,
            "base": main,
            "base_tree": self.tree(self.clone, main) if main else None,
            "on": main_ref,
            "ts": stamp(self.clock()),
            "status": "pushed",
            "sha": probe,
            "tree": self.tree(self.clone, probe),
            "riding": True,
            "bors": True,
        }
        self.trial_put(e, rec, riding=True)
        self.update(
            eid,
            "pushed",
            head=probe,
            pr_head=own,
            ff_sha=None,
            pushed=True,
            say=i18n.t("merge.probe_pushed", name=name, sha=probe[:7], what=main_ref, own=own[:7], note=note),
        )
        return "ci"

    def main_first(self, tree, main, own, merge_sha=None):
        """The probe: a commit of `tree` with main first and the PR's head second (what `gh pr merge` makes). The
        message is the merge commit's when there is one.
        """
        code, msg, err = 0, i18n.t("merge.probe_message", own=own[:7], base=self.base), ""
        if merge_sha:
            code, msg, err = self.git(self.clone, "log", "-1", "--format=%B", merge_sha)
        code2, out, err2 = self.git(self.clone, "commit-tree", tree, "-p", main, "-p", own, "-m", msg.rstrip("\n"))
        if code != 0 or code2 != 0 or not out.strip():
            raise Stop(i18n.t("merge.commit_failed", why=clip(err or err2 or out, 200)))
        return out.strip()

    def step_probe_ci(self, e):
        """The CI step in bors mode: the full run of the probe, the one gate. → the next step (merge)."""
        eid = e["id"]
        tr, head = e.get("trial") or {}, e["head"]
        name = tr.get("branch") or self.trial_branch(e["pr"])
        remote = self.remote_head(self.clone, name)
        if tr.get("sha") != head or remote != head:  # a probe GitHub lacks: back to the step that builds it
            self.say(
                eid,
                i18n.t(
                    "merge.remote_not_head",
                    ref=f"{self.remote}/{name}",
                    sha=(remote or "?")[:7],
                    head=head[:7],
                ),
            )
            return "sync"
        what = i18n.t("merge.probe_run", n=e["pr"], branch=name, sha=head[:7])
        self.wait_runs(eid, name, head, float(self.m["ci_timeout_min"]), what, newest=True)
        self.say(eid, i18n.t("merge.green", what=what))
        return "merge"

    def ff_probe(self, e, pr):
        """The merge step in bors mode: main fast-forwards to the green probe (`<probe>:refs/heads/<base>`, never
        forced), after the checks a merge makes: the probe holds the checked head (only_checked), the PR's head is that
        one, main has not moved past the probe's base. Either of the last two gone: back to the sync, which builds a
        new probe — or stops, when the PR's head is no longer the checked one. Then the PR counts
        as merged (GitHub shows it so once its head is in main; else the queue closes it with the commit's link).
        → the step to go back to (str), or the PR as merged: {"state": "MERGED", "mergeCommit": {"oid": probe}}.
        """
        eid, n = e["id"], e["pr"]
        probe, own = e.get("head"), e.get("pr_head")
        if not probe or not own:
            raise Stop(i18n.t("merge.no_tested_head", n=n))
        if not e.get("ff_sha"):  # (a resume after the push: main has the probe, only the PR is left to close)
            self.check_pr(e, pr)
            self.only_checked(e, own)
            if pr.get("headRefOid") != own:
                self.say(eid, i18n.t("merge.probe_pr_moved", n=n, sha=(pr.get("headRefOid") or "?")[:7], own=own[:7]))
                return "sync"
            self.gates(e)
            self.alive(eid)
            main_ref = f"{self.remote}/{self.base}"
            code, _, err = self.git(self.clone, "fetch", "-q", self.remote, timeout=300)
            if code != 0:
                raise Stop(i18n.t("merge.fetch_failed", wt=self.clone, why=clip(err, 160)))
            if not self.is_ancestor(self.clone, main_ref, probe):
                self.say(
                    eid, i18n.t("merge.probe_stale", base=self.base, sha=(self.rev(self.clone, main_ref) or "?")[:7])
                )
                return "sync"
            code, out, err = self.git(
                self.clone, "push", "-q", self.remote, f"{probe}:refs/heads/{self.base}", timeout=300
            )
            if code != 0:
                self.git(self.clone, "fetch", "-q", self.remote, timeout=300)
                if not self.is_ancestor(self.clone, main_ref, probe):  # main moved while the push went
                    self.say(
                        eid,
                        i18n.t("merge.probe_stale", base=self.base, sha=(self.rev(self.clone, main_ref) or "?")[:7]),
                    )
                    return "sync"
                raise Stop(
                    self.net_gave_up(i18n.t("merge.the_merge_of", n=n), code, out, err)
                    or i18n.t("merge.ff_refused", n=n, base=self.base, sha=probe[:7], why=clip(err or out, 200))
                )
            self.update(eid, "ff", ff_sha=probe, say=i18n.t("merge.ff_done", base=self.base, sha=probe[:7], n=n))
        seen, why = self.look_until(
            n, "state", lambda p: p.get("state") == "MERGED", i18n.t("merge.the_merged_pr"), MERGED_LOOKS
        )
        if (seen or pr).get("state") not in ("MERGED", "CLOSED"):  # (CLOSED: closed by the queue before a resume)
            now = self.pr_view(n).get("headRefOid")
            if now != own:  # a commit came after the head check: main does not hold it, the PR stays open
                raise Stop(
                    i18n.t(
                        "merge.ff_late_commit", n=n, base=self.base, sha=probe[:7], now=(now or "?")[:7], own=own[:7]
                    )
                )
            code, out, err = self.gh(
                "pr",
                "close",
                str(n),
                "-R",
                self.repo,
                "--comment",
                i18n.t("merge.closed_comment", base=self.base, sha=probe),
            )
            if code != 0:
                raise Stop(i18n.t("merge.close_failed", n=n, sha=probe[:7], why=clip(err or out or why, 200)))
        return {"state": "MERGED", "mergeCommit": {"oid": probe}}

    def golden(self, eid, wt, br, head):
        g = (self.m.get("auto") or {}).get("golden") or {}
        out_dir = tempfile.mkdtemp(prefix="merge-golden-")
        try:
            argv = argv_of(g.get("cmd") or [], remote=self.remote, branch=br, out=out_dir)
            self.update(
                eid,
                "golden",
                golden_pending=head,
                say=i18n.t("merge.golden_rerecord", branch=br, file=g.get("file"), head=head[:7], cmd=" ".join(argv)),
            )
            code, out, err = self.sh.run(argv, cwd=wt, timeout=int(self.m.get("golden_timeout_s") or 5400))
            name = os.path.basename(g.get("file") or "golden.json")
            got = sorted(os.path.join(d, f) for d, _, fs in os.walk(out_dir) for f in fs if f == name)
            if code != 0 or len(got) != 1:
                raise Stop(
                    i18n.t(
                        "merge.golden_failed",
                        file=g.get("file"),
                        branch=br,
                        head=head[:7],
                        how=exit_text(code),
                        n=len(got),
                        name=name,
                        why=clip((err or out)[-300:], 160),
                        pr=self.entry(eid)["pr"],
                    )
                )
            shutil.copyfile(got[0], os.path.join(wt, g["file"]))
            if self.git(wt, "status", "--porcelain", "--", g["file"])[1].strip():
                if (
                    self.git(wt, "add", "--", g["file"])[0] != 0
                    or self.git(wt, "commit", "-q", "-m", "Re-record {} on the merge".format(g["file"]))[0] != 0
                ):
                    raise Stop(i18n.t("merge.golden_commit_failed", file=g["file"], branch=br))
                new = self.rev(wt, "HEAD")
                self.push(eid, wt, br, new, i18n.t("merge.golden_pushed", file=g["file"], sha=new[:7]), trial=True)
            else:
                self.say(eid, i18n.t("merge.golden_same", file=g["file"]))
            self.update(eid, "golden_done", golden_pending=None)
        finally:
            shutil.rmtree(out_dir, ignore_errors=True)

    def push(self, eid, wt, br, head, say, trial=False):
        """A plain push of the branch (never forced; no scan here: the private scan of a PR is the stage «check»'s);
        GitHub then has the head CI runs on.
        trial: the riding PR's own trial goes first, with the same commits (mergetrials.trial_with_push), and the
        branch's push waits until that run tests.
        """
        if trial:
            self.trial_with_push(eid, wt, br, head)
        code, _, err = self.git(wt, "push", "-q", self.remote, br, timeout=300)
        if code != 0:
            raise Stop(i18n.t("merge.push_failed", branch=br, why=clip(err, 200)))
        self.update(eid, "pushed", head=head, pushed=True, say=say)

    def pr_head(self, n, sha, pr):
        """The PR's head as GitHub shows it: sha, or what the last look read. GitHub may lag a push by a few seconds:
        a head that is not sha yet is looked at again after the pause (look_until, HEAD_LOOKS looks at most).
        → (that head, why the last look failed or None).
        """
        if pr.get("headRefOid") == sha:
            return sha, None
        self.sleep(self.look_s())
        seen, why = self.look_until(
            n, "headRefOid", lambda p: p.get("headRefOid") == sha, i18n.t("merge.the_pr_head"), HEAD_LOOKS
        )
        return (seen or pr).get("headRefOid"), why

    def remote_head(self, wt, br):
        """The branch's head on the remote itself (git ls-remote), not a local ref."""
        code, out, _ = self.git(wt, "ls-remote", self.remote, f"refs/heads/{br}", timeout=120)
        return out.split()[0] if code == 0 and out.split() else None

    # --- waiting for the runs of one sha ---
    def wait_runs(self, eid, branch, sha, timeout_min, what, deploy=False, newest=False):
        """The runs of sha on branch, polled until green (→ the runs), failed (Stop), or GitHub not starting them
        (waiting, GithubExit). newest: only the newest run counts (a trial's branch pushed again with the same sha
        has a run per push; the older ones tested nothing new).
        """
        m = self.m
        poll = float(m["poll_s"])
        t0 = self.clock()
        pending_since = t0
        while True:
            self.alive(eid)
            now = self.clock()
            runs = self.runs(branch, sha)
            if newest and runs:
                runs = [max(runs, key=lambda r: (r.get("createdAt") or "", int(r.get("databaseId") or 0)))]
            kind, text, rid, rerunnable, code = classify(runs, self.jobs, now, float(m["queued_max_min"]))
            # the runners' fallbacks: CI's on every run, the deploy's on main's; a cancel or a rerun in flight: it waits
            if self.fallbacks(eid, runs, kind, now, ("ci", "cd") if deploy else ("ci",)):
                pending_since = now
                self.sleep(poll)
                continue
            if kind == "none":
                if now - t0 < float(m["run_appear_min"]) * 60:
                    kind = "pending"
                else:
                    kind, code, text = (
                        "github",
                        wait_code("no_run"),
                        i18n.t(
                            "merge.no_run_after",
                            workflow=m["ci_workflow"],
                            branch=branch,
                            sha=sha[:7],
                            min=int((now - t0) // 60),
                        ),
                    )
            if kind == "green":
                self.github_over(eid)
                return runs
            if kind == "failed":
                if self.ci_net_rerun(eid, rid, what):
                    pending_since = self.clock()
                    self.sleep(poll)
                    continue
                raise Stop(i18n.t("merge.what_text", what=what, text=text))
            if kind == "github":
                g = self.github(eid, text, rid, rerunnable, code)
                last = epoch(g.get("last_rerun") or g["since"]) or now
                after = m.get("github_rerun_after_min")
                if (
                    rerunnable
                    and after is not None
                    and g.get("reruns", 0) < int(m["github_reruns_max"])
                    and now - last >= float(after) * 60
                ):
                    self.do_rerun(eid, rid, i18n.t("merge.the_timer", min=after))
                elif now - (epoch(g["since"]) or now) >= float(m["github_wait_max_min"]) * 60:
                    raise GithubExit
                pending_since = now
            else:
                if self.github_over(eid):
                    pending_since = now
                if now - pending_since > float(timeout_min) * 60:
                    raise Stop(i18n.t("merge.not_done_after", what=what, min=int(timeout_min)))
            self.sleep(0 if self.presync(eid) else poll)  # the wait builds the next PRs' trials (mergetrials.py)

    def ci_net_rerun(self, eid, rid, what):
        mx, pats = int(self.m.get("ci_net_reruns") or 0), self.m.get("ci_net_patterns") or []
        if not mx or not pats or rid is None:
            return False
        done = dict(self.entry(eid).get("ci_net") or {})
        k = str(rid)
        if int(done.get(k) or 0) >= mx:
            return False
        code, out, _ = self.gh("run", "view", k, "--log-failed", "-R", self.repo, timeout=120)
        hit = mergeauto.net_hit(out, pats) if code == 0 else None
        if not hit:
            return False
        code, out, err = self.gh("run", "rerun", k, "--failed", "-R", self.repo)
        if code != 0:
            self.say(eid, i18n.t("merge.net_rerun_refused", run=k, hit=hit, why=clip(err or out, 160)))
            return False
        done[k] = int(done.get(k) or 0) + 1
        self.update(
            eid,
            "ci_net_rerun",
            ci_net=done,
            say=i18n.t("merge.net_rerun", what=what, hit=hit, run=k, i=done[k], n=mx),
        )
        return True

    def github(self, eid, text, rid, rerunnable, code):
        """The entry waits for GitHub: text is said once, while the wait's code and run stay the same (an older
        record, kept with no code, is the same wait when its text is).
        """
        e = self.entry(eid)
        g = e.get("github")
        if (
            e["status"] == "github"
            and g
            and g.get("run") == rid
            and (g["code"] == code if g.get("code") else g.get("reason") == text)
        ):
            return g
        g = dict(g or {}, reason=text, code=code, run=rid, rerunnable=bool(rerunnable))
        g.setdefault("since", stamp(self.clock()))
        g.setdefault("reruns", 0)
        st = self.githubstatus() if e["status"] != "github" else g.get("githubstatus")
        if st:
            g["githubstatus"] = st
        self.update(
            eid,
            "github",
            status="github",
            github=g,
            say=i18n.t("merge.github_wait", text=text, status=f"; githubstatus: {st}" if st else ""),
        )
        return g

    def github_over(self, eid):
        e = self.entry(eid)
        if e["status"] != "github":
            return False
        self.update(
            eid,
            "github_over",
            status="riding",
            github=None,
            say=i18n.t("merge.github_back", reason=(e.get("github") or {}).get("reason")),
        )
        return True

    def githubstatus(self):
        cmd = self.m.get("githubstatus")
        if not cmd:
            return None
        code, out, _ = self.sh.run(argv_of(cmd), timeout=20)
        if code != 0:
            return None
        try:
            comps = json.loads(out).get("components") or []
        except ValueError:
            return None
        for c in comps:
            if c.get("name") == "Actions":
                return "Actions {}".format(c.get("status"))
        return None

    def do_rerun(self, eid, rid, why):
        code, out, err = self.gh("run", "rerun", str(rid), "--failed", "-R", self.repo)
        e = self.entry(eid)
        g = dict(e.get("github") or {})
        if code != 0:
            self.say(eid, i18n.t("merge.rerun_refused", run=rid, why=why, err=clip(err or out, 160)))
            g["last_rerun"] = stamp(self.clock())  # not again at once
            self.update(eid, "rerun_refused", github=g)
            return False
        g.update(reruns=int(g.get("reruns", 0)) + 1, last_rerun=stamp(self.clock()))
        self.update(
            eid,
            "rerun",
            github=g,
            say=i18n.t("merge.rerun", run=rid, why=why, i=g["reruns"], n=self.m["github_reruns_max"]),
        )
        return True

    def fallbacks(self, eid, runs, kind, now, keys):
        """One poll of the runs for the fallbacks `keys` → True while one holds the poll."""
        return any(self.fallback(eid, key, runs, kind, now) for key in keys)

    def fallback(self, eid, key, runs, kind, now):
        """One poll of the runs for one fallback → True while it holds the poll (its cancel not landed, its rerun
        not seen yet): the runs' verdict waits for it.
        """
        c = self.m.get(FALLBACKS[key])
        if not c:
            return False
        fb = self.entry(eid).get(key + "_runner")
        if fb and not fb.get("back"):
            return self.fb_follow(eid, key, fb, runs, now)
        if kind != "github":  # only a job GitHub leaves queued starts one
            return False
        for r in runs:
            if r.get("status") == "completed" or fb_spent(fb, r):  # one per attempt: a rerun's queued job gets its own
                continue
            job = self.fb_stuck(c, r, now)
            if not job:
                continue
            n = int(fb.get("n") or 1) + 1 if fb and fb.get("run") == r.get("databaseId") else 1
            if n > int(self.m["fallback_attempts_max"]):
                self.fb_note(
                    eid,
                    key,
                    i18n.t(
                        "merge.fb_limit",
                        run=r.get("databaseId"),
                        n=n - 1,
                        what=i18n.t("merge.fb_what." + key),
                        main=label_names(c["main"]),
                    ),
                )
                continue
            return self.fb_switch(eid, key, c, r, job, now, n)
        return False

    def fb_stuck(self, c, r, now):
        names = c.get("jobs") or [self.m["deploy_job"]]
        want = {x.lower() for x in c["main"]}
        limit = now - float(self.m["queued_max_min"]) * 60
        for j in self.jobs(r.get("databaseId")) or []:
            if (
                j.get("name") in names
                and j.get("status") in NOT_STARTED
                and not _ran(j)
                and (epoch(j.get("created_at") or "") or now) <= limit
                and want <= {str(x).lower() for x in j.get("labels") or []}
            ):
                return j
        return None

    def fb_note(self, eid, key, line):
        """A line said once (a wait the next polls would repeat)."""
        if self.entry(eid).get(key + "_note") != line:
            self.update(eid, key + "_note", say=line, **{key + "_note": line})

    def set_var(self, var, labels):
        return self.gh("variable", "set", var, "--body", labels_json(labels), "-R", self.repo)

    def fb_switch(self, eid, key, c, r, dep, now, n=1):
        what, field = i18n.t("merge.fb_what." + key), key + "_runner"
        try:
            rs = self.runners()
        except MergeError as ex:
            self.fb_note(
                eid,
                key,
                i18n.t("merge.fb_unreadable", why=clip(ex, 120), what=what, main=label_names(c["main"])),
            )
            return False

        def online(labels):
            want = {x.lower() for x in labels}
            return sorted(str(n) for n, st, have in rs if st == "online" and want <= have)

        if online(c["main"]):
            return False
        spare = online(c["fallback"])
        if not spare:
            self.fb_note(
                eid,
                key,
                i18n.t(
                    "merge.fb_none_online", main=label_names(c["main"]), spare=label_names(c["fallback"]), what=what
                ),
            )
            return False
        rid = r.get("databaseId")
        waited = int((now - (epoch(dep.get("created_at") or "") or now)) // 60)
        fb = {
            "var": c["var"],
            "run": rid,
            "attempt": int(r.get("attempt") or 1),
            "job": dep.get("name"),
            "waited_min": waited,
            "to": list(c["fallback"]),
            "back_to": list(c["main"]),
            "spare": spare,
            "since": stamp(self.clock()),
            "back": None,
            "repo": self.repo,
            "n": n,
        }
        self.update(eid, field, **{field: fb})  # kept first: a runner that dies after the change still sets it back
        code, out, err = self.set_var(c["var"], c["fallback"])
        if code != 0:
            fb = dict(fb, var_refused=clip(err or out, 120), back=stamp(self.clock()))
            self.update(
                eid,
                field + "_refused",
                say=i18n.t(
                    "merge.fb_set_refused", var=c["var"], why=fb["var_refused"], what=what, main=label_names(c["main"])
                ),
                **{field: fb},
            )
            return False
        self.say(
            eid,
            i18n.t(
                "merge.fb_switch",
                main=label_names(c["main"]),
                job=dep.get("name"),
                min=waited,
                var=c["var"],
                to=labels_json(c["fallback"]),
                spare=", ".join(spare),
                run=rid,
            ),
        )
        code, out, err = self.gh("run", "cancel", str(rid), "-R", self.repo)
        if code != 0:
            fb = dict(self.entry(eid)[field], cancel_refused=clip(err or out, 120))
            self.update(
                eid,
                key + "_cancel_refused",
                say=i18n.t("merge.fb_cancel_say", run=rid, why=fb["cancel_refused"]),
                **{field: fb},
            )
            self.fb_back(eid, key, fb, i18n.t("merge.fb_cancel_why"))
            return False
        self.github(eid, fb_reason(fb, key), rid, False, wait_code("fallback", key))
        return True

    def fb_follow(self, eid, key, fb, runs, now):
        r = next((x for x in runs if x.get("databaseId") == fb["run"]), None)
        if r is None:
            return False
        done = r.get("status") == "completed"
        if int(r.get("attempt") or 1) > int(fb["attempt"]):  # the rerun is GitHub's now: back once it is over
            if done:
                self.fb_back(
                    eid,
                    key,
                    fb,
                    i18n.t("merge.fb_attempt", run=fb["run"], attempt=r.get("attempt"), result=r.get("conclusion")),
                )
            return False
        acted = False
        if done and not fb.get("rerun"):
            tries = int(fb.get("rerun_refused") or 0)
            if tries >= int(self.m["github_reruns_max"]):
                return False  # refused every time: the wait for GitHub decides (`merge rerun` by hand)
            acted = self.do_rerun(
                eid,
                fb["run"],
                i18n.t("merge.fb_rerun_why", what=i18n.t("merge.fb_what." + key), to=label_names(fb["to"])),
            )
            fb = dict(fb, **({"rerun": stamp(self.clock())} if acted else {"rerun_refused": tries + 1}))
            self.update(eid, key + ("_rerun" if acted else "_rerun_refused"), **{key + "_runner": fb})
        self.github(eid, fb_reason(fb, key), fb["run"], False, wait_code("fallback", key))  # said once
        if not acted and now - (epoch(fb["since"]) or now) >= float(self.m["github_wait_max_min"]) * 60:
            raise GithubExit  # the variable stays: the next `merge run` follows the run and sets it back
        return True

    def fb_back(self, eid, key, fb, why):
        field = key + "_runner"
        code, out, err = self.set_var(fb["var"], fb["back_to"])
        if code != 0:
            fb = dict(fb, back_error=clip(err or out, 120))
            self.update(
                eid,
                field + "_back_refused",
                say=i18n.t("merge.fb_back_refused", var=fb["var"], why=fb["back_error"], cmd=back_command(fb)),
                **{field: fb},
            )
            return
        fb = dict(fb, back=stamp(self.clock()), back_error=None, back_why=why)
        self.update(
            eid,
            field + "_back",
            say=i18n.t("merge.fb_back_say", var=fb["var"], to=labels_json(fb["back_to"]), why=why),
            **{field: fb},
        )

    # --- step 2: the branch's CI ---
    def step_ci(self, e):
        if self.bors():
            return self.step_probe_ci(e)
        head = e["head"]
        wt = e["worktree"]
        if os.path.isdir(wt):  # CI runs only on a head GitHub has: one it lacks goes back to the sync (and its push)
            remote = self.remote_head(wt, e["branch"])
            if remote and remote != head:
                self.say(
                    e["id"],
                    i18n.t(
                        "merge.remote_not_head",
                        ref="{}/{}".format(self.remote, e["branch"]),
                        sha=remote[:7],
                        head=head[:7],
                    ),
                )
                return "sync"
        self.wait_runs(
            e["id"],
            e["branch"],
            head,
            float(self.m["ci_timeout_min"]),
            i18n.t("merge.ci_of", branch=e["branch"], head=head[:7]),
        )
        self.say(e["id"], i18n.t("merge.ci_green", branch=e["branch"], head=head[:7]))
        # its trial after its own CI, never beside it: a CI that marks a tree its full run tested then has the trial's
        # run reuse that, rather than two full runs of one tree at once
        trial = self.own_trial(e)
        if trial:  # one rule: it merges only when the full run of its tree is green (a red one stops the queue)
            what = i18n.t(
                "merge.full_run",
                n=e["pr"],
                tree=(trial.get("tree") or "?")[:7],
                branch=trial["branch"],
                sha=trial["sha"][:7],
            )
            self.wait_runs(e["id"], trial["branch"], trial["sha"], float(self.m["ci_timeout_min"]), what, newest=True)
            self.say(e["id"], i18n.t("merge.green", what=what))
        return "merge"

    # --- step 3: the merge, then the stack ---
    def step_merge(self, e):
        eid, n = e["id"], e["pr"]
        pr = self.pr_view(n)
        if self.bors() and pr["state"] != "MERGED":  # main fast-forwards to the probe; the PR counts as merged then
            pr = self.ff_probe(e, pr)
            if isinstance(pr, str):
                return pr
        if pr["state"] != "MERGED":
            self.check_pr(e, pr)
            if not e.get("head"):
                raise Stop(i18n.t("merge.no_tested_head", n=n))
            if pr.get("headRefOid") != e["head"]:
                raise Stop(i18n.t("merge.head_moved", n=n, sha=(pr.get("headRefOid") or "?")[:7], head=e["head"][:7]))
            self.gates(e)
            self.alive(eid)
            code, out, err, stuck = self.pr_merge(n, e["head"])
            if stuck:
                return self.nudge(e, clip(err or out, 200))
            if code != 0:
                raise Stop(
                    self.net_gave_up(i18n.t("merge.the_merge_of", n=n), code, out, err)
                    or i18n.t("merge.merge_refused", n=n, why=clip(err or out, 200))
                )
            pr, why = self.look_merged(n, pr)
            if why:
                raise Stop(i18n.t("merge.merged_no_commit", n=n, looks=MERGED_LOOKS, s=f"{self.look_s():g}", why=why))
        sha = (pr.get("mergeCommit") or {}).get("oid")
        if pr["state"] != "MERGED" or not sha:
            raise Stop(i18n.t("merge.no_merge_commit", n=n, state=pr["state"]))
        e = self.update(
            eid,
            "merged_pr",
            merged={"sha": sha, "ts": stamp(self.clock())},
            sha=sha,
            say=i18n.t("merge.merged_as", n=n, sha=sha[:7]),
        )
        for line in self.stack_done(e, sha):
            self.say(eid, line)
        self.after_merge_worktree(eid)
        return "deploy"

    def look_s(self):
        return min(LOOK_S, float(self.m["poll_s"]))

    def look_until(self, n, fields, done, what, looks):
        """The PR looked at until done(the fields read) holds, `looks` looks at most, look_s() apart. Each look is one
        `gh pr view` call with no tries of its own (net=False, as pr_merge's look); a failed one says so and the next
        comes after the pause. → (the fields the last look that answered read, or None; why the last look failed, or
        None when it answered).
        """
        pause, seen, why = self.look_s(), None, None
        for i in range(looks):
            if i:
                self.sleep(pause)
            code, out, err = self.gh("pr", "view", str(n), "-R", self.repo, "--json", fields, net=False)
            try:
                got = json.loads(out or "null") if code == 0 else None
            except ValueError:
                got = None
            if isinstance(got, dict):
                seen, why = got, None
                if done(got):
                    break
                continue
            why = (
                i18n.t("merge.no_answer")
                if code is None
                else i18n.t("merge.exit_why", code=code, why=clip(err or out, 140))
                if code
                else i18n.t("merge.not_json", out=clip(out, 120))
            )
            self.out(
                i18n.t(
                    "merge.look_failed",
                    n=n,
                    i=i + 1,
                    of=looks,
                    what=what,
                    why=why,
                    again=i18n.t("merge.again_in", s=f"{pause:g}") if i + 1 < looks else "",
                )
            )
        return seen, why

    def look_merged(self, n, pr):
        """After `gh pr merge` went through: the PR looked at until GitHub shows its merge commit (look_until,
        MERGED_LOOKS looks at most). → (the PR as the last look that answered read it, or pr as it was; why the last
        look failed, or None when it answered).
        """
        seen, why = self.look_until(
            n,
            "state,mergeCommit",
            lambda p: p.get("state") == "MERGED" and bool((p.get("mergeCommit") or {}).get("oid")),
            i18n.t("merge.the_merged_pr"),
            MERGED_LOOKS,
        )
        return (dict(pr, **seen) if seen else pr), why

    def pr_merge(self, n, head):
        """gh pr merge; a transient failure of it (the network's, or GitHub's own: a 50x, GraphQL's «Something went
        wrong») is net_retry's rule with one more step: after the pause the PR is looked at first (merged after all:
        done), then the merge is tried again. The look is one call (no tries of its own): a failed look just tries
        the merge again, whose --match-head-commit refuses a moved head. A try again that GitHub answers «Merge
        already in progress» (mergeauto.STUCK_MERGE_RE) is looked at once more after the pause; not merged, that pair
        is GitHub holding a merge of the head that never ends: stuck (step_merge's nudge). → (code, out, err, stuck).
        """
        tries, pause = self.net_tries()
        flaky = False
        for i in range(tries + 1):
            code, out, err = self.gh("pr", "merge", str(n), "-R", self.repo, "--merge", "--match-head-commit", head)
            text = "{}\n{}".format(err or "", out or "")
            if code != 0 and flaky and mergeauto.STUCK_MERGE_RE.search(text):
                self.out(i18n.t("merge.stuck_look", n=n, why=clip(err or out, 160)))
                self.sleep(pause)
                if self.merged_look(n):
                    return 0, "", "", False
                return code, out, err, True
            if code == 0 or i == tries or not mergeauto.is_net(code, text):
                return code, out, err, False
            flaky = True
            self.net_again("gh pr merge %d" % n, code, out, err, i, tries, pause, looked=i18n.t("merge.looked_first"))  # noqa: UP031
            self.sleep(pause)
            if self.merged_look(n):
                return 0, "", "", False
        return code, out, err, False

    def merged_look(self, n):
        """One look at the PR (one call, no tries of its own): merged after all → True, said."""
        looked, pr_out, _ = self.gh("pr", "view", str(n), "-R", self.repo, "--json", "state", net=False)
        try:
            if looked == 0 and (json.loads(pr_out or "null") or {}).get("state") == "MERGED":
                self.out(i18n.t("merge.merged_after_all", n=n))
                return True
        except (ValueError, AttributeError):
            pass
        return False

    def nudge(self, e, why):
        """GitHub holds a merge of the PR's head that never ends (pr_merge: a transient failure, then «Merge already
        in progress», the PR not merged): a fresh head clears it. Back to the sync with nudge_due: a sync that pushes
        (main moved) is that fresh head; else the sync pushes an empty commit on the head (a plain push).
        Then CI on it and the merge again — its trial's run stands for the same tree. merge.merge_nudges such heads
        a ride at most (from its resume), then a stop. → the next step.
        """
        n, done, most = e["pr"], int(e.get("nudges") or 0), int(self.m.get("merge_nudges") or 0)
        if done >= most:
            raise Stop(i18n.t("merge.stuck", n=n, why=why, done=done, most=most))
        self.update(
            e["id"],
            "nudge",
            nudges=done + 1,
            nudge_due=True,
            say=i18n.t("merge.nudge", n=n, head=e["head"][:7], why=why, i=done + 1, most=most),
        )
        return "sync"

    def link(self, e):
        """An entry with neither a stack object nor a car (its PR was on neither when it was added): the ones of its
        branch, as `merge add` finds them (find_object), kept on the entry, so its stack done and its stage find them.
        → the entry.
        """
        if e.get("st") or e.get("car"):
            return e
        try:
            o, car = find_object(self.state, self.cfg, e["pr"], e["branch"])
        except MergeError as ex:
            self.say(e["id"], i18n.t("merge.link_failed", why=ex))
            return e
        if o is None and car is None:
            return e
        what = i18n.t("merge.and").join(
            x for x in (o["id"] if o else None, i18n.t("merge.car_ref", car=car) if car else None) if x
        )
        return self.update(
            e["id"],
            "linked",
            st=o["id"] if o else None,
            car=car,
            say=i18n.t("merge.linked", pr=e["pr"], branch=e["branch"], what=what),
        )

    def stack_done(self, e, sha):
        """`stack done --car merged` by itself, under the state's lock; a parked car is marked merged. An entry with
        neither: the ones of its branch first (link).
        """
        from .stack import Stack
        from .tracks import Tracks
        from .trains import freed_slot_lines

        e = self.link(e)
        reason = i18n.t("merge.done_reason", pr=e["pr"], sha=sha[:7], id=e["id"], word=clip(e.get("word"), 120))
        out = []
        with self.state_lock():
            stk = Stack(self.state, self.cfg)
            oid = e.get("st")
            if oid and stk._dep_open(oid):
                o = stk.get(oid)
                if o.get("lock"):
                    return [i18n.t("merge.done_locked", st=oid, lock=o["lock"]["id"])]
                by = "merge run ({})".format(e["id"])
                stk.done(oid, reason, outcome="merged", by=by)
                out.append(i18n.t("merge.stack_done", st=oid, reason=reason))
                out += Tracks(self.state, self.cfg).on_stack("done", oid, reason=reason, car_status="merged", by=by)
                if o["where"] == "slot":
                    out += freed_slot_lines(self.state, self.cfg)
            elif e.get("car"):
                tr = Tracks(self.state, self.cfg)
                _t, c = tr.car(e["car"])
                if c["status"] not in ("merged", "dropped"):
                    tr.car_set(e["car"], status="merged", note=reason, by="merge run ({})".format(e["id"]))
                    out.append(i18n.t("merge.car_merged", car=e["car"], reason=reason))
                    out += tr.stage_lines
            elif oid:
                out.append(i18n.t("merge.left_stack", st=oid))
            else:
                out.append(i18n.t("merge.no_stack_object"))
            self.state.commit("team: merge %s #%d: stack done" % (e["id"], e["pr"]))  # noqa: UP031
        return out

    # --- step 4: main's CI/CD, the deploy, the site ---
    def step_deploy(self, e):
        eid, n = e["id"], e["pr"]
        sha = e["merged"]["sha"]
        runs = self.wait_runs(
            eid,
            self.base,
            sha,
            float(self.m["deploy_timeout_min"]),
            i18n.t("merge.cicd_of", base=self.base, sha=sha[:7], n=n),
            deploy=True,
        )
        run = ([r for r in runs if r.get("event") == "push"] or runs)[0]
        jobs = self.jobs(run["databaseId"])
        if self.m.get("deploy_job"):
            dep = [j for j in jobs if j.get("name") == self.m["deploy_job"]]
            dep_c = (dep[0].get("conclusion") or dep[0].get("status")) if dep else "not in the run"
        else:  # no deploy job: main's run itself is the deploy
            dep_c = run.get("conclusion") or run.get("status")
        site = self.site()
        d = {"run": run["databaseId"], "conclusion": run.get("conclusion"), "deploy_job": dep_c, "site": site}
        self.update(
            eid,
            "deploy",
            deploy=d,
            say=i18n.t("merge.deploy_say", sha=sha[:7], result=run.get("conclusion"), n=n, deploy=dep_c, site=site),
        )
        if site not in [str(x) for x in self.m["site_ok"]]:
            raise Stop(i18n.t("merge.site_answers", n=n, site=site))
        return "smoke"

    def site(self):
        cmd = self.m.get("site_check")
        if not cmd:
            return "not checked"
        code, out, _err = self.sh.run(argv_of(cmd), timeout=60)
        return out.strip() or (f"exit {code}")

    def step_smoke(self, e):
        eid, n = e["id"], e["pr"]
        self.ff_clone(eid)
        dep = (e.get("deploy") or {}).get("deploy_job")
        cmd = self.m.get("smoke")
        if dep != "success" or not cmd:
            why = i18n.t("merge.smoke_no_deploy", deploy=dep) if dep != "success" else i18n.t("merge.smoke_off")
            self.update(
                eid, "smoke", smoke={"ok": None, "summary": why}, say=i18n.t("merge.smoke_skipped_say", n=n, why=why)
            )
            return "usage"
        code, out, _ = self.sh.run(
            argv_of(cmd), cwd=self.clone if os.path.isdir(self.clone) else None, timeout=int(self.m["smoke_timeout_s"])
        )
        ok, summary = smoke_verdict(self.cfg, code, out)
        self.update(
            eid, "smoke", smoke={"ok": ok, "summary": summary}, say=i18n.t("merge.smoke_say", n=n, summary=summary)
        )
        if not ok:
            raise Stop(i18n.t("merge.smoke_failed", n=n, summary=summary))
        return "usage"

    def ff_clone(self, eid):
        c = self.clone
        if not os.path.isdir(c):
            return
        self.git(c, "fetch", "-q", self.remote, timeout=300)
        cur = self.git(c, "symbolic-ref", "--short", "-q", "HEAD")[1].strip()
        dirty, causes = self.dirty(c, eid) if cur == self.base else ([], [])
        if cur != self.base or dirty:
            self.say(
                eid,
                i18n.t(
                    "merge.clone_not_ff",
                    clone=c,
                    how=i18n.t("merge.clone_dirty") if dirty else i18n.t("merge.clone_on", branch=cur or "?"),
                    causes="".join(" — " + x for x in causes),
                ),
            )
            return
        if self.git(c, "merge", "-q", "--ff-only", f"{self.remote}/{self.base}")[0] == 0:
            self.say(eid, i18n.t("merge.clone_ff", sha=(self.rev(c, "HEAD") or "?")[:7]))
        else:
            self.say(eid, i18n.t("merge.clone_no_ff", clone=c, ref=f"{self.remote}/{self.base}"))

    # --- step 6: the plugins' after_merge lines ---
    def step_usage(self, e):
        if not self.m.get("usage"):
            return
        u = {}
        try:
            got = hooks.call_all(self.cfg, "after_merge", self.cfg, e)
        except Exception as ex:  # the report must never stop the queue  # noqa: BLE001
            got = []
            u["error"] = f"{type(ex).__name__}: {clip(ex, 160)}"
        if not got and not u.get("error"):
            return
        u["lines"] = [str(g.get("line")) for g in got if isinstance(g, dict) and g.get("line")]
        u["plugins"] = [g for g in got if isinstance(g, dict)]
        u["ts"] = stamp(self.clock())
        self.update(
            e["id"],
            "usage",
            usage=u,
            say=i18n.t(
                "merge.after_merge",
                lines="; ".join(u["lines"]) or i18n.t("merge.nothing"),
                error=" ({})".format(u["error"]) if u.get("error") else "",
            ),
        )
        return

    # --- the dry run ---
    def plan(self):
        """`merge run --dry-run`: the plan, nothing pushed, merged or written. Each PR is tried on top of the ones
        before it in a throwaway worktree (main + the PRs ahead, as the real run would see it).
        """
        q = MergeQueue(self.state)
        items = q.entries(open_only=True)
        L = [i18n.t("merge.plan_title")]
        if not items:
            return [*L, i18n.t("merge.queue_empty")]
        L.append(i18n.t("merge.plan_runner", runner=runner_cell(self.state)))
        st = q.stopped()
        if st is not None:
            L.append(
                i18n.t("merge.plan_stopped", id=st["id"], pr=st["pr"], reason=(st.get("stop") or {}).get("reason"))
            )
        if not os.path.isdir(self.clone):
            return [*L, i18n.t("merge.plan_no_clone", clone=self.clone)]
        if self.git(self.clone, "fetch", "-q", self.remote, timeout=300)[0] != 0:
            L.append(i18n.t("merge.plan_fetch_failed"))
        main_ref = f"{self.remote}/{self.base}"
        sim_main = self.rev(self.clone, main_ref)
        tmp = tempfile.mkdtemp(prefix="merge-plan-")
        sim = os.path.join(tmp, "sim")
        ident = {
            "GIT_AUTHOR_NAME": "merge-plan",
            "GIT_AUTHOR_EMAIL": "merge-plan@localhost",
            "GIT_COMMITTER_NAME": "merge-plan",
            "GIT_COMMITTER_EMAIL": "merge-plan@localhost",
        }
        try:
            if self.git(self.clone, "worktree", "add", "-q", "--detach", sim, sim_main)[0] != 0:
                return [*L, i18n.t("merge.plan_no_scratch", dir=tmp)]
            label, ahead, bases = main_ref, [], [("main", sim_main)]
            if self.trials_on():
                L.append(i18n.t("merge.plan_trials", n=self.depth(), prefix=self.m.get("trial_prefix")))
            for i, e in enumerate(items, 1):
                L.append("")
                L += self.plan_one(i, e, sim, sim_main, label, ident, bases=bases, prev=ahead[-1] if ahead else None)
                if L[-1].startswith(SIMULATED):
                    sim_main = L[-1].split()[-1]
                    ahead.append("#%d" % e["pr"])  # noqa: UP031
                    label = "{} + {}".format(main_ref, " + ".join(ahead))
                    bases.append(("#%d" % e["pr"], sim_main))  # noqa: UP031
        finally:
            self.git(self.clone, "worktree", "remove", "--force", sim)  # (no `worktree prune`: others' entries stay)
            shutil.rmtree(tmp, ignore_errors=True)
        return L

    def plan_one(self, i, e, sim, sim_main, label, ident, bases=None, prev=None):
        from .stack import Stack
        from .tracks import Tracks

        n, br, wt = e["pr"], e["branch"], e["worktree"]
        L = [
            i18n.t(
                "merge.plan_entry",
                i=i,
                id=e["id"],
                pr=n,
                title=clip(e.get("title"), 70),
                branch=br,
                status=STATUS_LABELS[e["status"]],
                step=" ({})".format(STEP_LABELS.get(e.get("step"), e.get("step"))) if e.get("step") else "",
                word=clip(e.get("word"), 80),
            )
        ]
        try:
            pr = self.pr_view(n)
        except MergeError as ex:
            return [*L, f"  gh: {ex}"]
        L.append(
            i18n.t(
                "merge.plan_pr",
                state=pr["state"],
                draft=i18n.t("merge.plan_draft") if pr.get("isDraft") else "",
                head=(pr.get("headRefOid") or "?")[:7],
                base=pr.get("baseRefName"),
            )
        )
        stk, tr = Stack(self.state, self.cfg), Tracks(self.state, self.cfg)
        if e.get("st") and stk._dep_open(e["st"]):
            o = stk.get(e["st"])
            t, c = tr.car_by_stack(e["st"])
            L.append(
                i18n.t(
                    "merge.plan_stack",
                    st=e["st"],
                    where=WHERE_LABELS.get(o["where"], o["where"]),
                    car=i18n.t("merge.plan_stack_car", car="{}:{}".format(t["id"], c["n"])) if c else "",
                    lock=i18n.t("merge.plan_stack_lock", lock=o["lock"]["id"], condition=o["lock"]["condition"])
                    if o.get("lock")
                    else "",
                )
            )
        elif e.get("car"):
            L.append(i18n.t("merge.plan_stack_parked", car=e["car"]))
        else:
            L.append(i18n.t("merge.plan_stack_left", st=e["st"]) if e.get("st") else i18n.t("merge.plan_stack_none"))
        try:
            self.gates(e)
        except Stop as s:
            L.append(i18n.t("merge.plan_gate_stop", reason=s.reason))
        if e.get("merged"):
            return [*L, i18n.t("merge.plan_merged_already", sha=e["merged"]["sha"][:7])]
        if pr["state"] == "MERGED":
            return [*L, i18n.t("merge.plan_merged_github", sha=((pr.get("mergeCommit") or {}).get("oid") or "?")[:7])]
        head0 = self.rev(self.clone, f"{self.remote}/{br}") or pr.get("headRefOid")
        if self.bors():
            try:
                self.only_checked(e, head0)
            except Stop as s:
                L.append(i18n.t("merge.plan_gate_stop", reason=s.reason))
        ahead = False
        if not os.path.isdir(wt):
            L.append(i18n.t("merge.plan_wt_none", wt=wt))
        else:
            cur = self.git(wt, "symbolic-ref", "--short", "-q", "HEAD")[1].strip()
            said = []
            dirty, causes = self.dirty(wt, said=said)
            L += ["  " + x for x in said + causes]
            local, ob = self.rev(wt, "HEAD"), self.rev(wt, "%s/%s" % (self.remote, br))  # noqa: UP031
            if local == ob:
                rel = f"= {self.remote}/{br}"
            elif local and ob and self.is_ancestor(wt, local, ob):
                rel = i18n.t("merge.plan_behind", ref=f"{self.remote}/{br}")
            elif local and ob and self.is_ancestor(wt, ob, local):
                ahead, head0 = True, local
                rel = i18n.t(
                    "merge.plan_ahead",
                    head=local[:7],
                    ref=f"{self.remote}/{br}",
                    n=self.git(wt, "rev-list", "--count", f"{ob}..{local}")[1].strip(),
                )
            else:
                rel = i18n.t(
                    "merge.plan_diverged", ref=f"{self.remote}/{br}", head=(local or "?")[:7], sha=(ob or "?")[:7]
                )
            L.append(
                i18n.t(
                    "merge.plan_wt",
                    wt=wt,
                    on=cur or "?",
                    state=i18n.t("merge.plan_dirty") if dirty else i18n.t("merge.plan_clean"),
                    rel=rel,
                )
            )
        if not head0 or self.git(sim, "checkout", "-q", "--detach", head0)[0] != 0:
            return [*L, i18n.t("merge.plan_nothing_to_try", ref=f"{self.remote}/{br}")]
        trial = self.plan_trial(e, label, prev)
        try:
            res = self.merge_in(sim, sim_main, br, label, "plan", env=ident)
        except Stop as s:
            who = self.attribute(sim, s.files, bases or [("main", sim_main)], head0) if s.files else []
            conflicts = ", ".join(i18n.t("merge.conflict_with", other=c["with"], file=c["file"]) for c in who)
            return (
                L
                + [i18n.t("merge.plan_stop", reason=s.reason)]
                + (["  " + i18n.t("merge.conflict_n", n=n, conflicts=conflicts)] if who else [])
                + trial
                + [i18n.t("merge.plan_failure_stops")]
            )
        try:
            kind, text = classify(self.runs(br, head0), self.jobs, self.clock(), float(self.m["queued_max_min"]))[:2]
        except MergeError as ex:
            kind, text = "?", str(ex)
        ci = i18n.t(
            "merge.plan_ci",
            head=head0[:7],
            kind=i18n.t("merge.plan_ci_kind." + kind) if kind in CI_KINDS else kind,
            text="" if kind == "green" else f" ({text})",
        )
        if self.bors():
            L.append(i18n.t("merge.plan_probe", what=label, branch=br, name=self.trial_branch(n), note=res["note"]))
        elif res["push"]:
            L.append(
                i18n.t(
                    "merge.plan_sync",
                    what=label,
                    branch=br,
                    resolved=i18n.t("merge.plan_resolved", files=", ".join(res["resolved"])) if res["resolved"] else "",
                    auto=i18n.t("merge.plan_auto", how="; ".join(res["auto"])) if res["auto"] else "",
                    remote=self.remote,
                    ci=ci,
                )
            )
        elif ahead:
            L.append(i18n.t("merge.plan_sync_local", note=res["note"], remote=self.remote, branch=br))
        else:
            L.append(i18n.t("merge.plan_sync_none", note=res["note"], ci=ci))
        L += trial
        if self.bors():
            L.append(i18n.t("merge.plan_ff", n=n, base=self.base, remote=self.remote))
        else:
            L.append(i18n.t("merge.plan_merge", n=n))
        after = []
        st, car = e.get("st"), e.get("car")
        if not st and not car:  # the ones of its branch, as the merge's stack done finds them (link)
            with contextlib.suppress(MergeError):
                o, car = find_object(self.state, self.cfg, n, br)
                st = o["id"] if o else None
        if st and stk._dep_open(st):
            t, c = tr.car_by_stack(st)
            after.append(
                i18n.t(
                    "merge.plan_stack_done",
                    st=st,
                    car=i18n.t("merge.plan_car_merged", car="{}:{}".format(t["id"], c["n"])) if c else "",
                )
            )
        elif car:
            after.append(i18n.t("merge.plan_parked_merged", car=car))
        after.append(i18n.t("merge.plan_after_cicd", base=self.base))
        L.append(i18n.t("merge.plan_after", what="; ".join(after)))
        # the PR merged on top of the simulated main: what the next PR would see
        if (
            self.git(sim, "checkout", "-q", "--detach", sim_main)[0] != 0
            or self.git(sim, "merge", "-q", "--no-ff", res["head"], "-m", "simulated merge of #%d" % n, env=ident)[0]  # noqa: UP031
            != 0
        ):
            self.git(sim, "merge", "--abort")
            return [*L, i18n.t("merge.plan_sim_failed", n=n)]
        return [*L, SIMULATED + i18n.t("merge.plan_simulated", n=n, sha=self.rev(sim, "HEAD"))]

    def plan_trial(self, e, label, prev):
        """The dry run's line for e's trial: built while the PR ahead rides (the first one: its head, at its CI
        step); what the entry holds now.
        """
        if not self.trials_on():
            return []
        name = self.trial_branch(e["pr"])
        now = trial_brief(e["pr"], e["trial"]) if e.get("trial") else i18n.t("merge.plan_trial_none")
        if not prev:
            return [i18n.t("merge.plan_trial_own", name=name, now=now)]
        return [
            i18n.t(
                "merge.plan_trial",
                name=name,
                pr=e["pr"],
                label=label,
                prev=prev,
                remote=self.remote,
                turn=i18n.t("merge.plan_trial_turn", name=name),
                now=now,
            )
        ]


# --- commands --------------------------------------------------------------------------------------------


def find_object(state, cfg, n, br=None):
    """The stack object with PR n, or the parked car with it: → (object or None, car ref or None). No object has PR n
    (nobody set it on one): the object of the open car with PR n; else, with br (the PR's branch), the object whose
    branch, or whose car's, is br and that names no other PR (the car ↔ object link `agents start`, `stack add` and
    `stack set --branch` make); else the open car with PR n, or the one open car on br that rides no locomotive.
    """
    from .stack import Stack
    from .tracks import Tracks

    stk = Stack(state, cfg)
    objs = [o for o in stk.objects() if o.get("pr") == n]
    tr = Tracks(state, cfg)
    if len(objs) > 1:
        raise MergeError(i18n.t("merge.pr_of_many", n=n, objs=", ".join(o["id"] for o in objs)))

    def open_cars(match):
        return [(t, c) for t in tr.tracks() for c in t["cars"] if match(c) and c["status"] not in ("merged", "dropped")]

    by_pr = open_cars(lambda c: c.get("pr") == n)
    if not objs:
        objs = [o for _, c in by_pr if c.get("st") for o in stk.objects() if o["id"] == c["st"]][:1]
    if not objs and br:

        def of_branch(o):
            c = tr.car_by_stack(o["id"])[1] or {}
            return not o.get("pr") and c.get("pr") in (None, n) and br in (o.get("branch"), c.get("branch"))

        objs = [o for o in stk.objects() if of_branch(o)]
        if len(objs) > 1:
            raise MergeError(i18n.t("merge.branch_of_many", branch=br, objs=", ".join(o["id"] for o in objs), n=n))
    if objs:
        t, c = tr.car_by_stack(objs[0]["id"])
        return objs[0], ("{}:{}".format(t["id"], c["n"]) if c else None)
    cars = by_pr
    if not cars and br:
        cars = open_cars(lambda c: c.get("branch") == br and not c.get("pr") and not c.get("in"))
        cars = cars if len(cars) == 1 else []
    return None, ("{}:{}".format(cars[0][0]["id"], cars[0][1]["n"]) if cars else None)


def place(q, e, at):
    """Put entry e at place `at` (from 1) among the open entries, in memory: never ahead of one that rides or
    waits for GitHub (the runner holds it), ahead of a stopped one (a fix rides first; the stopped one waits for
    its `merge resume`). → its place among the open entries.
    """
    rest = [x for x in q.data["entries"] if x is not e]
    op = [x for x in rest if x["status"] in OPEN]
    held = 0
    while held < len(op) and op[held]["status"] in ("riding", "github"):
        held += 1
    pos = max(held, min(len(op), int(at) - 1))
    if pos >= len(op):
        q.data["entries"] = [*rest, e]
    else:
        i = rest.index(op[pos])
        q.data["entries"] = [*rest[:i], e, *rest[i:]]
    return [x for x in q.data["entries"] if x["status"] in OPEN].index(e) + 1


def move(state, cfg, ref, at):
    q = MergeQueue(state)
    e = q.get(ref)
    if e["status"] not in ("waiting", "stopped"):
        raise MergeError(i18n.t("merge.move_not_open", id=e["id"], pr=e["pr"], status=STATUS_LABELS[e["status"]]))
    if int(at) < 1:
        raise MergeError(i18n.t("merge.at_from_1"))
    was = [x["id"] for x in q.entries(open_only=True)].index(e["id"]) + 1
    n = place(q, e, at)
    log_line(e, i18n.t("merge.moved_log", was=was, now=n))
    q.save("move", e["id"], at=n, was=was)
    lines = [i18n.t("merge.moved", id=e["id"], pr=e["pr"], was=was, now=n)]
    if n > int(at):
        lines.append(i18n.t("merge.moved_note", n=n))
    return e, lines


def fallback_notes(e):
    """An entry no longer watched while a runner fallback of its (FALLBACKS) is not set back: what to do by hand."""
    lines = []
    for key in FALLBACKS:
        fb = e.get(key + "_runner") or {}
        if fb and not fb.get("back"):
            lines.append(
                i18n.t(
                    "merge.fb_note",
                    var=fb.get("var"),
                    to=labels_json(fb.get("to") or []),
                    what=i18n.t("merge.fb_what." + key),
                    run=fb.get("run"),
                    cmd=back_command(fb),
                )
            )
    return lines


def handoff(state, cfg, ref, reason):
    if not (reason or "").strip():
        raise MergeError(i18n.t("merge.reason_needed", cmd="handoff"))
    q = MergeQueue(state)
    e = q.get(ref)
    if not e.get("merged"):
        raise MergeError(i18n.t("merge.handoff_not_merged", id=e["id"], pr=e["pr"]))
    if e["status"] not in OPEN:
        raise MergeError(i18n.t("merge.handoff_not_open", id=e["id"], pr=e["pr"], status=STATUS_LABELS[e["status"]]))
    lines = []
    if e["status"] in ("riding", "github") and Rider(state, cfg).lock_held():
        lines.append(i18n.t("merge.handoff_riding"))
    lines += fallback_notes(e)
    e.update(
        status="merged",
        step=None,
        stop=None,
        github=None,
        handoff={"ts": stamp(), "reason": reason.strip(), "step": (e.get("stop") or {}).get("step") or e.get("step")},
    )
    log_line(e, i18n.t("merge.handoff_log", reason=reason))
    q.save("handoff", e["id"], reason=reason)
    from .modules.railway.cars.labels import stage_name

    return (
        e,
        [
            i18n.t(
                "merge.handoff_done",
                id=e["id"],
                pr=e["pr"],
                sha=e["merged"]["sha"][:7],
                stage=stage_name("rolling"),
                reason=reason,
            ),
            *lines,
        ],
    )


def check(state, cfg, pr_n, word, sh=None, force=False, why=None):
    from .tracks import Tracks

    if word is None or not str(word).strip():
        raise MergeError(i18n.t("merge.no_word"))
    n = int(pr_n)
    q = MergeQueue(state)
    live = [e for e in q.entries(open_only=True) if e["pr"] == n]
    if live:
        raise MergeError(i18n.t("merge.queued_already", n=n, id=live[0]["id"], status=STATUS_LABELS[live[0]["status"]]))
    r = Rider(state, cfg, sh=sh)
    pr = r.pr_view(n)
    if pr["state"] != "OPEN":
        raise MergeError(i18n.t("merge.pr_state", n=n, state=pr["state"]))
    if pr.get("isDraft"):
        raise MergeError(i18n.t("merge.pr_draft", n=n))
    if pr.get("baseRefName") != r.base:
        raise MergeError(i18n.t("merge.pr_base", n=n, base=pr.get("baseRefName"), want=r.base))
    br = pr["headRefName"]
    o, car = find_object(state, cfg, n, br)
    lines = []
    if o is not None:
        if o.get("branch") and o["branch"] != br:
            raise MergeError(i18n.t("merge.obj_branch", st=o["id"], branch=o["branch"], n=n, pr_branch=br))
        if o.get("lock"):
            raise MergeError(i18n.t("merge.locked", st=o["id"], lock=o["lock"]["id"], condition=o["lock"]["condition"]))
    tr = Tracks(state, cfg)
    t, c = tr.car(car) if car else (None, None)
    if c is not None:
        b = tr.coupling_blockers(t, c)  # a locomotive's: the cars it pulls merge with it
        if b:
            raise MergeError(i18n.t("merge.waits_for", ref=car, cars=", ".join(b)))
    from . import gates, headscan, marks

    reading, forced, unmet = None, None, {"DoD": []}
    ref = car or (o["id"] if o is not None else None)
    if marks.wanted(cfg):
        body = r.gh_json("pr", "view", str(n), "-R", r.repo, "--json", "body") or {}
        reading = marks.Reading(
            state,
            cfg,
            ref,
            pr=n,
            body=str(body.get("body") or ""),
            head=pr.get("headRefOid"),  # a check filed on the car is stale against it or not (checks.py)
            repo=r.repo,
        )
        lines += reading.lines()
        if reading.verdict["unmet"]:
            unmet["DoD"].append(i18n.t("merge.dod_principles", unmet="; ".join(reading.verdict["unmet"])))
    # the depot's own scan of the PR's head, fresh against it (headscan.py); kept when the gate refuses
    scan = (
        headscan.gate(
            state,
            cfg,
            ref,
            n,
            "merge add",
            repo=r.repo,
            head=pr.get("headRefOid"),
            now=((reading.side or {}) if reading else {}).get("now"),
        )
        if ref
        else None
    )
    if scan is not None:
        lines += scan["lines"]
        if scan["wrote"]:
            state.commit("team: scan {} (merge add): {}".format(ref, scan["side"]["filed"]["verdict"]))
        if not scan["verdict"]["passed"]:
            unmet["DoD"].append(i18n.t("merge.dod_scan", why=scan["verdict"]["why"]))
    if reading is not None or scan is not None:
        from .modules.railway.cars.labels import stage_name

        try:
            forced = gates.check(
                unmet,
                force,
                why,
                "PR #%d" % n,  # noqa: UP031
                stage_name("queued"),
                i18n.command("merge add %d --word «…»" % n),  # noqa: UP031
                error=MergeError,
            )
        except MergeError as e:  # what the PR's section gave, under the refusal
            raise MergeError("\n".join([str(e), *lines]))  # noqa: B904
    return types.SimpleNamespace(
        n=n, q=q, pr=pr, br=br, o=o, car=car, tr=tr, c=c, reading=reading, forced=forced, lines=lines
    )


def add(state, cfg, pr_n, word, sh=None, at=None, force=False, why=None):
    """The owner's word puts a PR into the queue (at: its place among the open entries, from 1; default the
    end), once `check` passed it: the DoD's principles read into its car's marks, `force` with `why` recorded on the
    entry and its stage rows. → (entry, lines).
    """
    from . import gates, marks
    from .stack import Stack

    if at is not None and int(at) < 1:
        raise MergeError(i18n.t("merge.at_from_1"))
    k = check(state, cfg, pr_n, word, sh=sh, force=force, why=why)
    n, q, pr, br, o, car, tr, c = k.n, k.q, k.pr, k.br, k.o, k.car, k.tr, k.c
    reading, forced, lines = k.reading, k.forced, k.lines
    wt = os.path.join(expand(cfg["merge"]["worktrees"]), br)
    eid = q.new_id()
    e = {
        "id": eid,
        "pr": n,
        "title": pr.get("title"),
        "branch": br,
        "worktree": wt,
        "url": pr.get("url"),
        "st": o["id"] if o else None,
        "car": car,
        "word": str(word),
        "added": stamp(),
        "status": "waiting",
        "step": None,
        "head": None,
        "checked_head": pr.get("headRefOid"),  # the head the gates above read: in bors mode the only one that rides
        "pushed": None,
        "github": None,
        "stop": None,
        "merged": None,
        "deploy": None,
        "smoke": None,
        "usage": None,
        "prev_status": o.get("status") if o else None,
        "log": [],
    }
    if reading is not None:
        e["principles"] = marks.compact(reading.verdict)
    if forced:
        e["forced"] = {"why": why, "gates": forced}
    log_line(e, i18n.t("merge.added_log", word=word))
    e["prev_stage"] = Stack(state, cfg).stage_of(o) if o is not None else tr.stage_of(c) if c is not None else None
    q.data["entries"].append(e)
    where = place(q, e, at) if at is not None else len(q.entries(open_only=True))
    q.save(
        "add",
        eid,
        pr=n,
        word=str(word),
        branch=br,
        st=e["st"],
        car=car,
        at=where if at is not None else None,
        forced=True if forced else None,
        why=why if forced else None,
        gates=forced,
    )
    lines.append(i18n.t("merge.added", id=eid, n=n, branch=br, place=where, word=word))
    if cfg["merge"].get("mode") == "bors":
        lines.append(i18n.t("merge.holds_head", head=(e["checked_head"] or "?")[:7]))
    if forced:
        lines.append(i18n.t("merge.forced", id=eid, why=why, gates=gates.gates_text(forced)))
    lines += on_the_tracks(
        state,
        cfg,
        e,
        "queued",
        i18n.t("merge.why_queued", word=word, id=eid, force=f"; --force: {why}" if forced else ""),
        "merge add",
        forced=bool(forced),
    )
    if o is not None:
        status = i18n.t("merge.st_status", id=eid)
        Stack(state, cfg).set(o["id"], status=status)
        lines.append("{} → {}{}".format(o["id"], status, i18n.t("merge.status_car", car=car) if car else ""))
        if o["where"] == "slot":
            lines.append(i18n.t("merge.on_a_line", st=o["id"], wt=wt))
    elif car:
        lines.append(i18n.t("merge.parked_marked", car=car))
    else:
        lines.append(i18n.t("merge.no_object_pr", n=n))
    if reading is not None:
        reading.save("merge add")  # read fresh from the disk: after the stage rows and the object's status wrote
    if not os.path.isdir(wt):
        lines.append(i18n.t("merge.no_worktree_yet", wt=wt))
    lines.append(i18n.t("merge.ride_hint"))
    return e, lines


def on_the_tracks(state, cfg, e, stage, why, by, forced=False):

    from .stack import Stack
    from .tracks import Tracks

    out = []
    stk = Stack(state, cfg)
    if e.get("st") and stk._dep_open(e["st"]):
        stk.set_stage(e["st"], stage, by, why, forced=forced)
        out += stk.notes
    tr = Tracks(state, cfg)
    t, c = tr.car_by_stack(e["st"]) if e.get("st") else (None, None)
    ref = "{}:{}".format(t["id"], c["n"]) if c is not None else e.get("car")
    if ref:
        row = tr.car_stage(ref, stage, by, why, forced=forced)
        line = car_views.off_route_note(ref, row)
        if line:
            out.append(line)
        out += tr.pop_follow_lines()  # a locomotive's cars follow it
    return out


def restore_status(state, cfg, e):
    from .stack import Stack

    stk = Stack(state, cfg)
    if e.get("st") and stk._dep_open(e["st"]):
        o = stk.get(e["st"])
        if i18n.matches(o.get("status"), "merge.st_status"):  # the status `add` gave it, in any language
            stk.set(e["st"], status=e.get("prev_status") or "PR #%d" % e["pr"])  # noqa: UP031
            return [i18n.t("merge.status_back", st=e["st"], status=e.get("prev_status") or "PR #%d" % e["pr"])]  # noqa: UP031
    return []


def resume(state, cfg, ref=None, reason=None):
    q = MergeQueue(state)
    e = q.get(ref) if ref else q.stopped()
    if e is None:
        raise MergeError(i18n.t("merge.not_stopped"))
    if e["status"] != "stopped":
        raise MergeError(i18n.t("merge.entry_not_stopped", id=e["id"], pr=e["pr"], status=STATUS_LABELS[e["status"]]))
    stop = e.get("stop") or {}
    step = "deploy" if e.get("merged") else None
    e.update(status="waiting", stop=None, step=step, step_since=None, nudges=None, nudge_due=None)
    log_line(
        e,
        i18n.t(
            "merge.resumed_log", reason=": " + reason if reason else "", step=stop.get("step"), why=stop.get("reason")
        ),
    )
    q.save("resume", e["id"], reason=reason, step=step)
    return (
        e,
        [
            i18n.t(
                "merge.resumed",
                id=e["id"],
                pr=e["pr"],
                where=i18n.t("merge.from_deploy", sha=e["merged"]["sha"][:7]) if step else i18n.t("merge.from_start"),
            )
        ],
    )


def drop(state, cfg, ref, reason):
    if not (reason or "").strip():
        raise MergeError(i18n.t("merge.reason_needed", cmd="drop"))
    q = MergeQueue(state)
    e = q.get(ref)
    if e["status"] not in OPEN:
        raise MergeError(i18n.t("merge.drop_not_open", id=e["id"], pr=e["pr"], status=STATUS_LABELS[e["status"]]))
    lines = []
    if e.get("merged"):
        lines.append(i18n.t("merge.drop_merged", pr=e["pr"], sha=e["merged"]["sha"][:7]))
    elif e["status"] in ("riding", "github") and Rider(state, cfg).lock_held():
        lines.append(i18n.t("merge.drop_riding"))
    lines += fallback_notes(e)
    e.update(status="dropped", dropped={"ts": stamp(), "reason": reason.strip()})
    log_line(e, i18n.t("merge.dropped_log", reason=reason))
    q.save("drop", e["id"], reason=reason)
    if not e.get("merged"):
        lines += restore_status(state, cfg, e)
        lines += on_the_tracks(
            state, cfg, e, back_stage(state, cfg, e), i18n.t("merge.why_dropped", reason=reason.strip()), "merge drop"
        )
    return e, [i18n.t("merge.dropped", id=e["id"], pr=e["pr"], reason=reason), *lines]


def rerun(state, cfg, ref, sh=None):
    q = MergeQueue(state)
    e = q.get(ref)
    g = e.get("github") or {}
    if e["status"] != "github" or not g.get("run"):
        raise MergeError(i18n.t("merge.rerun_nothing", id=e["id"], pr=e["pr"], status=STATUS_LABELS[e["status"]]))
    r = Rider(state, cfg, sh=sh)
    code, out, err = r.gh("run", "rerun", str(g["run"]), "--failed", "-R", r.repo)
    if code != 0:
        raise MergeError(i18n.t("merge.rerun_failed", run=g["run"], why=clip(err or out, 200)))
    g = dict(g, reruns=int(g.get("reruns", 0)) + 1, last_rerun=stamp())
    e["github"] = g
    log_line(e, i18n.t("merge.rerun_log", run=g["run"]))
    q.save("rerun", e["id"], run=g["run"])
    return e, [
        i18n.t(
            "merge.rerun_done",
            run=g["run"],
            id=e["id"],
            pr=e["pr"],
            n=g["reruns"],
            idle="" if r.lock_held() else i18n.t("merge.runner_not_running"),
        )
    ]


def back_stage(state, cfg, e):
    from .stack import Stack

    if e.get("prev_stage") and e["prev_stage"] != "queued":
        return e["prev_stage"]
    stk = Stack(state, cfg)
    if e.get("st") and stk._dep_open(e["st"]) and stk.get(e["st"])["where"] == "post":
        return "acceptance"
    return "build"


def run_dir(state):
    """.merge/: the runner's lock and log; its own .gitignore says *."""
    d = state.path(RUN_DIR)
    os.makedirs(d, exist_ok=True)
    gi = os.path.join(d, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w") as f:
            f.write("*\n")
    return d


def lock_held(state):
    p = state.path(RUN_DIR, RUN_LOCK)
    if not os.path.exists(p):
        return None
    fd = os.open(p, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return None
    except OSError:
        return (os.pread(fd, 32, 0) or b"?").decode(errors="replace").strip() or "?"
    finally:
        os.close(fd)


def lock_pid(state):
    """The pid the last runner wrote into its lock (it may be gone): only read, never locked — a probe's flock in
    the very moment a runner starts would refuse that runner.
    """
    try:
        with open(state.path(RUN_DIR, RUN_LOCK)) as f:
            return f.read(32).strip() or None
    except OSError:
        return None


def after_fix(cfg, e, key):
    """What to do about the stopped entry e. In bors mode, before main has the PR: a fix pushed to the branch is a new
    head, which a resume does not carry (Rider.only_checked). key: the line for every other stop.
    """
    if cfg["merge"].get("mode") == "bors" and not (e.get("merged") or e.get("ff_sha")):
        return i18n.t("merge.after_fix_anew", id=e["id"], pr=e["pr"])
    return i18n.t(key, pr=e["pr"])


def runner_status(state, q=None):
    q = q or MergeQueue(state)
    return {"pid": lock_held(state), "open": len(q.entries(open_only=True)), "stopped": q.stopped()}


def idle_how(st):
    """(why, what starts it again) when no runner rides the queue: why is None but for a stopped queue."""
    if st is not None:
        return i18n.t("merge.stopped_at", pr=st["pr"]), i18n.t("merge.resume_or_drop", pr=st["pr"])
    return None, i18n.t("merge.ensure_cmd")


def runner_cell(state, s=None):
    s = s or runner_status(state)
    if s["pid"]:
        return i18n.t("merge.runner_working", pid=s["pid"])
    if not s["open"]:
        return i18n.t("merge.runner_idle_empty")
    why, how = idle_how(s["stopped"])
    return i18n.t("merge.runner_idle", n=s["open"], why=" " + why if why else "", how=how)


def spawn_runner(argv, log, cwd):
    """The runner, detached: its own session, no tty, its output appended to the log."""
    with open(log, "a") as out:
        return subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=out, stderr=out, cwd=cwd, start_new_session=True, close_fds=True
        )


SPAWN = spawn_runner  # the tests swap it for a stand-in that takes the lock like a runner


def log_tail(path, n=6):
    try:
        with open(path, errors="replace") as f:
            return [ln.rstrip("\n") for ln in f.readlines()[-n:]]
    except OSError:
        return []


def ensure(state, cfg, sets=None, wait_s=None):
    s = runner_status(state)
    if s["pid"]:
        return 0, [i18n.t("merge.ensure_riding", pid=s["pid"])]
    if not s["open"]:
        return 0, [i18n.t("merge.ensure_empty")]
    st = s["stopped"]
    if st is not None:
        return 1, [
            i18n.t(
                "merge.ensure_stopped", id=st["id"], pr=st["pr"], reason=clip((st.get("stop") or {}).get("reason"), 200)
            ),
            after_fix(cfg, st, "merge.ensure_after_fix"),
        ]
    was = lock_pid(state)
    lines = [i18n.t("merge.ensure_start", was=i18n.t("merge.ensure_stale_lock", pid=was) if was else "", n=s["open"])]
    log = os.path.join(run_dir(state), RUN_LOG)
    if os.path.exists(log) and os.path.getsize(log) > RUN_LOG_MAX:
        os.replace(log, log + ".1")
    team = os.path.join(os.path.dirname(os.path.abspath(__file__)), "__main__.py")
    argv = [sys.executable, team, "--state", state.root]
    for x in sets or []:
        argv += ["--set", x]
    argv += ["merge", "run"]
    with open(log, "a") as f:
        f.write("== %s merge run --ensure: start, %d in the queue\n" % (stamp(), s["open"]))  # noqa: UP031
    clone = expand((cfg.get("merge") or {}).get("clone") or "")
    p = SPAWN(argv, log, clone if clone and os.path.isdir(clone) else state.root)
    end = time.monotonic() + (ENSURE_WAIT_S if wait_s is None else wait_s)
    while True:
        # the runner writes its pid only once it holds the lock; then the probe cannot refuse it
        if lock_pid(state) == str(p.pid) and lock_held(state) == str(p.pid):
            return 0, [*lines, i18n.t("merge.ensure_started", pid=p.pid, log=log)]
        code = p.poll()
        if code is not None:  # killed by a signal (a negative code): a failure all the same
            return code if code >= 0 else 1, lines + [i18n.t("merge.ensure_exited", pid=p.pid, code=code, log=log)] + [
                "  " + ln for ln in log_tail(log)
            ]
        if time.monotonic() >= end:
            return 0, [*lines, i18n.t("merge.ensure_no_lock", pid=p.pid, log=log)]
        time.sleep(0.1)


def prune_worktrees(state, cfg, dry_run=False, sh=None):
    return Rider(state, cfg, sh=sh).prune_worktrees(dry_run=dry_run)


# --- the tables and the report ----------------------------------------------------------------------------


def state_cell(e, now=None):
    s = e["status"]
    if s == "waiting":
        return (
            STATUS_LABELS["waiting"]
            + (i18n.t("merge.cell_from_step", step=STEP_LABELS.get(e["step"], e["step"])) if e.get("step") else "")
            + (" · {}".format(trial_cell(e["trial"])) if e.get("trial") else "")
        )
    if s == "riding":
        out = i18n.t(
            "merge.cell_riding",
            step=STEP_LABELS.get(e.get("step"), e.get("step")),
            since=hhmm(e.get("step_since"))[11:],
            age=age(e.get("step_since"), now),
        )
        if e.get("merged"):
            out += i18n.t("merge.cell_merged_sha", sha=e["merged"]["sha"][:7])
        elif e.get("head"):
            out += i18n.t("merge.cell_head", sha=e["head"][:7])
            if (e.get("trial") or {}).get("riding"):
                out += " · %s" % trial_cell(e["trial"])  # noqa: UP031
        return out
    if s == "github":
        g = e.get("github") or {}
        return i18n.t(
            "merge.cell_github",
            step=STEP_LABELS.get(e.get("step"), e.get("step")),
            reason=clip(g.get("reason"), 120),
            since=hhmm(g.get("since"))[11:],
            age=age(g.get("since"), now),
            reruns=int(g.get("reruns") or 0),
            status="; githubstatus: {}".format(g["githubstatus"]) if g.get("githubstatus") else "",
        )
    if s == "stopped":
        st = e.get("stop") or {}
        return i18n.t(
            "merge.cell_stopped",
            step=STEP_LABELS.get(st.get("step"), st.get("step")),
            at=hhmm(st.get("ts")),
            reason=clip(st.get("reason"), 200),
            pr=e["pr"],
        )
    if s == "merged":
        h = e.get("handoff")
        tail = (
            i18n.t(
                "merge.cell_handoff",
                reason=clip(h.get("reason"), 120),
                arrived=i18n.t("merge.cell_handoff_arrived", pr=h["arrived"]["pr"]) if h.get("arrived") else "",
            )
            if h
            else ""
        )
        return i18n.t(
            "merge.cell_merged",
            sha=((e.get("merged") or {}).get("sha") or "?")[:7],
            at=hhmm((e.get("merged") or {}).get("ts")),
            outcome="; " + outcome_text(e) if outcome_text(e) else "",
            handoff=tail,
            wt="; " + wt_text(e.get("wt")) if e.get("wt") else "",
        )
    return i18n.t("merge.cell_dropped", reason=clip((e.get("dropped") or {}).get("reason"), 120))


def smoke_word(ok):
    """The smoke check's verdict in a word: True ok, None skipped, anything else not ok."""
    return SMOKE_LABELS["ok" if ok else "skipped" if ok is None else "bad"]


def outcome_text(e):
    parts = []
    d = e.get("deploy")
    if d:
        parts.append(i18n.t("merge.outcome_deploy", job=d.get("deploy_job"), site=d.get("site")))
    ls = e.get("smoke")
    if ls:
        parts.append(
            "smoke {}".format(smoke_word(ls.get("ok")))
            + (" ({})".format(ls.get("summary")) if ls.get("ok") is not True else "")
        )
    return ", ".join(parts)


def _object_cell(e):
    return "{}{}".format(e.get("st") or "—", " ({})".format(e["car"]) if e.get("car") else "")


def md(state, cfg, all_=False, now=None, heading=True):
    from .stack import _cell

    q = MergeQueue(state)
    items = q.entries() if all_ else q.entries(open_only=True)
    L = [i18n.t("merge.md_heading"), ""] if heading else []
    from .modules.railway.cars.labels import stage_name
    from .modules.railway.cars.queries import entry_stage

    L.append(i18n.t("merge.md_header"))
    L.append("|---|---|---|---|---|---|---|---|")
    for i, e in enumerate(items, 1):
        L.append(
            "| %d | %s | %s | %s | %s | %s | %s | %s |"  # noqa: UP031
            % (
                i,
                _cell("#%d %s" % (e["pr"], clip(e.get("title"), 60))),  # noqa: UP031
                _cell(e["branch"]),
                _cell(_object_cell(e)),
                _cell(state_cell(e, now)),
                _cell("«{}»".format(clip(e.get("word"), 80))),
                hhmm(e.get("added")),
                stage_name(entry_stage(e)),
            )
        )
    if not items:
        L.append(i18n.t("merge.md_empty"))
    L.append("")
    r = runner_status(state, q)
    if r["pid"] or not r["open"]:
        L.append(i18n.t("merge.md_runner", runner=runner_cell(state, r), means=means(cap=True)))
    else:
        why, how = idle_how(r["stopped"])
        L.append(i18n.t("merge.md_idle", n=r["open"], why=": " + why if why else "", how=how, means=means(cap=True)))
    tried = [e for e in items if e["status"] == "waiting" and e.get("trial")]
    if tried:
        m = cfg.get("merge") or {}
        L.append(
            i18n.t(
                "merge.md_trials",
                prefix=m.get("trial_prefix") or "mq/",
                depth=m.get("presync_depth"),
                trials="; ".join(trial_brief(e["pr"], e["trial"]) for e in tried),
            )
        )
    last = last_merged(q)
    if last:
        L.append(i18n.t("merge.md_last", last=merged_brief(last)))
    return "\n".join(L) + "\n"


def merges(q):
    """The one rule for what the views call the merges: `merge report`, `merge report --json` (the web view's merge
    tab) and the last merge of `merge`, `merge --json` and `queues`. The entries the queue merged, in its order, the
    newest last; one dropped after its merge is not among them (the drop stops watching it), one that waits again for
    its deploy after `merge resume` is.
    """
    return [e for e in q.entries() if e.get("merged") and e["status"] != "dropped"]


def last_merged(q):
    done = [(e["merged"].get("ts") or "", i, e) for i, e in enumerate(merges(q))]
    return max(done, key=lambda x: x[:2])[2] if done else None


def merged_brief(e):
    m = e.get("merged") or {}
    tail = outcome_text(e) if e["status"] == "merged" else i18n.t("merge.now", state=STATUS_LABELS[e["status"]])
    tail = "; ".join(x for x in (tail, wt_text(e.get("wt"))) if x)
    return "#%d %s (%s)%s" % (e["pr"], (m.get("sha") or "?")[:7], hhmm(m.get("ts")), "; " + tail if tail else "")  # noqa: UP031


def stack_part(state, cfg, now=None, places=None):
    from . import priority as pri
    from .stack import Stack, _cell, lock_cell, place_cell

    q = MergeQueue(state)
    items = q.entries(open_only=True)
    stk = Stack(state, cfg)
    from .modules.railway.cars.labels import stage_name
    from .modules.railway.cars.queries import entry_stage

    blank = " | |" if places is not None else ""
    L = [i18n.t("merge.stack_heading", n=len(items)) + blank]
    if not items:
        L.append(i18n.t("merge.stack_empty") + blank)
    for i, e in enumerate(items, 1):
        o = stk.get(e["st"]) if e.get("st") and stk._dep_open(e["st"]) else None
        what = "{} {}".format(e["st"], o["title"]) if o else "PR #%d %s" % (e["pr"], e.get("title") or "")  # noqa: UP031
        pl = (places or {}).get(e.get("st")) or {}
        cells = (
            " {} | {} |".format(_cell(place_cell(pl, "train")), _cell(place_cell(pl, "track")))
            if places is not None
            else ""
        )
        L.append(
            "| %s | %s | %s | %s | %s / PR #%d | %s | — | — | — | %s | %s |%s"  # noqa: UP031
            % (
                i18n.t("merge.stack_row", n=i),
                i18n.t("merge.stack_kind"),
                _cell(clip(what, 160)),
                pri.cell(o) if o else "—",
                _cell(e["branch"]),
                e["pr"],
                _cell(state_cell(e, now)),
                _cell(lock_cell(o.get("lock")) if o else "—"),
                stage_name(entry_stage(e)),
                cells,
            )
        )
    return L


def legend(state):
    q = MergeQueue(state)
    last = last_merged(q)
    return i18n.t(
        "merge.legend",
        means=means(),
        runner=runner_cell(state),
        last=i18n.t("merge.legend_last", last=merged_brief(last)) if last else "",
    )


def to_json(state, all_=False):
    from .modules.railway.cars.queries import entry_stage

    q = MergeQueue(state)
    r = runner_status(state, q)
    last = last_merged(q)
    return {
        "entries": [
            dict(e, stage=entry_stage(e), status_ru=STATUS_LABELS.get(e["status"], e["status"]))
            for e in q.entries(open_only=not all_)
        ],
        "runner_pid": r["pid"],
        "runner_idle": None
        if r["pid"] or not r["open"]
        else {"open": r["open"], "stopped": r["stopped"]["pr"] if r["stopped"] else None},
        "last_merged": {
            "id": last["id"],
            "pr": last["pr"],
            "sha": (last.get("merged") or {}).get("sha"),
            "ts": (last.get("merged") or {}).get("ts"),
            "branch": last.get("branch"),
            "wt": last.get("wt"),
        }
        if last
        else None,
    }


def report_json(state, last=1):
    """`merge report --json` and the web view's merge tab: the entries of the last `last` merges (`merges`, the ones
    `merge report` shows) as the queue keeps them, with their deploy, smoke and the plugins' after_merge lines.
    """
    return merges(MergeQueue(state))[-max(1, int(last)) :]


def counts(state):
    q = MergeQueue(state)
    c: dict[str, int] = {}
    for e in q.entries(open_only=True):
        c[e["status"]] = c.get(e["status"], 0) + 1
    return c, q


def overview_row(state):
    """`queues --md`'s row."""
    c, q = counts(state)
    count = ", ".join("%s %d" % (STATUS_LABELS[k], c[k]) for k in SHOWN if k in c) or "0"  # noqa: UP031
    head = ["#%d %s" % (e["pr"], state_cell(e).split(" — ")[0]) for e in q.entries(open_only=True)[:3]]  # noqa: UP031
    if not head:
        last = last_merged(q)
        head = (
            [i18n.t("merge.overview_last", pr=last["pr"], sha=((last.get("merged") or {}).get("sha") or "?")[:7])]
            if last
            else []
        )
    return (i18n.t("merge.overview_title"), count, head, "merge", None, sum(c.values()))


def report_entry(e):
    """The owner's lines for one merged PR."""
    m = e.get("merged") or {}
    L = [
        i18n.t(
            "merge.report_entry",
            pr=e["pr"],
            title=clip(e.get("title"), 80),
            sha=(m.get("sha") or "?")[:7],
            at=hhmm(m.get("ts")),
            word=clip(e.get("word"), 80),
        )
    ]
    d = e.get("deploy") or {}
    if d:
        L.append(
            i18n.t("merge.report_deploy", conclusion=d.get("conclusion"), job=d.get("deploy_job"), site=d.get("site"))
        )
    ls = e.get("smoke") or {}
    if ls:
        L.append(
            "  smoke: %s"
            % (
                SMOKE_LABELS[{True: "ok", False: "bad", None: "skipped"}[ls.get("ok")]]
                + " — "
                + (ls.get("summary") or "")
            )
        )
    so = [x for x in e.get("log") or [] if is_stack_line(x)]
    if so:
        L.append(i18n.t("merge.report_stack", line=so[-1].split(" ", 1)[1]))
    w = e.get("wt")
    if w:
        L.append(
            i18n.t("merge.report_wt_removed", size=size_text(w.get("freed")))
            if w.get("removed")
            else i18n.t("merge.report_wt_kept", reason=clip(w.get("reason"), 200))
        )
    for key in FALLBACKS:  # CI's first, then the deploy's: as they happen
        if e.get(key + "_runner"):
            L.append("  " + runner_line(e[key + "_runner"], key))
    u = e.get("usage") or {}
    for line in u.get("lines") or []:  # the plugins' after_merge lines
        L.append(i18n.t("merge.report_after", line=line))
    if u.get("error"):
        L.append(i18n.t("merge.report_after_error", error=u["error"]))
    return L


def report(state, cfg, last=1, now=None):
    q = MergeQueue(state)
    done = merges(q)
    L = [i18n.t("merge.report_heading", at=stamp()[:16].replace("T", " ")), ""]
    for e in done[-max(1, int(last)) :]:
        L += report_entry(e)
        if e["status"] != "merged":
            L.append("  " + i18n.t("merge.now", state=state_cell(e, now)))
    if not done:
        L.append(i18n.t("merge.report_none"))
    c, _ = counts(state)
    L.append("")
    L.append(
        i18n.t(
            "merge.report_queue",
            counts=", ".join("%s %d" % (STATUS_LABELS[k], c[k]) for k in SHOWN if k in c)  # noqa: UP031
            or i18n.t("merge.report_queue_empty"),
            runner=runner_cell(state),
        )
    )
    for e in q.entries(open_only=True):
        if e["status"] in ("stopped", "github"):
            L.append("- #%d %s" % (e["pr"], state_cell(e, now)))  # noqa: UP031
    return "\n".join(L) + "\n"
