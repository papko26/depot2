"""Relational SQLite, search, optional vectors and libSQL integration."""

import contextlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import test_no_team

from depot2 import config
from depot2.cli import main
from depot2.storage.index import rebuild
from depot2.storage.remote import RemoteRepository
from depot2.storage.search import embedding_status, refresh_embeddings, search
from depot2.storage.sqlite import SQLiteRepository
from depot2.store import State
from depot2.tracks import Tracks


def contents(repo):
    with repo.snapshot(), repo.connection() as db:
        return {
            r[0]: repo.read(r[0]) if r[1] == "object" else repo.records(r[0])
            for r in db.execute("SELECT name,mode FROM resources ORDER BY name").fetchall()
        }


class _StorageFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="depot-sqlite-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = State(self.root)
        self.cfg = config.load(self.root)
        self.record = {
            "schema": 5,
            "next": 2,
            "custom": {"keep": [1, None]},
            "tracks": [
                {
                    "id": "tr-0001",
                    "title": "Поиск",
                    "notes": [],
                    "cars": [
                        {
                            "n": "1",
                            "title": "SQLite index",
                            "status": "waiting",
                            "stage": "sketch",
                            "notes": ["Русский текст и ранжирование"],
                            "after": ["st-0001"],
                            "extension": {"x": True},
                        }
                    ],
                    "moved_out": [{"n": "0", "to": "tr-0001:1", "title": "old address"}],
                }
            ],
        }
        self.state.save(self.state.path("tracks.json"), self.record)
        self.state.save(self.state.path("trains.json"), {"schema": 5, "trains": []})
        self.state.append_event(
            self.state.path("tracks-history.jsonl"), {"event": "add", "track": "tr-0001", "car": "1"}
        )

    def initialize(self):
        self.state.repository.initialize()


