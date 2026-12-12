"""The project's rules for its builders (`depot2 rules`, the config's rules.files): each file shown only as a brief is
— a real .md file inside web.docs.dirs, at most MAX_DOC of it; any other listed with the reason and never read.
`agents start` names them under the run's folder: the shown ones in one line and in the agent's record, each other one
with ⚠ and why, nothing when there are none. Every name and text in it is made up.
"""

import json
import os
import shutil
import tempfile
from unittest import mock

from helpers import read_history as read_jsonl
from test_agents import AgentsBase
from test_extras import Base

from depot2 import artifacts, webui


class RulesTest(Base):
    def setUp(self):
        super().setUp()
        self.top = tempfile.mkdtemp(prefix="depot2-rules-")
        self.docs = os.path.join(self.top, "docs")
        self.other = os.path.join(self.top, "other")
        for d in (self.docs, self.other):
            os.makedirs(d)
        self.write(
            "docs/builders.md", "# Rules for builders\n\n1. **Tests first.** `make test`\n\n<script>alert(1)</script>\n"
        )
        self.write("docs/plain.md", "no heading here\n")
        self.write("docs/notes.txt", "# not markdown\n")
        self.write("other/secret.md", "# private\n")
        os.symlink(os.path.join(self.other, "secret.md"), os.path.join(self.docs, "link.md"))

    def tearDown(self):
        shutil.rmtree(self.top, ignore_errors=True)
        super().tearDown()

    def write(self, rel, text):
        with open(os.path.join(self.top, rel), "w", encoding="utf-8") as f:
            f.write(text)

    def rules(self, files, *argv, dirs=None):
        sets = [
            "--set",
            "rules.files=" + json.dumps(files),
            "--set",
            "web.docs.dirs=" + json.dumps([self.docs] if dirs is None else dirs),
        ]
        self.team(*sets, "texts", "sync")  # the rules are texts of the database: the list never opens their files
        return self.team(*([*sets, "rules", *list(argv)]))

    def got(self, files, **kw):
        rc, out, err = self.rules(files, "--json", **kw)
        self.assertEqual(rc, 0, err)
        return json.loads(out)

    def test_none(self):
        rc, out, err = self.team("rules")
        self.assertEqual(rc, 0, err)
        self.assertIn("Правил нет: rules.files в конфиге не называет ни одного файла", out)
        self.assertEqual(
            json.loads(self.team("rules", "--json")[1]), {"v": 1, "files": [], "n": 0, "shown": 0, "own": []}
        )

    def test_a_file_its_title_text_and_date(self):
        p, plain = os.path.join(self.docs, "builders.md"), os.path.join(self.docs, "plain.md")
        j = self.got([p, plain])
        self.assertEqual((j["n"], j["shown"]), (2, 2))
        f = j["files"][0]
        self.assertEqual(
            (f["path"], f["title"], f["shown"], f["why"], f["cut"]), (p, "Rules for builders", True, None, False)
        )
        self.assertIn("<script>alert(1)</script>", f["text"])  # as text: the page escapes it
        self.assertEqual((f["bytes"], f["size"]), (os.path.getsize(p), "%d Б" % os.path.getsize(p)))  # noqa: UP031
        self.assertEqual(f["mtime"], artifacts.iso(os.path.getmtime(p)))
        self.assertEqual(j["files"][1]["title"], "plain.md")  # no heading: the file's name
        _rc, out, _ = self.rules([p, plain])
        self.assertIn("Файлов 2 (rules.files), показано 2.", out)
        self.assertIn("| Rules for builders | `%s` | %d Б |" % (p, os.path.getsize(p)), out)  # noqa: UP031
        self.assertEqual(self.rules([p, plain], "--md")[1], out)
        home = os.path.expanduser("~")
        if p.startswith(home + "/"):  # a path from ~ is read as the home's
            self.assertTrue(self.got(["~" + p[len(home) :]])["files"][0]["shown"])

    def test_what_is_not_shown_says_why_and_is_never_read(self):
        files = [
            os.path.join(self.other, "secret.md"),
            os.path.join(self.docs, "link.md"),
            os.path.join(self.docs, "notes.txt"),
            os.path.join(self.docs, "gone.md"),
            os.path.join(self.docs, "..", "other", "secret.md"),
            os.path.join(self.docs, "builders.md"),
        ]
        j = self.got(files)
        self.assertEqual(
            [(f["shown"], f["why"]) for f in j["files"]],
            [
                (False, "не документ web.docs.dirs"),
                (False, "не документ web.docs.dirs"),
                (False, "не файл .md"),
                (False, files[3] + ": нет такого файла"),  # no text and no file (textsrc.not_imported)
                (False, "не документ web.docs.dirs"),
                (True, None),
            ],
        )
        self.assertEqual((j["n"], j["shown"]), (6, 1))
        for f in j["files"][:5]:
            self.assertEqual((f["text"], f["bytes"], f["mtime"]), (None, None, None))
        _rc, out, _ = self.rules(files)
        self.assertIn("| — | `%s` | ⚠ не документ web.docs.dirs | — |" % files[0], out)  # noqa: UP031
        for text in (json.dumps(j), out):
            self.assertNotIn("private", text)
        j = self.got([os.path.join(self.docs, "builders.md")], dirs=[])
        self.assertEqual(j["files"][0]["why"], "web.docs.dirs пуст: ни один файл не показывается")

    def test_a_long_file_is_cut(self):
        self.write("docs/long.md", "# Long\n" + "x" * 300)
        with mock.patch.object(webui, "MAX_DOC", 100):
            f = self.got([os.path.join(self.docs, "long.md")])["files"][0]
        self.assertEqual((f["shown"], f["cut"], len(f["text"])), (True, True, 100))

    def test_the_config(self):
        for bad in ('"docs/builders.md"', '["docs/builders.md"]', "[5]", '[""]', "{}"):
            rc, _, err = self.team("--set", "rules.files=" + bad, "rules")
            self.assertEqual(rc, 1, bad)
            self.assertIn("rules.files — список Markdown-файлов правил, каждый — путь от / или ~", err)
        self.assertEqual(self.team("--set", "rules.files=[]", "rules")[0], 0)
        for bad in ('{"nobody": []}', '{"check": "/r.md"}', '{"check": ["r.md"]}', '{"check": [""]}', "[]"):
            rc, _, err = self.team("--set", "rules.roles=" + bad, "rules")
            self.assertEqual(rc, 1, bad)
            self.assertIn("rules.roles — {роль: список Markdown-файлов правил", err)
            self.assertIn("для ролей sketch, plan, build, docs, mergefix, check", err)
        self.assertEqual(self.team("--set", 'rules.roles={"check": null, "docs": []}', "rules")[0], 0)

    def test_a_roles_own_list_is_listed_with_its_role(self):
        builders, plain = os.path.join(self.docs, "builders.md"), os.path.join(self.docs, "plain.md")
        sets = ["--set", "rules.roles=" + json.dumps({"check": [plain, builders], "docs": [plain]})]
        self.team(*sets, "--set", "web.docs.dirs=" + json.dumps([self.docs]), "texts", "sync")
        rc, out, err = self.team(
            *sets,
            "--set",
            "rules.files=" + json.dumps([builders]),
            "--set",
            "web.docs.dirs=" + json.dumps([self.docs]),
            "rules",
            "--json",
        )
        self.assertEqual(rc, 0, err)
        j = json.loads(out)
        self.assertEqual(j["own"], ["docs", "check"])  # the roles' order of the config
        self.assertEqual(  # every file once: rules.files, then the roles' own lists; `texts sync` took them all
            [(f["path"], f["shown"], f["common"], f["roles"]) for f in j["files"]],
            [(builders, True, True, ["check"]), (plain, True, False, ["docs", "check"])],
        )
        out = self.team(
            *sets,
            "--set",
            "rules.files=" + json.dumps([builders]),
            "--set",
            "web.docs.dirs=" + json.dumps([self.docs]),
            "rules",
        )[1]
        self.assertIn("Роли со своим списком (rules.roles): docs, check; остальным ролям выдаётся rules.files.", out)
        self.assertIn("| plain.md | `%s` (rules.roles.docs, rules.roles.check) |" % plain, out)  # noqa: UP031


