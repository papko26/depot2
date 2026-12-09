"""The transcripts are small invented fixtures (tests/transcripts/)."""

import datetime
import json
import os
import shutil
import tempfile
from unittest import mock

from helpers import BRIEF_TEXT, GATES_ALL, audit_messages
from helpers import read_history as read_jsonl
from helpers import read_state as read_json
from test_extras import Base

from depot2 import effort
from depot2.agents import (
    AgentError,
    Agents,
    find_transcript,
    parse_usage,
    read_transcript,
)
from depot2.executors import cli_agent
from depot2.executors.cli_agent import action_arg
from depot2.stack import Stack
from depot2.tracks import Tracks

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "transcripts")
DONE = "a0f1c2d3e4b5a6978"  # finished: 4 turns (one message logged twice), 0.1525 MTok
LIVE = "b1e2d3c4f5a6b7c80"  # still running: 2 turns, 0.0265 MTok
SUB = os.path.join("-work-depot", "sess-0001", "subagents")
AT = datetime.datetime(2015, 11, 20, 12, 3, 30, tzinfo=datetime.UTC)  # 61 min after LIVE's last line


class AgentsBase(Base):
    def setUp(self):
        super().setUp()
        self.t.cfg["stack"].update(slots=2, queue_max=10)
        self.projects = tempfile.mkdtemp(prefix="team-agents-")
        shutil.copytree(os.path.join(FIXTURES, "-work-depot"), os.path.join(self.projects, "-work-depot"))
        self.t.cfg["agents"]["projects"] = self.projects
        self.brief = os.path.join(self.t.dir, "brief.md")
        with open(self.brief, "w") as f:
            f.write(BRIEF_TEXT)
        tr = Tracks(self.t.state, self.t.cfg)
        tr.add("Депо")
        tr.car_add("tr-0001", "тележка", stage="bogie")  # 0
        tr.car_add("tr-0001", "эскиз", brief=self.brief, size="M")
        tr.car_add("tr-0001", "второй эскиз", brief=self.brief)  # 2
        tr.car_add("tr-0001", "без брифа", stage="sketch")  # 3

    def tearDown(self):
        super().tearDown()
        shutil.rmtree(self.projects, ignore_errors=True)

    def team(self, *argv):
        return super().team(
            "--set",
            "deep_repo.clone=",
            "--set",
            "executor_bin=/nonexistent",
            "--set",
            "agents.projects=" + self.projects,
            "--set",
            "stack.slots=2",
            *argv,
        )

    def path(self, aid):
        return os.path.join(self.projects, SUB, f"agent-{aid}.jsonl")

    def car(self, ref):
        return Tracks(self.t.state, self.t.cfg).car(ref)[1]

    def agents(self):
        return Agents(self.t.state, self.t.cfg)

    def start(self, ref, role, *more):
        rc, out, err = self.team("agents", "start", ref, "--role", role, "--usage", "0.5", *more)
        self.assertEqual(rc, 0, err)
        return out.splitlines()[0]


