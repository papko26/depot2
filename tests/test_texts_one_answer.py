"""One answer per question of the texts: every caller of a question answers the same for the same input.

- A key and its file: a brief born in the depot (a topic, a round's report, an order's result) is found by every
  reader — the gates, the locomotive, the web view, `agents start`, `texts show`, `texts sync` — from a folder that is
  not the depot's, and a file of the same name below that folder is never taken for it.
- What is handed on: a rule with no file, or one that is no text now, is handed on as a brief is — the last version the
  database holds, the one phrase saying so; the Rules tab shows the same version.
- What is a document: Markdown left out of texts.extensions is no document for the web view, the rules or `texts sync`.
- The words: a file that cannot be looked at is named and the rest go on; it is not called gone.
- A text's kind: two sources name one file — a brief in its run's folder, a brief a round takes as its input — and the
  text keeps the stronger kind (kind_of) whoever writes last: the run's end, `texts sync`, the round.
- An extension: `X.MD` is Markdown for the documents' walk, the web view's /api/doc and the Rules tab alike.
- A text's owner goes with its kind (kind_of, decided in Texts.write alone): a brief edited in its run's folder stays its
  car's when the run closes, and the next start hands the edit on.
- `texts put`: its key by typed_key from the word as typed (a path from the current folder, `depot:<place>` a place
  of the depot's own), its file by source_of with the head — what it writes `texts show` finds by the word it prints;
  a text born in the depot keeps no source; no kind born in the depot is put.
- A body's copies: the strongest kind names the search's hit (rank, kind_of's order), and the words of `db check` name
  the same copy (copies: the heads that show it now).
- A document's dir: compared by its real path (_within), a link back up inside the dirs stays a loop.
- The last version: one phrase (texts.last_version) for every reader, no file there included.
- The paths the records name (textsrc.named): `texts sync` and `migrate` take each by its record's kind; a topic or an
  order's result left as a file by a depot2 of before is born in the depot — one kind, no source, whoever meets it.
- Why a path is not shown: one set of words (rules.not_shown) for the Rules tab, /api/doc and /api/brief.
- A round's decisions file: a field of its record (`decisions`), never a line of its `sources` taken by its form (a
  command typed from `/`); a record of before gets it once, in migrate's step `tree`.
- The topics folder: one source, whole; a file a person put there comes in as a document, a brainstorm's stays a topic.
- A text's title: one rule (title_of, on its head) for the Rules tab and a ballot's title.
- The command that shows a text: one (briefs.show_command), an order's result's too.
- A word typed: the one rule (typed_key) says which text it names — a path from the current folder (one with no
  slash, one shaped as a place of the depot's own too), `depot:<place>` a place; a key a record keeps is never a path
  again (kept_key): a relative path typed where its file is reads that file, as before.
- Born in the depot: one answer (born) — a file a person named as a round's or a team-stack item's input keeps its
  source whatever the item's kind, and its edit comes in.
- The documents' walk through a link never enters node_modules or a dot-folder, as it never does without one.
- A round's decisions file of before is named by the mask alone, so a file since gone is named too.

Every name and text is made up.
"""

import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest import mock

from helpers import BALLOT, TempState
from test_agents import AgentsBase
from test_round import FakeRunner
from test_texts import _Depot
from test_web import Served

from depot2 import briefs, bundle, config, extras, gates, i18n, locomotive, migrate, rules, textsrc, webui
from depot2.catalogs import en
from depot2.characters import IDS
from depot2.cli import main
from depot2.i18n import t
from depot2.principles import Principles
from depot2.prompts import KIND_LABELS
from depot2.round import round_ids, run_round
from depot2.stack import Stack, round_title
from depot2.storage.search import search
from depot2.storage.texts import (
    BORN_KINDS,
    DECISIONS_KIND,
    EXPORT_SKIP_KINDS,
    FILE_KIND,
    RESULT_KIND,
    ROUND_KIND,
    STEP_TEXTS,
    STEP_TREE,
    Texts,
    _key_of_body,
    born,
    copies,
    export_items,
    export_name,
    kept_key,
    key_of,
    kind_of,
    settings,
    shown_key,
    source_of,
    typed_key,
)
from depot2.tracks import Tracks
from depot2.tstack import TeamStack

BORN = "# Born in the depot\n\n## tr-0001:1\n\nWhat the car does.\n\n## Сверка с кодом\n\n## Проверка по принципам\n"


