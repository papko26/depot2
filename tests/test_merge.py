import contextlib
import fcntl
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from helpers import HERE, TempState, audit_messages

from depot2 import cli as team
from depot2 import hooks, merge
from depot2.stack import Stack
from depot2.tracks import Tracks
from depot2.trains import Trains

FAKE_GH = os.path.join(HERE, "fake_gh.py")
FAKE_GIT = os.path.join(HERE, "fake_git.sh")
FAKE_SCAN = os.path.join(HERE, "fake_scan.py")
SMOKE_OK = '{"check": "home page", "ok": true}'
EXAMPLE_PLUGIN = os.path.join(os.path.dirname(HERE), "examples", "plugins", "example_checks.py")


def sh(cwd, *argv, check=True):
    p = subprocess.run(list(argv), cwd=cwd, capture_output=True, text=True)  # noqa: PLW1510
    if check and p.returncode != 0:
        raise AssertionError(f"{argv} failed: {p.stdout} {p.stderr}")
    return p.stdout.strip()


START = 1447329600.0  # 2015-11-12T12:00:00Z


class FakeClock:
    """The merge queue's clock in these tests (merge.CLOCK, merge.SLEEP): it stands still between the queue's
    sleeps and moves a second (or the sleep's length) on each, so one poll's readings agree, and the fake gh
    reads the same time ($FAKE_GH_NOW). No test hangs on the real time or on how fast the machine is.
    """

    def __init__(self, path, start=START) -> None:
        self.path, self.t = path, float(start)
        self.write()

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += max(1.0, float(s))
        self.write()

    def write(self):
        with open(self.path, "w") as f:
            f.write(repr(self.t))


class MergeBase(unittest.TestCase):
    state_git = False  # the state's own git commits are slow through the logging git: one test class has them

    def setUp(self):
        self.t = TempState(git=self.state_git)
        self.t.state.commit("test: seed")
        self.tmp = tempfile.mkdtemp(prefix="team-merge-test-")
        self.git_bin = shutil.which("git")
        self.env0 = dict(os.environ)
        b = os.path.join(self.tmp, "bin")
        os.makedirs(b)
        with open(os.path.join(b, "gh"), "w") as f:
            f.write(f'#!/bin/sh\nexec {sys.executable} -S {FAKE_GH} "$@"\n')
        os.chmod(os.path.join(b, "gh"), 0o755)
        os.symlink(FAKE_GIT, os.path.join(b, "git"))
        self.bare = os.path.join(self.tmp, "origin.git")
        self.seed = os.path.join(self.tmp, "seed")
        self.clone = os.path.join(self.tmp, "clone")
        self.wt = os.path.join(self.tmp, "wt")
        self.ghstate = os.path.join(self.tmp, "gh.json")
        self.ghlog = os.path.join(self.tmp, "gh.jsonl")
        self.gitlog = os.path.join(self.tmp, "git.jsonl")
        self.marker = os.path.join(self.tmp, "after-resolve.txt")
        os.environ.update(
            GIT_AUTHOR_NAME="t",
            GIT_AUTHOR_EMAIL="t@localhost",
            GIT_COMMITTER_NAME="t",
            GIT_COMMITTER_EMAIL="t@localhost",
        )
        self.g(self.tmp, "init", "-q", "--bare", self.bare)
        self.g(self.tmp, "--git-dir", self.bare, "symbolic-ref", "HEAD", "refs/heads/main")
        self.g(self.tmp, "init", "-q", self.seed)
        self.g(self.seed, "checkout", "-q", "-b", "main")
        self.write(self.seed, {"a.txt": "a\n", "b.txt": "b\n", "c.txt": "c\n"})
        self.g(self.seed, "add", "-A")
        self.g(self.seed, "commit", "-q", "-m", "base")
        self.g(self.seed, "remote", "add", "origin", self.bare)
        self.g(self.seed, "push", "-q", "origin", "main")
        self.gh = {"bare": self.bare, "git": self.git_bin, "prs": {}, "ci": {}, "merge_refuse": []}
        self.save_gh()
        os.environ.update(
            PATH=b + os.pathsep + self.env0.get("PATH", ""),
            FAKE_GH_STATE=self.ghstate,
            FAKE_GH_LOG=self.ghlog,
            FAKE_GIT_REAL=self.git_bin,
            FAKE_GIT_LOG=self.gitlog,
        )
        os.environ.pop("FAKE_SCAN_RESULT", None)
        self.clock = FakeClock(os.path.join(self.tmp, "now"))
        os.environ["FAKE_GH_NOW"] = self.clock.path
        self.real_clock = (merge.CLOCK, merge.SLEEP)
        merge.CLOCK, merge.SLEEP = self.clock.time, self.clock.sleep
        self.sets = [
            "merge.clone=" + self.clone,
            "merge.worktrees=" + self.wt,
            "merge.poll_s=0",
            "gates.scan=" + FAKE_SCAN,
            'gates.scan_args=["--root", "{dir}"]',  # the texts the depot writes pass the same scan (Texts.write)
            "merge.githubstatus=null",
            "merge.github_rerun_after_min=0",
            "merge.github_wait_max_min=0",
            'merge.site_check=["echo", "200"]',
            "merge.smoke=" + json.dumps([sys.executable, "-c", f"print({SMOKE_OK!r})"]),
            "plugins=" + json.dumps([EXAMPLE_PLUGIN]),
            "merge.after_resolve="
            + json.dumps([[sys.executable, "-c", f"open({self.marker!r}, 'a').write('checked\\n')"]]),
        ]

    def tearDown(self):
        merge.CLOCK, merge.SLEEP = self.real_clock
        os.environ.clear()
        os.environ.update(self.env0)
        self.t.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- the repos ---
    def g(self, cwd, *args, check=True):
        return sh(cwd, self.git_bin, *args, check=check)

    def write(self, d, files):
        for name, text in files.items():
            with open(os.path.join(d, name), "w") as f:
                f.write(text)

    def main_commit(self, files, msg="main moves"):
        self.g(self.seed, "fetch", "-q", "origin")
        self.g(self.seed, "checkout", "-q", "main")
        self.g(self.seed, "reset", "-q", "--hard", "origin/main")
        self.write(self.seed, files)
        self.g(self.seed, "add", "-A")
        self.g(self.seed, "commit", "-q", "-m", msg)
        self.g(self.seed, "push", "-q", "origin", "main")

    def pr(self, n, branch, files, title=None, base="main", stack=True):
        """A branch with one commit from origin/main, pushed; its PR; its worktree; a stack object in the post-stack."""
        self.g(self.seed, "fetch", "-q", "origin")
        self.g(self.seed, "checkout", "-q", "-B", branch, "origin/" + base)
        self.write(self.seed, files)
        self.g(self.seed, "add", "-A")
        self.g(self.seed, "commit", "-q", "-m", "work on " + branch)
        self.g(self.seed, "push", "-q", "origin", branch)
        self.g(self.seed, "checkout", "-q", "main")
        self.gh = self.load_gh()
        self.gh["prs"][str(n)] = {
            "number": n,
            "title": title or "PR %d" % n,  # noqa: UP031
            "state": "OPEN",
            "headRefName": branch,
            "baseRefName": "main",
            "isDraft": False,
        }
        self.save_gh()
        if not os.path.isdir(self.clone):
            self.g(self.tmp, "clone", "-q", self.bare, self.clone)
        self.g(self.clone, "fetch", "-q", "origin")
        self.g(self.clone, "worktree", "add", "-q", "-b", branch, os.path.join(self.wt, branch), "origin/" + branch)
        if stack:
            s = Stack(self.t.state, self.t.cfg)
            o = s.add(title or "PR %d" % n, branch=branch, pr=n)  # noqa: UP031
            s.post(o["id"])
            s.set(o["id"], status="PR #%d: CI green" % n)  # noqa: UP031
            self.t.state.commit("test: {}".format(o["id"]))
            return o["id"]
        return None

    def load_gh(self):
        with open(self.ghstate) as f:
            return json.load(f)

    def save_gh(self):
        with open(self.ghstate, "w") as f:
            json.dump(self.gh, f)

    def ci(self, **scripts):
        self.gh = self.load_gh()
        for branch, states in scripts.items():
            self.gh["ci"][branch.replace("_", "-")] = list(states)
        self.save_gh()

    def gh_calls(self, *prefix):
        if not os.path.exists(self.ghlog):
            return []
        with open(self.ghlog) as f:
            calls = [json.loads(ln) for ln in f if ln.strip()]
        return [c for c in calls if c[: len(prefix)] == list(prefix)]

    def pushes(self):
        if not os.path.exists(self.gitlog):
            return []
        with open(self.gitlog) as f:
            calls = [ln.rstrip("\n").split("\t", 1) for ln in f if ln.strip()]
        calls = [{"cwd": cwd, "argv": args.split("\037")[:-1]} for cwd, args in calls]
        return [c for c in calls if "push" in c["argv"]]

    def branch_pushes(self):
        """The pushes of the PRs' own branches (not of the queue's trials, mq/…)."""
        return [p for p in self.pushes() if not any("mq/" in a for a in p["argv"])]

    def bare_head(self, ref):
        return self.g(self.tmp, "--git-dir", self.bare, "rev-parse", ref)

    # --- the tool ---
    def team(self, *argv):
        args = ["--state", self.t.dir]
        for s in self.sets:
            args += ["--set", s]
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = team.main(args + list(argv))
        return rc, buf.getvalue(), err.getvalue()

    def q(self):
        return merge.MergeQueue(self.t.state)

    def bytes(self, rel):
        value = self.t.state.read_text(self.t.state.path(rel))
        return value.encode() if value is not None else None

    def entry(self, ref):
        return self.q().get(ref)


class AddTest(MergeBase):
    def test_add_without_the_owners_word_is_refused(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        for argv in (["merge", "add", "301"], ["merge", "add", "301", "--word", "   "]):
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 1, out)
            self.assertIn("мердж только по слову владельца", err)
        self.assertFalse(os.path.exists(self.t.state.path(merge.FILE)))
        self.assertEqual(Stack(self.t.state, self.t.cfg).get("st-0001")["status"], "PR #301: CI green")
        rc, out, err = self.team("merge", "add", "301", "--word", "301 — мердж")
        self.assertEqual(rc, 0, err)
        e = self.entry(301)
        self.assertEqual(
            (e["id"], e["word"], e["branch"], e["st"], e["status"]),
            ("mq-0001", "301 — мердж", "feat-a", "st-0001", "waiting"),
        )
        self.assertEqual(e["worktree"], os.path.join(self.wt, "feat-a"))
        o = Stack(self.t.state, self.t.cfg).get("st-0001")
        self.assertEqual(o["status"], "в мердж-очереди (mq-0001)")
        self.assertIn("добавлен по слову владельца: «301 — мердж»", e["log"][0])
        rc, _, err = self.team("merge", "add", "301", "--word", "ещё раз")
        self.assertEqual(rc, 1)
        self.assertIn("уже в мердж-очереди", err)
        md = self.team("stack", "--md")[1]
        self.assertIn("| **В очереди — мердж-очередь, едут по одному (1)** | | | | | | | | | |", md)
        self.assertRegex(md, r"\| М1 \| мердж \| st-0001 PR 301 \| P5 \| feat-a / PR #301 \| ждёт \|")
        self.assertLess(md.index("**Приёмка — пост-стек"), md.index("**В очереди — мердж-очередь"))
        self.assertLess(md.index("**В очереди — мердж-очередь"), md.index("**Очередь — ждёт пути"))
        self.assertIn("Мердж-очередь: PR по слову владельца", md)
        self.assertIn(
            "| Мердж-очередь | ждёт 1 | — | #301 ждёт | `depot2 merge --md` |", self.team("queues", "--md")[1]
        )
        self.assertEqual(json.loads(self.team("stack", "--json")[1])["merge"]["entries"][0]["pr"], 301)

    def test_add_refuses_a_locked_object_a_closed_pr_and_drop_restores_the_status(self):
        oid = self.pr(301, "feat-a", {"a.txt": "A\n"})
        s = Stack(self.t.state, self.t.cfg)
        s.lock(oid, "builder", "a named test", "why", "r-1", None, 10)
        rc, _, err = self.team("merge", "add", "301", "--word", "мердж")
        self.assertEqual(rc, 1)
        self.assertIn("под замком", err)
        s = Stack(self.t.state, self.t.cfg)
        s.unlock(oid, "met", "done")
        self.gh = self.load_gh()
        self.gh["prs"]["301"]["state"] = "CLOSED"
        self.save_gh()
        self.assertIn("— CLOSED", self.team("merge", "add", "301", "--word", "мердж")[2])
        self.gh["prs"]["301"]["state"] = "OPEN"
        self.save_gh()
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, _out, err = self.team("merge", "drop", "301", "--reason", "владелец передумал")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.entry(301)["status"], "dropped")
        self.assertEqual(Stack(self.t.state, self.t.cfg).get(oid)["status"], "PR #301: CI green")
        self.assertEqual(json.loads(self.team("merge", "--json")[1])["entries"], [])
        self.assertEqual(
            [
                (e["pr"], e["status"], e["status_ru"])
                for e in json.loads(self.team("merge", "--json", "--all")[1])["entries"]
            ],
            [(301, "dropped", merge.STATUS_LABELS["dropped"])],
        )  # the page's words for it

    def test_a_second_runner_is_refused(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        r = merge.Rider(self.t.state, self.t.cfg)
        with r.run_lock():
            rc, _, err = self.team("merge", "run")
            self.assertEqual(rc, 1)
            self.assertIn("очередь держит другой merge run (pid %d)" % os.getpid(), err)  # noqa: UP031
            self.assertIn("работает (pid %d)" % os.getpid(), self.team("merge")[1])  # noqa: UP031
        self.assertEqual(self.entry(301)["status"], "waiting")

    def test_a_probe_of_the_lock_at_the_runners_start_refuses_nothing(self):
        import threading

        r = merge.Rider(self.t.state, self.t.cfg)
        with r.run_lock():
            pass  # the lock file is there
        fd = os.open(r.lock_path(), os.O_RDWR)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)  # the probe, in its moment
        t = threading.Timer(0.25, lambda: (fcntl.flock(fd, fcntl.LOCK_UN), os.close(fd)))
        t.start()
        try:
            with r.run_lock():
                self.assertEqual(merge.lock_pid(self.t.state), str(os.getpid()))
        finally:
            t.join()


STAND_IN = r"""
import fcntl, os, sys, time
if len(sys.argv) > 2:
    print("boom", flush=True)
    sys.exit(int(sys.argv[2]))
fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o644)
fcntl.flock(fd, fcntl.LOCK_EX)
print("stand-in rides", flush=True)
os.ftruncate(fd, 0)
os.write(fd, ("%d\n" % os.getpid()).encode())
time.sleep(60)
"""


