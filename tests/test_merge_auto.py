import json
import os
import sys
import unittest

from helpers import HERE
from test_merge import MergeBase

from depot2 import merge, mergeauto

FAKE_GEN = os.path.join(HERE, "fake_gen.py")
MAP0 = "files: 3\n\na.txt\nb.txt\nc.txt\n"


class AutoBase(MergeBase):
    def setUp(self):
        super().setUp()
        self.genlog = os.path.join(self.tmp, "gen.jsonl")
        os.environ["FAKE_GEN_LOG"] = self.genlog
        self.sets += [
            "merge.auto.generated.cmd=" + json.dumps([sys.executable, FAKE_GEN, "generated"]),
            "merge.auto.snapshots.cmd=" + json.dumps([sys.executable, FAKE_GEN, "snapshots", "{test}", "-u"]),
            "merge.auto.golden.cmd=" + json.dumps([sys.executable, FAKE_GEN, "golden", "{remote}/{branch}", "{out}"]),
            "merge.net_retry_s=0",
        ]

    def write(self, d, files):
        for name, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, name)), exist_ok=True)
            with open(os.path.join(d, name), "w") as f:
                f.write(text)

    def log(self, ref):
        return "\n".join(self.entry(ref)["log"])

    def show(self, ref, path):
        return self.g(self.tmp, "--git-dir", self.bare, "show", f"{ref}:{path}")

    def trial_refs(self):
        return self.g(self.tmp, "--git-dir", self.bare, "for-each-ref", "--format=%(refname)", "refs/heads/mq/").split()

    def pushed_to(self, name):
        return [p for p in self.pushes() if any(a.endswith("refs/heads/" + name) or a == name for a in p["argv"])]

    def gens(self, what):
        if not os.path.exists(self.genlog):
            return []
        with open(self.genlog) as f:
            return [json.loads(ln) for ln in f if json.loads(ln)["argv"][0] == what]