class StartGateTest(AgentsBase):
    def test_the_role_the_window_and_one_live_agent_per_car(self):
        rc, _, err = self.team("agents", "start", "tr-0001:0", "--role", "plan", "--usage", "0.5")
        self.assertEqual(rc, 1)
        self.assertIn(
            "ворота: tr-0001:0 → «агент: проект» не пройдены: роль и этап — роль «проект»: вагон на этапе "
            "«тележка», а роль берёт этапы: «эскиз», «проект»",
            err,
        )
        self.assertIn("depot2 agents start tr-0001:0 --role plan --force --why «…»", err)
        rc, _, err = self.team("agents", "start", "tr-0001:1", "--role", "mergefix", "--usage", "0.5")
        self.assertIn(
            "роль «починка к мерджу»: вагон на этапе «эскиз», а роль берёт этапы: «приёмка», «в очереди»", err
        )
        self.assertFalse(self.t.state.path_exists(self.t.state.path("agents.json")))  # nothing written by a refusal
        # the usage window: no reading, no pass; at or over usage.stop_at, no pass
        rc, _, err = self.team("agents", "start", "tr-0001:0", "--role", "sketch")
        self.assertEqual(rc, 1)
        self.assertIn(
            "окно расхода — нет показания окна расхода: --usage X (доля или %), стоп 90 % (usage.stop_at)", err
        )
        rc, _, err = self.team("agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "99.5%")
        self.assertIn("окно расхода — окно 99.5 % ≥ стоп 90 % (usage.stop_at)", err)
        rc, _, err = self.team(
            "--set", "usage.stop_at=0.9", "agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "0.95"
        )
        self.assertIn("окно 95 % ≥ стоп 90 %", err)
        # through: the id alone on the first line, the record
        rc, out, err = self.team("agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "62", "--by", "lead")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.splitlines()[0], "ag-0001")
        self.assertIn("depot2 agents attach ag-0001 <run id>", out)
        ag = self.agents().get("ag-0001")
        self.assertEqual(
            (ag["car"], ag["role"], ag["by"], ag["state"], ag["usage"], ag["stop_at"]),
            ("tr-0001:0", "sketch", "lead", "live", 0.62, 0.9),
        )
        self.assertTrue(ag["started"])
        # a second agent on the car: refused while the first is live, with the command that ends it
        rc, _, err = self.team("agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "0.5")
        self.assertEqual(rc, 1)
        self.assertIn(
            "агент на вагоне — ag-0001 (эскиз) уже на вагоне: не привязан (depot2 agents attach ag-0001 "
            "<run id>); закончить — depot2 agents stop ag-0001 --why «…»",
            err,
        )
        rc, _, err = self.team("agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "0.5", "--force")
        self.assertIn("--force — только с причиной", err)
        rc, out, err = self.team(
            "agents", "start", "tr-0001:0", "--role", "sketch", "--force", "--why", "второй взгляд на эскиз"
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0002: ворота пройдены с --force (второй взгляд на эскиз): окно расхода — нет показания", out)
        ag = self.agents().get("ag-0002")
        self.assertTrue(ag["forced"])
        self.assertEqual(sorted(ag["gates"]), ["agent", "window"])
        hist = read_jsonl(self.t.state.path("agents-history.jsonl"))
        self.assertEqual([(h["event"], h["agent"]) for h in hist], [("start", "ag-0001"), ("start", "ag-0002")])
        self.assertTrue(hist[1]["forced"])
        # a car by its stack object: an object that is no car's is refused
        self.team("stack", "add", "--title", "не вагон")
        rc, _, err = self.team("agents", "start", "st-0001", "--role", "sketch", "--usage", "0.5")
        self.assertIn("st-0001 is no track's car", err)

    def test_usage_reads_a_share_or_percent(self):
        self.assertEqual(parse_usage("0.62"), 0.62)
        self.assertEqual(parse_usage("62"), 0.62)
        self.assertEqual(parse_usage("62%"), 0.62)
        self.assertEqual(parse_usage("1"), 1.0)
        for bad in ("lots", "150", "-3"):
            with self.assertRaises(AgentError):
                parse_usage(bad)
        _rc, _, err = self.team("--set", "usage.stop_at=0", "config")
        self.assertIn("usage.stop_at — доля окна расхода", err)


class BuildTest(AgentsBase):
    def test_a_build_goes_into_a_slot_through_the_dor(self):
        dor = ["--set", "gates.dor=" + json.dumps(GATES_ALL["dor"])]
        # no brief: the DoR refuses, beside the agents' own gates, in one line; nothing moves
        rc, _, err = self.team(*([*dor, "agents", "start", "tr-0001:3", "--role", "build"]))
        self.assertEqual(rc, 1)
        self.assertIn("окно расхода — нет показания", err)
        self.assertIn("DoR (вход в сборку) — нет брифа", err)
        self.assertIsNone(self.car("tr-0001:3").get("st"))
        # a brief: into a free slot, as `tracks car stack --start`
        rc, out, err = self.team(*([*dor, "agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.4"]))
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.splitlines()[0], "ag-0001")
        self.assertIn("tr-0001:1 → st-0001 in the stack queue", out)
        self.assertIn("tr-0001:1 → в работе (st-0001 на пути)", out)
        c = self.car("tr-0001:1")
        self.assertEqual((c["status"], c["stage"], c["st"]), ("running", "build", "st-0001"))
        self.assertEqual([o["id"] for o in Stack(self.t.state, self.t.cfg).in_slots()], ["st-0001"])
        self.assertEqual(self.agents().get("ag-0001")["st"], "st-0001")
        rc, out, _ = self.team("agents")
        self.assertIn("| ag-0001 | tr-0001:1 | сборка | оркестратор |", out)
        self.assertIn("| П1 st-0001 |", out)
        # a car in a slot already: a new build agent once the first is done, no second object
        self.team("agents", "stop", "ag-0001", "--why", "упал на тестах")
        self.assertEqual(self.start("tr-0001:1", "build"), "ag-0002")
        self.assertEqual(len(Stack(self.t.state, self.t.cfg).in_slots()), 1)
        # the slots full: the build's limit
        self.team("stack", "add", "--title", "другое")
        self.team("stack", "start", "st-0002")
        rc, _, err = self.team("agents", "start", "tr-0001:2", "--role", "build", "--usage", "0.4")
        self.assertIn("лимит колонки — no free line (2/2), stack.slots", err)
        self.assertIsNone(self.car("tr-0001:2").get("st"))

    def test_mergefix_takes_a_pr_in_the_acceptance(self):
        self.team("tracks", "car", "stack", "tr-0001:1", "--start")
        self.team("stack", "set", "st-0001", "--pr", "77")
        rc, _, err = self.team("stack", "post", "st-0001", "--ci", "green")
        self.assertEqual(rc, 0, err)
        self.assertEqual(Tracks(self.t.state, self.t.cfg).stage_of(self.car("tr-0001:1")), "acceptance")
        rc, _, err = self.team("agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.4")
        self.assertIn("роль «сборка»: вагон на этапе «приёмка»", err)
        self.assertEqual(self.start("tr-0001:1", "mergefix"), "ag-0001")
        rc, out, _ = self.team("agents")
        self.assertIn("| ПС1 st-0001 |", out)

    def test_docs_take_the_car_on_the_docs_in_its_slot(self):
        self.start("tr-0001:1", "build")
        rc, _, err = self.team("agents", "start", "tr-0001:1", "--role", "docs", "--usage", "0.5")
        self.assertEqual(rc, 1)
        self.assertIn(
            "ворота: tr-0001:1 → «агент: документация» не пройдены: роль и этап — роль «документация»: вагон "
            "на этапе «сборка», а роль берёт этап «документация» (он держит путь сборки): depot2 car stage "
            "tr-0001:1 docs",
            err,
        )
        self.assertIn("агент на вагоне — ag-0001 (сборка) уже на вагоне", err)
        rc, _, err = self.team("car", "stage", "tr-0001:1", "docs")
        self.assertEqual(rc, 0, err)
        rc, _, err = self.team("agents", "start", "tr-0001:1", "--role", "docs", "--usage", "0.5")
        self.assertEqual(rc, 1)  # the stage fits now; the build agent still live: a second one, refused
        self.assertNotIn("роль и этап", err)
        self.assertIn("агент на вагоне — ag-0001 (сборка) уже на вагоне", err)
        self.team("agents", "attach", "ag-0001", DONE)  # the build is done: its spend on the car
        self.assertEqual(self.start("tr-0001:1", "docs"), "ag-0002")
        ag = self.agents().get("ag-0002")
        self.assertEqual((ag["role"], ag["st"]), ("docs", "st-0001"))
        self.assertEqual([o["id"] for o in Stack(self.t.state, self.t.cfg).in_slots()], ["st-0001"])  # no new slot
        self.assertEqual(Tracks(self.t.state, self.t.cfg).stage_of(self.car("tr-0001:1")), "docs")
        rc, out, _ = self.team("agents")
        self.assertIn("| ag-0002 | tr-0001:1 | документация | оркестратор |", out)
        self.assertIn("| П1 st-0001 |", out)
        # its spend goes on the same car, after the build's
        self.team("agents", "attach", "ag-0002", LIVE)
        rc, out, err = self.team("agents", "stop", "ag-0002", "--why", "доки готовы")
        self.assertIn("ag-0002 остановлен: на вагон tr-0001:1 записано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.179)  # 0.1525 + 0.0265
        rows = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "agent_spent"]
        self.assertEqual([(h["agent"], h["car"]) for h in rows], [("ag-0001", "1"), ("ag-0002", "1")])
        # a car put on the docs out of a slot (only --force does it): the slot first, then the docs
        self.team("car", "stage", "tr-0001:2", "docs", "--force", "--why", "поправка")
        rc, _, err = self.team("agents", "start", "tr-0001:2", "--role", "docs", "--usage", "0.5")
        self.assertIn(
            "роль «документация»: этап «документация» держит путь сборки, а tr-0001:2 не на пути; на путь — "
            "depot2 tracks car stack tr-0001:2 --start, затем depot2 car stage tr-0001:2 docs",
            err,
        )


class TranscriptTest(AgentsBase):
    def test_the_reading_turns_spend_actions_and_state(self):
        rd = read_transcript(self.path(DONE))
        self.assertEqual(rd["turns"], 4)  # msg_01 is logged twice (thinking, tool_use): one turn, one usage
        self.assertEqual(rd["mtok"], 0.1525)
        self.assertEqual(rd["mtok"], effort.from_transcript(self.path(DONE)))  # the same sum as everywhere
        self.assertTrue(rd["finished"])
        self.assertEqual(rd["actions_n"], 4)
        self.assertEqual(
            [(a["name"], a["arg"]) for a in rd["actions"]],
            [
                ("Bash", "List the work folder"),
                ("Read", "/work/notes.md"),
                ("Agent", "Count the files"),
                ("SubagentHandback", ""),
            ],
        )
        self.assertNotIn("NEVER SHOWN", json.dumps(rd))  # no prompt, no report, no file text
        self.assertEqual(rd["last_at"], "2015-11-20T10:06:01.000Z")
        live = read_transcript(self.path(LIVE), tail=1)
        self.assertEqual((live["turns"], live["mtok"], live["finished"]), (2, 0.0265, False))
        self.assertEqual(
            live["actions"], [{"at": "2015-11-20T11:02:00.000Z", "name": "Edit", "arg": "/work/app/main.py"}]
        )
        self.assertNotIn("NEVER SHOWN", json.dumps(live))
        self.assertIsNone(read_transcript(os.path.join(self.projects, "none.jsonl")))
        self.assertEqual(action_arg("Bash", {"command": "git status"}), "git status")  # no description: the command
        self.assertEqual(len(action_arg("Bash", {"description": "x" * 200})), 80)
        ags = self.agents()
        ag = {"id": "ag-0009", "car": "tr-0001:1", "role": "build", "state": "live", "transcript": self.path(LIVE)}
        rd = ags.reading(ag)
        self.assertEqual(ags.status(ag, rd, now=AT - datetime.timedelta(minutes=50))[0], "working")
        self.assertEqual(ags.status(ag, rd, now=AT), ("silent", "молчит 1 ч 01 мин"))
        self.assertEqual(ags.status(dict(ag, transcript=None), None)[0], "unattached")
        self.assertEqual(ags.status(ag, None)[0], "lost")

    def test_a_grown_transcript_is_read_on_from_where_it_stopped(self):
        with open(self.path(DONE), "rb") as f:
            lines = f.read().splitlines(keepends=True)
        path = os.path.join(self.projects, "growing.jsonl")
        seeks = []
        real_open = open

        def spy_open(p, *a, **kw):
            f = real_open(p, *a, **kw)
            if p == path:
                real_seek = f.seek
                f.seek = lambda off, *x: (seeks.append(off), real_seek(off, *x))[1]
            return f

        def fresh():
            cli_agent._CACHE.pop(path, None)
            return read_transcript(path)

        with real_open(path, "wb") as f:
            f.write(b"".join(lines[:5]) + lines[5][:40])  # msg_02 (Read) half written
        with mock.patch("builtins.open", spy_open):
            first = read_transcript(path)
            self.assertIs(read_transcript(path), first)  # unchanged: the reading as it was, the file not opened
        self.assertEqual((first["turns"], first["actions_n"]), (1, 1))  # the half line waits
        with real_open(path, "ab") as f:
            f.write(lines[5][40:] + b"".join(lines[6:8]))
        with mock.patch("builtins.open", spy_open):
            grown = read_transcript(path)
        self.assertEqual(seeks, [0, sum(len(x) for x in lines[:5])])  # on from the last whole line
        self.assertEqual(grown, fresh())
        self.assertEqual([x["name"] for x in grown["actions"]], ["Bash", "Read", "Agent"])
        with real_open(path, "ab") as f:
            f.write(b"".join(lines[8:]).rstrip(b"\n"))  # the last line without its end, whole: read
        self.assertEqual(read_transcript(path), fresh())
        self.assertEqual(read_transcript(path)["mtok"], 0.1525)
        with real_open(path, "wb") as f:  # shorter: read anew
            f.write(b"".join(lines[:3]))
        self.assertEqual(read_transcript(path)["actions_n"], 1)
        with real_open(path, "ab") as f:
            f.write(b"".join(lines[3:8]))
        self.assertEqual([x["name"] for x in read_transcript(path, tail=1)["actions"]], ["Agent"])  # another tail: anew

    def test_attach_finds_the_transcript_by_the_agent_id(self):
        self.assertEqual(find_transcript(self.t.cfg, "agent-" + LIVE), self.path(LIVE))
        with self.assertRaises(AgentError):
            find_transcript(self.t.cfg, "../etc")
        self.start("tr-0001:1", "build")
        self.start("tr-0001:2", "sketch")
        rc, _, err = self.team("agents", "attach", "ag-0001", "a0000000000000000")
        self.assertEqual(rc, 1)
        self.assertIn("no transcript agent-a0000000000000000.jsonl under", err)
        rc, out, err = self.team("agents", "attach", "ag-0001", LIVE)
        self.assertEqual(rc, 0, err)
        self.assertIn(f"ag-0001 → {LIVE} ({self.path(LIVE)}): молчит", out)
        self.assertIn("ходов 2, потрачено", out)
        ag = self.agents().get("ag-0001")
        self.assertEqual((ag["agent_id"], ag["transcript"]), (LIVE, self.path(LIVE)))
        rc, _, err = self.team("agents", "attach", "ag-0002", LIVE)  # a live record's run is its own
        self.assertIn("%s is ag-0001's, and ag-0001 is live: stop it first" % LIVE, err)  # noqa: UP031
        rc, _, err = self.team("agents", "attach", "ag-0001", DONE)
        self.assertIn(f"ag-0001 is attached to {LIVE} already", err)
        rc, _, err = self.team("agents", "attach", "ag-0001", LIVE)  # the same link again: nothing changes
        self.assertEqual(rc, 0, err)
        # a transcript given by its path
        with self.assertRaisesRegex(AgentError, "no file"):
            self.agents().attach("ag-0002", DONE, os.path.join(self.projects, "x" * 256))
        other = os.path.join(self.projects, "elsewhere.jsonl")
        shutil.copy(self.path(DONE), other)
        rc, out, err = self.team("agents", "attach", "ag-0002", "c0ffee0000000001", "--transcript", other)
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.agents().get("ag-0002")["transcript"], other)


class SpendTest(AgentsBase):
    def test_the_spend_is_booked_on_the_car_once(self):
        Tracks(self.t.state, self.t.cfg).car_set("tr-0001:1", spent_mtok=1.0)  # the sketch's spend, by hand before
        self.start("tr-0001:1", "build")
        rc, out, err = self.team("agents", "attach", "ag-0001", DONE)
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001 закончил: на вагон tr-0001:1 записано", out)
        c = self.car("tr-0001:1")
        self.assertEqual(c["spent_mtok"], 1.1525)
        self.assertEqual(c["transcript"], self.path(DONE))
        self.assertEqual(Stack(self.t.state, self.t.cfg).get(c["st"])["spent_mtok"], 1.1525)  # its object shows it
        ag = self.agents().get("ag-0001")
        self.assertEqual((ag["state"], ag["booked"]["mtok"], ag["booked"]["turns"]), ("finished", 0.1525, 4))
        for _ in range(2):  # read again: booked once
            rc, out, err = self.team("agents", "--all")
            self.assertEqual(rc, 0, err)
            self.assertNotIn("записано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 1.1525)
        rows = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "agent_spent"]
        self.assertEqual([(h["agent"], h["spent_mtok"], h["total_mtok"]) for h in rows], [("ag-0001", 0.1525, 1.1525)])
        self.assertEqual(
            [h["event"] for h in read_jsonl(self.t.state.path("agents-history.jsonl"))], ["start", "attach", "finish"]
        )
        rc, out, _ = self.team("agents")
        self.assertIn("Живых агентов нет", out)
        rc, out, _ = self.team("agents", "--all")
        self.assertIn("| ag-0001 | tr-0001:1 | сборка |", out)
        self.assertIn("закончил", out)
        # a finished agent frees the car for the next one
        self.assertEqual(self.start("tr-0001:1", "build"), "ag-0002")

    def test_a_refused_start_still_books_an_agent_that_finished(self):
        self.t.state.init_git()
        self.start("tr-0001:2", "sketch")
        self.team("agents", "attach", "ag-0001", LIVE)
        with open(os.path.join(self.projects, SUB, f"agent-{LIVE}.meta.json"), "w") as f:
            json.dump({"finished": True}, f)
        rc, out, _err = self.team("agents", "start", "tr-0001:2", "--role", "plan")  # no --usage: refused
        self.assertEqual(rc, 1)
        self.assertIn("ag-0001 закончил: на вагон tr-0001:2 записано", out)
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0265)
        left = self.t.state.git(
            "status", "--porcelain", "--", "agents.json", "agents-history.jsonl", "tracks.json", "tracks-history.jsonl"
        ).stdout.strip()
        self.assertEqual(left, "")  # committed, not left over
        self.assertIn("team: agents: ag-0001 закончил", audit_messages(self.t.state))

    def test_an_agent_that_finishes_later_is_shown_not_settled_and_booked_by_settle(self):
        self.start("tr-0001:2", "sketch")
        self.team("agents", "attach", "ag-0001", LIVE)
        self.assertIsNone(self.car("tr-0001:2").get("spent_mtok"))
        meta = os.path.join(self.projects, SUB, f"agent-{LIVE}.meta.json")
        with open(meta, "w") as f:
            json.dump({"finished": True}, f)
        rc, out, err = self.team("agents")  # a reading: shown, the spend counted in memory, nothing booked
        self.assertEqual(rc, 0, err)
        self.assertIn("| ag-0001 | tr-0001:2 | эскиз |", out)
        self.assertIn(
            "закончил, не сведён: на вагон ещё не записано 0.0027%UW (0.026 MTok) — чтение не пишет "
            "(depot2 agents settle)",
            out,
        )
        self.assertNotIn("записано 0.0", out.split("Состояние:")[0].replace("не записано 0.0", ""))
        self.assertIsNone(self.car("tr-0001:2").get("spent_mtok"))
        v = json.loads(self.team("agents", "show", "ag-0001", "--json")[1])
        self.assertEqual(
            (v["state"], v["unsettled"], v["live"], v["unbooked_turns"], v["unbooked_mtok"]),
            ("finished", True, False, 2, 0.0265),
        )
        rc, out, err = self.team("agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001 закончил: на вагон tr-0001:2 записано", out)
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0265)
        self.assertIn("сводить нечего: все закончившие прогоны записаны", self.team("agents", "settle")[1])
        self.assertIn("Живых агентов нет", self.team("agents")[1])
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0265)  # once

    def test_a_reading_writes_no_file_and_makes_no_commit(self):
        import hashlib

        def files():
            out = {}
            for d, dirs, names in os.walk(self.t.state.root):
                dirs[:] = [x for x in dirs if x != ".git"]
                for n in names:
                    if n.startswith("depot.sqlite3"):  # the database: its commits are the audit's rows below
                        continue
                    p = os.path.join(d, n)
                    with open(p, "rb") as f:
                        out[os.path.relpath(p, self.t.state.root)] = (
                            hashlib.sha256(f.read()).hexdigest(),
                            os.stat(p).st_mtime_ns,
                        )
            return out

        self.t.state.init_git()
        self.start("tr-0001:1", "build")
        self.team("agents", "attach", "ag-0001", DONE)  # finished and booked
        self.start("tr-0001:2", "sketch")
        self.team("agents", "attach", "ag-0002", LIVE)
        with open(os.path.join(self.projects, SUB, "agent-%s.meta.json" % LIVE), "w") as f:  # noqa: UP031
            json.dump({"finished": True}, f)  # over, not settled
        before, audit = files(), audit_messages(self.t.state)
        status = self.t.state.git("status", "--porcelain").stdout
        for argv in (
            ("agents",),
            ("agents", "--all"),
            ("agents", "--json"),
            ("agents", "--all", "--json"),
            ("agents", "show", "ag-0001"),
            ("agents", "show", "ag-0002"),
            ("agents", "show", "ag-0002", "--json"),
            ("agent", "show", "ag-0001", "--json"),
        ):
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
            self.assertNotIn("записано 0.0", out.replace("не записано 0.0", ""), argv)
        self.assertEqual(files(), before)  # not a file changed, not one touched
        self.assertEqual(audit_messages(self.t.state), audit)  # no commit
        self.assertEqual(self.t.state.git("status", "--porcelain").stdout, status)
        self.assertIsNone(self.car("tr-0001:2").get("spent_mtok"))
        self.assertEqual(self.agents().get("ag-0002")["state"], "live")
        # settle: under the lock, booked and committed
        rc, out, err = self.team("agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0002 закончил: на вагон tr-0001:2 записано", out)
        self.assertIn("team: agents settle: ag-0002 закончил", audit_messages(self.t.state).splitlines()[-1])
        self.assertEqual(self.t.state.git("status", "--porcelain").stdout, status)  # what it wrote is committed

    def test_a_listing_reads_only_the_live_logs_and_takes_no_lock(self):
        from depot2 import agents as agents_mod

        self.t.state.init_git()
        self.start("tr-0001:1", "build")
        self.team("agents", "attach", "ag-0001", DONE)  # finished and booked
        self.start("tr-0001:2", "sketch")
        self.team("agents", "attach", "ag-0002", LIVE)
        read = []
        real = agents_mod.read_transcript

        def counted(path, *rest):
            read.append(path)
            return real(path, *rest)

        with mock.patch.object(agents_mod, "read_transcript", counted):
            with self.t.state.lock():  # another command holds the state's lock: a listing waits for nothing
                rc, out, err = self.team("agents")
            self.assertEqual(rc, 0, err)
            self.assertIn("| ag-0002 | tr-0001:2 |", out)
            self.assertNotIn("ag-0001", out)
            self.assertNotIn(self.path(DONE), read)  # a finished one's log is not opened for the live table
            self.assertIn(self.path(LIVE), read)
            del read[:]
            self.assertIn("| ag-0001 | tr-0001:1 |", self.team("agents", "--all")[1])
            self.assertIn(self.path(DONE), read)  # --all shows it, so it reads it
        with open(os.path.join(self.projects, SUB, "agent-%s.meta.json" % LIVE), "w") as f:  # noqa: UP031
            json.dump({"finished": True}, f)
        with self.t.state.lock():  # something to book: a reading still waits for nothing and books nothing
            rc, out, err = self.team("agents")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0002 | tr-0001:2 | эскиз | оркестратор", out)
        self.assertIn("не сведён", out)
        self.assertIsNone(self.car("tr-0001:2").get("spent_mtok"))
        rc, out, err = self.team("agents", "settle")  # the lock for that write, then committed
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0002 закончил: на вагон tr-0001:2 записано", out)
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0265)
        left = self.t.state.git(
            "status", "--porcelain", "--", "agents.json", "agents-history.jsonl", "tracks.json", "tracks-history.jsonl"
        ).stdout.strip()
        self.assertEqual(left, "")
        self.assertIn("team: agents settle: ag-0002 закончил", audit_messages(self.t.state).splitlines()[-1])

    def test_stop_records_it_and_books_the_spend_so_far(self):
        self.start("tr-0001:2", "plan")
        self.team("agents", "attach", "ag-0001", LIVE)
        with self.assertRaises(SystemExit):  # argparse: --why is required
            self.team("agents", "stop", "ag-0001")
        rc, out, err = self.team("agents", "stop", "ag-0001", "--why", "ушёл не туда")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001 остановлен (ушёл не туда): процесс останавливает оркестратор", out)
        self.assertIn("ag-0001 остановлен: на вагон tr-0001:2 записано", out)
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0265)
        ag = self.agents().get("ag-0001")
        self.assertEqual(
            (ag["state"], ag["stopped"]["why"], ag["stopped"]["by"]), ("stopped", "ушёл не туда", "оркестратор")
        )
        rc, _, err = self.team("agents", "stop", "ag-0001", "--why", "ещё раз")
        self.assertIn("ag-0001 is остановлен already", err)
        rc, out, _ = self.team("agents", "show", "ag-0001")
        self.assertIn("## ag-0001 — проект, tr-0001:2", out)
        self.assertIn("- состояние: остановлен", out)
        self.assertIn("ходов: 2; потрачено: ", out)
        self.assertIn("(записано на вагон)", out)
        self.assertIn("Последние действия (2 из 2):", out)
        self.assertIn(" Grep: def settle", out)
        self.assertIn(" Edit: /work/app/main.py", out)
        self.assertNotIn("NEVER SHOWN", out)


