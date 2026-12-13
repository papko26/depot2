"""The texts in the database (storage schema 5): the one rule of what a text is, versions written only when the bytes
differ and never changed, each body kept once (a copy at another path a text of its own over it), one search index
over the records and the bodies' chunks, the export and the way back byte for byte, the move of a storage-schema-3 and
-4 database, the command line and the web's /api/text.
"""

import contextlib
import io
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (the test environment: no fsync, no backup, the Russian catalog)

from depot2 import config, i18n, migrate, push
from depot2.cli import main
from depot2.i18n import t
from depot2.storage import texts as texts_
from depot2.storage.index import rebuild
from depot2.storage.remote import RemoteRepository
from depot2.storage.search import expression, search, terms
from depot2.storage.sqlite import SCHEMA_VERSION, SQLiteRepository
from depot2.storage.texts import CHUNK_BASE, CHUNK_CHARS, NotText, Texts
from depot2.store import State
from depot2.tracks import Tracks

# A BOM, CRLF line ends and Cyrillic: the bytes a text keeps exactly.
BRIEF_V1 = "﻿# Бриф вагона\r\n\r\nСверка с кодом: брифы на месте.\r\n\r\n## Миграция\r\nmigration steps\r\n"
BRIEF_V2 = BRIEF_V1.replace("migration steps", "upgrade steps")
BRIEF_V3 = BRIEF_V2 + "\r\n## Третий раздел\r\nещё строка без конца"


def fts_ok(repo):
    """FTS5's own check of the index against its content (the view): a removal that named other tokens than the
    insertion put in would show here.
    """
    with repo.connection() as db:
        db.execute("INSERT INTO search_fts(search_fts) VALUES('integrity-check')")


