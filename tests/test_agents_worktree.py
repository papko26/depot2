"""A build's worktree (`agents start`, config agents.worktree): made from the main clone of a throwaway repository,
with a link to its dependency folder while the lockfile is the same; a run's own install removed when it is over.
"""

import json
import os
import shutil
import subprocess
import tempfile

from helpers import read_history as read_jsonl
from test_agents import DONE, AgentsBase

from depot2 import worktree

LINKS = {"links": [{"dir": "deps", "lockfile": "deps.lock"}]}


def git(cwd, *args):
    p = subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-C", cwd, *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return p.stdout.strip()


class WorktreeBase(AgentsBase):
    def setUp(self):
        super().setUp()
        self.repo = tempfile.mkdtemp(prefix="team-wt-")
        seed = os.path.join(self.repo, "seed")
        os.makedirs(seed)
        git(seed, "init", "-q")
        git(seed, "symbolic-ref", "HEAD", "refs/heads/main")
        self.write(seed, "deps.lock", "a 1\n")
        self.write(seed, ".gitignore", "deps\n")
        git(seed, "add", "deps.lock", ".gitignore")
        git(seed, "commit", "-q", "-m", "seed")
        self.remote = os.path.join(self.repo, "remote.git")
        git(self.repo, "clone", "-q", "--bare", seed, self.remote)
        self.clone = os.path.join(self.repo, "clone")
        git(self.repo, "clone", "-q", self.remote, self.clone)
        self.write(self.clone, "deps/pkg.txt", "installed\n")  # the main clone's install
        self.wt = os.path.join(self.repo, "wt")
        self.sets = (
            "--set",
            "merge.clone=" + self.clone,
            "--set",
            "merge.worktrees=" + self.wt,
            "--set",
            "agents.worktree=" + json.dumps(LINKS),
        )
        self.t.cfg["merge"].update(clone=self.clone, worktrees=self.wt)
        self.t.cfg["agents"]["worktree"] = LINKS

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.repo, ignore_errors=True)

    @staticmethod
    def write(root, rel, text):
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(text)

    def build(self, ref="tr-0001:1"):
        rc, out, err = self.team(*self.sets, "agents", "start", ref, "--role", "build", "--usage", "0.4")
        self.assertEqual(rc, 0, err)
        return out


