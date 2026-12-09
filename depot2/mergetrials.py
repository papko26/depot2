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

            self.out(f"trials: {type(ex).__name__}: {clip(ex, 200)} (the ride goes on)")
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
                raise Hold("blocked", f"no {self.remote}/{br}")
            pr = self.pr_view(n)
            if pr["state"] == "MERGED":
                raise Hold("blocked", "PR #%d is merged on GitHub already" % n)  # noqa: UP031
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
                        "{} takes main's side and is re-recorded at its turn: the trial is not pushed".format(
                            ((self.m.get("auto") or {}).get("golden") or {}).get("file")
                        ),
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
            raise Stop("merge.scan is not set: a scan command (its last line CLEAN), or false to push without one")
        d = tempfile.mkdtemp(prefix="merge-trial-scan-")
        try:
            export_range(tw, None, head, d, spec=[head, "--not"] + [p for p in parents if p])
            argv = [os.path.expanduser(self.m["scan"])] + [x.replace("{dir}", d) for x in self.m["trial_scan_args"]]
            if not (os.path.isfile(argv[0]) and os.access(argv[0], os.X_OK)):
                raise Stop(f"no private scan {argv[0]} (merge.scan): no push")
            code, out, _ = self.sh.run(_nice(argv), cwd=tempfile.gettempdir(), timeout=int(self.m["scan_timeout_s"]))
            if code is None:
                raise Stop("the private scan of %s took over %d s: no push" % (name, int(self.m["scan_timeout_s"])))  # noqa: UP031
            if not is_clean(out):  # its lines name private things: only the verdict
                raise Stop(f"the private scan of what {name} carries is not CLEAN: no push")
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
                "no trial of #%d: %s/%s is %s, not the head %s its CI tested"  # noqa: UP031
                % (
                    n,
                    self.remote,
                    br,
                    "%s on GitHub (the branch moved)" % remote[:7] if remote else "not on GitHub",  # noqa: UP031
                    head[:7],
                )
            )
        tree = self.tree(repo, head)
        if not tree:
            self.git(repo, "fetch", "-q", self.remote, timeout=300)
            tree = self.tree(repo, head)
        if not tree:
            raise Stop("no trial of #%d: its head %s is not in %s" % (n, head[:7], repo))  # noqa: UP031
        t = e.get("trial") or {}
        if t.get("status") == "pushed" and t.get("tree") == tree and t.get("sha"):
            if not t.get("riding"):
                t = self.trial_put(
                    e,
                    dict(t, riding=True),
                    riding=True,
                    line=(
                        "trial %s (%s, built while the one ahead rode) has the tree of #%d's head %s (%s): its run is the "  # noqa: UP031
                        "full run of that tree, nothing pushed again" % (name, t["sha"][:7], n, head[:7], tree[:7])
                    ),
                )
            return t
        main_ref = "%s/%s" % (self.remote, self.base)  # noqa: UP031
        main = self.rev(repo, main_ref)
        ok, why = self.push_trial(repo, name, head)
        if not ok:
            raise Stop(
                "the trial %s of #%d's head %s is not pushed (%s): no merge without the full run of its tree"  # noqa: UP031
                % (name, n, head[:7], why)
            )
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
        t = e.get("trial") or {}
        if not tree or (t.get("status") == "pushed" and t.get("tree") == tree and t.get("sha")):
            return None
        name = self.trial_branch(e["pr"])
        ok, why = self.push_trial(wt, name, head)
        if not ok:
            self.say(
                eid,
                f"trial {name} of #{e['pr']}'s head {head[:7]} not pushed with {br} ({why}): the CI step pushes it "
                "after its own CI",
            )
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
        what = f"the run of its trial {rec['branch']} @ {rec['sha'][:7]}"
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
                self.say(eid, f"{what}: not read ({clip(ex, 160)}): the push of {br} goes")
                return None
            if doing:
                self.say(
                    eid,
                    f"{what} {doing}: the push of {br} goes (its CI finds that run and takes the tree mark it writes)",
                )
                return doing
            waited = self.clock() - t0
            if waited >= lead:
                self.say(
                    eid, f"{what} is not testing after {int(waited)} s (merge.trial_lead_s): the push of {br} goes"
                )
                return None
            self.sleep(min(self.look_s(), lead - waited))

    def run_testing(self, run, step):
        """A run's state for trial_lead: done (completed), testing (a job in progress, past step when step is set),
        or None (no run yet, or its jobs still wait for a runner or are before that step).
        """
        if not run:
            return None
        if run.get("status") == "completed":
            return f"is done ({run.get('conclusion') or '?'})"
        for j in self.jobs(run.get("databaseId")) or []:
            if j.get("status") != "in_progress":
                continue
            if step and not any(s.get("name") == step and s.get("status") == "completed" for s in j.get("steps") or []):
                continue
            return "is testing (job «{}»{})".format(j.get("name"), f", past «{step}»" if step else "")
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
            t = e2.get("trial")
            if not t or e2["id"] == keep:
                continue
            err = self.delete_trial(t["branch"]) if t.get("status") == "pushed" else None
            line = "trial %s of #%d thrown away: %s%s" % (  # noqa: UP031
                t["branch"],
                e2["pr"],
                why,
                "" if not err else f" (its branch not deleted: {err})",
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
                lines.append("trial {} deleted{}".format(name, "" if not err else f": not deleted ({err})"))
        return lines

    # --- at its own turn ---
    def wait_trial_run(self, e, wt, head):
        """Before its sync's push: when the head about to be pushed has the tree of its trial (pushed while the one
        ahead rode) and that trial's run still goes, the push waits for that run first. Two runs of one tree at once
        race for its tree mark (a CI that marks the trees it tested in full lets a later run of a marked tree reuse it),
        and the trial's is the full run of that tree. Green: the push goes, and its run finds the tree tested; red: the
        queue stops here, as it would at the CI step (the full run of its tree is red). Another tree, no pushed trial,
        or its run done already: nothing waited for, as before. → the runs waited for, or None.
        """
        t = e.get("trial") or {}
        if self.depth() <= 0 or t.get("status") != "pushed" or not t.get("tree") or not t.get("sha"):
            return None
        tree = self.tree(wt, head)
        if tree != t["tree"]:
            return None
        runs = self.runs(t["branch"], t["sha"])
        newest = max(runs, key=lambda r: (r.get("createdAt") or "", int(r.get("databaseId") or 0))) if runs else None
        if not newest or newest.get("status") == "completed":
            return None
        what = "the full run of #%d's tree %s on its trial %s @ %s" % (e["pr"], tree[:7], t["branch"], t["sha"][:7])  # noqa: UP031
        self.say(
            e["id"],
            "%s still goes: the push of %s (%s, the same tree) waits for it, one run of a tree at a time"  # noqa: UP031
            % (what, e["branch"], head[:7]),
        )
        runs = self.wait_runs(e["id"], t["branch"], t["sha"], float(self.m["ci_timeout_min"]), what, newest=True)
        self.say(e["id"], "%s: green, %s is pushed now" % (what, e["branch"]))  # noqa: UP031
        return runs

    def trial_tree_line(self, e, wt, head, with_push=False):
        """After the PR's own sync: its tree against its trial's. One tree: that trial's run is the full run of it,
        which the CI step waits for (green or red: it says nothing yet); another tree: a new trial there, with the
        sync's push (with_push: trial_with_push) or at the CI step.
        """
        t = e.get("trial") or {}
        if t.get("status") not in TRIAL_OK or not t.get("tree"):
            return None
        tree = self.tree(wt, head)
        anew = (
            ""
            if self.depth() <= 0
            else ": its head goes to its trial with the push, before it"
            if with_push
            else ": the CI step pushes its head as its trial"
        )
        if tree == t["tree"] and t.get("status") == "pushed":
            return (
                "the tree of %s (%s) is the trial %s's (%s): its run there is the full run of it, waited for at "  # noqa: UP031
                "the CI step" % (head[:7], tree[:7], t["branch"], (t.get("sha") or "?")[:7])
            )
        if tree == t["tree"]:  # "same": nothing was pushed, so no run of the trial's own
            return (
                "the tree of %s (%s) is its trial's, which was its head (nothing pushed)%s"  # noqa: UP031
                % (
                    head[:7],
                    tree[:7],
                    anew,
                )
            )
        return (
            "the tree of %s (%s) is not the trial %s's (%s): CI anew%s"  # noqa: UP031
            % (
                head[:7],
                (tree or "?")[:7],
                t["branch"],
                t["tree"][:7],
                anew,
            )
        )


# --- what is said ---

TRIAL_BRIEF = i18n.Labels("mergetrials.brief", ("stop", "golden", "blocked", "failed"))
TRIAL_CELL = i18n.Labels("mergetrials.cell", ("stop", "golden", "blocked", "failed"))


def conflicts_ru(rec):
    return ", ".join(t("merge.conflict_with", other=c["with"], file=c["file"]) for c in rec.get("conflicts") or [])


def trial_line(n, rec):
    """The runner's line for a trial record."""
    from .merge import clip

    st, name = rec.get("status"), rec.get("branch")
    head = "trial %s (#%d on %s)" % (name, n, rec.get("on"))  # noqa: UP031
    auto = "; the queue resolved: %s" % "; ".join(rec["auto"]) if rec.get("auto") else ""  # noqa: UP031
    if st == "pushed" and rec.get("riding") and rec.get("with_push"):
        return (
            "trial %s (#%d riding, its head on %s): %s pushed before the push of %s (the same commits, after its "  # noqa: UP031
            "scan), tree %s: the full run of its tree on %s, waited for before the merge"
            % (
                name,
                n,
                rec.get("on"),
                (rec.get("sha") or "?")[:7],
                rec["with_push"],
                (rec.get("tree") or "?")[:7],
                name,
            )
        )
    if st == "pushed" and rec.get("riding"):
        return (
            "trial %s (#%d riding, its head on %s): %s pushed as it is (GitHub has it: no scan of its own), tree "  # noqa: UP031
            "%s: the full run of its tree on %s, waited for before the merge"
            % (name, n, rec.get("on"), (rec.get("sha") or "?")[:7], (rec.get("tree") or "?")[:7], name)
        )
    if st == "pushed":
        return "{}: {} pushed after the scan, tree {}: CI on {}{}".format(
            head, (rec.get("sha") or "?")[:7], (rec.get("tree") or "?")[:7], name, auto
        )
    if st == "same":
        return "{}: its head {} has them already: the head is the trial (nothing pushed)".format(
            head, (rec.get("sha") or "?")[:7]
        )
    if st == "stop" and rec.get("conflicts"):
        return t(
            "mergetrials.line_conflict",
            head=head,
            n=n,
            conflicts=conflicts_ru(rec),
            reason=clip(rec.get("reason"), 240),
        )
    return "{}: {}: {}".format(
        head,
        {"stop": "it would stop", "golden": "not pushed", "blocked": "not built", "failed": "failed"}.get(st, st),
        clip(rec.get("reason"), 240),
    )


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
