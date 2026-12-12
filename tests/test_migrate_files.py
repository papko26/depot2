"""A depot from before SQLite (its state in JSON and JSONL files) moves into its database once: `migrate`, or the first
command that writes. The files leave the tree only after every one of them is read back from the new database the
same; a reading never moves them, and no command makes an empty database beside them.
"""

import contextlib
import glob
import json
import os
import shutil
import sqlite3
import tempfile
from unittest import mock

from helpers import TempState, depot_commit, to_files
from test_extras import Base
from test_queues import at_schema, entry, old_queue

from depot2 import config, i18n, migrate
from depot2.i18n import t
from depot2.stack import Stack
from depot2.storage.sqlite import SCHEMA_VERSION as STORAGE
from depot2.storage.texts import NotText, file_text
from depot2.store import State
from depot2.tracks import SCHEMA, Tracks


def values_of(files):
    """The JSON documents and histories among legacy()'s files (the texts apart: an export's, and the tree's)."""
    return dict(migrate._items(files))


class FilesBase(Base):
    def setUp(self):
        super().setUp()
        st = self.t.state
        Tracks(st, self.t.cfg).add("одна тема")
        Stack(st, self.t.cfg).add("объект стека")
        at_schema(st, SCHEMA)
        to_files(st)
        self.files = migrate.legacy(st)
        self.values = values_of(self.files)

    def team(self, *argv):
        return super().team("--set", "deep_repo.clone=", "--set", "executor_bin=/nonexistent", *argv)

    def db_values(self, keys):
        st = State(self.t.dir)
        return {
            k: st.repository.records(k) if k.endswith(".jsonl") else st.repository.read(k)
            for k in keys
        }  # fmt: skip


class MoveTest(FilesBase):
    def test_a_depot_of_files_moves_into_the_database_once(self):
        st = self.t.state
        self.assertIn("tracks.json", self.files)
        self.assertIn("ledger.jsonl", self.files)
        self.assertTrue(migrate.pending(st))
        depot_commit(st, "files")
        # a reading waits and makes nothing; a dry run says what would move and writes nothing
        self.assertEqual(self.team("tracks")[0], 1)
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn("depot.sqlite3", out)
        self.assertFalse(os.path.exists(st.database_path))
        self.assertEqual(values_of(migrate.legacy(st)), self.values)
        # the move: every document and history read back the same, the files out of the tree, one commit
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("depot.sqlite3", out)
        self.assertEqual(migrate.legacy(st), {})
        self.assertFalse(migrate.pending(st))
        self.assertEqual(self.db_values(self.values), self.values)
        tracked = st.git("ls-files").stdout.split()
        self.assertFalse(set(self.files) & set(tracked))
        self.assertNotIn("depot.sqlite3", tracked)
        self.assertEqual(st.git("status", "--porcelain").stdout, "")
        self.assertEqual(glob.glob(os.path.join(self.t.dir, ".sqlite-import-*")), [])
        self.assertIn("нечего переносить", self.team("migrate")[1])
        # the way back: the database's export reads as the files did
        out_dir = os.path.join(tempfile.mkdtemp(prefix="team-export-"), "x")
        self.addCleanup(lambda: __import__("shutil").rmtree(os.path.dirname(out_dir), ignore_errors=True))
        rc, out, err = self.team("db", "export", out_dir)
        self.assertEqual(rc, 0, err)
        back = values_of({k: os.path.join(out_dir, *k.split("/")) for k in self.values})
        self.assertEqual(back, self.values)
        self.assertNotEqual(self.team("db", "export", out_dir)[0], 0)  # never into a folder that is there

    def test_no_empty_database_is_made_beside_the_files_and_a_write_moves_them_first(self):
        st = self.t.state
        with self.assertRaises(ValueError):
            State(self.t.dir).repository.initialize()
        self.assertFalse(os.path.exists(st.database_path))
        rc, _out, err = self.team("tracks", "add", "--title", "вторая тема")
        self.assertEqual(rc, 0, err)
        self.assertIn("depot.sqlite3", err)  # migrated first, then written
        self.assertEqual(migrate.files_to_move(st), {})  # the database holds them: nothing waits
        self.assertEqual(values_of(migrate.legacy(st)), self.values)  # no git: every file stays as it was, named
        for p in self.files.values():
            self.assertIn(t("migrate.stays", where=p, why=t("migrate.stays_no_git")), err)
        self.assertNotIn(t("migrate.files_left", n=len(self.files)).rsplit(":", 1)[0], err)
        titles = [t["title"] for t in State(self.t.dir).repository.read("tracks")["tracks"]]
        self.assertEqual(titles, ["одна тема", "вторая тема"])

    def test_with_migrate_auto_off_a_write_refuses_and_only_migrate_moves(self):
        st = self.t.state
        rc, _out, err = self.team("--set", "migrate.auto=false", "tracks", "add", "--title", "вторая тема")
        self.assertEqual(rc, 1)
        self.assertIn("migrate.auto", err)
        self.assertEqual(migrate.legacy(st), self.files)  # nothing moved, nothing written
        self.assertFalse(os.path.exists(st.database_path))
        self.assertEqual(values_of(self.files), self.values)
        rc, _out, err = self.team("--set", "migrate.auto=false", "stack", "--md")
        self.assertEqual(rc, 1)  # a reading waits, as without the switch
        rc, _out, err = self.team("--set", "migrate.auto=false", "migrate")
        self.assertEqual(rc, 0, err)
        self.assertEqual(migrate.files_to_move(st), {})
        rc, _out, err = self.team("--set", "migrate.auto=false", "tracks", "add", "--title", "вторая тема")
        self.assertEqual(rc, 0, err)
        titles = [t["title"] for t in State(self.t.dir).repository.read("tracks")["tracks"]]
        self.assertEqual(titles, ["одна тема", "вторая тема"])

    def test_a_file_of_before_beside_the_database_is_a_copy_never_read_taken_or_removed(self):
        """Once the database holds the state, a file of before beside it is a copy (one the move left in a depot with
        no git, a person's): nothing waits for it and no command reads it; migrate says nothing of one the same, names
        one that differs in one line, and never removes either.
        """
        st = self.t.state
        self.assertEqual(self.team("migrate")[0], 0)
        p = st.path("tracks.json")
        self.assertTrue(os.path.exists(p))  # no git: it stayed
        line = t("migrate.copy_differs", where=p, cmd=i18n.command("db export DIR"))
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertNotIn(line, out)  # the same: nothing to say
        other = dict(self.values["tracks.json"], next=99)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(other, f)
        self.assertFalse(migrate.pending(State(self.t.dir)))  # a copy: nothing waits for it
        rc, _out, err = self.team("tracks", "add", "--title", "вторая тема")  # the database's tracks, never the file
        self.assertEqual(rc, 0, err)
        self.assertNotIn("tracks.json", err)
        for args in (("migrate", "--dry-run"), ("migrate",)):
            rc, out, err = self.team(*args)
            self.assertEqual(rc, 0, err)
            self.assertIn(line, out)
        with open(p, encoding="utf-8") as f:
            self.assertEqual(json.load(f), other)  # never changed, never removed
        titles = [t["title"] for t in State(self.t.dir).repository.read("tracks")["tracks"]]
        self.assertEqual(titles, ["одна тема", "вторая тема"])

    def test_a_check_that_fails_moves_nothing(self):
        st = self.t.state
        with mock.patch("depot2.storage.rows.equivalent", return_value=False):
            rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 1)
        self.assertIn("ничего не перенесено", err)
        self.assertFalse(os.path.exists(st.database_path))
        self.assertEqual(glob.glob(os.path.join(self.t.dir, ".sqlite-import-*")), [])
        self.assertEqual(values_of(migrate.legacy(st)), self.values)


