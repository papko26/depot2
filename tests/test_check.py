"""The principles' check by a fresh agent (checks.py): the stage «check», the role `check`, the checker's marks the gates
count for priority 1, a stale check, a locomotive's, a mark by hand, the cars handed in before the rule. No network: gh
is tests/fake_gh.py ($FAKE_GH_STATE); the runs' transcripts are copies of the small fixtures (tests/transcripts/).
"""

import datetime
import json
import os
import shutil
import tempfile
import unittest

from helpers import BRIEF_TEXT
from helpers import read_state as read_json
from helpers import write_state as write_json
from test_agents import DONE, FIXTURES, LIVE, SUB
from test_marks import BROKEN, GOOD, MISSING, DepotBase

from depot2 import checks, config, migrate
from depot2.agents import Agents
from depot2.modules.railway.cars.service import CarService
from depot2.stack import Stack
from depot2.tracks import Tracks

HEAD_A, HEAD_B, HEAD_C = "a" * 40, "b" * 40, "c" * 40
FAKE_SCAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_scan.py")
DIFF_A = """diff --git a/lib/x.py b/lib/x.py
index 1111111..2222222 100644
--- a/lib/x.py
+++ b/lib/x.py
@@ -1,3 +1,4 @@ def f():
 a = 1
+b = 2
 c = 3
diff --git a/lib/y.py b/lib/y.py
index 3333333..4444444 100644
--- a/lib/y.py
+++ b/lib/y.py
@@ -7,2 +7,2 @@
-old = 1
+new = 1
"""
# main merged into the branch: the PR's own changes as they were — other line numbers, other blobs, the files in
# another order, a space more
DIFF_A_MERGED = """diff --git a/lib/y.py b/lib/y.py
index 5555555..6666666 100644
--- a/lib/y.py
+++ b/lib/y.py
@@ -17,2 +17,2 @@ class K:
-old = 1
+new  = 1
diff --git a/lib/x.py b/lib/x.py
index 7777777..8888888 100644
--- a/lib/x.py
+++ b/lib/x.py
@@ -40,3 +40,4 @@ def f():
 a = 1
+b = 2
 c = 3
"""
DIFF_B = DIFF_A.replace("+b = 2", "+b = 3")  # a new commit with code
DIFF_Z = (
    "diff --git a/lib/z.py b/lib/z.py\nnew file mode 100644\n--- /dev/null\n+++ b/lib/z.py\n@@ -0,0 +1 @@\n+z = 1\n"
)
CHECK_RUN = "c0ffee00check"


class ChangesTest(unittest.TestCase):
    def test_the_prs_own_changes_by_the_patch_id_rule(self):
        self.assertEqual(checks.changes_id(DIFF_A), checks.changes_id(DIFF_A_MERGED))
        self.assertNotEqual(checks.changes_id(DIFF_A), checks.changes_id(DIFF_B))
        self.assertNotEqual(checks.changes_id(DIFF_A), checks.changes_id(DIFF_A.replace(" c = 3", " c = 4")))
        self.assertIsNone(checks.changes_id(""))
        self.assertEqual(len(checks.changes_id(DIFF_A)), 40)

    def test_the_rule_and_the_day_a_car_was_handed_in(self):
        rows = [
            {"stage": "build", "from": "sketch", "at": "2026-01-01T10:00:00+00:00"},
            {"stage": "acceptance", "from": "build", "at": "2026-01-03T10:00:00+00:00"},
            {"stage": "queued", "from": "acceptance", "at": "2026-01-04T10:00:00+00:00"},
        ]
        recs = [{"stages": rows}]
        self.assertEqual(checks.handed_day(recs, "queued"), "2026-01-03")
        self.assertIsNone(checks.handed_day(recs, "build"))
        self.assertEqual(checks.handed_day([{}], "acceptance"), "")  # past the build before the rows
        on = {"gates": {"principles_by": "check", "principles_since": "2026-01-03"}}
        self.assertTrue(checks.under_rule(on, recs, "queued"))  # handed in on the day
        self.assertFalse(
            checks.under_rule(dict(on, gates=dict(on["gates"], principles_since="2026-01-04")), recs, "queued")
        )
        self.assertTrue(
            checks.under_rule(dict(on, gates=dict(on["gates"], principles_since="2026-01-04")), recs, "build")
        )
        self.assertFalse(checks.under_rule(on, [{}], "acceptance"))  # a car from before the rows
        self.assertFalse(checks.under_rule({"gates": {"principles_by": "author"}}, recs, "build"))
        self.assertTrue(
            checks.under_rule({"gates": {"principles_by": "check"}}, [{}], "acceptance")
        )  # no day: every car
        self.assertEqual(config.DEFAULTS["models"]["check"], None)

    def test_the_fix_between_two_heads_is_the_files_whose_own_changes_differ(self):
        a, merged = checks.changes_of(DIFF_A), checks.changes_of(DIFF_A_MERGED)
        self.assertEqual((a["changes"], sorted(a["files"])), (checks.changes_id(DIFF_A), ["lib/x.py", "lib/y.py"]))
        self.assertEqual(checks.fix_of(a, merged), [])  # main merged in: no file's own changes moved
        fixed = checks.changes_of(DIFF_A_MERGED.replace("+b = 2", "+b = 3") + DIFF_Z)
        self.assertEqual(checks.fix_of(a, fixed), ["lib/x.py", "lib/z.py"])  # with main merged in: the fix alone
        self.assertEqual(checks.fix_of(fixed, a), ["lib/x.py", "lib/z.py"])  # a file that left the PR too
        moved = checks.changes_of("diff --git a/lib/x.py b/lib/w.py\nrename from lib/x.py\nrename to lib/w.py\n")
        self.assertEqual(checks.fix_of(a, moved), ["lib/w.py", "lib/x.py", "lib/y.py"])
        self.assertIsNone(checks.fix_of({"changes": a["changes"]}, a))  # a check of before kept no files

    def test_the_fix_sees_a_binary_replaced_and_a_path_git_quotes(self):
        diff = "diff --git a/i.png b/i.png\nindex 20b5be9..88f3700 100644\nBinary files a/i.png and b/i.png differ\n"
        a, b = checks.changes_of(DIFF_A + diff), checks.changes_of(DIFF_A_MERGED + diff.replace("88f3700", "2c81034"))
        self.assertEqual(checks.fix_of(a, b), ["i.png"])  # the text files' index lines, moved by the base, do not count
        self.assertNotEqual(a["changes"], b["changes"])
        self.assertEqual(a["changes"], checks.changes_id(DIFF_A_MERGED + diff))
        quoted = 'diff --git "a/lib/\\320\\264\\320\\276.md" "b/lib/\\320\\264\\320\\276.md"\n+x\n'
        self.assertEqual(list(checks.changes_of(quoted)["files"]), ["lib/до.md"])

    def test_the_marks_a_second_check_judges_anew(self):
        texts = {
            "1": ("bad", "lib/y.py:7 — the second rule"),
            "2": ("ok", "lib/x.py:2 has it"),
            "3": ("ok", "see x.py"),
            "4": ("ok", "lib/y.py:7"),
            "5": ("ok", "as in the library"),
            "6": ("na", "no screen"),
            "7": ("na", "max.py and lib/xx.py, not this one"),
            "8": ("ok", "lib/x.py, a principle no longer asked"),
        }
        prev = {
            "files": checks.changes_of(DIFF_A)["files"],
            "marks": {k: {"mark": m, "text": x} for k, (m, x) in texts.items()},
        }
        labels = set("1234567")
        self.assertEqual(
            checks.due_marks(prev, ["lib/x.py"], labels),
            {"1": "было нарушено", "2": "lib/x.py", "3": "lib/x.py", "5": "строка не называет файла PR"},
        )
        self.assertEqual(checks.due_marks(prev, [], labels), {"1": "было нарушено"})  # no fix: the violated one


