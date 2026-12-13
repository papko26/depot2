"""The depot's own scan of a PR's head at the stage «check» (headscan.py): under the checker's rule the DoD's `scan`
counts it, not the words of `stack post --scan`. No network: gh is tests/fake_gh.py (its "trees": the heads' tarballs),
the scan is tests/fake_scan.py (one private word, $FAKE_SCAN_HIT).
"""

import json
import os
import unittest

from helpers import read_state as read_json
from helpers import slurp
from helpers import write_state as write_json
from test_check import DIFF_A, DIFF_A_MERGED, DIFF_B, FAKE_SCAN, HEAD_A, HEAD_B, HEAD_C, CheckBase
from test_marks import GOOD

from depot2 import checks, headscan
from depot2.stack import Stack

HIT = "zebra-quokka-private"  # the fake scan's private word: never in the depot's records, its history or its output


class ScanBase(CheckBase):
    def setUp(self):
        super().setUp()
        self.slog = os.path.join(self.files, "scan.log")
        self.glog = os.path.join(self.files, "gh.log")
        for k, v in {"FAKE_SCAN_HIT": HIT, "FAKE_SCAN_LOG": self.slog, "FAKE_GH_LOG": self.glog}.items():
            self.addCleanup(self.restore, k, os.environ.get(k))
            os.environ[k] = v

    @staticmethod
    def restore(k, v):
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

    def tree(self, head, files):
        d = read_json(self.gh)
        d.setdefault("trees", {})[head] = files
        write_json(self.gh, d)

    def scans(self):
        """The scan's calls over a PR's head: [{argv, files}] (fake_scan.py's log; its folder is the head's `tree`).
        The same scan's calls over the texts the depot writes (Texts.write's gate) are text_scans.
        """
        return [c for c in self.all_scans() if os.path.basename(c["argv"][1]) == "tree"]

    def text_scans(self):
        return [c for c in self.all_scans() if os.path.basename(c["argv"][1]) != "tree"]

    def all_scans(self):
        return [json.loads(x) for x in slurp(self.slog).splitlines()] if os.path.exists(self.slog) else []

    def tarballs(self):
        return [
            x[1] for x in map(json.loads, slurp(self.glog).splitlines()) if x[:1] == ["api"] and "/tarball/" in x[1]
        ]

    def scan(self, ref="tr-0001:0"):
        return self.car(ref).get("scan")

    def leaked(self):
        """The files of the depot's state that hold the private word (its database, its history, any file)."""
        out = []
        for root, _, names in os.walk(self.t.dir):
            for n in names:
                with open(os.path.join(root, n), "rb") as f:
                    if HIT.encode() in f.read():
                        out.append(os.path.relpath(os.path.join(root, n), self.t.dir))
        return out


class FreshCleanTest(ScanBase):
    def test_a_fresh_clean_scan_passes_and_the_words_do_not_count(self):
        self.built()  # into the stage «check»: the depot scans the head on the way in
        s = self.scan()
        self.assertEqual(
            (s["verdict"], s["code"], s["pr"], s["repo"], s["head"], s["changes"], s["by"]),
            ("clean", 0, 301, "example-org/example-project", HEAD_A, checks.changes_id(DIFF_A), "car stage"),
        )
        self.assertEqual(s["cmd"], FAKE_SCAN + " --root {dir}")
        self.assertEqual(self.tarballs(), ["repos/example-org/example-project/tarball/" + HEAD_A])
        (call,) = self.scans()
        self.assertEqual(call["argv"][0], "--root")
        self.assertEqual(sorted(call["files"]), ["README.md", "lib/x.py"])  # the head's tree, its top folder gone
        self.assertFalse(os.path.exists(call["argv"][1]))  # the throwaway folder is removed
        aid = self.checker()
        self.assertEqual(self.file(aid, GOOD)[0], 0)
        rc, out, err = self.team("stack", "post", "st-0001", "--ci", "green", "--heavy", "n/a", "--scan", "dirty",
                                 "--shots", "n/a")  # fmt: skip
        self.assertEqual(rc, 0, err)
        self.assertIn("--scan «dirty» не засчитан: его перекрыл скан депо над головой PR", out)
        self.assertIn("Скан депо: чисто — PR #301 на aaaaaaa", out)
        self.assertEqual(len(self.scans()), 1)  # fresh: not scanned again at the gate
        self.assertEqual(self.car()["stage"], "acceptance")