class OlderDatabaseTest(Base):
    def test_an_older_database_goes_through_its_export_and_is_kept_beside(self):
        t = TempState(git=True)
        self.addCleanup(t.close)
        old_queue(t.state, "todo", [entry("td-0001", "open", text="хвост", kind="bug")])
        at_schema(t.state, 5)
        _lines, n = migrate.run(t.state, t.cfg)
        self.assertEqual(n, 1)
        self.assertTrue(os.path.exists(t.state.database_path + "-schema-5"))
        self.assertFalse(migrate.pending(t.state))
        self.assertEqual(migrate.version_of(State(t.dir)), (SCHEMA, "trains.json"))
        self.assertTrue(t.state.path_exists(t.state.path("todo-v5.json")))  # the archive: a text of the database
        self.assertFalse(os.path.exists(t.state.path("todo-v5.json")))
        self.assertNotIn("todo-v5.json", t.state.git("ls-files").stdout.split())
        self.assertEqual(Tracks(State(t.dir), t.cfg).car("tr-0001:1")[1]["title"], "хвост")


class OlderStorageTest(Base):
    def team(self, *argv):
        return super().team("--set", "deep_repo.clone=", "--set", "executor_bin=/nonexistent", *argv)

    @staticmethod
    def both(st):
        """(each resource from its rows, each as a reading gets it)."""
        repo = st.repository
        with repo.connection() as db:
            modes = dict(db.execute("SELECT name,mode FROM resources").fetchall())
        rows = {k: repo.rows(k) for k in modes}
        return rows, {k: repo.records(k) if m == "events" else repo.read(k) for k, m in modes.items()}

    def test_a_database_of_storage_schema_2_is_read_never_written_and_moves_through_its_export(self):
        """Storage schema 2 (before the JSON snapshots beside the rows): a reading waits for migrate and nothing writes
        into it; migrate takes it the way of an older database (its export, a new database read back both ways) and
        keeps it beside.
        """
        st = self.t.state
        Tracks(st, self.t.cfg).add("одна тема")
        Stack(st, self.t.cfg).add("объект стека")
        at_schema(st, SCHEMA)
        before, _ = self.both(st)
        with contextlib.closing(sqlite3.connect(st.database_path)) as db, db:
            db.execute("DROP TABLE snapshots")
            db.execute("PRAGMA user_version=2")
        st = State(self.t.dir)
        self.assertTrue(migrate.pending(st))
        self.assertEqual(self.both(st), (before, before))  # read from its rows
        self.assertEqual(self.team("tracks")[0], 1)  # a reading waits
        with self.assertRaisesRegex(ValueError, "migrate"):
            st.repository.write("tracks", {"tracks": []})
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn(f"2 → {STORAGE}", out)
        self.assertTrue(os.path.exists(st.database_path + f"-schema-{SCHEMA}-storage-2"))
        st = State(self.t.dir)
        self.assertFalse(migrate.pending(st))
        self.assertEqual(st.repository.stored_schema(), STORAGE)
        self.assertEqual(self.both(st), (before, before))
        self.assertEqual(st.repository.check(), "ok")