class EnsureTest(unittest.TestCase):
    def setUp(self):
        self.t = TempState()
        self.spawned, self.procs, self.exit_code = [], [], None
        self.real_spawn = merge.SPAWN
        merge.SPAWN = self.spawn

    def tearDown(self):
        merge.SPAWN = self.real_spawn
        for p in self.procs:
            p.kill()
            p.wait()
        self.t.close()

    def spawn(self, argv, log, cwd):
        self.spawned.append((argv, log, cwd))
        extra = [] if self.exit_code is None else ["x", str(self.exit_code)]
        with open(log, "a") as out:
            p = subprocess.Popen(
                [sys.executable, "-c", STAND_IN, self.t.state.path(merge.RUN_DIR, merge.RUN_LOCK), *extra],
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=out,
            )
        self.procs.append(p)
        return p

    def team(self, *argv):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = team.main(["--state", self.t.dir, "--set", "merge.poll_s=0", *list(argv)])
        return rc, buf.getvalue(), err.getvalue()

    def put(self, n, status="waiting", **kw):
        q = merge.MergeQueue(self.t.state)
        e = dict(
            {
                "id": q.new_id(),
                "pr": n,
                "title": "PR %d" % n,  # noqa: UP031
                "branch": "b-%d" % n,  # noqa: UP031
                "worktree": "/nowhere",
                "st": None,
                "car": None,
                "status": status,
                "word": "%d — мердж" % n,  # noqa: UP031
                "added": merge.stamp(),
                "step": None,
                "log": [],
            },
            **kw,
        )
        q.data["entries"].append(e)
        q.save("add", e["id"])
        return e

    def test_a_runner_that_rides_is_left_alone(self):
        self.put(301)
        with merge.Rider(self.t.state, self.t.cfg).run_lock():
            rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual(rc, 0, err)
        self.assertIn("уже едет (pid %d): второго не запускаю" % os.getpid(), out)  # noqa: UP031
        self.assertEqual(self.spawned, [])

    def test_an_empty_queue_has_nothing_to_carry(self):
        self.put(300, status="merged", merged={"sha": "a" * 40, "ts": merge.stamp()})
        rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual((rc, out.strip()), (0, "мердж-очередь пуста: нечего везти"), err)
        self.assertEqual(self.spawned, [])
        self.assertIn("Исполнитель: не запущен, очередь пуста.", self.team("merge")[1])
        self.assertIsNone(json.loads(self.team("merge", "--json")[1])["runner_idle"])

    def test_a_dead_runners_pid_starts_one_detached_and_a_second_ensure_starts_none(self):
        self.put(301)
        self.put(302)
        os.makedirs(self.t.state.path(merge.RUN_DIR), exist_ok=True)
        with open(self.t.state.path(merge.RUN_DIR, merge.RUN_LOCK), "w") as f:
            f.write("99999999\n")  # the runner that wrote it is gone: the lock is free
        rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual(rc, 0, err)
        self.assertEqual(len(self.spawned), 1)
        argv, log, _ = self.spawned[0]
        pid = self.procs[0].pid
        self.assertEqual(log, self.t.state.path(merge.RUN_DIR, merge.RUN_LOG))
        self.assertEqual(
            argv[1:],
            [
                os.path.join(os.path.dirname(HERE), "depot2", "__main__.py"),
                "--state",
                self.t.dir,
                "--set",
                "merge.poll_s=0",
                "merge",
                "run",
            ],
        )
        self.assertIn("исполнитель не едет (в замке был pid 99999999, замок свободен), в очереди 2: запускаю", out)
        self.assertIn("исполнитель едет (pid %d); лог: %s" % (pid, log), out)  # noqa: UP031
        with open(log) as f:
            text = f.read()
        self.assertIn("merge run --ensure: start, 2 in the queue", text)
        self.assertIn("stand-in rides", text)
        rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual(rc, 0, err)
        self.assertIn("уже едет (pid %d)" % pid, out)  # noqa: UP031
        self.assertEqual(len(self.spawned), 1)
        self.assertIn("Исполнитель: работает (pid %d)." % pid, self.team("merge")[1])  # noqa: UP031
        j = json.loads(self.team("merge", "--json")[1])
        self.assertEqual((j["runner_pid"], j["runner_idle"]), (str(pid), None))

    def test_a_runner_that_exits_at_once_is_said_with_its_log(self):
        self.put(301)
        self.exit_code = 1
        rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual(rc, 1, err)
        self.assertIn("исполнитель (pid %d) вышел сразу, код 1; лог: " % self.procs[0].pid, out)  # noqa: UP031
        self.assertIn("\n  boom\n", out)

    def test_a_stopped_queue_waits_for_a_person(self):
        self.put(301, status="stopped", stop={"step": "ci", "reason": "CI red", "ts": merge.stamp()})
        self.put(302)
        rc, out, err = self.team("merge", "run", "--ensure")
        self.assertEqual(rc, 1, err)
        self.assertIn("мердж-очередь остановлена на mq-0001 #301: CI red — исполнителя не запускаю", out)
        self.assertIn("depot2 merge resume 301", out)
        self.assertEqual(self.spawned, [])
        md = self.team("merge")[1]
        self.assertIn(
            "**Очередь 2, исполнитель не едет**: остановлена на #301 — `depot2 merge resume 301` или "
            "`depot2 merge drop 301 --reason …`.",
            md,
        )
        self.assertIn(
            "исполнитель: не едет, очередь 2 остановлена на #301 — `depot2 merge resume 301`",
            merge.legend(self.t.state),
        )
        self.assertEqual(json.loads(self.team("merge", "--json")[1])["runner_idle"], {"open": 2, "stopped": 301})

    def test_the_queue_with_no_runner_says_so(self):
        self.put(301)
        md = self.team("merge")[1]
        self.assertIn("**Очередь 1, исполнитель не едет** — `depot2 merge run --ensure`.", md)
        self.assertIn("исполнитель: не едет, очередь 1 — `depot2 merge run --ensure`", merge.legend(self.t.state))
        self.assertIn("исполнитель: не едет, очередь 1", merge.report(self.t.state, self.t.cfg))
        j = json.loads(self.team("merge", "--json")[1])
        self.assertEqual((j["runner_pid"], j["runner_idle"]), (None, {"open": 1, "stopped": None}))
        self.assertEqual(self.team("merge", "run", "--ensure", "--once")[0], 1)
        self.assertEqual(self.spawned, [])


class OrderTest(MergeBase):
    state_git = True

    def test_order_each_on_top_of_the_one_before_stack_done_and_report(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, title="Первый")
        self.pr(302, "feat-b", {"b.txt": "B\n"}, title="Второй")
        self.pr(303, "feat-c", {"c.txt": "C\n"}, title="Третий")
        for n, word in ((302, "302 — мердж"), (301, "и 301"), (303, "303 тоже")):
            self.assertEqual(self.team("merge", "add", str(n), "--word", word)[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        merged = [c[2] for c in self.gh_calls("pr", "merge")]
        self.assertEqual(merged, ["302", "301", "303"])  # the order they were added
        for c in self.gh_calls("pr", "merge"):
            self.assertIn("--match-head-commit", c)
            self.assertIn("--merge", c)
        gh = self.load_gh()
        m302 = gh["prs"]["302"]["mergeCommit"]["oid"]
        m301 = gh["prs"]["301"]["mergeCommit"]["oid"]
        # 302 rode first: main was in it already, so no push; 301 got main + 302 (pushed), 303 main + 302 + 301
        self.assertEqual(
            [p["cwd"] for p in self.branch_pushes()],
            [os.path.realpath(os.path.join(self.wt, branch)) for branch in ("feat-a", "feat-c")],
        )
        self.g(self.tmp, "--git-dir", self.bare, "merge-base", "--is-ancestor", m302, "refs/heads/feat-a")
        self.g(self.tmp, "--git-dir", self.bare, "merge-base", "--is-ancestor", m301, "refs/heads/feat-c")
        self.assertIn(
            "Merge origin/main (",
            self.g(self.tmp, "--git-dir", self.bare, "log", "-1", "--format=%s", "refs/heads/feat-a"),
        )
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", "main:a.txt"), "A")
        self.assertEqual([e["status"] for e in self.q().entries()], ["merged"] * 3)
        # stack done by itself, --car merged, with the owner's word
        s = Stack(self.t.state, self.t.cfg)
        self.assertEqual(s.objects(), [])
        rows = [h for h in s.history() if h["event"] == "done"]
        self.assertEqual(
            [(h["object"], h["outcome"]) for h in rows],
            [("st-0002", "merged"), ("st-0001", "merged"), ("st-0003", "merged")],
        )
        self.assertIn(f"слит #302 как {m302[:7]} (mq-0001; слово владельца: «302 — мердж»)", rows[0]["reason"])
        self.assertTrue(Tracks(self.t.state, self.t.cfg).pr_merged(302))
        e = self.entry(301)
        self.assertEqual(e["merged"]["sha"], m301)
        self.assertEqual(
            e["deploy"], {"run": e["deploy"]["run"], "conclusion": "success", "deploy_job": "success", "site": "200"}
        )
        self.assertEqual(e["smoke"], {"ok": True, "summary": "checks 1/1 ok"})
        self.assertEqual(e["usage"]["lines"], [e["usage"]["plugins"][0]["line"]])  # the example plugin's after_merge
        self.assertTrue(e["usage"]["lines"][0].startswith("finished at "))
        self.assertIn("== готово: #303", out)
        self.assertIn("origin/main уже в feat-b: его голова остаётся", out)
        self.assertIn("главный клон → {}".format(self.bare_head("refs/heads/main")[:7]), out)
        # the report, for the owner
        rc, rep, _ = self.team("merge", "report", "--last", "2")
        self.assertEqual(rc, 0)
        self.assertIn(f"#301 Первый — смерджен {m301[:7]}", rep)
        self.assertIn("#303 Третий — смерджен", rep)
        self.assertNotIn("#302", rep)
        self.assertIn("выкатка: CI/CD success, деплой success, сайт 200", rep)
        self.assertIn("smoke: ок — checks 1/1 ok", rep)
        self.assertIn("после мерджа: finished at ", rep)
        self.assertIn("слово владельца: «303 тоже»", rep)
        self.assertIn("Очередь: пусто", rep)
        self.assertIn("Последний мердж: #303", self.team("merge")[1])
        # the state's git has every change: nothing left uncommitted, the merges in its log
        self.assertEqual(
            sh(self.t.dir, self.git_bin, "status", "--porcelain", "--", merge.FILE, merge.HISTORY, "stack.json"), ""
        )
        self.assertIn("team: merge mq-0003 #303 merged", audit_messages(self.t.state))


class RideTest(MergeBase):
    def test_main_adds_nothing_keeps_the_green_head_no_push(self):
        self.pr(301, "feat-a", {"a.txt": "A2\n", "d.txt": "d\n"})
        head = self.bare_head("refs/heads/feat-a")
        self.main_commit({"a.txt": "A2\n"})  # main gets the same change: merged in, nothing changes
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("main ничего не добавляет в feat-a: его голова остаётся", out)
        self.assertEqual(self.branch_pushes(), [])
        self.assertEqual(self.entry(301)["trial"]["sha"], head)  # its full run: on its trial, its head as it is
        self.assertEqual(self.bare_head("refs/heads/feat-a"), head)
        self.assertEqual(
            self.g(self.clone, "rev-parse", "refs/heads/feat-a"), head
        )  # (its worktree went after the merge)
        ci = [c for c in self.gh_calls("run", "list") if "feat-a" in c]
        self.assertTrue(ci and all(c[c.index("--commit") + 1] == head for c in ci))
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_failure_stops_the_queue_until_resume_or_drop(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.ci(feat_a=["in_progress", "failure", "success"])
        self.team("merge", "add", "301", "--word", "301 — мердж")
        self.team("merge", "add", "302", "--word", "302 — мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("СТОП: CI feat-a @ ", out)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "ci"))
        self.assertEqual(self.entry(302)["status"], "waiting")
        self.assertEqual(self.gh_calls("pr", "merge"), [])  # 302 never rode
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn("мердж-очередь остановлена на mq-0001 #301", out)
        md = self.team("stack", "--md")[1]
        self.assertRegex(
            md,
            r"\| М1 \| мердж \| st-0001 PR 301 \| P5 \| feat-a / PR #301 \| остановлен \(шаг «CI на голове и пробе», ",
        )
        self.assertIn("| М2 | мердж | st-0002 PR 302 | P5 | feat-b / PR #302 | ждёт |", md)
        self.assertIn("- #301 остановлен (шаг «CI на голове и пробе»", self.team("merge", "report")[1])
        # resume: the same PR from the start; its CI is green the second time
        rc, out, err = self.team("merge", "resume", "--reason", "перезапустил тест")
        self.assertEqual(rc, 0, err)
        self.assertIn("mq-0001 #301 снова ждёт, с начала", out)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301", "302"])

    def test_drop_of_the_stopped_one_lets_the_queue_go_on(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.ci(feat_a=["failure"])
        self.team("merge", "add", "301", "--word", "мердж 301")
        self.team("merge", "add", "302", "--word", "мердж 302")
        self.assertEqual(self.team("merge", "run")[0], 1)
        self.assertEqual(self.team("merge", "drop", "301", "--reason", "чинить в ветке")[0], 0)
        self.assertEqual(Stack(self.t.state, self.t.cfg).get("st-0001")["status"], "PR #301: CI green")
        self.assertEqual(self.team("merge", "run")[0], 0)
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["302"])
        self.assertEqual(self.entry(301)["status"], "dropped")

    def test_a_pr_dropped_after_its_merge_is_in_no_view_of_the_merges(self):
        """Merged, its deploy failed, resumed, then dropped: `merge report`, its --json and the last merge show it alike
        while it is watched and leave it out alike once it is dropped.
        """
        self.pr(301, "feat-a", {"a.txt": "A\n"}, title="Первый")
        self.pr(302, "feat-b", {"b.txt": "B\n"}, title="Второй")
        self.ci(main=["failure", "success"])
        self.team("merge", "add", "301", "--word", "мердж 301")
        self.team("merge", "add", "302", "--word", "мердж 302")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"], bool(e["merged"]["sha"])), ("stopped", "deploy", True))
        self.assertIn("#301 Первый — смерджен", self.team("merge", "report")[1])  # merged and stopped: still a merge
        self.assertEqual(self.team("merge", "resume", "--reason", "try the deploy again")[0], 0)
        self.assertEqual((self.entry(301)["status"], self.entry(301)["step"]), ("waiting", "deploy"))
        md = self.team("merge", "report")[1]  # waits again for its deploy: still a merge, in every view
        self.assertIn("#301 Первый — смерджен", md)
        self.assertIn("сейчас: ждёт (с шага", md)
        self.assertEqual([x["pr"] for x in json.loads(self.team("merge", "report", "--json")[1])], [301])
        rc, out, err = self.team("merge", "drop", "301", "--reason", "the deploy rides with the next merge")
        self.assertEqual(rc, 0, err)
        self.assertIn("заметка: #301 уже влит", out)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([self.entry(n)["status"] for n in (301, 302)], ["dropped", "merged"])
        self.assertTrue(self.entry(301)["merged"]["sha"])  # merged, then dropped
        md = self.team("merge", "report", "--last", "5")[1]
        self.assertIn("#302 Второй — смерджен", md)
        self.assertNotIn("#301", md)
        js = json.loads(self.team("merge", "report", "--last", "5", "--json")[1])
        self.assertEqual([x["pr"] for x in js], [302])
        self.assertEqual([x["pr"] for x in merge.report_json(self.t.state, last=5)], [302])  # what the web tab reads
        self.assertEqual(json.loads(self.team("merge", "--json")[1])["last_merged"]["pr"], 302)

    def test_github_not_starting_a_job_is_a_wait_with_a_rerun(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.ci(feat_a=["never_started!", "success"], main=["stuck", "success"])
        self.sets.append("merge.github_wait_max_min=60")  # main's stuck job gets a runner on the next poll
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(
            "ждём GitHub: GitHub не запустил задание «Lint and typecheck» (queued), прогон failure (не провал)",
            out,
        )
        self.assertEqual(len(self.gh_calls("run", "rerun")), 1)  # the timer (0 min here)
        self.assertIn("ждём GitHub: задание «Test and build» в очереди 60+ мин, раннера нет", out)  # main's: no runner
        self.assertIn("GitHub вернулся: задание «Test and build»", out)
        self.assertNotIn("СТОП", out)
        events = [h["event"] for h in self.q().history()]
        self.assertEqual(events.count("github"), 2)
        self.assertIn("rerun", events)
        self.assertNotIn("stop", events)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_waiting_for_github_past_the_ceiling_leaves_it_waiting_then_merge_rerun(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.ci(main=["never_started!", "success"])
        self.sets.append("merge.github_rerun_after_min=null")  # rerun by hand only
        self.team("merge", "add", "301", "--word", "мердж")
        self.team("merge", "add", "302", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 3, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["step"]), ("github", "deploy"))
        self.assertTrue(e["merged"]["sha"])
        self.assertIn("«Deploy» (queued)", e["github"]["reason"])
        self.assertIsNone(self.q().stopped())  # not a stop
        self.assertIn("Последний мердж: #301 {} (".format(e["merged"]["sha"][:7]), self.team("merge")[1])
        self.assertIn("; сейчас: ждёт GitHub; копия удалена (", self.team("merge")[1])
        self.assertIn("| Мердж-очередь | ждёт GitHub 1, ждёт 1 |", self.team("queues", "--md")[1])
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])
        self.assertRegex(
            self.team("stack", "--md")[1],
            r"\| М1 \| мердж \| PR #301 PR 301 \| — \| feat-a / PR #301 \| ждёт GitHub "
            r"\(шаг «CI/CD main, выкатка, сайт»\): GitHub не запустил",
        )
        rc, out, err = self.team("merge", "rerun", "301")
        self.assertEqual(rc, 0, err)
        self.assertIn("gh run rerun 9", out)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([self.entry(n)["status"] for n in (301, 302)], ["merged", "merged"])

    def wait_for_github(self):
        """#301 merged, its deploy left waiting for GitHub (the ceiling is 0 min): the runner leaves."""
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.ci(main=["never_started!"])
        self.sets.append("merge.github_rerun_after_min=null")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual((rc, self.entry(301)["status"]), (3, "github"), out + err)
        return out

    def github_waits(self):
        return [h for h in self.q().history() if h["event"] == "github"]

    def test_a_wait_for_github_read_in_another_language_is_the_same_wait(self):
        os.environ["DEPOT2_LANG"] = "en"
        out = self.wait_for_github()
        self.assertIn("waiting for GitHub: GitHub did not start the job «Deploy» (queued)", out)
        g = self.entry(301)["github"]
        self.assertEqual(g["code"], "not_started:failure:Deploy")
        self.assertIn("did not start", g["reason"])
        os.environ["DEPOT2_LANG"] = "ru"
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 3, out + err)
        self.assertNotIn("ждём GitHub:", out)  # the same wait: not said again, nor written
        self.assertIn("ждём GitHub с ", out)  # the runner leaves it waiting
        self.assertEqual(len(self.github_waits()), 1)
        self.assertEqual(self.entry(301)["github"], g)

    def test_an_older_wait_kept_with_no_code_is_read_by_its_text(self):
        self.wait_for_github()
        with merge.Rider(self.t.state, self.t.cfg).edit() as q:  # as an older depot kept it: the reason alone
            e = q.get(301)
            del e["github"]["code"]
            q.save("edited", e["id"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 3, out + err)
        self.assertNotIn("ждём GitHub:", out)
        self.assertEqual(len(self.github_waits()), 1)
        self.assertNotIn("code", self.entry(301)["github"])

    def test_a_queued_job_waiting_longer_is_the_same_wait(self):
        self.assertEqual(
            merge.classify(
                [{"databaseId": 1, "status": "in_progress"}],
                lambda rid: [{"name": "Test", "status": "queued", "created_at": "2025-11-11T23:00:00Z"}],
                1762905600.0,
                15,
            )[4],
            "stuck:Test",
        )
        self.assertEqual(merge.wait_code("fallback", "ci"), "fallback:ci")


PRIMARY = '["self-hosted","primary"]'
THE_SPARE = '["self-hosted","spare"]'


def runner(name, status, *labels):
    return {
        "name": name,
        "status": status,
        "busy": False,
        "labels": [{"name": x, "type": "custom"} for x in ("self-hosted", "Linux", "X64", *labels)],
    }


HOLDER = r"""
import fcntl, os, sys, time
fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT, 0o644)
try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    print("busy", flush=True)
    sys.exit(1)
print("holds", flush=True)
time.sleep(float(sys.argv[2]))
"""


class BusyLockTest(MergeBase):
    """Another depot2 holds the state's lock while the runner rides: the runner's next write waits for it."""

    def hold_at_the_first_sleep(self, seconds):
        """At the runner's first sleep (its poll of the CI) another process takes the state's lock for `seconds`;
        the runner's next write («CI green») finds it held.
        """
        holders = []
        sleep = merge.SLEEP

        def sleep_then_hold(s):
            if not holders:
                p = subprocess.Popen(
                    [sys.executable, "-c", HOLDER, self.t.state.path(".lock"), str(seconds)],
                    stdout=subprocess.PIPE,
                    universal_newlines=True,
                )
                holders.append(p)
                self.assertEqual(p.stdout.readline().strip(), "holds")
            sleep(s)

        merge.SLEEP = sleep_then_hold
        return holders

    def wait_for(self, holders):
        for p in holders:
            p.wait()
            p.stdout.close()

    def test_a_lock_held_15_s_by_another_process_the_runner_waits_and_rides_on(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.ci(feat_a=["in_progress", "success"])
        self.team("merge", "add", "301", "--word", "мердж")
        holders = self.hold_at_the_first_sleep(15)
        try:
            rc, out, err = self.team("merge", "run")
        finally:
            self.wait_for(holders)
        self.assertEqual(len(holders), 1)
        self.assertEqual(rc, 0, out + err)
        self.assertIn(
            "замок состояния (%s) держит другой depot2: исполнитель ждёт его до 1800 с "  # noqa: UP031
            "(merge.lock_wait_s)" % self.t.state.path(".lock"),
            out,
        )
        waited = re.search(r"замок состояния свободен через (\d+) с: исполнитель едет дальше", out)
        self.assertTrue(waited, out)
        self.assertGreaterEqual(int(waited.group(1)), 10)  # past the 10 s a command waits, which the runner left at
        self.assertLess(out.index("держит другой depot2"), out.index("CI зелёный на feat-a"))
        self.assertEqual(self.entry(301)["status"], "merged")
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])

    def test_past_merge_lock_wait_s_the_runner_leaves_and_the_next_run_goes_on_from_its_step(self):
        self.sets.append("merge.lock_wait_s=1")
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.ci(feat_a=["in_progress", "success"])
        self.team("merge", "add", "301", "--word", "мердж")
        holders = self.hold_at_the_first_sleep(4)
        try:
            rc, out, err = self.team("merge", "run")
            self.assertEqual(rc, 1, out + err)
            self.assertIn(
                "другой depot2 держит %s дольше 1 с, ничего не записано" % self.t.state.path(".lock"),  # noqa: UP031
                err,
            )
            self.assertRegex(
                out,
                r"замок состояния всё ещё занят через \d+ с: исполнитель уходит; `depot2 merge run "
                r"--ensure` продолжит с того же шага",
            )
            e = self.entry(301)
            self.assertEqual((e["status"], e["step"]), ("riding", "ci"))
            self.assertEqual(self.gh_calls("pr", "merge"), [])
        finally:
            self.wait_for(holders)
        self.assertIn("**Очередь 1, исполнитель не едет** — `depot2 merge run --ensure`.", self.team("merge")[1])
        rc, out, err = self.team("merge", "run")  # the lock is free: on from the same step
        self.assertEqual(rc, 0, out + err)
        self.assertNotIn("== #301", out)  # not started again: it rode on from its step
        self.assertIn("CI зелёный на feat-a", out)
        self.assertEqual(self.entry(301)["status"], "merged")
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])