class LinkTest(ScanBase):
    def test_a_link_in_the_tree_is_left_out_counted_and_said(self):
        from depot2.i18n import t

        self.tree(HEAD_A, {"README.md": "clean\n", "docs/in": {"link": "../README.md"}, "docs/out": {"link": "/etc"}})
        self.built()
        s = self.scan()
        self.assertEqual((s["verdict"], s["links"]), ("clean", 2))
        (call,) = self.scans()
        self.assertEqual(sorted(call["files"]), ["README.md"])  # no link made: the scan reads files and folders only
        self.assertIn(t("headscan.links", n=2), self.ok("car", "show", "tr-0001:0"))

    def test_every_setting_of_the_scan_is_read_through_gates(self):
        self.assertEqual((headscan.command({}), headscan.scan_setting({})), (["", "{dir}"], None))
        cfg = {"gates": {"scan": "~/s", "scan_args": ["-r", "{dir}"], "scan_timeout_s": 9, "scan_dirty": "FOUND"}}
        self.assertEqual(
            (headscan.command(cfg), headscan.scan_timeout_s(cfg), headscan.scan_dirty(cfg)),
            (["~/s", "-r", "{dir}"], 9, "FOUND"),
        )
        self.assertIs(headscan.scan_setting({"gates": {"scan": False}}), False)

    def test_unpack_makes_no_link_of_any_kind(self):
        import io
        import shutil
        import tarfile
        import tempfile

        d = tempfile.mkdtemp(prefix="depot2-unpack-test-")
        self.addCleanup(shutil.rmtree, d, True)
        tgz = os.path.join(d, "head.tar.gz")
        with tarfile.open(tgz, "w:gz") as tar:
            data = b"text\n"
            info = tarfile.TarInfo("o-r-abc1234/a.txt")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
            for name, kind, target in (
                ("sym", tarfile.SYMTYPE, "a.txt"),
                ("hard", tarfile.LNKTYPE, "o-r-abc1234/a.txt"),
                ("away", tarfile.SYMTYPE, "../../../outside"),
            ):
                info = tarfile.TarInfo(f"o-r-abc1234/{name}")
                info.type, info.linkname = kind, target
                tar.addfile(info)
        dest = os.path.join(d, "tree")
        os.makedirs(dest)
        self.assertEqual(headscan.unpack(tgz, dest), 3)
        self.assertEqual(os.listdir(dest), ["a.txt"])
        self.assertFalse(os.path.islink(os.path.join(dest, "a.txt")))


class DirtyTest(ScanBase):
    def test_dirty_sends_the_car_back_to_the_build_and_what_it_found_is_nowhere(self):
        self.tree(HEAD_A, {"README.md": "a line with %s in it\n" % HIT})  # noqa: UP031
        self.built()
        s = self.scan()
        self.assertEqual((s["verdict"], s["code"], s["head"]), ("dirty", 1, HEAD_A))
        self.assertEqual(self.stage(), "build")
        row = self.car()["stages"][-1]
        self.assertEqual((row["from"], row["stage"], row["why"]), ("check", "build", "скан депо aaaaaaa: грязно"))
        out = self.ok("car", "show", "tr-0001:0")
        self.assertIn("Скан депо: грязно — PR #301 на aaaaaaa", out)
        self.assertIn("держит ворота. Найденное не записано; посмотреть самому: d=$(mktemp -d) && gh api repos/", out)
        self.assertIn("--strip-components=1 && ", out)
        self.assertIn(' --root "$d"; rm -rf "$d"\n', out)  # the command ends its line
        self.assertEqual(self.post()[0], 1)  # the gates hold: the scan is dirty (and the check comes first)
        err = self.post()[2]
        self.assertIn("скан: скан депо aaaaaaa: грязно (найденное не записано; как посмотреть — depot2 car show", err)
        for text in (out, err):
            self.assertNotIn(HIT, text)
        self.assertEqual(self.leaked(), [])  # not in the database, the history, any file of the depot
        # the fix: a commit with code; on the way into the check again the scan is stale and runs anew, clean
        self.pr(head=HEAD_B, diff=DIFF_B)
        self.ok("car", "stage", "tr-0001:0", "check")
        self.assertEqual((self.scan()["verdict"], self.scan()["head"], self.stage()), ("clean", HEAD_B, "check"))