class _Elsewhere:
    """The test runs from a folder that is not the depot's, which holds files named as the depot's own texts are."""

    def elsewhere(self):
        self.cwd = tempfile.mkdtemp(prefix="depot2-elsewhere-")
        self.addCleanup(shutil.rmtree, self.cwd, True)
        back = os.getcwd()
        os.chdir(self.cwd)
        self.addCleanup(os.chdir, back)

    def trap(self, key):
        """A file below the current folder at the depot place `key`: never the text the key names."""
        path = os.path.join(self.cwd, key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("# WRONG\n")


class BornBriefTest(_Elsewhere, AgentsBase):
    def setUp(self):
        super().setUp()
        self.elsewhere()
        self.docs = tempfile.mkdtemp(prefix="depot2-one-answer-docs-")
        self.addCleanup(shutil.rmtree, self.docs, True)

    def born(self, kind):
        """The full path of a text the depot writes at its place, of `kind`, and its key (relative)."""
        state, cfg = self.t.state, self.t.cfg
        if kind == "topic":
            cfg["brainstorm"]["topics_dir"] = os.path.join(self.t.dir, "topics")
            entry = {"id": "bs-0001", "round": "r1", "initiator": IDS[0], "topic": "Born", "why": "w",
                     "questions": ["a?", "b?", "c?"]}  # fmt: skip
            key = extras.write_topic(state, cfg, entry, "f")  # its key: the record keeps it
            path = os.path.join(self.t.dir, key)
            state.texts.write(key, BORN, "topic", by="test")  # its words, as the brief's
        else:
            key = "rounds/r-0001/report.md" if kind == "report" else "orders/ord-0001/result.md"
            state.texts.write(key, BORN, ROUND_KIND if kind == "report" else RESULT_KIND, by="test")
            path = os.path.join(self.t.dir, key)
        self.assertFalse(os.path.isabs(key))
        self.assertIsNone(source_of(key))
        return path, key, state.texts.head(key)["version"]

    def every_reader_finds(self, kind):
        path, key, v = self.born(kind)
        self.trap(key)
        rc, out, err = self.team("tracks", "car", "set", "tr-0001:1", "--brief", path)
        self.assertEqual(rc, 0, err)
        self.assertIn(t("briefs.same", path="depot:" + key, version=v), out)  # met: the database's alone, its version
        c = self.car("tr-0001:1")
        self.assertEqual(c["brief"], key)  # the record keeps the key
        state = self.t.state
        # the readers of the database: the same text, whatever the current folder holds
        self.assertEqual(briefs.read(state, key), BORN)
        self.assertEqual(briefs.head(state, key)["version"], v)
        stack, tracks = Stack(state, self.t.cfg), Tracks(state, self.t.cfg)
        self.assertEqual(gates.dor_unmet(stack, tracks, car=c, items=("brief",)), [])  # the gate
        self.assertTrue(locomotive.section_named(state, key, ["tr-0001:1"]))  # the locomotive's reader
        self.assertEqual(self.team("texts", "show", "tr-0001:1")[1].rstrip("\n"), BORN.rstrip("\n"))
        web = Served(state, [], read_dirs=(self.docs,), doc_base=self.docs, docs_base=self.docs)
        try:
            code, j = web.json("/api/brief/tr-0001%3A1")
        finally:
            web.close()
        self.assertEqual((code, j.get("text"), j.get("version")), (200, BORN, v), j)
        # the hand-over meets it the one way (no file: the database's alone) and names its version
        lines = self.team("agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.5")[1].splitlines()
        self.assertIn(t("cli.agent_brief", cmd=briefs.show_command("tr-0001:1", v), version=v), lines)
        # `texts sync`: nothing to meet, nothing refused, the file below the current folder never taken
        rc, _, err = self.team("texts", "sync")
        self.assertEqual(rc, 0, err)
        self.assertEqual(Texts(state.repository, self.t.cfg).head(key)["version"], v)
        here = (self.cwd, os.path.realpath(self.cwd))  # macOS: /var is /private/var
        self.assertEqual([h["key"] for h in state.texts.listing() if h["key"].startswith(here)], [])
        self.assertEqual(briefs.read(state, key), BORN)

    def test_a_topic_as_a_brief(self):
        self.every_reader_finds("topic")

    def test_a_round_s_report_as_a_brief(self):
        self.every_reader_finds("report")

    def test_an_order_s_result_as_a_brief(self):
        self.every_reader_finds("result")

    def test_a_born_key_with_no_text_says_so_not_no_file(self):
        self.trap("topics/none.md")
        words = textsrc.not_imported("topics/none.md", 1000)
        self.assertEqual(words, t("texts.no_text", path="depot:topics/none.md"))  # as a person types it
        self.assertIsNone(briefs.read(self.t.state, "topics/none.md"))


class RuleAsBriefTest(AgentsBase):
    """A rule and a brief met the one way (Texts.meet) by `agents start`."""

    def setUp(self):
        super().setUp()
        self.docs = tempfile.mkdtemp(prefix="depot2-one-answer-rules-")
        self.addCleanup(shutil.rmtree, self.docs, True)
        self.rule = os.path.join(self.docs, "builders.md")
        with open(self.rule, "w", encoding="utf-8") as f:
            f.write("# Builders\n\nrun the tests\n")
        self.sets = [
            "--set",
            "rules.files=" + json.dumps([self.rule]),
            "--set",
            "web.docs.dirs=" + json.dumps([self.docs]),
        ]
        self.t.cfg["rules"] = {"files": [self.rule]}
        self.t.cfg["web"]["docs"] = {"dirs": [self.docs], "base": self.docs}

    def start(self, ref):
        rc, out, err = self.team(*self.sets, "agents", "start", ref, "--role", "build", "--usage", "0.5")
        self.assertEqual(rc, 0, err)
        return out.splitlines()

    def given(self, lines):
        """(the brief's line, the rules' line) of a start."""
        rule = t("cli.agent_rules", items=t("cli.agent_rule_item", cmd=briefs.show_command(self.rule, 1), version=1))
        return (t("cli.agent_brief", cmd=briefs.show_command("tr-0001:2", 1), version=1) in lines, rule in lines)

    def test_no_file_and_no_text_now_hand_on_the_last_version_as_a_brief_s(self):
        self.assertIn(t("cli.agent_rules", items=t("cli.agent_rule_item", cmd=briefs.show_command(self.rule, 1),
                                                   version=1)), self.start("tr-0001:1"))  # fmt: skip
        os.unlink(self.rule)
        os.unlink(self.brief)
        lines = self.start("tr-0001:2")
        self.assertEqual(self.given(lines), (True, True))  # no file: the last version, for both, the one phrase
        gone = [t("texts.last_version", why=t("texts.missing", where=p)) for p in (self.brief, self.rule)]
        self.assertEqual(sorted(x for x in lines if x.startswith("⚠")), sorted("⚠ " + w for w in gone))
        shown = rules.listing(self.t.state, self.t.cfg)["files"][0]  # the Rules tab: the same version
        self.assertEqual((shown["shown"], shown["text"]), (True, "# Builders\n\nrun the tests\n"))
        self.assertEqual(self.agents().get("ag-0002")["rules"], [self.rule])
        for path in (self.rule, self.brief):
            with open(path, "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n\0\0")
        self.assertEqual(self.team("agents", "stop", "ag-0002", "--why", "again")[0], 0)
        lines = self.start("tr-0001:2")
        self.assertEqual(self.given(lines), (True, True))  # no text now: the last version, for both, with the words
        why = t("texts.not_utf8", where=self.rule)
        self.assertIn("⚠ " + t("texts.last_version", why=why), lines)  # the one phrase, for both
        self.assertIn("⚠ " + t("texts.last_version", why=t("texts.not_utf8", where=self.brief)), lines)
        shown = rules.listing(self.t.state, self.t.cfg)["files"][0]
        self.assertEqual((shown["shown"], shown["text"]), (True, "# Builders\n\nrun the tests\n"))

    def test_a_rule_never_in_the_database_says_why_in_the_one_set_of_words(self):
        os.unlink(self.rule)
        lines = self.start("tr-0001:1")
        why = textsrc.not_imported(self.rule, 1000)
        self.assertEqual(why, t("texts.missing", where=self.rule))
        self.assertIn("⚠ " + t("cli.agent_rule_not", path=self.rule, why=why), lines)
        self.assertEqual(rules.listing(self.t.state, self.t.cfg)["files"][0]["why"], why)  # the Rules tab: the same


class MarkdownLeftOutTest(_Depot):
    """texts.extensions without .md: no document is Markdown, for the web view, the rules and `texts sync` alike."""

    def setUp(self):
        super().setUp()
        self.docs = os.path.join(os.path.realpath(self.files), "docs")
        self.rule = self.file("docs/rules.md", "# Rules\n")
        self.file("docs/guide.md", "# Guide\n")
        self.file("docs/notes.txt", "notes\n")
        self.notes = os.path.join(self.docs, "notes.txt")  # its key: the walk's real path (macOS: /private/var)
        self.cfg.update(rules={"files": [self.rule]}, web={"docs": {"dirs": [self.docs], "base": self.docs}},
                        texts={"max_bytes": 1000, "extensions": [".txt"]})  # fmt: skip
        self.docs_exts = (".txt",)

    def test_no_markdown_is_a_document_anywhere(self):
        self.assertEqual(textsrc.served_extensions(self.docs_exts), ())
        self.assertEqual(textsrc.served_extensions((".md", ".txt")), (".md",))
        self.assertEqual([p for p, *_ in textsrc.documents(self.cfg)], [os.path.join(self.docs, "notes.txt")])
        self.assertIsNone(webui.url_doc("guide.md", (self.docs,), self.docs, self.docs_exts))
        self.assertIsNone(webui.served_md(self.rule, (self.docs,), self.docs, self.docs_exts))
        self.assertIsNotNone(webui.url_doc("guide.md", (self.docs,), self.docs, (".md",)))  # with .md: served
        words = t("rules.not_walked", ext=".md")
        self.assertEqual(rules.named(self.cfg), ([], [(self.rule, words)]))
        self.assertEqual(rules.listing(self.state, self.cfg)["files"][0]["why"], words)
        self.assertEqual(rules.sources(self.cfg), [])
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((r["refused"], [h["key"] for h in self.texts.listing()]), ([], [self.notes]))
        sets = ["web.docs.dirs=" + json.dumps([self.docs]), "web.docs.base=" + self.docs, 'texts.extensions=[".txt"]']
        web = Served(self.state, sets)
        try:
            code, j = web.json("/api/doc?path=guide.md")
        finally:
            web.close()
        why = t("rules.not_walked", ext=".md")  # the setting is named, as the Rules tab names it
        self.assertEqual((code, j["error"]), (404, t("webui.file_not_served", path="guide.md", why=why)))


class UnreadableTest(_Depot):
    @unittest.skipIf(os.geteuid() == 0, "root looks at every file")
    def test_a_file_that_cannot_be_looked_at_is_named_the_rest_go_on_and_it_is_not_gone(self):
        locked = self.file("locked/rule.md", "# locked\n")
        other = self.file("open/rule.md", "# open\n")
        self.texts.import_file(locked, "rule")
        folder = os.path.dirname(locked)
        os.chmod(folder, 0)
        self.addCleanup(os.chmod, folder, 0o755)
        r = self.texts.sync([(locked, "rule", None), (other, "rule", None)])
        self.assertEqual([k for k, _ in r["refused"]], [locked])
        self.assertTrue(r["refused"][0][1].startswith(locked + ": "), r["refused"])
        self.assertEqual((r["changed"], r["gone"]), ([other], []))
        self.assertEqual(self.texts.source_states(self.texts.listing()), {locked: "unreadable"})
        out = self.cli("texts", "list")[0]
        self.assertIn(t("cli.texts_unreadable"), out)
        self.assertNotIn(t("cli.texts_gone"), out)


class KeyAndFileTest(_Elsewhere, _Depot):
    def test_a_key_is_never_a_path_again(self):
        self.elsewhere()
        project = self.file("brief.md", "# B\n")
        key = key_of(self.dir, project)
        self.assertEqual((key, source_of(key)), (project, project))  # a project's file: its path, both ways
        born = key_of(self.dir, os.path.join(self.dir, "topics", "t.md"))
        self.assertEqual((born, source_of(born)), ("topics/t.md", None))  # born in the depot: no file
        self.texts.write(born, "# T\n", "topic")
        self.trap(born)
        self.assertEqual(self.texts.meet(born, "brief")[0]["version"], 1)  # met: the database's alone
        self.assertEqual(self.texts.read(born), "# T\n")
        self.assertEqual(self.texts.find("depot:" + born), [born])  # the place, as a person names it
        self.assertEqual(self.texts.find(born), [])  # typed, the same words are a path from here: no text there
        self.assertEqual(kept_key(self.dir, born), born)  # a key a record keeps gives itself back, from any folder
        self.assertEqual(key_of(self.dir, born), os.path.join(os.getcwd(), born))  # a path is a path
        b = bundle.build("discuss", self.cfg, born, state=self.state)  # a round's input handed on as its key
        self.assertEqual((b.sources[0], "# T" in b.text(1000)), ("depot:" + born, True))
        self.assertEqual(round_title({"kind": "discuss", "input": born}, self.state), "T")  # the record keeps the key
        outside = os.path.join(self.files, "topics", "o.md")  # born in a folder set elsewhere: no source, no file
        self.texts.write(outside, "# O\n", "topic")
        self.assertIsNone(source_of(outside, self.texts.head(outside)))
        self.file("topics/o.md", "# WRONG\n")
        r = self.texts.sync([(outside, "brief", None)])  # never read from a file: two truths, named
        why = t("texts.place_differs", where=outside, cmd=i18n.command("texts put " + outside))
        self.assertEqual((r["checked"], r["changed"], r["refused"]), (1, [], [(outside, why)]))
        self.assertEqual(self.texts.read(outside), "# O\n")


class KindTest(AgentsBase):
    """A brief kept in its run's folder: the run's end meets the folder as a car's files, the round takes it as its
    input; it stays a brief, in the git export, and `texts sync` gives a brief lowered before back its kind.
    """

    def setUp(self):
        super().setUp()
        self.art = os.path.realpath(tempfile.mkdtemp(prefix="depot2-one-answer-cars-"))
        self.addCleanup(shutil.rmtree, self.art, True)
        self.sets = ["--set", "artifacts.dir=" + self.art]
        self.t.cfg["artifacts"] = {"dir": self.art}
        folder = os.path.join(self.art, "tr-0001-4")
        os.makedirs(folder)
        self.kept = os.path.join(folder, "brief.md")
        with open(self.kept, "w", encoding="utf-8") as f:
            f.write("# Kept in its run's folder\n\nWhat the car does.\n")
        with open(os.path.join(folder, "notes.md"), "w", encoding="utf-8") as f:
            f.write("# notes\n")
        Tracks(self.t.state, self.t.cfg).car_add("tr-0001", "в папке прогона", brief=self.kept)  # 4
        self.tx = Texts(self.t.state.repository, self.t.cfg)

    def kind(self):
        h = self.tx.head(self.kept)
        return h["kind"], h["owner"]

    def exported(self):
        name = "texts/" + export_name(
            self.kept
        )  # its body in the git export (the kinds it leaves out: EXPORT_SKIP_KINDS)
        return any(p == name for p, _ in export_items(self.t.state.repository, EXPORT_SKIP_KINDS))

    def test_the_run_s_end_and_a_round_s_input_leave_a_brief_a_brief(self):
        self.assertEqual(kind_of(("brief", "tr-0001:4"), (FILE_KIND, "tr-0001-4")), ("brief", "tr-0001:4"))
        self.assertEqual(kind_of((FILE_KIND, "tr-0001-4"), ("brief", None)), ("brief", None))
        rc, _, err = self.team(*self.sets, "agents", "start", "tr-0001:4", "--role", "build", "--usage", "0.5")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.kind(), ("brief", None))
        self.assertEqual(self.team(*self.sets, "agents", "stop", "ag-0001", "--why", "done")[0], 0)  # the run's end
        notes = self.tx.head(os.path.join(self.art, "tr-0001-4", "notes.md"))
        self.assertEqual((notes["kind"], notes["owner"]), (FILE_KIND, "tr-0001-4"))  # the folder was met
        self.assertEqual(self.kind(), ("brief", None))  # ... and the brief in it stays a brief
        self.assertTrue(self.exported())
        bundle.build("discuss", self.t.cfg, self.kept, state=self.t.state)  # a round's input
        self.assertEqual(self.kind(), ("brief", None))
        self.assertTrue(self.exported())

    def test_a_brief_edited_in_its_run_s_folder_stays_its_car_s(self):
        """The run edits its brief in its folder; the run's end meets the folder as a car's files: the edit is the
        brief's new version with the kind and owner it had (the one decision, Texts.write), the next start hands it on,
        and the search names the car, never the folder.
        """
        start = (*self.sets, "agents", "start", "tr-0001:4", "--role", "build", "--usage", "0.5")
        rc, _, err = self.team(*start)
        self.assertEqual(rc, 0, err)
        with open(self.kept, "w", encoding="utf-8") as f:
            f.write("# Kept in its run's folder\n\nEdited in the run: квазарный шаг.\n")
        self.assertEqual(self.team(*self.sets, "agents", "stop", "ag-0001", "--why", "done")[0], 0)  # the run's end
        h = self.tx.head(self.kept)
        self.assertEqual((h["kind"], h["owner"], h["version"]), ("brief", None, 2))
        rc, out, err = self.team(*start)
        self.assertEqual(rc, 0, err)
        self.assertIn(t("cli.agent_brief", cmd=briefs.show_command("tr-0001:4", 2), version=2), out)
        hit = search(self.t.state.repository, "квазарный")["results"][0]
        self.assertEqual((hit["key"], hit["type"]), (self.kept, "brief"))
        self.assertIn("tr-0001:4", hit["refs"])  # the records that name it: the hit is theirs, never the folder's
        self.assertEqual(hit["ref"], hit["refs"][0])
        with open(self.kept, "w", encoding="utf-8") as f:  # `texts sync` meets it the same way
            f.write("# Kept in its run's folder\n\nEdited again.\n")
        self.assertEqual(self.team(*self.sets, "texts", "sync")[0], 0)
        h = self.tx.head(self.kept)
        self.assertEqual((h["kind"], h["owner"], h["version"]), ("brief", None, 3))

    def test_texts_sync_gives_a_lowered_brief_its_kind_back(self):
        self.tx.import_file(self.kept, "brief")
        with self.t.state.repository.connection(write=True) as db:  # as a run's end left it before the one rule
            db.execute("UPDATE texts SET kind=?,owner=? WHERE key=?", (FILE_KIND, "tr-0001-4", self.kept))
        self.assertFalse(self.exported())
        rc, _, err = self.team(*self.sets, "texts", "sync")  # the file is as last read: its kind is taken all the same
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.kind(), ("brief", None))
        self.assertEqual(self.tx.head(self.kept)["version"], 1)
        self.assertTrue(self.exported())