class StorageTest(_StorageFixture):
    def test_numeric_api_types_are_preserved_when_values_change(self):
        repo = self.state.repository
        for value in (False, 0, 0.0, "000"):
            repo.write("todo", {"entries": [{"id": "td-0001", "text": "types", "check": value}]})
            actual = repo.read("todo")["entries"][0]["check"]
            self.assertIs(type(actual), type(value))
            self.assertEqual(actual, value)
        with repo.connection() as db:
            self.assertIsNone(db.execute('SELECT "check" FROM todos').fetchone()[0])

    def test_child_lists_replace_nullable_attributes_without_leaving_stale_rows(self):
        repo = self.state.repository
        record = {"tracks": [{"id": "tr-0001", "title": "Nullable aliases", "moved_out": None}]}
        repo.write("tracks", record)
        record["tracks"][0]["moved_out"] = []
        repo.write("tracks", record)
        self.assertEqual(repo.read("tracks"), record)
        with repo.connection() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM attributes WHERE field_name='moved_out'").fetchone()[0], 0
            )

    def test_a_unit_reads_a_document_once_and_a_reader_cannot_change_what_the_next_gets(self):
        repo = self.state.repository
        with self.state.snapshot():
            statements = []
            repo._local.db.set_trace_callback(statements.append)
            first = repo.read("tracks")
            first["tracks"][0]["title"] = "changed by its reader"
            first["tracks"].append({"id": "tr-0002"})
            self.assertEqual(repo.read("tracks"), self.record)
            self.assertEqual(repo.read("tracks"), self.record)
            self.assertEqual(sum("FROM snapshots WHERE id" in s for s in statements), 1)
            repo._local.db.set_trace_callback(None)
        with self.state.lock():  # a write in the unit is what the unit reads next
            value = repo.read("tracks")
            value["next"] = 7
            repo.write("tracks", value)
            self.assertEqual(repo.read("tracks")["next"], 7)
        with self.assertRaises(RuntimeError), self.state.lock():  # rolled back: so is what the unit had read
            value = repo.read("tracks")
            value["next"] = 8
            repo.write("tracks", value)
            self.assertEqual(repo.read("tracks")["next"], 8)
            raise RuntimeError("rollback")
        self.assertEqual(repo.read("tracks")["next"], 7)

    def test_a_snapshot_is_its_rows_and_any_change_to_the_rows_drops_it(self):
        repo = self.state.repository
        with repo.connection() as db:
            body = db.execute("SELECT body FROM snapshots WHERE resource='tracks'").fetchone()[0]
            self.assertEqual(json.loads(body), self.record)
            event = db.execute("SELECT body FROM history_events WHERE resource='tracks-history'").fetchone()[0]
            self.assertEqual(json.loads(event), {"event": "add", "track": "tr-0001", "car": "1"})
        with repo.connection(write=True) as db:  # plain SQL on the rows: they are the state
            db.execute("UPDATE attributes SET integer_value=0 WHERE kind='bool'")
            self.assertIsNone(db.execute("SELECT 1 FROM snapshots WHERE resource='tracks'").fetchone())
            self.assertIsNotNone(db.execute("SELECT 1 FROM snapshots WHERE resource='trains'").fetchone())
        self.assertIs(repo.read("tracks")["tracks"][0]["cars"][0]["extension"]["x"], False)
        self.assertEqual(repo.check(), "ok")
        repo.write("tracks", self.record)  # the next write keeps one again
        self.assertEqual(repo.read("tracks"), self.record)
        self.assertEqual(repo.rows("tracks"), self.record)
        with repo.connection(write=True) as db:
            db.execute("UPDATE snapshots SET body='{}' WHERE resource='tracks'")
        with self.assertRaisesRegex(ValueError, "tracks"):
            repo.check()
        rebuild(repo)  # made anew from the rows
        self.assertEqual(repo.read("tracks"), self.record)
        self.assertEqual(repo.check(), "ok")

    def test_a_history_tampered_with_past_its_guard_is_read_from_its_rows_until_rebuilt(self):
        repo = self.state.repository
        repo.append("tracks-history", {"event": "move", "track": "tr-0001", "car": "1"})
        with repo.connection(write=True) as db:  # an administrator past the append-only guard
            db.execute("DROP TRIGGER history_records_immutable_update")
            db.execute("UPDATE history_records SET event='tampered' WHERE event='add'")
        self.assertEqual(repo.records("tracks-history")[0]["event"], "tampered")
        repo.append("tracks-history", {"event": "later"})  # an append does not vouch for the bodies again
        self.assertEqual([e["event"] for e in repo.records("tracks-history")], ["tampered", "move", "later"])
        self.assertEqual(repo.check(), "ok")
        rebuild(repo)
        with repo.connection() as db:
            self.assertIsNotNone(db.execute("SELECT 1 FROM snapshots WHERE resource='tracks-history'").fetchone())
            self.assertIn("tampered", db.execute("SELECT body FROM history_events ORDER BY seq").fetchone()[0])
        self.assertEqual([e["event"] for e in repo.records("tracks-history")], ["tampered", "move", "later"])
        self.assertEqual(repo.check(), "ok")

    def test_remote_url_selects_libsql_with_default_sqlite_settings(self):
        with patch.dict(os.environ, {"DEPOT2_DB_URL": "http://127.0.0.1:19999"}):
            self.state.configure_storage(self.cfg)
        self.assertIsInstance(self.state.repository, RemoteRepository)

    def test_domain_rows_are_authoritative_and_no_json_state_is_written(self):
        repo = self.state.repository
        self.assertEqual(repo.read("tracks"), self.record)
        with repo.connection(write=True) as db:
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            self.assertNotIn("documents", names)
            self.assertNotIn("events", names)
            self.assertEqual(db.execute("SELECT title FROM cars WHERE n='1'").fetchone()[0], "SQLite index")
            db.execute("UPDATE cars SET title='Changed through SQL' WHERE n='1'")
        self.assertEqual(repo.read("tracks")["tracks"][0]["cars"][0]["title"], "Changed through SQL")
        self.assertFalse(list(self.root.rglob("*.json")))
        self.assertFalse(list(self.root.rglob("*.jsonl")))
        repo.write("trains", {"trains": [{"name": "schema-check", "title": "Train", "state": "design"}]})
        with repo.connection() as db:
            self.assertEqual(db.execute("SELECT state FROM trains").fetchone()[0], "design")
        rebuild(repo)
        self.assertEqual(search(repo, "Changed")["results"][0]["ref"], "tr-0001:1")

    def test_owned_records_have_foreign_keys_and_keep_identity_when_other_rows_change(self):
        repo = self.state.repository
        with repo.connection() as db:
            rid = db.execute("SELECT record_id FROM cars WHERE n='1'").fetchone()[0]
            self.assertEqual(
                db.execute("SELECT t.id FROM cars c JOIN tracks t ON c.track_record_id=t.record_id").fetchone()[0],
                "tr-0001",
            )
        with self.state.lock():
            Tracks(self.state, self.cfg).add("Another theme")
        with repo.connection() as db:
            self.assertEqual(db.execute("SELECT record_id FROM cars WHERE n='1'").fetchone()[0], rid)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE cars SET track_record_id=-1")

    def test_nested_extensions_types_dependencies_and_aliases_round_trip(self):
        self.assertEqual(self.state.repository.read("tracks"), self.record)
        self.assertEqual(Tracks(self.state, self.cfg).canon("tr-0001:0"), "tr-0001:1")
        with self.state.repository.connection() as db:
            self.assertEqual(db.execute("SELECT target_ref FROM dependencies").fetchone()[0], "st-0001")
            self.assertEqual(db.execute("SELECT body FROM record_notes").fetchone()[0], "Русский текст и ранжирование")

    def test_state_history_and_search_roll_back_together(self):
        repo = self.state.repository
        before = contents(repo)
        with (
            patch.object(repo, "append", side_effect=RuntimeError("history failed")),
            self.assertRaises(RuntimeError),
            self.state.lock(),
        ):
            Tracks(self.state, self.cfg).add("Rollback marker")
        self.assertEqual(contents(repo), before)
        self.assertFalse(search(repo, "Rollback marker")["results"])

    def test_history_rows_and_attributes_are_append_only(self):
        for sql in (
            "DELETE FROM history_events",
            "UPDATE history_records SET event='tampered'",
            "DELETE FROM record_fields WHERE record_id IN (SELECT record_id FROM history_events)",
        ):
            with (
                self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"),
                self.state.repository.connection(write=True) as db,
            ):
                db.execute(sql)

    def test_reader_snapshot_does_not_block_writer_and_stays_consistent(self):
        def writer():
            other = State(self.root)
            with other.lock():
                Tracks(other, self.cfg).add("Concurrent")

        with self.state.snapshot():
            self.assertEqual(len(Tracks(self.state, self.cfg).tracks()), 1)
            with ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(writer).result(timeout=15)
            self.assertEqual(len(Tracks(self.state, self.cfg).tracks()), 1)
        self.assertEqual(len(Tracks(self.state, self.cfg).tracks()), 2)

    def test_fts_unicode_filters_and_rebuild(self):
        repo = self.state.repository
        self.assertEqual(search(repo, '"Русский текст"', kind="car", stage="sketch")["results"][0]["ref"], "tr-0001:1")
        self.assertFalse(search(repo, "SQLite", stage="build")["results"])
        self.assertFalse(search(repo, "SQLite", offset=1)["results"])
        before = search(repo, "SQLite")
        rebuild(repo)
        self.assertEqual(search(repo, "SQLite"), before)
        with self.assertRaises(ValueError):
            search(repo, "SQLite", limit=101)

    def test_one_filter_for_records_and_texts_and_a_page_reads_its_own_hits(self):
        from depot2.storage import search as search_module
        from depot2.storage.texts import Texts, kind_filter

        repo = self.state.repository
        texts = Texts(repo, None)
        with repo.transaction():
            for i in range(3 * search_module.LOOKUP_BATCH):
                texts.write(f"/notes/n{i:03d}.md", f"# Note {i}\n\npebble {i}\n", "doc" if i % 2 else "rule")
        self.assertEqual(kind_filter("e", "car", "sketch"), (" AND +e.kind=? AND +e.stage=?", ["car", "sketch"]))
        self.assertEqual({r["type"] for r in search(repo, "pebble", kind="rule", limit=100)["results"]}, {"rule"})
        self.assertFalse(search(repo, "pebble", stage="sketch")["results"])  # a text has no stage
        looked, real = [], search_module._heads

        def heads(db, ids, *rest):
            looked.append(len(ids))
            return real(db, ids, *rest)

        with patch.object(search_module, "_heads", heads):
            self.assertEqual(len(search(repo, "pebble", limit=5)["results"]), 5)
        self.assertEqual(looked, [search_module.LOOKUP_BATCH])  # one batch read and looked up, never the rest

    def test_database_backup_restores_all_relational_state(self):
        target = self.root / "backup.sqlite3"
        self.state.repository.backup(target)
        restored = SQLiteRepository(target)
        self.assertEqual(contents(restored), contents(self.state.repository))
        self.assertEqual(search(restored, "SQLite"), search(self.state.repository, "SQLite"))
        self.assertEqual(restored.check(), "ok")

    def test_round_answers_and_operational_state_are_sql_records(self):
        path = self.state.path("rounds", "r1", "answers", "builder-r1.json")
        self.state.save(path, {"vote": True, "nested": [None, 2, 2.0, "002"]})
        self.assertFalse(Path(path).exists())
        self.assertEqual(self.state.load(path)["nested"], [None, 2, 2.0, "002"])
        self.assertEqual(self.state.record_names(Path(path).parent), ["builder-r1.json"])
        stamp = self.state.path(".backup", "backup.json")
        self.state.save(stamp, {"at": "today"})
        self.assertFalse(Path(stamp).exists())
        self.assertEqual(self.state.load(stamp), {"at": "today"})

    def test_external_local_path(self):
        other = State(self.root / "other")
        cfg = {"storage": {"path": str(self.root / "volume" / "external.db")}}
        other.configure_storage(cfg)
        other.repository.initialize()
        other.save(other.path("tracks.json"), self.record)
        self.assertEqual(other.repository.read("tracks"), self.record)
        self.assertFalse(Path(other.root, "depot.sqlite3").exists())

    def test_libsql_driver_supports_relational_tables_and_portable_backup(self):
        try:
            __import__("libsql")
        except ImportError:
            self.skipTest("optional libsql driver not installed")
        repo = RemoteRepository(str(self.root / "libsql.db"))
        repo.initialize()
        repo.write("tracks", self.record)
        repo.append("tracks-history", {"event": "add"})
        self.assertEqual(search(repo, "SQLite")["results"][0]["ref"], "tr-0001:1")
        target = self.root / "libsql-backup.sqlite3"
        repo.backup(target)
        self.assertEqual(contents(repo), contents(SQLiteRepository(target)))