class StaleTest(ScanBase):
    def test_a_commit_with_code_makes_it_stale_and_main_merged_in_does_not(self):
        self.built()
        aid = self.checker()
        self.assertEqual(self.file(aid, GOOD)[0], 0)
        self.assertEqual(len(self.scans()), 1)
        self.pr(head=HEAD_C, diff=DIFF_A_MERGED)  # main merged in: the head moved, the PR's own changes did not
        rc, _, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertEqual(len(self.scans()), 1)  # the same changes: the scan is fresh, not run again
        self.assertEqual(self.scan()["head"], HEAD_A)
        self.pr(head=HEAD_B, diff=DIFF_B)  # a commit with code after the post: the merge add's gate scans anew
        self.tree(HEAD_B, {"lib/x.py": "b = %r\n" % HIT})  # noqa: UP031
        err = self.refused("merge", "add", "301", "--word", "301 — мердж")
        self.assertEqual(len(self.scans()), 2)
        self.assertIn("скан: скан депо bbbbbbb: грязно", err)
        self.assertEqual((self.scan()["verdict"], self.scan()["head"]), ("dirty", HEAD_B))  # kept though refused
        self.assertEqual(self.stage(), "acceptance")  # past the check the gate holds; nothing moves
        self.assertEqual(self.leaked(), [])

    def test_one_rule_of_freshness_for_the_check_and_the_scan(self):
        filed = {"head": HEAD_A, "changes": checks.changes_id(DIFF_A)}
        self.assertFalse(checks.stale_of(filed, {"head": HEAD_A, "changes": None}))
        self.assertFalse(checks.stale_of(filed, {"head": HEAD_C, "changes": checks.changes_id(DIFF_A_MERGED)}))
        self.assertTrue(checks.stale_of(filed, {"head": HEAD_B, "changes": checks.changes_id(DIFF_B)}))
        self.assertTrue(checks.stale_of(filed, {"head": HEAD_B, "changes": None}))


class ErrorTest(ScanBase):
    def test_an_error_holds_the_gates_and_the_next_gate_tries_again(self):
        d = read_json(self.gh)
        d["trees"] = {}  # no tree for any head: GitHub's 404
        write_json(self.gh, d)
        self.built()
        s = self.scan()
        self.assertEqual((s["verdict"], s["why"], self.stage()), ("error", "fetch", "check"))  # not the tree's fault
        self.assertIn("HTTP 404", s["error"])
        aid = self.checker()
        self.assertEqual(self.file(aid, GOOD)[0], 0)
        err = self.post()[2]
        self.assertIn("скан: скан депо aaaaaaa не прошёл: дерево головы не прочитано: HTTP 404", err)
        # a scan that fails on its own (exit 2: no folder it knows) is an error too, not dirty
        self.tree("*", {"README.md": "clean\n"})
        rc, _, err = self.team("--set", 'gates.scan_args=["{dir}"]', "stack", "post", "st-0001",
                               *self.handed("st-0001"))  # fmt: skip
        self.assertEqual(rc, 1)
        self.assertIn("не прошёл: код выхода 2", err)
        self.assertEqual((self.scan()["verdict"], self.scan()["code"], self.stage()), ("error", 2, "check"))
        rc, _, err = self.post()  # the next gate scans again: clean now
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.scan()["verdict"], "clean")
        rc, _, err = self.team("--set", "gates.scan=/nonexistent/scan", "tracks", "car", "check", "tr-0001:0")
        self.assertEqual(rc, 0, err)  # the views never scan

    def test_no_scan_set_holds_and_false_keeps_the_words(self):
        self.built()
        self.assertEqual(self.scan()["verdict"], "clean")
        self.pr(head=HEAD_B, diff=DIFF_B)
        aid = self.checker()
        self.assertEqual(self.file(aid, GOOD)[0], 0)
        err = self.refused("--set", "gates.scan=null", "stack", "post", "st-0001", *self.handed("st-0001"))
        self.assertIn("gates.scan не задан", err)
        rc, out, err = self.team("--set", "gates.scan=false", "stack", "post", "st-0001", *self.handed("st-0001"))
        self.assertEqual(rc, 0, err)  # the project goes without a scan: the words count, as before
        self.assertNotIn("Скан депо", out)