class ExtensionCaseTest(_Depot):
    """`X.MD` is Markdown for the one check of an extension: a document, /api/doc and the Rules tab say the same."""

    def test_an_upper_case_md_is_a_document_for_every_reader(self):
        docs = os.path.join(os.path.realpath(self.files), "docs")
        self.file("docs/RULES.MD", "# Rules\n")
        self.file("docs/GUIDE.MD", "# Guide\n")
        rule, guide = (os.path.join(docs, n) for n in ("RULES.MD", "GUIDE.MD"))
        self.cfg.update(rules={"files": [rule]}, web={"docs": {"dirs": [docs], "base": docs}})
        exts = settings(self.cfg)[1]
        self.assertEqual(textsrc.document(guide, (docs,), textsrc.served_extensions(exts)), guide)
        self.assertEqual(sorted(p for p, *_ in textsrc.documents(self.cfg)), [guide, rule])
        self.assertEqual(webui.url_doc("GUIDE.MD", (docs,), docs, exts), guide)
        self.assertIsNone(rules.why_not(rule, (docs,), exts))
        self.assertEqual(rules.why_not(os.path.join(docs, "GUIDE.TXT"), (docs,), exts), "rules.not_md")
        self.assertEqual(self.texts.sync(textsrc.sources(self.state, self.cfg))["refused"], [])
        self.assertEqual(self.texts.head(rule)["kind"], "rule")
        sets = ["web.docs.dirs=" + json.dumps([docs]), "web.docs.base=" + docs, "rules.files=" + json.dumps([rule])]
        web = Served(self.state, sets)
        try:
            doc, tab = web.json("/api/doc?path=GUIDE.MD"), web.json("/api/rules")
        finally:
            web.close()
        self.assertEqual((doc[0], doc[1]["text"]), (200, "# Guide\n"))
        self.assertEqual((tab[0], tab[1]["files"][0]["shown"], tab[1]["files"][0]["text"]), (200, True, "# Rules\n"))