RID = "2026-12-01-ballot"
REFL = "reflections/2026-12-02T100000-reflect"
SHA = "a" * 64
TEXT_RES = f"merge-resolutions/{'1' * 40}-{'2' * 40}"
PICTURE_RES = f"merge-resolutions/{'3' * 40}-{'4' * 40}"
V1, V2 = "Я Краски.\n", "Я Краски, вторая.\n"
OLD_TREE = {  # the texts of the depot's tree as an earlier depot2 left them: files (CRLF, a BOM, Cyrillic kept)
    f"rounds/{RID}/bundle.md": "# Бюллетень\r\n\r\nтело\r\n".encode(),
    f"rounds/{RID}/report.md": "﻿# Отчёт\n\nвсё\n".encode(),
    f"rounds/{RID}/prompts/system-{SHA}.md": b"system\n",
    f"rounds/{RID}/prompts/painter-r1.user.md": "вопрос\n".encode(),
    f"{REFL}/painter.user.md": b"facts\n",
    "characters/painter/history/v0001.md": V1.encode(),
    "characters/painter/history/v0001.en.md": b"Kraski.\n",
    "characters/painter/history/v0002.md": V2.encode(),
    "characters/painter/history/v0003.md": V2.encode(),  # a portrait the same as the one before
    "characters/painter/portrait.md": V2.encode(),
    TEXT_RES: "﻿a\r\nб\r\n".encode(),
    "exports/2026-11-02T221632.md": "# экспорт\n".encode(),
    "seed/2026-11-02.json": b'{"opening": {}}\n',
    "todo-v5.json": json.dumps({"entries": [{"id": "td-0001", "status": "done", "title": "старое"}]}).encode(),
    "todo-history-v5.jsonl": b'{"event": "add"}\n',
}
STAYING = {  # what stays a file: the raw streams, a resolution that is no text
    f"rounds/{RID}/raw/painter-r1.jsonl": b'{"type": "x"}\n',
    f"{REFL}/raw/painter.jsonl": b"{}\n",
    PICTURE_RES: b"\x89PNG\r\n\x1a\n\x00\xff",
}


def before_the_tree(st):
    """The depot as a depot2 of before the step `tree` left it: its database without the step's mark."""
    from depot2.storage.texts import STEP_TREE

    with st.repository.connection(write=True) as db:
        db.execute("DELETE FROM metadata WHERE key=?", (STEP_TREE,))