class FailedScanTest(ScanBase):
    """A scan that failed on its own (exit 1, a traceback, no verdict): with no `gates.scan_dirty` it is dirty, as
    before; with the word set, only a last line that starts with it is dirty, and the failure is an error.
    """

    word = None

    def team(self, *argv):
        return super().team(*(("--set", "gates.scan_dirty=" + self.word) if self.word else ()), *argv)

    def result(self, mode):
        """The scan of a PR's head ends so; the same scan of the texts the depot writes on the way stays plain."""
        for k, v in {"FAKE_SCAN_RESULT": mode, "FAKE_SCAN_RESULT_ON": "tree"}.items():
            self.addCleanup(self.restore, k, os.environ.get(k))
            os.environ[k] = v

    def test_with_no_word_a_crash_is_dirty_as_before(self):
        self.result("crash")
        self.built()
        s = self.scan()
        self.assertEqual((s["verdict"], s["code"], self.stage()), ("dirty", 1, "build"))

    def test_with_the_word_a_crash_is_an_error_and_the_word_is_dirty(self):
        self.word = "NOT CLEAN"
        self.result("crash")
        self.built()
        s = self.scan()
        self.assertEqual((s["verdict"], s["code"], s["why"], self.stage()), ("error", 1, "unsaid", "check"))
        out = self.ok("car", "show", "tr-0001:0")
        self.assertIn("не прошёл: кончился ни CLEAN, ни gates.scan_dirty (код выхода 1)", out)
        self.result("dirty0")  # exit 0, its last line «NOT CLEAN»: it said so
        self.assertEqual(self.post()[0], 1)
        s = self.scan()
        self.assertEqual((s["verdict"], s["code"], self.stage()), ("dirty", 0, "build"))
        self.assertEqual(self.leaked(), [])

    def test_the_word_is_one_line(self):
        for bad in ('gates.scan_dirty=""', 'gates.scan_dirty=["DIRTY"]', 'gates.scan_dirty="A\\nB"'):
            rc, _, err = super().team("--set", bad, "board")
            self.assertEqual(rc, 1, bad)
            self.assertIn("gates.scan_dirty — одна строка текста", err)


class NoPrTest(ScanBase):
    def test_with_no_pr_the_words_do_not_count(self):
        """Under the checker's rule the `--scan` words never count, with no PR too: nothing to scan, the post
        refused.
        """
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "поиск", "--brief", self.brief)
        self.ok("tracks", "car", "stack", "tr-0001:0", "--start")
        rc, out, err = self.team("stack", "post", "st-0001", "--ci", "green", "--heavy", "n/a", "--scan", "ok",
                                 "--shots", "n/a")  # fmt: skip
        self.assertEqual(rc, 1)
        self.assertIn("--scan «ok» не засчитан", out)
        self.assertIn("нет PR", err)
        self.assertEqual(self.scans(), [])


class AsBeforeTest(ScanBase):
    by = "author"

    def test_the_authors_rule_counts_the_words_and_scans_nothing(self):
        self.car_in_slot()
        self.pr()
        rc, _, err = self.post()
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.scans(), [])
        self.assertNotIn("scan", self.car())
        self.assertNotIn("Скан депо", self.ok("car", "show", "tr-0001:0"))
        self.assertIsNone(json.loads(self.ok("car", "show", "tr-0001:0", "--json"))["scan"])

    def test_the_words_still_hold_under_the_authors_rule(self):
        self.car_in_slot()
        self.pr()
        rc, _, err = self.team("stack", "post", "st-0001", "--ci", "green", "--heavy", "n/a", "--scan", "dirty",
                               "--shots", "n/a")  # fmt: skip
        self.assertEqual(rc, 1)
        self.assertIn("скан: dirty", err)


class ReposTest(ScanBase):
    def test_the_head_is_read_where_the_pr_is_open(self):
        """A car's PR in a repo of `pr_repos` (a tool the project ships): its head's tree comes from there."""
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "поиск", "--brief", self.brief)
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr(branch="another-car")
        d = read_json(self.gh)
        d["repos"] = {
            "example-org/tool": {"prs": {"301": dict(d["prs"]["301"], headRefName="feat", headRefOid=HEAD_B)}}
        }
        write_json(self.gh, d)
        self.ok("--set", 'pr_repos=["example-org/tool"]', "car", "stage", "tr-0001:0", "check")
        self.assertEqual(self.tarballs(), ["repos/example-org/tool/tarball/" + HEAD_B])
        self.assertEqual((self.scan()["repo"], self.scan()["head"]), ("example-org/tool", HEAD_B))


