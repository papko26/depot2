"""The briefs in the database (briefs.py): a brief enters it when the depot meets its file and enters again, as a new
version, when it meets it changed; the gates, the locomotive, the web view and the agents' hand-over read the text from
the database and never open the file; the data step `texts` of `migrate` imports the briefs the records name, once;
the search finds a car by the words of its brief.
"""

import os
from unittest import mock

from helpers import BRIEF_TEXT
from test_agents_queue import RUN, QueueBase
from test_board import GateBase

from depot2 import briefs, gates, migrate
from depot2.stack import Stack
from depot2.storage.search import search
from depot2.storage.texts import Texts
from depot2.tracks import Tracks

SECTIONS = "# бриф\n\n## Сверка с кодом\n\n## Проверка по принципам\n"


def before_the_step():
    """The records name their briefs' paths, the database holds no text of them: the depot as it was before the step."""
    return mock.patch.object(briefs, "meet", return_value=None)


def rewrite(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class BriefTest(GateBase):
    def texts(self):
        return Texts(self.t.state.repository, self.t.cfg)

    def test_the_option_imports_the_file_and_names_the_version(self):
        rc, out, err = self.team("stack", "add", "--title", "Эскиз", "--brief", self.brief)
        self.assertEqual(rc, 0, err)
        self.assertIn(f"бриф {self.brief}: версия 1", out)
        head = self.texts().head(self.brief)
        self.assertEqual((head["kind"], head["version"], head["source"]), ("brief", 1, self.brief))
        self.assertEqual(self.texts().read(self.brief), BRIEF_TEXT)
        # the same command with the same path, the file as it is: no new version
        out = self.team("stack", "set", "st-0001", "--brief", self.brief)[1]
        self.assertIn(f"бриф {self.brief}: версия 1, без изменений", out)
        # edited: a new version, named
        rewrite(self.brief, BRIEF_TEXT + "\n## Ещё\n")
        out = self.team("stack", "set", "st-0001", "--brief", self.brief)[1]
        self.assertIn(f"бриф {self.brief}: версия 2", out)
        self.assertEqual([v["version"] for v in self.texts().versions(self.brief)], [1, 2])
        Tracks(self.t.state, self.t.cfg).add("Работа")
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон")  # a car without a brief yet
        rc, out, err = self.team("tracks", "car", "set", "tr-0001:0", "--brief", self.brief)
        self.assertEqual(rc, 0, err)
        self.assertIn(f"бриф {self.brief}: версия 2, без изменений", out)

    def test_the_gates_read_the_database_and_never_the_file(self):
        bare = os.path.join(self.t.dir, "bare.md")
        rewrite(bare, "# бриф\n\nбез разделов\n")
        s = Stack(self.t.state, self.t.cfg)
        s.add("голый", brief=bare)
        s.add("полный", brief=self.brief)
        s = Stack(self.t.state, self.t.cfg)
        self.assertEqual(gates.dor_unmet(s, None, obj=s.get("st-0002")), [])
        self.assertIn("в брифе нет разделов трёх проверок", " ".join(gates.dor_unmet(s, None, obj=s.get("st-0001"))))
        # the files go: the gates still pass, from the text they hold
        os.unlink(self.brief)
        os.unlink(bare)
        self.assertEqual(gates.dor_unmet(s, None, obj=s.get("st-0002")), [])
        self.assertIn("в брифе нет разделов трёх проверок", " ".join(gates.dor_unmet(s, None, obj=s.get("st-0001"))))

    def test_an_edit_is_seen_after_the_command_meets_it(self):
        s = Stack(self.t.state, self.t.cfg)
        half = os.path.join(self.t.dir, "half.md")
        rewrite(half, "# бриф\n\n## Сверка с кодом\n")
        s.add("половина", brief=half)
        s = Stack(self.t.state, self.t.cfg)
        self.assertIn("«Проверка по принципам»", " ".join(gates.dor_unmet(s, None, obj=s.get("st-0001"))))
        rewrite(half, SECTIONS)
        s = Stack(self.t.state, self.t.cfg)  # the file changed, the depot has not met it: the gate says what it holds
        self.assertIn("«Проверка по принципам»", " ".join(gates.dor_unmet(s, None, obj=s.get("st-0001"))))
        rc, out, err = self.team("texts", "sync")
        self.assertEqual(rc, 0, err)
        self.assertIn(half, out)
        s = Stack(self.t.state, self.t.cfg)
        self.assertEqual(gates.dor_unmet(s, None, obj=s.get("st-0001")), [])

    def test_a_brief_not_imported_is_said_not_passed(self):
        with before_the_step():
            o = Stack(self.t.state, self.t.cfg).add("эскиз", brief=self.brief)
        s = Stack(self.t.state, self.t.cfg)
        self.assertEqual(
            gates.dor_unmet(s, None, obj=s.get(o["id"])),
            [f"бриф не импортирован: depot2 texts put {self.brief} --kind brief"],
        )

    def test_the_docs_line_of_the_sketch_comes_from_the_text(self):
        docs = os.path.join(self.t.dir, "docs.md")
        rewrite(docs, "# бриф\n\nДокументация: нужна\n")
        Stack(self.t.state, self.t.cfg).add("с доками", brief=docs)
        self.assertTrue(gates.brief_docs(self.t.state, docs))
        os.unlink(docs)
        self.assertTrue(gates.brief_docs(self.t.state, docs))
        self.assertIsNone(gates.brief_docs(self.t.state, os.path.join(self.t.dir, "never.md")))

    def test_a_file_that_is_no_text_is_refused(self):
        binary = os.path.join(self.t.dir, "pic.md")
        with open(binary, "wb") as f:
            f.write(b"\x89PNG\0\0")
        rc, _, err = self.team("stack", "add", "--title", "Картинка", "--brief", binary)
        self.assertEqual(rc, 1)
        self.assertIn("остаётся файлом", err)
        self.assertEqual(Stack(self.t.state, self.t.cfg).objects(), [])  # nothing written

    def test_the_search_finds_the_car_by_the_words_of_its_brief(self):
        text = "# бриф\n\n## Сверка с кодом\n\nуникальноеслово лежит здесь\n"
        path = os.path.join(self.t.dir, "find.md")
        rewrite(path, text)
        self.team("stack", "add", "--title", "Находка", "--brief", path)
        self.team("stack", "add", "--title", "Двойник", "--brief", path)
        with self.t.state.repository.snapshot():
            hits = search(self.t.state.repository, "уникальноеслово", cfg=self.t.cfg)["results"]
        self.assertEqual([h["type"] for h in hits], ["brief"])
        self.assertEqual((hits[0]["ref"], hits[0]["refs"], hits[0]["key"]), ("st-0001", ["st-0001", "st-0002"], path))
        self.assertIn("[уникальноеслово]", hits[0]["excerpt"])
        # `texts show` takes the car's or the object's ref as well as the path
        self.assertEqual(self.team("texts", "show", "st-0002")[1], text)


class MigrateTextsTest(GateBase):
    def test_the_data_step_imports_each_path_once(self):
        a, b = self.brief, os.path.join(self.t.dir, "b.md")
        rewrite(b, SECTIONS + "\nвторой\n")
        s = Stack(self.t.state, self.t.cfg)
        gone = os.path.join(self.t.dir, "gone.md")
        with before_the_step():  # a depot from before the step: the records name the paths, the database no text
            s.add("один", brief=a)
            s.add("два", brief=b)
            s.add("три", brief=a)
            s.add("нет файла", brief=gone)
        self.assertEqual(
            briefs.unimported(self.t.state), sorted([a, b])
        )  # the path whose file is gone waits for nothing
        self.assertTrue(migrate.pending(self.t.state))
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("к импорту 2", out)
        self.assertTrue(migrate.pending(self.t.state))  # a dry run writes nothing
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("импортировано 2", out)
        self.assertFalse(migrate.pending(self.t.state))
        self.assertEqual([h["key"] for h in Texts(self.t.state.repository).listing("brief")], sorted([a, b]))
        rc, out, err = self.team("migrate")  # once: the second run has nothing to do
        self.assertEqual(rc, 0, err)
        self.assertNotIn("импортировано", out)
        self.assertEqual({h["version"] for h in Texts(self.t.state.repository).listing("brief")}, {1})

    def test_the_first_writing_command_does_it_before_itself(self):
        with before_the_step():
            Stack(self.t.state, self.t.cfg).add("один", brief=self.brief)
        rc, out, err = self.team("stack", "set", "st-0001", "--note", "запись")
        self.assertEqual(rc, 0, err)
        self.assertIn("импортировано 1", err + out)
        self.assertEqual(Texts(self.t.state.repository).head(self.brief)["version"], 1)


class HandOverTest(QueueBase):
    def test_the_start_names_the_brief_and_its_version_and_the_next_one_a_changed_file(self):
        rc, out, err = self.team("agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        self.assertEqual(rc, 0, err)
        self.assertIn(f"бриф, из базы: `depot2 texts show {self.brief}` (версия 1)", out)
        rewrite(self.brief, BRIEF_TEXT + "\n## Новое\n")
        aid = "ag-0001"
        self.clock.m = 5
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)
        out = self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.assertIn(f"бриф {self.brief}: версия 2", out)  # met again at the hand-over: a new version
        self.assertIn(f"прочитай командой `depot2 texts show {self.brief}` (версия 2)", out)
        shown = self.ok("texts", "show", self.brief)
        self.assertIn("## Новое", shown)

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, err)
        return out + err