def old_tree(st):
    """The tree's texts as files and the records that name them (a round, the portraits' index of before), in a depot
    whose step `tree` has not run.
    """
    import hashlib

    for key, data in {**OLD_TREE, **STAYING}.items():
        p = st.path(*key.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(data)
    with st.transaction():
        st.save(st.path("rounds", RID, "round.json"), {"id": RID, "kind": "ballot", "status": "done"})
        index = st.path("characters", "painter", "portraits.jsonl")
        for n, text in ((1, V1), (2, V2), (3, V2)):
            rec = {"version": n, "sha256": hashlib.sha256(text.encode()).hexdigest(), "path": f"history/v{n:04d}.md"}
            if n == 1:
                rec.update(
                    summary_en_path="history/v0001.en.md", summary_en_sha256=hashlib.sha256(b"Kraski.\n").hexdigest()
                )
            st.append_event(index, rec)
    before_the_tree(st)


def committed(st):
    """The depot's git with the tree as a depot2 of before left it: it committed every file it wrote (State.commit)."""
    depot_commit(st, "tree")


class TreeTextsTest(Base):
    """The texts born in the depot that its tree holds as files move into the database once, inside migrate: each read
    back and compared byte for byte before it leaves the tree; the raw streams and a resolution that is no text stay.
    """

    def team(self, *argv):
        return super().team("--set", "deep_repo.clone=", "--set", "executor_bin=/nonexistent", *argv)

    def moved(self, st):
        """What the move must give, whichever way the depot came (its database, or its files of before)."""
        from depot2 import queues
        from depot2.persona import Persona
        from depot2.round import round_ids

        st = State(self.t.dir)
        texts = st.texts
        self.assertFalse(migrate.pending(st))
        for key, data in OLD_TREE.items():
            self.assertFalse(os.path.exists(st.path(*key.split("/"))), key)
            if "/history/" not in key:
                self.assertEqual(texts.read(key).encode(), data, key)  # byte for byte
        for key, data in STAYING.items():
            with open(st.path(*key.split("/")), "rb") as f:
                self.assertEqual(f.read(), data, key)
        self.assertIsNone(texts.head(PICTURE_RES))
        heads = {h["key"]: h for h in texts.listing()}
        self.assertEqual((heads[f"rounds/{RID}/report.md"]["kind"], heads[f"rounds/{RID}/report.md"]["owner"]),
                         ("round", RID))  # fmt: skip
        self.assertEqual(heads[f"{REFL}/painter.user.md"]["kind"], "reflection")
        self.assertEqual((heads[TEXT_RES]["kind"], heads[TEXT_RES]["owner"]), ("resolution", TEXT_RES.split("/")[1]))
        for key in ("exports/2026-11-02T221632.md", "seed/2026-11-02.json", "todo-v5.json", "todo-history-v5.jsonl"):
            self.assertEqual(heads[key]["kind"], "archive", key)
        # the portrait's history: its text's versions, one per different body; the index of before reads as before
        self.assertEqual([texts.read("characters/painter/portrait.md", v) for v in (1, 2)], [V1, V2])
        self.assertEqual(len(texts.versions("characters/painter/portrait.md")), 2)
        self.assertEqual(texts.read("characters/painter/portrait.en.md"), "Kraski.\n")
        p = Persona(st, "painter")
        self.assertEqual((p.verify(), p.portrait(), p.summary_en()), (3, V2, None))
        self.assertEqual(queues.archived(st, "td-0001")["title"], "старое")
        self.assertIn(RID, round_ids(st))
        for gone in (f"rounds/{RID}/prompts", "characters", "exports", "seed"):  # emptied, taken away
            self.assertFalse(os.path.exists(st.path(gone)), gone)
        self.assertEqual(migrate.tree_files(st), {})
        self.assertEqual(migrate.steps_due(st), ())  # the step's mark, which pending reads
        self.assertIn("нечего переносить", self.team("migrate")[1])
        self.assertEqual(st.repository.check(), "ok")

    def test_a_depot_with_its_database_moves_its_tree_once(self):
        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        committed(st)
        files = migrate.tree_files(st)
        self.assertEqual(set(files), set(OLD_TREE))  # no raw stream, no picture
        self.assertEqual(migrate.legacy(st), {})  # no record of before: the mark alone says the depot waits
        rc, _out, err = self.team("tracks")
        self.assertEqual(rc, 1)  # a reading waits for migrate, which says why
        self.assertIn("тексты ещё файлами в дереве депо", err)
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertIn(f"файлов {len(OLD_TREE)}, текстов 12", out)
        self.assertEqual(migrate.tree_files(st), files)
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn(f"файлов {len(OLD_TREE)}, текстов 12", out)
        self.moved(st)
        tracked = st.git("ls-files").stdout.split()
        self.assertFalse(set(OLD_TREE) & set(tracked))  # their git keeps them, in its history
        self.assertLessEqual(set(STAYING), set(tracked))
        self.assertEqual(st.git("status", "--porcelain").stdout, "")

    def test_a_brief_named_by_its_full_path_in_the_tree_is_named_by_its_key(self):
        """A record of before named a text of the tree by its file's full path: the step names it by its key (key_of's),
        so the brief is the text the step brought.
        """
        from depot2 import briefs

        st = self.t.state
        tr = Tracks(st, self.t.cfg)
        tr.add("одна тема")
        tr.car_add("tr-0001", "отчёт как бриф")
        Stack(st, self.t.cfg).add("объект стека")
        key = f"rounds/{RID}/report.md"
        with st.repository.connection(write=True) as db:  # as a depot2 of before kept them
            for table in ("cars", "stack_objects"):
                db.execute(f"UPDATE {table} SET brief=?", (st.path(*key.split("/")),))
        at_schema(st, SCHEMA)
        old_tree(st)
        committed(st)
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        st = State(self.t.dir)
        with st.repository.connection() as db:
            for table in ("cars", "stack_objects"):
                self.assertEqual({r[0] for r in db.execute(f"SELECT brief FROM {table}")}, {key}, table)
        self.assertEqual(briefs.read(st, key).encode(), OLD_TREE[key])

    def test_a_brief_of_a_text_the_database_already_holds_is_named_by_its_key_too(self):
        """The record's brief is the full path of a place of the depot whose text the database already holds and the
        tree no longer has (a storage moved before the step's mark): the step asks the one rule (key_of) of every brief
        the records keep, not the files at hand, so the brief is that text, for the gates too.
        """
        from depot2 import briefs, gates

        st = self.t.state
        key = f"rounds/{RID}/report.md"
        st.atomic_write(st.path(*key.split("/")), "# Отчёт\n")  # the database holds it at its place; no file
        self.assertFalse(os.path.exists(st.path(*key.split("/"))))
        tr = Tracks(st, self.t.cfg)
        tr.add("одна тема")
        tr.car_add("tr-0001", "отчёт как бриф")
        Stack(st, self.t.cfg).add("объект стека")
        with st.repository.connection(write=True) as db:  # as a depot2 of before kept it, and no mark of the step
            for table in ("cars", "stack_objects"):
                db.execute(f"UPDATE {table} SET brief=?", (st.path(*key.split("/")),))
            db.execute("DELETE FROM metadata WHERE key='data_step.tree'")
        self.assertEqual(migrate.steps_due(st), ("data_step.tree",))
        self.assertTrue(migrate.step_tree(st, self.t.cfg)[1])
        with st.repository.connection() as db:
            for table in ("cars", "stack_objects"):
                self.assertEqual({r[0] for r in db.execute(f"SELECT brief FROM {table}")}, {key}, table)
        self.assertEqual(briefs.read(st, key), "# Отчёт\n")
        stk = Stack(st, self.t.cfg)
        unmet = gates.dor_unmet(stk, None, obj=stk.get("st-0001"))
        self.assertFalse([x for x in unmet if key in x], unmet)  # the gate finds the brief's text

    def test_a_database_of_storage_schema_3_moves_its_tree_after_its_storage(self):
        """The depot as the depot2 before the texts left it: a database of storage schema 3 and its texts in the tree.
        One `migrate` moves the storage, then the tree, then marks the briefs' step.
        """
        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        committed(st)
        with contextlib.closing(sqlite3.connect(st.database_path)) as db, db:
            db.executescript(
                "DROP TABLE search_fts; DROP VIEW search_rows; DROP TABLE text_chunks; DROP TABLE text_versions; "
                "DROP TABLE texts; CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='entities', "
                "content_rowid='id', tokenize='unicode61'); INSERT INTO search_fts(search_fts) VALUES('rebuild'); "
                "DELETE FROM metadata WHERE key LIKE 'data_step.%'; PRAGMA user_version=3;"
            )
        st = State(self.t.dir)
        self.assertTrue(migrate.pending(st))
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn(f"3 → {STORAGE}", out)
        self.assertIn(f"файлов {len(OLD_TREE)}, текстов 12", out)
        self.moved(st)

    def test_a_depot_born_today_has_every_mark_and_no_tree_to_walk(self):
        st = self.t.state
        self.assertEqual(migrate.steps_due(st), ())
        os.makedirs(st.path("rounds", RID))
        with open(st.path("rounds", RID, "report.md"), "w", encoding="utf-8") as f:
            f.write("# a file nobody asked for\n")
        self.assertFalse(migrate.pending(State(self.t.dir)))  # the marks alone: the disk is not looked at

    def test_a_depot_of_files_moves_its_tree_with_the_rest(self):
        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        to_files(st)
        committed(st)
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.moved(st)

    def test_once_the_step_has_run_a_tree_file_is_met_as_sync_meets_it_and_stays(self):
        from depot2.storage.texts import shown_key

        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        committed(st)
        self.assertEqual(self.team("migrate")[0], 0)
        report = st.path("rounds", RID, "report.md")
        v1 = st.path("characters", "painter", "history", "v0001.md")
        os.makedirs(os.path.dirname(v1))
        for p, key in ((report, f"rounds/{RID}/report.md"), (v1, "characters/painter/history/v0001.md")):
            with open(p, "wb") as f:  # a move cut short after the step's commit, git: the same bytes
                f.write(OLD_TREE[key])
        self.assertFalse(migrate.pending(State(self.t.dir)))  # the mark says the step ran: nothing waits for them
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertNotIn(t("migrate.tree_met", n=1).split(":")[0], out)  # the same: nothing to say
        self.assertTrue(os.path.exists(report) and os.path.exists(v1))  # a file is never removed
        with open(report, "w", encoding="utf-8") as f:  # one that says otherwise: two truths, named, a person chooses
            f.write("# другой отчёт\n")
        with open(v1, "w", encoding="utf-8") as f:
            f.write("# другая версия\n")
        note = st.path("orders", "ord-0009", "note.md")  # a person's note where an order's results are kept
        os.makedirs(os.path.dirname(note))
        with open(note, "w", encoding="utf-8") as f:
            f.write("# a person's note\n")
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        portrait = "characters/painter/portrait.md"
        put = t("texts.place_differs", where=report, cmd=i18n.command("texts put " + report))
        log = t(
            "texts.version_differs",
            where=v1,
            text=shown_key(portrait),
            cmd=i18n.command("texts log " + shown_key(portrait)),
        )
        self.assertIn(t("migrate.tree_met", n=1), out)  # the note: the database held none there
        self.assertIn(t("migrate.texts_refused", path=shown_key(f"rounds/{RID}/report.md"), why=put), out)
        self.assertIn(t("migrate.texts_refused", path="characters/painter/history/v0001.md", why=log), out)
        self.assertTrue(all(os.path.exists(p) for p in (report, v1, note)))
        st = State(self.t.dir)
        self.assertEqual(st.texts.read(f"rounds/{RID}/report.md").encode(), OLD_TREE[f"rounds/{RID}/report.md"])
        self.assertEqual(st.texts.head("orders/ord-0009/note.md")["kind"], "result")
        rc, out, err = self.team("texts", "sync")  # the one rule: sync says the same of the same files
        self.assertEqual(rc, 1)
        self.assertIn(put, err)
        self.assertIn(log, err)

    def test_a_person_s_file_in_the_depot_s_topics_folder_is_taken_by_either_and_never_removed(self):
        st = self.t.state
        os.makedirs(st.path("topics"))
        for first, then in ((("migrate",), ("texts", "sync")), (("texts", "sync"), ("migrate",))):
            name = f"by-{first[-1]}.md"
            md = st.path("topics", name)
            with open(md, "w", encoding="utf-8") as f:
                f.write(f"# Mine, met by {first[-1]} first\n")
            for cmd in (first, then):
                rc, _out, err = self.team(*cmd)
                self.assertEqual(rc, 0, (cmd, err))
                self.assertTrue(os.path.exists(md), cmd)  # never removed, whichever comes first
            self.assertEqual(State(self.t.dir).texts.read(f"topics/{name}"), f"# Mine, met by {first[-1]} first\n")

    def test_only_a_file_the_depot_s_git_keeps_as_it_is_leaves_the_tree_in_the_step(self):
        """The step `tree` takes every file in, and takes off the disk only the files the depot wrote, checked with its
        git's record of them; a person's topic it never committed, and a file changed since its commit, stay, each
        named in one line, and are the same text for every meeting after.
        """
        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        committed(st)
        mine = st.path("topics", "person.md")  # a person's own note, never in the depot's git
        os.makedirs(os.path.dirname(mine))
        with open(mine, "w", encoding="utf-8") as f:
            f.write("# a person's own note\n")
        bundle = st.path("rounds", RID, "bundle.md")
        with open(bundle, "ab") as f:  # the depot's file, changed by hand since its commit
            f.write(b"by hand\n")
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        for p in (mine, bundle):
            self.assertIn(t("migrate.stays", where=p, why=t("migrate.stays_not_depot")), out)
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn(t("migrate.files_left", n=len(OLD_TREE) - 1), out)
        for p in (mine, bundle):
            self.assertIn(t("migrate.stays", where=p, why=t("migrate.stays_not_depot")), out)
            self.assertTrue(os.path.exists(p), p)
        self.assertFalse(os.path.exists(st.path("rounds", RID, "report.md")))  # git keeps it: it leaves
        st = State(self.t.dir)
        self.assertEqual(st.texts.read("topics/person.md"), "# a person's own note\n")
        self.assertEqual(
            st.texts.read(f"rounds/{RID}/bundle.md").encode(), OLD_TREE[f"rounds/{RID}/bundle.md"] + b"by hand\n"
        )
        self.assertEqual(st.git("status", "--porcelain", "--", "topics").stdout, "?? topics/\n")  # never committed
        for cmd in (("migrate",), ("texts", "sync")):  # the same text: nothing to say, nothing taken
            rc, out, err = self.team(*cmd)
            self.assertEqual(rc, 0, (cmd, err))
            self.assertNotIn("person.md", out + err)
            self.assertNotIn("bundle.md", out + err)

    def test_a_person_s_file_stays_in_an_old_depot_whichever_command_meets_it_first(self):
        """A depot whose step `tree` has not run, with git or without: a person's topic it never committed stays on the
        disk, whether `migrate` or `texts sync` meets it first; the database holds it the same.
        """
        for git in (False, True):
            for first in (("migrate",), ("texts", "sync")):
                with self.subTest(git=git, first=first):
                    self.t.close()
                    self.t = TempState(git=git)
                    st = self.t.state
                    at_schema(st, SCHEMA)
                    old_tree(st)
                    if git:
                        committed(st)
                    mine = st.path("topics", "person.md")
                    os.makedirs(os.path.dirname(mine))
                    with open(mine, "w", encoding="utf-8") as f:
                        f.write("# a person's own note\n")
                    then = ("texts", "sync") if first == ("migrate",) else ("migrate",)
                    for cmd in (first, then, ("migrate",), ("texts", "sync")):
                        self.team(*cmd)
                        self.assertTrue(os.path.exists(mine), cmd)  # never removed
                    st = State(self.t.dir)
                    self.assertFalse(migrate.pending(st))
                    self.assertEqual(st.texts.read("topics/person.md"), "# a person's own note\n")
                    self.assertEqual(
                        os.path.exists(st.path("rounds", RID, "report.md")), not git
                    )  # the depot's own file: gone when its git keeps it

    def test_a_portrait_s_version_with_no_portrait_names_the_command_that_takes_it(self):
        st = self.t.state
        v1 = st.path("characters", "painter", "history", "v0001.md")
        os.makedirs(os.path.dirname(v1))
        with open(v1, "w", encoding="utf-8") as f:
            f.write(V1)
        self.assertIsNone(st.texts.head("characters/painter/portrait.md"))
        place = st.path("characters", "painter", "portrait.md")
        line = t(
            "texts.version_alone",
            where=v1,
            text="depot:characters/painter/portrait.md",
            place=place,
            cmd=i18n.command("texts put depot:characters/painter/portrait.md"),
        )
        rc, _out, err = self.team("texts", "sync")
        self.assertEqual(rc, 1)
        self.assertIn(line, err)
        self.assertNotIn("texts log", err)
        shutil.copyfile(v1, place)  # as the line says: laid at its place, `texts put` takes it
        rc, _out, err = self.team("texts", "put", "depot:characters/painter/portrait.md")
        self.assertEqual(rc, 0, err)
        self.assertEqual(State(self.t.dir).texts.read("characters/painter/portrait.md"), V1)
        rc, _out, err = self.team("texts", "sync")  # the version is the portrait's now: the same
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(v1) and os.path.exists(place))

    def test_a_read_back_that_differs_moves_nothing(self):
        from depot2.storage.texts import Texts

        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        before = {k: open(p, "rb").read() for k, p in migrate.tree_files(st).items()}  # noqa: SIM115
        real = Texts.read

        def wrong(texts, key, version=None):
            body = real(texts, key, version)
            return body + "x" if body is not None and key.endswith("report.md") else body

        with mock.patch.object(Texts, "read", wrong):
            rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 1)
        self.assertIn("report.md", err)
        self.assertEqual({k: open(p, "rb").read() for k, p in migrate.tree_files(st).items()}, before)  # noqa: SIM115
        self.assertIsNone(State(self.t.dir).texts.head(f"rounds/{RID}/report.md"))  # nothing written, no mark
        self.assertIn("data_step.tree", migrate.steps_due(State(self.t.dir)))
        self.assertEqual(glob.glob(os.path.join(self.t.dir, ".sqlite-import-*")), [])


