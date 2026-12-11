"""A depot from before SQLite (its state in JSON and JSONL files) moves into its database once: `migrate`, or the first
command that writes. The files leave the tree only after every one of them is read back from the new database the
same; a reading never moves them, and no command makes an empty database beside them.
"""

import contextlib
import glob
import json
import os
import sqlite3
import tempfile
from unittest import mock

from helpers import TempState, to_files
from test_extras import Base
from test_queues import at_schema, entry, old_queue

from depot2 import migrate
from depot2.stack import Stack
from depot2.storage.sqlite import SCHEMA_VERSION as STORAGE
from depot2.store import State
from depot2.tracks import SCHEMA, Tracks


def values_of(files):
    return {k: migrate.read_jsonl(p) if k.endswith(".jsonl") else migrate.read_json(p) for k, p in files.items()}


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
        st.init_git()
        st.git("add", "--", ".")
        st.git("-c", "user.name=t", "-c", "user.email=t@localhost", "commit", "-q", "-m", "files")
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
        self.assertEqual(migrate.legacy(st), {})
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
        self.assertEqual(migrate.legacy(st), {})
        rc, _out, err = self.team("--set", "migrate.auto=false", "tracks", "add", "--title", "вторая тема")
        self.assertEqual(rc, 0, err)
        titles = [t["title"] for t in State(self.t.dir).repository.read("tracks")["tracks"]]
        self.assertEqual(titles, ["одна тема", "вторая тема"])

    def test_a_file_the_database_holds_the_same_goes_and_another_is_refused(self):
        st = self.t.state
        self.assertEqual(self.team("migrate")[0], 0)
        p = st.path("tracks.json")
        # a move cut short after the database took its place: the file it holds the same simply goes
        with open(p, "w", encoding="utf-8") as f:
            json.dump(self.values["tracks.json"], f)
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertFalse(os.path.exists(p))
        # a file that says otherwise: nothing is written, the owner moves one away
        other = dict(self.values["tracks.json"], next=99)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(other, f)
        rc, _out, err = self.team("migrate")
        self.assertEqual(rc, 1)
        self.assertIn("tracks.json", err)
        self.assertTrue(os.path.exists(p))
        self.assertEqual(self.db_values(["tracks.json"])["tracks.json"], self.values["tracks.json"])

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
        self.assertTrue(os.path.exists(t.state.path("todo-v5.json")))  # the archive: a file, in git
        self.assertIn("todo-v5.json", t.state.git("ls-files").stdout.split())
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