class CheckBase(DepotBase):
    """DepotBase's depot (principles 5, 26 of priority 1; 11, 4, 5a of priority 2), the runs' transcripts, and the rule
    `gates.principles_by` as self.by says.
    """

    by = "check"

    def setUp(self):
        self.projects = tempfile.mkdtemp(prefix="team-check-")
        shutil.copytree(os.path.join(FIXTURES, "-work-depot"), os.path.join(self.projects, "-work-depot"))
        self.addCleanup(shutil.rmtree, self.projects, True)
        super().setUp()
        self.t.cfg["agents"]["projects"] = self.projects
        d = read_json(self.gh) or {}
        d["trees"] = {"*": {"README.md": "a clean tree\n", "lib/x.py": "a = 1\n"}}  # every head's, by default
        write_json(self.gh, d)

    def team(self, *argv):
        return super().team(
            "--set",
            "agents.projects=" + self.projects,
            "--set",
            "executor_bin=/nonexistent",
            "--set",
            "gates.principles_by=" + self.by,
            "--set",
            "gates.scan=" + FAKE_SCAN,  # the depot's scan of the PR's head at the stage «check» (headscan.py)
            "--set",
            'gates.scan_args=["--root", "{dir}"]',
            *argv,
        )

    def refused(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 1, out)
        return err

    def pr(self, body=GOOD, head=HEAD_A, diff=DIFF_A, n=301, branch="feat", **more):
        d = read_json(self.gh) or {}
        d.setdefault("prs", {})[str(n)] = {
            "number": n,
            "title": "PR %d" % n,  # noqa: UP031
            "state": "OPEN",
            "headRefName": branch,
            "baseRefName": "main",
            "isDraft": False,
            "body": body,
            "headRefOid": head,
            "diff": diff,
        }
        d.update(more)
        write_json(self.gh, d)

    def new_run(self, run):
        """A new run's transcript under its own id: a finished one's copy, a live one's for an id that starts as LIVE."""
        sub, of = os.path.join(self.projects, SUB), LIVE if run.startswith(LIVE) else DONE
        for ext in ("jsonl", "meta.json"):
            shutil.copy(os.path.join(sub, f"agent-{of}.{ext}"), os.path.join(sub, f"agent-{run}.{ext}"))
        return run

    def built(self, body=GOOD, size=None, run=DONE):
        """tr-0001:0 built by ag-0001 (its run: DONE, a finished one, or LIVE), PR 301 on the branch feat, then at the stage «check»."""
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok(
            "tracks",
            "car",
            "add",
            "tr-0001",
            "--title",
            "поиск",
            "--brief",
            self.brief,
            *(["--size", size] if size else []),
        )
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("agents", "attach", "ag-0001", run)
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr(body=body)
        self.ok("car", "stage", "tr-0001:0", "check")

    def checker(self, run=CHECK_RUN, ref="tr-0001:0"):
        out = self.ok("agents", "start", ref, "--role", "check", "--usage", "0.5")
        aid = out.splitlines()[0]
        self.ok("agents", "attach", aid, self.new_run(run))
        return aid

    def file(self, aid, text, ref="tr-0001:0"):
        path = os.path.join(self.files, f"check-{aid}.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return self.team("tracks", "car", "check", ref, "--agent", aid, "--file", path)

    def post(self, *more):
        return self.team("stack", "post", "st-0001", *self.handed("st-0001"), *more)

    def stage(self, ref="tr-0001:0"):
        return self.car(ref)["stage"]


class StageRoleTest(CheckBase):
    def test_a_pr_kept_with_its_repo_is_the_one_the_checker_is_given(self):
        """A car with PR 301 named by its URL and no branch: the check reads the PR in the repo kept with it, never
        the project's PR 301 (another car's).
        """
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "поиск", "--brief", self.brief)
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("agents", "attach", "ag-0001", DONE)
        tool = ("--set", 'pr_repos=["example-org/tool"]')
        self.ok(*tool, "stack", "set", "st-0001", "--pr", "https://github.com/example-org/tool/pull/301")
        self.pr(body=MISSING, head=HEAD_B, branch="another-car")  # the project's PR 301: another car's
        d = read_json(self.gh)
        d["repos"] = {"example-org/tool": {"prs": {"301": dict(d["prs"]["301"], body=GOOD, headRefOid=HEAD_A)}}}
        write_json(self.gh, d)
        self.ok(*tool, "car", "stage", "tr-0001:0", "check")
        out = self.ok(*tool, "agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("Проверить PR #301 (example-org/tool), голова aaaaaaaaaaaa", out)
        self.assertIn("Изменения: `gh pr diff 301 -R example-org/tool`", out)
        self.assertNotIn("example-org/example-project", out)

    def test_the_stage_the_role_and_what_the_checker_is_given(self):
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "поиск", "--brief", self.brief)
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        err = self.refused("car", "stage", "tr-0001:0", "check")
        self.assertIn(
            "tr-0001:0: проверка читает изменения PR, а у вагона нет PR: depot2 stack set st-0001 --pr N", err
        )
        err = self.refused("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("роль «проверка»: вагон на этапе «сборка», а роль берёт этап «проверка»", err)
        self.assertIn("роль «проверка»: у tr-0001:0 нет PR — проверять нечего", err)
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr(body=MISSING)
        self.ok("agents", "attach", "ag-0001", DONE)
        self.ok("car", "stage", "tr-0001:0", "check")
        self.assertEqual((self.stage(), Stack(self.t.state, self.t.cfg).get("st-0001")["where"]), ("check", "slot"))
        out = self.ok(
            "--set",
            "models.check=model-of-the-check",
            "agents",
            "start",
            "tr-0001:0",
            "--role",
            "check",
            "--usage",
            "0.5",
        )
        self.assertEqual(out.splitlines()[0], "ag-0002")
        for part in (
            "Проверить PR #301 (example-org/example-project), голова aaaaaaaaaaaa",
            "Изменения: `gh pr diff 301 -R example-org/example-project`",
            "бриф, из базы: `depot2 texts show tr-0001:0 --version 1` (версия 1)",
            "Строки автора (раздел «Проверка по принципам» в PR, 2)",
            "- 5: ок\n- 11: ок\n",
            "- 26 (ворота) Запись не теряется.",
            "- 4 (балл) Ничего не удаляется молча.",
            "Подать отметки: depot2 tracks car check tr-0001:0 --agent ag-0002 --file FILE",
            "отчёт сборщика и файлы его прогона в неё не входят",
            "model-of-the-check",
        ):
            self.assertIn(part, out)
        ag = Agents(self.t.state, self.t.cfg).get("ag-0002")
        self.assertEqual(
            ag["check"],
            {
                "pr": 301,
                "repo": "example-org/example-project",
                "head": HEAD_A,
                "changes": checks.changes_id(DIFF_A),
                "files": checks.changes_of(DIFF_A)["files"],
                "round": 1,
            },
        )
        self.assertNotIn("queue", ag)
        self.assertNotIn("worktree", ag)
        # back to the build with a reason, from the check; the check holds the build's line
        err = self.refused("car", "stage", "tr-0001:0", "build")
        self.assertIn("причин", err)

    def test_config(self):
        rc, _, err = self.team("--set", "gates.principles_by=agent", "board")
        self.assertEqual(rc, 1)
        self.assertIn("gates.principles_by — author или check", err)
        rc, _, err = self.team("--set", "gates.principles_since=вчера", "board")
        self.assertIn("gates.principles_since — день, YYYY-MM-DD", err)


class BesideBuildTest(CheckBase):
    """`gates.check_beside_build`: a check starts while the run that built the car lives; the car's run stays that one."""

    START = ("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")

    def run_of(self):
        """The car's run: on its object in `stack --json`, by its coupling (a locomotive's), whose context it shows."""
        o = json.loads(self.ok("stack", "--json"))["in_slots"][0]
        lead = Tracks(self.t.state, self.t.cfg).coupling.lead_run("tr-0001:0")
        spend = CarService(self.t.state, self.t.cfg, "tr-0001:0").spend()
        return (o.get("agent") or {}).get("id"), lead and lead["id"], (spend["ctx"] or {}).get("now_by")

    def test_the_check_starts_beside_the_live_build_and_the_cars_run_stays_the_builders(self):
        self.built(run=LIVE)
        self.assertEqual(self.run_of(), ("ag-0001",) * 3)
        aid = self.checker(run=LIVE + "check")  # a live one too: a copy of a finished log would end it
        self.assertEqual(aid, "ag-0002")
        self.assertEqual(self.run_of(), ("ag-0001",) * 3)
        err = self.refused(*self.START)  # one check at a time
        self.assertIn("ag-0002 (проверка) уже на вагоне", err)
        self.assertNotIn("ag-0001 (сборка) уже на вагоне", err)
        self.assertEqual(self.file(aid, BROKEN)[0], 0)  # back to the build: its live run gets the lines, not a new one
        self.assertEqual(self.stage(), "build")
        err = self.refused("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.assertIn("ag-0001 (сборка) уже на вагоне", err)
        self.ok("agents", "stop", "ag-0001", "--why", "done")
        self.assertEqual(self.run_of(), ("ag-0002",) * 3)  # the checker alone on the car: shown as before

    def test_what_the_live_build_pushes_after_the_start_makes_the_check_stale(self):
        self.built(run=LIVE)
        aid = self.checker()
        self.pr(head=HEAD_B, diff=DIFF_B)
        rc, out, err = self.file(aid, GOOD)
        self.assertEqual(rc, 0, err)
        self.assertIn("проверка уже устарела", out)
        self.assertIn("проверка ag-0002 устарела", self.post()[2])

    def test_a_locomotives_check_leaves_its_cars_in_the_builders_hands(self):
        self.ok("tracks", "add", "--title", "Поиск")
        loco = os.path.join(self.files, "loco.md")
        with open(loco, "w", encoding="utf-8") as f:
            f.write(BRIEF_TEXT + "\n## tr-0001:1 вагон\n")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "паровоз", "--brief", loco, "--size", "S")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief, "--size", "S")
        self.ok("tracks", "car", "carry", "tr-0001:0", "tr-0001:1")
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("agents", "attach", "ag-0001", LIVE)
        self.ok("agents", "next", "ag-0001", "--usage", "0.5", "--force", "--why", "its message goes in the run")
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr()
        self.ok("car", "stage", "tr-0001:0", "check")
        self.checker(run=LIVE + "check")
        lo = json.loads(self.ok("car", "show", "tr-0001:0", "--json"))["locomotive"]
        self.assertEqual((lo["run"], [x["mark"] for x in lo["cars"]]), ("ag-0001", ["hands"]))

    def test_not_before_the_pr_and_the_stage_and_not_with_the_setting_off(self):
        self.built(run=LIVE)
        err = self.refused("--set", "gates.check_beside_build=false", *self.START)
        self.assertIn("агент на вагоне — ag-0001 (сборка) уже на вагоне", err)
        self.ok("car", "stage", "tr-0001:0", "build", "--why", "more to build")
        err = self.refused(*self.START)
        self.assertIn("роль берёт этап «проверка»", err)
        self.assertIn("ag-0001 (сборка) уже на вагоне", err)
        err = self.refused("--set", "gates.check_beside_build=1", "board")
        self.assertIn("gates.check_beside_build — true или false", err)