ORDERS = (  # a test's two orders of commands: migrate first, or a command that writes (it migrates first)
    (("migrate",), ("tracks", "add", "--title", "одна тема")),
    (("tracks", "add", "--title", "одна тема"), ("migrate",)),
)


def person_env():
    """A person's own identity for a commit (beats whatever a test's process set)."""
    return {**os.environ, **dict.fromkeys(("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"), "person"),
            **dict.fromkeys(("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"), "person@example.org")}  # fmt: skip


class OneRuleTest(Base):
    """One rule for every file migrate could take off the disk: only one the depot wrote itself, whose bytes a commit of
    its own (its author) holds there, goes; any other stays, named in one line; a depot with no git keeps every one.
    """

    def team(self, *argv):
        return super().team("--set", "deep_repo.clone=", "--set", "executor_bin=/nonexistent", *argv)

    def fresh(self, git):
        self.t.close()
        self.t = TempState(git=git)
        return self.t.state

    def test_a_file_a_person_committed_stays_whichever_command_meets_it_first(self):
        """An old depot's tree in its git, and a person's own commit of a file at a text's place: a commit in the
        depot's git, but not the depot's, so the file stays (named once), the database holds its text, and no commit
        of its removal is made; the depot's own files leave.
        """
        for first, then in ((("migrate",), ("texts", "sync")), (("texts", "sync"), ("migrate",))):
            with self.subTest(first=first):
                st = self.fresh(git=True)
                at_schema(st, SCHEMA)
                old_tree(st)
                committed(st)
                mine = st.path("topics", "person.md")
                os.makedirs(os.path.dirname(mine))
                with open(mine, "w", encoding="utf-8") as f:
                    f.write("# a person's own note, committed by the person\n")
                st.git("add", "--", mine)
                st.git("commit", "-q", "-m", "my note", env=person_env())
                rc, out, err = self.team(*first)
                self.assertEqual(rc, 0, err)
                self.assertIn(t("migrate.stays", where=mine, why=t("migrate.stays_not_depot")), out + err)
                self.assertIn(t("migrate.files_left", n=len(OLD_TREE)), out + err)
                for cmd in (then, ("migrate",)):
                    rc, out, err = self.team(*cmd)
                    self.assertEqual(rc, 0, (cmd, err))
                    self.assertNotIn("person.md", out + err)  # the same text: nothing to say
                self.assertTrue(os.path.exists(mine))
                self.assertEqual(st.git("log", "--format=%an %s", "--", "topics/person.md").stdout, "person my note\n")
                self.assertEqual(
                    State(self.t.dir).texts.read("topics/person.md"), "# a person's own note, committed by the person\n"
                )
                self.assertFalse(os.path.exists(st.path("rounds", RID, "report.md")))  # the depot's own: it left
                self.assertEqual(st.git("status", "--porcelain").stdout, "")

    def test_a_person_s_json_in_a_round_s_folder_of_today_s_depot_is_never_taken_or_removed(self):
        """A depot of today (its database, every mark), with git or without: a person's JSON where a round's records of
        before were kept is no file of before to move. Nothing waits for it, a command that writes never reads it, and
        migrate names it in one line, never saying any git keeps it; the database never holds it.
        """
        body = b'{"b": 1,   "a": [1, 2]}\n'
        for git in (False, True):
            for first, then in ORDERS:
                with self.subTest(git=git, first=first[0]):
                    st = self.fresh(git)
                    if git:
                        depot_commit(st, "the depot")
                    p = st.path("rounds", RID, "notes.json")
                    os.makedirs(os.path.dirname(p))
                    with open(p, "wb") as f:
                        f.write(body)
                    self.assertFalse(migrate.pending(State(self.t.dir)))
                    line = t("migrate.copy_differs", where=p, cmd=i18n.command("db export DIR"))
                    for cmd in (first, then):
                        rc, out, err = self.team(*cmd)
                        self.assertEqual(rc, 0, (cmd, err))
                        self.assertEqual(line in out + err, cmd == ("migrate",), cmd)
                        self.assertNotIn(t("migrate.import_checked"), out + err)
                        self.assertNotIn("git", (out + err).replace("`", ""))
                    with open(p, "rb") as f:
                        self.assertEqual(f.read(), body)
                    self.assertFalse(State(self.t.dir).repository.exists(f"rounds/{RID}/notes.json"))
                    if git:
                        self.assertIn("?? rounds/", st.git("status", "--porcelain").stdout)  # never committed

    def test_a_person_s_json_among_the_files_of_before_stays_in_the_move(self):
        """A depot of files in the depot's own git, and a person's JSON among them (never committed): the move takes it
        in with the rest; the depot's files leave, one commit, and the line says its git keeps them; the person's stays,
        named. Whichever command moves them.
        """
        for first, then in ORDERS:
            with self.subTest(first=first[0]):
                st = self.fresh(git=True)
                Tracks(st, self.t.cfg).add("тема до")
                at_schema(st, SCHEMA)
                to_files(st)
                files = migrate.legacy(st)
                depot_commit(st, "files")
                p = st.path("rounds", RID, "notes.json")
                os.makedirs(os.path.dirname(p))
                with open(p, "w", encoding="utf-8") as f:
                    f.write('{"mine": true}\n')
                rc, out, err = self.team(*first)
                self.assertEqual(rc, 0, err)
                self.assertIn(t("migrate.files_left", n=len(files)), out + err)
                self.assertIn(t("migrate.stays", where=p, why=t("migrate.stays_not_depot")), out + err)
                self.assertTrue(os.path.exists(p))
                self.assertFalse(any(os.path.exists(q) for q in files.values()))
                self.assertEqual(State(self.t.dir).repository.read(f"rounds/{RID}/notes"), {"mine": True})
                rc, out, err = self.team(*then)
                self.assertEqual(rc, 0, err)
                self.assertNotIn(t("migrate.stays_not_depot"), out + err)  # said once, by the move
                self.assertTrue(os.path.exists(p))
                self.assertIn("?? rounds/", st.git("status", "--porcelain").stdout)