class PutTest(_Elsewhere, _Depot):
    """`texts put`: the key by the one rule from the path as typed (key_of), the file by the way back (source_of with
    the head); what it writes `texts show` finds from any folder, and a text born in the depot keeps no source.
    """

    def test_a_place_of_the_depot_is_typed_depot_colon_and_a_path_is_a_path(self):
        self.elsewhere()
        self.trap("topics/a.md")  # a file at the same path below the current folder: a project's file, as typed
        place = os.path.join(self.dir, "topics", "a.md")
        _, err = self.cli("texts", "put", "depot:topics/a.md", rc=1)
        self.assertIn(t("texts.missing", where=place), err)  # the depot's place, which has no file
        self.assertEqual(self.texts.listing(), [])  # nothing written, least of all at the current folder's path
        os.makedirs(os.path.dirname(place))
        with open(place, "w", encoding="utf-8") as f:
            f.write("# A topic\n")
        out, _ = self.cli("texts", "put", "depot:topics/a.md")
        self.assertIn("depot:topics/a.md", out)  # printed as it is typed
        h = self.texts.head("topics/a.md")
        self.assertEqual((h["kind"], h["source"]), ("topic", None))  # the place's kind, the database's alone
        self.assertIn("# A topic", self.cli("texts", "show", "depot:topics/a.md")[0])
        self.assertIn("depot:topics/a.md", self.cli("texts", "list")[0])
        # the same words with no form: a path from the current folder, as before — nothing guessed from its shape
        self.cli("texts", "put", "topics/a.md")
        here = os.path.join(os.getcwd(), "topics", "a.md")
        self.assertEqual(self.texts.head(here)["source"], here)
        self.assertIn("# WRONG", self.cli("texts", "show", "topics/a.md")[0])
        self.assertIn("# A topic", self.cli("texts", "show", "depot:topics/a.md")[0])
        _, err = self.cli("texts", "show", "depot:notes/a.md", rc=1)  # the form names a place, or nothing
        self.assertIn(t("texts.not_place", text="depot:notes/a.md"), err)

    def test_a_project_s_file_typed_relative_is_its_full_path(self):
        self.elsewhere()
        os.makedirs("docs")
        with open(os.path.join("docs", "a.md"), "w", encoding="utf-8") as f:
            f.write("# A doc\n")
        self.cli("texts", "put", "docs/a.md")
        full = os.path.join(os.getcwd(), "docs", "a.md")
        self.assertEqual(self.texts.head(full)["source"], full)
        self.assertIn("# A doc", self.cli("texts", "show", "docs/a.md")[0])

    def test_a_text_born_in_the_depot_keeps_no_source_whatever_is_put_over_it(self):
        born = os.path.join(self.files, "topics", "t.md")  # a topic born in a folder set elsewhere (topics_dir)
        self.texts.write(born, "# born\n", "topic")
        self.file("topics/t.md", "# put there later\n")
        self.assertEqual(self.texts.import_file(born, "doc")["version"], 2)
        h = self.texts.head(born)
        self.assertEqual((h["kind"], h["source"]), ("topic", None))
        self.file("topics/t.md", "# changed again\n")
        self.assertEqual(self.texts.meet(born, "brief")[0]["version"], 2)  # still the database's alone
        why = t("texts.place_differs", where=born, cmd=i18n.command("texts put " + born))
        self.assertEqual(self.texts.sync([(born, "doc", None)])["refused"], [(born, why)])  # named, never read over
        self.assertEqual(self.texts.read(born), "# put there later\n")

    def test_no_kind_born_in_the_depot_is_put(self):
        path = self.file("x.md", "# x\n")
        for kind in BORN_KINDS:
            with self.assertRaises(SystemExit, msg=kind) as c, contextlib.redirect_stderr(io.StringIO()):
                main(["--state", self.dir, "texts", "put", "--kind", kind, path])
            self.assertEqual(c.exception.code, 2)
        self.assertIsNone(self.texts.head(path))


class CopiesTest(_Depot):
    """A body two texts show: the strongest kind names the search's hit (rank: kind_of's order), then the key."""

    def test_the_strongest_kind_names_the_hit(self):
        body = "# Общий\n\nпериклазовый текст\n"
        self.texts.write("/p/a.md", body, "doc")
        self.texts.write("/p/b.md", body, "brief")
        self.texts.write("/p/c.md", body, FILE_KIND, "tr-0001-1")
        hit = search(self.state.repository, "периклазовый")["results"][0]
        self.assertEqual(
            (hit["key"], hit["type"], hit["keys"]), ("/p/b.md", "brief", ["/p/b.md", "/p/a.md", "/p/c.md"])
        )

    def test_the_search_and_the_check_name_a_body_by_the_same_copy(self):
        """A brief that left the body (a new version) no longer shows it: the search's hit and the words of `db check`
        name the copy that shows it now (copies, the one answer), never a head whose earlier version held it.
        """
        body = "# Заметки\n\nхризолитовый текст\n"
        self.texts.write("/p/a.md", body, "brief")
        self.texts.write("/p/b.md", body, FILE_KIND, "tr-0001-1")
        self.texts.write("/p/a.md", "# Другое\n\nаметист\n", "brief")
        hit = search(self.state.repository, "хризолитовый")["results"][0]
        with self.state.repository.connection() as db:
            body_id = db.execute("SELECT id FROM text_bodies WHERE body=?", (body,)).fetchone()[0]
            named, shown = _key_of_body(db, body_id), copies(db, [body_id])[body_id]
        self.assertEqual((hit["key"], named, [c[0] for c in shown]), ("/p/b.md", "/p/b.md", ["/p/b.md"]))


class DocumentLinkTest(_Depot):
    """A document's dir is compared by its real path, as every comparison with web.docs.dirs is (_within): a path
    through a link to the dir, or the dir named through a link, is below it; a link back up inside the dirs, or a
    dot-folder, is never a dir of its own.
    """

    def test_a_link_to_the_dir_either_way(self):
        top = os.path.realpath(self.files)
        docs, link = os.path.join(top, "docs"), os.path.join(top, "docs-link")
        self.file("docs/a/x.md", "# X\n")
        real = os.path.join(docs, "a", "x.md")  # by the real path of the files' folder (macOS: /private/var)
        os.symlink(docs, link)
        via = os.path.join(link, "a", "x.md")
        exts = settings(self.cfg)[1]
        self.assertEqual(textsrc.document(via, (docs,), exts), real)  # a path through a link to the dir: the walk's
        self.assertEqual(textsrc.document(real, (link,), exts), via)  # the dir named through a link: named so
        self.assertEqual(webui.served_md(via, (docs,), None, exts), real)  # the web view's guard of a brief
        self.assertIsNone(rules.why_not(via, (docs,), exts))
        os.symlink(docs, os.path.join(docs, "a", "up"))
        os.symlink(docs, os.path.join(docs, "a", ".up"))
        for name in ("up", ".up"):  # a loop, a dot-folder: as the walk, never a dir of their own
            self.assertIsNone(textsrc.document(os.path.join(docs, "a", name, "a", "x.md"), (docs,), exts), name)
        self.cfg.update(web={"docs": {"dirs": [docs], "base": link}})  # the base named through a link
        self.assertEqual([p for p, *_ in textsrc.documents(self.cfg)], [real])
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(webui.url_doc("a/x.md", (docs,), link, exts), real)  # /api/doc: the walk's key
        self.assertEqual(textsrc.stored(self.state, self.cfg, webui.url_doc("a/x.md", (docs,), link, exts)), "# X\n")

    def test_a_link_never_leads_where_the_walk_does_not_go(self):
        """A link inside the dirs to node_modules, a dot-folder or a dot-file there: no document, for the walk and
        for document() alike (walked_folder, walked_file on the target's way down too).
        """
        docs = os.path.join(os.path.realpath(self.files), "docs")
        self.file("docs/a.md", "# A\n")
        self.file("docs/node_modules/pkg/n.md", "# N\n")
        self.file("docs/.hidden/h.md", "# H\n")
        self.file("docs/.dot.md", "# D\n")
        os.symlink(os.path.join(docs, "node_modules", "pkg"), os.path.join(docs, "lnk"))
        os.symlink(os.path.join(docs, ".hidden"), os.path.join(docs, "visible"))
        os.symlink(os.path.join(docs, ".dot.md"), os.path.join(docs, "plain.md"))
        os.symlink(os.path.join(docs, "a.md"), os.path.join(docs, "b.md"))  # a link the walk takes: still one
        self.cfg.update(web={"docs": {"dirs": [docs], "base": docs}})
        walked = [p for p, *_ in textsrc.documents(self.cfg)]
        self.assertEqual(walked, [os.path.join(docs, n) for n in ("a.md", "b.md")])
        exts = settings(self.cfg)[1]
        for via in ("lnk/n.md", "visible/h.md", "plain.md"):
            self.assertIsNone(textsrc.document(os.path.join(docs, via), (docs,), exts), via)