class FreshTest(CheckBase):
    def test_the_checker_is_a_new_run_that_did_not_work_on_the_car(self):
        self.built()
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        aid = out.splitlines()[0]
        rc, _, err = self.file(aid, GOOD)
        self.assertIn("ag-0002 не может проверять tr-0001:0: к ag-0002 не привязан запуск: сначала depot2 agents", err)
        err = self.refused("agents", "attach", aid, DONE)  # the builder's run, resumed
        self.assertIn(f"запуск {DONE} держит ag-0001 (tr-0001:0): проверка tr-0001:0 — новый запуск", err)
        err = self.refused("agents", "role", "ag-0001", "check", "--usage", "0.5")
        self.assertIn("проверка — свой новый запуск", err)
        rc, _, err = self.file("ag-0001", GOOD)
        self.assertIn("ag-0001 — запуск роли «build» на tr-0001:0, а не проверка tr-0001:0", err)
        self.assertIn("ag-0001 сам работал над tr-0001:0 в роли «build»", err)
        self.assertNotIn("check", self.car())  # nothing filed by a refusal
        self.ok("agents", "attach", aid, self.new_run(CHECK_RUN))
        rc, out, err = self.file(aid, GOOD)
        self.assertEqual(rc, 0, err)
        c = self.car()["check"]
        self.assertEqual(
            (c["agent"], c["run"], c["pr"], c["head"], c["changes"]),
            (aid, CHECK_RUN, 301, HEAD_A, checks.changes_id(DIFF_A)),
        )
        row = [h for h in self.ok_history() if h["event"] == "check"][-1]
        self.assertEqual(
            (row["agent"], row["marks"], row["passed"]), (aid, {"5": "ok", "26": "na", "11": "ok", "4": "bad"}, True)
        )

    def ok_history(self):
        from depot2.tracks import Tracks

        return Tracks(self.t.state, self.t.cfg).history()


