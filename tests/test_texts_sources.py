"""The texts the settings name: the rules, the web view's documents, the decisions, the table of defects, an order's
results, a brainstorm's topic and the text files of the cars' folders are texts of the database; one `texts sync` brings
them all, a reading never opens their files. Every name and text is made up.
"""

import json
import os
import unittest

from test_texts import _Depot

from depot2 import artifacts, push, textsrc
from depot2.storage.texts import EXPORT_SKIP_KINDS, Texts, export_items


class SourcesTest(_Depot):
    def setUp(self):
        super().setUp()
        self.files = os.path.realpath(self.files)  # the cars' folder is read by its real path (macOS: /private/var)
        self.docs = os.path.join(self.files, "docs")
        self.art = os.path.join(self.files, "cars")
        os.makedirs(self.art)
        self.file("docs/rules.md", "# Rules\n\nrun the tests\n")
        self.file("docs/guide/intro.md", "# Intro\n")
        self.file("docs/node_modules/x.md", "# no\n")
        self.file("docs/pic.png", b"\x89PNG\0")
        self.file("outside/secret.md", "# secret\n")
        os.symlink(os.path.join(self.files, "outside", "secret.md"), os.path.join(self.docs, "link.md"))
        self.bugs = self.file("BUGS.md", "| id | who |\n|---|---|\n| b1 | x |\n")
        self.file("decisions/2026-01-01.md", "# old\n")
        self.file("decisions/2026-02-01.md", "# newest\n")
        self.file("cars/tr-0001-1/notes.md", "# notes\n")
        self.file("cars/tr-0001-1/raw/run.log.txt", "log\n")
        self.file("cars/tr-0001-1/shot.png", b"\x89PNG\0")
        self.file("cars/tr-0001-1/node_modules/y.md", "# no\n")
        self.file("cars/tr-0002-1/other.md", "# other\n")
        self.cfg.update(
            rules={"files": [os.path.join(self.docs, "rules.md")]},
            web={"docs": {"dirs": [self.docs], "base": self.docs}},
            repair={"bugs": self.bugs},
            artifacts={"dir": self.art},
        )
        self.cfg["bundle"] = dict(
            self.cfg.get("bundle") or {}, decisions_glob=os.path.join(self.files, "decisions/*.md")
        )

    def keys(self, kind=None):
        return {os.path.relpath(h["key"], self.files): h["kind"] for h in self.texts.listing(kind)}

    def test_one_sync_takes_every_source_by_its_kind(self):
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(r["refused"], [])
        self.assertEqual(
            self.keys(),
            {
                "docs/rules.md": "rule",  # a rule stays a rule where the documents' walk meets it too
                "docs/guide/intro.md": "doc",
                "BUGS.md": "bugs",
                "decisions/2026-01-01.md": "decisions",  # every file the mask names: the older one too,
                "decisions/2026-02-01.md": "decisions",  # not only the newest a round reads
                "cars/tr-0001-1/notes.md": "file",
                "cars/tr-0001-1/raw/run.log.txt": "file",
                "cars/tr-0002-1/other.md": "file",
            },
        )
        self.assertEqual(self.texts.head(os.path.join(self.art, "tr-0002-1", "other.md"))["owner"], "tr-0002-1")
        again = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((again["changed"], again["same"]), ([], 8))  # the second one reads nothing

    def test_a_car_file_over_the_limit_stays_a_file_without_a_refusal(self):
        self.file("cars/tr-0002-1/big.txt", "x" * 100)
        self.cfg["texts"] = {"max_bytes": 64, "extensions": [".md", ".txt"]}
        r = Texts(self.state.repository, self.cfg).sync(artifacts.text_sources(self.cfg, "tr-0002-1"))
        self.assertEqual((r["refused"], r["kept"]), ([], 1))  # counted, not refused
        self.assertEqual(list(self.keys()), ["cars/tr-0002-1/other.md"])

    def test_a_copy_in_another_folder_is_a_text_of_its_own_over_the_one_body(self):
        copy = self.file("cars/tr-0002-1/copy.md", "# notes\n")  # the bytes of tr-0001-1/notes.md
        r = self.texts.sync(textsrc.sources(self.state, self.cfg), dry_run=True)
        self.assertIn(copy, r["changed"])  # a dry run says it as it would be: a new text
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertIn(copy, r["changed"])
        self.assertEqual(self.texts.head(copy)["owner"], "tr-0002-1")
        with self.state.repository.connection() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM text_bodies WHERE body='# notes\n'").fetchone()[0], 1)
        again = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((again["changed"], again["same"]), ([], 9))  # the copy is not read again either
        self.write_config()
        said, _ = self.cli("texts", "show", copy)
        self.assertEqual(said, "# notes\n")
        j = artifacts.files(self.state, self.cfg, "tr-0002-1", folder_only=True)["folders"][0]
        self.assertEqual({e["name"]: e["text"] for e in j["entries"]}, {"copy.md": True, "other.md": True})

    def test_the_documents_walk_takes_the_texts_extensions_and_the_web_serves_the_markdown(self):
        from depot2 import webui

        self.file("docs/notes.txt", "plain notes\n")
        self.file("docs/guide/long.markdown", "# Long\n")
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(self.keys("doc"), {"docs/guide/intro.md": "doc", "docs/notes.txt": "doc",
                         "docs/guide/long.markdown": "doc"})  # fmt: skip
        self.assertIsNone(webui.url_doc("notes.txt", (self.docs,), self.docs))  # in the database, not served

    def test_a_markdown_over_the_limit_is_said_to_stay_a_file(self):
        from depot2 import rules, webui

        self.file("docs/rules.md", "# Rules\n" + "x" * 100)
        self.file("docs/big.md", "# Big\n" + "x" * 100)
        self.cfg["texts"] = {"max_bytes": 64, "extensions": [".md"]}
        Texts(self.state.repository, self.cfg).sync(textsrc.sources(self.state, self.cfg))
        why = rules.listing(self.state, self.cfg, (self.docs,), self.docs)["files"][0]["why"]
        self.assertIn("texts.max_bytes", why)
        self.assertNotIn("texts sync", why)
        key = webui.url_doc("big.md", (self.docs,), self.docs)
        self.assertIsNone(textsrc.stored(self.state, self.cfg, key))
        self.assertIn("texts.max_bytes", textsrc.not_imported(key, 64))  # what /api/doc says for it
        self.assertIn("texts sync", textsrc.not_imported(os.path.join(self.docs, "guide", "intro.md"), 64))

    def test_a_big_and_a_not_utf8_file_of_a_car_are_counted_and_sync_exits_0(self):
        self.file("cars/tr-0002-1/big.md", "x" * 100)
        self.file("cars/tr-0002-1/latin.md", b"caf\xe9\n")
        self.cfg["texts"] = {"max_bytes": 64, "extensions": [".md", ".txt"]}
        self.write_config()
        said, _ = self.cli("texts", "sync")  # exits 0
        self.assertRegex(said, r"(2 files that are no text|не текст \(остались файлами\) 2)")
        self.assertNotIn("cars/tr-0002-1/big.md", self.keys())

    def test_a_walked_folder_never_takes_a_text_of_another_kind(self):
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        key = os.path.join(self.docs, "rules.md")
        self.assertEqual(self.texts.head(key)["kind"], "rule")
        self.texts.sync([(key, "doc", None)])  # an explicit source says its kind; the walk alone does not
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(self.texts.head(key)["kind"], "rule")

    def test_the_web_view_and_the_rules_read_the_database_not_the_files(self):
        from depot2 import rules, webui

        rule = os.path.join(self.docs, "rules.md")
        j = rules.listing(self.state, self.cfg, (self.docs,), self.docs)
        self.assertFalse(j["files"][0]["shown"])  # not imported yet: says which command brings it
        self.assertIn("texts sync", j["files"][0]["why"])
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        os.unlink(rule)  # the file may go: the text stays
        j = rules.listing(self.state, self.cfg, (self.docs,), self.docs)
        self.assertEqual((j["files"][0]["shown"], j["files"][0]["title"]), (True, "Rules"))
        key = webui.url_doc("guide/intro.md", (self.docs,), self.docs)
        self.assertEqual(textsrc.stored(self.state, self.cfg, key), "# Intro\n")
        self.assertIsNone(webui.url_doc("../outside/secret.md", (self.docs,), self.docs))
        self.assertIsNone(webui.url_doc("link.md", (self.docs,), self.docs))  # a link out of the dirs is not served

    def test_a_run_s_folder_enters_when_it_closes_without_touching_the_others(self):
        r = artifacts.import_folder(self.state, self.cfg, "tr-0001-1")
        self.assertEqual(len(r["changed"]), 2)
        self.assertEqual(set(self.keys()), {"cars/tr-0001-1/notes.md", "cars/tr-0001-1/raw/run.log.txt"})
        self.file("cars/tr-0001-1/notes.md", "# notes\nmore\n")
        artifacts.import_folder(self.state, self.cfg, "tr-0001-1")
        self.assertEqual(self.texts.head(os.path.join(self.art, "tr-0001-1", "notes.md"))["version"], 2)
        self.assertEqual(
            os.listdir(os.path.join(self.art, "tr-0001-1")).count("notes.md"), 1
        )  # the folder is as it was

    def test_the_folders_listing_says_which_files_are_in_the_database(self):
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        j = artifacts.files(self.state, self.cfg, "tr-0001-1", folder_only=True)
        f = j["folders"][0]
        self.assertEqual(f["texts"], 2)
        self.assertEqual(
            {e["name"]: e["text"] for e in f["entries"]},
            {"notes.md": True, "raw/run.log.txt": True, "shot.png": False, "node_modules/y.md": False},
        )
        self.assertEqual(
            {x["folder"]: x["texts"] for x in artifacts.listing(self.state, self.cfg)["folders"]}["tr-0002-1"], 1
        )

    def test_the_folders_listing_marks_a_text_of_any_kind_as_in_the_database(self):
        brief = self.file("cars/tr-0001-1/brief.md", "# brief\n")
        self.texts.import_file(brief, "brief")  # a stronger kind: the walk keeps it a brief
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(self.texts.head(brief)["kind"], "brief")
        f = artifacts.files(self.state, self.cfg, "tr-0001-1", folder_only=True)["folders"][0]
        self.assertEqual((f["texts"], {e["name"]: e["text"] for e in f["entries"]}["brief.md"]), (3, True))
        self.assertEqual(
            {x["folder"]: x["texts"] for x in artifacts.listing(self.state, self.cfg)["folders"]}["tr-0001-1"], 3
        )

    def test_a_file_whose_name_no_key_may_hold_is_named_and_the_others_go_on(self):
        bad = self.file("cars/tr-0002-1/two\nlines.md", "# bad\n")
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual([k for k, _ in r["refused"]], [bad])
        self.assertIn("cars/tr-0002-1/other.md", self.keys())  # the folder's other file is taken
        self.assertEqual(artifacts.import_folder(self.state, self.cfg, "tr-0002-1")["refused"][0][0], bad)
        self.write_config()
        _, err = self.cli("texts", "sync", rc=1)
        self.assertIn("two\\nlines.md", err)  # named on one line
        self.assertEqual(len(err.strip().splitlines()), 1)
        os.unlink(bad)
        was = self.file("cars/tr-0002-1/s.md", "# a file\n")
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        os.unlink(was)
        below = self.file("cars/tr-0002-1/s.md/n.md", "# now a folder\n")  # its key: below another text's
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual([k for k, _ in r["refused"]], [below])

    def test_the_git_export_leaves_the_cars_files_out_and_the_snapshot_export_keeps_them(self):
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        every = {p for p, _ in export_items(self.state.repository)}
        git = {p for p, _ in export_items(self.state.repository, EXPORT_SKIP_KINDS)}
        self.assertTrue(any("cars" in p for p in every))
        self.assertFalse(any("cars" in p for p in git))
        self.assertTrue(any("rules.md" in p for p in git))
        self.assertIn("file", push.EXPORT_SKIP_KINDS)

    def write_config(self):
        self.cfg_file = os.path.join(self.dir, "config.json")
        with open(self.cfg_file, "w") as f:
            json.dump({k: self.cfg[k] for k in ("rules", "web", "repair", "artifacts", "texts") if k in self.cfg}, f)

    def test_cli_sync_dry_run_and_the_unreadable_are_said(self):
        self.write_config()
        said, _ = self.cli("texts", "sync", "--dry-run")
        self.assertEqual(self.texts.listing(), [])  # nothing written
        self.assertIn("rules.md", said)
        said, _ = self.cli("texts", "sync")
        self.assertIn("BUGS.md", said)
        self.assertEqual(
            self.keys("file").keys(),
            {"cars/tr-0001-1/notes.md", "cars/tr-0001-1/raw/run.log.txt", "cars/tr-0002-1/other.md"},
        )

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads any file")
    def test_an_unreadable_named_file_is_refused_and_one_of_a_walked_folder_stays_a_file(self):
        self.write_config()
        self.cli("texts", "sync")
        named, walked = self.bugs, self.file("cars/tr-0002-1/locked.md", "# locked\n")
        for p in (named, walked):
            os.chmod(p, 0)
            self.addCleanup(os.chmod, p, 0o644)
        os.utime(named, (1, 1))  # another mtime: the sync reads it again
        said, err = self.cli("texts", "sync", rc=1)
        self.assertIn("BUGS.md", err)
        self.assertNotIn("locked.md", err)
        self.assertRegex(said, r"(1 files that are no text|не текст \(остались файлами\) 1)")


