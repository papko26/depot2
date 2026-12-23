"""The log of the ways out (exits.py): `exits log` and `exits show`, the backup's and the PR head scan's rows through the
one scan of a folder, the board's section. No row holds what a scan found (the fake scan's one word).
"""

import json
import os
import unittest
from datetime import datetime, timedelta

from test_check import HEAD_A
from test_extras import Base
from test_headscan import HIT as HEAD_HIT
from test_headscan import ScanBase
from test_push import HIT, PushBase, git

from depot2 import exits, i18n, scan
from depot2.board import Board
from depot2.stack import Stack


class ExitsCliTest(Base):
    def log(self, *argv):
        return self.team("exits", "log", *argv)

    def rows(self, *argv):
        rc, out, err = self.team("exits", "show", "--json", *argv)
        self.assertEqual(rc, 0, err)
        return json.loads(out)

    def test_a_row_is_logged_and_shown_newest_first(self):
        self.assertEqual(self.log("--path", "up", "--what", "a1..b2", "--verdict", "clean")[0], 0)
        self.assertEqual(self.log("--path", "mirror", "--what", "ref c3", "--verdict", "dirty", "--by", "hand")[0], 0)
        j = self.rows()
        self.assertEqual([r["path"] for r in j["rows"]], ["mirror", "up"])
        r = j["rows"][0]
        self.assertEqual((r["what"], r["verdict"], r["by"], r["v"]), ("ref c3", "dirty", "hand", 1))
        self.assertEqual(j["rows"][1]["by"], "exits log")  # the command, when none is given
        self.assertRegex(r["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        self.assertEqual([r["path"] for r in self.rows("--path", "up")["rows"]], ["up"])
        self.assertEqual(len(self.rows("--limit", "1")["rows"]), 1)

    def test_a_bad_row_is_refused_and_nothing_is_written(self):
        for argv in (
            ("--path", "bad path", "--what", "x", "--verdict", "clean"),
            ("--path", "up", "--what", "  ", "--verdict", "clean"),
            ("--path", "up", "--what", "x" * 201, "--verdict", "clean"),
        ):
            self.assertEqual(self.log(*argv)[0], 1, argv)
        with self.assertRaises(SystemExit):  # the verdict is one of the four
            self.log("--path", "up", "--what", "x", "--verdict", "fine")
        self.assertEqual(self.rows()["rows"], [])

    def test_what_is_folded_to_one_line(self):
        self.log("--path", "up", "--what", "a\n  b\tc", "--verdict", "skipped")
        self.assertEqual(self.rows()["rows"][0]["what"], "a b c")

    def test_since_takes_a_date_a_moment_or_days_back(self):
        self.log("--path", "up", "--what", "x", "--verdict", "clean")
        self.assertEqual(len(self.rows("--since", "7d")["rows"]), 1)
        self.assertEqual(len(self.rows("--since", "2000-01-01")["rows"]), 1)
        self.assertEqual(self.rows("--since", "2999-01-01")["rows"], [])
        self.assertEqual(self.team("exits", "show", "--since", "yesterday")[0], 1)

    def test_the_table_shows_the_rows(self):
        self.assertIn("Выходов не записано", self.team("exits", "show")[1])
        self.log("--path", "up", "--what", "a|b", "--verdict", "error")
        out = self.team("exits", "show")[1]
        self.assertIn("| up | a\\|b | error | exits log |", out)


class ExitsQuietTest(Base):
    def cfg(self, **kw):
        c = dict(self.t.cfg)
        c["exits_log"] = {**c["exits_log"], **kw}
        return c

    def test_a_watched_path_with_no_row_in_n_days_is_quiet(self):
        state = self.t.state
        exits.log(state, "fresh", "x", "clean")
        exits.log(state, "old", "x", "clean", at="2020-01-01T00:00:00+00:00")
        cfg = self.cfg(paths=["fresh", "old", "never"], stale_days=7)
        q = {x["path"]: x["last"] for x in exits.quiet(state, cfg)}
        self.assertEqual(sorted(q), ["never", "old"])
        self.assertIsNone(q["never"])
        self.assertEqual(q["old"], "2020-01-01T00:00:00+00:00")
        self.assertEqual(exits.quiet(state, self.cfg(paths=[])), [])  # none watched: none quiet

    def test_the_board_shows_the_latest_rows_and_the_quiet_paths(self):
        exits.log(self.t.state, "up", "a..b", "clean")
        cfg = self.cfg(paths=["up", "mirror"])
        b = Board(self.t.state, cfg)
        j = b.to_json()["exits"]
        self.assertEqual([r["path"] for r in j["latest"]], ["up"])
        self.assertEqual([q["path"] for q in j["quiet"]], ["mirror"])
        md = b.md()
        self.assertIn("### Выходы", md)
        self.assertIn("| up | a..b | clean |", md)
        self.assertIn("mirror: выходов нет 7 дн.", md)

    def test_the_settings_are_checked(self):
        from depot2 import config

        for bad in ({"stale_days": 0}, {"stale_days": True}, {"paths": "up"}, {"paths": ["a b"]}, {"head_path": ""}):
            cfg = json.loads(json.dumps(self.t.cfg))
            cfg["exits_log"].update(bad)
            with self.assertRaises(ValueError, msg=bad):
                config.check(cfg)


MAP = [
    {"name": "mirror", "kind": "git", "where": "a remote", "gate": "scan"},
    {"name": "pages", "kind": "deploy", "where": "a site", "gate": "ci", "logged": False},
]
# the two names the depot's own writers log under: a full map describes them too
OWN = [
    {"name": "backup", "kind": "backup", "where": "the backup remote", "gate": "scan", "logged": False},
    {"name": "head", "kind": "gh", "where": "a PR's checks", "gate": "scan", "logged": False},
]
FULL = [*MAP, *OWN]


class ExitsMapTest(Base):
    def cfg(self, m):
        c = dict(self.t.cfg)
        c["exits"] = m
        return c

    def test_a_way_without_a_gate_fails(self):
        exits.log(self.t.state, "mirror", "x", "clean")
        self.assertEqual(exits.check(self.t.state, self.cfg(FULL)), [])
        for word in ("none", "None", " ", "-"):
            bad = exits.check(self.t.state, self.cfg([{**MAP[0], "gate": word if word.strip() else "none"}, *OWN]))
            self.assertEqual([(b["path"], b["why"]) for b in bad], [("mirror", "no_gate")], word)

    def test_a_logged_way_with_no_recent_row_fails_and_an_unlogged_one_does_not(self):
        bad = exits.check(self.t.state, self.cfg(FULL))
        self.assertEqual([(b["path"], b["why"], b["last"]) for b in bad], [("mirror", "quiet", None)])
        exits.log(self.t.state, "mirror", "x", "clean", at="2020-01-01T00:00:00+00:00")
        self.assertEqual([b["why"] for b in exits.check(self.t.state, self.cfg(FULL))], ["quiet"])
        exits.log(self.t.state, "mirror", "y", "clean")
        self.assertEqual(exits.check(self.t.state, self.cfg(FULL)), [])

    def test_a_path_the_depot_knows_and_the_map_leaves_out_fails(self):
        exits.log(self.t.state, "mirror", "x", "clean")
        exits.log(self.t.state, "stray", "x", "clean")
        cfg = self.cfg(FULL)
        cfg["exits_log"] = {**cfg["exits_log"], "paths": ["listed"]}
        bad = exits.check(self.t.state, cfg)
        self.assertEqual(sorted((b["path"], b["why"]) for b in bad), [("listed", "unmapped"), ("stray", "unmapped")])
        self.assertEqual([b["last"] is None for b in bad if b["path"] == "listed"], [True])
        # the writers' own names are known without a single row
        bad = exits.check(self.t.state, self.cfg([MAP[0]]))
        self.assertEqual(sorted(b["path"] for b in bad if b["why"] == "unmapped"), ["backup", "head", "stray"])
        self.assertIn("- stray: ", exits.check_md([MAP[0]], bad))

    def test_an_empty_map_with_known_paths_fails_and_says_so(self):
        bad = exits.check(self.t.state, self.cfg([]))
        self.assertEqual([(b["path"], b["why"]) for b in bad], [("backup", "unmapped"), ("head", "unmapped")])
        md = exits.check_md([], bad)
        self.assertIn("backup", md)
        self.assertIn("head", md)
        self.assertNotIn("ok", md.lower().split())
        rc, out, _ = self.team("exits", "check")
        self.assertEqual(rc, 1)
        self.assertIn("backup", out)

    def test_the_board_shows_a_path_the_map_leaves_out(self):
        exits.log(self.t.state, "stray", "x", "clean")
        b = Board(self.t.state, self.cfg(FULL))
        self.assertEqual(b.to_json()["exits"]["unmapped"], ["stray"])
        self.assertIn("stray: ", b.md().split("### Выходы")[1])

    def test_the_board_shows_a_way_with_no_gate(self):
        cfg = self.cfg([{**MAP[0], "gate": "none"}])
        b = Board(self.t.state, cfg)
        self.assertEqual(b.to_json()["exits"]["ungated"], ["mirror"])
        self.assertIn("mirror: без ворот", b.md())

    def test_the_map_is_checked(self):
        from depot2 import config

        for bad in (
            "x",
            [{"name": "a b", "kind": "git", "where": "w", "gate": "g"}],
            [{"name": "a", "kind": "ftp", "where": "w", "gate": "g"}],
            [{"name": "a", "kind": "git", "where": "", "gate": "g"}],
            [{"name": "a", "kind": "git", "where": "w"}],
            [{"name": "a", "kind": "git", "where": "w", "gate": "g", "logged": "no"}],
            [{"name": "a", "kind": "git", "where": "w", "gate": "g", "x": 1}],
            [MAP[0], MAP[0]],
        ):
            cfg = json.loads(json.dumps(self.t.cfg))
            cfg["exits"] = bad
            with self.assertRaises(ValueError, msg=bad):
                config.check(cfg)
        cfg = json.loads(json.dumps(self.t.cfg))
        cfg["exits"] = FULL
        config.check(cfg)

    def test_the_command_exits_one_on_a_gap_and_zero_when_none(self):
        self.team("exits", "log", "--path", "mirror", "--what", "x", "--verdict", "clean")
        rc, out, _ = self.team("--set", "exits=" + json.dumps([MAP[0], *OWN]), "exits", "check")
        self.assertEqual((rc, "mirror" in out), (0, True))
        gap = json.dumps([{**MAP[0], "gate": "none"}, *OWN])
        rc, out, _ = self.team("--set", "exits=" + gap, "exits", "check", "--json")
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(out)["bad"][0]["why"], "no_gate")


# a way whose newest row has to be clean: a second look at what already left, with a silence term of its own
SECOND = {"name": "rescan", "kind": "git", "where": "a second look", "gate": "scan", "last": "clean", "stale_days": 2}
GATED = {"name": "mirror", "kind": "git", "where": "a remote", "gate": "scan"}


def ago(days):
    return (datetime.now().astimezone() - timedelta(days=days)).isoformat(timespec="seconds")


class ExitsLastTest(Base):
    def cfg(self, second=SECOND):
        c = dict(self.t.cfg)
        c["exits"] = [GATED, second, *OWN]
        return c

    def log(self, path, verdict, at=None):
        exits.log(self.t.state, path, "secret-range " + verdict, verdict, at=at)

    def why(self, cfg=None):
        return [(b["path"], b["why"]) for b in exits.check(self.t.state, cfg or self.cfg())]

    def stack_lines(self, cfg=None):
        return Stack(self.t.state, cfg or self.cfg()).md().splitlines()

    def test_a_last_row_that_is_not_clean_fails_until_a_clean_one_comes(self):
        self.log("mirror", "clean")
        for verdict in ("dirty", "error", "skipped"):
            self.log("rescan", verdict)
            (bad,) = exits.check(self.t.state, self.cfg())
            self.assertEqual((bad["path"], bad["why"], bad["verdict"]), ("rescan", "bad_last", verdict))
            self.assertTrue(bad["last"])
            self.log("rescan", "clean")
            self.assertEqual(self.why(), [], verdict)

    def test_the_newest_row_by_its_time_is_the_last_one(self):
        self.log("mirror", "clean")
        self.log("rescan", "clean", at=ago(0))
        self.log("rescan", "dirty", at=ago(1))  # written later, older: not the last
        self.assertEqual(self.why(), [])

    def test_a_gates_dirty_row_is_its_normal_work(self):
        self.log("mirror", "dirty")  # the gate stopped a push
        self.log("rescan", "clean")
        self.assertEqual(self.why(), [])
        self.assertEqual(Board(self.t.state, self.cfg()).to_json()["exits"]["alarms"], [])
        self.assertEqual(self.stack_lines()[0], i18n.t("stack.heading"))

    def test_a_way_has_a_silence_term_of_its_own(self):
        self.log("mirror", "clean", at=ago(3))
        self.log("rescan", "clean", at=ago(3))
        self.assertEqual(self.why(), [("rescan", "quiet")])  # 3 days: past its own 2, within the common 7
        (q,) = exits.quiet(self.t.state, self.cfg())
        self.assertEqual((q["path"], q["days"]), ("rescan", 2))
        md = Board(self.t.state, self.cfg()).md()
        self.assertIn("rescan: выходов нет 2 дн.", md)

    def test_the_check_says_the_verdict_the_time_and_where_to_look_and_nothing_else(self):
        self.log("mirror", "clean")
        at = ago(0)
        self.log("rescan", "dirty", at=at)
        for lang, word in (("ru", "грязно"), ("en", "dirty")):
            with i18n.using(lang):
                bad = exits.check(self.t.state, self.cfg())
                md = exits.check_md(self.cfg()["exits"], bad)
                line = next(x for x in md.splitlines() if x.startswith("- rescan"))
                for part in (word, at, "a second look", "exits show --path rescan"):
                    self.assertIn(part, line, lang)
                self.assertNotIn("secret-range", md)
        for lang, word in (("ru", "ошибка"), ("en", "error")):
            self.log("rescan", "error")
            with i18n.using(lang):
                self.assertIn(word, exits.check_md([], exits.check(self.t.state, self.cfg())))
        for lang, word in (("ru", "пропущено"), ("en", "skipped")):
            self.log("rescan", "skipped")
            with i18n.using(lang):
                self.assertIn(word, exits.check_md([], exits.check(self.t.state, self.cfg())))

    def test_the_command_exits_one_on_a_bad_last_row(self):
        self.log("mirror", "clean")
        self.log("rescan", "error")
        setting = "exits=" + json.dumps([GATED, SECOND, *OWN])
        rc, out, _ = self.team("--set", setting, "exits", "check")
        self.assertEqual(rc, 1)
        self.assertIn("- rescan: ", out)
        rc, out, _ = self.team("--set", setting, "exits", "check", "--json")
        self.assertEqual((rc, json.loads(out)["bad"][0]["why"]), (1, "bad_last"))

    def test_the_stack_opens_with_it_in_both_languages(self):
        self.log("rescan", "error")
        for lang, word in (("ru", "ошибка"), ("en", "error")):
            with i18n.using(lang):
                first = self.stack_lines()[0]
                for part in ("rescan", word, "a second look", "exits show --path rescan"):
                    self.assertIn(part, first, lang)
                self.assertNotIn("secret-range", first)
        setting = "exits=" + json.dumps([GATED, SECOND, *OWN])
        for argv in (("stack",), ("stack", "--md"), ("board", "--view", "stack")):
            rc, out, err = self.team("--set", setting, *argv)
            self.assertEqual(rc, 0, err)
            self.assertLess(out.index("rescan"), out.index(i18n.t("stack.heading")), argv)
        self.log("rescan", "clean")
        self.assertEqual(self.stack_lines()[0], i18n.t("stack.heading"))

    def test_a_way_with_no_row_yet_is_quiet_and_does_not_shout_in_the_stack(self):
        self.log("mirror", "clean")
        self.assertEqual(self.why(), [("rescan", "quiet")])
        self.assertEqual(self.stack_lines()[0], i18n.t("stack.heading"))
        self.assertEqual(Board(self.t.state, self.cfg()).to_json()["exits"]["alarms"], [])

    def test_a_way_that_had_rows_and_fell_silent_opens_the_stack_too(self):
        self.log("rescan", "clean", at=ago(3))
        first = self.stack_lines()[0]
        self.assertIn("rescan", first)
        self.assertIn("2 дн.", first)

    def test_the_board_section_and_its_json_carry_the_alarm(self):
        self.log("mirror", "clean")
        self.log("rescan", "dirty")
        b = Board(self.t.state, self.cfg())
        (a,) = b.to_json()["exits"]["alarms"]
        self.assertEqual((a["path"], a["why"], a["verdict"]), ("rescan", "bad_last", "dirty"))
        self.assertNotIn("secret-range", json.dumps(a, ensure_ascii=False))
        self.assertIn(a["line"], b.md().split("### Выходы")[1])

    def test_the_two_fields_are_checked(self):
        from depot2 import config

        for bad in (
            {"last": "dirty"},
            {"last": True},
            {"last": None},
            {"last": ""},
            {"stale_days": 0},
            {"stale_days": True},
            {"stale_days": "2"},
            {"stale_days": 1.5},
            {"stale_days": None},
        ):
            cfg = json.loads(json.dumps(self.t.cfg))
            cfg["exits"] = [{**GATED, **bad}]
            with self.assertRaises(ValueError, msg=bad):
                config.check(cfg)
        cfg = json.loads(json.dumps(self.t.cfg))
        cfg["exits"] = [GATED, SECOND, *OWN]
        config.check(cfg)


class ScanJournalTest(unittest.TestCase):
    def test_the_one_scan_hands_its_verdict_to_the_journal_once(self):
        got = []
        settings = {"scan": "/nonexistent/scan"}
        self.assertEqual(scan.scan_folder(settings, "/tmp", journal=got.append)[0], "missing")
        self.assertEqual(got, ["missing"])
        got.clear()
        self.assertEqual(scan.scan_files(settings, [("a.txt", "x")], journal=got.append)[0], "missing")
        self.assertEqual(got, ["missing"])

    def test_a_scan_word_is_a_rows_verdict(self):
        self.assertEqual(
            {w: exits.SCAN_VERDICTS[w] for w in ("clean", "dirty", "unsaid", "missing", "timeout")},
            {"clean": "clean", "dirty": "dirty", "unsaid": "error", "missing": "error", "timeout": "error"},
        )


class BackupRowsTest(PushBase):
    def rows(self):
        p = self.team("exits", "show", "--json")
        return json.loads(p.stdout)["rows"]

    def test_each_push_scan_is_a_row_and_a_dirty_one_is_a_dirty_row(self):
        self.add_remote()
        self.commits(2)
        self.team("backup", "--push")
        rows = self.rows()
        self.assertEqual([(r["path"], r["verdict"], r["by"]) for r in rows], [("backup", "clean", "backup")] * 2)
        self.assertTrue(any(r["what"].startswith("..") for r in rows))  # the first push carries all of the history
        self.assertTrue(any(r["what"] == "files @" + self.head()[:12] for r in rows))
        self.commits(1)
        p = self.team("backup", "--push", ok=False, FAKE_SCAN_RESULT="dirty")
        self.assertEqual(p.returncode, 1)
        newest = self.rows()[0]
        self.assertEqual((newest["path"], newest["verdict"]), ("backup", "dirty"))
        # no finding anywhere: the private word is in no row, no output of the log
        self.assertNotIn(HIT, json.dumps(self.rows()))
        self.assert_never_shown(HIT)

    def test_a_push_without_a_scan_is_a_skipped_row(self):
        self.add_remote()
        self.commits(1)
        self.sets = ["backup.git.scan=false"]
        self.team("backup", "--push")
        self.assertEqual([(r["path"], r["verdict"]) for r in self.rows()], [("backup", "skipped")])

    def test_the_rows_stay_out_of_the_git_export_and_its_count_of_writes(self):
        from depot2 import push

        before = push.db_writes(self.t.state)
        exits.log(self.t.state, "backup", "x", "clean")
        self.assertEqual(push.db_writes(self.t.state), before)
        self.add_remote()
        self.sets.append("backup.git.export=db-export")
        self.team("backup", "--push")
        self.assertEqual([r["path"] for r in self.rows()], ["backup"] * 3)
        self.assertNotIn("db-export/exits.jsonl", git(self.root, "ls-files", "db-export").stdout)
        out = self.team("backup", "--push").stdout  # the scans' own rows made no change: nothing to push
        self.assertIn("без коммита (папка такая же, как в HEAD)", out)


class HeadRowsTest(ScanBase):
    def rows(self):
        return json.loads(self.ok("exits", "show", "--json"))["rows"]

    def test_the_scan_of_a_head_is_a_row_with_the_pr_and_the_head_and_no_finding(self):
        self.built()
        (row,) = self.rows()
        self.assertEqual(
            (row["path"], row["verdict"], row["what"], row["by"]), ("head", "clean", "#301 " + HEAD_A[:12], "car stage")
        )
        self.assertNotIn(HEAD_HIT, json.dumps(row))

    def test_a_dirty_head_is_a_dirty_row(self):
        self.tree(HEAD_A, {"README.md": "a line with %s in it\n" % HEAD_HIT})  # noqa: UP031
        self.built()
        self.assertEqual([r["verdict"] for r in self.rows()], ["dirty"])
        self.assertNotIn(HEAD_HIT, json.dumps(self.rows()))
        self.assertEqual(self.leaked(), [])


if __name__ == "__main__":
    os.environ.setdefault("DEPOT2_LANG", "ru")
    unittest.main()
