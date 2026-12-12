"""The briefs in the database (briefs.py): a brief enters it when the depot meets its file and enters again, as a new
version, when it meets it changed; the gates, the locomotive, the web view and the agents' hand-over read the text from
the database and never open the file; the data step `texts` of `migrate` imports the briefs the records name, once;
the search finds a car by the words of its brief.
"""

import contextlib
import json
import os
import sqlite3
from unittest import mock

from helpers import BRIEF_TEXT
from test_agents_queue import RUN, QueueBase
from test_board import GateBase

from depot2 import briefs, gates, migrate, textsrc
from depot2.i18n import t
from depot2.stack import Stack
from depot2.storage.search import search
from depot2.storage.texts import STEP_TEXTS, Texts
from depot2.tracks import Tracks

SECTIONS = "# бриф\n\n## Сверка с кодом\n\n## Проверка по принципам\n"


@contextlib.contextmanager
def before_the_step(state):
    """The records name their briefs' paths, the database holds no text of them and the step has not run: the depot
    as it was before the step.
    """
    with mock.patch.object(briefs, "meet", return_value=None):
        yield
    with state.repository.connection(write=True) as db:
        db.execute("DELETE FROM metadata WHERE key=?", (STEP_TEXTS,))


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

    def test_a_closed_cars_brief_whose_file_is_gone_is_a_warning_a_live_cars_is_refused(self):
        """`texts sync`: a brief file gone, its text never taken — refused (exit 1) while a live car or a stack object
        names it; only closed cars (merged, dropped) naming it: one warning line naming them, and exit 0.
        """
        gone = os.path.join(self.t.dir, "gone.md")
        Tracks(self.t.state, self.t.cfg).add("Работа")
        for title in ("первый", "второй"):
            self.assertEqual(self.team("tracks", "car", "add", "tr-0001", "--title", title, "--brief", gone)[0], 0)
        rc, _, err = self.team("texts", "sync")
        self.assertEqual(rc, 1)  # live cars: as before
        self.assertIn(f"{gone}: не взят: {gone}: нет такого файла", err)
        self.assertEqual(self.team("tracks", "car", "set", "tr-0001:0", "--status", "merged")[0], 0)
        self.assertEqual(self.team("texts", "sync")[0], 1)  # tr-0001:1 is live yet
        self.assertEqual(self.team("tracks", "car", "set", "tr-0001:1", "--status", "dropped")[0], 0)
        rc, out, err = self.team("texts", "sync")
        self.assertEqual(rc, 0, err)
        self.assertEqual(
            err.strip(),
            f"⚠ {gone}: файла нет, и текста его в базе нет; его называют только закрытые вагоны (tr-0001:0, "
            "tr-0001:1): не взят, делать ничего не нужно",
        )
        self.assertIn("не взято 0", out)
        self.assertEqual(self.team("stack", "add", "--title", "объект", "--brief", gone)[0], 0)
        self.assertEqual(self.team("texts", "sync")[0], 1)  # a stack object names it: live

    def test_a_brief_not_imported_is_said_not_passed(self):
        with before_the_step(self.t.state):
            o = Stack(self.t.state, self.t.cfg).add("эскиз", brief=self.brief)
        s = Stack(self.t.state, self.t.cfg)
        self.assertEqual(
            gates.dor_unmet(s, None, obj=s.get(o["id"])),
            [f"{self.brief}: ещё не в базе; её приносит `depot2 texts sync`"],  # the words of every path (textsrc)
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
    def test_a_depot_of_storage_schema_3_with_no_briefs_is_marked_by_migrate(self):
        """The step marks the depot even with nothing to import: then a brief on a file not yet written does not stop
        `stack` and `board` (exit 1, web 503) as an unmarked depot would.
        """
        with contextlib.closing(sqlite3.connect(self.t.state.database_path)) as db, db:
            db.executescript(
                "DROP TABLE search_fts; DROP VIEW search_rows; DROP TABLE text_chunks; DROP TABLE text_versions; "
                "DROP TABLE texts; CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='entities', "
                "content_rowid='id', tokenize='unicode61'); INSERT INTO search_fts(search_fts) VALUES('rebuild'); "
                "DELETE FROM metadata WHERE key='data_step.texts'; PRAGMA user_version=3;"
            )
        self.assertTrue(migrate.pending(self.t.state))
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertFalse(migrate.pending(self.t.state))
        later = os.path.join(self.t.dir, "unwritten.md")
        self.team("stack", "add", "--title", "Файла ещё нет", "--brief", later)
        self.assertFalse(migrate.pending(self.t.state))
        self.assertEqual(self.team("stack")[0], 0)
        self.assertEqual(self.team("board")[0], 0)

    def test_the_data_step_imports_each_path_once(self):
        a, b = self.brief, os.path.join(self.t.dir, "b.md")
        rewrite(b, SECTIONS + "\nвторой\n")
        s = Stack(self.t.state, self.t.cfg)
        gone = os.path.join(self.t.dir, "gone.md")
        with before_the_step(
            self.t.state
        ):  # a depot from before the step: the records name the paths, the database no text
            s.add("один", brief=a)
            s.add("два", brief=b)
            s.add("три", brief=a)
            s.add("нет файла", brief=gone)
        named = [(a, "brief", None), (b, "brief", None), (gone, "brief", None)]
        self.assertEqual(sorted(textsrc.named(self.t.state)), sorted(named))  # the records' paths: the one answer
        self.assertTrue(migrate.pending(self.t.state))
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("к импорту 2", out)  # what `texts sync` would bring; the gone one is said
        self.assertIn(f"{gone}: нет такого файла", out)
        self.assertTrue(migrate.pending(self.t.state))  # a dry run writes nothing
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("импортировано 2", out)
        self.assertIn(f"{gone}: нет такого файла", out)  # said, not waited for: the step ran
        self.assertFalse(migrate.pending(self.t.state))
        self.assertEqual([h["key"] for h in Texts(self.t.state.repository).listing("brief")], sorted([a, b]))
        rc, out, err = self.team("migrate")  # once: the second run has nothing to do
        self.assertEqual(rc, 0, err)
        self.assertNotIn("импортировано", out)
        self.assertEqual({h["version"] for h in Texts(self.t.state.repository).listing("brief")}, {1})

    def test_the_first_writing_command_does_it_before_itself(self):
        with before_the_step(self.t.state):
            Stack(self.t.state, self.t.cfg).add("один", brief=self.brief)
        rc, out, err = self.team("stack", "set", "st-0001", "--note", "запись")
        self.assertEqual(rc, 0, err)
        self.assertIn("импортировано 1", err + out)
        self.assertEqual(Texts(self.t.state.repository).head(self.brief)["version"], 1)

    def test_a_refused_file_does_not_keep_the_depot_waiting(self):
        bad = os.path.join(self.t.dir, "bad.md")
        with open(bad, "wb") as f:
            f.write(b"\xff\xfe\0 not a text")
        with before_the_step(self.t.state):
            Stack(self.t.state, self.t.cfg).add("не текст", brief=bad)
        self.assertTrue(migrate.pending(self.t.state))
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("не импортирован", out)
        self.assertFalse(migrate.pending(self.t.state))  # the mark, not the disk
        self.assertEqual(self.team("stack")[0], 0)

    def test_a_file_written_after_its_record_does_not_stop_the_reading_commands(self):
        later = os.path.join(self.t.dir, "later.md")
        self.team("stack", "add", "--title", "Раньше файла", "--brief", later)  # no file yet: nothing imported
        self.assertFalse(migrate.pending(self.t.state))  # a depot born at this schema has the mark
        rewrite(later, SECTIONS)
        self.assertFalse(migrate.pending(self.t.state))
        self.assertEqual(self.team("stack")[0], 0)
        self.assertEqual(self.team("board")[0], 0)
        self.assertIn(
            "texts sync",
            " ".join(gates.dor_unmet(Stack(self.t.state, self.t.cfg), None, obj={"id": "x", "brief": later})),
        )

    def test_texts_max_bytes_from_the_config_rules_every_import(self):
        big = os.path.join(self.t.dir, "big.md")
        rewrite(big, "# бриф\n" + "строка\n" * 100)
        with before_the_step(self.t.state):
            Stack(self.t.state, self.t.cfg).add("большой", brief=big)
        rc, out, err = self.team("--set", "texts.max_bytes=100", "migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("не импортирован", out)
        self.assertIsNone(Texts(self.t.state.repository).head(big))


class RefTest(GateBase):
    def test_a_ref_leads_to_the_brief_and_to_nothing_else(self):
        Tracks(self.t.state, self.t.cfg).add("Работа")
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief)
        notes = os.path.join(self.t.dir, "notes.md")
        rewrite(notes, "# заметки вагона\n")
        self.team("texts", "put", notes, "--owner", "tr-0001:0")  # a text whose owner is the car
        rc, out, err = self.team("texts", "show", "tr-0001:0", "--version", "1")
        self.assertEqual((rc, out), (0, BRIEF_TEXT), err)
        self.assertIn("заметки", self.team("texts", "show", notes)[1])
        # a car without a brief: the owner's text is not what the ref leads to
        self.team("tracks", "car", "add", "tr-0001", "--title", "без брифа")
        self.team("texts", "put", notes, "--owner", "tr-0001:1")
        rc, _, err = self.team("texts", "show", "tr-0001:1")
        self.assertEqual(rc, 1)
        self.assertIn("нет текста", err)

    def test_the_brief_of_a_car_is_its_own_else_its_objects(self):
        Tracks(self.t.state, self.t.cfg).add("Работа")
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон")
        self.team("stack", "add", "--title", "объект", "--brief", self.brief)
        self.team("tracks", "car", "set", "tr-0001:0", "--st", "st-0001")
        self.assertEqual(briefs.of_ref(self.t.state, "tr-0001:0"), (True, self.brief))
        self.assertEqual(briefs.of_ref(self.t.state, "st-0001"), (True, self.brief))
        self.assertEqual(briefs.of_ref(self.t.state, "tr-0001:9"), (False, None))
        self.assertEqual(self.team("texts", "show", "tr-0001:0")[1], BRIEF_TEXT)


class OneHandOverTest(QueueBase):
    """Every way a run is given a car names the brief and the rules, each met again and pinned to its version."""

    def setUp(self):
        super().setUp()
        self.docs = os.path.join(self.t.dir, "docs")
        os.makedirs(self.docs)
        self.rule = os.path.join(self.docs, "builders.md")
        rewrite(self.rule, "# правила\n")

    def team(self, *argv):
        sets = ["--set", "rules.files=" + json.dumps([self.rule]), "--set", "web.docs.dirs=" + json.dumps([self.docs])]
        return super().team(*sets, *argv)

    def both(self, out, ref, bv, rv):
        self.assertIn(f"depot2 texts show {ref} --version {bv}", out)
        self.assertIn(f"depot2 texts show {self.rule} --version {rv}", out)

    def message(self, out):
        return (
            out.split("(SendMessage):\n", 1)[1]
            if "(SendMessage)" in out
            else out.split("затем depot2 agents attach", 1)[-1]
        )

    def test_start_next_tail_resume_role_and_hand(self):
        out = self.ok("agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.5")
        self.both(out, "tr-0001:1", 1, 1)
        aid = "ag-0001"
        self.ok("agents", "carry", aid, "tr-0001:2")
        self.turns([(0, 30), (1, 0)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        rewrite(self.rule, "# правила\n\nновое\n")  # a rule changed: the next hand-over names version 2
        self.clock.m = 5
        out = self.ok("agents", "next", aid, "--usage", "0.5")  # the next car
        self.both(self.message(out), "tr-0001:2", 1, 2)
        self.both(out, "tr-0001:2", 1, 2)  # and the lines before the message say the same
        rewrite(self.brief, BRIEF_TEXT + "\n## Новое\n")
        self.turns([(6, 0), (7, 0)], finished=False)
        self.clock.m = 8
        out = self.ok("agents", "next", aid, "--usage", "0.5")  # the locomotive's tail
        self.assertIn("в руках tr-0001:1 (сборка)", out)
        self.both(self.message(out), "tr-0001:1", 2, 2)
        self.turns([(9, 0)], finished=False)
        self.clock.m = 10
        self.ok("agents", "pause", aid, "--why", "окно")
        self.turns([(11, 0)], finished=True)
        self.ok("agents", "settle")
        self.clock.m = 12
        out = self.ok("agents", "resume", aid, "--usage", "0.5")
        self.both(self.message(out), "tr-0001:1", 2, 2)
        out = self.ok("agents", "hand", aid, "--usage", "0.5", "--why", "потолок")
        self.both(out, "tr-0001:1", 2, 2)
        self.assertIn("Правила: прочитай каждое командой", out)

    def test_role(self):
        aid = "ag-0001"
        self.ok("agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        out = self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.both(self.message(out), "tr-0001:1", 1, 1)

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, err)
        return out + err


class RefusedTest(QueueBase):
    def test_an_unreadable_or_no_longer_text_file_does_not_stop_the_start(self):
        self.ok("agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        aid = "ag-0001"
        with open(self.brief, "wb") as f:
            f.write(b"\xff\0 binary now")
        self.clock.m = 5
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)
        out = self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.assertIn("версия 1", out)  # the last version stays
        self.assertIn(t("texts.last_version", why=t("texts.not_utf8", where=self.brief)), out)  # the line says so
        rewrite(self.brief, BRIEF_TEXT)
        os.chmod(self.brief, 0)
        if os.access(self.brief, os.R_OK):
            self.skipTest("the file is readable whatever its mode (root)")
        version, refused = briefs.version_of(self.t.state, self.t.cfg, self.brief, "test")  # no PermissionError out
        self.assertEqual(version, 1)
        self.assertIn("Permission", refused)
        self.assertTrue(refused.endswith(t("texts.last_version", why="")))  # the one phrase of the last version
        self.assertNotIn("не текст", refused)  # unreadable: never called no text

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, err)
        return out + err


class MarkTest(GateBase):
    def test_the_mark_of_a_born_depot_is_in_the_depots_time_format(self):
        with self.t.state.repository.connection() as db:
            at = db.execute("SELECT value FROM metadata WHERE key=?", (STEP_TEXTS,)).fetchone()[0]
        self.assertRegex(at, r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")


class AtomicTest(GateBase):
    def test_a_car_add_that_fails_leaves_no_text(self):
        Tracks(self.t.state, self.t.cfg).add("Работа")
        rc, _, err = self.team(
            "tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief, "--after", "9"
        )
        self.assertEqual(rc, 1, err)
        self.assertIsNone(Texts(self.t.state.repository).head(self.brief))
        self.assertEqual(self.team("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief)[0], 0)
        self.assertEqual(Texts(self.t.state.repository).head(self.brief)["version"], 1)

    def test_a_car_add_whose_save_fails_after_the_import_leaves_no_text(self):
        Tracks(self.t.state, self.t.cfg).add("Работа")
        with (
            mock.patch.object(Tracks, "_save", side_effect=RuntimeError("the save fails")),
            self.assertRaises(RuntimeError),
        ):
            self.team("tracks", "car", "add", "tr-0001", "--title", "вагон", "--brief", self.brief)
        self.assertIsNone(Texts(self.t.state.repository).head(self.brief))  # the import rolled back with the command

    def test_a_car_set_that_fails_after_the_brief_leaves_no_text(self):
        Tracks(self.t.state, self.t.cfg).add("Работа")
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон")
        rc, _, err = self.team("tracks", "car", "set", "tr-0001:0", "--brief", self.brief, "--st", "st-9999")
        self.assertEqual(rc, 1, err)
        self.assertIsNone(Texts(self.t.state.repository).head(self.brief))


class HandOverTest(QueueBase):
    def test_the_start_names_the_brief_and_its_version_and_the_next_one_a_changed_file(self):
        rc, out, err = self.team("agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        self.assertEqual(rc, 0, err)
        self.assertIn("бриф, из базы: `depot2 texts show tr-0001:1 --version 1` (версия 1)", out)
        rewrite(self.brief, BRIEF_TEXT + "\n## Новое\n")
        aid = "ag-0001"
        self.clock.m = 5
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)
        out = self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.assertIn(f"бриф {self.brief}: версия 2", out)  # met again at the hand-over: a new version
        self.assertIn("прочитай командой `depot2 texts show tr-0001:1 --version 2` (версия 2)", out)
        shown = self.ok("texts", "show", self.brief)
        self.assertIn("## Новое", shown)

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, err)
        return out + err