class BackgroundTest(AgentsBase):
    """A run that ended its turn to wait for its own background work is alive: «ждёт фон», never settled."""

    BG = "c2d3e4f5a6b7c8d90"
    WAIT = ("--set", "agents.bg_max_min=100000000")  # the invented log is old against the real clock

    def setUp(self):
        super().setUp()
        self.t.cfg["agents"]["bg_max_min"] = None

    def line(self, n, kind, content, **more):
        e = {"agentId": self.BG, "uuid": "w%02d" % n, "timestamp": "2015-11-20T12:%02d:00.000Z" % n, "type": kind}  # noqa: UP031
        e["message"] = {"role": kind, "content": content}
        if kind == "assistant":
            e["message"].update(id="msg_w%02d" % n, usage={"input_tokens": 1, "output_tokens": 10})  # noqa: UP031
        e.update(more)
        return json.dumps(e) + "\n"

    def write(self, *lines, meta=None, mode="a"):
        path = self.path(self.BG)
        with open(path, mode) as f:
            f.write("".join(lines))
        if meta is not None:
            with open(path[: -len(".jsonl")] + ".meta.json", "w") as f:
                json.dump(meta, f)
        return path

    def notice(self, n, task, status=None, kind="text"):
        tags = "<task-id>%s</task-id>" % task + ("<status>%s</status>" % status if status else "")  # noqa: UP031
        text = "<task-notification>%s<summary>done</summary></task-notification>" % tags  # noqa: UP031
        if kind == "attachment":
            return json.dumps({"type": "attachment", "attachment": {"type": "queued_command", "prompt": text}}) + "\n"
        return self.line(n, "user", text if kind == "str" else [{"type": "text", "text": text}])

    def use(self, n, tid, name, **inp):
        return self.line(n, "assistant", [{"type": "tool_use", "id": tid, "name": name, "input": inp}])

    def result(self, n, tid, text, rec=None, error=False):
        b = {"type": "tool_result", "tool_use_id": tid, "content": text}
        if error:
            b["is_error"] = True
        return self.line(n, "user", [b], **({"toolUseResult": rec} if rec else {}))

    def test_the_reading_counts_the_background_work_still_open(self):
        bash = self.use(
            1, "tu_b1", "Bash", command="make heavy", description="Run the heavy suite", run_in_background=True
        )
        path = self.write(
            self.line(0, "user", "Build it."),
            bash,
            self.result(2, "tu_b1", "Command running in background with ID: bgjob01.", {"backgroundTaskId": "bgjob01"}),
            self.line(3, "assistant", [{"type": "text", "text": "Waiting for the heavy run."}]),
            meta={"finished": True},
            mode="w",
        )
        rd = read_transcript(path)
        self.assertEqual((rd["finished"], rd["background"], rd["waits_bg"]), (False, 1, True))
        self.write(  # a watch, named by its result's text alone; its events close nothing, its stop does
            self.use(4, "tu_m1", "Monitor", command="tail -f log", description="Watch the log"),
            self.result(5, "tu_m1", "Monitor started (task watch01, expires in 30m)."),
            self.use(6, "tu_x1", "Bash", command="false", run_in_background=True),
            self.result(7, "tu_x1", "Permission denied.", error=True),  # started nothing
            self.notice(8, "watch01"),
        )
        self.assertEqual(read_transcript(path)["background"], 2)
        self.write(self.use(9, "tu_s1", "TaskStop", task_id="watch01"))
        self.assertEqual(read_transcript(path)["background"], 1)
        self.write(self.notice(10, "bgjob01", "completed", kind="attachment"))
        rd = read_transcript(path)
        self.assertEqual((rd["finished"], rd["background"], rd["waits_bg"]), (True, 0, False))
        self.write(
            bash.replace("tu_b1", "tu_b2"), self.result(11, "tu_b2", "Command running in background with ID: bgjob02.")
        )
        self.assertEqual(read_transcript(path)["background"], 1)
        self.write(self.notice(12, "bgjob02", "failed", kind="str"))
        self.assertEqual(read_transcript(path)["background"], 0)
        self.write(bash.replace("tu_b1", "tu_b3"), self.result(13, "tu_b3", "with ID: bgjob03."))
        self.write(meta={"finished": True, "stoppedByUser": True})  # its user's stop ends it all the same
        self.assertEqual(read_transcript(path)["finished"], True)
        self.write(meta={"finished": True})
        self.assertEqual(read_transcript(path)["waits_bg"], True)
        self.write(  # a watch that expires: open until the log goes past its expiry
            self.use(14, "tu_m2", "Monitor", command="tail -f log2", description="Watch"),
            self.result(15, "tu_m2", "Monitor started.", {"taskId": "watch02", "timeoutMs": 120000}),
        )
        self.assertEqual(read_transcript(path)["background"], 2)
        self.write(self.line(17, "assistant", [{"type": "text", "text": "Still waiting."}]))
        self.assertEqual(read_transcript(path)["background"], 1)
        self.write(self.use(18, "tu_h1", "SubagentHandback", message="done"))  # its hand-back: its run is over
        self.assertEqual(read_transcript(path)["finished"], True)

    def agent_notice(self, task, waits):
        """A nested agent's notice, completed: it finished, or (waits) it stopped to wait for work of its own."""
        note = "This agent stopped with background work of its own still running. It may resume when that completes."
        said = ("is waiting on its own background work", note) if waits else ("finished", "")
        text = (
            "<task-notification>\n<task-id>%s</task-id>\n<status>completed</status>\n"  # noqa: UP031
            '<summary>Agent "Check the docs" %s</summary>\n<note>%s</note>\n<result>…</result>\n</task-notification>'
            % (task, *said)
        )
        att = {"type": "queued_command", "prompt": text, "origin": {"kind": "task-notification"}}
        return json.dumps({"type": "attachment", "attachment": att}) + "\n"

    def test_a_nested_agents_notice_that_it_waits_on_its_own_work_closes_nothing(self):
        launched = {"isAsync": True, "status": "async_launched", "agentId": "nst0001"}
        path = self.write(
            self.line(0, "user", "Build it."),
            # the runner logs the Agent tool's flag as text; its result's record says it runs in the background
            self.use(1, "tu_a1", "Agent", description="Check the docs", run_in_background="true"),
            self.result(2, "tu_a1", "Async agent launched successfully. agentId: nst0001", launched),
            self.use(3, "tu_a2", "Agent", description="Answer now"),  # a nested agent the run waits for: no task
            self.result(4, "tu_a2", "The answer.", {"status": "completed", "agentId": "nst0002"}),
            self.line(5, "assistant", [{"type": "text", "text": "Waiting for the check."}]),
            meta={"finished": True},
            mode="w",
        )
        rd = read_transcript(path)
        self.assertEqual((rd["finished"], rd["background"], rd["waits_bg"]), (False, 1, True))
        self.write(self.agent_notice("nst0001", waits=True))  # completed, and it goes on: the run still waits
        self.assertEqual(read_transcript(path)["background"], 1)
        self.write(self.agent_notice("nst0001", waits=False))
        rd = read_transcript(path)
        self.assertEqual((rd["finished"], rd["background"]), (True, 0))
        self.write(self.result(2, "tu_a1", "Async agent launched successfully. agentId: nst0001", launched))
        self.assertEqual(read_transcript(path)["background"], 0)  # its result read again opens nothing
        self.write(
            self.use(6, "tu_a3", "Agent", description="Check the docs again"),
            self.result(7, "tu_a3", "Async agent launched successfully.", dict(launched, agentId="nst0003")),
            self.agent_notice("nst0003", waits=True),
        )
        self.assertEqual(read_transcript(path)["background"], 1)
        hand_back = {"kind": "peer", "from": "nst0003", "senderTaskId": "nst0003", "handback": True}
        self.write(self.line(8, "user", "Its report.", origin=dict(hand_back, handback=None)))  # a message, no more
        self.assertEqual(read_transcript(path)["background"], 1)
        self.write(self.line(9, "user", "Its report.", origin=hand_back))  # its hand-back: it is done
        rd = read_transcript(path)
        self.assertEqual((rd["finished"], rd["background"]), (True, 0))

    def test_a_run_that_waits_for_its_background_work_is_live_and_not_settled(self):
        self.write(
            self.line(0, "user", "Build it."),
            self.use(1, "tu_b1", "Bash", command="make heavy", run_in_background=True),
            self.result(2, "tu_b1", "running", {"backgroundTaskId": "bgjob01"}),
            self.line(3, "assistant", [{"type": "text", "text": "Waiting."}]),
            meta={"finished": True},
            mode="w",
        )
        self.start("tr-0001:1", "build")
        self.team(*self.WAIT, "agents", "attach", "ag-0001", self.BG)
        rc, out, err = self.team(*self.WAIT, "agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.agents().get("ag-0001")["state"], "live")  # not settled: alive
        v = json.loads(self.team(*self.WAIT, "agents", "show", "ag-0001", "--json")[1])
        self.assertEqual(
            (v["state"], v["state_ru"], v["live"], v["unsettled"]), ("background", "ждёт фон", True, False)
        )
        self.assertRegex(v["state_text"], r"^ждёт фон .+: своих фоновых задач открыто — 1; продолжит")
        o = json.loads(self.team(*self.WAIT, "stack", "--json")[1])["in_slots"][0]
        self.assertEqual((o["agent"]["id"], o["agent"]["state"]), ("ag-0001", "background"))  # its path shows it
        self.assertIn("| ag-0001 | tr-0001:1 | сборка |", self.team(*self.WAIT, "agents")[1])
        # agents.bg_max_min after its last line: that work never ended, the run is over all the same
        v = json.loads(self.team("agents", "show", "ag-0001", "--json")[1])
        self.assertEqual((v["state"], v["unsettled"]), ("finished", True))
        self.write(self.notice(4, "bgjob01", "completed", kind="str"))  # its work done, its turn over
        rc, out, err = self.team(*self.WAIT, "agents", "settle")
        self.assertIn("ag-0001 закончил: на вагон tr-0001:1 записано", out)
        self.assertEqual(self.agents().get("ag-0001")["state"], "finished")


class JsonTest(AgentsBase):
    def test_agents_json_and_the_stack_json_agent(self):
        self.start("tr-0001:1", "build")
        self.team("agents", "attach", "ag-0001", LIVE)
        rc, out, err = self.team("agents", "--json")
        self.assertEqual(rc, 0, err)
        j = json.loads(out)
        self.assertEqual((j["v"], j["all"], j["silent_min"], j["stop_at"]), (1, False, 20, 0.9))
        self.assertEqual([r["role"] for r in j["roles"]], ["sketch", "plan", "build", "docs", "mergefix"])
        a = j["agents"][0]
        for k in (
            "id",
            "car",
            "role",
            "role_ru",
            "by",
            "started",
            "state",
            "state_ru",
            "state_text",
            "live",
            "turns",
            "spent_mtok",
            "spent_text",
            "last_action",
            "last_at",
            "actions",
            "agent_id",
            "transcript",
            "slot",
        ):
            self.assertIn(k, a)
        self.assertEqual((a["id"], a["state"], a["turns"], a["spent_mtok"]), ("ag-0001", "silent", 2, 0.0265))
        self.assertEqual(a["slot"], {"object": "st-0001", "where": "slot", "n": "П1"})
        rc, out, err = self.team("agents", "show", "ag-0001", "--json")
        self.assertEqual(json.loads(out)["last_action"]["name"], "Edit")
        rc, out, err = self.team("stack", "--json")
        o = json.loads(out)["in_slots"][0]
        self.assertEqual((o["id"], o["car"]), ("st-0001", "tr-0001:1"))
        self.assertEqual(
            {k: o["agent"][k] for k in ("id", "role", "state", "turns", "spent_mtok")},
            {"id": "ag-0001", "role": "build", "state": "silent", "turns": 2, "spent_mtok": 0.0265},
        )
        self.assertEqual(o["agent"]["last_action"]["arg"], "/work/app/main.py")
        rc, out, err = self.team("stack", "--md")
        row = next(x for x in out.splitlines() if x.startswith("| П1 | путь | st-0001 "))
        self.assertRegex(
            row,
            r"\| агент ag-0001 \(сборка\): молчит [^|]*; последнее — Edit: /work/app/main\.py "
            r"\(\d\d:\d\d\) \|",
        )
        # done: no live agent on the object
        self.team("agents", "stop", "ag-0001", "--why", "готово")
        o = json.loads(self.team("stack", "--json")[1])["in_slots"][0]
        self.assertIsNone(o["agent"])
        self.assertIsNone(read_json(self.t.state.path("stack.json"))["objects"][0].get("agent"))  # never stored
        row = next(x for x in self.team("stack", "--md")[1].splitlines() if x.startswith("| П1 | путь | st-0001 "))
        self.assertNotIn("ag-0001", row)  # no live agent: the status as stored