class LastVersionWordsTest(unittest.TestCase):
    def test_one_phrase_says_the_last_version_is_read(self):
        said = [k for k, v in en.MESSAGES.items() if "last version" in str(v)]
        self.assertEqual(said, ["texts.last_version"])


class RecordsPathsTest(_Depot):
    """Every path the records name (textsrc.named, the one answer) — a round's input, contexts and decisions, a
    team-stack object's input, a brainstorm's topic, an order's results — `texts sync` and `migrate` take by the kind
    its record gives. A topic and an order's result a depot2 of before left as files are born in the depot: one kind
    and no source, as the depot writes a new one, whoever meets it first.
    """

    def setUp(self):
        super().setUp()
        self.files = os.path.realpath(self.files)  # the keys are the paths as written (macOS: /private/var)
        topics, results = os.path.join(self.files, "topics"), os.path.join(self.files, "orders")
        self.cfg = dict(self.cfg, brainstorm=dict(self.cfg["brainstorm"], topics_dir=topics),
                        orders=dict(self.cfg["orders"], results_dir=results))  # fmt: skip
        self.topic = self.file("topics/2026-01-01-brainstorm-old.md", "# Old topic\n\nchrysolite\n")
        self.ballot = self.file("ballot/ballot-1.md", "# Ballot\n\n### B1. One\n\nWhat?\n")
        self.context = self.file("ctx/notes.md", "# Notes\n")
        self.decided = self.file("ballot/decisions-old.md", "# Decided\n")
        self.asked = self.file("team/ask.md", "# Ask\n")
        self.result = self.file("orders/ord-0001/out.md", "# Result\n\nlabradorite\n")
        shot = self.file("orders/ord-0001/shot.png", b"\x89PNG\r\n\x1a\n\0\0")  # no text: it stays a file
        extras.Brainstorms(self.state).add(
            "bs-0001", "approved", round="r0", initiator=IDS[0], topic="Old", topic_file=self.topic
        )
        extras.Orders(self.state).add("ord-0001", "done", results=[self.result, shot])
        rid = "2026-01-02-ballot"
        sources = [self.ballot, self.context, "gh pr list -R o/r --state open", self.decided]
        rec = {"id": rid, "kind": "ballot", "input": self.ballot, "contexts": [self.context], "decisions": self.decided,
               "sources": sources}  # fmt: skip
        self.state.save(os.path.join(self.state.rounds_dir(), rid, "round.json"), rec)
        TeamStack(self.state, self.cfg).add("discuss", input_path=self.asked)
        self.texts = Texts(self.state.repository, self.cfg)

    def heads(self):
        """{path below the files: (kind, owner, whether it has a source)} of every text."""
        return {os.path.relpath(h["key"], self.files): (h["kind"], h["owner"], bool(h["source"]))
                for h in self.texts.listing()}  # fmt: skip

    WANTED = {  # noqa: RUF012
        "topics/2026-01-01-brainstorm-old.md": ("topic", None, False),
        "ballot/ballot-1.md": ("input", None, True),
        "ctx/notes.md": ("input", None, True),
        "ballot/decisions-old.md": ("decisions", None, True),
        "team/ask.md": ("input", None, True),
        "orders/ord-0001/out.md": ("result", "ord-0001", False),
    }

    def test_texts_sync_takes_every_path_the_records_name(self):
        self.assertEqual(
            {(os.path.relpath(p, self.files), k) for p, k, _ in textsrc.named(self.state)},
            {(p, w[0]) for p, w in self.WANTED.items()} | {("orders/ord-0001/shot.png", RESULT_KIND)},
        )
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((r["refused"], r["kept"]), ([], 1))  # the picture: a file by design, counted
        self.assertEqual(self.heads(), self.WANTED)
        self.assertEqual(search(self.state.repository, "chrysolite")["results"][0]["key"], self.topic)
        os.unlink(self.topic)
        os.unlink(self.result)
        self.assertEqual(self.texts.sync(textsrc.sources(self.state, self.cfg))["gone"], [])  # nothing to miss

    def test_migrate_takes_them_once(self):
        with self.state.repository.connection(write=True) as db:  # a depot before the data step
            db.execute("DELETE FROM metadata WHERE key=?", (STEP_TEXTS,))
        lines, wrote = migrate.step_texts(self.state, self.cfg)
        self.assertEqual((lines, wrote), ([t("migrate.texts_done", n=len(self.WANTED))], True))
        self.assertEqual(self.heads(), self.WANTED)
        self.assertEqual(migrate.step_texts(self.state, self.cfg), ([], False))  # once

    def test_one_topic_one_kind_whoever_meets_it_first(self):
        self.texts.sync(textsrc.sources(self.state, self.cfg))  # migrate's step, before any command
        self.assertEqual(self.heads()[os.path.relpath(self.topic, self.files)], ("topic", None, False))
        bundle.build("brainstorm", self.cfg, self.topic, state=self.state)  # its round: an input, the topic stays
        self.assertEqual(self.heads(), self.WANTED)
        entry = {"id": "bs-0002", "round": "r1", "initiator": IDS[0], "topic": "New", "why": "w",
                 "questions": ["a?", "b?", "c?"]}  # fmt: skip
        new = extras.write_topic(self.state, self.cfg, entry, "f")  # a new one: the same kind, no source, one way
        self.assertEqual(self.heads()[os.path.relpath(new, self.files)], ("topic", None, False))
        input_written = self.texts.head(self.topic)["version"]
        with open(self.topic, "w", encoding="utf-8") as f:  # its file of before, edited: never met again
            f.write("# Edited\n")
        bundle.build("brainstorm", self.cfg, self.topic, state=self.state)
        self.assertEqual(self.texts.head(self.topic)["version"], input_written)

    def test_a_text_born_in_the_depot_is_never_looked_for_on_disk(self):
        """source_states asks the one way back (source_of): a head of a place of the depot is never looked at."""
        head = {"key": "topics/a.md", "source": os.path.join(self.files, "nowhere.md"), "bytes": 1, "mtime": 1}
        self.assertEqual(self.texts.source_states([head]), {})
        self.assertEqual(self.texts.source_states([dict(head, key=head["source"])]), {head["source"]: "gone"})