class GateTest(CheckBase):
    def test_the_gates_count_the_checkers_marks_not_the_authors(self):
        self.built(body=MISSING)  # the author's lines miss 26
        err = self.post()[2]  # at the check with no check filed
        self.assertIn("принципы, ворота: проверки ещё нет (свежий агент: depot2 agents start REF --role check)", err)
        aid = self.checker()
        rc, out, err = self.file(aid, GOOD)
        self.assertEqual(rc, 0, err)
        self.assertIn("проверка ag-0002: раздел — строк 4 (ок 2 · не касается 1 · нарушен 1)", out)
        self.assertIn("tr-0001:0: ворота пройдены (проверка ag-0002)", out)
        self.assertIn("ворота засчитывают проверку: дальше приёмка — depot2 stack post st-0001", out)
        self.assertNotIn("marks", self.car())  # the PR's body is not touched, its lines not read yet
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertIn("st-0001: ворота пройдены (проверка ag-0002) · балл +1 из 3", out)  # the score: the author's 11
        self.assertEqual(self.stage(), "acceptance")
        self.assertEqual({k: v["by"] for k, v in self.car()["marks"].items()}, {"5": "PR #301", "11": "PR #301"})

    def test_violated_sends_the_car_back_and_the_next_check_is_a_new_agents(self):
        self.built()
        err = self.refused("car", "stage", "tr-0001:0", "acceptance")
        self.assertIn("stack post", err)
        aid = self.checker()
        rc, out, err = self.file(aid, BROKEN)
        self.assertEqual(rc, 0, err)
        why = "проверка ag-0002: нарушен — 5: экземпляр без издания; взамен связь"
        self.assertIn("tr-0001:0 → «сборка»: " + why, out)
        row = self.car()["stages"][-1]
        self.assertEqual((row["from"], row["stage"], row["why"]), ("check", "build", why))
        self.assertEqual(Stack(self.t.state, self.t.cfg).get("st-0001")["where"], "slot")  # its line stays
        err = self.post()[2]  # a direct way from the build is closed, and the check said violated
        self.assertIn("принципы, ворота: сначала этап «проверка»; нарушен — 5", err)
        self.ok("car", "stage", "tr-0001:0", "check")
        rc, _, err = self.file(aid, GOOD)
        self.assertIn("ag-0002 запущен раньше, чем вагон пришёл на проверку", err)
        aid2 = self.checker(run="c0ffee02check")
        self.assertEqual(self.file(aid2, GOOD)[0], 0)
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertIn("(проверка ag-0003)", out)

    def test_a_stale_check_is_not_counted_and_the_base_merged_in_keeps_it(self):
        self.built()
        aid = self.checker()
        self.assertEqual(self.file(aid, GOOD)[0], 0)
        self.pr(head=HEAD_B, diff=DIFF_B)  # a new commit with code
        err = self.post()[2]
        self.assertIn("проверка ag-0002 устарела: собственные изменения PR поменялись (aaaaaaa → bbbbbbb)", err)
        too_big = "HTTP 406: Sorry, the diff exceeded the maximum number of files (300)"
        self.pr(head=HEAD_C, diff=DIFF_A, gh_error={"pr diff": [too_big]})
        err = self.post()[2]
        self.assertIn("проверку ag-0002 не сравнить с PR сейчас: gh pr diff 301: " + too_big, err)
        self.pr(head=HEAD_C, diff=DIFF_A_MERGED)  # main merged in: the head moved, the PR's own changes did not
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertIn("ворота пройдены (проверка ag-0002)", out)

    def test_a_binary_alone_replaced_makes_the_check_and_the_scan_stale(self):
        png = "diff --git a/i.png b/i.png\nindex 20b5be9..88f3700 100644\nBinary files a/i.png and b/i.png differ\n"
        self.built(body=GOOD)
        self.pr(body=GOOD, diff=DIFF_A + png)
        self.assertEqual(self.file(self.checker(), GOOD)[0], 0)
        self.pr(head=HEAD_C, body=GOOD, diff=DIFF_A_MERGED + png)  # the base merged in: the same picture
        self.assertEqual(self.post()[0], 0)
        scanned = self.car()["scan"]["head"]
        self.pr(head=HEAD_B, body=GOOD, diff=DIFF_A_MERGED + png.replace("88f3700", "2c81034"))
        rc, out, err = self.team("merge", "add", "301", "--word", "мердж")
        self.assertEqual(rc, 1)
        self.assertIn("проверка ag-0002 устарела: собственные изменения PR поменялись", out + err)
        self.assertNotEqual(self.car()["scan"]["head"], scanned)

    def test_merge_add_takes_the_checkers_marks(self):
        self.built(body=GOOD)
        aid = self.checker()
        self.file(aid, "## Проверка по принципам\n- 5: ок\n- 26: ок\n")
        self.assertEqual(self.post()[0], 0)
        self.pr(body=BROKEN, head=HEAD_B, diff=DIFF_B)  # a commit with code after the post
        err = self.refused("merge", "add", "301", "--word", "301 — мердж")
        self.assertIn("проверка ag-0002 устарела", err)
        self.pr(body=BROKEN)  # the author's section says 5 violated after the post: the checker's counts
        rc, out, err = self.team("merge", "add", "301", "--word", "301 — мердж")
        self.assertEqual(rc, 0, err)
        self.assertIn("tr-0001:0: ворота пройдены (проверка ag-0002)", out)
        e = read_json(self.t.state.path("merge-queue.json"))["entries"][-1]
        self.assertEqual((e["principles"]["by"], e["principles"]["check"]["agent"]), ("check", aid))

    def test_a_mark_by_hand_is_the_owners_word(self):
        self.built()
        aid = self.checker()
        self.file(aid, BROKEN)  # 5 violated: back to the build
        self.ok("car", "stage", "tr-0001:0", "check")
        aid2 = self.checker(run="c0ffee02check")
        self.file(aid2, BROKEN)  # again
        self.ok("car", "stage", "tr-0001:0", "check")
        err = self.refused("tracks", "car", "check", "tr-0001:0", "5", "ок")
        self.assertIn("отметка вручную — слово владельца", err)
        out = self.ok("tracks", "car", "check", "tr-0001:0", "5", "ок", "--why", "владелец: издание есть")
        self.assertIn("Откуда: ag-0003; вручную: 5.", out)
        aid3 = self.checker(run="c0ffee03check")
        rc, out, err = self.file(aid3, BROKEN)  # the checker says 5 violated, the owner's word holds
        self.assertEqual(rc, 0, err)
        self.assertNotIn("→ «сборка»", out)
        self.assertEqual(self.stage(), "check")
        m = self.car()["marks"]["5"]
        self.assertEqual((m["mark"], m["by"], m["why"]), ("ok", "вручную", "владелец: издание есть"))
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertIn(", вручную: 5", Stack(self.t.state, self.t.cfg).md())