class _Depot(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="depot-texts-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.files = tempfile.mkdtemp(prefix="depot-texts-files-")
        self.addCleanup(shutil.rmtree, self.files, True)
        self.state = State(self.dir)
        self.cfg = config.load(self.dir)
        self.state.repository.initialize()
        self.texts = Texts(self.state.repository, self.cfg)

    def file(self, name, data):
        path = os.path.join(self.files, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def cli(self, *argv, root=None, rc=0):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            got = main(["--state", root or self.dir, *argv])
        self.assertEqual(got, rc, err.getvalue())
        return out.getvalue(), err.getvalue()


class TextRuleTest(_Depot):
    def test_a_text_is_strict_utf8_without_nul_within_the_limit_and_anything_else_stays_a_file(self):
        small = Texts(self.state.repository, {"texts": {"max_bytes": 64, "extensions": [".md"]}})
        for name, data in (
            ("latin1.md", "caf\xe9".encode("latin-1")),
            ("nul.md", b"a\0b"),
            ("big.md", b"x" * 65),
            ("picture.png", b"\x89PNG\r\n\x1a\n\0\0"),
        ):
            with self.assertRaises(NotText, msg=name):
                small.import_file(self.file(name, data), "doc")
        with self.assertRaises(NotText):
            small.import_file(self.files, "doc")  # a folder
        with self.assertRaises(NotText):
            small.write("/x/big.md", "я" * 40, "doc")  # 80 bytes: the limit counts bytes
        self.assertEqual(small.listing(), [])
        self.assertEqual(small.import_file(self.file("ok.md", "я" * 32), "doc")["version"], 1)  # 64 bytes: a text

    def test_keys_are_normalized_paths_and_no_key_is_a_folder_of_another(self):
        for key in ("", "a//b", "a/./b", "../a", "/a/../b", "a/", "a\nb"):
            with self.assertRaises(ValueError, msg=repr(key)):
                self.texts.write(key, "x", "doc")
        with self.assertRaises(ValueError):
            self.texts.write("/a/b.md", "x", "nonsense-kind")
        self.texts.write("/a/b", "x", "doc")
        for key in ("/a/b/c.md", "/a"):
            with self.assertRaises(ValueError, msg=key):
                self.texts.write(key, "y", "doc")
        self.texts.write("/a/bc", "x", "doc")  # a neighbour, not a folder
        self.assertEqual([h["key"] for h in self.texts.listing()], ["/a/b", "/a/bc"])

    def test_the_walk_takes_by_extension_never_node_modules_or_dot_folders(self):
        for name in ("a.md", "b.TXT", "c.png", "node_modules/d.md", ".git/e.md", "sub/f.markdown", "sub/.hidden.md"):
            self.file(name, "x")
        got = sorted(os.path.relpath(p, self.files) for p in texts_.walk(self.files))
        self.assertEqual(got, ["a.md", "b.TXT", "sub/f.markdown"])


class VersionsTest(_Depot):
    def test_a_version_only_when_the_bytes_differ_and_versions_are_append_only(self):
        w = self.texts.write
        self.assertEqual(w("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1"), {"key": "/p/brief.md", "version": 1,
                         "changed": True})  # fmt: skip
        self.assertFalse(w("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1")["changed"])
        self.assertEqual(w("/p/brief.md", BRIEF_V2, "brief", owner="tr-0001:1", why="edit")["version"], 2)
        head = self.texts.head("/p/brief.md")
        self.assertEqual((head["version"], head["title"], head["lines"]), (2, "Бриф вагона", 6))
        self.assertEqual(head["bytes"], len(BRIEF_V2.encode("utf-8")))
        self.assertEqual(self.texts.read("/p/brief.md", 1), BRIEF_V1)
        self.assertEqual(self.texts.read("/p/brief.md"), BRIEF_V2)
        self.assertIsNone(self.texts.read("/p/brief.md", 3))
        self.assertEqual(
            [(v["version"], v["why"]) for v in self.texts.versions("/p/brief.md")], [(1, None), (2, "edit")]
        )
        with self.state.repository.connection() as db:
            for sql in (
                "UPDATE text_versions SET why='x'",
                "DELETE FROM text_versions",
                "UPDATE text_bodies SET body='x'",
                "DELETE FROM text_bodies",
            ):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "append-only"):
                    db.execute(sql)

    def test_a_unit_reads_a_body_once_and_read_many_asks_in_one_go(self):
        self.texts.write("/p/a.md", "# A\n", "doc")
        self.texts.write("/p/b.md", "# B\n", "doc")
        with self.state.snapshot():
            self.assertEqual(self.texts.read_many(["/p/a.md", "/p/b.md", "/p/none.md"]), {"/p/a.md": "# A\n",
                             "/p/b.md": "# B\n"})  # fmt: skip
            with self.state.repository.connection() as db:
                db.execute("PRAGMA query_only=1")  # the cache answers: no query would see a change anyway
            self.assertEqual(self.texts.read("/p/a.md"), "# A\n")

    def test_chunks_at_headings_a_long_section_at_a_blank_line_and_titles(self):
        para = ("слово " * 60).strip() + "\n\n"
        body = "# Заголовок\n\nвступление\n\n## Длинный раздел\n" + para * 20
        plan = texts_.plan(body)
        self.assertEqual(plan[0][3], "Заголовок")
        self.assertTrue(all(p[3] == "Заголовок \u203a Длинный раздел" for p in plan[1:]))
        data = body.encode("utf-8")  # offsets in bytes, each chunk whole characters
        pieces = [data[p[1] : p[1] + p[2]].decode("utf-8") for p in plan]
        self.assertTrue(all(len(x) <= CHUNK_CHARS for x in pieces))
        self.assertTrue(all(x.endswith("\n\n") for x in pieces[1:-1]))  # cut at blank lines
        self.assertEqual("".join(pieces), body)  # the chunks cover the text, nothing twice
        self.assertEqual(sum(p[2] for p in plan), len(data))
        self.assertEqual(texts_.title_of("/p/no-heading.txt", "просто текст\n"), "no-heading.txt")
        self.assertEqual(texts_.plan("просто текст\n")[0][3], "")  # a body's chunks: its own title alone, no path's
        self.assertEqual(texts_.plan(""), [])

    def test_a_crlf_text_is_cut_at_its_blank_lines_too_and_no_word_is_split(self):
        """A long section with CRLF line ends is cut at its last blank line within the limit, as with LF: a cut at the
        limit itself would split the word there, and the index would not know it.
        """
        para = "lorem " * 49 + "lorem\r\n\r\n"
        body = "# CRLF\r\n"
        while len(body) + len(para) < CHUNK_CHARS - 100:
            body += para
        body += "x" * (CHUNK_CHARS - 4 - len(body)) + " migration " + "tail words\r\n\r\n" * 5
        self.assertEqual(body.index("migration"), CHUNK_CHARS - 3)  # across the limit: a cut there splits it
        data = body.encode("utf-8")
        pieces = [data[p[1] : p[1] + p[2]].decode("utf-8") for p in texts_.plan(body)]
        self.assertGreater(len(pieces), 1)
        self.assertTrue(all(x.endswith("\r\n\r\n") for x in pieces[:-1]))
        self.assertEqual(sum("migration" in x for x in pieces), 1)
        self.texts.write("/p/crlf.md", body, "doc")
        self.assertEqual(search(self.state.repository, '"migration"')["results"][0]["key"], "/p/crlf.md")


class SearchTest(_Depot):
    def setUp(self):
        super().setUp()
        with self.state.lock():
            Tracks(self.state, self.cfg).add("Поиск брифов")
        self.texts.write("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1")
        long = "# Отчёт\n\n" + "".join(f"## Раздел {i}\nкварцит в разделе {i}\n\n" for i in range(30))
        self.texts.write("rounds/r1/report.md", long, "round", owner="r1")

    def test_one_index_one_hit_per_text_and_its_key_and_version(self):
        r = search(self.state.repository, "кварцит")["results"]
        self.assertEqual([(x["ref"], x["type"], x["key"], x["version"]) for x in r], [("r1", "round",
                         "rounds/r1/report.md", 1)])  # fmt: skip
        self.assertIn("[кварцит]", r[0]["excerpt"])
        both = search(self.state.repository, "бриф")["results"]
        self.assertEqual({x["type"] for x in both}, {"track", "brief"})
        self.assertEqual([x["ref"] for x in search(self.state.repository, "бриф", kind="brief")["results"]],
                         ["tr-0001:1"])  # fmt: skip
        self.assertFalse([x for x in search(self.state.repository, "бриф", stage="sketch")["results"] if "key" in x])
        with self.state.repository.connection() as db:
            self.assertTrue(db.execute("SELECT min(id) >= ? FROM text_chunks", (CHUNK_BASE,)).fetchone()[0])
            self.assertGreater(db.execute("SELECT count(*) FROM text_chunks").fetchone()[0], 30)

    def test_pages_count_texts_not_chunks(self):
        for i in range(5):
            self.texts.write(f"/p/many-{i}.md", f"# M{i}\n\n" + "общее слово\n\n## Ещё\nобщее\n" * 3, "doc")
        first = search(self.state.repository, "общее", limit=3)["results"]
        rest = search(self.state.repository, "общее", limit=3, offset=3)["results"]
        keys = [x["key"] for x in first + rest]
        self.assertEqual(sorted(keys), [f"/p/many-{i}.md" for i in range(5)])

    def test_the_index_follows_the_versions_and_the_owner(self):
        self.assertTrue(search(self.state.repository, '"migration"')["results"])
        self.texts.write("/p/brief.md", BRIEF_V2, "brief", owner="tr-0001:1")
        self.assertFalse(search(self.state.repository, '"migration"')["results"])
        self.assertEqual(search(self.state.repository, '"upgrade"')["results"][0]["version"], 2)
        fts_ok(self.state.repository)
        self.texts.write("/p/brief.md", BRIEF_V2, "brief", owner="st-0042")  # the same bytes, another owner
        self.assertEqual(self.texts.head("/p/brief.md")["version"], 2)
        self.assertEqual(search(self.state.repository, '"st-0042"')["results"][0]["key"], "/p/brief.md")
        self.assertFalse(search(self.state.repository, '"tr-0001:1"', kind="brief")["results"])
        fts_ok(self.state.repository)

    def test_a_copy_is_a_text_of_its_own_over_the_one_body_and_one_hit_names_every_path(self):
        """The same bytes at another path: a head of its own (found by its path), no second body and no second chunk;
        the hit is the body's and names both paths, and the search finds it by the copy's owner and name as by the
        first's. An edit of one leaves the other's words in the index; the body no head shows any more leaves the
        index, and stays in the history.
        """
        body = "# Заметки\n\nхризолит у обоих\n\n## Ещё\nи здесь\n"
        self.texts.write("/p/a/notes.md", body, "file", owner="tr-0001-1")
        with self.state.repository.connection() as db:
            before = [db.execute(f"SELECT count(*) FROM {x}").fetchone()[0] for x in ("text_bodies", "text_chunks")]
        self.assertEqual(self.texts.write("/p/b/notes.md", body, "file", owner="tr-0002-1")["version"], 1)
        with self.state.repository.connection() as db:
            after = [db.execute(f"SELECT count(*) FROM {x}").fetchone()[0] for x in ("text_bodies", "text_chunks")]
        self.assertEqual(after, before)  # no body, no chunk more
        self.assertEqual(self.texts.read("/p/b/notes.md"), body)
        self.assertEqual(self.texts.find("tr-0002-1"), ["/p/b/notes.md"])
        hit = search(self.state.repository, "хризолит")["results"]
        self.assertEqual([(x["key"], x.get("keys")) for x in hit], [("/p/a/notes.md", ["/p/a/notes.md",
                         "/p/b/notes.md"])])  # fmt: skip
        both = ["/p/a/notes.md", "/p/b/notes.md"]
        for word in ('"tr-0001-1"', '"tr-0002-1"', "notes"):  # by either owner, by the name
            hits = {x["key"]: x.get("keys") for x in search(self.state.repository, word)["results"]}
            self.assertEqual(hits.get("/p/a/notes.md"), both, word)
        self.texts.write("/p/d/kopiya.md", body, "file", owner="tr-0004-1")  # a third, by another name
        self.assertEqual(search(self.state.repository, "kopiya")["results"][0]["keys"], [*both, "/p/d/kopiya.md"])
        fts_ok(self.state.repository)
        self.texts.write("/p/d/kopiya.md", "# Другое\n", "file", owner="tr-0004-1")  # it leaves the body
        self.assertFalse(search(self.state.repository, "kopiya хризолит")["results"])
        self.assertEqual(search(self.state.repository, "хризолит")["results"][0]["keys"], both)
        fts_ok(self.state.repository)
        self.texts.write("/p/a/notes.md", body.replace("хризолит", "аметист"), "file", owner="tr-0001-1")
        self.assertEqual([(x["key"], x.get("keys")) for x in search(self.state.repository, "хризолит")["results"]],
                         [("/p/b/notes.md", None)])  # the copy keeps its words  # fmt: skip
        self.assertEqual(search(self.state.repository, '"tr-0002-1"')["results"][0]["key"], "/p/b/notes.md")  # now its
        self.assertEqual(search(self.state.repository, "аметист")["results"][0]["key"], "/p/a/notes.md")
        fts_ok(self.state.repository)
        self.texts.write("/p/b/notes.md", body.replace("хризолит", "аметист"), "file", owner="tr-0002-1")
        self.assertFalse(search(self.state.repository, "хризолит")["results"])  # no head shows that body now
        self.assertEqual(len(search(self.state.repository, "аметист")["results"][0]["keys"]), 2)
        self.assertEqual(self.texts.read("/p/b/notes.md", 1), body)  # the history keeps it
        fts_ok(self.state.repository)
        self.texts.write("/p/c/new.md", "# Новое\n\nтопаз\n", "file", owner="tr-0003-1")
        self.texts.write("/p/a/notes.md", "# Новое\n\nтопаз\n", "file", owner="tr-0001-1")  # an older text takes it
        for owner in ('"tr-0001-1"', '"tr-0003-1"'):  # the body is found by both its heads' owners
            hits = {x["key"]: x.get("keys") for x in search(self.state.repository, owner)["results"]}
            self.assertEqual(hits.get("/p/a/notes.md"), ["/p/a/notes.md", "/p/c/new.md"], owner)
        fts_ok(self.state.repository)
        self.assertEqual(self.state.repository.check(), "ok")

    def test_words_by_their_beginning_unless_quoted_or_short(self):
        self.assertEqual(terms('бриф "Сверка с кодом" \'x y\''), [("бриф", False), ("Сверка с кодом", True),
                         ("x y", True)])  # fmt: skip
        self.assertEqual(expression('бриф "бриф" код'), '"бриф"* AND "бриф" AND "код"')
        self.assertEqual(expression("бриф", 0), '"бриф"')
        self.assertTrue(search(self.state.repository, "бриф", kind="brief")["results"])  # «брифы», «Бриф»
        self.assertTrue(search(self.state.repository, '"Сверка с кодом"')["results"])
        self.assertFalse(search(self.state.repository, '"брифы" "бриф"', kind="track")["results"])
        exact = {"search": {"prefix_min": 0}}
        self.assertFalse(search(self.state.repository, "брифо", cfg=exact)["results"])
        self.assertTrue(search(self.state.repository, "брифов", cfg=exact)["results"])
        with self.assertRaises(ValueError):
            search(self.state.repository, '""')

    def test_check_compares_the_chunks_and_rebuild_makes_them_anew(self):
        self.assertEqual(self.state.repository.check(), "ok")
        with self.state.repository.connection(write=True) as db:
            db.execute("UPDATE text_chunks SET length=length+1 WHERE n=1")
        with self.assertRaisesRegex(ValueError, "rebuild"):
            self.state.repository.check()
        rebuild(self.state.repository)
        self.assertEqual(self.state.repository.check(), "ok")
        fts_ok(self.state.repository)
        self.assertTrue(search(self.state.repository, "кварцит")["results"])

    def test_a_database_backup_keeps_the_texts_and_their_index(self):
        target = Path(self.dir) / "copy.sqlite3"
        self.state.repository.backup(target)
        copy = SQLiteRepository(target)
        self.assertEqual(search(copy, "кварцит"), search(self.state.repository, "кварцит"))
        self.assertEqual(Texts(copy).read("/p/brief.md"), BRIEF_V1)

    def test_libsql_keeps_the_texts_and_its_portable_backup_too(self):
        try:
            __import__("libsql")
        except ImportError:
            self.skipTest("optional libsql driver not installed")
        repo = RemoteRepository(str(Path(self.dir) / "libsql.db"))
        repo.initialize()
        with repo.connection() as db:  # born with the data step's mark, as a local depot is
            self.assertIsNotNone(db.execute("SELECT 1 FROM metadata WHERE key='data_step.texts'").fetchone())
        remote = Texts(repo)
        remote.write("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1")
        remote.write("/p/brief.md", BRIEF_V2, "brief", owner="tr-0001:1")
        self.assertEqual(search(repo, '"upgrade"')["results"][0]["key"], "/p/brief.md")
        self.assertFalse(search(repo, '"migration"')["results"])
        target = Path(self.dir) / "libsql-backup.sqlite3"
        repo.backup(target)
        local = SQLiteRepository(target)
        self.assertEqual(Texts(local).read("/p/brief.md", 1), BRIEF_V1)
        self.assertEqual(search(local, '"upgrade"')["results"][0]["key"], "/p/brief.md")
        self.assertEqual(local.check(), "ok")


class _Filled(_Depot):
    def fill(self):
        w = self.texts.write
        w("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1", by="tester")
        w("/p/brief.md", BRIEF_V2, "brief", owner="tr-0001:1", why="правка")
        w("/p/brief.md", BRIEF_V3, "brief", owner="tr-0001:1")
        w("rounds/r1/report.md", "# Отчёт\n\nкварцит\n", "round", owner="r1")
        w("/p/100%/note.txt", "no heading, no newline", "doc")
        w("/p/copy/brief.md", BRIEF_V3, "doc")  # a copy: its own head over the one body
        with self.state.lock():
            Tracks(self.state, self.cfg).add("одна тема")

    def all_versions(self, repo):
        t = Texts(repo)
        return {h["key"]: (h, [(v, t.read(h["key"], v["version"])) for v in t.versions(h["key"])]) for h in t.listing()}


class ExportTest(_Filled):
    def test_the_export_and_migrate_bring_every_version_back_byte_for_byte(self):
        self.fill()
        before = self.all_versions(self.state.repository)
        out = os.path.join(self.files, "export")
        said, _ = self.cli("db", "export", out)
        self.assertIn("4", said)
        with open(os.path.join(out, "texts", "%2F", "p", "brief.md"), "rb") as f:
            self.assertEqual(f.read(), BRIEF_V3.encode("utf-8"))  # the BOM, the CRLF, no newline at the end
        with open(os.path.join(out, "texts-versions", "%2F", "p", "brief.md", "0001"), "rb") as f:
            self.assertEqual(f.read(), BRIEF_V1.encode("utf-8"))
        self.assertTrue(os.path.isfile(os.path.join(out, "texts", "%2F", "p", "100%25", "note.txt")))
        self.assertTrue(os.path.isfile(os.path.join(out, "texts", "rounds", "r1", "report.md")))
        # The way back: the export's files in a new depot's top, then migrate.
        other = tempfile.mkdtemp(prefix="depot-texts-restore-")
        self.addCleanup(shutil.rmtree, other, True)
        shutil.copytree(out, other, dirs_exist_ok=True)
        st = State(other)
        self.assertTrue(migrate.pending(st))
        self.cli("tracks", root=other, rc=1)  # a reading waits
        said, _ = self.cli("migrate", root=other)
        self.assertIn("4", said)
        st = State(other)
        self.assertFalse(migrate.pending(st))
        heads = os.path.join(other, "texts.json")  # no git: the export's files stay where they were laid, named
        self.assertIn(t("migrate.stays", where=heads, why=t("migrate.stays_no_git")), said)
        self.assertTrue(os.path.exists(heads) and os.path.isdir(os.path.join(other, "texts")))
        said, _ = self.cli("migrate", root=other)
        self.assertNotIn(heads, said)  # copies the database holds the same: nothing to say
        self.assertEqual(self.all_versions(st.repository), before)
        self.assertEqual(st.repository.check(), "ok")
        fts_ok(st.repository)
        self.assertEqual(search(st.repository, "кварцит")["results"][0]["key"], "rounds/r1/report.md")
        with st.repository.snapshot(), self.state.repository.snapshot():
            self.assertEqual(list(texts_.export_items(st.repository)), list(texts_.export_items(self.state.repository)))

    def test_a_source_s_mtime_rides_the_export_and_an_unknown_one_is_no_change(self):
        """A text read from its source keeps the source's size and mtime; the export carries them, so the restored
        depot does not mark an unchanged source as changed; a head without an mtime is unknown, not changed, and sync
        reads its source and keeps the mtime.
        """
        path = self.file("notes/plan.md", BRIEF_V1)
        self.texts.import_file(path, "doc")
        self.assertEqual(self.texts.source_states(self.texts.listing()), {})
        out = os.path.join(self.files, "export")
        self.cli("db", "export", out)
        other = tempfile.mkdtemp(prefix="depot-texts-restore-")
        self.addCleanup(shutil.rmtree, other, True)
        shutil.copytree(out, other, dirs_exist_ok=True)
        self.cli("migrate", root=other)
        back = Texts(State(other).repository)
        self.assertEqual(back.head(path)["mtime"], os.stat(path).st_mtime_ns)
        self.assertEqual(back.source_states(back.listing()), {})  # as it was read: not changed
        with back.repo.connection(write=True) as db:
            db.execute("UPDATE texts SET mtime=NULL")
        self.assertEqual(back.source_states(back.listing()), {})  # unknown is no change
        r = back.sync()
        self.assertEqual((r["changed"], r["same"]), ([], 1))
        self.assertEqual(back.head(path)["mtime"], os.stat(path).st_mtime_ns)  # the read keeps it
        with open(path, "ab") as f:
            f.write(b"\r\nmore")
        self.assertEqual(back.source_states(back.listing()), {path: "changed"})

    def test_one_export_path_both_ways(self):
        self.assertEqual(texts_.export_path("/p/100%/a.md", 3, True), "texts/%2F/p/100%25/a.md")
        self.assertEqual(texts_.export_path("rounds/r1/x.md", 3, False), "texts-versions/rounds/r1/x.md/0003")
        self.assertEqual(len(texts_.export_path("a.md", 1, False).rsplit("/", 1)[1]), texts_.EXPORT_VERSION_DIGITS)

    def test_a_restore_laid_beside_a_database_is_a_copy_named_and_never_read(self):
        """The export's files laid beside a database that holds other texts: copies, never read or taken over the
        database's; migrate names each that differs in one line, and leaves it.
        """
        self.fill()
        out = os.path.join(self.files, "export")
        self.cli("db", "export", out)
        self.texts.write("rounds/r1/report.md", "# Отчёт\n\nдругое\n", "round", owner="r1")
        for name in ("texts.json", "texts", "texts-versions"):
            src = os.path.join(out, name)
            (shutil.copytree if os.path.isdir(src) else shutil.copy2)(src, os.path.join(self.dir, name))
        report = os.path.join(self.dir, "texts", "rounds", "r1", "report.md")
        with self.state.lock(database=False):
            lines, n = migrate.run(self.state, self.cfg)
        self.assertEqual(n, 0)
        self.assertIn(t("migrate.copy_differs", where=report, cmd=i18n.command("db export DIR")), lines)
        self.assertTrue(os.path.exists(report))
        self.assertEqual(self.texts.read("rounds/r1/report.md"), "# Отчёт\n\nдругое\n")
        self.assertFalse(migrate.pending(self.state))

    def test_the_push_export_writes_the_bodies_as_bytes_and_counts_the_versions(self):
        self.fill()
        before = push.db_writes(self.state)
        self.texts.write("rounds/r1/report.md", "# Отчёт\r\n\r\nновое\r\n", "round", owner="r1")
        self.assertEqual(push.db_writes(self.state), before + 1)
        folder = os.path.join(self.dir, "db-export")
        push.write_export(self.state, folder)
        with open(os.path.join(folder, "texts", "rounds", "r1", "report.md"), "rb") as f:
            self.assertEqual(f.read(), "# Отчёт\r\n\r\nновое\r\n".encode())
        self.assertEqual(push.write_export(self.state, folder)["changed"], 0)  # the same data, the same bytes


class OlderStorageTest(_Depot):
    def test_a_database_of_storage_schema_3_moves_to_4_through_its_export(self):
        """Storage schema 3 (before the texts): read, never written; migrate takes it through its export into a new
        database with the texts' tables (none yet) and one index, and keeps it beside.
        """
        with self.state.lock():
            Tracks(self.state, self.cfg).add("Поиск по старой базе")
        with contextlib.closing(sqlite3.connect(self.state.database_path)) as db, db:
            db.executescript(
                "DROP TABLE search_fts; DROP VIEW search_rows; DROP TABLE text_chunks; DROP TABLE text_versions; "
                "DROP TABLE texts; CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='entities', "
                "content_rowid='id', tokenize='unicode61'); INSERT INTO search_fts(search_fts) VALUES('rebuild'); "
                "PRAGMA user_version=3;"
            )
        st = State(self.dir)
        self.assertTrue(migrate.pending(st))
        self.cli("tracks", rc=1)  # a reading waits
        with self.assertRaisesRegex(ValueError, "migrate"):
            st.repository.write("tracks", {"tracks": []})
        said, _ = self.cli("migrate")
        self.assertIn(f"3 → {SCHEMA_VERSION}", said)
        self.assertTrue(os.path.exists(st.database_path + f"-schema-{migrate.SCHEMA}-storage-3"))
        st = State(self.dir)
        self.assertEqual(st.repository.stored_schema(), SCHEMA_VERSION)
        self.assertEqual(search(st.repository, "старой")["results"][0]["ref"], "tr-0001")
        self.assertEqual(Texts(st.repository).listing(), [])
        self.assertEqual(st.repository.check(), "ok")
        Texts(st.repository).write("/p/new.md", "# Новый\n", "doc")
        self.assertEqual(search(st.repository, "новый")["results"][0]["key"], "/p/new.md")


class Storage4Test(_Filled):
    def test_a_database_of_storage_schema_4_moves_to_5_with_every_version_and_copy(self):
        """Storage schema 4 kept each version's own body: read, never written; migrate takes it through its export
        (the versions' own bodies) into a database that keeps each body once, every version back byte for byte.
        """
        self.fill()
        before = self.all_versions(self.state.repository)
        with contextlib.closing(sqlite3.connect(self.state.database_path)) as db, db:
            db.executescript(
                "DROP TABLE search_fts; DROP VIEW search_rows; DROP TABLE text_chunks; "
                "CREATE TABLE v4 AS SELECT v.text_id,v.version,v.sha256,v.bytes,v.at,v.by,v.why,b.body "
                "FROM text_versions v JOIN text_bodies b ON b.sha256=v.sha256; "
                "DROP TABLE text_versions; DROP TABLE text_bodies; DROP INDEX texts_sha256; "
                "CREATE TABLE text_versions (text_id INTEGER NOT NULL REFERENCES texts(id), version INTEGER NOT NULL, "
                "sha256 TEXT NOT NULL, bytes INTEGER NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL, why TEXT, "
                "body TEXT NOT NULL, PRIMARY KEY(text_id, version)); "
                "INSERT INTO text_versions SELECT * FROM v4; DROP TABLE v4; "
                "CREATE TABLE text_chunks (id INTEGER PRIMARY KEY, text_id INTEGER NOT NULL, n INTEGER NOT NULL, "
                "start INTEGER NOT NULL, length INTEGER NOT NULL, title TEXT NOT NULL); "
                "CREATE VIRTUAL TABLE search_fts USING fts5(ref, title, body, content='entities', content_rowid='id', "
                "tokenize='unicode61'); INSERT INTO search_fts(search_fts) VALUES('rebuild'); PRAGMA user_version=4;"
            )
        st = State(self.dir)
        self.assertTrue(migrate.pending(st))
        said, _ = self.cli("migrate")
        self.assertIn(f"4 → {SCHEMA_VERSION}", said)
        st = State(self.dir)
        self.assertEqual(st.repository.stored_schema(), SCHEMA_VERSION)
        self.assertEqual(self.all_versions(st.repository), before)
        self.assertEqual(st.repository.check(), "ok")
        fts_ok(st.repository)
        with st.repository.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM text_bodies").fetchone()[0], 5)  # BRIEF_V3 once
        self.assertEqual(search(st.repository, '"Третий"')["results"][0]["keys"], ["/p/brief.md", "/p/copy/brief.md"])


class TextScanTest(_Depot):
    """The one gate of a new version (Texts.write) and the depot's scan (gates.scan): every writer — `texts put`,
    `texts sync`, a meeting, the depot's own writes — passes it before anything is written; sync's in one folder a run.
    """

    HIT = "zebra-quokka-private"

    def setUp(self):
        super().setUp()
        self.log = os.path.join(self.files, "scan.log")
        for k, v in {"FAKE_SCAN_HIT": self.HIT, "FAKE_SCAN_LOG": self.log}.items():
            self.addCleanup(self.restore, k, os.environ.get(k))
            os.environ[k] = v

    @staticmethod
    def restore(k, v):
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

    def scanned(self, **gates):
        fake = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_scan.py")
        self.gates = {"scan": fake, "scan_args": ["--root", "{dir}"], **gates}
        self.cfg["gates"].update(self.gates)
        self.texts = Texts(self.state.repository, self.cfg)

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(x) for x in f if x.strip()]

    def put(self, path, rc=0):
        return self.cli_with_cfg("texts", "put", path, "--kind", "doc", rc=rc)

    def cli_with_cfg(self, *argv, rc=0):
        sets = []
        for k, v in getattr(self, "gates", {}).items():
            sets += ["--set", f"gates.{k}={json.dumps(v) if not isinstance(v, str) else v}"]
        return self.cli(*sets, *argv, rc=rc)

    def test_a_found_text_is_refused_and_the_database_stays(self):
        self.scanned()
        bad = self.file("n/bad.md", f"# Title\nline with {self.HIT} inside\n")
        said, err = self.put(bad, rc=1)
        self.assertIn(bad, err)
        self.assertNotIn(self.HIT, said + err)  # the verdict only, never the finding
        self.assertEqual(self.texts.listing(), [])
        self.assertEqual(self.calls()[0]["files"], ["bad.md"])  # one folder, the one file

    def test_a_clean_text_gets_a_new_version(self):
        self.scanned()
        path = self.file("n/ok.md", "# Title\nfine\n")
        self.put(path)
        self.assertEqual(self.texts.head(path)["version"], 1)
        with open(path, "a") as f:
            f.write("more\n")
        self.put(path)
        self.assertEqual(self.texts.head(path)["version"], 2)
        with open(path, "a") as f:
            f.write(f"{self.HIT}\n")
        self.put(path, rc=1)
        self.assertEqual(self.texts.head(path)["version"], 2)  # the version before stays

    def test_a_scan_that_cannot_say_refuses_too(self):
        self.scanned()
        os.environ["FAKE_SCAN_RESULT"] = "crash"
        self.addCleanup(os.environ.pop, "FAKE_SCAN_RESULT", None)
        path = self.file("n/ok.md", "fine\n")
        _, err = self.put(path, rc=1)
        self.assertIn(path, err)
        self.assertEqual(self.texts.listing(), [])

    def test_no_scan_set_or_false_writes_as_before(self):
        for setting in (None, False):
            self.gates = {"scan": setting}
            self.cfg["gates"].update(self.gates)
            self.texts = Texts(self.state.repository, self.cfg)
            path = self.file(f"n/{setting}.md", f"{self.HIT}\n")
            self.put(path)
            self.assertEqual(self.texts.head(path)["version"], 1)
        self.assertEqual(self.calls(), [])

    def test_a_missing_scan_command_refuses(self):
        self.scanned(scan=os.path.join(self.files, "nowhere"))
        path = self.file("n/ok.md", "fine\n")
        self.put(path, rc=1)
        self.assertEqual(self.texts.listing(), [])

    def test_one_text_is_scanned_fast(self):
        import time

        self.scanned()
        path = self.file("n/ok.md", "fine\n")
        t0 = time.time()
        self.texts.import_file(path, "doc")
        self.assertLess(time.time() - t0, 0.5)

    def test_a_scan_out_of_time_refuses_and_writes_nothing(self):
        import time

        self.scanned(scan_timeout_s=1)
        os.environ["FAKE_SCAN_RESULT"] = "hang"
        self.addCleanup(os.environ.pop, "FAKE_SCAN_RESULT", None)
        path = self.file("n/ok.md", "fine\n")
        t0 = time.time()
        _, err = self.put(path, rc=1)
        self.assertLess(time.time() - t0, 10)  # stopped at the timeout, not at the scan's end
        self.assertIn(t("texts.scan_timeout", where=path), err)
        self.assertEqual(self.texts.listing(), [])
        with self.assertRaises(texts_.ScanRefused):
            self.texts.write("/x/a.md", "fine\n", "doc")
        self.assertIsNone(self.texts.head("/x/a.md"))

    def test_a_text_put_refused_is_refused_by_sync_too(self):
        self.scanned()
        path = self.file("n/plan.md", "# Plan\nfine\n")
        self.put(path)
        with open(path, "a") as f:
            f.write(f"{self.HIT}\n")
        self.put(path, rc=1)
        _, err = self.cli_with_cfg("texts", "sync", rc=1)
        self.assertIn(path, err)
        self.assertNotIn(self.HIT, err)
        self.assertEqual(self.texts.head(path)["version"], 1)  # the version before stays, none with the finding
        self.assertEqual(len(self.texts.versions(path)), 1)

    def test_sync_scans_one_folder_a_run_and_finds_the_text_it_holds(self):
        self.scanned()
        paths = [self.file(f"n/{name}.md", f"# {name}\n") for name in ("a", "b", "c", "d")]
        for p in paths:
            self.put(p)
        n = len(self.calls())
        for p in paths:
            with open(p, "a") as f:
                f.write("more\n")
        self.cli_with_cfg("texts", "sync")
        calls = self.calls()[n:]
        self.assertEqual(len(calls), 1)  # four new versions, one scan
        self.assertEqual(len(calls[0]["files"]), 4)
        self.assertEqual([self.texts.head(p)["version"] for p in paths], [2, 2, 2, 2])
        for p in paths:
            with open(p, "a") as f:
                f.write(f"{self.HIT}\n" if p == paths[2] else "again\n")
        _, err = self.cli_with_cfg("texts", "sync", rc=1)
        self.assertEqual(len(self.calls()[n + 1 :]), 5)  # the folder, its halves, the half's halves
        self.assertEqual([self.texts.head(p)["version"] for p in paths], [3, 3, 2, 3])
        self.assertIn(paths[2], err)
        self.assertNotIn(self.HIT, err)
        n = len(self.calls())
        self.cli_with_cfg("texts", "sync", rc=1)  # still held; the others as last read: one text scanned
        self.assertEqual([len(c["files"]) for c in self.calls()[n:]], [1])

    def test_a_meeting_and_the_depots_own_write_pass_the_same_gate(self):
        self.scanned()
        path = self.file("n/brief.md", "# Brief\nfine\n")
        self.texts.meet(path, "brief")  # no text of it yet: nothing to meet
        self.put(path)
        with open(path, "a") as f:
            f.write(f"{self.HIT}\n")
        head, err = self.texts.meet(path, "brief")
        self.assertIsInstance(err, texts_.ScanRefused)
        self.assertNotIn(self.HIT, str(err))
        self.assertEqual(head["version"], 1)  # the last version stays
        self.state.cfg = self.cfg  # as the command line gives it (configure_storage)
        place = os.path.join(self.dir, "rounds", "r1", "report.md")
        self.state.atomic_write(place, "# Report\nfine\n")
        self.assertEqual(self.texts.head("rounds/r1/report.md")["version"], 1)
        n = len(self.calls())
        self.state.atomic_write(place, "# Report\nfine\n")  # the same bytes: no new version, no scan
        self.assertEqual(len(self.calls()), n)
        with self.assertRaises(texts_.ScanRefused):
            self.state.atomic_write(place, f"# Report\n{self.HIT}\n")
        self.assertEqual(self.texts.head("rounds/r1/report.md")["version"], 1)


