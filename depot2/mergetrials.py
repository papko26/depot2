"""The merge queue's trials: while one PR rides (its CI, its merge, the deploy), the next ones are tried on top of it.

The trial of the PR after the one riding is `<merge.trial_prefix><PR>` = that PR's head with the riding one's head
merged in, by the same merge as every sync, in a throwaway worktree; pushed after the scan of what that push carries,
so CI runs on it early. The next trial is on top of that one, merge.presync_depth deep. A PR's own branch never gets
another PR's commits before that PR is merged.

The one riding has a trial too (own_trial): one rule, a PR merges only when the full run of its tree is green. At its
CI step, once its own CI is green, its head (synced with main) is its tree; the trial built while the one ahead rode
is that run when it has the same tree (no second run), else the head is pushed to `<merge.trial_prefix><PR>` as it is
(after its own CI: a CI that marks the trees it tested in full then reuses that run). A red run of that tree
stops the queue as a red CI on the head does; a trial of another tree does not count. merge.presync_depth 0 turns the
trials off, the riding one's too: its own CI is then the gate.

At a PR's own sync, the push of a head with its trial's tree waits while that trial's run still goes (wait_trial_run):
two runs of one tree at once would race for its tree mark. A head with no trial of its tree gets one with its push
(trial_with_push): the head goes to `<merge.trial_prefix><PR>` first, and the branch's push waits until that run
tests (merge.trial_lead_s at most), so a CI that waits for a full run testing the same tree takes that run's mark
rather than testing the tree twice; the CI step then finds that trial and pushes nothing again.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from typing import TYPE_CHECKING

from . import i18n
from .i18n import t

if TYPE_CHECKING:
    from collections.abc import Callable

    from .store import State

TRIAL_OK = ("pushed", "same")


class Hold(Exception):
    """A trial not built: why, under its status."""

    def __init__(self, status: str, reason: str) -> None:
        Exception.__init__(self, reason)
        self.status, self.reason = status, reason


class TrialsMixin:
    clone: str
    remote: str
    base: str
    state: State
    clock: Callable[[], float]
    out: Callable[[str], None]

    def depth(self):
        return int(self.m.get("presync_depth") or 0)

    def trial_branch(self, n):
        return "%s%d" % (self.m.get("trial_prefix") or "mq/", int(n))  # noqa: UP031

    def tree(self, cwd, ref):
        if not ref:
            return None
        code, out, _ = self.git(cwd, "rev-parse", "--verify", "-q", ref + "^{tree}")
        return out.strip() if code == 0 and out.strip() else None

    # --- the poll's hook ---
    def presync(self, eid):
        """Called by wait_runs before it sleeps: build (or rebuild) at most one trial. → True when it did (the poll
        needs no sleep then: the build took the time). Never raises: a trial never stops the queue.
        """
        if self.depth() <= 0:
            return False
        try:
            return self._presync(eid)
        except Exception as ex:  # noqa: BLE001
            from .merge import clip

            self.out(t("mergetrials.presync_error", type=type(ex).__name__, error=clip(ex, 200)))
            return False

    def trial_chain(self, q, cur):
        """The entries tried behind cur: the next waiting ones in the queue's order, presync_depth of them; the chain
        ends at one that is not plainly waiting for its sync (resumed past it, merged already).
        """
        es = q.entries(open_only=True)
        ids = [x["id"] for x in es]
        if cur["id"] not in ids:
            return []
        out = []
        for e2 in es[ids.index(cur["id"]) + 1 :]:
            if len(out) >= self.depth():
                break
            if e2["status"] != "waiting" or e2.get("merged") or e2.get("step") not in (None, "sync"):
                break
            out.append(e2)
        return out

    def _presync(self, eid):
        from .merge import MergeQueue, epoch

        q = MergeQueue(self.state)
        cur = q.get(eid)
        chain = self.trial_chain(q, cur)
        if not chain or not os.path.isdir(self.clone):
            return False
        if self.git(self.clone, "fetch", "-q", self.remote, timeout=300)[0] != 0:
            return False
        main_ref = f"{self.remote}/{self.base}"
        main = self.rev(self.clone, main_ref)
        if cur.get("merged"):  # main has it: the trials go on top of main
            base = main
            before = self.rev(self.clone, cur["merged"]["sha"] + "^1") or main
        else:
            base = cur.get("head")
            if not base or not self.rev(self.clone, base) or not main or not self.is_ancestor(self.clone, main, base):
                return False  # not synced yet, or main moved past it: a trial on it would miss what main has
            before = main
        bases = [("main", before), ("#%d" % cur["pr"], base)]  # noqa: UP031
        label = "%s + #%d" % (main_ref, cur["pr"])  # noqa: UP031
        retry = float(self.m.get("trial_retry_min") or 10) * 60
        for e2 in chain:
            own = self.rev(self.clone, "{}/{}".format(self.remote, e2["branch"]))
            base_tree = self.tree(self.clone, base)
            t = e2.get("trial") or {}
            fresh = (
                bool(t)
                and t.get("base_tree") == base_tree
                and t.get("own") == own
                and not (t.get("status") in ("blocked", "failed") and self.clock() - (epoch(t.get("ts")) or 0) >= retry)
            )
            if not fresh:
                return self.build_trial(e2, own, base, base_tree, label, bases) is not None
            if t.get("status") not in TRIAL_OK:
                return False  # the chain stops where a trial would stop: the ones behind would be thrown away
            base = t["sha"]
            label = "%s + #%d" % (label, e2["pr"])  # noqa: UP031
            bases.append(("#%d" % e2["pr"], base))  # noqa: UP031
        return False

    # --- one trial ---
    def build_trial(self, e2, own, base, base_tree, label, bases):
        """The trial of e2 on top of base (main + the PRs ahead) → the record put on e2, or None (e2 rides already,
        or left the queue).
        """
        from .merge import Stop, clip, stamp

        n, br = e2["pr"], e2["branch"]
        name = self.trial_branch(n)
        rec = {
            "branch": name,
            "own": own,
            "base": base,
            "base_tree": base_tree,
            "on": label,
            "ts": stamp(self.clock()),
            "status": None,
        }
        try:
            if not own:
                raise Hold("blocked", t("mergetrials.no_branch", remote=self.remote, branch=br))
            pr = self.pr_view(n)
            if pr["state"] == "MERGED":
                raise Hold("blocked", t("mergetrials.merged_already", n=n))
            try:
                self.check_pr(e2, pr)
                self.gates(e2)
            except Stop as s:
                raise Hold("blocked", s.reason)  # noqa: B904
            with self.scratch(self.clone, own, "trial") as tw:
                try:
                    res = self.merge_in(tw, base, br, label, "trial")
                except Stop as s:
                    rec.update(status="stop", reason=s.reason, conflicts=self.attribute(tw, s.files, bases, own))
                    return self.trial_put(e2, rec)
                rec.update(auto=res["auto"], resolved=res["resolved"])
                if res.get("golden"):
                    raise Hold(
                        "golden",
                        t("mergetrials.golden", file=((self.m.get("auto") or {}).get("golden") or {}).get("file")),
                    )
                if not res["push"]:  # main and the PRs ahead are in its head already: the head is the trial
                    rec.update(status="same", sha=own, tree=self.tree(tw, own))
                    return self.trial_put(e2, rec)
                head = res["head"]
                rec.update(sha=head, tree=self.tree(tw, head))
                try:
                    self.scan_trial(tw, name, head, [own, base])
                except Stop as s:
                    rec.update(status="stop", reason=s.reason)
                    return self.trial_put(e2, rec)
                ok, why = self.push_trial(tw, name, head)
                rec.update(status="pushed" if ok else "failed", reason=why)
        except Hold as h:
            rec.update(status=h.status, reason=h.reason)
        except Stop as s:  # the throwaway worktree, a git step
            rec.update(status="failed", reason=s.reason)
        except Exception as ex:  # noqa: BLE001
            rec.update(status="failed", reason=f"{type(ex).__name__}: {clip(ex, 200)}")
        return self.trial_put(e2, rec)

    def scan_trial(self, tw, name, head, parents):
        """The private scan of what the trial's push carries that GitHub has not: its merge commit and the files the
        merge made (push.export_range, scanned with merge.trial_scan_args, as the depot's own push does); the rest of
        its tree is on GitHub already, in the two branches it merges (each pushed after its scan). The whole tree's
        scan (merge.scan_args) is the PR's own, at its turn. Stop when not CLEAN.
        """
        from .backup import _nice
        from .merge import Stop
        from .push import export_range, is_clean

        if self.m.get("scan") is False:  # the project chose to push without a scan
            return
        if not self.m.get("scan"):
            raise Stop(t("merge.scan_not_set"))
        d = tempfile.mkdtemp(prefix="merge-trial-scan-")
        try:
            export_range(tw, None, head, d, spec=[head, "--not"] + [p for p in parents if p])
            argv = [os.path.expanduser(self.m["scan"])] + [x.replace("{dir}", d) for x in self.m["trial_scan_args"]]
            if not (os.path.isfile(argv[0]) and os.access(argv[0], os.X_OK)):
                raise Stop(t("merge.no_scan", scan=argv[0]))
            code, out, _ = self.sh.run(_nice(argv), cwd=tempfile.gettempdir(), timeout=int(self.m["scan_timeout_s"]))
            if code is None:
                raise Stop(t("merge.scan_timeout", name=name, s=int(self.m["scan_timeout_s"])))
            if not is_clean(out):  # its lines name private things: only the verdict
                raise Stop(t("mergetrials.scan_not_clean", name=name))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def attribute(self, tw, files, bases, own):
        """Who each file a trial stopped on conflicts with: the first of bases (main, then main with each PR ahead)
        whose merge into the PR's head already conflicts in it. → [{"file", "with"}].
        """
        files = list(files or [])
        who_of: dict[str, str] = {}
        for who, ref in bases[:-1]:
            left = [f for f in files if f not in who_of]
            if not left:
                break
            self.git(tw, "reset", "-q", "--hard", own)
            self.git(tw, "merge", "--no-ff", "--no-commit", ref)
            hit = set(self.unmerged(tw))
            self.git(tw, "merge", "--abort")
            self.git(tw, "reset", "-q", "--hard", own)
            who_of.update((f, who) for f in left if f in hit)
        return [{"file": f, "with": who_of.get(f, bases[-1][0])} for f in files]

    def push_trial(self, tw, name, head):
        """mq/<PR> → head: a plain push; when the branch holds an older trial that head does not contain, that old
        branch is deleted first (the queue's own throwaway branch: never forced, never a PR's). → (ok, why).
        """
        from .merge import clip

        remote = self.remote_head(tw, name)
        if remote == head:
            return True, None
        if remote and not self.is_ancestor(tw, remote, head):
            code, out, err = self.git(tw, "push", "-q", self.remote, "--delete", name, timeout=300)
            if code != 0:
                return False, f"git push --delete {name}: {clip(err or out, 160)}"
        code, out, err = self.git(tw, "push", "-q", self.remote, f"{head}:refs/heads/{name}", timeout=300)
        return (True, None) if code == 0 else (False, f"git push {name}: {clip(err or out, 160)}")

    # --- the one riding: its own trial ---
    def own_trial(self, e):
        """The trial of the riding PR's head, at its CI step after its own CI is green: the full run of its tree
        before its merge (and main then reuses that run: the same tree). → the trial's record (status pushed), or None
        (merge.presync_depth 0).
        The entry's trial when it has that tree and was pushed (built while the one ahead rode): its run is that full
        run, nothing pushed again. Else the head goes to mq/<PR> as it is: GitHub has it (its branch, pushed after its
        scan), so the push carries nothing new and needs no scan of its own. Stop when no trial can be pushed: no
        merge without that run.
        """
        from .merge import Stop, stamp

        if self.depth() <= 0:
            return None
        n, br, head = e["pr"], e["branch"], e["head"]
        repo = e["worktree"] if os.path.isdir(e.get("worktree") or "") else self.clone
        name = self.trial_branch(n)
        remote = self.remote_head(repo, br)
        if remote != head:  # a trial is pushed only from a head GitHub has
            raise Stop(
                t(
                    "mergetrials.own_moved",
                    n=n,
                    remote=self.remote,
                    branch=br,
                    where=t("mergetrials.on_github", sha=remote[:7]) if remote else t("mergetrials.not_on_github"),
                    head=head[:7],
                )
            )
        tree = self.tree(repo, head)
        if not tree:
            self.git(repo, "fetch", "-q", self.remote, timeout=300)
            tree = self.tree(repo, head)
        if not tree:
            raise Stop(t("mergetrials.own_no_head", n=n, head=head[:7], repo=repo))
        tr = e.get("trial") or {}
        if tr.get("status") == "pushed" and tr.get("tree") == tree and tr.get("sha"):
            if not tr.get("riding"):
                tr = self.trial_put(
                    e,
                    dict(tr, riding=True),
                    riding=True,
                    line=t(
                        "mergetrials.own_same_tree", name=name, sha=tr["sha"][:7], n=n, head=head[:7], tree=tree[:7]
                    ),
                )
            return tr
        main_ref = "%s/%s" % (self.remote, self.base)  # noqa: UP031
        main = self.rev(repo, main_ref)
        ok, why = self.push_trial(repo, name, head)
        if not ok:
            raise Stop(t("mergetrials.own_not_pushed", name=name, n=n, head=head[:7], why=why))
        rec = {
            "branch": name,
            "own": head,
            "base": main,
            "base_tree": self.tree(repo, main) if main else None,
            "on": main_ref,
            "ts": stamp(self.clock()),
            "status": "pushed",
            "sha": head,
            "tree": tree,
            "riding": True,
        }
        return self.trial_put(e, rec, riding=True)

    def trial_with_push(self, eid, wt, br, head):
        """The riding PR's own trial with its branch's push, before it: mq/<PR> → the head about to be pushed (the
        same commits as the branch's push, whose scan went first: no scan of its own), recorded as its trial
        (riding). Then the branch's push waits until that run tests (trial_lead): its CI, finding a full run of its
        tree going, waits for that run's tree mark and takes it (a CI that keeps tested-tree marks and waits for a run
        testing the same tree) rather than testing the tree a second time. Nothing when the trials are off or its
        trial has this tree already (built while the one ahead rode: wait_trial_run's). Never a stop: a trial not
        pushed is said, and the CI step pushes it after the PR's own CI, as before. → the trial's record, or None.
        """
        from .merge import stamp

        if self.depth() <= 0:
            return None
        e = self.entry(eid)
        tree = self.tree(wt, head)
        tr = e.get("trial") or {}
        if not tree or (tr.get("status") == "pushed" and tr.get("tree") == tree and tr.get("sha")):
            return None
        name = self.trial_branch(e["pr"])
        ok, why = self.push_trial(wt, name, head)
        if not ok:
            self.say(eid, t("mergetrials.with_push_failed", name=name, n=e["pr"], head=head[:7], branch=br, why=why))
            return None
        main_ref = f"{self.remote}/{self.base}"
        main = self.rev(wt, main_ref)
        rec = {
            "branch": name,
            "own": head,
            "base": main,
            "base_tree": self.tree(wt, main) if main else None,
            "on": main_ref,
            "ts": stamp(self.clock()),
            "status": "pushed",
            "sha": head,
            "tree": tree,
            "riding": True,
            "with_push": br,
        }
        rec = self.trial_put(e, rec, riding=True)
        self.trial_lead(eid, rec, br)
        return rec

    def trial_lead(self, eid, rec, br):
        """The branch's push after its trial's: it waits until the trial's run tests — a job of it in progress (past
        its step merge.trial_lead_step, when set: the CI's own look for a run testing the same tree), or the run done
        — looked at every few seconds, merge.trial_lead_s at most (0: no wait). A read that fails, or the time up:
        the push goes (its CI then tests the tree itself if it finds no run testing it). → what the run was doing, or
        None.
        """
        from .merge import MergeError, clip

        lead = float(self.m.get("trial_lead_s") or 0)
        if lead <= 0:
            return None
        step = self.m.get("trial_lead_step")
        what = t("mergetrials.lead_what", branch=rec["branch"], sha=rec["sha"][:7])
        t0 = self.clock()
        while True:
            self.alive(eid)
            try:
                runs = self.runs(rec["branch"], rec["sha"])
                run = (
                    max(runs, key=lambda r: (r.get("createdAt") or "", int(r.get("databaseId") or 0))) if runs else None
                )
                doing = self.run_testing(run, step)
            except MergeError as ex:
                self.say(eid, t("mergetrials.lead_unread", what=what, error=clip(ex, 160), branch=br))
                return None
            if doing:
                self.say(eid, t("mergetrials.lead_goes", what=what, doing=doing, branch=br))
                return doing
            waited = self.clock() - t0
            if waited >= lead:
                self.say(eid, t("mergetrials.lead_timeout", what=what, s=int(waited), branch=br))
                return None
            self.sleep(min(self.look_s(), lead - waited))

    def run_testing(self, run, step):
        """A run's state for trial_lead: done (completed), testing (a job in progress, past step when step is set),
        or None (no run yet, or its jobs still wait for a runner or are before that step).
        """
        if not run:
            return None
        if run.get("status") == "completed":
            return t("mergetrials.run_done", conclusion=run.get("conclusion") or "?")
        for j in self.jobs(run.get("databaseId")) or []:
            if j.get("status") != "in_progress":
                continue
            if step and not any(s.get("name") == step and s.get("status") == "completed" for s in j.get("steps") or []):
                continue
            return (
                t("mergetrials.run_testing_past", job=j.get("name"), step=step)
                if step
                else t("mergetrials.run_testing", job=j.get("name"))
            )
        return None

    def trial_put(self, e2, rec, riding=False, line=None):
        """The record on e2 (still waiting; riding: the one riding, its own trial), a line in its log and in the
        history, the line printed. → rec or None.
        """
        from .merge import Dropped, log_line

        line = line or trial_line(e2["pr"], rec)
        with self.edit() as q:
            e = q.get(e2["id"])
            if riding and e["status"] == "dropped":
                raise Dropped
            if not riding and e["status"] != "waiting":
                return None
            e["trial"] = rec
            log_line(e, line)
            q.save("trial", e["id"], status=rec["status"], sha=rec.get("sha"), riding=True if riding else None)
        self.out(line)
        return rec

    # --- throwing them away ---
    def delete_trial(self, name):
        """The remote's mq/<PR>, when it is there. → None, or why it was not deleted."""
        from .merge import clip

        if not self.remote_head(self.clone, name):
            return None
        code, out, err = self.git(self.clone, "push", "-q", self.remote, "--delete", name, timeout=300)
        return None if code == 0 else clip(err or out or f"exit {code}", 160)

    def discard_trials(self, why, keep=None):
        """Every open entry's trial thrown away (the PR they stood on stopped): the branches deleted. keep: the
        entry that stopped, whose own trial stood on nothing but its head: kept for its resume (the same tree: the
        same run, as its own CI's; a new head: a new trial).
        """
        from .merge import MergeQueue, log_line

        if not os.path.isdir(self.clone):
            return
        for e2 in MergeQueue(self.state).entries(open_only=True):
            tr = e2.get("trial")
            if not tr or e2["id"] == keep:
                continue
            err = self.delete_trial(tr["branch"]) if tr.get("status") == "pushed" else None
            line = t(
                "mergetrials.discarded",
                branch=tr["branch"],
                n=e2["pr"],
                why=why,
                kept=t("mergetrials.discarded_kept", error=err) if err else "",
            )
            with self.edit() as q:
                e = q.get(e2["id"])
                e["trial"] = None
                log_line(e, line)
                q.save("trial_discard", e["id"], reason=why)
            self.out(line)

    def sweep_trials(self):
        """The queue's mq/<PR> branches that no waiting or riding entry's live trial is: deleted (after a merge)."""
        from .merge import MergeQueue

        if self.depth() <= 0 or not os.path.isdir(self.clone):
            return []
        prefix = self.m.get("trial_prefix") or "mq/"
        code, out, _ = self.git(self.clone, "ls-remote", self.remote, f"refs/heads/{prefix}*", timeout=120)
        if code != 0:
            return []
        q = MergeQueue(self.state)
        keep = {
            ((e.get("trial") or {}).get("branch"), (e.get("trial") or {}).get("sha"))
            for e in q.entries(open_only=True)
            if (e.get("trial") or {}).get("status") == "pushed"
        }
        ours = {self.trial_branch(e["pr"]) for e in q.entries()}
        lines = []
        for ln in out.splitlines():
            parts = ln.split()
            if len(parts) != 2 or not parts[1].startswith("refs/heads/"):
                continue
            name = parts[1][len("refs/heads/") :]
            if name in ours and (name, parts[0]) not in keep:
                err = self.delete_trial(name)
                lines.append(
                    t("mergetrials.swept_failed", name=name, error=err) if err else t("mergetrials.swept", name=name)
                )
        return lines

    # --- at its own turn ---
    def wait_trial_run(self, e, wt, head):
        """Before its sync's push: when the head about to be pushed has the tree of its trial (pushed while the one
        ahead rode) and that trial's run still goes, the push waits for that run first. Two runs of one tree at once
        race for its tree mark (a CI that marks the trees it tested in full lets a later run of a marked tree reuse it),
        and the trial's is the full run of that tree. Green: the push goes, and its run finds the tree tested; red: the
        queue stops here, as it would at the CI step (the full run of its tree is red). Another tree, no pushed trial,
        or its run done already: nothing waited for, as before. merge.trial_run_lead: the push waits only until that
        run tests (trial_lead: merge.trial_lead_s at most, past merge.trial_lead_step when set); the branch's CI then
        finds it and waits for it in a job of its own, and the CI step still waits for the trial's run (red: a stop).
        → the runs waited for, or None.
        """
        tr = e.get("trial") or {}
        if self.depth() <= 0 or tr.get("status") != "pushed" or not tr.get("tree") or not tr.get("sha"):
            return None
        tree = self.tree(wt, head)
        if tree != tr["tree"]:
            return None
        runs = self.runs(tr["branch"], tr["sha"])
        newest = max(runs, key=lambda r: (r.get("createdAt") or "", int(r.get("databaseId") or 0))) if runs else None
        if not newest or newest.get("status") == "completed":
            return None
        what = t("merge.full_run", n=e["pr"], tree=tree[:7], branch=tr["branch"], sha=tr["sha"][:7])
        if self.m.get("trial_run_lead"):
            self.say(e["id"], t("mergetrials.wait_run_lead", what=what, branch=e["branch"], head=head[:7]))
            self.trial_lead(e["id"], tr, e["branch"])
            return None
        self.say(e["id"], t("mergetrials.wait_run", what=what, branch=e["branch"], head=head[:7]))
        runs = self.wait_runs(e["id"], tr["branch"], tr["sha"], float(self.m["ci_timeout_min"]), what, newest=True)
        self.say(e["id"], t("mergetrials.wait_run_green", what=what, branch=e["branch"]))
        return runs

    def trial_tree_line(self, e, wt, head, with_push=False):
        """After the PR's own sync: its tree against its trial's. One tree: that trial's run is the full run of it,
        which the CI step waits for (green or red: it says nothing yet); another tree: a new trial there, with the
        sync's push (with_push: trial_with_push) or at the CI step.
        """
        tr = e.get("trial") or {}
        if tr.get("status") not in TRIAL_OK or not tr.get("tree"):
            return None
        tree = self.tree(wt, head)
        anew = (
            "" if self.depth() <= 0 else t("mergetrials.anew_with_push") if with_push else t("mergetrials.anew_at_ci")
        )
        if tree == tr["tree"] and tr.get("status") == "pushed":
            return t(
                "mergetrials.tree_is_trial",
                head=head[:7],
                tree=tree[:7],
                branch=tr["branch"],
                sha=(tr.get("sha") or "?")[:7],
            )
        if tree == tr["tree"]:  # "same": nothing was pushed, so no run of the trial's own
            return t("mergetrials.tree_is_head", head=head[:7], tree=tree[:7], anew=anew)
        return t(
            "mergetrials.tree_other",
            head=head[:7],
            tree=(tree or "?")[:7],
            branch=tr["branch"],
            trial_tree=tr["tree"][:7],
            anew=anew,
        )


# --- what is said ---

TRIAL_BRIEF = i18n.Labels("mergetrials.brief", ("stop", "golden", "blocked", "failed"))
TRIAL_CELL = i18n.Labels("mergetrials.cell", ("stop", "golden", "blocked", "failed"))
TRIAL_LINE = i18n.Labels("mergetrials.line", ("stop", "golden", "blocked", "failed"))


def conflicts_ru(rec):
    return ", ".join(t("merge.conflict_with", other=c["with"], file=c["file"]) for c in rec.get("conflicts") or [])


def trial_line(n, rec):
    """The runner's line for a trial record."""
    from .merge import clip

    st, name = rec.get("status"), rec.get("branch")
    head = t("mergetrials.line_head", name=name, n=n, on=rec.get("on"))
    auto = t("mergetrials.line_auto", auto="; ".join(rec["auto"])) if rec.get("auto") else ""
    sha, tree = (rec.get("sha") or "?")[:7], (rec.get("tree") or "?")[:7]
    if st == "pushed" and rec.get("riding") and rec.get("with_push"):
        return t(
            "mergetrials.line_riding_with_push",
            name=name,
            n=n,
            on=rec.get("on"),
            sha=sha,
            branch=rec["with_push"],
            tree=tree,
        )
    if st == "pushed" and rec.get("riding"):
        return t("mergetrials.line_riding", name=name, n=n, on=rec.get("on"), sha=sha, tree=tree)
    if st == "pushed":
        return t("mergetrials.line_pushed", head=head, sha=sha, tree=tree, name=name, auto=auto)
    if st == "same":
        return t("mergetrials.line_same", head=head, sha=sha)
    if st == "stop" and rec.get("conflicts"):
        return t(
            "mergetrials.line_conflict",
            head=head,
            n=n,
            conflicts=conflicts_ru(rec),
            reason=clip(rec.get("reason"), 240),
        )
    return t("mergetrials.line_other", head=head, status=TRIAL_LINE.get(st, st), reason=clip(rec.get("reason"), 240))


def trial_brief(n, rec):
    """`merge --md`'s words for a trial (in the table's language)."""
    from .merge import clip

    st = rec.get("status")
    if st == "pushed":
        return t(
            "mergetrials.brief_pushed", n=n, branch=rec["branch"], sha=(rec.get("sha") or "?")[:7], on=rec.get("on")
        )
    if st == "same":
        return t("mergetrials.brief_same", n=n, sha=(rec.get("sha") or "?")[:7], on=rec.get("on"))
    if st == "stop" and rec.get("conflicts"):
        return t("merge.conflict_n", n=n, conflicts=conflicts_ru(rec))
    return "#%d — %s: %s" % (n, TRIAL_BRIEF.get(st, st), clip(rec.get("reason"), 140))  # noqa: UP031


def trial_cell(rec):
    """The short tail of a waiting entry's state cell."""
    st = rec.get("status")
    if st == "pushed" and rec.get("riding"):
        return t("mergetrials.cell_riding", branch=rec["branch"], sha=(rec.get("sha") or "?")[:7])
    if st == "pushed":
        return t("mergetrials.cell_pushed", branch=rec["branch"], sha=(rec.get("sha") or "?")[:7])
    if st == "same":
        return t("mergetrials.cell_same")
    if st == "stop" and rec.get("conflicts"):
        return t("mergetrials.cell_conflict", conflicts=conflicts_ru(rec))
    return TRIAL_CELL.get(st) or t("mergetrials.cell_other", status=st)