class DepotTextTest(Base):
    def test_which_paths_of_the_depot_are_its_texts(self):
        from depot2.storage import depot_text, portrait_version

        self.assertEqual(depot_text(f"rounds/{RID}/prompts/x-r1.user.md"), ("round", RID))
        self.assertIsNone(depot_text(f"rounds/{RID}/raw/x.md"))  # below raw/: a raw stream's folder
        self.assertIsNone(depot_text(f"rounds/{RID}/round.json"))  # a record
        self.assertIsNone(depot_text(f"rounds/{RID}/report.md.tmp-12"))
        self.assertEqual(depot_text("characters/painter/portrait.en.md"), ("character", "painter"))
        self.assertIsNone(depot_text("characters/painter/history/v0001.md"))  # of before: a version, not a text
        self.assertEqual(portrait_version("characters/painter/history/v0012.en.md"),
                         ("characters/painter/portrait.en.md", 12))  # fmt: skip
        self.assertIsNone(depot_text("merge-resolutions/not-a-blob"))
        self.assertIsNone(depot_text("merge-resolutions.json"))  # the index: a record
        self.assertEqual(depot_text("wishes-history-v5.jsonl"), ("archive", None))
        self.assertIsNone(depot_text("config.json"))
        self.assertIsNone(depot_text("../elsewhere/x.md"))
        self.assertEqual(depot_text("orders/ord-0001/shot.png"), ("result", "ord-0001"))  # the content decides
        self.assertIsNone(depot_text("orders/ord-0001"))
        self.assertIsNone(depot_text("orders.jsonl"))  # the orders' stream: a record

    def test_the_walk_and_the_export_come_from_the_texts_folders(self):
        from depot2 import merge, push
        from depot2.storage import depot_text
        from depot2.storage.repository import RESOLUTION_DIR, RESULT_DIR, TEXT_DIRS, TOPIC_DIR, text_walk

        blob = "a" * 40
        samples = {
            "rounds": f"rounds/{RID}/a/b/x.md",
            "reflections": f"reflections/{RID}/a/x.md",
            "characters": "characters/painter/spec.md",
            RESOLUTION_DIR: f"{RESOLUTION_DIR}/{blob}-{blob}",
            TOPIC_DIR: "topics/2026-01-01-brainstorm-x.md",
            RESULT_DIR: "orders/ord-0001/run.json",
            "exports": "exports/x.md",
            "seed": "seed/x.json",
        }
        self.assertEqual(set(samples), set(TEXT_DIRS))  # a folder added to depot_text's kinds needs its sample here
        for key in samples.values():
            self.assertIsNotNone(depot_text(key), key)
        st = self.t.state
        for key in (*samples.values(), "characters/painter/history/v0001.md", "todo-v5.json"):
            os.makedirs(os.path.dirname(st.path(*key.split("/"))), exist_ok=True)
            with open(st.path(*key.split("/")), "w", encoding="utf-8") as f:
                f.write("x\n")
        with open(st.path("orders", "ord-0001", "shot.png"), "wb") as f:
            f.write(b"\x89PNG\0")  # a result that is no text: a file there by design, no refusal
        self.assertEqual(
            migrate.tree_scan(st),
            ({k: st.path(*k.split("/")) for k in (*samples.values(), "characters/painter/history/v0001.md",
                                                   "todo-v5.json")}, []),
        )  # fmt: skip
        self.assertFalse(text_walk("rounds", 1, "raw"))
        self.assertFalse(text_walk("characters", 2, "other"))
        self.assertFalse(text_walk(RESULT_DIR, 2, "deeper"))
        cfg = config.load(st.root)  # the settings' folders by default are the depot's own
        self.assertEqual(
            (cfg["brainstorm"]["topics_dir"], cfg["orders"]["results_dir"]),
            (st.path(TOPIC_DIR), st.path(RESULT_DIR)),
        )
        self.assertTrue(set(TEXT_DIRS) <= set(push.EXPORT_TAKEN))
        self.assertEqual(merge.RES_DIR, RESOLUTION_DIR)
        self.assertTrue(merge.BLOB_RE.match(blob) and merge.BLOB_RE.match("b" * 64))
        self.assertIsNone(merge.BLOB_RE.match("b" * 41))

    def test_a_file_at_a_texts_path_that_is_not_one_is_refused_by_name(self):
        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        bad = st.path("rounds", RID, "notes.md")
        with open(bad, "wb") as f:
            f.write(b"\x89PNG\x00")
        files, refused = migrate.tree_scan(st)
        self.assertNotIn(f"rounds/{RID}/notes.md", files)
        self.assertEqual([k for k, _ in refused], [f"rounds/{RID}/notes.md"])  # the picture of a resolution is none
        for args in (("migrate", "--dry-run"), ("migrate",)):
            rc, _out, err = self.team(*args)
            self.assertEqual(rc, 1, args)
            self.assertIn("notes.md", err)
        self.assertTrue(os.path.exists(bad))
        self.assertIn("data_step.tree", migrate.steps_due(State(self.t.dir)))  # nothing moved

    def test_the_tree_does_not_move_while_the_merge_queue_rides(self):
        import fcntl

        st = self.t.state
        at_schema(st, SCHEMA)
        old_tree(st)
        os.makedirs(st.path(".merge"), exist_ok=True)
        fd = os.open(st.path(".merge", "run.lock"), os.O_RDWR | os.O_CREAT)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            os.write(fd, b"4242")
            rc, _out, err = self.team("migrate")
            self.assertEqual(rc, 1)
            self.assertIn("4242", err)
            self.assertIn("data_step.tree", migrate.steps_due(State(self.t.dir)))
            self.assertTrue(all(os.path.exists(p) for p in migrate.tree_files(st).values()))
        finally:
            os.close(fd)
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)

    def test_the_archives_named_are_the_steps(self):
        from depot2 import queues
        from depot2.storage.repository import ARCHIVES

        names = {migrate.ARCHIVE_TRAINS, migrate.ARCHIVE_HISTORY}
        names |= {f % q[0] for q in queues.OLD_QUEUES for f in (queues.ARCHIVE, queues.ARCHIVE_HISTORY)}
        self.assertEqual(set(ARCHIVES), names)

    def test_a_file_is_a_text_by_its_content(self):
        d = self.t.dir
        for name, data, want in (
            ("a.md", "﻿п\r\n".encode(), True),
            ("b.md", b"\x89PNG\x00", False),
            ("c.md", b"a\x00b", False),
            ("d.md", "я".encode() * 40000 + b"\xd1", False),  # cut inside a character at the end
            ("e.md", b"x" * 11, False),
        ):
            with open(os.path.join(d, name), "wb") as f:
                f.write(data)
            try:
                file_text(os.path.join(d, name), 10 if name == "e.md" else 1 << 21)
                got = True
            except NotText:
                got = False
            self.assertEqual(got, want, name)