class TopicAndInputTest(_Depot):
    def test_a_topic_outside_the_depot_is_a_text_too_with_no_file_and_no_source(self):
        from depot2 import bundle, characters, extras

        cfg = dict(self.cfg, brainstorm=dict(self.cfg["brainstorm"], topics_dir=os.path.join(self.files, "topics")))
        entry = {"id": "bs-0002", "round": "r1", "initiator": characters.IDS[0], "topic": "Outside", "why": "w",
                 "questions": ["a?", "b?", "c?"]}  # fmt: skip
        path = extras.write_topic(self.state, cfg, entry, "f")
        self.assertFalse(os.path.exists(path))
        head = self.texts.head(path)
        self.assertEqual((head["kind"], head["source"]), ("topic", None))
        self.assertEqual(extras.write_topic(self.state, cfg, entry, "f"), path.replace(".md", "-2.md"))
        self.assertIn("Outside", bundle.build("discuss", cfg, path, state=self.state).text(10000))
        self.assertEqual(self.texts.sync()["gone"], [])  # nothing on the disk to miss

    def test_a_topic_in_the_depot_is_a_text_with_no_file_and_a_round_reads_it_by_its_key(self):
        from depot2 import bundle, characters, extras

        cfg = dict(self.cfg, brainstorm=dict(self.cfg["brainstorm"], topics_dir=os.path.join(self.dir, "topics")))
        entry = {
            "id": "bs-0001",
            "round": "r1",
            "initiator": characters.IDS[0],
            "topic": "Offline first",
            "why": "w",
            "questions": ["a?", "b?", "c?"],
        }
        key = extras.write_topic(self.state, cfg, entry, "f")  # its key: the place in the depot's own folder
        self.assertFalse(os.path.exists(os.path.join(self.dir, key)))
        self.assertEqual(key, "topics/" + os.path.basename(key))
        self.assertEqual(self.texts.head(key)["kind"], "topic")
        self.assertEqual(extras.write_topic(self.state, cfg, entry, "f"), key.replace(".md", "-2.md"))  # a name taken
        b = bundle.build("discuss", cfg, key, state=self.state)
        self.assertIn("Offline first", b.text(10000))

    def test_a_round_s_input_enters_the_database_when_the_round_takes_it(self):
        from depot2 import bundle

        path = self.file("in/ballot.md", "# Ballot\n\n### B1. One\n\nWhat?\n")
        bundle.build("ballot", self.cfg, path, state=self.state)
        self.assertEqual(self.texts.head(path)["kind"], "input")
        os.unlink(path)
        self.assertEqual(
            bundle.build("ballot", self.cfg, path, state=self.state).points[0]["id"], "B1"
        )  # the text stays