class EmbeddingTest(_StorageFixture):
    def setUp(self):
        super().setUp()
        self.initialize()
        self.provider = types.ModuleType("depot_test_embeddings")
        self.provider.embed = lambda texts, settings: [[1.0, 0.1] if "SQLite" in t else [0.1, 1.0] for t in texts]
        self.module_patch = patch.dict(sys.modules, {self.provider.__name__: self.provider})
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)
        self.cfg["search"]["embeddings"].update(
            enabled=True, provider=self.provider.__name__, model="test-v1", dimensions=2
        )

    def test_optional_vectors_invalidate_on_edits_and_preserve_across_rebuilds(self):
        try:
            __import__("sqlite_vec")
        except ImportError:
            self.skipTest("optional sqlite-vec dependency is not installed")
        repo = self.state.repository
        self.assertGreater(refresh_embeddings(repo, self.cfg)["updated"], 0)
        self.assertEqual(refresh_embeddings(repo, self.cfg)["updated"], 0)
        self.assertEqual(search(repo, "SQLite", vector=True, cfg=self.cfg)["results"][0]["ref"], "tr-0001:1")
        rebuild(repo)
        self.assertEqual(embedding_status(repo, self.cfg)["pending"], 0)
        self.record["tracks"][0]["cars"][0]["title"] = "Changed task"
        with self.state.lock():
            self.state.save(self.state.path("tracks.json"), self.record)
        self.assertEqual(embedding_status(repo, self.cfg)["pending"], 1)
        self.assertNotIn("tr-0001:1", [r["ref"] for r in search(repo, "SQLite", vector=True, cfg=self.cfg)["results"]])
        self.assertEqual(refresh_embeddings(repo, self.cfg)["updated"], 1)
        self.cfg["search"]["embeddings"]["model"] = "test-v2"
        self.assertEqual(search(repo, "SQLite", vector=True, cfg=self.cfg)["results"], [])

    def test_provider_failure_is_visible_and_does_not_break_text_search(self):
        def broken(texts, settings):
            raise RuntimeError("secret provider response")

        self.provider.embed = broken
        repo = self.state.repository
        self.assertGreater(refresh_embeddings(repo, self.cfg)["failed"], 0)
        status = embedding_status(repo, self.cfg)
        self.assertTrue(status["errors"])
        self.assertNotIn("secret", json.dumps(status))
        self.assertTrue(search(repo, "SQLite")["results"])
        self.cfg["search"]["embeddings"]["enabled"] = False
        with self.assertRaisesRegex(ValueError, "эмбеддинги выключены"):
            search(repo, "SQLite", vector=True, cfg=self.cfg)

    def test_http_provider_matches_response_indexes_and_reads_credentials_from_environment(self):
        self.cfg["search"]["embeddings"].update(
            provider="http", endpoint="http://embedding.test/v1/embeddings", api_key_env="DEPOT2_TEST_EMBEDDING_TOKEN"
        )

        def response(request, timeout):
            body = json.loads(request.data)
            self.assertEqual(body["model"], "test-v1")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-only-token")
            return io.BytesIO(
                json.dumps(
                    {"data": [{"index": i, "embedding": [1.0, 0.1]} for i in reversed(range(len(body["input"])))]}
                ).encode()
            )

        with (
            patch.dict(os.environ, {"DEPOT2_TEST_EMBEDDING_TOKEN": "test-only-token"}),
            patch("urllib.request.urlopen", side_effect=response),
        ):
            self.assertGreater(refresh_embeddings(self.state.repository, self.cfg)["updated"], 0)
        self.assertEqual(embedding_status(self.state.repository, self.cfg)["pending"], 0)