class StartRulesTest(AgentsBase):
    """`agents start` names the rules beside the run's folder, by the Rules tab's own check; reads none of them."""

    def setUp(self):
        super().setUp()
        self.top = tempfile.mkdtemp(prefix="depot2-start-rules-")
        self.docs, self.other, self.art = (os.path.join(self.top, d) for d in ("docs", "other", "cars"))
        for d in (self.docs, self.other):
            os.makedirs(d)
        for rel in ("docs/builders.md", "docs/review.md", "docs/notes.txt", "other/secret.md"):
            with open(os.path.join(self.top, rel), "w", encoding="utf-8") as f:
                f.write("# private\n")
        self.builders, self.review = os.path.join(self.docs, "builders.md"), os.path.join(self.docs, "review.md")

    def tearDown(self):
        shutil.rmtree(self.top, ignore_errors=True)
        super().tearDown()

    def sets(self, files, dirs=None, art=True):
        sets = [
            "--set",
            "rules.files=" + json.dumps(files),
            "--set",
            "web.docs.dirs=" + json.dumps([self.docs] if dirs is None else dirs),
        ]
        return [*sets, "--set", "artifacts.dir=" + self.art] if art else sets

    def started(self, files, ref="tr-0001:1", dirs=None, art=True, more=()):
        sets = [*more, *self.sets(files, dirs, art)]
        rc, out, err = self.team(*([*sets, "agents", "start", ref, "--role", "build", "--usage", "0.5"]))
        self.assertEqual(rc, 0, err)
        return out.splitlines()

    def history(self, aid):
        return next(
            h
            for h in read_jsonl(self.t.state.path("agents-history.jsonl"))
            if h["event"] == "start" and h["agent"] == aid
        )

    def test_the_runs_text_files_enter_the_database_when_it_stops(self):
        self.started([self.builders])
        folder = os.path.join(self.art, "tr-0001-1")
        with open(os.path.join(folder, "notes.md"), "w", encoding="utf-8") as f:
            f.write("# run notes\n")
        with open(os.path.join(folder, "shot.png"), "wb") as f:
            f.write(b"\x89PNG\0")
        sets = ["--set", "artifacts.dir=" + self.art]
        self.assertEqual(self.team(*sets, "agents", "stop", "ag-0001", "--why", "done")[0], 0)
        tx = self.t.state.texts
        self.assertEqual(tx.read(os.path.join(os.path.realpath(self.art), "tr-0001-1", "notes.md")), "# run notes\n")
        self.assertEqual([h["kind"] for h in tx.listing("file")], ["file"])  # the picture stays a file

    def test_the_line_under_the_runs_folder_the_record_and_the_others_with_why(self):
        notes, gone = os.path.join(self.docs, "notes.txt"), os.path.join(self.docs, "gone.md")
        secret = os.path.join(self.other, "secret.md")
        out = self.started([self.builders, notes, self.review, gone, secret])
        files = out.index("файлы прогона: %s/tr-0001-1/" % self.art)  # noqa: UP031
        self.assertEqual(
            out[files + 1 :],
            [
                "бриф, из базы: `depot2 texts show tr-0001:1 --version 1` (версия 1)",
                "правила, из базы: `depot2 texts show %s --version 1` (версия 1), `depot2 texts show %s --version 1` (версия 1)"  # noqa: UP031
                % (self.builders, self.review),
                "⚠ правило %s не передано прогону: не файл .md" % notes,  # noqa: UP031
                "⚠ правило %s не передано прогону: %s: нет такого файла" % (gone, gone),  # noqa: UP031 (textsrc.not_imported)
                "⚠ правило %s не передано прогону: не документ web.docs.dirs" % secret,  # noqa: UP031
            ],
        )
        self.assertNotIn("private", "\n".join(out))
        self.assertEqual(self.agents().get("ag-0001")["rules"], [self.builders, self.review])
        self.assertEqual(self.history("ag-0001")["rules"], [self.builders, self.review])
        self.assertIn(
            "- правила: %s, %s (rules.files или свой список роли, rules.roles)" % (self.builders, self.review),  # noqa: UP031
            self.team("agents", "show", "ag-0001")[1],
        )
        self.assertEqual(
            json.loads(self.team("agents", "--json")[1])["agents"][0]["rules"], [self.builders, self.review]
        )

    def test_as_the_config_names_them_and_without_the_runs_folder(self):
        tilde = "~/docs/builders.md"
        with mock.patch.dict(os.environ, {"HOME": self.top}):  # a path from ~ is read as the home's
            out = self.started([tilde], dirs=["~/docs"], art=False)
        shown = os.path.join(self.top, "docs", "builders.md")  # a text's key: the path, `~` expanded
        self.assertEqual(out[-1], "правила, из базы: `depot2 texts show %s --version 1` (версия 1)" % shown)  # noqa: UP031
        self.assertNotIn("файлы прогона", "\n".join(out))
        # the run's record keeps the key it was handed by (`~` expanded once), never the word: no place `~/…`
        self.assertEqual(self.agents().get("ag-0001")["rules"], [shown])

    def test_a_role_with_its_own_list_is_handed_it_any_other_role_rules_files(self):
        sets = ["--set", "rules.roles=" + json.dumps({"sketch": [self.review]})]

        def line(p):
            return f"правила, из базы: `depot2 texts show {p} --version 1` (версия 1)"

        out = self.started([self.builders], ref="tr-0001:1", more=sets)  # a build: rules.files
        self.assertEqual(out[-1], line(self.builders))
        start = ["agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "0.5"]
        rc, out, err = self.team(*sets, *self.sets([self.builders]), *start)
        self.assertEqual(rc, 0, err)  # a sketch: its own list, in place of rules.files
        self.assertEqual(out.splitlines()[-1], line(self.review))
        self.assertEqual(self.agents().get("ag-0002")["rules"], [self.review])
        self.assertIn(
            f"- правила: {self.review} (rules.files или свой список роли, rules.roles)",
            self.team("agents", "show", "ag-0002")[1],
        )
        self.team("agents", "attach", "ag-0002", "run-sketch")
        role = ["agents", "role", "ag-0002", "build", "--usage", "0.5", "--force", "--why", "the same run builds"]
        rc, out, err = self.team(*sets, *self.sets([self.builders]), *role)
        self.assertEqual(rc, 0, err)  # the same run in another role: that role's rules (here rules.files)
        self.assertIn(f"`depot2 texts show {self.builders} --version 1`", out)
        self.assertNotIn(self.review, out)

    def test_none_prints_nothing_and_records_nothing(self):
        out = self.started([])
        self.assertEqual(out[-2], "файлы прогона: %s/tr-0001-1/" % self.art)  # noqa: UP031
        self.assertNotIn("правил", "\n".join(out))
        self.assertNotIn("rules", self.agents().get("ag-0001"))
        self.assertNotIn("rules", self.history("ag-0001"))
        self.assertNotIn("правила", self.team("agents", "show", "ag-0001")[1])

    def test_none_shown_only_the_warnings(self):
        out = self.started([self.builders], ref="tr-0001:2", dirs=[])
        self.assertEqual(
            out[-1],
            "⚠ правило %s не передано прогону: web.docs.dirs пуст: ни один файл не показывается" % self.builders,  # noqa: UP031
        )
        self.assertNotIn("правила, из базы", "\n".join(out))
        self.assertNotIn("rules", self.agents().get("ag-0001"))

    def test_in_english(self):
        with mock.patch.dict(os.environ, {"DEPOT2_LANG": "en"}):
            out = self.started([self.builders, os.path.join(self.docs, "gone.md")])
        self.assertEqual(
            out[-4:],
            [
                "the run's files: %s/tr-0001-1/" % self.art,  # noqa: UP031
                "brief, read from the database: `depot2 texts show tr-0001:1 --version 1` (version 1)",
                "rules, read from the database: `depot2 texts show %s --version 1` (version 1)" % self.builders,  # noqa: UP031
                "⚠ rule {0} not handed to the run: {0}: no such file".format(os.path.join(self.docs, "gone.md")),
            ],
        )