def section(*lines):
    return "## Проверка по принципам\n" + "".join(f"- {x}\n" for x in lines)


FIRST = section(
    "5: нарушен — экземпляр без издания (lib/x.py:2)", "26: ок — lib/y.py:7", "11: не касается", "4: ок — lib/x.py:2"
)


class ByFixTest(CheckBase):
    """`gates.recheck_by_fix`: a check after another judges what was violated and what the fix since touches."""

    OFF = ("--set", "gates.recheck_by_fix=false")

    def checked(self, text=FIRST, head=HEAD_B, diff=DIFF_B):
        """tr-0001:0 checked by ag-0002 on HEAD_A, then a fix on head and the car at the check again."""
        self.built()
        self.assertEqual(self.file(self.checker(), text)[0], 0)
        self.pr(head=head, diff=diff)
        if self.stage() == "build":
            self.ok("car", "stage", "tr-0001:0", "check")

    def marks(self):
        """{label: (the mark, the run that gave it: a mark that stood, else None)}"""
        return {k: (m["mark"], m.get("agent")) for k, m in self.car()["check"]["marks"].items()}

    def test_only_what_was_violated_and_what_the_fix_touches_is_judged_anew(self):
        self.checked(diff=DIFF_A_MERGED.replace("+b = 2", "+b = 3"))  # main merged in too: not of the fix
        self.assertEqual(self.car()["scan"]["head"], HEAD_B)  # the scan is anew and whole
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("Вторая проверка, по правке: ag-0002 проверил aaaaaaa", out)
        self.assertIn(f"в файлах: 1 (влитая база не в счёт). Правка: `git diff {HEAD_A} {HEAD_B} -- lib/x.py`", out)
        self.assertIn("Судить заново: 5 (было нарушено); 4 (lib/x.py); и каждый другой принцип", out)
        self.ok("agents", "attach", "ag-0003", self.new_run("c0ffee02check"))
        before = json.dumps(self.car(), sort_keys=True)
        for text in (section("5: ок — lib/x.py:2"), section("4: ок — lib/x.py:2"), section("26: ок")):
            rc, _, err = self.file("ag-0003", text)
            self.assertEqual(rc, 1)
            self.assertIn("проверка продолжает ag-0002 (aaaaaaa), и это судят заново", err)
        self.assertIn("5 (было нарушено); 4 (lib/x.py); ничего не подано", err)
        self.assertEqual(json.dumps(self.car(), sort_keys=True), before)
        rc, out, err = self.file("ag-0003", section("5: ок — lib/x.py:2", "4: ок — lib/x.py:2"))
        self.assertEqual(rc, 0, err)
        self.assertIn("остаются за ag-0002 (aaaaaaa), правка их не касается: 26, 11", out)
        self.assertIn("ворота пройдены (проверка ag-0003)", out)
        c = self.car()["check"]
        self.assertEqual((c["agent"], c["head"]), ("ag-0003", HEAD_B))
        self.assertEqual(
            self.marks(), {"5": ("ok", None), "4": ("ok", None), "26": ("ok", "ag-0002"), "11": ("na", "ag-0002")}
        )
        shown = self.ok("car", "show", "tr-0001:0")
        self.assertIn("Запись не теряется. — ок: lib/y.py:7 (ag-0002)", shown)  # who judged it
        self.assertIn("- 5 (ворота) Модель как в библиотеке. — ок: lib/x.py:2 (ag-0003)", shown)
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)

    def test_a_fix_never_passes_the_gates_with_no_second_check(self):
        self.checked(section("5: ок — lib/y.py:7", "26: ок — lib/y.py:7"))  # no line names the file of the fix
        self.assertIn("проверка ag-0002 устарела", self.post()[2])
        aid = self.checker(run="c0ffee02check")
        rc, _, err = self.file(aid, section())  # nor with a file that judges nothing
        self.assertEqual(rc, 1)
        self.assertIn("хотя бы один принцип, которого касается правка", err)
        self.assertEqual(self.file(aid, section("26: ок — lib/x.py:2"))[0], 0)
        self.assertEqual(self.marks(), {"26": ("ok", None), "5": ("ok", "ag-0002")})
        self.pr(head=HEAD_C, diff=DIFF_A)  # the check is bound to the head it judged
        self.assertIn("проверка ag-0003 устарела", self.post()[2])
        self.pr(head=HEAD_B, diff=DIFF_B)
        self.assertEqual(self.post()[0], 0)

    def test_a_mark_that_stood_keeps_its_run_until_a_fix_touches_it(self):
        self.checked()
        self.assertEqual(self.file(self.checker(run="c0ffee02check"), section("5: ок — x.py", "4: ок — x.py"))[0], 0)
        self.pr(head=HEAD_C, diff=DIFF_B + DIFF_Z)  # a new file: no line names it
        aid = self.checker(run="c0ffee03check")
        self.assertEqual(self.file(aid, section("4: нарушен — lib/z.py"))[0], 0)
        self.assertEqual(
            self.marks(), {"4": ("bad", None), "5": ("ok", "ag-0003"), "26": ("ok", "ag-0002"), "11": ("na", "ag-0002")}
        )
        self.assertEqual(self.file(aid, section("4: ок — lib/z.py"))[0], 0)  # its own file again: the rest is there
        self.assertEqual(self.marks()["26"], ("ok", "ag-0002"))
        self.pr(head="d" * 40, diff=DIFF_B.replace("+new", "+newer") + DIFF_Z)  # lib/y.py: 26's line names it
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("Судить заново: 26 (lib/y.py); и каждый", out)

    def test_off_and_after_a_check_that_kept_no_files_the_whole_is_checked(self):
        self.checked()
        out = self.ok(*self.OFF, "agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertNotIn("Вторая проверка", out)
        self.ok("agents", "attach", "ag-0003", self.new_run("c0ffee02check"))
        self.assertNotIn("over", Agents(self.t.state, self.t.cfg).get("ag-0003")["check"])
        rc, out, err = self.file("ag-0003", section("5: ок"))  # not told to go on from ag-0002: nothing stands
        self.assertEqual(rc, 0, err)
        self.assertIn("нет строки — 26", out)
        self.assertEqual(self.marks(), {"5": ("ok", None)})
        tr = Tracks(self.t.state, self.t.cfg)
        tr.car("tr-0001:0")[1]["check"].pop("files")  # as a check of before
        tr._save("test", "tr-0001")
        self.pr(head=HEAD_C, diff=DIFF_A)
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertNotIn("Вторая проверка", out)
        err = self.refused("--set", "gates.recheck_by_fix=null", "board")
        self.assertIn("gates.recheck_by_fix — true или false", err)


SEC222 = """### 222 — противоречия и известные ошибки
- искал: «проверка по принципам», «ворота вагона»
"""


class Memory222Test(CheckBase):
    """The checker's sub-section «222»: parsed, required from `gates.mem222_since`, a «violated» in it holds the car
    like priority 1.
    """

    def team(self, *argv):
        return super().team("--set", "gates.mem222_since=" + self.since, *argv)

    since = "2000-01-01"

    def test_the_sub_section_is_read_and_its_lines_do_not_mix_with_the_principles(self):
        from depot2 import marks

        p = marks.parse(GOOD + SEC222 + "- 12345678: ок — запись об игре\n- 3f2a9c1b: нарушен — второе правило\n")
        self.assertEqual(sorted(p["marks"]), ["11", "26", "4", "5"])
        self.assertEqual(p["unknown"], [])
        m = p["m222"]
        self.assertEqual(m["searched"], ["проверка по принципам", "ворота вагона"])
        self.assertEqual([(i["id"], i["mark"]) for i in m["items"]], [("12345678", "ok"), ("3f2a9c1b", "bad")])
        none = marks.parse(GOOD + '### 222 — contradictions\n- searched: "a", "b"\n- no findings\n')["m222"]
        self.assertEqual((none["searched"], none["none"], none["items"]), (["a", "b"], True, []))
        self.assertFalse(marks.parse(GOOD)["m222"]["found"])

    def test_a_filing_without_the_sub_section_or_its_searched_line_is_refused_from_the_day(self):
        self.built()
        aid = self.checker()
        for text in (GOOD, GOOD + "### 222 — противоречия и известные ошибки\n- находок нет\n"):
            rc, _, err = self.file(aid, text)
            self.assertEqual(rc, 1)
            self.assertIn("в файле нет подраздела «222 — противоречия и известные ошибки» со строкой «искал: …»", err)
            self.assertNotIn("check", self.car())  # nothing written
        self.assertEqual(self.file(aid, GOOD + SEC222 + "- находок нет\n")[0], 0)

    def test_a_principle_line_after_the_sub_section_is_a_principle_again(self):
        from depot2 import marks

        tail = "- 12345678: ок — запись\n- 7: ок\n"
        p = marks.parse(GOOD + SEC222 + tail)  # 222 after the principles, then a principle's line
        self.assertIn("7", p["marks"])
        self.assertEqual([i["id"] for i in p["m222"]["items"]], ["12345678"])
        first = SEC222 + "- находок нет\n- 7: ок\n- 8: нарушен — x\n"  # 222 first, no new heading
        p = marks.parse("## Проверка по принципам\n" + first + "\n" + GOOD.split("\n", 1)[1])
        self.assertTrue(p["m222"]["none"])
        self.assertEqual((p["marks"]["7"]["mark"], p["marks"]["8"]["mark"]), ("ok", "bad"))
        self.assertEqual(p["m222"]["junk"], [])
        mid = marks.parse("## Проверка по принципам\n- 4: ок\n" + SEC222 + "- 5: нарушен — y\n- 6: ок\n")
        self.assertEqual(sorted(mid["marks"]), ["4", "5", "6"])
        self.assertEqual(mid["marks"]["5"]["mark"], "bad")

    def test_an_unreadable_line_in_the_sub_section_refuses_the_filing(self):
        from depot2 import marks

        p = marks.parse(GOOD + SEC222 + "- запись 3f2a9c1b: нарушен\n")
        self.assertEqual([j[1] for j in p["m222"]["junk"]], ["- запись 3f2a9c1b: нарушен"])
        self.built()
        aid = self.checker()
        rc, _, err = self.file(aid, GOOD + SEC222 + "- запись 3f2a9c1b: нарушен\n")
        self.assertEqual(rc, 1)
        self.assertIn("запись 3f2a9c1b: нарушен", err)
        self.assertNotIn("check", self.car())

    def test_before_the_day_it_is_not_required(self):
        self.since = "2999-01-01"
        self.built()
        aid = self.checker()
        rc, out, err = self.file(aid, GOOD)
        self.assertEqual(rc, 0, err)
        self.assertIn("ворота пройдены (проверка ag-0002)", out)

    def test_violated_in_222_stops_the_car_like_a_gate(self):
        self.built()
        aid = self.checker()
        text = (
            GOOD + SEC222 + "- 3f2a9c1b: нарушен — запись решала иначе (lib/x.py:2)\n- 0a1b2c3d: ок — запись учтена\n"
        )
        rc, out, err = self.file(aid, text)
        self.assertEqual(rc, 0, err)
        self.assertIn("нарушен в проверке по 222 — 3f2a9c1b", out)
        self.assertIn("tr-0001:0 → «сборка»", out)
        self.assertEqual(self.stage(), "build")
        shown = self.ok("tracks", "car", "check", "tr-0001:0")
        self.assertIn("222 — противоречия и известные ошибки", shown)
        self.assertIn("3f2a9c1b: нарушен — запись решала иначе", shown)
        self.assertIn("искал: проверка по принципам; ворота вагона", self.ok("car", "show", "tr-0001:0"))
        self.ok("car", "stage", "tr-0001:0", "check")
        err = self.post()[2]
        self.assertIn("нарушен в проверке по 222 — 3f2a9c1b", err)
        aid2 = self.checker(run="c0ffee02check")
        rc, _, err = self.file(aid2, GOOD + SEC222 + "- находок нет\n")  # the violated entry is judged anew, not lost
        self.assertEqual(rc, 1)
        self.assertIn("222 3f2a9c1b (было нарушено)", err)
        self.assertEqual(self.file(aid2, GOOD + SEC222 + "- 3f2a9c1b77: ок — поправлено\n")[0], 0)
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.stage(), "acceptance")

    def test_the_start_names_the_step_and_the_check_keeps_the_sub_section(self):
        self.built()
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("Шаг 222:", out)
        aid = out.splitlines()[0]
        self.ok("agents", "attach", aid, self.new_run(CHECK_RUN))
        self.assertEqual(self.file(aid, GOOD + SEC222 + "- находок нет\n")[0], 0)
        self.assertEqual(self.post()[0], 0)
        rec = self.car()
        self.assertIn("m222", rec["check"])