class StartTest(WorktreeBase):
    def test_a_build_gets_its_worktree_from_the_base_with_a_link_to_the_main_clones_install(self):
        out = self.build()
        path = os.path.join(self.wt, "tr-0001-1")
        self.assertIn(f"рабочая копия: {path} — новая, ветка tr-0001-1 от origin/main", out)
        self.assertIn("deps → главного клона (ссылка: через неё ничего не ставить", out)
        self.assertEqual(git(path, "symbolic-ref", "--short", "HEAD"), "tr-0001-1")
        self.assertEqual(git(path, "rev-parse", "HEAD"), git(self.clone, "rev-parse", "origin/main"))
        upstream = subprocess.run(["git", "-C", path, "config", "--get", "branch.tr-0001-1.remote"], check=False)
        self.assertEqual(upstream.returncode, 1)  # a new branch tracks nothing: a push names its remote branch
        link = os.path.join(path, "deps")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.readlink(link), os.path.join(self.clone, "deps"))
        self.assertEqual(git(path, "status", "--porcelain"), "")  # the link is ignored as the folder is
        ag = self.agents().get("ag-0001")
        self.assertEqual(ag["worktree"], path)
        h = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "start"][-1]
        self.assertEqual(h["worktree"], path)
        _, out, _ = self.team(*self.sets, "agents", "show", "ag-0001")
        self.assertIn(f"- рабочая копия: {path}", out)
        # a worktree that is there: left as it is, a link only where nothing is
        os.unlink(link)
        lines, shown = worktree.ensure(self.t.cfg, "tr-0001-1")
        self.assertEqual(shown, path)
        self.assertEqual(lines[0], f"рабочая копия: {path} — уже есть (на tr-0001-1), оставлена как есть")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(worktree.ensure(self.t.cfg, "tr-0001-1")[0][1], "deps: ссылка уже есть, оставлена")
        self.assertEqual(os.listdir(os.path.join(self.clone, "deps")), ["pkg.txt"])  # the main clone's untouched

    def test_a_branch_on_the_remote_with_another_lockfile_gets_no_link_and_its_own_install_goes_at_its_end(self):
        seed = os.path.join(self.repo, "seed")
        git(seed, "checkout", "-q", "-b", "tr-0001-1")
        self.write(seed, "deps.lock", "a 2\n")
        git(seed, "commit", "-q", "-am", "a 2")
        git(seed, "push", "-q", self.remote, "tr-0001-1")
        out = self.build()
        path = os.path.join(self.wt, "tr-0001-1")
        self.assertIn(f"рабочая копия: {path} — новая, ветка tr-0001-1 от origin/tr-0001-1", out)
        self.assertIn("deps: без ссылки — deps.lock не как в главном клоне: своя установка", out)
        self.assertEqual(git(path, "rev-parse", "HEAD"), git(seed, "rev-parse", "HEAD"))
        self.assertFalse(os.path.lexists(os.path.join(path, "deps")))
        self.write(path, "deps/pkg.txt", "its own\n")  # the run installs its own
        os.symlink(os.path.join(self.clone, "deps"), os.path.join(path, "deps", "back"))  # never followed
        self.assertEqual(
            worktree.ensure(self.t.cfg, "tr-0001-1")[0][1],
            "deps: уже есть, не ссылка — своя установка; её уберут, когда прогон закончится",
        )
        rc, out, err = self.team(*self.sets, "agents", "attach", "ag-0001", DONE)
        self.assertEqual(rc, 0, err)
        self.assertIn(f"ag-0001 закончил: его установка deps в {path} убрана", out)
        self.assertFalse(os.path.lexists(os.path.join(path, "deps")))
        self.assertTrue(os.path.isfile(os.path.join(path, "deps.lock")))  # nothing else in the worktree
        self.assertEqual(os.listdir(os.path.join(self.clone, "deps")), ["pkg.txt"])
        h = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "finish"][-1]
        self.assertEqual(h["dropped"], ["deps"])

    def test_a_link_stays_at_the_end_and_another_live_run_on_the_worktree_keeps_its_install(self):
        self.build()
        path = os.path.join(self.wt, "tr-0001-1")
        self.team(*self.sets, "agents", "attach", "ag-0001", DONE)
        self.assertTrue(os.path.islink(os.path.join(path, "deps")))  # a link is no install of its own: it stays
        os.unlink(os.path.join(path, "deps"))
        self.write(path, "deps/pkg.txt", "its own\n")
        ags = self.agents()
        ag = ags.get("ag-0001")
        other = dict(ag, id="ag-0009", state="live")
        ags.data["agents"].append(other)
        self.assertEqual(ags.drop_own(ag), [])
        self.assertTrue(os.path.isdir(os.path.join(path, "deps")))
        ags.data["agents"].remove(other)
        self.assertEqual(ags.drop_own(ag), ["deps"])


class OffTest(WorktreeBase):
    def test_off_by_default_and_for_the_other_roles(self):
        rc, out, err = self.team("agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.4")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("рабочая копия", out)
        self.assertNotIn("worktree", self.agents().get("ag-0001"))
        self.team("agents", "stop", "ag-0001", "--why", "проба")
        rc, out, err = self.team(*self.sets, "agents", "start", "tr-0001:2", "--role", "plan", "--usage", "0.4")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("рабочая копия", out)
        self.assertFalse(os.path.exists(self.wt))

    def test_what_cannot_be_made_stops_no_start(self):
        os.makedirs(os.path.join(self.wt, "tr-0001-1"))  # a folder there, no worktree
        out = self.build()
        self.assertIn("⚠ рабочая копия не сделана:", out)
        self.assertIn("это не рабочая копия: оставлено как есть", out)
        self.assertNotIn("worktree", self.agents().get("ag-0001"))
        self.assertEqual(worktree.ensure(self.t.cfg, "../x")[0], ["⚠ рабочая копия не сделана: «../x» — не имя ветки"])

    def test_the_config_is_checked(self):
        for bad in ('{"links": [{"dir": "/abs"}]}', '{"links": [{"dir": "../up"}]}', '{"links": "deps"}', "[]"):
            rc, _, err = self.team(*self.sets[:4], "--set", "agents.worktree=" + bad, "config")
            self.assertEqual(rc, 1, bad)
            self.assertIn("agents.worktree — null (выключено) или", err)
        rc, _, err = self.team("--set", "agents.worktree=" + json.dumps(LINKS), "config")
        self.assertEqual(rc, 1)
        self.assertIn("agents.worktree требует merge.clone и merge.worktrees", err)