class DecisionsFieldTest(unittest.TestCase):
    """A round's decisions file is a field of its record (`decisions`, as `input` and `contexts`): textsrc.named reads
    it, and no line of its `sources` is taken for a path by its form — a command typed from `/` (the config's
    `command`) included. A record of before gets the field once, in migrate's step `tree`: the one of its sources the
    decisions' setting names.
    """

    CMD = "/opt/tools/depot2"

    def setUp(self):
        self.t = TempState()
        self.addCleanup(self.t.close)
        self.addCleanup(i18n.set_command, None)
        self.files = os.path.realpath(tempfile.mkdtemp(prefix="depot-decisions-"))
        self.addCleanup(shutil.rmtree, self.files, True)
        os.makedirs(os.path.join(self.files, "ballot"))
        self.decided, self.input = (os.path.join(self.files, "ballot", n) for n in ("decisions-1.md", "ballot-1.md"))
        for path, body in ((self.decided, "# Decided\n"), (self.input, BALLOT)):
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
        glob_ = os.path.join(self.files, "ballot", "decisions-*.md")
        conf = {"command": self.CMD, "bundle": {"decisions_glob": glob_}, "deep_repo": {"clone": ""}, "read_dirs": []}
        with open(os.path.join(self.t.dir, "config.json"), "w", encoding="utf-8") as f:
            json.dump(conf, f)
        self.cfg = config.load(self.t.dir)
        Principles(self.t.state, self.cfg).add("core", title="One", text="A rule.")  # its bundle line: the command

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = main(["--state", self.t.dir, *argv])
        return rc, out.getvalue() + err.getvalue()

    def record(self, rid):
        return self.t.state.load(os.path.join(self.t.state.rounds_dir(), rid, "round.json"))

    def decisions_named(self):
        return [p for p, kind, _ in textsrc.named(self.t.state) if kind == DECISIONS_KIND]

    def test_a_round_keeps_its_decisions_file_in_a_field_of_its_own(self):
        run_round(self.t.state, self.cfg, "ballot", self.input, runner=FakeRunner(self.t.state, {}), out=lambda *a: 0)
        rec = self.record(round_ids(self.t.state)[-1])
        self.assertEqual(rec["decisions"], self.decided)
        self.assertTrue(any(s.startswith(self.CMD + " ") for s in rec["sources"]))  # a line typed from /: words
        self.assertEqual(self.decisions_named(), [self.decided])
        rc, said = self.cli("texts", "sync")
        self.assertEqual(rc, 0, said)
        self.assertEqual(Texts(self.t.state.repository, self.cfg).head(self.decided)["kind"], DECISIONS_KIND)

    def test_a_record_of_before_gets_it_once_in_migrate(self):
        rid = "2026-01-02-ballot"
        line = "{} principles render ({})".format(self.CMD, self.t.state.path("principles.json"))
        rec = {"id": rid, "kind": "ballot", "status": "done", "input": self.input, "contexts": [],
               "sources": [self.input, self.decided, line]}  # fmt: skip
        self.t.state.save(os.path.join(self.t.state.rounds_dir(), rid, "round.json"), rec)
        with self.t.state.repository.connection(write=True) as db:  # a depot before the data steps
            db.execute("DELETE FROM metadata WHERE key IN (?, ?)", (STEP_TREE, STEP_TEXTS))
        rc, said = self.cli("migrate")
        self.assertEqual(rc, 0, said)
        self.assertNotIn(self.CMD + " principles render", said)  # no refusal of a line of words
        rc, synced = self.cli("texts", "sync")
        self.assertEqual(rc, 0, synced)
        self.assertEqual(self.record(rid)["decisions"], self.decided)
        self.assertEqual(self.decisions_named(), [self.decided])
        self.assertIn(t("migrate.round_decisions", n=1), said)
        self.assertEqual(migrate.round_decisions(self.t.state, self.cfg), 0)  # once: a record that has it keeps it

    def test_a_record_of_before_names_its_file_since_gone_by_the_mask(self):
        gone = os.path.join(self.files, "ballot", "decisions-0.md")  # the mask names it; no file there now
        other = os.path.join(self.files, "notes", "decisions-0.md")  # the same name, outside the mask
        rid = "2026-01-02-ballot"
        rec = {"id": rid, "kind": "ballot", "status": "done", "input": self.input, "contexts": [],
               "sources": [self.input, other, gone, "gh pr list"]}  # fmt: skip
        self.t.state.save(os.path.join(self.t.state.rounds_dir(), rid, "round.json"), rec)
        self.assertEqual(migrate.round_decisions(self.t.state, self.cfg), 1)
        self.assertEqual(self.record(rid)["decisions"], gone)


class TopicsFolderTest(_Depot):
    """The brainstorms' topics folder is one source, whole (textsrc.topics): a file a person put there, which no record
    names, comes in as a document (its source kept: an edit is a new version); one a brainstorm's record names stays a
    topic, born in the depot; a topic the depot writes leaves no file there.
    """

    def test_every_file_of_the_folder_comes_in(self):
        self.files = os.path.realpath(self.files)  # the keys are the paths as written (macOS: /private/var)
        topics = os.path.join(self.files, "topics")
        cfg = dict(self.cfg, brainstorm=dict(self.cfg["brainstorm"], topics_dir=topics))
        lone = self.file("topics/2026-11-06-lone.md", "# Lone\n\nsardonyx\n")
        old = self.file("topics/2026-01-01-brainstorm-old.md", "# Old topic\n")
        extras.Brainstorms(self.state).add("bs-0001", "approved", round="r0", initiator=IDS[0], topic="Old",
                                           topic_file=old)  # fmt: skip
        r = self.texts.sync(textsrc.sources(self.state, cfg))
        self.assertEqual((r["refused"], sorted(r["changed"])), ([], sorted([lone, old])))
        heads = {k: (self.texts.head(k)["kind"], self.texts.head(k)["source"]) for k in (lone, old)}
        self.assertEqual(heads, {lone: ("doc", lone), old: ("topic", None)})
        self.assertEqual(search(self.state.repository, "sardonyx")["results"][0]["key"], lone)
        with open(lone, "w", encoding="utf-8") as f:
            f.write("# Edited\n")
        self.assertEqual(self.texts.sync(textsrc.sources(self.state, cfg))["changed"], [lone])
        entry = {"id": "bs-0002", "round": "r1", "initiator": IDS[0], "topic": "New", "why": "w",
                 "questions": ["a?", "b?", "c?"]}  # fmt: skip
        new = extras.write_topic(self.state, self.cfg | {"brainstorm": cfg["brainstorm"]}, entry, "f")
        self.assertEqual((os.path.exists(new), self.texts.head(new)["kind"]), (False, "topic"))


class PlaceFileTest(_Depot):
    """A file the depot's tree holds at a place of its own texts — a person's Markdown in the depot's own topics folder
    (brainstorm.topics_dir's default) — is a text of the depot like any (principle 4): `texts sync` takes it when the
    database holds none there (the place's kind, born: no source), counts it as the same while its bytes are a
    version of it, and names it when they differ (two truths, never read over the database's: `texts put` takes the
    file's). A .txt beside it is a document, as anywhere.
    """

    def test_a_person_s_markdown_in_the_depot_s_topics_folder_comes_in_and_a_difference_is_named(self):
        folder = os.path.join(self.state.root, "topics")
        self.assertEqual(self.cfg["brainstorm"]["topics_dir"], folder)
        os.makedirs(folder)
        md, txt = os.path.join(folder, "mine.md"), os.path.join(folder, "mine.txt")
        for p, word in ((md, "jasper"), (txt, "onyx")):
            with open(p, "w", encoding="utf-8") as f:
                f.write("# Mine\n\n%s\n" % word)  # noqa: UP031
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((r["refused"], sorted(r["changed"])), ([], sorted(["topics/mine.md", txt])))
        h = self.texts.head("topics/mine.md")
        self.assertEqual((h["kind"], h["source"]), ("topic", None))  # the place's kind; born: no source
        self.assertEqual(self.texts.head(txt)["kind"], "doc")
        self.assertEqual(search(self.state.repository, "jasper")["results"][0]["key"], "topics/mine.md")  # indexed
        again = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((again["changed"], again["refused"], again["same"]), ([], [], 2))
        with open(md, "w", encoding="utf-8") as f:
            f.write("# Mine, edited\n")
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        why = t("texts.place_differs", where=md, cmd=i18n.command("texts put " + md))
        self.assertEqual((r["changed"], r["refused"]), ([], [("topics/mine.md", why)]))  # named, never read over
        self.assertEqual(self.texts.read("topics/mine.md"), "# Mine\n\njasper\n")
        _, err = self.cli("texts", "sync", rc=1)
        self.assertIn(t("cli.texts_refused", path="depot:topics/mine.md", why=why), err)
        self.cli("texts", "put", md)  # a person chooses the file's: a new version of the place's text
        self.assertEqual(self.texts.read("topics/mine.md"), "# Mine, edited\n")
        self.assertEqual(self.texts.sync(textsrc.sources(self.state, self.cfg))["refused"], [])

    def test_sync_walks_the_tree_as_migrate_does_an_order_s_results_folder_too(self):
        note = os.path.join(self.state.root, "orders", "ord-0009", "note.md")
        os.makedirs(os.path.dirname(note))
        with open(note, "w", encoding="utf-8") as f:
            f.write("# a person's note\n\nberyl\n")
        self.assertEqual(set(migrate.tree_files(self.state)), {"orders/ord-0009/note.md"})  # the one walk
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((r["changed"], r["refused"]), (["orders/ord-0009/note.md"], []))
        h = self.texts.head("orders/ord-0009/note.md")
        self.assertEqual((h["kind"], h["owner"], h["source"]), ("result", "ord-0009", None))
        self.assertTrue(os.path.exists(note))

    def test_an_edit_of_a_topic_born_in_the_depot_in_a_folder_set_elsewhere_is_named(self):
        topics = os.path.join(os.path.realpath(self.files), "topics")
        cfg = dict(self.cfg, brainstorm=dict(self.cfg["brainstorm"], topics_dir=topics))
        old = os.path.join(topics, "2026-01-01-brainstorm-old.md")
        os.makedirs(topics)
        with open(old, "w", encoding="utf-8") as f:
            f.write("# Old topic\n")
        extras.Brainstorms(self.state).add(
            "bs-0001", "approved", round="r0", initiator=IDS[0], topic="Old", topic_file=old
        )
        r = self.texts.sync(textsrc.sources(self.state, cfg))  # a depot2 of before left it: read once, born
        self.assertEqual((r["changed"], self.texts.head(old)["source"]), ([old], None))
        self.assertEqual(self.texts.sync(textsrc.sources(self.state, cfg))["same"], 1)
        with open(old, "w", encoding="utf-8") as f:
            f.write("# Old topic, edited by a person\n")
        r = self.texts.sync(textsrc.sources(self.state, cfg))
        why = t("texts.place_differs", where=old, cmd=i18n.command("texts put " + old))
        self.assertEqual((r["changed"], r["refused"]), ([], [(old, why)]))  # never silent, never read over
        self.assertEqual(self.texts.read(old), "# Old topic\n")