class LocomotiveTest(CheckBase):
    def test_one_check_marks_every_car_the_locomotive_pulls(self):
        loco = os.path.join(self.files, "loco.md")
        with open(loco, "w", encoding="utf-8") as f:
            f.write(BRIEF_TEXT + "\n## tr-0001:1 вагон\n")
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "паровоз", "--brief", loco, "--size", "S")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief, "--size", "S")
        self.ok("tracks", "car", "carry", "tr-0001:0", "tr-0001:1")
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("agents", "attach", "ag-0001", DONE)
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr()
        self.ok("car", "stage", "tr-0001:0", "check")
        self.assertEqual(self.stage("tr-0001:1"), "check")  # it follows its locomotive
        self.ok("agents", "stop", "ag-0001", "--why", "the PR of both cars is done")
        err = self.refused("agents", "start", "tr-0001:1", "--role", "check", "--usage", "0.5")
        self.assertIn("tr-0001:1 едет с tr-0001:0, а прицепленный вагон проверяют в проверке паровоза", err)
        aid = self.checker()
        rc, _, err = self.file(aid, GOOD, ref="tr-0001:1")
        self.assertIn("tr-0001:1 едет с tr-0001:0: его отметки приходят с проверкой паровоза", err)
        text = (
            "## Проверка по принципам\n- 5: ок\n- 26: не касается\n\n"
            "## tr-0001:1 — вагон\n### Проверка по принципам\n- 5: нарушен — своя модель у вагона\n- 26: ок\n"
        )
        rc, out, err = self.file(aid, text)
        self.assertEqual(rc, 0, err)
        self.assertIn("tr-0001:1 (прицеплен): свой раздел — ворота не пройдены: нарушен — 5", out)
        self.assertIn("tr-0001:0 → «сборка»: проверка ag-0002: нарушен — tr-0001:1 5: своя модель у вагона", out)
        lead, pulled = self.car("tr-0001:0")["check"], self.car("tr-0001:1")["check"]
        self.assertEqual((lead["marks"]["5"]["mark"], pulled["marks"]["5"]["mark"]), ("ok", "bad"))
        self.assertEqual((pulled["own"], pulled["agent"], pulled["head"]), (True, aid, HEAD_A))
        self.assertEqual((self.stage("tr-0001:0"), self.stage("tr-0001:1")), ("build", "build"))
        # the second check, by the fix: each car's own marks stand or are judged anew
        self.pr(head=HEAD_B, diff=DIFF_B)
        self.ok("car", "stage", "tr-0001:0", "check")
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertIn("5 (строка не называет файла PR); tr-0001:1 5 (было нарушено); tr-0001:1 26 (строка", out)
        self.ok("agents", "attach", "ag-0003", self.new_run("c0ffee02check"))
        head = "## Проверка по принципам\n- 5: ок — lib/x.py:2\n\n## tr-0001:1 — вагон\n### Проверка по принципам\n"
        rc, _, err = self.file("ag-0003", head + "- 26: ок — lib/x.py:2\n")
        self.assertEqual(rc, 1)
        self.assertIn("нужна строка на каждое: tr-0001:1 5 (было нарушено); ничего не подано", err)
        rc, _, err = self.file("ag-0003", section("5: ок — lib/x.py:2"))  # the lead's «ok» does not clear the car's own
        self.assertEqual(rc, 1)
        self.assertIn("tr-0001:1 5 (было нарушено); tr-0001:1 26 (строка", err)
        rc, out, err = self.file("ag-0003", head + "- 5: ок — lib/x.py:2\n- 26: ок — lib/x.py:2\n")
        self.assertEqual(rc, 0, err)
        lead, pulled = self.car("tr-0001:0")["check"], self.car("tr-0001:1")["check"]
        self.assertEqual((lead["marks"]["26"]["mark"], lead["marks"]["26"]["agent"]), ("na", aid))
        self.assertEqual((pulled["marks"]["5"]["mark"], pulled["head"]), ("ok", HEAD_B))
        self.assertIn("ворота пройдены (проверка ag-0003)", out)

    def test_a_car_coupled_after_the_first_check_has_the_locomotive_checked_whole(self):
        self.built()
        self.assertEqual(self.file(self.checker(), FIRST)[0], 0)
        self.ok("tracks", "car", "add", "tr-0001", "--title", "позже", "--brief", self.brief, "--size", "S")
        self.ok("tracks", "car", "carry", "tr-0001:0", "tr-0001:1", "--force", "--why", "едет вместе")
        self.pr(head=HEAD_B, diff=DIFF_B)
        self.ok("car", "stage", "tr-0001:0", "check")
        out = self.ok("agents", "start", "tr-0001:0", "--role", "check", "--usage", "0.5")
        self.assertNotIn("Вторая проверка", out)
        self.ok("agents", "attach", "ag-0003", self.new_run("c0ffee02check"))
        rc, out, err = self.file("ag-0003", section("5: ок — x.py", "4: ок — x.py"))  # by the fix alone
        self.assertEqual(rc, 0, err)
        for ref in ("tr-0001:0", "tr-0001:1"):  # nobody judged 26 for the later car: it stands for neither
            self.assertEqual(sorted(self.car(ref)["check"]["marks"]), ["4", "5"])
        self.assertIn("нет строки — 26", self.post()[2])
        rc, out, err = self.team("merge", "add", "301", "--word", "мердж")
        self.assertEqual(rc, 1)
        self.assertIn("нет строки — 26", out + err)
        self.assertEqual(self.file("ag-0003", section("26: ок — x.py"))[0], 0)  # it files the rest: whole now
        self.assertEqual(self.post()[0], 0)