class StorageCliTest(unittest.TestCase):
    def test_new_depot_uses_sqlite_and_searches_without_embedding_dependencies(self):
        with tempfile.TemporaryDirectory() as root:

            def command(*args):
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = main(["--state", root, *args])
                self.assertEqual(rc, 0, err.getvalue())
                return out.getvalue()

            command("init")
            self.assertTrue(Path(root, "depot.sqlite3").exists())
            command("tracks", "add", "--title", "Search infrastructure")
            result = json.loads(command("search", "infrastructure", "--json"))
            self.assertEqual(result["mode"], "fts5")
            self.assertEqual(result["results"][0]["ref"], "tr-0001")
            self.assertFalse(Path(root, "tracks.json").exists())
            self.assertFalse(Path(root, ".state-export").exists())
            self.assertEqual(json.loads(command("db", "check")), {"integrity": "ok"})


class SQLiteLifecycleTest(test_no_team.NoTeamTest):
    """Run the existing track-to-production CLI scenario against relational SQLite."""

    def setUp(self):
        super().setUp()
        self.t.state.repository.initialize()
        self.t.state.init_git()
        self.t.state.touch(self.t.state.path("tracks.json"))
        self.t.state.commit("test: SQLite backend")


@unittest.skipUnless(os.environ.get("DEPOT2_TEST_LIBSQL_URL"), "no disposable libSQL test server")
class RemoteNetworkTest(_StorageFixture):
    def test_remote_relational_state_vectors_and_backup(self):
        self.cfg["storage"].update(backend="libsql", url=os.environ["DEPOT2_TEST_LIBSQL_URL"])
        self.state.configure_storage(self.cfg)
        repo = self.state.repository
        repo.initialize()
        repo.write("tracks", self.record)
        with self.state.lock():
            Tracks(self.state, self.cfg).add("Remote theme")
        self.assertEqual(search(repo, "Remote")["results"][0]["ref"], "tr-0002")
        before = contents(repo)
        with self.assertRaises(RuntimeError), self.state.lock():
            Tracks(self.state, self.cfg).add("Rollback remote")
            raise RuntimeError("rollback")
        self.assertEqual(contents(repo), before)
        target = self.root / "remote-backup.sqlite3"
        repo.backup(target)
        self.assertEqual(contents(repo), contents(SQLiteRepository(target)))