class KeptKeyTest(_Depot):
    """A record keeps a text by its key (kept_key takes a key alone): a full path, or a place of the depot's own texts.
    Any other word — relative, `~/…` — is no key: refused with words, never made a place (a text born in the depot that
    is no one's); `texts sync` names such a word of a record and goes on; shown_key prints it as it is.
    """

    def test_a_word_that_is_no_key_is_refused_and_named(self):
        for word in ("~/x/rules.md", "rel-topics/x.md", "x.md"):
            with self.assertRaises(ValueError) as e:
                kept_key(self.dir, word)
            self.assertEqual(str(e.exception), t("texts.not_kept", text=word))
            self.assertEqual(shown_key(word), word)  # no key: as it is, never `depot:`
        self.assertEqual(kept_key(self.dir, "topics/x.md"), "topics/x.md")
        doc = self.file("a.md", "# A\n")
        r = self.texts.sync([("~/x/rules.md", "rule", None), (doc, "doc", None)])
        self.assertEqual((r["refused"], r["changed"]), ([("~/x/rules.md", t("texts.not_kept", text="~/x/rules.md"))],
                                                         [doc]))  # fmt: skip

    def test_migrate_names_a_refused_key_as_a_person_types_it(self):
        lines = migrate._refused_lines({"refused": [("topics/x.md", "w"), ("/p/a.md", "w"), ("~/r.md", "w")]})
        self.assertEqual(lines, [t("migrate.texts_refused", path=p, why="w")
                                 for p in ("depot:topics/x.md", "/p/a.md", "~/r.md")])  # fmt: skip


class RecordKeysTest(unittest.TestCase):
    """A record of before kept a text by a path where a record now keeps its key: migrate's step `tree` keys them once
    (migrate.record_keys) — a brainstorm's topic and a round's record of it, an order's result (a file by its full
    path), a run's rules (`~/…` expanded) — each by the one rule (key_of: a relative path from the current folder, as
    the command of before took it); a key stays as it is.
    """

    def setUp(self):
        self.t = TempState()
        self.addCleanup(self.t.close)
        self.work = os.path.realpath(tempfile.mkdtemp(prefix="depot-record-keys-"))
        self.addCleanup(shutil.rmtree, self.work, True)
        here = os.getcwd()
        os.chdir(self.work)
        self.addCleanup(os.chdir, here)

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = main(["--state", self.t.dir, *argv])
        return rc, out.getvalue() + err.getvalue()

    def test_the_records_of_before_keep_keys_once(self):
        state, root = self.t.state, self.t.state.root
        mine = os.path.join(root, "topics", "2026-01-01-brainstorm-a.md")  # the depot's own folder: its place
        log = extras.Brainstorms(state)
        log.add("bs-0001", "done", round="r0", initiator=IDS[0], topic="A", topic_file=mine)
        log.add("bs-0002", "approved", round="r0", initiator=IDS[0], topic="B", topic_file="rel-topics/b.md")
        log.add("bs-0003", "approved", round="r0", initiator=IDS[0], topic="C", topic_file="topics/c.md")  # a key
        extras.Orders(state).add("ord-0001", "done", results=["rel-orders/ord-0001/shot.png", "orders/ord-0001/o.md"])
        rid = "2026-01-02-ballot"
        rec = {"id": rid, "kind": "ballot", "status": "done",
               "brainstorm": {"proposals": [{"id": "BR1", "topic_file": mine}, {"id": "BR2"}]}}  # fmt: skip
        state.save(os.path.join(state.rounds_dir(), rid, "round.json"), rec)
        state.save(state.path("agents.json"), {"next": 2, "agents": [{"id": "ag-0001", "rules": ["~/r.md"]}]})
        with state.repository.connection(write=True) as db:  # a depot before the data steps
            db.execute("DELETE FROM metadata WHERE key IN (?, ?)", (STEP_TREE, STEP_TEXTS))
        with mock.patch.dict(os.environ, {"HOME": self.work}):
            rc, said = self.cli("migrate")
        self.assertEqual(rc, 0, said)
        self.assertIn(t("migrate.record_keys", n=5), said)
        topics = {b["id"]: (b["status"], b["topic_file"]) for b in extras.Brainstorms(state).items()}
        self.assertEqual(topics, {"bs-0001": ("done", "topics/2026-01-01-brainstorm-a.md"),
                                  "bs-0002": ("approved", os.path.join(self.work, "rel-topics", "b.md")),
                                  "bs-0003": ("approved", "topics/c.md")})  # fmt: skip
        self.assertEqual(
            extras.Orders(state).get("ord-0001")["results"],
            [os.path.join(self.work, "rel-orders", "ord-0001", "shot.png"), "orders/ord-0001/o.md"],
        )
        got = state.load(os.path.join(state.rounds_dir(), rid, "round.json"))["brainstorm"]["proposals"]
        self.assertEqual(got, [{"id": "BR1", "topic_file": "topics/2026-01-01-brainstorm-a.md"}, {"id": "BR2"}])
        self.assertEqual(state.load(state.path("agents.json"))["agents"][0]["rules"], [os.path.join(self.work, "r.md")])
        self.assertEqual(len(extras.Brainstorms(state).records()), 5)  # bs-0003 kept its key: no event
        self.assertEqual(migrate.record_keys(state), 0)  # once: a record that keeps a key is left
        for key, _kind, _owner in textsrc.named(state):
            self.assertEqual(kept_key(root, key), key)  # every word a record keeps is a key now


class TitleTest(_Depot):
    """A text's title is one rule (storage.texts.title_of, kept on its head): the Rules tab and a ballot's title say
    the head's.
    """

    def test_the_rules_tab_and_a_ballot_say_the_head_s_title(self):
        docs = os.path.join(os.path.realpath(self.files), "docs")
        cases = {"lead.md": "Before the heading\n\n## Second level\n", "bare.md": "no heading at all\n"}
        cfg = dict(self.cfg, rules={"files": [os.path.join(docs, n) for n in cases]},
                   web={"docs": {"dirs": [docs], "base": docs}})  # fmt: skip
        for name, body in cases.items():
            path = self.file("docs/" + name, body)
            path = os.path.join(docs, name)
            self.texts.import_file(path, "rule")
            title = self.texts.head(path)["title"]
            self.assertEqual(title, {"lead.md": "Second level", "bare.md": "bare.md"}[name])
            tab = {f["path"]: f["title"] for f in rules.listing(self.state, cfg)["files"]}
            self.assertEqual(tab[path], title)
            self.assertEqual(round_title({"kind": "discuss", "input": path}, self.state), title)
        self.assertEqual(round_title({"kind": "discuss", "input": os.path.join(docs, "none.md")}, self.state),
                         KIND_LABELS["discuss"])  # fmt: skip


class ShowCommandTest(_Depot):
    """The command that shows a text is built once (briefs.show_command): an order's result names it too."""

    def test_an_order_s_result_names_the_one_command(self):
        key = "orders/ord-0001/out.md"
        self.texts.write(key, "# Out\n", RESULT_KIND, owner="ord-0001")
        typed = "depot:" + key  # as a person types it (shown_key), and the command takes it back (typed_key)
        self.assertEqual(extras.kept_shown(self.state, key),
                         t("extras.text_shown", text=typed, cmd=briefs.show_command(typed)))  # fmt: skip