class CdRunnerTest(MergeBase):
    def setUp(self):
        super().setUp()
        self.sets += ["repo=test-owner/no-such-repo", "merge.github_wait_max_min=60"]
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")

    def runners(self, primary, spare_1="online", **extra):
        self.gh = self.load_gh()
        self.gh["runners"] = [runner("primary-ci-%d" % i, primary, "project-ci", "primary") for i in (1, 2, 3)] + [  # noqa: UP031
            runner("spare-1", spare_1, "spare", "project-ci")
        ]
        self.gh["variables"] = {"CD_RUNNER": PRIMARY}
        self.gh.update(extra)
        self.save_gh()

    def changes(self):
        """The calls that change GitHub's side, in order: the variable, the cancel, the rerun."""
        return [c for c in self.gh_calls() if c[:2] in (["variable", "set"], ["run", "cancel"], ["run", "rerun"])]

    def test_primary_online_nothing_changes(self):
        self.runners("online")
        self.ci(main=["deploy_stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("ждём GitHub: задание «Deploy» в очереди 20+ мин, раннера нет", out)
        self.assertEqual(
            len(
                self.gh_calls(
                    "api", "--paginate", "--slurp", "repos/test-owner/no-such-repo/actions/runners?per_page=100"
                )
            ),
            1,
        )
        self.assertEqual(self.changes(), [])
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY})
        e = self.entry(301)
        self.assertEqual((e["status"], e.get("cd_runner")), ("merged", None))
        self.assertEqual(e["deploy"]["deploy_job"], "success")
        self.assertNotIn("CD_RUNNER", self.team("merge", "report")[1])

    def test_no_runner_online_at_all_nothing_changes(self):
        self.runners("offline", spare_1="offline")
        self.ci(main=["deploy_stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("нет раннера primary в сети, и spare тоже нет: выкатка ждёт", out)
        self.assertEqual(self.changes(), [])
        self.assertIsNone(self.entry(301).get("cd_runner"))

    def test_primary_offline_the_deploy_goes_to_spare_and_the_variable_comes_back(self):
        self.runners("offline", cancel_lag=1)  # the first run list after the cancel still shows it queued
        self.ci(main=["deploy_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        rid = str(e["deploy"]["run"])
        ch = self.changes()
        self.assertEqual(
            [c[:3] for c in ch],
            [
                ["variable", "set", "CD_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],
                ["variable", "set", "CD_RUNNER"],
            ],
        )
        self.assertEqual([c[c.index("--body") + 1] for c in ch if c[0] == "variable"], [THE_SPARE, PRIMARY])
        self.assertIn("--failed", ch[2])
        self.assertTrue(all(c[c.index("-R") + 1] == "test-owner/no-such-repo" for c in ch))
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY})
        self.assertIn(
            f"нет раннера primary в сети, «Deploy» в очереди 20+ мин: CD_RUNNER → {THE_SPARE} (spare-1), "
            f"gh run cancel {rid}, затем rerun --failed",
            out,
        )
        self.assertIn(f"CD_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 2: success)", out)
        self.assertNotIn("СТОП", out)
        fb = e["cd_runner"]
        self.assertEqual(
            (fb["run"], fb["attempt"], fb["to"], fb["back_to"], fb["spare"]),
            (int(rid), 1, ["self-hosted", "spare"], ["self-hosted", "primary"], ["spare-1"]),
        )
        self.assertTrue(fb["back"] and fb["rerun"])
        self.assertEqual((e["status"], e["deploy"]["deploy_job"], e["deploy"]["site"]), ("merged", "success", "200"))
        self.assertIn("cd_runner_back", [h["event"] for h in self.q().history()])
        line = (
            "  CD_RUNNER: primary не в сети, «Deploy» ждал 20+ мин → выкатка на spare "
            f"(прогон {rid}: отмена, перезапуск упавших); CD_RUNNER снова {PRIMARY} ("
        )
        rep = self.team("merge", "report")[1]
        self.assertEqual(next(ln for ln in rep.splitlines() if "CD_RUNNER" in ln)[: len(line)], line)
        self.assertLess(rep.index("CD_RUNNER:"), rep.index("после мерджа"))
        self.assertIn(line.strip(), out)  # the ride's own report too

    def test_a_flip_back_github_refuses_is_said_with_the_command(self):
        self.runners("offline", variable_refuse_after=1)
        self.ci(main=["deploy_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": THE_SPARE})
        self.assertIn(
            "gh variable set CD_RUNNER отклонён (HTTP 403: Resource not accessible by integration): верните "
            f"руками: gh variable set CD_RUNNER --body '{PRIMARY}' -R test-owner/no-such-repo",
            out,
        )
        self.assertIn("CD_RUNNER НЕ вернулся (HTTP 403", self.team("merge", "report")[1])

    def test_a_refused_cancel_sets_the_variable_back_at_once(self):
        self.runners("offline", cancel_refuse=True)
        self.ci(main=["deploy_stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([c[c.index("--body") + 1] for c in self.changes() if c[0] == "variable"], [THE_SPARE, PRIMARY])
        self.assertEqual(self.gh_calls("run", "rerun"), [])
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY})
        self.assertIn(
            "не прошла (HTTP 500: cancel refused), выкатка ждала primary; CD_RUNNER снова",
            self.team("merge", "report")[1],
        )

    def test_a_refused_variable_is_one_try_and_the_deploy_waits(self):
        self.runners("offline", variable_refuse_after=0)
        self.ci(main=["deploy_stuck", "deploy_stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(self.gh_calls("variable", "set")), 1)  # not one per poll
        self.assertEqual((self.gh_calls("run", "cancel"), self.gh_calls("run", "rerun")), ([], []))
        self.assertEqual(out.count("gh variable set CD_RUNNER отклонён (HTTP 403"), 1)
        self.assertNotIn("затем rerun --failed", out)  # the switch is said only once the variable changed
        self.assertIn(f"сменить CD_RUNNER на {THE_SPARE} не удалось (HTTP 403", self.team("merge", "report")[1])

    def test_the_runner_leaving_mid_fallback_the_next_run_sets_it_back(self):
        self.runners("offline", cancel_lag=1)
        self.ci(main=["deploy_stuck!", "success"])
        self.sets.append("merge.github_wait_max_min=0")  # the poll after the cancel (not landed yet): the runner leaves
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 3, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["step"]), ("github", "deploy"))
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": THE_SPARE})
        self.assertIn(
            f"CD_RUNNER пока {THE_SPARE}: вернётся на {PRIMARY}, когда прогон закончится",
            self.team("merge", "report")[1],
        )
        self.assertEqual(
            merge.fallback_notes(e),
            [
                "заметка: CD_RUNNER всё ещё {} (запасной раннер, выкатка, прогон {}): когда этот прогон кончится, "
                "gh variable set CD_RUNNER --body '{}' -R test-owner/no-such-repo".format(
                    THE_SPARE, e["cd_runner"]["run"], PRIMARY
                )
            ],
        )
        rc, out, err = self.team("merge", "run")  # goes on from the deploy: the cancel landed, the rerun, back
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY})
        self.assertEqual((len(self.gh_calls("run", "cancel")), len(self.gh_calls("run", "rerun"))), (1, 1))
        self.assertEqual(self.entry(301)["status"], "merged")


class CiRunnerTest(MergeBase):
    def setUp(self):
        super().setUp()
        self.sets += ["repo=test-owner/no-such-repo", "merge.github_wait_max_min=60"]
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")

    changes = CdRunnerTest.changes

    def runners(self, primary, spare_1="online", **extra):
        CdRunnerTest.runners(self, primary, spare_1, **extra)
        self.gh["variables"] = {"CD_RUNNER": PRIMARY, "CI_RUNNER": PRIMARY}
        self.save_gh()

    def test_primary_online_the_branch_waits_for_it(self):
        self.runners("online")
        self.ci(feat_a=["ci_stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("ждём GitHub: задание «Test and build» в очереди 20+ мин, раннера нет", out)
        self.assertEqual(self.changes(), [])
        e = self.entry(301)
        self.assertEqual((e["status"], e.get("ci_runner")), ("merged", None))

    def test_primary_offline_the_branchs_ci_goes_to_spare_and_comes_back(self):
        self.runners("offline", cancel_lag=1)
        self.ci(feat_a=["ci_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        fb = e["ci_runner"]
        rid = str(fb["run"])
        ch = self.changes()
        self.assertEqual(
            [c[:3] for c in ch],
            [
                ["variable", "set", "CI_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],
                ["variable", "set", "CI_RUNNER"],
            ],
        )
        self.assertEqual([c[c.index("--body") + 1] for c in ch if c[0] == "variable"], [THE_SPARE, PRIMARY])
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY, "CI_RUNNER": PRIMARY})
        self.assertIn(
            f"нет раннера primary в сети, «Test and build» в очереди 20+ мин: CI_RUNNER → {THE_SPARE} (spare-1), "
            f"gh run cancel {rid}, затем rerun --failed",
            out,
        )
        self.assertIn(f"gh run rerun {rid} --failed (CI на spare", out)
        self.assertIn(f"CI_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 2: success)", out)
        self.assertEqual(
            (fb["var"], fb["job"], fb["to"], fb["back_to"]),
            ("CI_RUNNER", "Test and build", ["self-hosted", "spare"], ["self-hosted", "primary"]),
        )
        self.assertTrue(fb["back"] and fb["rerun"])
        self.assertIsNone(e.get("cd_runner"))
        self.assertEqual(e["status"], "merged")
        self.assertIn("ci_runner_back", [h["event"] for h in self.q().history()])
        line = (
            "  CI_RUNNER: primary не в сети, «Test and build» ждал 20+ мин → CI на spare "
            f"(прогон {rid}: отмена, перезапуск упавших); CI_RUNNER снова {PRIMARY} ("
        )
        rep = self.team("merge", "report")[1]
        self.assertEqual(next(ln for ln in rep.splitlines() if "CI_RUNNER" in ln)[: len(line)], line)

    def test_mains_test_job_stuck_goes_to_spare_in_the_deploy_step(self):
        self.runners("offline")
        self.ci(main=["ci_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["deploy"]["deploy_job"]), ("merged", "success"))
        self.assertEqual(e["ci_runner"]["run"], e["deploy"]["run"])
        self.assertIsNone(e.get("cd_runner"))
        self.assertEqual([c[c.index("--body") + 1] for c in self.changes() if c[0] == "variable"], [THE_SPARE, PRIMARY])
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY, "CI_RUNNER": PRIMARY})

    def test_a_fallback_for_the_branchs_run_and_one_for_mains(self):
        self.runners("offline")
        self.ci(feat_a=["ci_stuck!", "success"], main=["ci_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual(e["ci_runner"]["run"], e["deploy"]["run"])  # main's run: the branch's one was another
        self.assertEqual(len(self.gh_calls("run", "cancel")), 2)
        self.assertEqual(
            [c[c.index("--body") + 1] for c in self.changes() if c[0] == "variable"],
            [THE_SPARE, PRIMARY, THE_SPARE, PRIMARY],
        )

    def test_one_run_takes_cis_fallback_then_the_deploys_each_variable_back_after_its_attempt(self):
        self.runners("offline")
        self.ci(main=["ci_stuck!", "deploy_stuck!", "success"])  # attempt 1: CI waits; attempt 2: the deploy waits
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        rid = str(e["deploy"]["run"])
        ch = self.changes()
        self.assertEqual(
            [c[:3] for c in ch],
            [
                ["variable", "set", "CI_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],  # attempt 2: CI on the spare, then the deploy waits for the primary
                ["variable", "set", "CD_RUNNER"],
                ["run", "cancel", rid],
                ["variable", "set", "CI_RUNNER"],  # attempt 2 over (cancelled): CI's variable back
                ["run", "rerun", rid],  # attempt 3: the deploy on the spare
                ["variable", "set", "CD_RUNNER"],
            ],
        )
        self.assertEqual(
            [(c[2], c[c.index("--body") + 1]) for c in ch if c[0] == "variable"],
            [("CI_RUNNER", THE_SPARE), ("CD_RUNNER", THE_SPARE), ("CI_RUNNER", PRIMARY), ("CD_RUNNER", PRIMARY)],
        )
        ci, cd = e["ci_runner"], e["cd_runner"]
        self.assertEqual((ci["run"], ci["attempt"], cd["run"], cd["attempt"]), (int(rid), 1, int(rid), 2))
        self.assertTrue(ci["back"] and cd["back"])
        self.assertIn(f"CI_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 2: cancelled)", out)
        self.assertIn(f"CD_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 3: success)", out)
        self.assertEqual(self.load_gh()["variables"], {"CD_RUNNER": PRIMARY, "CI_RUNNER": PRIMARY})
        self.assertEqual((e["status"], e["deploy"]["deploy_job"]), ("merged", "success"))

    def test_a_cd_job_besides_the_deploy_waits_while_cd_fallback_names_no_jobs(self):
        self.runners("offline")
        self.ci(main=["gate_stuck", "success"])
        rc, out, err = self.team("merge", "run")  # cd_fallback names no jobs: the deploy job alone is watched
        self.assertEqual(rc, 0, out + err)
        self.assertIn("ждём GitHub: задание «Deploy gate» в очереди 20+ мин, раннера нет", out)
        self.assertEqual(self.changes(), [])
        self.assertIsNone(self.entry(301).get("cd_runner"))

    def test_a_cd_job_named_in_cd_fallback_goes_to_the_spare(self):
        cd = {"var": "CD_RUNNER", "main": ["self-hosted", "primary"], "fallback": ["self-hosted", "spare"]}
        self.sets.append("merge.cd_fallback=" + json.dumps(dict(cd, jobs=["Deploy gate", "Deploy"])))
        self.runners("offline")
        self.ci(main=["gate_stuck!", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        rid = str(e["deploy"]["run"])
        self.assertEqual(
            [(c[:3], c[c.index("--body") + 1] if "--body" in c else None) for c in self.changes()],
            [
                (["variable", "set", "CD_RUNNER"], THE_SPARE),
                (["run", "cancel", rid], None),
                (["run", "rerun", rid], None),
                (["variable", "set", "CD_RUNNER"], PRIMARY),
            ],
        )
        self.assertEqual((e["cd_runner"]["job"], e["status"]), ("Deploy gate", "merged"))

    def spare_fails_on_the_network(self, script):
        """The run's attempt 2 on the spare fails (a network flake): the queue reruns its failed job."""
        self.runners("offline")
        self.ci(feat_a=script)
        self.gh = self.load_gh()
        self.gh["failed_log"] = {"feat-a": "Test and build\tSet up job\tCould not resolve host: github.com\n"}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        return out

    def test_a_rerun_of_the_spares_failed_job_waiting_for_the_primary_goes_to_the_spare_again(self):
        out = self.spare_fails_on_the_network(["ci_stuck!", "failure!", "ci_stuck!", "success"])
        e = self.entry(301)
        fb = e["ci_runner"]
        rid = str(fb["run"])
        ch = self.changes()
        self.assertEqual(
            [c[:3] for c in ch],
            [
                ["variable", "set", "CI_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],  # attempt 2, on the spare: failed
                ["variable", "set", "CI_RUNNER"],
                ["run", "rerun", rid],  # the queue's rerun of the failed job: attempt 3 waits for the primary
                ["variable", "set", "CI_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],  # attempt 4, on the spare again
                ["variable", "set", "CI_RUNNER"],
            ],
        )
        self.assertEqual(
            [c[c.index("--body") + 1] for c in ch if c[0] == "variable"], [THE_SPARE, PRIMARY, THE_SPARE, PRIMARY]
        )
        self.assertIn(f"CI_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 2: failure)", out)
        self.assertIn(f"CI_RUNNER → снова {PRIMARY} (прогон {rid}, попытка 4: success)", out)
        self.assertEqual((fb["attempt"], fb["n"]), (3, 2))
        self.assertTrue(fb["back"])
        self.assertEqual(self.load_gh()["variables"]["CI_RUNNER"], PRIMARY)
        self.assertEqual(e["status"], "merged")

    def test_past_fallback_attempts_max_the_rerun_waits_for_the_primary(self):
        self.sets.append("merge.fallback_attempts_max=1")
        out = self.spare_fails_on_the_network(["ci_stuck!", "failure!", "ci_stuck", "success"])
        fb = self.entry(301)["ci_runner"]
        rid = str(fb["run"])
        self.assertEqual(
            [c[:3] for c in self.changes()],
            [
                ["variable", "set", "CI_RUNNER"],
                ["run", "cancel", rid],
                ["run", "rerun", rid],
                ["variable", "set", "CI_RUNNER"],
                ["run", "rerun", rid],  # attempt 3 waits for the primary, which comes back
            ],
        )
        self.assertEqual(
            out.count(
                f"попыток прогона {rid} на запасном: 1 (merge.fallback_attempts_max): его следующая, CI, ждёт primary"
            ),
            1,
        )
        self.assertEqual((fb["attempt"], fb["n"]), (1, 1))
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_a_job_for_other_labels_is_not_moved(self):
        self.runners("offline")
        self.ci(feat_a=["stuck", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.changes(), [])
        self.assertIsNone(self.entry(301).get("ci_runner"))


class ConflictTest(MergeBase):
    def setUp(self):
        super().setUp()
        self.pr(301, "feat-a", {"a.txt": "branch\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.main_commit({"a.txt": "main\n"})
        self.ours = self.bare_head("refs/heads/feat-a:a.txt")
        self.theirs = self.bare_head("refs/heads/main:a.txt")
        self.team("merge", "add", "301", "--word", "мердж")
        self.team("merge", "add", "302", "--word", "мердж")
        self.wt_a = os.path.join(self.wt, "feat-a")

    def test_a_conflict_with_no_prepared_resolution_stops(self):
        head = self.g(self.wt_a, "rev-parse", "HEAD")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn(
            f"СТОП: нет готового разрешения для a.txt ({self.ours[:12]} / {self.theirs[:12]}): depot2 merge resolve add a.txt --ours {self.ours} --theirs {self.theirs}",
            out,
        )
        # the sync mode takes the branch as it is at the resume
        self.assertIn("очередь остановлена: после исправления `depot2 merge resume 301`", out)
        self.assertEqual(self.g(self.wt_a, "rev-parse", "HEAD"), head)  # the merge was aborted
        self.assertEqual(self.g(self.wt_a, "status", "--porcelain"), "")
        self.assertFalse(
            os.path.exists(os.path.join(self.wt_a, ".git"))
            and os.path.exists(self.g(self.wt_a, "rev-parse", "--git-path", "MERGE_HEAD"))
        )
        self.assertEqual(self.pushes(), [])
        self.assertEqual(self.gh_calls("pr", "merge"), [])
        self.assertEqual(self.entry(302)["status"], "waiting")
        self.assertFalse(os.path.exists(self.marker))

    def test_a_prepared_resolution_by_the_blobs_is_applied(self):
        f = os.path.join(self.tmp, "a.resolved")
        with open(f, "w") as fh:
            fh.write("<<<<<<< ours\nbranch\n=======\nmain\n>>>>>>> theirs\n")
        rc, _, err = self.team(
            "merge", "resolve", "add", "a.txt", "--ours", self.ours, "--theirs", self.theirs, "--from", f
        )
        self.assertEqual(rc, 1)
        self.assertIn("маркеры конфликта", err)
        rc, _, err = self.team(
            "merge", "resolve", "add", "a.txt", "--ours", self.ours[:12], "--theirs", self.theirs, "--from", f
        )
        self.assertIn("полный id блоба", err)
        with open(f, "w") as fh:
            fh.write("branch and main\n")
        rc, out, err = self.team(
            "merge",
            "resolve",
            "add",
            "a.txt",
            "--ours",
            self.ours,
            "--theirs",
            self.theirs,
            "--from",
            f,
            "--note",
            "both lines kept",
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("добавлено заготовленное разрешение для a.txt", out)
        key = f"{merge.RES_DIR}/{self.ours}-{self.theirs}"
        self.assertEqual(self.t.state.texts.read(key), "branch and main\n")  # UTF-8: a text, no file
        self.assertFalse(os.path.exists(self.t.state.path(key)))
        self.assertIn("a.txt", self.team("merge", "resolve", "list")[1])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("a.txt разрешён по готовому разрешению", out)
        with open(self.marker) as fh:
            self.assertEqual(fh.read(), "checked\n")  # the checks ran after the resolution
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", "main:a.txt"), "branch and main")
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301", "302"])
        rc, out, err = self.team("merge", "resolve", "drop", self.ours[:16], "--reason", "landed")
        self.assertEqual(rc, 0, err)
        self.assertEqual(merge.Resolutions(self.t.state).items(), [])
        self.assertFalse(os.path.exists(self.t.state.path(merge.RES_DIR, f"{self.ours}-{self.theirs}")))

    def blob(self, spec):
        return subprocess.run(
            [self.git_bin, "--git-dir", self.bare, "cat-file", "blob", spec], capture_output=True, check=True
        ).stdout

    def resolve_and_ride(self, body):
        """a.txt's resolution with these bytes added, the queue's ride → the bytes main's a.txt has after it."""
        f = os.path.join(self.tmp, "a.resolved")
        with open(f, "wb") as fh:
            fh.write(body)
        rc, _out, err = self.team(
            "merge", "resolve", "add", "a.txt", "--ours", self.ours, "--theirs", self.theirs, "--from", f
        )
        self.assertEqual(rc, 0, err)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        return self.blob("main:a.txt")

    def test_a_utf8_resolution_is_a_text_and_goes_in_byte_for_byte(self):
        body = "\ufeffbranch\r\nи main\r\n".encode()  # a BOM and CRLF: kept as they are
        self.assertEqual(self.resolve_and_ride(body), body)
        key = f"{merge.RES_DIR}/{self.ours}-{self.theirs}"
        self.assertEqual(self.t.state.texts.read(key).encode(), body)
        self.assertEqual(self.t.state.texts.head(key)["kind"], "resolution")
        self.assertFalse(os.path.exists(self.t.state.path(key)))

    def test_a_resolution_that_is_no_text_stays_a_file_and_goes_in_byte_for_byte(self):
        from depot2 import migrate
        from depot2.store import State

        body = b"\x89PNG\r\n\x1a\n\x00\xff branch and main\n"
        self.assertEqual(self.resolve_and_ride(body), body)
        key = f"{merge.RES_DIR}/{self.ours}-{self.theirs}"
        with open(self.t.state.path(key), "rb") as fh:
            self.assertEqual(fh.read(), body)
        self.assertIsNone(self.t.state.texts.head(key))
        self.assertFalse(migrate.pending(State(self.t.dir)))  # a file that is no text never waits for migrate

    def test_a_resolution_whose_bytes_are_gone_stops_the_ride_and_says_so(self):
        f = os.path.join(self.tmp, "a.resolved")
        with open(f, "w") as fh:
            fh.write("branch and main\n")
        rc, _out, err = self.team(
            "merge", "resolve", "add", "a.txt", "--ours", self.ours, "--theirs", self.theirs, "--from", f
        )
        self.assertEqual(rc, 0, err)
        key = f"{merge.RES_DIR}/{self.ours}-{self.theirs}"
        with self.t.state.transaction():  # its text changed behind the index's back: not the bytes it was added with
            self.t.state.atomic_write(self.t.state.path(key), "other\n")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn("ни его текст, ни его файл не хранят байты, с которыми его добавили", out)
        self.assertEqual(self.entry(301)["status"], "stopped")

    def resolution_of_before(self, git=False):
        """A resolution an earlier depot2 left as a file while its PR waits in the queue, in a depot whose step `tree`
        has not run; with git, the depot's own commit of it. → (its index entry, its body).
        """
        import hashlib

        from helpers import depot_commit

        body = "\ufeffbranch\r\nand main\r\n".encode()
        st = self.t.state
        res = merge.Resolutions(st)
        it = {"key": f"{self.ours}-{self.theirs}", "file": "a.txt", "ours": self.ours, "theirs": self.theirs,
              "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body), "from": "/x", "note": None,
              "added": "2026-12-01T00:00"}  # fmt: skip
        os.makedirs(res.dir, exist_ok=True)
        with open(res.file_of(it), "wb") as fh:  # the body as an earlier depot2 wrote it: a file
            fh.write(body)
        if git:
            depot_commit(st, "resolution")
        with st.transaction():
            res.data["items"].append(it)
            res._save()
        with st.repository.connection(write=True) as db:  # a depot of before: the step `tree` has not run
            db.execute("DELETE FROM metadata WHERE key=?", ("data_step.tree",))
        return it, body

    def ride_applies(self, body):
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("a.txt разрешён по готовому разрешению", out)
        self.assertEqual(self.blob("main:a.txt"), body)
        return err

    def test_a_resolution_written_before_waits_for_its_pr_across_the_move(self):
        """A depot with no git: migrate makes the file a text and leaves it where it is, named in one line (nothing
        leaves a disk no git keeps); the ride applies the very bytes it was added with, from the database.
        """
        from depot2 import migrate
        from depot2.i18n import t
        from depot2.store import State

        it, body = self.resolution_of_before()
        path = merge.Resolutions(self.t.state).file_of(it)
        self.assertTrue(migrate.pending(State(self.t.dir)))
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(t("migrate.stays", where=path, why=t("migrate.stays_no_git")), out)
        self.assertNotIn(t("migrate.files_left", n=1), out)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), body)  # never removed, never changed
        self.assertEqual(State(self.t.dir).texts.read(f"{merge.RES_DIR}/{it['key']}").encode(), body)
        self.ride_applies(body)
        self.assertTrue(os.path.exists(path))

    def test_a_resolution_written_before_the_ride_moves_first(self):
        """The other order: the ride is the first command that writes, so it migrates first, by the same rule."""
        from depot2.i18n import t

        it, body = self.resolution_of_before()
        path = merge.Resolutions(self.t.state).file_of(it)
        err = self.ride_applies(body)
        self.assertIn(t("migrate.stays", where=path, why=t("migrate.stays_no_git")), err)
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), body)

    def test_a_resolution_the_depot_committed_leaves_the_tree_in_the_move(self):
        """In the depot's git, the depot's own commit of the file: it leaves the tree (that git keeps its bytes)."""
        from depot2.i18n import t
        from depot2.store import State

        it, body = self.resolution_of_before(git=True)
        res = merge.Resolutions(self.t.state)
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(t("migrate.files_left", n=1), out)
        self.assertFalse(os.path.exists(res.file_of(it)))
        self.assertFalse(os.path.exists(res.dir))  # emptied, taken away
        self.assertEqual(State(self.t.dir).texts.read(f"{merge.RES_DIR}/{it['key']}").encode(), body)
        self.ride_applies(body)

    def test_a_resolutions_path_is_the_repos(self):
        f = os.path.join(self.tmp, "ci.resolved")
        with open(f, "w") as fh:
            fh.write("on: push\n")
        res = merge.Resolutions(self.t.state)
        it, replaced = res.add("./.github/workflows/ci.yml", self.ours, self.theirs, f)
        self.assertEqual((it["file"], replaced), (".github/workflows/ci.yml", False))
        for bad in ("../x", "/etc/x", "a/../../b", ""):
            with self.assertRaises(merge.MergeError):
                res.add(bad, self.ours, self.theirs, f, replace=True)
        with self.assertRaises(merge.MergeError):
            res.add(".github/workflows/ci.yml", self.ours, self.theirs, f)  # there already: --replace
        self.assertTrue(res.add(".github/workflows/ci.yml", self.ours, self.theirs, f, replace=True)[1])

    def test_a_check_failing_after_the_resolution_stops(self):
        f = os.path.join(self.tmp, "a.resolved")
        with open(f, "w") as fh:
            fh.write("branch and main\n")
        self.team("merge", "resolve", "add", "a.txt", "--ours", self.ours, "--theirs", self.theirs, "--from", f)
        self.sets.append("merge.after_resolve=" + json.dumps([[sys.executable, "-c", "import sys; sys.exit(3)"]]))
        head = self.g(self.wt_a, "rev-parse", "HEAD")
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn("после готового разрешения на feat-a `", out)
        self.assertEqual(self.g(self.wt_a, "rev-parse", "HEAD"), head)
        self.assertEqual(self.g(self.wt_a, "status", "--porcelain"), "")
        self.assertEqual(self.pushes(), [])


class AheadTest(MergeBase):
    def test_a_local_head_ahead_of_origin_is_pushed_not_waited_for(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        scans = os.path.join(self.tmp, "scan.jsonl")
        os.environ["FAKE_SCAN_LOG"] = scans
        os.environ["FAKE_SCAN_RESULT"] = "dirty"  # a scan that would stop any push: the queue has none of its own
        fail = os.path.join(self.tmp, "git-fail")
        with open(fail, "w") as f:
            f.write("push 9 network down\n")  # the sync's pushes fail: its merge stays here, not pushed
        os.environ["FAKE_GIT_FAIL"] = fail
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        wt = os.path.join(self.wt, "feat-a")
        local = self.g(wt, "rev-parse", "HEAD")
        self.assertNotEqual(local, self.bare_head("refs/heads/feat-a"))  # merged here, never pushed
        self.g(wt, "merge-base", "--is-ancestor", "origin/main", "HEAD")
        os.environ.pop("FAKE_GIT_FAIL")
        self.team("merge", "resume", "--reason", "сеть вернулась")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(os.path.exists(scans))  # not called, however the project set gates.scan
        self.assertIn("впереди origin/feat-a на коммитов: 1", out)
        self.assertIn("запушена локальная голова feat-a: %s" % local[:7], out)  # noqa: UP031
        self.assertEqual(len(self.branch_pushes()), 2)  # the one that failed, the one after the resume
        self.assertEqual(self.bare_head("refs/heads/feat-a"), local)
        ci = [c for c in self.gh_calls("run", "list") if "feat-a" in c]
        self.assertTrue(ci and all(c[c.index("--commit") + 1] == local for c in ci))
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_the_ci_step_never_waits_for_a_head_github_lacks(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        wt = os.path.join(self.wt, "feat-a")
        self.g(wt, "fetch", "-q", "origin")
        self.g(wt, "merge", "-q", "--no-ff", "origin/main", "-m", "merged by hand, not pushed")
        local = self.g(wt, "rev-parse", "HEAD")
        with self.t.state.lock():  # a runner that died between its merge and its push
            q = self.q()
            e = q.get(301)
            e.update(status="riding", step="ci", head=local)
            q.save("test", e["id"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(f"а не голова {local[:7]}: назад к синхронизации, она её запушит", out)
        self.assertEqual(self.bare_head("refs/heads/feat-a"), local)
        self.assertEqual(self.entry(301)["status"], "merged")


class CarTest(MergeBase):
    def test_a_cars_object_leaves_with_its_car_merged(self):
        tr = Tracks(self.t.state, self.t.cfg)
        t = tr.add("Трек")
        tr.car_add(t["id"], "вагон", n="1", branch="feat-a")
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        rc, _, err = self.team("tracks", "car", "stack", "tr-0001:1", "--start")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.team("stack", "set", "st-0001", "--pr", "301")[0], 0)
        self.assertEqual(self.team("stack", "post", "st-0001")[0], 0)
        rc, out, err = self.team("merge", "add", "301", "--word", "вагон — мердж")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.entry(301)["car"], "tr-0001:1")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        c = Tracks(self.t.state, self.t.cfg).car("tr-0001:1")[1]
        self.assertEqual(c["status"], "merged")
        self.assertIn("tr-0001:1 → слит", out)

    def car_on_a_line(self):
        """Car tr-0001:1 on branch feat-a, its object st-0001 on a line: no PR set on either (as a builder leaves them)."""
        tr = Tracks(self.t.state, self.t.cfg)
        t = tr.add("Трек")
        tr.car_add(t["id"], "вагон", n="1", branch="feat-a")
        rc, _, err = self.team("tracks", "car", "stack", "tr-0001:1", "--start")
        self.assertEqual(rc, 0, err)
        self.assertEqual([o["id"] for o in Stack(self.t.state, self.t.cfg).in_slots()], ["st-0001"])

    def merged_and_line_free(self, out):
        self.assertIn("stack done st-0001 --car merged", out)
        self.assertNotIn("объекта стека", out)
        self.assertEqual(Stack(self.t.state, self.t.cfg).in_slots(), [])  # its line is free
        self.assertEqual(Tracks(self.t.state, self.t.cfg).car("tr-0001:1")[1]["status"], "merged")

    def test_an_entry_with_no_object_closes_the_one_of_its_branch_and_frees_its_line(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        rc, _, err = self.team("merge", "add", "301", "--word", "мердж")  # added before its car and object were
        self.assertEqual(rc, 0, err)
        self.assertEqual((self.entry(301)["st"], self.entry(301)["car"]), (None, None))
        self.car_on_a_line()
        rc, out, err = self.team("merge", "run", "--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("после: stack done st-0001 --car merged", out)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["st"], e["car"]), ("merged", "st-0001", "tr-0001:1"))
        self.assertIn("#301 по его ветке feat-a (в записи не было): st-0001 и вагон tr-0001:1", "\n".join(e["log"]))
        self.merged_and_line_free(out)

    def test_merge_add_finds_the_object_by_its_branch_when_no_pr_is_set_on_it(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        self.car_on_a_line()
        rc, out, err = self.team("merge", "add", "301", "--word", "вагон — мердж")
        self.assertEqual(rc, 0, err)
        self.assertEqual((self.entry(301)["st"], self.entry(301)["car"]), ("st-0001", "tr-0001:1"))
        self.assertNotIn("объекта стека", out)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.merged_and_line_free(out)

    def test_an_object_that_names_another_pr_is_not_taken_by_its_branch(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        self.car_on_a_line()
        self.assertEqual(self.team("stack", "set", "st-0001", "--pr", "299")[0], 0)
        rc, out, err = self.team("merge", "add", "301", "--word", "мердж")
        self.assertEqual(rc, 0, err)
        self.assertEqual((self.entry(301)["st"], self.entry(301)["car"]), (None, None))
        self.assertIn("объекта стека с PR #301 нет: stack done после мерджа не будет", out)

    def test_a_train_into_the_merge_queue_its_prs_in_its_order_then_it_arrives(self):
        tr = Tracks(self.t.state, self.t.cfg)
        a, b = tr.add("Поиск"), tr.add("Экспорт")
        tr.car_add(a["id"], "фильтры", n="1", branch="feat-a")
        tr.car_add(b["id"], "выгрузка", n="1", branch="feat-b")
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        self.pr(302, "feat-b", {"b.txt": "B\n"}, stack=False)
        self.assertEqual(
            self.team(
                "trains",
                "add",
                "--name",
                "search-n-export",
                "--title",
                "Поиск и экспорт",
                "--car",
                "tr-0002:1",
                "--car",
                "tr-0001:1",
                "--slots",
                "max 2",
            )[0],
            0,
        )
        rc, out, err = self.team("trains", "state", "search-n-export", "impl")
        self.assertEqual(rc, 0, err)
        for ref, _n in (("tr-0002:1", 302), ("tr-0001:1", 301)):
            self.assertEqual(self.team("tracks", "car", "stack", ref, "--start")[0], 0)
        self.assertEqual(self.team("stack", "set", "st-0001", "--pr", "302")[0], 0)
        self.assertEqual(self.team("stack", "set", "st-0002", "--pr", "301")[0], 0)
        self.assertEqual(self.team("stack", "post", "st-0001")[0], 0)
        # one PR is green, the other still in the build: the gate holds, nothing is queued
        rc, _, err = self.team("trains", "state", "search-n-export", "merge", "--word", "поезд — мердж")
        self.assertEqual(rc, 1)
        self.assertIn("PR — tr-0001:1: сборка", err)
        self.assertFalse(os.path.exists(self.t.state.path(merge.FILE)))
        self.assertEqual(self.team("stack", "post", "st-0002")[0], 0)
        rc, _, err = self.team("trains", "state", "search-n-export", "merge")  # the owner's word is required
        self.assertEqual(rc, 1)
        self.assertIn("только по слову владельца", err)
        rc, out, err = self.team("trains", "state", "search-n-export", "merge", "--word", "поезд — мердж")
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            [(e["pr"], e["car"], e["word"]) for e in self.q().entries()],
            [(302, "tr-0002:1", "поезд — мердж"), (301, "tr-0001:1", "поезд — мердж")],
        )
        self.assertIn("search-n-export: «имплементация» → «мердж-очередь»", out)
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("search-n-export")["state"], "merge")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        tn = Trains(self.t.state, self.t.cfg).get("search-n-export")
        self.assertEqual(tn["state"], "arrived")
        self.assertIn("поезд search-n-export → «прибыл» (последний вагон tr-0001:1 закрыт)", out)
        self.assertEqual([r["state"] for r in tn["states"]], ["design", "impl", "merge", "arrived"])
        self.assertIn("stack done st-0001 --car merged", out)

    def train(self, prs, name="search"):
        tr = Tracks(self.t.state, self.t.cfg)
        t = tr.add("Поиск")
        refs = []
        for i, n in enumerate(prs, 1):
            tr.car_add(t["id"], "вагон %d" % i, n=str(i), branch="feat-%d" % (n or i))  # noqa: UP031
            refs.append("%s:%d" % (t["id"], i))  # noqa: UP031
            if n:
                self.pr(n, "feat-%d" % n, {"f%d.txt" % n: "%d\n" % n}, stack=False)  # noqa: UP031
        args = ["trains", "add", "--name", name, "--title", "Т", "--slots", "all-free"]
        for r in refs:
            args += ["--car", r]
        self.assertEqual(self.team(*args)[0], 0)
        self.assertEqual(self.team("trains", "state", name, "impl")[0], 0)
        k = 0
        for r, n in zip(refs, prs, strict=False):
            if not n:
                continue
            k += 1
            for argv in (
                ("tracks", "car", "stack", r, "--start"),
                ("stack", "set", "st-%04d" % k, "--pr", str(n)),  # noqa: UP031
                ("stack", "post", "st-%04d" % k),  # noqa: UP031
            ):
                rc, out, err = self.team(*argv)
                self.assertEqual(rc, 0, out + err)
        return refs

    def refused(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 1, out + err)
        self.assertNotIn("Traceback", err)
        return err

    def test_a_train_into_the_merge_queue_all_or_nothing(self):
        refs = self.train([301, None, None])
        self.assertIn("PR — tr-0001:2: тележка", self.refused("trains", "state", "search", "merge", "--word", "мердж"))
        self.assertEqual(self.team("tracks", "car", "set", refs[2], "--pr", "301")[0], 0)
        err = self.refused("trains", "state", "search", "merge", "--word", "мердж", "--force", "--why", "едут")
        self.assertIn("встаёт весь поезд или ничего — не готовы 2 из 3 вагонов", err)
        self.assertIn(
            "- tr-0001:2: нет PR — `depot2 tracks car set tr-0001:2 --pr N`, или снять с поезда: "
            "`depot2 trains car drop search tr-0001:2 --why «…»`",
            err,
        )
        self.assertIn("- tr-0001:3: PR #301 — тот же, что у tr-0001:1", err)
        self.assertIn("Ничего не записано", err)
        self.assertFalse(os.path.exists(self.t.state.path(merge.FILE)))
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("search")["state"], "impl")

    def test_a_closed_and_a_draft_pr_refuse_the_train_before_the_first_write(self):
        self.train([301, 302, 303])
        self.gh = self.load_gh()
        self.gh["prs"]["302"]["state"] = "CLOSED"
        self.gh["prs"]["303"]["isDraft"] = True
        self.save_gh()
        err = self.refused("trains", "state", "search", "merge", "--word", "мердж")
        self.assertIn("не готовы 2 из 3 вагонов", err)
        self.assertIn(
            "- tr-0001:2: PR #302 — CLOSED — поправить PR или вагон (другой PR: `depot2 tracks car set "
            "tr-0001:2 --pr N`), или снять с поезда: `depot2 trains car drop search tr-0001:2 --why «…»`",
            err,
        )
        self.assertIn("- tr-0001:3: PR #303 — черновик — поправить PR или вагон", err)
        self.assertNotIn("tr-0001:1", err)
        self.assertFalse(os.path.exists(self.t.state.path(merge.FILE)))
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("search")["state"], "impl")
        tk = Tracks(self.t.state, self.t.cfg)
        self.assertEqual(tk.stage_of(tk.car("tr-0001:1")[1]), "acceptance")

    def test_a_merge_add_refused_on_the_way_takes_back_what_this_call_queued(self):
        self.train([301, 302])
        was = Stack(self.t.state, self.t.cfg).get("st-0001")["status"]
        self.gh = self.load_gh()
        self.gh["view_states"] = {"302": ["OPEN", "CLOSED"]}
        self.save_gh()
        err = self.refused("trains", "state", "search", "merge", "--word", "мердж")
        self.assertIn("search: в «мердж-очередь» не встал — tr-0001:2: PR #302 — CLOSED", err)
        self.assertIn(
            "Откачено (откат trains state merge (поезд search: PR #302 не встал)):\n"
            "- tr-0001:1: mq-0001 PR #301 снят с мердж-очереди",
            err,
        )
        self.assertIn("Состояние поезда — «имплементация», как было.", err)
        e = self.entry("mq-0001")
        self.assertEqual((e["pr"], e["status"]), (301, "dropped"))
        self.assertTrue(e["dropped"]["reason"].startswith("откат trains state merge"))
        self.assertEqual([h["event"] for h in self.q().history()], ["add", "drop"])
        self.assertEqual(self.q().entries(open_only=True), [])
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("search")["state"], "impl")
        tk = Tracks(self.t.state, self.t.cfg)
        self.assertEqual(tk.stage_of(tk.car("tr-0001:1")[1]), "acceptance")
        self.assertEqual(Stack(self.t.state, self.t.cfg).get("st-0001")["status"], was)
        self.assertEqual(len(self.gh_calls("pr", "view", "302")), 2)  # one read by the check, one by the add
        self.gh = self.load_gh()
        self.gh["view_states"] = {}
        self.gh["prs"]["302"]["state"] = "OPEN"
        self.save_gh()
        rc, out, err = self.team("trains", "state", "search", "merge", "--word", "мердж")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(
            [(e["id"], e["pr"], e["car"]) for e in self.q().entries(open_only=True)],
            [("mq-0002", 301, "tr-0001:1"), ("mq-0003", 302, "tr-0001:2")],
        )
        self.assertIn("search: «имплементация» → «мердж-очередь»", out)
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("search")["state"], "merge")


class WorktreeTest(MergeBase):
    def wt_of(self, branch):
        return os.path.join(self.wt, branch)

    def test_after_the_merge_a_clean_worktree_goes_a_dirty_one_stays_with_the_reason(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, title="Чистая")
        self.pr(302, "feat-b", {"b.txt": "B\n"}, title="Грязная")
        nm = os.path.join(self.tmp, "nm")
        os.makedirs(nm)
        self.write(nm, {"pkg.js": "x\n"})
        os.symlink(nm, os.path.join(self.wt_of("feat-a"), "node_modules"))
        with open(os.path.join(self.clone, ".git", "info", "exclude"), "a") as f:
            f.write("*.log\n")
        self.write(self.wt_of("feat-a"), {"build.log": "ignored\n" * 2000})  # ignored: no hindrance
        self.write(self.wt_of("feat-b"), {"notes.txt": "the agent's notes\n"})  # untracked: it rides, it stays
        for n in (301, 302):
            self.assertEqual(self.team("merge", "add", str(n), "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([e["status"] for e in self.q().entries()], ["merged", "merged"])
        # feat-a: gone; what its link points at and the branch stay
        self.assertFalse(os.path.lexists(self.wt_of("feat-a")))
        self.assertTrue(os.path.exists(os.path.join(nm, "pkg.js")))
        self.assertEqual(self.g(self.clone, "rev-parse", "refs/heads/feat-a"), self.entry(301)["head"])
        self.assertNotIn(self.wt_of("feat-a"), self.g(self.clone, "worktree", "list"))
        w = self.entry(301)["wt"]
        self.assertTrue(w["removed"])
        self.assertGreater(w["freed"], 8192)
        self.assertIn("рабочая копия {} удалена: освобождено ".format(self.wt_of("feat-a")), out)
        self.assertIn("(ветка feat-a осталась)", out)
        # feat-b: as it was, the reason in the runner's output, the entry's log and its `wt`
        self.assertTrue(os.path.exists(os.path.join(self.wt_of("feat-b"), "notes.txt")))
        w = self.entry(302)["wt"]
        self.assertFalse(w["removed"])
        self.assertEqual(w["reason"], "грязная: ?? notes.txt")
        self.assertIn("рабочая копия {} не тронута: грязная: ?? notes.txt".format(self.wt_of("feat-b")), out)
        self.assertTrue(any("не тронута: грязная" in ln for ln in self.entry(302)["log"]))
        # seen: `merge` (the last merge), `merge --all`, `merge report`, `merge --json` (the web view), the history
        self.assertIn("Последний мердж: #302", self.team("merge")[1])
        self.assertIn("копия не тронута: грязная: ?? notes.txt", self.team("merge")[1])
        self.assertIn("копия удалена (", self.team("merge", "--all")[1])
        rep = self.team("merge", "report", "--last", "2")[1]
        self.assertIn("рабочая копия: удалена, освобождено ", rep)
        self.assertIn("рабочая копия: не тронута — грязная: ?? notes.txt", rep)
        j = json.loads(self.team("merge", "--json")[1])
        self.assertEqual((j["last_merged"]["pr"], j["last_merged"]["wt"]["reason"]), (302, "грязная: ?? notes.txt"))
        ev = [h for h in self.q().history() if h["event"] == "worktree"]
        self.assertEqual([(h["entry"], h["wt"]["removed"]) for h in ev], [("mq-0001", True), ("mq-0002", False)])

    def test_the_links_that_do_not_count_are_the_configured_ones(self):
        """`agents.worktree.links` names the dependency folders a worktree links to the main clone's: those links
        (here two, .venv and web/node_modules) do not make a worktree dirty and go before its remove; a link it does
        not name (node_modules, the default without the config) is the worktree's own change, and it stays.
        """
        links = [{"dir": ".venv", "lockfile": None}, {"dir": "web/node_modules", "lockfile": "web/package-lock.json"}]
        self.sets.append("agents.worktree=" + json.dumps({"links": links}))
        os.makedirs(os.path.join(self.seed, "web"), exist_ok=True)
        self.pr(301, "feat-a", {"a.txt": "A\n", "web/index.html": "x\n"}, title="Ссылки из конфига")
        self.pr(302, "feat-b", {"b.txt": "B\n"}, title="Ссылка не из конфига")
        dep = os.path.join(self.tmp, "dep")
        os.makedirs(dep)
        self.write(dep, {"pkg.js": "x\n"})
        os.symlink(dep, os.path.join(self.wt_of("feat-a"), ".venv"))
        os.symlink(dep, os.path.join(self.wt_of("feat-a"), "web", "node_modules"))
        os.symlink(dep, os.path.join(self.wt_of("feat-b"), "node_modules"))
        for n in (301, 302):
            self.assertEqual(self.team("merge", "add", str(n), "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([e["status"] for e in self.q().entries()], ["merged", "merged"])
        self.assertFalse(os.path.lexists(self.wt_of("feat-a")))
        self.assertTrue(self.entry(301)["wt"]["removed"])
        self.assertTrue(os.path.exists(os.path.join(dep, "pkg.js")))  # what the links point at stays
        w = self.entry(302)["wt"]
        self.assertFalse(w["removed"])
        self.assertEqual(w["reason"], "грязная: ?? node_modules")
        self.assertTrue(os.path.islink(os.path.join(self.wt_of("feat-b"), "node_modules")))

    def merged_on_github(self, n):
        """Merged as by a person on GitHub (the fake's `pr merge`), not by the queue."""
        sh(self.tmp, "gh", "pr", "merge", str(n), "-R", "x/y", "--merge")

    def test_prune_worktrees_removes_only_clean_merged_ones_and_says_why_for_the_rest(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)  # merged, clean: goes
        self.pr(302, "feat-b", {"b.txt": "B\n"}, stack=False)  # merged, a tracked file changed
        self.pr(303, "feat-c", {"c.txt": "C\n"}, stack=False)  # its PR is open
        self.pr(304, "feat-d", {"d.txt": "D\n"}, stack=False)  # merged, then a local commit
        self.pr(306, "feat-f", {"f.txt": "F\n"}, stack=False)  # merged, its branch in a slot again
        self.pr(307, "feat-g", {"g.txt": "G\n"}, stack=False)  # merged, locked
        for n in (301, 302, 304, 306, 307):
            self.merged_on_github(n)
        self.g(self.clone, "fetch", "-q", "origin")
        self.g(self.clone, "worktree", "add", "-q", "-b", "feat-e", self.wt_of("feat-e"), "origin/main")  # a new build
        self.g(self.clone, "worktree", "add", "-q", "--detach", self.wt_of("look"), "origin/main")
        os.makedirs(self.wt_of("other-repo"))
        self.write(self.wt_of("feat-b"), {"b.txt": "changed\n"})
        self.write(self.wt_of("feat-d"), {"d2.txt": "more\n"})
        self.g(self.wt_of("feat-d"), "add", "d2.txt")
        self.g(self.wt_of("feat-d"), "commit", "-q", "-m", "after the merge")
        self.g(self.clone, "worktree", "lock", "--reason", "on a stick", self.wt_of("feat-g"))
        s = Stack(self.t.state, self.t.cfg)
        o = s.add("follow-up", branch="feat-f")
        s.start(o["id"])
        before = sorted(os.listdir(self.wt))
        rc, out, err = self.team("merge", "prune-worktrees", "--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sorted(os.listdir(self.wt)), before)  # nothing touched
        self.assertIn("--dry-run (ничего не трогаю)", out)
        self.assertIn("удалю (1, освободится ", out)
        self.assertIn("  - feat-a: PR #301 слит; ", out)
        self.assertEqual([h for h in self.q().history() if h["event"] == "prune_worktrees"], [])
        rc, out, err = self.team("merge", "prune-worktrees")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(sorted(os.listdir(self.wt)), [d for d in before if d != "feat-a"])
        self.assertIn(f"каталогов 9 (рабочих копий {self.clone} 8)", out)
        self.assertIn("удалены (1, освобождено ", out)
        self.assertIn("  - feat-a: PR #301 слит; ", out)
        self.assertIn("не тронуты (8):", out)
        head_d = self.g(self.wt_of("feat-d"), "rev-parse", "HEAD")
        for line in (
            "  - feat-b: грязная: M b.txt",
            "  - feat-c: открыт PR #303",
            f"  - feat-d: HEAD {head_d[:7]} не в origin/main (коммитов сверх: 1)",
            "  - feat-e: ветка не слита (PR нет)",
            "  - feat-f: на пути: %s" % o["id"],  # noqa: UP031
            "  - feat-g: заперта (git worktree lock: on a stick)",
            "  - look: отсоединённая HEAD, не ветка",
            f"  - other-repo: не рабочая копия {self.clone}",
        ):
            self.assertIn(line, out)
        self.assertIn("итого: удалены 1, не тронуто 8, освобождено ", out)
        self.assertEqual(self.g(self.clone, "rev-parse", "refs/heads/feat-a"), self.bare_head("refs/heads/feat-a"))
        ev = [h for h in self.q().history() if h["event"] == "prune_worktrees"]
        self.assertEqual(len(ev), 1)
        self.assertEqual(([r["name"] for r in ev[0]["removed"]], ev[0]["kept"]), (["feat-a"], 8))
        self.assertGreater(ev[0]["freed"], 0)
        # once more: nothing left to remove
        rc, out, _ = self.team("merge", "prune-worktrees")
        self.assertIn("удалены (0, освобождено 0.0 MB):", out)


class SubmoduleWorktreeTest(MergeBase):
    """git worktree remove refuses a worktree with submodules, whatever else is true; --force only when nothing can be
    lost: its status (with the submodules' changes, whatever their `ignore`) empty, no commit only in a submodule.
    """

    def wt_of(self, branch):
        return os.path.join(self.wt, branch)

    def setUp(self):
        super().setUp()
        self.sub = os.path.join(self.tmp, "sub")
        self.g(self.tmp, "init", "-q", self.sub)
        self.write(self.sub, {"s.txt": "s\n"})
        self.g(self.sub, "add", "s.txt")
        self.g(self.sub, "commit", "-q", "-m", "sub")
        self.g(self.seed, "-c", "protocol.file.allow=always", "submodule", "add", "-q", self.sub, "sub")
        self.g(self.seed, "config", "-f", ".gitmodules", "submodule.sub.ignore", "all")  # plain status: never dirty
        self.g(self.seed, "add", ".gitmodules")
        self.g(self.seed, "commit", "-q", "-m", "a submodule")
        self.g(self.seed, "push", "-q", "origin", "main")

    def with_sub(self, n, branch):
        self.pr(n, branch, {"%s.txt" % branch: "x\n"}, stack=False)  # noqa: UP031
        self.g(self.wt_of(branch), "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q")
        return os.path.join(self.wt_of(branch), "sub")

    def test_after_the_merge_a_clean_worktree_with_a_submodule_goes_with_force_and_the_line_says_so(self):
        self.with_sub(301, "feat-a")
        refused = subprocess.run(
            [self.git_bin, "-C", self.clone, "worktree", "remove", self.wt_of("feat-a")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertIn("containing submodules", refused.stderr)  # what git says without --force
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(os.path.lexists(self.wt_of("feat-a")))
        self.assertNotIn(self.wt_of("feat-a"), self.g(self.clone, "worktree", "list"))
        w = self.entry(301)["wt"]
        self.assertEqual((w["removed"], w["forced"]), (True, "submodules"))
        self.assertIn("рабочая копия %s удалена: освобождено " % self.wt_of("feat-a"), out)  # noqa: UP031
        self.assertIn("(ветка feat-a осталась); с --force: git отказал только из-за сабмодулей", out)

    def test_prune_forces_only_where_nothing_in_the_submodules_can_be_lost(self):
        self.with_sub(301, "feat-a")  # clean: goes, with --force
        sub_b = self.with_sub(302, "feat-b")  # a commit only in its submodule: stays
        self.g(sub_b, "checkout", "-q", "-b", "local")
        self.write(sub_b, {"y.txt": "y\n"})
        self.g(sub_b, "add", "y.txt")
        self.g(sub_b, "commit", "-q", "-m", "only here")
        self.g(sub_b, "checkout", "-q", "--detach", "HEAD~1")
        self.assertEqual(self.g(self.wt_of("feat-b"), "status", "--porcelain"), "")  # git status sees nothing
        sub_c = self.with_sub(303, "feat-c")  # its submodule changed, `ignore = all`: stays
        self.write(sub_c, {"notes.txt": "n\n"})
        self.assertEqual(self.g(self.wt_of("feat-c"), "status", "--porcelain"), "")
        for n in (301, 302, 303):
            self.merged_on_github(n)
        self.g(self.clone, "fetch", "-q", "origin")
        rc, out, err = self.team("merge", "prune-worktrees")
        self.assertEqual(rc, 0, out + err)
        self.assertFalse(os.path.lexists(self.wt_of("feat-a")))
        self.assertIn("  - feat-a: PR #301 слит; ", out)
        self.assertIn(
            "; с --force: git отказал только из-за сабмодулей, а в них нет ничего, чего нет на их remote", out
        )
        self.assertIn(
            "  - feat-b: git worktree remove: fatal: working trees containing submodules cannot be moved or "
            "removed (без --force: в сабмодуле коммиты, которых нет ни на одном его remote: sub (1))",
            out,
        )
        self.assertIn("  - feat-c: грязная: M sub", out)
        self.assertTrue(os.path.exists(os.path.join(sub_b, "s.txt")))
        self.assertEqual(self.g(sub_b, "rev-list", "--count", "local"), "2")  # the commit only there is still there
        self.assertTrue(os.path.exists(os.path.join(sub_c, "notes.txt")))

    def merged_on_github(self, n):
        sh(self.tmp, "gh", "pr", "merge", str(n), "-R", "x/y", "--merge")


class LaggingSubmoduleTest(MergeBase):
    """A PR's worktree whose submodule checkout only lags the commit its index records (main moved the submodule and
    was merged in; `git merge` leaves the checkout where it was): `git status` says « M sub», yet nothing was edited.
    The run brings it to the index and says so, the dry run says it will; edits inside the submodule still stop it.
    """

    def setUp(self):
        super().setUp()
        self.sub = os.path.join(self.tmp, "sub")
        self.g(self.tmp, "init", "-q", self.sub)
        self.write(self.sub, {"s.txt": "s\n"})
        self.g(self.sub, "add", "s.txt")
        self.g(self.sub, "commit", "-q", "-m", "sub 1")
        self.g(self.seed, "-c", "protocol.file.allow=always", "submodule", "add", "-q", self.sub, "sub")
        self.g(self.seed, "commit", "-q", "-m", "a submodule")
        self.g(self.seed, "push", "-q", "origin", "main")
        self.wt_a = os.path.join(self.wt, "feat-a")
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.g(self.wt_a, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "-q")
        self.old = self.g(os.path.join(self.wt_a, "sub"), "rev-parse", "HEAD")

    def main_moves_the_submodule(self):
        """A new commit of the submodule, recorded on main; main merged into the PR's branch, pushed: its index has the
        new commit, its checkout the old one.
        """
        self.write(self.sub, {"s.txt": "s2\n"})
        self.g(self.sub, "commit", "-q", "-am", "sub 2")
        new = self.g(self.sub, "rev-parse", "HEAD")
        self.g(os.path.join(self.seed, "sub"), "fetch", "-q", "origin")
        self.g(os.path.join(self.seed, "sub"), "checkout", "-q", new)
        self.g(self.seed, "add", "sub")
        self.g(self.seed, "commit", "-q", "-m", "main moves the submodule")
        self.g(self.seed, "push", "-q", "origin", "main")
        self.g(self.wt_a, "fetch", "-q", "origin")
        self.g(self.wt_a, "merge", "-q", "--no-edit", "origin/main")
        self.g(self.wt_a, "push", "-q", "origin", "feat-a")
        self.assertEqual(self.g(self.wt_a, "status", "--porcelain"), "M sub")  # git's « M sub», stripped
        return new

    def test_a_submodule_that_only_lags_its_index_is_brought_to_it_and_the_queue_rides(self):
        new = self.main_moves_the_submodule()
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run", "--dry-run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(
            "  сабмодуль sub отстал от индекса (%s, в индексе %s): прогон приведёт его к индексу (git "  # noqa: UP031
            "submodule update -- sub) — это не правка" % (self.old[:7], new[:7]),
            out,
        )
        self.assertIn("рабочее дерево: %s, на feat-a, чистое," % self.wt_a, out)  # noqa: UP031
        self.assertEqual(self.g(os.path.join(self.wt_a, "sub"), "rev-parse", "HEAD"), self.old)  # the dry run: as is
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(
            "сабмодуль sub отстал от индекса (%s, в индексе %s): приведён к нему, git -C %s submodule update "  # noqa: UP031
            "-- sub" % (self.old[:7], new[:7], self.wt_a),
            out,
        )
        self.assertNotIn("is dirty", out)
        self.assertEqual(self.entry(301)["status"], "merged")
        self.assertIn("приведён к нему", "\n".join(self.entry(301)["log"]))

    def test_edits_inside_the_submodule_stop_the_queue_with_the_cause_and_the_command(self):
        self.write(os.path.join(self.wt_a, "sub"), {"s.txt": "edited\n"})
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn(
            "рабочее дерево feat-a грязное: M sub — правки внутри сабмодуля sub: git -C %s/sub status" % self.wt_a,  # noqa: UP031
            out,
        )
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "sync"))
        with open(os.path.join(self.wt_a, "sub", "s.txt")) as f:
            self.assertEqual(f.read(), "edited\n")  # nothing inside it touched

    def test_a_commit_of_its_own_in_the_submodule_stops_the_queue_and_names_it(self):
        d = os.path.join(self.wt_a, "sub")
        self.write(d, {"own.txt": "o\n"})
        self.g(d, "add", "own.txt")
        self.g(d, "commit", "-q", "-m", "only here")
        own = self.g(d, "rev-parse", "HEAD")
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn(
            "— сабмодуль sub на %s, не позади %s из индекса: свои коммиты — git -C %s/sub log %s..%s"  # noqa: UP031
            % (own[:7], self.old[:7], self.wt_a, self.old[:7], own[:7]),
            out,
        )
        self.assertEqual(self.g(d, "rev-parse", "HEAD"), own)


class BorsTest(MergeBase):
    """merge.mode bors: the probe (main + the PR) is the only gate; main fast-forwards to its commit; the PR's branch
    is never pushed. The default (sync) is every other test of this file.
    """

    def setUp(self):
        super().setUp()
        self.sets.append("merge.mode=bors")
        self.gh = self.load_gh()
        self.gh["ff_marks_merged"] = True  # GitHub shows a PR whose head main holds as merged
        self.save_gh()

    def probe_sha(self, n):
        return self.entry(n)["head"]

    def test_the_default_mode_is_sync(self):
        from depot2 import config

        self.assertEqual(self.t.cfg["merge"]["mode"], "sync")
        self.assertEqual(config.DEFAULTS["merge"]["mode"], "sync")

    def test_the_mode_is_sync_or_bors(self):
        self.sets.append("merge.mode=squash")
        rc, out, err = self.team("merge")
        self.assertEqual(rc, 1)
        self.assertIn("merge.mode — sync или bors", out + err)

    def test_main_fast_forwards_to_the_probe_and_the_branch_is_untouched(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        head = self.bare_head("refs/heads/feat-a")
        self.main_commit({"b.txt": "B2\n"})  # main moved: the probe merges it in
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        probe = e["head"]
        self.assertEqual(e["status"], "merged")
        self.assertNotEqual(probe, head)
        self.assertEqual(e["pr_head"], head)
        self.assertEqual(
            self.bare_head("refs/heads/main"), probe
        )  # main is the probe's commit, no merge commit of its own
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", probe + "^1"), main0)  # main first
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", probe + "^2"), head)
        self.assertEqual(self.bare_head("refs/heads/feat-a"), head)  # the PR's branch: no new commit
        self.assertEqual([p for p in self.branch_pushes() if "feat-a" in p["argv"]], [])
        self.assertEqual(self.gh_calls("pr", "merge"), [])  # no `gh pr merge`
        ci = [c for c in self.gh_calls("run", "list") if "mq/301" in c]
        self.assertTrue(ci and all(c[c.index("--commit") + 1] == probe for c in ci))  # the probe's run is the gate
        self.assertEqual([c for c in self.gh_calls("run", "list") if "feat-a" in c], [])  # no CI of the branch's head
        self.assertEqual(e["merged"]["sha"], probe)
        self.assertEqual(self.gh_calls("pr", "close"), [])  # GitHub shows the PR merged by itself

    def test_a_pr_github_leaves_open_is_closed_with_the_commit(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.gh = self.load_gh()
        self.gh["ff_marks_merged"] = False  # (the fake: GitHub does not mark it)
        self.save_gh()
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual(e["status"], "merged")
        pr = self.load_gh()["prs"]["301"]
        self.assertEqual(pr["state"], "CLOSED")
        self.assertIn(e["head"], pr["comment"])
        self.assertEqual(self.bare_head("refs/heads/main"), e["head"])

    def parents(self, ref):
        return self.g(self.tmp, "--git-dir", self.bare, "rev-list", "--parents", "-n", "1", ref).split()[1:]

    def walk(self, ref):
        return self.g(self.tmp, "--git-dir", self.bare, "rev-list", "--first-parent", ref).split()

    def test_a_head_on_main_still_gets_a_probe_commit_with_main_first(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        head = self.bare_head("refs/heads/feat-a")
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        probe = self.entry(301)["head"]
        self.assertNotEqual(probe, head)
        self.assertEqual(self.bare_head("refs/heads/main"), probe)
        self.assertEqual(self.parents(probe), [main0, head])
        tree = lambda r: self.g(self.tmp, "--git-dir", self.bare, "rev-parse", r + "^{tree}")  # noqa: E731
        self.assertEqual(tree(probe), tree(head))

    def test_a_head_that_holds_main_keeps_mains_own_commits_on_the_first_parent_line(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        p1 = self.bare_head("refs/heads/feat-a")
        self.main_commit({"c.txt": "C2\n"}, "main: C2")
        m2 = self.bare_head("refs/heads/main")
        self.g(self.seed, "fetch", "-q", "origin")
        self.g(self.seed, "checkout", "-q", "-B", "feat-a", "origin/feat-a")
        self.g(self.seed, "merge", "-q", "--no-edit", "origin/main")  # (as «Update branch» does)
        self.g(self.seed, "push", "-q", "origin", "feat-a")
        self.g(self.seed, "checkout", "-q", "main")
        p2 = self.bare_head("refs/heads/feat-a")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        main = self.bare_head("refs/heads/main")
        self.assertNotEqual(main, p2)
        self.assertEqual(self.parents(main), [m2, p2])
        self.assertIn(m2, self.walk(main))
        self.assertNotIn(p1, self.walk(main))

    def test_a_merge_that_adds_nothing_stops_without_a_new_probe_and_the_pr_stays_open(self):
        self.pr(301, "feat-a", {"c.txt": "C2\n"})
        self.main_commit({"c.txt": "C2\n"}, "main: the same C2")  # the PR's content is main's already
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        for _ in range(2):
            rc, out, err = self.team("merge", "run")
            self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual(e["status"], "stopped")
        self.assertIn("нечего вливать", e["stop"]["reason"])
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.load_gh()["prs"]["301"]["state"], "OPEN")
        self.assertEqual(self.gh_calls("pr", "close"), [])
        self.assertEqual([a for p in self.pushes() for a in p["argv"] if a.endswith(":refs/heads/mq/301")], [])

    def test_a_merge_that_adds_nothing_to_a_pr_with_its_own_change_still_gets_a_probe_with_main_first(self):
        # main holds the PR's c.txt as its own commit; the PR's own a.txt is the only thing to land
        self.pr(301, "feat-a", {"a.txt": "A\n", "c.txt": "C2\n"})
        self.main_commit({"c.txt": "C2\n"}, "main: the same C2")
        head = self.bare_head("refs/heads/feat-a")
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        orig = merge.Rider.step_probe
        calls = []

        def probe_step(r, e2, pr):
            calls.append(1)
            if len(calls) > 4:
                raise RuntimeError(f"step_probe called {len(calls)} times: a loop")
            return orig(r, e2, pr)

        with mock.patch.object(merge.Rider, "step_probe", probe_step):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertLessEqual(len(calls), 2)
        probe = self.entry(301)["head"]
        self.assertNotEqual(probe, head)
        self.assertEqual(self.bare_head("refs/heads/main"), probe)
        self.assertEqual(self.parents(probe), [main0, head])
        self.assertEqual(self.entry(301)["status"], "merged")
        self.assertEqual(len([a for p in self.pushes() for a in p["argv"] if a.endswith(":refs/heads/mq/301")]), 1)

    def test_the_probe_branch_is_removed_after_the_merge(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        left = self.g(self.tmp, "--git-dir", self.bare, "for-each-ref", "--format=%(refname)", "refs/heads/mq/")
        self.assertEqual(left, "")

    def test_no_trial_is_pushed_ahead_of_its_turn_even_when_the_ci_is_slow(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.ci(**{"mq/301": ["in_progress", "in_progress", "success"]})  # time for a presync to fit in
        self.team("merge", "add", "301", "--word", "мердж 301")
        self.team("merge", "add", "302", "--word", "мердж 302")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        pushed = [a for p in self.pushes() for a in p["argv"] if a.endswith(":refs/heads/mq/302")]
        self.assertEqual(len(pushed), 1, pushed)

    def test_a_red_probe_stops_and_main_does_not_move(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        main0 = self.bare_head("refs/heads/main")
        self.ci(**{"mq/301": ["failure"]})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "ci"))
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.load_gh()["prs"]["301"]["state"], "OPEN")

    def test_main_moving_during_the_probes_run_makes_a_new_probe(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        orig = merge.Rider.step_probe_ci
        moved = []

        def ci_then_main_moves(r, e2):
            nxt = orig(r, e2)
            if not moved:
                moved.append(1)
                self.main_commit({"c.txt": "C3\n"}, "main moves again")
            return nxt

        with mock.patch.object(merge.Rider, "step_probe_ci", ci_then_main_moves):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        first = self.bare_head("refs/heads/main")
        self.assertEqual(e["head"], first)  # the second probe holds the newer main
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", first + ":c.txt"), "C3")
        self.assertEqual(len([x for x in e["log"] if "новая проба" in x and "ушёл вперёд" in x]), 1)

    # --- only the checked head rides ---
    def late_commit(self, text="A3\n"):
        """A commit pushed to the PR's branch after `merge add`. → its SHA."""
        self.g(self.seed, "fetch", "-q", "origin")
        self.g(self.seed, "checkout", "-q", "-B", "feat-a", "origin/feat-a")
        self.write(self.seed, {"a.txt": text})
        self.g(self.seed, "commit", "-q", "-am", "more work")
        self.g(self.seed, "push", "-q", "origin", "feat-a")
        self.g(self.seed, "checkout", "-q", "main")
        return self.bare_head("refs/heads/feat-a")

    def test_a_commit_pushed_after_merge_add_does_not_ride_and_the_stop_names_the_checked_head(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        checked = self.bare_head("refs/heads/feat-a")
        main0 = self.bare_head("refs/heads/main")
        out = self.team("merge", "add", "301", "--word", "мердж")[1]
        self.assertIn("едет только проверенная голова " + checked[:7], out)
        self.assertEqual(self.entry(301)["checked_head"], checked)
        late = self.late_commit()
        plan = self.team("merge", "run", "--dry-run")[1]
        self.assertIn(f"СТОП на воротах: голова PR #301 — {late[:7]}, а проверена {checked[:7]}", plan)
        for _ in range(2):  # a resume does not take the late commit in either
            rc, out, err = self.team("merge", "run")
            self.assertEqual(rc, 1, out + err)
            e = self.entry(301)
            self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "sync"))
            self.assertIn(f"голова PR #301 — {late[:7]}, а проверена {checked[:7]}", e["stop"]["reason"])
            self.assertEqual(self.team("merge", "resume", "301", "--reason", "again")[0], 0)
        self.assertEqual(self.pushes(), [])  # no probe of it
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        # the new head goes in by its own gates
        self.assertEqual(self.team("merge", "drop", "301", "--reason", "a new head")[0], 0)
        self.assertEqual(self.team("merge", "add", "301", "--word", "мердж")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual((self.entry(301)["checked_head"], self.entry(301)["pr_head"]), (late, late))
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", "main:a.txt"), "A3")

    def test_a_pr_head_that_moved_under_a_green_probe_stops_the_ride(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        checked = self.bare_head("refs/heads/feat-a")
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        late = []
        with self.after_probe_ci(lambda: late or late.append(self.late_commit())):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertIn(f"голова PR #301 — {late[0][:7]}, а проверена {checked[:7]}", self.entry(301)["stop"]["reason"])
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.main_pushes(), [])

    def forget_the_checked_head(self):
        """The entry as the queue of before kept it."""
        q = self.q()
        q.get(301).pop("checked_head")
        q.save("test", "mq-0001")

    def test_an_entry_without_a_checked_head_stops_at_the_probe_and_before_main_moves(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        with self.after_probe_ci(self.forget_the_checked_head):  # probed by the queue of before, then this one
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(self.entry(301)["stop"]["step"], "merge")
        self.assertIn("в mq-0001 нет проверенной головы PR #301", self.entry(301)["stop"]["reason"])
        self.team("merge", "resume", "301", "--reason", "again")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(self.entry(301)["stop"]["step"], "sync")
        self.assertIn("в mq-0001 нет проверенной головы PR #301", self.entry(301)["stop"]["reason"])
        self.assertEqual((self.bare_head("refs/heads/main"), self.main_pushes()), (main0, []))

    def test_a_conflict_stops_at_the_probe_and_touches_nothing(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        head = self.bare_head("refs/heads/feat-a")
        self.main_commit({"a.txt": "other\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(self.entry(301)["status"], "stopped")
        self.assertEqual((self.bare_head("refs/heads/feat-a"), self.bare_head("refs/heads/main")), (head, main0))
        # the way on, at the stop and at each later run: a pushed fix is a new head, a resume does not carry it
        for text in (out, self.team("merge", "run")[1], self.team("merge", "run", "--ensure")[1]):
            self.assertIn('depot2 merge drop mq-0001 --reason "…", потом depot2 merge add 301 --word "…" --at 1', text)
            self.assertIn(
                "В ветку ничего не пушили (готовое разрешение, повтор прогона): depot2 merge resume 301", text
            )
            self.assertNotIn("после", text.split("очередь остановлена. ")[1])
        for held in ({"merged": {"sha": main0}}, {"ff_sha": main0}):  # main has the PR already: a resume goes on
            text = merge.after_fix({"merge": {"mode": "bors"}}, {**self.entry(301), **held}, "merge.stop_after_fix")
            self.assertIn("после исправления `depot2 merge resume 301`", text)

    def test_two_prs_ride_one_after_the_other_main_a_straight_line(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.team("merge", "add", "301", "--word", "мердж 301")
        self.team("merge", "add", "302", "--word", "мердж 302")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        a, b = self.probe_sha(301), self.probe_sha(302)
        self.assertEqual(self.bare_head("refs/heads/main"), b)
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", b + "^1"), a)
        self.assertEqual(
            self.g(self.tmp, "--git-dir", self.bare, "rev-parse", b + "^2"), self.bare_head("refs/heads/feat-b")
        )
        self.assertEqual([p for p in self.branch_pushes() if "refs/heads/main" not in " ".join(p["argv"])], [])

    def test_sync_mode_still_pushes_the_branch_and_merges_on_github(self):
        self.sets.append("merge.mode=sync")
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])
        self.assertTrue(self.branch_pushes())

    # --- the races and refusals the probe's fast-forward must survive ---
    def main_pushes(self):
        return [p for p in self.pushes() if any(a.endswith(":refs/heads/main") for a in p["argv"])]

    def runs_of(self, branch):
        return [c[c.index("--commit") + 1] for c in self.gh_calls("run", "list") if branch in c and "--commit" in c]

    def change_pr(self, **fields):
        gh = self.load_gh()
        gh["prs"]["301"].update(fields)
        self.gh = gh
        self.save_gh()

    def after_probe_ci(self, fn):
        orig = merge.Rider.step_probe_ci

        def ci(r, e2):
            nxt = orig(r, e2)
            fn()
            return nxt

        return mock.patch.object(merge.Rider, "step_probe_ci", ci)

    def test_main_moving_right_before_the_ff_push_is_refused_and_a_new_probe_follows(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        orig = merge.Rider.git
        moved = []

        def git(r, cwd, *args, **kw):
            if not moved and args[:1] == ("push",) and any(str(a).endswith(":refs/heads/main") for a in args):
                moved.append(args)
                self.main_commit({"b.txt": "B9\n"}, "main moves at the push")
            return orig(r, cwd, *args, **kw)

        with mock.patch.object(merge.Rider, "git", git):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        main = self.bare_head("refs/heads/main")
        self.assertEqual(main, e["head"])
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", "main:b.txt"), "B9")
        self.assertIn(main, self.runs_of("mq/301"))  # the commit main got was run on the probe branch
        self.assertEqual(len(self.main_pushes()), 2)  # the refused one and the new probe's
        self.assertFalse(any(a.startswith("+") or a == "--force" for p in self.main_pushes() for a in p["argv"]))
        self.assertEqual(len([x for x in e["log"] if "новая проба" in x]), 1, e["log"])

    def test_a_refused_ff_push_is_a_stop_not_a_success(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        main0 = self.bare_head("refs/heads/main")
        orig = merge.Rider.git

        def git(r, cwd, *args, **kw):
            if args[:1] == ("push",) and any(str(a).endswith(":refs/heads/main") for a in args):
                return 1, "", "remote: protected branch hook declined"
            return orig(r, cwd, *args, **kw)

        with mock.patch.object(merge.Rider, "git", git):
            rc, out, err = self.team("merge", "run")
        e = self.entry(301)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertIsNone(e.get("ff_sha"))
        self.assertIsNone(e["merged"])
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.load_gh()["prs"]["301"]["state"], "OPEN")
        self.assertEqual(self.gh_calls("pr", "close"), [])

    def test_a_pr_closed_after_a_green_probe_is_a_stop_and_main_is_not_pushed(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        with self.after_probe_ci(lambda: self.change_pr(state="CLOSED")):
            rc, out, err = self.team("merge", "run")
        e = self.entry(301)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.main_pushes(), [])

    def test_a_pr_renamed_after_a_green_probe_is_a_stop_and_main_is_not_pushed(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")

        def rename():
            self.g(self.tmp, "--git-dir", self.bare, "branch", "feat-renamed", "feat-a")
            self.change_pr(headRefName="feat-renamed")

        with self.after_probe_ci(rename):
            rc, out, err = self.team("merge", "run")
        e = self.entry(301)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.main_pushes(), [])

    def test_a_pr_with_another_base_after_a_green_probe_is_a_stop(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        with self.after_probe_ci(lambda: self.change_pr(baseRefName="other")):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.main_pushes(), [])

    def test_a_golden_conflict_stops_the_probe_and_re_records_nothing(self):
        g = "test/golden/ranking.golden.json"
        os.makedirs(os.path.join(self.seed, "test", "golden"))
        self.main_commit({g: "golden of s1\n"})
        self.pr(301, "feat-a", {g: "golden of branch\n"})
        self.main_commit({g: "golden of main\n"})
        main0 = self.bare_head("refs/heads/main")
        head = self.bare_head("refs/heads/feat-a")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        e = self.entry(301)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "sync"))
        self.assertIn("перезаписать", e["stop"]["reason"])
        self.assertEqual(self.bare_head("refs/heads/main"), main0)
        self.assertEqual(self.bare_head("refs/heads/feat-a"), head)
        self.assertEqual(self.pushes(), [])  # no probe, no re-record

    def test_a_probe_branch_overwritten_by_another_sha_is_not_the_gate(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        orig = merge.Rider.step_probe
        stranger = []

        def probe_then_overwritten(r, e2, pr):
            nxt = orig(r, e2, pr)
            if not stranger:
                self.g(self.seed, "fetch", "-q", "origin")
                self.g(self.seed, "checkout", "-q", "-B", "other", "origin/main")
                self.write(self.seed, {"x.txt": "stranger\n"})
                self.g(self.seed, "add", "-A")
                self.g(self.seed, "commit", "-q", "-m", "someone else's commit")
                sha = self.g(self.seed, "rev-parse", "HEAD")
                self.g(self.seed, "push", "-q", "-f", "origin", "other:refs/heads/mq/301")
                self.g(self.seed, "checkout", "-q", "main")
                stranger.append(sha)
            return nxt

        with mock.patch.object(merge.Rider, "step_probe", probe_then_overwritten):
            rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        main = self.bare_head("refs/heads/main")
        self.assertNotEqual(main, stranger[0])
        self.assertEqual(
            self.g(self.tmp, "--git-dir", self.bare, "ls-tree", "--name-only", main + ":").count("x.txt"), 0
        )
        self.assertEqual(main, self.entry(301)["head"])
        self.assertNotIn(stranger[0], self.runs_of("mq/301"))  # its run was never waited for
        probes = [a for p in self.pushes() for a in p["argv"] if a.endswith(":refs/heads/mq/301")]
        self.assertEqual(len(probes), 2, probes)  # the probe was pushed again, not taken as run where it is not

    def test_a_commit_after_the_head_check_keeps_the_pr_open_with_a_stop(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["ff_marks_merged"] = False  # (GitHub has not marked it yet)
        self.save_gh()
        orig = merge.Rider.look_until
        late = []

        def look(r, n, fields, done, what, looks):
            if not late:
                self.g(self.seed, "fetch", "-q", "origin")
                self.g(self.seed, "checkout", "-q", "-B", "feat-a", "origin/feat-a")
                self.write(self.seed, {"a.txt": "A-late\n"})
                self.g(self.seed, "commit", "-q", "-am", "late work")
                self.g(self.seed, "push", "-q", "origin", "feat-a")
                self.g(self.seed, "checkout", "-q", "main")
                late.append(self.bare_head("refs/heads/feat-a"))
            return orig(r, n, fields, done, what, looks)

        with mock.patch.object(merge.Rider, "look_until", look):
            rc, out, err = self.team("merge", "run")
        e = self.entry(301)
        self.assertEqual(rc, 1, out + err)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertEqual(self.load_gh()["prs"]["301"]["state"], "OPEN")
        self.assertEqual(self.gh_calls("pr", "close"), [])
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "show", "main:a.txt"), "A")  # only the tested head
        self.assertIn(late[0][:7], e["stop"]["reason"])

    def test_the_probe_has_main_first_and_the_pr_head_second(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        head = self.bare_head("refs/heads/feat-a")
        self.main_commit({"c.txt": "C2\n"})
        main0 = self.bare_head("refs/heads/main")
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        probe = self.bare_head("refs/heads/main")
        parents = self.g(self.tmp, "--git-dir", self.bare, "rev-list", "--parents", "-n", "1", probe).split()[1:]
        self.assertEqual(parents, [main0, head])
        walk = self.g(self.tmp, "--git-dir", self.bare, "rev-list", "--first-parent", probe).split()
        self.assertIn(main0, walk)
        self.assertNotIn(head, walk)  # main's first-parent history holds main's own commits and the probes

    def test_the_probes_trees_are_the_merges_and_no_trial_is_pushed_ahead_of_its_turn(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        self.team("merge", "add", "301", "--word", "мердж 301")
        self.team("merge", "add", "302", "--word", "мердж 302")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        pushed = [a for p in self.pushes() for a in p["argv"] if a.endswith(":refs/heads/mq/302")]
        self.assertEqual(len(pushed), 1, pushed)  # the probe of #302, once

    def test_the_dry_run_plans_the_probe_and_the_ff_not_the_sync(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C2\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("проба: влила бы", out)
        self.assertIn(":refs/heads/main (без force)", out)
        self.assertNotIn("gh pr merge", out)
        self.assertNotIn("синхронизация:", out)
        self.assertEqual(self.pushes(), [])


class DryRunTest(MergeBase):
    def test_the_dry_run_plans_on_top_of_the_ones_ahead_and_writes_nothing(self):
        self.pr(302, "feat-b", {"a.txt": "from b\n"})
        self.pr(301, "feat-a", {"a.txt": "from a\n", "d.txt": "d\n"})
        self.pr(303, "feat-c", {"c.txt": "C\n"})
        for n in (302, 301, 303):
            self.team("merge", "add", str(n), "--word", "мердж %d" % n)  # noqa: UP031
        files = (merge.FILE, merge.HISTORY, "stack.json")
        before = {p: self.bytes(p) for p in files}
        heads = {b: self.g(os.path.join(self.wt, b), "rev-parse", "HEAD") for b in ("feat-a", "feat-b", "feat-c")}
        rc, out, err = self.team("merge", "run", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("ПРОБНЫЙ ПРОГОН: план мердж-очереди (без пуша, без мерджа, депо не меняется)", out)
        self.assertIn("1. mq-0001 PR #302", out)
        self.assertIn("синхронизация: origin/main уже в feat-b: его голова остаётся — без пуша; CI на", out)
        part = out[out.index("2. mq-0002 PR #301") : out.index("3. mq-0003 PR #303")]
        self.assertIn("СТОП: нет готового разрешения для a.txt", part)
        part = out[out.index("3. mq-0003 PR #303") :]
        self.assertIn("влила бы origin/main + #302 в feat-c мердж-коммитом; git push origin feat-c", part)
        self.assertIn("stack done st-0003 --car merged", part)
        self.assertEqual(self.pushes(), [])
        self.assertEqual(self.gh_calls("pr", "merge"), [])
        self.assertEqual({p: self.bytes(p) for p in files}, before)
        self.assertEqual({b: self.g(os.path.join(self.wt, b), "rev-parse", "HEAD") for b in heads}, heads)
        self.assertEqual(len(self.g(self.clone, "worktree", "list").splitlines()), 4)  # the throwaway one is gone


class PartsTest(unittest.TestCase):
    NOW = 1762905600.0

    def run_(self, state, concl=""):
        return {"databaseId": 1, "status": state, "conclusion": concl}

    def test_classify(self):
        def job(**kw):
            return dict(
                {
                    "name": "j",
                    "status": "completed",
                    "conclusion": "success",
                    "runner_name": "r",
                    "steps": [1],
                    "created_at": "2025-11-11T23:59:00Z",
                },
                **kw,
            )

        def c(runs, jobs):
            return merge.classify(runs, lambda rid: jobs, self.NOW, 15)[:2]

        self.assertEqual(c([], [])[0], "none")
        self.assertEqual(c([self.run_("completed", "success")], [job()])[0], "green")
        self.assertEqual(c([self.run_("in_progress")], [job(status="in_progress", conclusion=None)])[0], "pending")
        k, t = c([self.run_("completed", "failure")], [job(conclusion="failure", name="Test and build")])
        self.assertEqual((k, t), ("failed", "failure: Test and build failure"))
        k, t = c(
            [self.run_("completed", "failure")],
            [job(), job(name="Deploy", status="queued", conclusion=None, runner_name=None, steps=[])],
        )
        self.assertEqual((k, t), ("github", "GitHub не запустил задание «Deploy» (queued), прогон failure"))
        self.assertTrue(
            merge.classify(
                [self.run_("completed", "failure")],
                lambda r: [job(conclusion="cancelled", runner_name=None, steps=[])],
                self.NOW,
                15,
            )[3]
        )
        # queued with no runner: 10 min is a wait, 20 min is GitHub's
        q = {"status": "queued", "conclusion": None, "runner_name": None, "steps": []}
        self.assertEqual(c([self.run_("in_progress")], [job(created_at="2025-11-11T23:50:00Z", **q)])[0], "pending")
        k, t = c([self.run_("in_progress")], [job(created_at="2025-11-11T23:40:00Z", **q)])
        self.assertEqual((k, t), ("github", "задание «j» в очереди 20+ мин, раннера нет"))
        self.assertEqual(c([self.run_("completed", "startup_failure")], [])[0], "github")
        # a failed run among green ones decides
        self.assertEqual(
            merge.classify(
                [self.run_("completed", "success"), dict(self.run_("completed", "failure"), databaseId=2)],
                lambda rid: [job()] if rid == 1 else [job(conclusion="failure")],
                self.NOW,
                15,
            )[0],
            "failed",
        )

    def test_the_cd_fallback_setting(self):
        from depot2 import config

        m = dict(config.load("/nonexistent")["merge"])  # the test project's config (tests/project-config.json)
        config.check_merge(m)
        config.check_merge(dict(m, cd_fallback=None, ci_fallback=None))  # off
        for bad in (
            {"var": "", "main": ["a"], "fallback": ["b"]},
            {"var": "V", "main": [], "fallback": ["b"]},
            {"var": "V", "main": ["a"]},
            ["self-hosted"],
        ):
            for key in ("cd_fallback", "ci_fallback"):
                with self.assertRaises(ValueError):
                    config.check_merge(dict(m, **{key: bad}))
        with self.assertRaises(ValueError):  # CI's names the jobs it moves
            config.check_merge(dict(m, ci_fallback=dict(m["ci_fallback"], jobs=[])))
        self.assertEqual(merge.labels_json(m["cd_fallback"]["fallback"]), THE_SPARE)
        self.assertEqual(merge.label_names(m["cd_fallback"]["main"]), "primary")

    def test_the_last_merge_by_its_stamp_then_the_queues_order(self):
        t = TempState()
        try:
            q = merge.MergeQueue(t.state)
            same = "2015-11-12T08:00:00+00:00"
            for n, ts, status in (
                (302, same, "merged"),
                (301, same, "merged"),
                (303, same, "merged"),
                (304, "2015-11-12T07:59:59+00:00", "merged"),
                (305, "2015-11-12T08:00:05+00:00", "dropped"),
            ):
                q.data["entries"].append(
                    {"id": "mq-%d" % n, "pr": n, "status": status, "merged": {"sha": "a" * 40, "ts": ts}}  # noqa: UP031
                )
            self.assertEqual(merge.last_merged(q)["pr"], 303)  # a tie: the later entry; a dropped one never
            q.data["entries"][0]["merged"]["ts"] = "2015-11-12T08:00:01+00:00"
            self.assertEqual(merge.last_merged(q)["pr"], 302)  # a later stamp wins whatever the order
        finally:
            t.close()

    def test_unusable_plugin_path(self):
        with self.assertRaisesRegex(hooks.HookError, "нет такого файла"):
            hooks.plugins({"plugins": ["x" * 256 + ".py"]})

    def test_smoke_verdict(self):
        cfg = {"plugins": []}  # no plugin: the exit code and the last line
        self.assertEqual(merge.smoke_verdict(cfg, 0, "warming up\nall good\n"), (True, "exit 0: all good"))
        self.assertEqual(merge.smoke_verdict(cfg, 1, "boom\n"), (False, "exit 1: boom"))
        self.assertFalse(merge.smoke_verdict(cfg, None, "")[0])
        cfg = {"plugins": [EXAMPLE_PLUGIN]}  # the example plugin reads its JSON lines
        ok = '{"check": "home", "ok": true}\n{"check": "login", "ok": true}\n'
        self.assertEqual(merge.smoke_verdict(cfg, 0, ok), (True, "checks 2/2 ok"))
        bad = '{"check": "login", "ok": false, "error": "TypeError: x"}\n'
        self.assertEqual(merge.smoke_verdict(cfg, 1, bad), (False, "checks 0/1 ok, login: TypeError: x, exit 1"))
        self.assertEqual(merge.smoke_verdict(cfg, 1, "SMOKE FAILED boom"), (False, "exit 1: SMOKE FAILED boom"))


if __name__ == "__main__":
    unittest.main()