class ViewsTest(ScanBase):
    def test_the_scan_beside_the_checkers_marks_in_every_view(self):
        self.built()
        out = self.ok("tracks", "car", "check", "tr-0001:0")
        self.assertIn("Скан депо: чисто — PR #301 на aaaaaaa", out)
        self.assertIn("(car stage); засчитан в пункте DoD «скан».", out)
        out = self.ok("car", "show", "tr-0001:0")
        self.assertIn("Скан депо: чисто — PR #301 на aaaaaaa", out)
        self.assertIn("скан депо: чисто на aaaaaaa", out)  # the DoD's handed-in cells
        j = json.loads(self.ok("car", "show", "tr-0001:0", "--json"))["scan"]
        self.assertEqual((j["rule"], j["verdict"], j["head"], j["passed"]), (True, "clean", HEAD_A, True))
        board = json.loads(self.ok("board", "--json"))
        it = next(i for c in board["columns"] for i in c["items"] if i["ref"] == "tr-0001:0")
        self.assertEqual((it["stage"], it["scan"]["verdict"], it["scan"]["passed"]), ("check", "clean", True))
        self.assertNotIn("скан", " ".join(it["gate"]["unmet"]))
        self.pr(head=HEAD_B, diff=DIFF_B)
        out = self.ok("tracks", "car", "check", "tr-0001:0", "--from-pr")  # a read of the PR: the gate's rule
        self.assertIn("Скан депо: чисто — PR #301 на bbbbbbb", out)
        self.assertEqual(len(self.scans()), 2)

    def test_a_car_still_in_its_build_waits_for_the_scan(self):
        self.car_in_slot()
        self.pr()
        out = self.ok("car", "show", "tr-0001:0")
        self.assertIn("Скан депо: ещё нет (он идёт при входе вагона на этап «проверка»).", out)
        self.assertIn("скан: скана депо ещё нет (этап «проверка»)", out)
        self.assertEqual(Stack(self.t.state, self.t.cfg).get("st-0001")["where"], "slot")


class LocomotiveTest(ScanBase):
    def test_the_locomotives_scan_is_its_pulled_cars_too(self):
        loco = os.path.join(self.files, "loco.md")
        with open(loco, "w", encoding="utf-8") as f:
            f.write(slurp(self.brief) + "\n## tr-0001:1 вагон\n")
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "паровоз", "--brief", loco, "--size", "S")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief, "--size", "S")
        self.ok("tracks", "car", "carry", "tr-0001:0", "tr-0001:1")
        self.ok("agents", "start", "tr-0001:0", "--role", "build", "--usage", "0.5")
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.pr()
        self.tree(HEAD_A, {"a.md": HIT})
        self.ok("car", "stage", "tr-0001:0", "check")
        self.assertEqual((self.scan()["verdict"], self.scan("tr-0001:1")["verdict"]), ("dirty", "dirty"))
        self.assertEqual((self.stage("tr-0001:0"), self.stage("tr-0001:1")), ("build", "build"))
        self.assertEqual(len(self.scans()), 1)


class ConfigTest(ScanBase):
    def test_the_args_need_the_folder(self):
        rc, _, err = self.team("--set", 'gates.scan_args=["--root"]', "board")
        self.assertEqual(rc, 1)
        self.assertIn("gates.scan_args — список строк с {dir}", err)

    def test_the_timeout_is_whole_seconds(self):
        for bad in ("0.5", "1.5", "0", "true"):
            rc, _, err = self.team("--set", "gates.scan_timeout_s=" + bad, "board")
            self.assertEqual(rc, 1, bad)
            self.assertIn("gates.scan_timeout_s — целое число секунд, от 1", err)
        self.assertEqual(self.team("--set", "gates.scan_timeout_s=60", "board")[0], 0)
        self.assertEqual(headscan.scan_timeout_s({"gates": {}}), 1800)

    def test_one_assembly_of_the_command(self):
        """The record's text, the console's command and the run all take `command`: the scan, then its args."""
        cfg = {"gates": {"scan": "~/scan", "scan_args": ["--root", "{dir}"]}}
        self.assertEqual(headscan.command(cfg), ["~/scan", "--root", "{dir}"])
        self.assertEqual(headscan.cmd_text(cfg), "~/scan --root {dir}")
        self.assertIn(" && " + os.path.expanduser("~/scan") + ' --root "$d"; rm -rf', headscan.look(cfg, "o/r", HEAD_A))
        self.assertEqual(headscan.command({"gates": {"scan": "/x/scan"}}), ["/x/scan", "{dir}"])  # config.SCAN_ARGS

    def test_the_look_command(self):
        cfg = {"gates": {"scan": "/x/scan it", "scan_args": ["--root={dir}", "--no-git"]}}
        self.assertEqual(
            headscan.look(cfg, "o/r", HEAD_A),
            "d=$(mktemp -d) && gh api repos/o/r/tarball/"
            + HEAD_A
            + ' | tar -xz -C "$d" --strip-components=1 && \'/x/scan it\' --root="$d" --no-git; rm -rf "$d"',
        )


if __name__ == "__main__":
    unittest.main()