class FindTest(_Depot):
    """A word a person types names a text by the one rule (key_of), whatever its form: a path from the current folder
    with no slash in it too; else an owner's texts.
    """

    def test_a_path_with_no_slash(self):
        self.files = os.path.realpath(self.files)  # the current folder is its real path (macOS: /private/var)
        path = self.file("plain.md", "# Plain\n")
        self.texts.import_file(path, "doc")
        here = os.getcwd()
        os.chdir(self.files)
        self.addCleanup(os.chdir, here)
        self.assertEqual(self.texts.find("plain.md"), [os.path.join(os.getcwd(), "plain.md")])
        self.texts.write("rounds/r1/report.md", "# R\n", ROUND_KIND, owner="r1")
        self.assertEqual(self.texts.find("r1"), ["rounds/r1/report.md"])


class TypedPathTest(_Depot):
    """A path a person types is a path from the current folder, as it always was (typed_key) — one shaped as a place of
    the depot's own (`topics/x.md`, the name a project's folder of topics often has) too: the round, the team-stack
    item and `texts show` take the file there; a key a record keeps is read as a key (kept_key), never a path again.
    """

    def setUp(self):
        super().setUp()
        self.files = os.path.realpath(self.files)  # the current folder is its real path (macOS: /private/var)
        self.idea = self.file("topics/idea.md", "# Idea\n\nopal\n")
        here = os.getcwd()
        os.chdir(self.files)
        self.addCleanup(os.chdir, here)

    def test_a_relative_path_shaped_as_a_place_is_the_file_here(self):
        key = typed_key(self.dir, "topics/idea.md")
        self.assertEqual(key, self.idea)
        b = bundle.build("discuss", self.cfg, key, state=self.state)  # the round reads the file, as before
        self.assertTrue("opal" in b.text(10000) and b.sources[0] == self.idea)
        h = self.texts.head(self.idea)
        self.assertEqual((h["kind"], h["source"]), ("input", self.idea))
        self.cli("tstack", "add", "--kind", "discuss", "--input", "topics/idea.md")
        self.assertEqual([o["input"] for o in TeamStack(self.state, self.cfg).objects()], [self.idea])
        self.assertIn("opal", self.cli("texts", "show", "topics/idea.md")[0])
        self.assertEqual(typed_key(self.dir, "depot:topics/idea.md"), "topics/idea.md")  # the place: the form says
        self.assertEqual(shown_key("topics/idea.md"), "depot:topics/idea.md")
        self.assertEqual(shown_key(self.idea), self.idea)

    def test_a_key_a_record_keeps_is_never_a_path_again(self):
        self.texts.write("topics/idea.md", "# Born\n", "topic")  # the depot's own place, beside the file here
        self.assertEqual(kept_key(self.dir, "topics/idea.md"), "topics/idea.md")
        self.assertEqual(kept_key(self.dir, os.path.join(self.dir, "topics", "idea.md")), "topics/idea.md")
        b = bundle.build("discuss", self.cfg, "topics/idea.md", state=self.state)  # handed on as its key
        self.assertTrue("# Born" in b.text(10000) and "opal" not in b.text(10000))
        self.assertEqual(round_title({"kind": "discuss", "input": "topics/idea.md"}, self.state), "Born")


class BornTest(_Depot):
    """Born in the depot: one answer (born) for write, sync, meet and `texts put`. A file a person named as a round's
    or a team-stack item's input — a brainstorm's included — is an input with its source (named): a document met
    before stays one, its source kept, and its edit comes in; write never takes a source away, whatever kind it is
    given. A topic the depot writes is born; so is a place of the depot's own.
    """

    def test_a_document_named_as_a_brainstorm_item_s_input_keeps_its_source(self):
        docs = os.path.join(os.path.realpath(self.files), "docs")
        p = os.path.join(docs, "design.md")
        self.file("docs/design.md", "# Design\n\nv1\n")
        asked = os.path.realpath(self.file("asked.md", "# Asked\n"))
        self.cfg.update(web={"docs": {"dirs": [docs], "base": docs}})
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((self.texts.head(p)["kind"], self.texts.head(p)["source"]), ("doc", p))
        TeamStack(self.state, self.cfg).add("brainstorm", title="x", input_path=p)
        rid = "2026-01-02-brainstorm"
        rec = {"id": rid, "kind": "brainstorm", "input": asked, "contexts": []}
        self.state.save(os.path.join(self.state.rounds_dir(), rid, "round.json"), rec)
        named = {(k, kind) for k, kind, _ in textsrc.named(self.state)}
        self.assertTrue({(p, "input"), (asked, "input")} <= named)  # nothing guessed from the kind
        self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual((self.texts.head(p)["kind"], self.texts.head(p)["source"]), ("doc", p))
        self.assertEqual((self.texts.head(asked)["kind"], self.texts.head(asked)["source"]), ("input", asked))
        with open(p, "w", encoding="utf-8") as f:
            f.write("# Design\n\nv2 edited\n")
        r = self.texts.sync(textsrc.sources(self.state, self.cfg))
        self.assertEqual(r["changed"], [p])
        self.assertEqual(self.texts.read(p), "# Design\n\nv2 edited\n")
        self.texts.write(p, "# Design\n\nv3\n", "topic")  # the strongest kind given: its source stays
        h = self.texts.head(p)
        self.assertEqual((h["kind"], h["source"]), ("topic", p))
        self.assertFalse(born(p, h))

    def test_one_answer(self):
        self.assertTrue(born("topics/a.md"))  # a place of the depot's own
        self.assertTrue(born("/x/a.md", {"source": None}))  # held with no source
        self.assertFalse(born("/x/a.md", {"source": "/x/a.md"}, "topic"))  # held with one: kept
        self.assertTrue(born("/x/a.md", None, "topic"))  # a kind only the depot writes, read once
        self.assertFalse(born("/x/a.md", None, "input"))
        for key in ("topics/a.md", "/x/a.md"):
            self.assertEqual(source_of(key, {"source": None}), None)


class NotShownWordsTest(_Depot):
    """Why a path is not shown: one set of words (rules.not_shown) for the Rules tab, a brief's and a document's 404."""

    def test_the_rules_tab_and_the_web_view_say_the_same(self):
        docs = os.path.join(os.path.realpath(self.files), "docs")
        notes, outside = self.file("docs/notes.txt", "notes\n"), self.file("out/brief.md", "# Brief\n")
        notes = os.path.join(docs, "notes.txt")
        sets = ["web.docs.dirs=" + json.dumps([docs]), "web.docs.base=" + docs]
        cfg = dict(self.cfg, rules={"files": [notes, outside]}, web={"docs": {"dirs": [docs], "base": docs}})
        tab = dict(rules.named(cfg)[1])
        self.assertEqual(tab, {notes: t("rules.not_md"), outside: t("rules.outside")})
        Stack(self.state, self.cfg).add("brief outside", brief=outside)
        web = Served(self.state, sets)
        try:
            doc = web.json("/api/doc?path=notes.txt")[1]["error"]
            brief = web.json("/api/brief/st-0001")[1]["error"]
            up = web.json("/api/doc?path=../out/brief.md")[1]["error"]
        finally:
            web.close()
        self.assertEqual(doc, t("webui.file_not_served", path="notes.txt", why=tab[notes]))
        self.assertEqual(brief, t("webui.brief_not_served", path=outside, why=tab[outside]))
        self.assertEqual(up, t("webui.file_not_served", path="../out/brief.md", why=tab[outside]))


class MissingFileWordsTest(_Depot):
    """No file there, a version kept: every reader says the last version is read, in the one phrase."""

    def test_briefs_meet_version_of_and_read_say_the_last_version(self):
        brief = self.file("b.md", "# Brief\n")
        Stack(self.state, self.cfg).add("one", brief=brief)
        os.unlink(brief)
        said = t("texts.last_version", why=t("texts.missing", where=brief))
        self.assertEqual(briefs.meet(self.state, self.cfg, brief, "test"), said)
        self.assertEqual(briefs.version_of(self.state, self.cfg, brief, "test"), (1, said))
        lines: list = []
        self.assertEqual(textsrc.read(self.state, self.cfg, brief, "input", "test", lines=lines), "# Brief\n")
        self.assertEqual(lines, [said])
        gone = os.path.join(self.files, "never.md")  # no version: why there is no text, the one set of words
        self.assertEqual(briefs.meet(self.state, self.cfg, gone, "test"), textsrc.not_imported(gone, 1000))