class OldCarsTest(CheckBase):
    by = "author"

    def test_the_cars_handed_in_before_the_day_keep_the_authors_lines(self):
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "старый", "--brief", self.brief)
        self.ok("tracks", "car", "stack", "tr-0001:0", "--start")
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr()
        self.assertEqual(self.post()[0], 0)  # handed in under the author's rule
        self.ok("tracks", "car", "add", "tr-0001", "--title", "в сборке", "--brief", self.brief)
        self.ok("tracks", "car", "stack", "tr-0001:1", "--start")
        self.ok("stack", "set", "st-0002", "--pr", "302", "--branch", "feat-2")
        self.pr(n=302, branch="feat-2")
        self.by = "check"
        today = datetime.date.today().isoformat()
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        err = self.refused("--set", "gates.principles_since=" + today, "merge", "add", "301", "--word", "мердж")
        self.assertIn("проверки ещё нет", err)  # handed in on the day: under the rule
        self.assertEqual(self.car()["scan"]["verdict"], "clean")  # and the depot scanned its head (headscan.py)
        before = json.dumps(self.car(), sort_keys=True)
        err = self.refused("--set", "gates.principles_since=" + tomorrow, "stack", "post", "st-0002", *self.handed(""))
        self.assertIn("сначала этап «проверка»", err)  # a car in its build is under the rule from any day
        self.assertEqual(json.dumps(self.car(), sort_keys=True), before)  # the old car is not touched
        rc, out, err = self.team(
            "--set", "gates.principles_since=" + tomorrow, "merge", "add", "301", "--word", "мердж"
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("tr-0001:0: ворота пройдены · балл 0 из 3", out)  # the author's lines, no check
        self.assertNotIn("check", self.car())
        self.assertFalse(migrate.pending(self.t.state))  # no schema step: nothing of before changes form


class AuthorRuleTest(CheckBase):
    by = "author"

    def test_a_check_under_the_authors_rule_is_shown_beside_and_does_not_count(self):
        self.built()
        aid = self.checker()
        rc, out, err = self.file(aid, BROKEN)
        self.assertEqual(rc, 0, err)
        self.assertNotIn("→ «сборка»", out)  # the gates count the author's lines: no way back by the check
        self.assertEqual(self.stage(), "check")
        out = self.ok("tracks", "car", "check", "tr-0001:0", "--from-pr")
        self.assertIn("Приоритет 1 считается по строкам автора (gates.principles_by: author)", out)
        self.assertIn("— рядом с авторскими (gates.principles_by: author).", out)
        self.assertIn("Расходятся (≠): 5, 26.", out)
        rc, out, err = self.post()
        self.assertEqual(rc, 0, err)


class ViewsTest(CheckBase):
    def test_both_sides_in_every_view(self):
        self.built(body=MISSING)
        aid = self.checker()
        self.file(aid, GOOD)
        out = self.ok("tracks", "car", "check", "tr-0001:0", "--from-pr")  # the author's lines read, not stale
        self.assertIn("| Принцип | Приоритет | Автор | Проверяющий | Засчитано | ≠ |", out)
        self.assertIn("Приоритет 1 считается по отметкам проверяющего (gates.principles_by: check)", out)
        self.assertIn("PR #301 на aaaaaaa — засчитана в приоритете 1.", out)
        self.assertIn(
            "| 26. Запись не теряется. | 1 — ворота | не проверен | не касается | не касается (ag-0002) | ≠ |", out
        )
        self.assertIn(
            "| 5. Модель как в библиотеке. | 1 — ворота | ок (PR #301) | ок — как в библиотеке | ок (ag-0002) |  |", out
        )
        self.assertIn("Расходятся (≠): 26, 4.", out)
        out = self.ok("car", "show", "tr-0001:0")
        self.assertIn("Проверка: ag-0002, ", out)
        self.assertIn(
            "- 26 (ворота) Запись не теряется. — не касается (ag-0002) · автор не проверен · проверяющий не касается ≠",
            out,
        )
        j = json.loads(self.ok("car", "show", "tr-0001:0", "--json"))["principles"]
        self.assertEqual((j["by"], j["check"]["agent"], j["differ"]), ("check", aid, ["26", "4"]))
        item = next(i for i in j["items"] if i["label"] == "26")
        self.assertEqual((item["author"], item["checker"], item["mark"], item["differ"]), (None, "na", "na", True))
        board = json.loads(self.ok("board", "--json"))
        it = next(i for c in board["columns"] for i in c["items"] if i["ref"] == "tr-0001:0")
        self.assertEqual((it["stage"], it["principles"]["by"], it["principles"]["passed"]), ("check", "check", True))
        self.assertIn("Проверка: ag-0002", it["principles"]["check_text"])
        self.assertIn("| проверка |", self.ok("stack"))  # the stack's line shows the stage


if __name__ == "__main__":
    unittest.main()