class TextsCliTest(_Depot):
    def test_put_show_log_list_and_sync(self):
        path = self.file("notes/plan.md", BRIEF_V1)
        bad = self.file("notes/pic.md", b"\xff\xfe\0")
        said, err = self.cli("texts", "put", path, bad, "--kind", "brief", "--owner", "tr-0001:1", rc=1)
        self.assertIn(path, said)
        self.assertIn(bad, err)
        out = io.BytesIO()
        with contextlib.redirect_stdout(io.TextIOWrapper(out, encoding="utf-8")) as w:
            main(["--state", self.dir, "texts", "show", path])
            w.flush()
        self.assertEqual(out.getvalue(), BRIEF_V1.encode("utf-8"))  # the bytes as kept
        self.assertIn(path, self.cli("texts")[0])
        listed = json.loads(self.cli("texts", "list", "--kind", "brief", "--json")[0])["texts"]
        self.assertEqual([(x["key"], x["version"], x["source_state"]) for x in listed], [(path, 1, None)])
        with open(path, "wb") as f:
            f.write(BRIEF_V2.encode("utf-8"))
        self.assertEqual(json.loads(self.cli("texts", "list", "--json")[0])["texts"][0]["source_state"], "changed")
        self.cli("texts", "sync", "--dry-run")
        self.assertEqual(self.texts.head(path)["version"], 1)  # a dry run writes nothing
        said, _ = self.cli("texts", "sync")
        self.assertIn(path, said)
        self.assertEqual(self.texts.head(path)["version"], 2)
        self.assertEqual(json.loads(self.cli("texts", "show", "tr-0001:1", "--version", "1", "--json")[0])["text"],
                         BRIEF_V1)  # fmt: skip
        self.assertEqual(len(json.loads(self.cli("texts", "log", path, "--json")[0])["versions"]), 2)
        with open(path, "wb") as f:
            f.write(b"\xff\xfe\0")
        _, err = self.cli("texts", "sync", rc=1)  # a source no longer a text: refused, exit 1, as `texts put`
        self.assertIn(path, err)
        self.assertEqual(self.texts.head(path)["version"], 2)  # its text stays as it was
        os.unlink(path)
        self.cli("texts", "sync")
        self.assertTrue(self.texts.head(path)["gone"])
        self.assertEqual(self.texts.read(path), BRIEF_V2)  # the text stays
        self.cli("texts", "show", "/nowhere.md", rc=1)
        said = self.cli("search", "бриф", "--type", "brief")[0]
        self.assertIn(f"{path} v2", said)

    def test_the_defaults_are_the_config_s(self):
        d = config.DEFAULTS
        self.assertEqual(texts_.settings(None), (d["texts"]["max_bytes"], tuple(d["texts"]["extensions"])))
        self.assertEqual(Texts(self.state.repository).max_bytes, d["texts"]["max_bytes"])
        word = "б" * d["search"]["prefix_min"]
        self.assertEqual(expression(word), f'"{word}"*')
        self.assertEqual(expression(word[1:]), f'"{word[1:]}"')

    def test_the_settings_are_checked(self):
        for setting in ("texts.max_bytes=0", 'texts.extensions=["md"]', "search.prefix_min=-1"):
            self.cli("--set", setting, "texts", rc=1)

    def test_api_text_serves_a_text_read_only(self):
        from test_web import Served

        self.texts.write("/p/brief.md", BRIEF_V1, "brief", owner="tr-0001:1")
        self.texts.write("/p/brief.md", BRIEF_V2, "brief", owner="tr-0001:1")
        web = Served(self.state, [])
        self.addCleanup(web.close)
        code, j = web.json("/api/text?key=/p/brief.md")
        self.assertEqual((code, j["version"], j["shown"], j["text"]), (200, 2, 2, BRIEF_V2))
        self.assertEqual(len(j["versions"]), 2)
        code, j = web.json("/api/text?key=/p/brief.md&version=1")
        self.assertEqual((code, j["text"]), (200, BRIEF_V1))
        self.assertEqual(web.json("/api/text?key=/p/none.md")[0], 404)
        self.assertEqual(web.json("/api/text?key=/p/brief.md&version=9")[0], 404)
        code, j = web.json("/api/search?q=%D0%B1%D1%80%D0%B8%D1%84&type=brief")
        self.assertEqual((code, j["results"][0]["key"]), (200, "/p/brief.md"))


if __name__ == "__main__":
    unittest.main()