class AdditionsTest(AutoBase):
    BASE = "# T\n\nintro\n\n| k | v |\n| a | 1 |\n\nend\n"

    def test_both_sides_only_added_one_merge_commit_and_a_journal_line(self):
        self.main_commit({"README.md": self.BASE})
        self.pr(
            301, "feat-a", {"README.md": self.BASE.replace("| a | 1 |\n", "| a | 1 |\n| b | 2 |\n") + "\nbranch note\n"}
        )
        before = self.bare_head("refs/heads/feat-a")
        self.main_commit({"README.md": self.BASE.replace("| a | 1 |\n", "| a | 1 |\n| c | 3 |\n") + "\nmain note\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        # the rows of one table join with no blank line; two paragraphs get one; the branch's first, then main's
        self.assertEqual(
            self.show("main", "README.md"),
            "# T\n\nintro\n\n| k | v |\n| a | 1 |\n| b | 2 |\n| c | 3 |\n\nend\n\nbranch note\n\nmain note",
        )
        self.assertIn("очередь разрешила сама в мердже origin/main (", out)
        self.assertIn("README.md: both sides only added (2 places): the branch's lines, then main's", self.log(301))
        head = self.g(self.clone, "rev-parse", "refs/heads/feat-a")
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", head + "^1"), before)  # one commit
        msg = self.g(self.tmp, "--git-dir", self.bare, "log", "-1", "--format=%B", head)
        self.assertTrue(msg.startswith("Merge origin/main ("), msg)
        self.assertIn("Resolved by the merge queue:\n- README.md: both sides only added", msg)
        self.assertEqual(len(self.pushed_to("feat-a")), 1)

    def test_a_change_of_common_text_stops_as_before(self):
        self.main_commit({"README.md": self.BASE})
        self.pr(301, "feat-a", {"README.md": self.BASE.replace("intro", "outro, said the branch")})
        self.main_commit({"README.md": self.BASE.replace("intro", "intro, said main")})
        self.team("merge", "add", "301", "--word", "мердж")
        wt = os.path.join(self.wt, "feat-a")
        head = self.g(wt, "rev-parse", "HEAD")
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn("СТОП: нет готового разрешения для README.md (", out)
        self.assertIn("--from <разрешённый файл> (both sides changed the common text at line 3)", out)
        self.assertEqual(self.g(wt, "rev-parse", "HEAD"), head)  # the branch's worktree as it was
        self.assertEqual(self.g(wt, "status", "--porcelain"), "")
        self.assertEqual(self.pushes(), [])


class GeneratedTest(AutoBase):
    def test_the_code_map_takes_mains_side_and_is_rebuilt(self):
        self.main_commit({"docs/GENERATED.md": MAP0})
        self.pr(301, "feat-a", {"d.txt": "d\n", "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + "d.txt\n"})
        self.main_commit({"c2.txt": "c2\n", "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + "c2.txt\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.show("main", "docs/GENERATED.md"), "files: 5\n\na.txt\nb.txt\nc.txt\nc2.txt\nd.txt")
        self.assertIn("docs/GENERATED.md: main's side, rebuilt (`", self.log(301))
        self.assertEqual(len(self.gens("generated")), 1)
        self.assertFalse(os.path.exists(self.marker))

    def test_a_map_git_merged_stale_is_rebuilt_in_the_same_commit(self):
        self.main_commit({"docs/GENERATED.md": MAP0})
        self.pr(301, "feat-a", {"d.txt": "d\n", "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + "d.txt\n"})
        self.main_commit({"0.txt": "0\n", "docs/GENERATED.md": "files: 4\n\n0.txt\n" + MAP0.split("\n\n", 1)[1]})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.show("main", "docs/GENERATED.md"), "files: 5\n\n0.txt\na.txt\nb.txt\nc.txt\nd.txt")
        self.assertIn("docs/GENERATED.md: git's merge of it was stale, rebuilt", self.log(301))

    def snapshot_repo(self, broken=False):
        self.main_commit(
            {
                "strings.txt": "hello\n",
                "test/parser.test.ts": "// the strings\n",
                "test/__snapshots__/parser.test.ts.snap": "snap: hello\n",
            }
        )
        self.pr(
            301,
            "feat-a",
            {
                "strings.txt": "hello\nzeta\n" + ("BROKEN\n" if broken else ""),
                "test/__snapshots__/parser.test.ts.snap": "snap: hello zeta\n",
            },
        )
        self.main_commit(
            {"strings.txt": "alpha\nhello\n", "test/__snapshots__/parser.test.ts.snap": "snap: alpha hello\n"}
        )
        self.team("merge", "add", "301", "--word", "мердж")

    def test_a_snapshot_takes_mains_side_and_its_test_updates_it(self):
        self.snapshot_repo()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.show("main", "test/__snapshots__/parser.test.ts.snap"), "snap: alpha hello zeta")
        self.assertIn("test/__snapshots__/parser.test.ts.snap: main's side, then `", self.log(301))
        self.assertIn("test/parser.test.ts -u`: green", self.log(301))

    def test_a_snapshot_whose_test_is_red_after_the_update_stops(self):
        self.snapshot_repo(broken=True)
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn("СТОП: test/__snapshots__/parser.test.ts.snap: сторона main, затем `", out)
        self.assertIn("красный (код выхода 1)", out)
        self.assertEqual(self.pushes(), [])

    def golden_repo(self):
        g = "test/golden/ranking.golden.json"
        self.main_commit({"ranking.txt": "s1\n", g: "golden of s1\n"})
        self.pr(301, "feat-a", {"ranking.txt": "s1\ns-branch\n", g: "golden of s-branch s1\n"})
        self.main_commit({"ranking.txt": "s-main\ns1\n", g: "golden of s-main s1\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        return g

    def test_the_golden_takes_mains_side_and_is_re_recorded_after_the_push(self):
        g = self.golden_repo()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.show("main", g), "golden of s-branch s-main s1")
        self.assertEqual(len(self.pushed_to("feat-a")), 2)
        head = self.g(self.clone, "rev-parse", "refs/heads/feat-a")
        self.assertEqual(
            self.g(self.tmp, "--git-dir", self.bare, "log", "-1", "--format=%s", head), f"Re-record {g} on the merge"
        )
        self.assertIn(f"{g} из main в ", self.log(301))
        self.assertEqual(self.gens("golden")[0]["argv"][1], "origin/feat-a")
        self.assertIsNone(self.entry(301).get("golden_pending"))
        # the trial goes with the re-record's push, not with the sync's (its head is re-recorded at once)
        trials = [p for p in self.pushed_to("mq/301") if "--delete" not in p["argv"]]
        self.assertEqual(len(trials), 1)
        self.assertIn(f"{head}:refs/heads/mq/301", trials[0]["argv"])
        self.assertEqual(self.entry(301)["trial"]["sha"], head)

    def test_a_failed_re_record_stops_and_the_resume_tries_it_again(self):
        g = self.golden_repo()
        os.environ["FAKE_GEN_GOLDEN_FAIL"] = "1"
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn(f"СТОП: перезапись {g} на feat-a @ ", out)
        self.assertTrue(self.entry(301).get("golden_pending"))
        os.environ.pop("FAKE_GEN_GOLDEN_FAIL")
        self.team("merge", "resume", "--reason", "primary вернулся")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.show("main", g), "golden of s-branch s-main s1")
        self.assertIsNone(self.entry(301).get("golden_pending"))


class TrialTest(AutoBase):
    state_git = True

    def three(self):
        self.main_commit({"docs/GENERATED.md": MAP0})
        for n, br, f in ((301, "feat-a", "d.txt"), (302, "feat-b", "e.txt"), (303, "feat-c", "f.txt")):
            self.pr(n, br, {f: f + "\n", "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + f + "\n"})
            self.team("merge", "add", str(n), "--word", "мердж %d" % n)  # noqa: UP031

    def test_trials_on_top_of_the_one_riding_and_its_tree_tested_already(self):
        self.three()
        self.ci(feat_a=["in_progress", "in_progress", "in_progress", "success"])
        feat_b0 = self.bare_head("refs/heads/feat-b")
        scans = os.path.join(self.tmp, "scan.jsonl")
        os.environ["FAKE_SCAN_LOG"] = scans
        rc, out, err = self.team("merge", "run", "--once")
        self.assertEqual(rc, 0, out + err)
        with open(scans) as f:
            roots = [json.loads(ln) for ln in f if "--root" in json.loads(ln)["argv"]]
        # a trial's scan: what its push carries (its merge commit, the map the merge made), not the whole tree
        self.assertEqual(len(roots), 2)
        for s in roots:
            self.assertEqual(sorted(x.split("/")[-1] for x in s["files"]), ["GENERATED.md", "commits.txt"])
        m301 = self.load_gh()["prs"]["301"]["mergeCommit"]["oid"]
        t2, t3 = self.entry(302)["trial"], self.entry(303)["trial"]
        self.assertEqual((t2["status"], t2["branch"], t2["on"]), ("pushed", "mq/302", "origin/main + #301"))
        self.assertEqual((t3["status"], t3["on"]), ("pushed", "origin/main + #301 + #302"))
        self.assertEqual(t3["base"], t2["sha"])
        self.assertEqual(sorted(self.trial_refs()), ["refs/heads/mq/302", "refs/heads/mq/303"])
        self.assertEqual(self.bare_head("refs/heads/feat-b"), feat_b0)  # the PR's own branch is not touched
        hist = [(h["event"], h["entry"]) for h in self.q().history()]
        self.assertLess(hist.index(("trial", "mq-0002")), hist.index(("merged_pr", "mq-0001")))
        md = self.team("merge")[1]
        self.assertIn(
            "Пробы (ветки mq/<PR>, глубина 2): #302 — mq/302 {} поверх origin/main + #301 (CI на mq/302)".format(
                t2["sha"][:7]
            ),
            md,
        )
        self.assertIn("ждёт · проба mq/303 {}".format(t3["sha"][:7]), md)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        # each PR's own sync after the one before merged: the same tree its trial had
        for n, br, t in ((302, "feat-b", t2), (303, "feat-c", t3)):
            self.assertEqual(self.bare_head(f"refs/heads/{br}^{{tree}}"), t["tree"])
            self.assertIn("— дерево пробы mq/%d" % n, self.log(n))  # noqa: UP031
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", "refs/heads/feat-b^2"), m301)
        self.assertEqual(self.trial_refs(), [])  # the trials' branches go with the merges
        self.assertEqual(self.show("main", "docs/GENERATED.md"), "files: 6\n\na.txt\nb.txt\nc.txt\nd.txt\ne.txt\nf.txt")

    def test_a_stop_of_the_one_riding_throws_the_trials_away(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(feat_a=["in_progress", "failure"])
        feat_b0 = self.bare_head("refs/heads/feat-b")
        rc, _out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.pushed_to("mq/302")), 2)  # pushed, then deleted
        self.assertTrue(any("--delete" in p["argv"] for p in self.pushed_to("mq/302")))
        self.assertEqual(self.trial_refs(), [])  # (its own trial goes only after its own CI is green)
        self.assertIsNone(self.entry(302)["trial"])
        self.assertIn("проба mq/302 для #302 выброшена: #301 остановлен", self.log(302))
        self.assertEqual(self.bare_head("refs/heads/feat-b"), feat_b0)
        self.assertIn("| М2 | мердж | st-0002 PR 302 | P5 | feat-b / PR #302 | ждёт |", self.team("stack", "--md")[1])

    def test_a_conflict_shows_on_the_trial_before_its_turn(self):
        self.pr(301, "feat-a", {"a.txt": "from a\n"})
        self.pr(302, "feat-b", {"a.txt": "from b\n", "c.txt": "from b\n"})
        self.main_commit({"c.txt": "from main\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(feat_a=["in_progress", "success"])
        rc, out, err = self.team("merge", "run", "--once")
        self.assertEqual(rc, 0, out + err)
        t = self.entry(302)["trial"]
        self.assertEqual(t["status"], "stop")
        self.assertEqual(sorted((c["file"], c["with"]) for c in t["conflicts"]), [("a.txt", "#301"), ("c.txt", "main")])
        self.assertIn("#302: конфликт с #301 в a.txt, с main в c.txt", out)
        self.assertIn("#302: конфликт с #301 в a.txt, с main в c.txt", self.team("merge", "--md")[1])
        self.assertIn("ждёт · проба: конфликт с #301 в a.txt", self.team("stack", "--md")[1])
        self.assertEqual(self.pushed_to("mq/302"), [])
        rc, out, _ = self.team("merge", "run")  # its own turn: the stop it showed
        self.assertEqual(rc, 1)
        self.assertIn("СТОП: нет готового разрешения для a.txt", out)

    def test_a_trial_needing_the_golden_is_not_pushed_and_its_turn_re_records_it(self):
        g = "test/golden/ranking.golden.json"
        self.main_commit({"ranking.txt": "s1\n", g: "golden of s1\n"})
        self.pr(301, "feat-a", {"ranking.txt": "s1\ns-a\n", g: "golden of s-a s1\n"})
        self.pr(302, "feat-b", {"ranking.txt": "s0\ns1\n", g: "golden of s0 s1\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(feat_a=["in_progress", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        built = [h for h in self.q().history() if h["event"] == "trial" and h["entry"] == "mq-0002"]
        self.assertEqual([h["status"] for h in built], ["golden", "pushed"])  # while #301 rode; its own at its turn
        self.assertIn("не запушена: %s берёт сторону main и перезаписывается в свою очередь" % g, self.log(302))  # noqa: UP031
        e = self.entry(302)  # its own trial: the head with the golden re-recorded, the one that merged
        self.assertEqual(
            [p["argv"][-1] for p in self.pushed_to("mq/302") if "--delete" not in p["argv"]],
            ["%s:refs/heads/mq/302" % e["head"]],  # noqa: UP031
        )
        self.assertEqual(self.show("main", g), "golden of s-a s0 s1")
        self.assertEqual(len(self.gens("golden")), 1)

    def test_the_dry_run_shows_the_trials_and_pushes_nothing(self):
        self.main_commit({"docs/GENERATED.md": MAP0})
        self.pr(
            301,
            "feat-a",
            {
                "a.txt": "from a\n",
                "d.txt": "d\n",
                "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + "d.txt\n",
            },
        )
        self.pr(302, "feat-b", {"e.txt": "e\n", "docs/GENERATED.md": MAP0.replace("files: 3", "files: 4") + "e.txt\n"})
        self.pr(303, "feat-c", {"a.txt": "from c\n"})
        for n in (301, 302, 303):
            self.team("merge", "add", str(n), "--word", "мердж %d" % n)  # noqa: UP031
        files = (merge.FILE, merge.HISTORY, "stack.json")
        before = {p: self.bytes(p) for p in files}
        rc, out, err = self.team("merge", "run", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("пробы: PR после едущего (до 2) пробуются поверх него на mq/<PR>", out)
        self.assertIn("у едущего своя проба: PR вливается, только когда полный прогон его дерева зелёный", out)
        part = out[out.index("1. mq-0001 PR #301") : out.index("2. mq-0002 PR #302")]
        self.assertIn(
            "проба: mq/301 = его голова после синхронизации: пушится вместе с пушем синхронизации и перед ним, а тот "
            "ждёт, пока её прогон начнёт тестировать (не дольше merge.trial_lead_s), или, когда синхронизация ничего "
            "не пушит, как есть на его шаге CI",
            part,
        )
        part = out[out.index("2. mq-0002 PR #302") : out.index("3. mq-0003 PR #303")]
        self.assertIn("очередь разрешает сама: docs/GENERATED.md: main's side, rebuilt (`", part)
        self.assertIn("проба: mq/302 = #302 + (origin/main + #301), строится, пока едет #301", part)
        part = out[out.index("3. mq-0003 PR #303") :]
        self.assertIn("СТОП: нет готового разрешения для a.txt", part)
        self.assertIn("#303: конфликт с #301 в a.txt", part)
        self.assertIn("проба: mq/303 = #303 + (origin/main + #301 + #302), строится, пока едет #302", part)
        self.assertIn("в свою очередь вливается, только когда полный прогон его дерева зелёный", part)
        self.assertEqual(self.pushes(), [])
        self.assertEqual(self.gens("generated"), [])  # the dry run runs no generator
        self.assertEqual({p: self.bytes(p) for p in files}, before)
        self.assertEqual(len(self.g(self.clone, "worktree", "list").splitlines()), 4)


class TrialRaceTest(AutoBase):
    """A PR's sync at its turn and its trial built behind the one that rode: when the synced head has the trial's tree
    and the trial's run still goes, the push waits for that run (two runs of one tree would race for its tree mark).
    """

    def trial_pushes(self, name):
        return [p for p in self.pushed_to(name) if "--delete" not in p["argv"]]

    def asked(self, branch):
        return [
            c[c.index("--commit") + 1] for c in self.gh_calls("run", "list") if c[c.index("--branch") + 1] == branch
        ]

    def two(self, trial_runs):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(**{"feat_a": ["in_progress", "in_progress", "success"], "mq/302": trial_runs})

    def lines(self, ref, *parts):
        """The indexes of the first log line holding each part, in that order."""
        log = self.entry(ref)["log"]
        return [next(i for i, ln in enumerate(log) if p in ln) for p in parts]

    def test_the_same_tree_with_its_run_going_waits_for_it_then_pushes(self):
        # the trial's run: still going at the sync's look and once more, then green
        self.two(["in_progress", "in_progress", "success"])
        feat_b0 = self.bare_head("refs/heads/feat-b")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        t = e["trial"]
        self.assertEqual((e["status"], t["riding"]), ("merged", True))
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", "refs/heads/feat-b^{tree}"), t["tree"])
        self.assertNotEqual(e["head"], feat_b0)  # the sync made a merge commit and pushed it, after the wait
        what = "полный прогон дерева #302 %s на его пробе mq/302 @ %s" % (t["tree"][:7], t["sha"][:7])  # noqa: UP031
        wait, green, pushed, reuse = self.lines(
            302,
            what + " ещё идёт: пуш feat-b (%s, то же дерево) ждёт его" % e["head"][:7],  # noqa: UP031
            what + ": зелёный, feat-b пушится сейчас",
            "в feat-b: %s, CI заново" % e["head"][:7],  # noqa: UP031
            "её прогон — полный прогон этого дерева, повторно ничего не пушится",
        )
        self.assertLess(wait, green)
        self.assertLess(green, pushed)
        self.assertLess(pushed, reuse)
        self.assertEqual(self.asked("mq/302"), [t["sha"]] * 4)  # the look, the wait (going, green), the CI step's
        self.assertEqual(len(self.trial_pushes("mq/302")), 1)  # the sync reuses the trial's run: no second push of it

    def test_the_same_tree_with_its_run_done_pushes_at_once(self):
        self.two(["success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        self.assertEqual(e["status"], "merged")
        self.assertNotIn("ждёт его", self.log(302))
        self.assertIn("её прогон — полный прогон этого дерева, повторно ничего не пушится", self.log(302))
        self.assertEqual(self.asked("mq/302"), [e["trial"]["sha"]] * 2)  # the sync's look, the CI step's

    def test_a_red_run_of_the_same_tree_stops_at_the_sync_and_nothing_is_pushed(self):
        self.two(["in_progress", "failure"])
        feat_b0 = self.bare_head("refs/heads/feat-b")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(302)
        self.assertEqual((self.entry(301)["status"], e["status"], e["stop"]["step"]), ("merged", "stopped", "sync"))
        self.assertRegex(
            e["stop"]["reason"],
            r"^полный прогон дерева #302 [0-9a-f]{7} на его пробе mq/302 @ %s: failure" % e["trial"]["sha"][:7],  # noqa: UP031
        )
        self.assertEqual(self.bare_head("refs/heads/feat-b"), feat_b0)  # the sync's push never went
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])

    def test_with_trial_run_lead_the_push_goes_once_that_run_tests(self):
        """merge.trial_run_lead: the push of the same tree waits only until the trial's run tests (trial_lead), not
        until it is over; the CI step still waits for that run.
        """
        self.sets.append("merge.trial_run_lead=true")
        # the trial's run: queued at the sync's look and at the lead's first, then testing, then green
        self.two(["queued", "queued", "in_progress", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        t = e["trial"]
        self.assertEqual(e["status"], "merged")
        what = "полный прогон дерева #302 %s на его пробе mq/302 @ %s" % (t["tree"][:7], t["sha"][:7])  # noqa: UP031
        lead, testing, pushed, reuse = self.lines(
            302,
            what + " ещё идёт: пуш feat-b (%s, то же дерево) ждёт, пока он начнёт тестировать" % e["head"][:7],  # noqa: UP031
            "прогон его пробы mq/302 @ %s тестирует (задание «Test and build»): пуш feat-b идёт" % t["sha"][:7],  # noqa: UP031
            "в feat-b: %s, CI заново" % e["head"][:7],  # noqa: UP031
            "её прогон — полный прогон этого дерева, повторно ничего не пушится",
        )
        self.assertLess(lead, testing)
        self.assertLess(testing, pushed)
        self.assertLess(pushed, reuse)
        self.assertNotIn("зелёный, feat-b пушится сейчас", self.log(302))  # not over when it went
        # the sync's look, the lead's two (queued, testing), the CI step's wait (green)
        self.assertEqual(self.asked("mq/302"), [t["sha"]] * 4)
        self.assertEqual(len(self.trial_pushes("mq/302")), 1)

    def test_with_trial_run_lead_a_red_run_of_the_same_tree_stops_at_the_ci_step(self):
        self.sets.append("merge.trial_run_lead=true")
        self.two(["in_progress", "in_progress", "failure"])
        feat_b0 = self.bare_head("refs/heads/feat-b")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(302)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "ci"))
        self.assertIn("на его пробе mq/302 @ %s: failure" % e["trial"]["sha"][:7], e["stop"]["reason"])  # noqa: UP031
        self.assertNotEqual(self.bare_head("refs/heads/feat-b"), feat_b0)  # pushed once its trial's run tested
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])

    def test_trial_run_lead_is_true_or_false(self):
        self.sets.append("merge.trial_run_lead=1")
        rc, out, err = self.team("merge")
        self.assertNotEqual(rc, 0)
        self.assertIn("merge.trial_run_lead — true или false", out + err)

    def test_another_tree_pushes_as_before_and_never_asks_for_the_old_run(self):
        self.two(["in_progress!"])  # the old trial's run would go for ever
        self.assertEqual(self.team("merge", "run", "--once")[0], 0)
        old = self.entry(302)["trial"]
        self.assertEqual(old["status"], "pushed")
        self.main_commit({"c.txt": "C by hand\n"})  # main moves past the trial's base: another tree at the sync
        self.ci(**{"mq/302": ["success"]})
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        self.assertEqual(e["status"], "merged")
        self.assertNotIn("ждёт его", self.log(302))
        self.assertNotIn(old["sha"], self.asked("mq/302"))


class RidingTrialTest(AutoBase):
    """The one rule: a PR merges only when the full run of its tree is green, on its trial (mq/<PR>)."""

    def trial_pushes(self, name):
        return [p for p in self.pushed_to(name) if "--delete" not in p["argv"]]

    def asked(self, branch):
        """The commits `run list` asked for on branch, in order."""
        return [
            c[c.index("--commit") + 1] for c in self.gh_calls("run", "list") if c[c.index("--branch") + 1] == branch
        ]

    def test_the_first_pr_gets_a_trial_of_its_head_and_merges_after_its_full_run(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"b.txt": "B\n"})  # its sync makes a merge commit: the trial is that head
        self.team("merge", "add", "301", "--word", "мердж")
        scans = os.path.join(self.tmp, "scan.jsonl")
        os.environ["FAKE_SCAN_LOG"] = scans
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        t = e["trial"]
        self.assertEqual((e["status"], t["status"], t["branch"], t["riding"]), ("merged", "pushed", "mq/301", True))
        self.assertEqual((t["sha"], t["on"]), (e["head"], "origin/main"))
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", "refs/heads/feat-a^{tree}"), t["tree"])
        pushes = self.trial_pushes("mq/301")
        self.assertEqual(len(pushes), 1)
        self.assertIn("%s:refs/heads/mq/301" % e["head"], pushes[0]["argv"])  # noqa: UP031
        # the trial went with the sync's push and before it: the branch's push after it, the CI step pushed nothing
        both = [p for p in self.pushes() if "--delete" not in p["argv"]]
        self.assertEqual([p for p in both if p in pushes or p in self.pushed_to("feat-a")], both)
        self.assertLess(both.index(pushes[0]), both.index(self.pushed_to("feat-a")[0]))
        with open(scans) as f:  # the PR's own push is scanned; its trial carries the same commits: no scan of its own
            self.assertEqual([("--root" in json.loads(ln)["argv"]) for ln in f], [False])
        # the branch's push looked once (its run done already: it goes), the CI step waited for that run
        self.assertEqual(self.asked("mq/301"), [e["head"], e["head"]])
        lines = self.log(301)
        self.assertLess(
            lines.index("запушен перед пушем feat-a (те же коммиты, после его скана)"),
            lines.index(f"прогон его пробы mq/301 @ {e['head'][:7]} закончен (success): пуш feat-a идёт"),
        )
        self.assertLess(lines.index("пуш feat-a идёт"), lines.index(f"в feat-a: {e['head'][:7]}, CI заново"))
        self.assertNotIn("запушен как есть", lines)
        calls = self.gh_calls()
        full = [i for i, c in enumerate(calls) if c[:2] == ["run", "list"] and "mq/301" in c]
        self.assertLess(full[-1], calls.index(next(c for c in calls if c[:2] == ["pr", "merge"])))
        self.assertIn(
            "полный прогон дерева #301 %s на его пробе mq/301 @ %s: зелёный" % (t["tree"][:7], t["sha"][:7]),  # noqa: UP031
            self.log(301),
        )
        self.assertEqual(self.trial_refs(), [])  # its trial's branch goes with its merge

    def test_a_red_full_run_of_its_tree_stops_the_queue_before_the_merge_and_a_fix_rides_on(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(**{"feat_a": ["success"], "mq/301": ["in_progress", "failure"]})
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "ci"))
        self.assertIn("CI зелёный на feat-a @ %s" % e["head"][:7], self.log(301))  # noqa: UP031
        self.assertRegex(
            e["stop"]["reason"],
            r"^полный прогон дерева #301 [0-9a-f]{7} на его пробе mq/301 @ %s: "  # noqa: UP031
            r"failure: Test and build failure$" % e["head"][:7],
        )
        self.assertEqual(self.gh_calls("pr", "merge"), [])
        self.assertEqual(self.load_gh()["prs"]["301"]["state"], "OPEN")
        self.assertIn("остановлен (шаг «CI на голове и пробе»", self.team("merge")[1])
        self.assertEqual(self.trial_refs(), ["refs/heads/mq/301"])  # kept: a resume with the same tree waits for it
        # the fix: a new commit on the branch, a new tree, a new trial; its full run is green
        self.g(self.seed, "checkout", "-q", "feat-a")
        self.g(self.seed, "pull", "-q", "--ff-only", "origin", "feat-a")
        self.write(self.seed, {"a.txt": "A fixed\n"})
        self.g(self.seed, "commit", "-q", "-am", "fix")
        self.g(self.seed, "push", "-q", "origin", "feat-a")
        self.g(self.seed, "checkout", "-q", "main")
        self.ci(**{"mq/301": ["success"]})
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "fixed")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["trial"]["sha"]), ("merged", e["head"]))
        self.assertEqual(len(self.trial_pushes("mq/301")), 2)
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301", "302"])

    def test_a_green_trial_built_while_the_one_ahead_rode_is_its_full_run_with_no_second_one(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(feat_a=["in_progress", "in_progress", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        t = e["trial"]
        self.assertEqual((e["status"], t["on"], t["riding"]), ("merged", "origin/main + #301", True))
        self.assertNotEqual(t["sha"], e["head"])  # the trial's own merge commit, the same tree
        self.assertEqual(self.g(self.tmp, "--git-dir", self.bare, "rev-parse", "refs/heads/feat-b^{tree}"), t["tree"])
        self.assertEqual(len(self.trial_pushes("mq/302")), 1)  # built while #301 rode; not pushed again
        # its sync looks whether that run still goes (done: the push goes at once), its CI step takes it as the full run
        self.assertEqual(self.asked("mq/302"), [t["sha"], t["sha"]])
        self.assertIn("её прогон — полный прогон этого дерева, повторно ничего не пушится", self.log(302))

    def test_a_red_trial_of_its_tree_stops_it_at_its_turn(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(**{"feat_a": ["in_progress", "in_progress", "success"], "mq/302": ["failure"]})
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(302)
        self.assertEqual((self.entry(301)["status"], e["status"], e["stop"]["step"]), ("merged", "stopped", "ci"))
        self.assertIn(
            "на его пробе mq/302 @ %s: failure: Test and build failure" % e["trial"]["sha"][:7],  # noqa: UP031
            e["stop"]["reason"],
        )
        self.assertEqual([c[2] for c in self.gh_calls("pr", "merge")], ["301"])

    def test_a_trial_of_another_tree_does_not_count(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.pr(302, "feat-b", {"b.txt": "B\n"})
        for n in (301, 302):
            self.team("merge", "add", str(n), "--word", "мердж")
        self.ci(feat_a=["in_progress", "in_progress", "success"])
        self.assertEqual(self.team("merge", "run", "--once")[0], 0)
        old = self.entry(302)["trial"]
        self.assertEqual(old["status"], "pushed")
        self.main_commit({"c.txt": "C by hand\n"})  # main moves past the trial's base
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(302)
        self.assertIn(
            f"— не дерево пробы mq/302 ({old['tree'][:7]}): CI заново: его голова идёт в пробу вместе с пушем, перед ним",
            self.log(302),
        )
        self.assertEqual((e["status"], e["trial"]["sha"]), ("merged", e["head"]))
        self.assertNotEqual(e["trial"]["tree"], old["tree"])
        # the look before the branch's push and the CI step's wait: the old trial's run is never asked for
        self.assertEqual(self.asked("mq/302"), [e["head"], e["head"]])

    def test_a_branch_moved_during_its_ci_gets_no_trial_and_stops(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.ci(feat_a=["in_progress", "success"])
        sleep, moved = merge.SLEEP, []

        def sleep_then_push(s):  # at the first poll's sleep the builder pushes onto the branch
            if not moved:
                self.g(self.seed, "checkout", "-q", "feat-a")
                self.write(self.seed, {"a.txt": "A again\n"})
                self.g(self.seed, "commit", "-q", "-am", "more")
                self.g(self.seed, "push", "-q", "origin", "feat-a")
                self.g(self.seed, "checkout", "-q", "main")
                moved.append(self.bare_head("refs/heads/feat-a"))
            sleep(s)

        merge.SLEEP = sleep_then_push
        try:
            rc, out, err = self.team("merge", "run")
        finally:
            merge.SLEEP = sleep
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual(
            e["stop"]["reason"],
            "пробы #301 нет: origin/feat-a — %s на GitHub (ветка сдвинулась), а не "  # noqa: UP031
            "голова %s, которую проверил его CI" % (moved[0][:7], e["head"][:7]),
        )
        self.assertEqual(self.pushed_to("mq/301"), [])
        self.assertEqual(self.gh_calls("pr", "merge"), [])

    def test_trials_off_the_head_is_the_gate(self):
        self.sets.append("merge.presync_depth=0")
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.pushed_to("mq/301"), [])
        self.assertEqual(self.asked("mq/301"), [])
        self.assertIsNone(self.entry(301).get("trial"))


class TrialWithPushTest(AutoBase):
    """The riding PR's trial with its sync's push: the head to mq/<PR> first, the branch's push once that run tests."""

    def one(self, trial_runs, *sets):
        self.sets += list(sets)
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"b.txt": "B\n"})  # its sync makes a merge commit and pushes it
        self.team("merge", "add", "301", "--word", "мердж")
        self.ci(**{"mq/301": trial_runs})

    def order(self, *parts):
        log = self.entry(301)["log"]
        at = [next(i for i, ln in enumerate(log) if p in ln) for p in parts]
        self.assertEqual(at, sorted(at), log)

    def test_the_branchs_push_waits_until_its_trials_run_has_a_runner(self):
        self.one(["queued", "queued", "in_progress", "success"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["trial"]["sha"], e["trial"]["with_push"]), ("merged", e["head"], "feat-a"))
        self.order(
            "запушен перед пушем feat-a",
            f"прогон его пробы mq/301 @ {e['head'][:7]} тестирует (задание «Test and build»): пуш feat-a идёт",
            f"в feat-a: {e['head'][:7]}, CI заново",
            "полный прогон дерева #301",
        )
        # three looks before the branch's push (queued, queued, in progress), then the CI step's wait for it
        self.assertEqual(len(self.asked("mq/301")), 4)
        self.assertEqual(len([p for p in self.pushed_to("mq/301") if "--delete" not in p["argv"]]), 1)

    def test_a_lead_step_waits_past_that_step_of_a_job(self):
        self.one(["in_progress", "in_progress", "testing", "success"], "merge.trial_lead_step=Tested tree")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.order(
            "тестирует (задание «Test and build», после «Tested tree»): пуш feat-a идёт",
            f"в feat-a: {self.entry(301)['head'][:7]}, CI заново",
        )
        self.assertEqual(len(self.asked("mq/301")), 4)

    def test_past_the_lead_the_push_goes_and_a_red_trial_still_stops_before_the_merge(self):
        self.one(["queued"] * 4 + ["failure"], "merge.trial_lead_s=3")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.order(
            f"прогон его пробы mq/301 @ {e['head'][:7]} не тестирует и через 3 с (merge.trial_lead_s): пуш feat-a идёт",
            f"в feat-a: {e['head'][:7]}, CI заново",
            "CI зелёный на feat-a",
        )
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "ci"))
        self.assertIn(f"на его пробе mq/301 @ {e['head'][:7]}: failure", e["stop"]["reason"])
        self.assertEqual(self.gh_calls("pr", "merge"), [])

    def test_lead_0_pushes_both_at_once(self):
        self.one(["success"], "merge.trial_lead_s=0")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual(self.asked("mq/301"), [e["head"]])  # only the CI step's wait
        self.assertNotIn("пуш feat-a идёт", self.log(301))
        self.assertIn("запушен перед пушем feat-a", self.log(301))

    def test_a_sync_that_pushes_nothing_leaves_the_trial_to_the_ci_step(self):
        self.sets.append("merge.trial_lead_s=0")
        self.pr(301, "feat-a", {"a.txt": "A\n"})  # main is in its head already: no push at the sync
        self.team("merge", "add", "301", "--word", "мердж")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        t = self.entry(301)["trial"]
        self.assertNotIn("with_push", t)
        self.assertIn("запушен как есть (он уже на GitHub, своего скана нет)", self.log(301))

    def asked(self, branch):
        return [
            c[c.index("--commit") + 1] for c in self.gh_calls("run", "list") if c[c.index("--branch") + 1] == branch
        ]


class RideErrorTest(AutoBase):
    def test_an_error_of_gh_inside_a_ride_stops_it_with_its_reason_and_resume_goes_on(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        pr = self.gh["prs"].pop("301")
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "sync"))
        self.assertEqual(
            e["stop"]["reason"],
            "ошибка исполнителя на шаге sync: MergeError: gh pr view: exit 1: no pull requests found for 301",
        )
        self.assertIn("depot2 merge resume 301", out)
        self.assertIn("остановлен (шаг «подтягиваю main, скан, пуш»", self.team("merge")[1])
        self.gh = self.load_gh()
        self.gh["prs"]["301"] = pr
        self.save_gh()
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "gh is back")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_an_error_of_the_runner_itself_stops_it_too(self):
        def boom(rider, e):
            raise KeyError("head")

        real = merge.Rider.step_ci
        merge.Rider.step_ci = boom
        try:
            self.pr(301, "feat-a", {"a.txt": "A\n"})
            self.team("merge", "add", "301", "--word", "мердж")
            rc, out, err = self.team("merge", "run")
        finally:
            merge.Rider.step_ci = real
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual(
            (e["status"], e["stop"]["reason"]), ("stopped", "ошибка исполнителя на шаге ci: KeyError: 'head'")
        )


class NetworkTest(AutoBase):
    def test_a_push_the_network_failed_is_tried_again(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        fail = os.path.join(self.tmp, "git-fail")
        with open(fail, "w") as f:
            f.write(
                "push 2 unable to access 'https://github.com/x/y/': Connection timed out after 300001 milliseconds\n"
            )
        os.environ["FAKE_GIT_FAIL"] = fail
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.count("сеть: git push не прошёл ("), 2)
        self.assertIn("снова через 0 с (2 из 15)", out)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_a_gh_call_the_network_failed_is_tried_again(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["net_fail"] = {"pr view": 2, "run list": 1}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(out.count("сеть: gh pr view не прошёл (error connecting to api.github.com"), 2)
        self.assertEqual(out.count("сеть: gh run list не прошёл"), 1)

    GRAPHQL = (
        "GraphQL: Something went wrong while executing your query on 2015-11-12T00:00:00Z. Please include "
        "`0000:00000:0000000:0000000:00000000` when reporting this issue."
    )

    def test_github_s_own_error_on_the_merge_is_tried_again_after_a_look(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["gh_error"] = {
            "pr merge": [self.GRAPHQL, "HTTP 500: Internal Server Error (https://api.github.com/graphql)"]
        }
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn(
            "GitHub: gh pr merge 301 не прошёл (GraphQL: Something went wrong while executing your query", out
        )
        self.assertIn("): снова через 0 с, сначала взгляд на PR (1 из 15)", out)
        self.assertIn("GitHub: gh pr merge 301 не прошёл (HTTP 500: Internal Server Error", out)
        self.assertIn("): снова через 0 с, сначала взгляд на PR (2 из 15)", out)
        self.assertEqual(len(self.gh_calls("pr", "merge")), 3)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_a_merge_github_did_but_answered_with_an_error_is_done(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["gh_error_late"] = {"pr merge": [self.GRAPHQL]}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("gh pr merge 301: всё-таки влит (взгляд на PR)", out)
        self.assertEqual(len(self.gh_calls("pr", "merge")), 1)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_github_s_error_past_the_tries_stops_and_says_so(self):
        self.sets.append("merge.net_retries=2")
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["gh_error"] = {"pr merge": [self.GRAPHQL] * 3}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(len(self.gh_calls("pr", "merge")), 3)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertTrue(
            e["stop"]["reason"].startswith(
                "мердж #301 не прошёл 3 раз(а), с паузой 0 с (GitHub, временный сбой): GraphQL: Something went wrong"
            ),
            e["stop"]["reason"],
        )
        self.gh = self.load_gh()
        self.assertEqual(self.gh["prs"]["301"]["state"], "OPEN")
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "GitHub is back")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.entry(301)["status"], "merged")

    NET = "код выхода 1: error connecting to api.github.com check your internet connection or https://githubstatus.com"

    def looks(self):
        """The looks at the PR after its merge: `pr view … --json state,mergeCommit`."""
        return [c for c in self.gh_calls("pr", "view") if c[-1] == "state,mergeCommit"]

    def test_a_look_after_the_merge_is_one_call_and_a_failed_one_waits_for_the_next(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["after_merge"] = {"net_fail": {"pr view": 2}}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("#301: взгляд 1 из 12 на влитый PR не прошёл (%s" % self.NET, out)  # noqa: UP031
        self.assertIn("): снова через 0 с", out)
        self.assertIn("#301: взгляд 2 из 12 на влитый PR не прошёл (", out)
        self.assertNotIn("взгляд 3 из 12", out)
        self.assertNotIn("сеть: gh pr view не прошёл", out)  # a look has no tries of its own
        self.assertEqual(len(self.looks()), 3)
        e = self.entry(301)
        self.assertEqual(e["status"], "merged")
        self.assertEqual(e["merged"]["sha"], self.load_gh()["prs"]["301"]["mergeCommit"]["oid"])

    def test_github_down_after_the_merge_stops_after_the_looks_not_after_their_tries(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["after_merge"] = {"net_fail": {"pr view": 12}}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(len(self.looks()), 12)  # twelve calls, not twelve times merge.net_retries + 1
        self.assertIn("#301: взгляд 12 из 12 на влитый PR не прошёл (%s)\n" % self.NET, out)  # the last: no «again»  # noqa: UP031
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "merge"))
        self.assertEqual(
            e["stop"]["reason"],
            "#301 влит, но GitHub не показал его мердж-коммит: взглядов 12, с паузой 0 с, "  # noqa: UP031
            "по вызову на каждый; последний не прошёл (%s)" % self.NET,
        )
        sha = self.load_gh()["prs"]["301"]["mergeCommit"]["oid"]
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "GitHub is back")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(self.gh_calls("pr", "merge")), 1)
        e = self.entry(301)
        self.assertEqual((e["status"], e["merged"]["sha"]), ("merged", sha))

    def head_looks(self):
        return [c for c in self.gh_calls("pr", "view") if c[-1] == "headRefOid"]

    def test_a_head_github_shows_late_is_looked_at_again_by_single_calls(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["head_lag"] = {"301": 3}  # the step's own view, then two looks show the head before the last push
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(len(self.head_looks()), 3)
        self.assertNotIn("сеть: gh pr view не прошёл", out)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_github_down_while_its_head_lags_stops_after_the_looks_not_after_their_tries(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["head_lag"] = {"301": 1}  # the step's own view shows the head before the last push
        self.gh["net_fail"] = {"pr view --json headRefOid": 6}  # and every look at the head fails
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(len(self.head_looks()), 6)  # six calls, not six times merge.net_retries + 1
        self.assertIn("#301: взгляд 1 из 6 на голову PR не прошёл (%s): снова через 0 с" % self.NET, out)  # noqa: UP031
        self.assertIn("#301: взгляд 6 из 6 на голову PR не прошёл (%s)\n" % self.NET, out)  # noqa: UP031
        head = self.g(self.bare, "rev-parse", "refs/heads/feat-a").strip()
        old = self.g(self.bare, "rev-parse", "refs/heads/feat-a^").strip()
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"]), ("stopped", "sync"))
        self.assertEqual(
            e["stop"]["reason"],
            "голова PR #301 на GitHub — %s, а origin/feat-a — %s (взглядов 6, с паузой 0 с, "  # noqa: UP031
            "по вызову на каждый; последний не прошёл: %s)" % (old[:7], head[:7], self.NET),
        )
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "GitHub is back")[0], 0)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_a_gh_read_past_its_tries_stops_with_the_tries_and_the_pause(self):
        self.sets += ["merge.net_retries=2", "merge.net_retry_s=60"]
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["net_fail"] = {"pr view": 3}
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(out.count("сеть: gh pr view не прошёл (error connecting to api.github.com"), 2)
        self.assertIn("снова через 60 с (2 из 2)", out)
        e = self.entry(301)
        self.assertEqual(e["status"], "stopped")
        self.assertEqual(
            e["stop"]["reason"],
            "ошибка исполнителя на шаге %s: MergeError: gh pr view не прошёл 3 раз(а), "  # noqa: UP031
            "с паузой 60 с (сеть, временный сбой): %s" % (e["stop"]["step"], self.NET[len("код выхода 1: ") :]),
        )

    def test_a_merge_refused_for_another_reason_stops_at_once(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["merge_refuse"] = [301]
        self.save_gh()
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertEqual(len(self.gh_calls("pr", "merge")), 1)
        self.assertEqual(
            self.entry(301)["stop"]["reason"], "мердж #301 отклонён: GraphQL: Pull request is not mergeable"
        )
        self.assertNotIn("GitHub:", out)

    STUCK = "GraphQL: Merge already in progress (mergePullRequest)"
    BAD_GATEWAY = "HTTP 502: Bad Gateway (https://api.github.com/graphql)"

    def stuck(self, pairs, *sets):
        self.sets += list(sets)
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["gh_error"] = {"pr merge": [self.BAD_GATEWAY, self.STUCK] * pairs}
        self.save_gh()

    def test_a_merge_github_holds_in_progress_gets_a_fresh_head_and_merges(self):
        self.stuck(1)
        before = self.bare_head("refs/heads/feat-a")
        scans = os.path.join(self.tmp, "scan.jsonl")
        os.environ["FAKE_SCAN_LOG"] = scans
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["nudges"], e.get("nudge_due")), ("merged", 1, None))
        head = self.bare_head("refs/heads/feat-a")
        # the fresh head: an empty commit on the one GitHub held, pushed plainly after its scan; that head merged
        self.assertEqual(self.bare_head(head + "^"), before)
        self.assertEqual(self.bare_head(head + "^{tree}"), self.bare_head(before + "^{tree}"))
        self.assertEqual(e["head"], head)
        self.assertEqual([c[-1] for c in self.gh_calls("pr", "merge")], [before, before, head])
        self.assertEqual(len(self.branch_pushes()), 1)
        with open(scans) as f:
            self.assertEqual(len([ln for ln in f if "--root" not in json.loads(ln)["argv"]]), 1)
        # its trial's run stands for the same tree: not pushed again
        self.assertEqual(len([p for p in self.pushed_to("mq/301") if "--delete" not in p["argv"]]), 1)
        log = self.log(301)
        self.assertIn(
            f"GitHub держит мердж #301 @ {before[:7]} «в процессе» («{self.STUCK}» после временного сбоя): "
            "свежая голова, затем снова CI и мердж (1 из 2, merge.merge_nudges)",
            log,
        )
        self.assertIn(f"запушена локальная голова feat-a: {head[:7]} (пустой коммит на его голове", log)
        self.assertIn(f"CI зелёный на feat-a @ {head[:7]}", log)
        self.assertIn("после временного сбоя: на PR смотрим ещё раз", out)

    def test_main_moved_the_fresh_head_is_its_sync(self):
        self.stuck(1)
        self.ci(feat_a=["success", "success", "success"])
        real = merge.Rider.nudge

        def nudge_after_main_moves(rider, e, why):
            self.main_commit({"c.txt": "C by hand\n"})
            return real(rider, e, why)

        merge.Rider.nudge = nudge_after_main_moves
        try:
            rc, out, err = self.team("merge", "run")
        finally:
            merge.Rider.nudge = real
        self.assertEqual(rc, 0, out + err)
        head = self.entry(301)["head"]
        self.assertEqual(self.show(head, "c.txt"), "C by hand")  # main's sync, no empty commit
        self.assertNotIn("пустой коммит", self.log(301))
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_stuck_past_merge_nudges_stops_and_a_resume_tries_anew(self):
        self.stuck(2, "merge.merge_nudges=1")
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 1, out + err)
        e = self.entry(301)
        self.assertEqual((e["status"], e["stop"]["step"], e["nudges"]), ("stopped", "merge", 1))
        self.assertEqual(
            e["stop"]["reason"],
            f"мердж #301 застрял на GitHub: «{self.STUCK}» после временного сбоя, после свежих голов: 1 "
            "(merge.merge_nudges 1): посмотрите PR на GitHub, затем `depot2 merge resume 301`",
        )
        self.assertEqual(len(self.branch_pushes()), 1)
        self.assertEqual(self.team("merge", "resume", "301", "--reason", "GitHub is back")[0], 0)
        self.assertIsNone(self.entry(301)["nudges"])
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_merge_in_progress_with_no_transient_failure_before_stops_as_before(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.gh = self.load_gh()
        self.gh["gh_error"] = {"pr merge": [self.STUCK]}
        self.save_gh()
        rc, _out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertEqual(self.entry(301)["stop"]["reason"], f"мердж #301 отклонён: {self.STUCK}")
        self.assertEqual(self.branch_pushes(), [])

    def test_a_push_refused_for_another_reason_still_stops(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.main_commit({"c.txt": "C\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        fail = os.path.join(self.tmp, "git-fail")
        with open(fail, "w") as f:  # its trial's push with the sync's, then the branch's
            f.write("push 2 Authentication failed for 'https://github.com/x/y/'\n")
        os.environ["FAKE_GIT_FAIL"] = fail
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertRegex(  # the trial's own push stops nothing: said, and the branch's push goes on
            out,
            r"проба mq/301 головы #301 [0-9a-f]{7} не запушена вместе с feat-a \(git push mq/301: fatal: Authentication "
            r"failed.*\): шаг CI запушит её после своего CI",
        )
        self.assertIn("СТОП: git push feat-a не прошёл: fatal: Authentication failed", out)
        self.assertNotIn("сеть:", out)

    def test_ci_red_only_on_the_network_is_rerun(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.ci(feat_a=["failure!", "success"])
        self.gh = self.load_gh()
        self.gh["failed_log"] = {
            "feat-a": "Test and build\tSet up job\t##[error]Failed to download action "
            "'https://api.github.com/repos/actions/checkout/tarball/x'. Error: "
            "The request was canceled due to the configured HttpClient.Timeout of 100 seconds"
        }
        self.save_gh()
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertIn("упал только из-за сети («HttpClient.Timeout» в его логе падения): gh run rerun ", out)
        self.assertEqual(len(self.gh_calls("run", "rerun")), 1)
        self.assertEqual(self.entry(301)["status"], "merged")

    def test_ci_red_for_a_test_still_stops(self):
        self.pr(301, "feat-a", {"a.txt": "A\n"})
        self.team("merge", "add", "301", "--word", "мердж")
        self.ci(feat_a=["failure"])
        self.gh = self.load_gh()
        self.gh["failed_log"] = {"feat-a": "Test and build\tRun tests\t FAIL  test/search.test.ts > ranks\n"}
        self.save_gh()
        rc, out, _ = self.team("merge", "run")
        self.assertEqual(rc, 1)
        self.assertIn("СТОП: CI feat-a @ ", out)
        self.assertEqual(self.gh_calls("run", "rerun"), [])


class RulesTest(unittest.TestCase):
    AUTO = {  # noqa: RUF012
        "generated": {"file": "docs/GENERATED.md", "cmd": ["x"]},
        "snapshots": {"glob": "test/__snapshots__/*.snap", "cmd": ["x"]},
        "golden": {"file": "test/golden/ranking.golden.json", "cmd": ["x"]},
        "union": ["README.md", "NOTES.md", "docs/*/GUIDE.md"],
    }

    def test_rule_of(self):
        def r(p):
            return mergeauto.rule_of(p, self.AUTO)

        self.assertEqual(r("docs/GENERATED.md"), "generated")
        self.assertEqual(r("test/__snapshots__/parser.test.ts.snap"), "snapshot")
        self.assertEqual(r("test/golden/ranking.golden.json"), "golden")
        self.assertEqual(
            [r(p) for p in ("README.md", "NOTES.md", "docs/api/GUIDE.md", "docs/web/ui/GUIDE.md")], ["union"] * 4
        )
        self.assertEqual(
            [r(p) for p in ("src/app/search.py", "tools/x/README.md", "GUIDE.md", "docs/README.md")], [None] * 4
        )
        self.assertIsNone(mergeauto.rule_of("README.md", None))
        self.assertEqual(mergeauto.snapshot_test("test/__snapshots__/parser.test.ts.snap"), "test/parser.test.ts")
        self.assertIsNone(mergeauto.snapshot_test("test/strings.snap"))

    def hunk(self, ours, base, theirs):
        o, b, s, t = mergeauto.markers()
        return "\n".join(["top", o, *ours, b, *base, s, *theirs, t, "bottom", ""])

    def test_union(self):
        text, n = mergeauto.union(self.hunk(["", "branch para"], [], ["", "main para"]))
        self.assertEqual((text, n), ("top\n\nbranch para\n\nmain para\nbottom\n", 1))
        text, _ = mergeauto.union(self.hunk(["- x"], [], ["- y"]))  # two list items: no blank line between
        self.assertEqual(text, "top\n- x\n- y\nbottom\n")
        text, _ = mergeauto.union(self.hunk(["same", "A"], [], ["same", "B"]))  # a line both added: once
        self.assertEqual(text, "top\nsame\nA\n\nB\nbottom\n")
        text, _ = mergeauto.union(self.hunk(["Files: a, b, c"], ["Files: a, b"], ["Files: a, b, d"]))
        self.assertEqual(text, "top\nFiles: a, b, c, d\nbottom\n")  # one line both appended to
        self.assertEqual(mergeauto.union(self.hunk(["Files: a, c"], ["Files: a, b"], ["Files: a, b, d"]))[0], None)
        self.assertEqual(
            mergeauto.union(self.hunk(["the branch's"], ["common"], ["main's"])),
            (None, "both sides changed the common text at line 2"),
        )
        self.assertEqual(mergeauto.union("plain\ntext\n"), ("plain\ntext\n", 0))
        crlf = self.hunk(["A"], [], ["B"]).replace("\n", "\r\n")  # markers it cannot read: nothing joined
        self.assertEqual(mergeauto.union(crlf), (crlf, 0))

    def test_is_net(self):
        net = mergeauto.is_net
        self.assertTrue(
            net(128, "fatal: unable to access 'https://github.com/x/': Connection timed out after 300000 ms")
        )
        self.assertTrue(net(128, "fatal: the remote end hung up unexpectedly"))
        self.assertTrue(net(1, "error connecting to api.github.com"))
        self.assertTrue(net(1, 'Post "https://api.github.com/graphql": net/http: TLS handshake timeout'))
        self.assertTrue(net(None, ""))
        self.assertTrue(
            net(
                1,
                "GraphQL: Something went wrong while executing your query on 2015-11-12T00:00:00Z. "
                "Please include `0000:0000` when reporting this issue.",
            )
        )
        self.assertTrue(net(1, "HTTP 500: Internal Server Error (https://api.github.com/graphql)"))
        self.assertTrue(net(1, "HTTP 502: Bad Gateway"))
        self.assertFalse(net(1, "GraphQL: Pull request is not mergeable"))
        self.assertFalse(net(1, "HTTP 501: Not Implemented"))
        who = mergeauto.net_who
        self.assertEqual(who("GraphQL: Something went wrong while executing your query"), "GitHub")
        self.assertEqual(who("HTTP 503: Service Unavailable"), "GitHub")
        self.assertEqual(who("error connecting to api.github.com"), "network")
        self.assertFalse(net(0, "timed out"))
        self.assertFalse(net(128, "remote: Permission denied\nfatal: Could not read from remote repository."))
        self.assertFalse(net(1, " ! [rejected]        x -> x (non-fast-forward)"))
        self.assertFalse(net(1, "HTTP 404: Not Found"))
        self.assertFalse(net(1, "merge conflict in a.txt"))


if __name__ == "__main__":
    unittest.main()
