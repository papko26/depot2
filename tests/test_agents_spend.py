"""The spend by the turns: a booking takes the turns after `booked_upto` (a run resumed after its hand-back too), the
context of a run and of its car, and `depot2 migrate` booking once what the bookings of before left out. The
transcripts are cut and grown from the invented fixtures (tests/transcripts/).
"""

import datetime
import json
import os

from helpers import read_history as read_jsonl
from helpers import read_state as read_json
from helpers import slurp
from helpers import write_state as write_json
from test_agents import DONE, LIVE, SUB, AgentsBase

from depot2.agents import read_transcript
from depot2.executors import cli_agent
from depot2.tracks import Tracks

RESUMED = "c2d3e4f5a6b7c8d90"  # DONE cut after its second turn, then grown: a run resumed after its hand-back
TURNS = [
    ("2015-11-20T10:00:05.100Z", 0.035003, 20003),
    ("2015-11-20T10:01:00.000Z", 0.021252, 105002),
    ("2015-11-20T10:02:00.000Z", 0.040002, 204002),
    ("2015-11-20T10:06:00.000Z", 0.056251, 301001),
]


def now_ts(minutes_ago=0):
    d = datetime.datetime.now(datetime.UTC) - datetime.timedelta(minutes=minutes_ago)
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


class SpendBase(AgentsBase):
    def setUp(self):
        super().setUp()
        with open(self.path(DONE), "rb") as f:
            self.lines = f.read().splitlines(keepends=True)  # 1-3 msg_01, 5 msg_02, 7 msg_03, 9 msg_04 (hand-back)

    def write(self, aid, lines, finished, mode="wb"):
        with open(self.path(aid), mode) as f:
            f.write(b"".join(lines))
        meta = {"agentType": "general-purpose", "description": "invented"}
        if finished:
            meta["finished"] = True
        with open(os.path.join(self.projects, SUB, "agent-%s.meta.json" % aid), "w") as f:  # noqa: UP031
            json.dump(meta, f)

    def fresh(self, line, ts):
        """A fixture line with another time (a turn of now)."""
        e = json.loads(line)
        e["timestamp"] = ts
        return (json.dumps(e) + "\n").encode()

    def spent_rows(self):
        return [
            (h["agent"], h["spent_mtok"], h.get("turns"), h.get("upto"), h.get("why"))
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] == "agent_spent"
        ]

    def events(self):
        return [h["event"] for h in read_jsonl(self.t.state.path("agents-history.jsonl"))]

    def booked_first_part(self, ref="tr-0001:1", role="build"):
        """ag-0001 on ref: the first two turns, finished and booked."""
        self.write(RESUMED, self.lines[:7], finished=True)
        self.start(ref, role)
        rc, out, err = self.team("agents", "attach", "ag-0001", RESUMED)
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001 закончил: на вагон %s записано" % ref, out)  # noqa: UP031


class ReaderTest(SpendBase):
    def test_the_reading_gives_every_turn_its_time_price_and_context(self):
        rd = read_transcript(self.path(DONE))
        self.assertEqual([(x["at"], round(x["mtok"], 6), x["ctx"]) for x in rd["per_turn"]], TURNS)
        self.assertEqual(round(sum(x["mtok"] for x in rd["per_turn"]), 4), rd["mtok"])
        self.assertEqual((rd["turns"], rd["ctx"], rd["ctx_max"]), (4, 301001, 301001))
        self.assertEqual(rd["bytes"], os.path.getsize(self.path(DONE)))
        live = read_transcript(self.path(LIVE))
        self.assertEqual((live["ctx"], live["ctx_max"]), (52001, 52001))
        self.write(RESUMED, self.lines[:7], finished=False)
        cut = read_transcript(self.path(RESUMED))
        self.assertEqual((cut["turns"], cut["bytes"]), (2, sum(len(x) for x in self.lines[:7])))
        self.write(RESUMED, self.lines[7:], finished=True, mode="ab")
        self.assertEqual(read_transcript(self.path(RESUMED))["per_turn"], rd["per_turn"])  # read on: the same turns

    def test_one_log_gives_its_run_and_transcript_one_spend(self):
        """The log of a finished run, as the runner writes it (a streamed message logged once per block, a request's
        line, tool results, a hand-back): the run `agents attach` books and `--transcript` on another car read one
        number, by one reader — the executor's.
        """
        self.start("tr-0001:1", "build")
        rc, out, err = self.team("agents", "attach", "ag-0001", DONE)
        self.assertEqual(rc, 0, err)
        booked = self.car("tr-0001:1")["spent_mtok"]
        read = []
        with mock_read(cli_agent, read, cli_agent.read_transcript):
            rc, out, err = self.team("tracks", "car", "set", "tr-0001:2", "--transcript", self.path(DONE))
        self.assertEqual(rc, 0, err)
        self.assertEqual(read, [self.path(DONE)])  # through the executor named by the config
        self.assertIn("0.1525 MTok из транскрипта", out)
        self.assertEqual((self.car("tr-0001:2")["spent_mtok"], booked), (0.1525, 0.1525))
        # no file, no turn with its usage: refused, nothing written
        empty = os.path.join(self.projects, "empty.jsonl")
        with open(empty, "w") as f:
            f.write(self.lines[0].decode() + "not json\n")
        for path, said in ((empty, "в транскрипте нет хода с расходом"), (empty + ".none", "нет транскрипта")):
            rc, _, err = self.team("tracks", "car", "set", "tr-0001:3", "--transcript", path)
            self.assertEqual(rc, 1)
            self.assertIn(said, err)
        self.assertIsNone(self.car("tr-0001:3").get("spent_mtok"))


class IncrementTest(SpendBase):
    def test_a_run_resumed_after_its_hand_back_is_booked_by_its_new_turns(self):
        self.booked_first_part()
        ag = self.agents().get("ag-0001")
        self.assertEqual(ag["booked"]["mtok"], 0.0563)
        self.assertEqual(
            ag["booked_upto"], {"n": 2, "at": "2015-11-20T10:01:00.000Z", "bytes": sum(len(x) for x in self.lines[:7])}
        )
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.0563)
        # resumed: the log says it works again (no `finished`), a turn of now — not booked while it works
        self.write(RESUMED, [self.fresh(x, now_ts()) for x in self.lines[7:9]], finished=False, mode="ab")
        rc, out, err = self.team("agents", "--all")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("ag-0001: после сдачи", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.0563)
        rc, out, err = self.team("agents", "show", "ag-0001")
        self.assertIn(
            "- ходов: 3; потрачено: 0.0096%UW (0.096 MTok); на вагон записано 0.0056%UW (0.056 MTok), ещё не "
            "записано 0.004%UW (0.04 MTok) (ходов после записи: 1)",
            out,
        )
        self.assertIn("- контекст: сейчас 204 тыс., пик 204 тыс.", out)
        v = json.loads(self.team("agents", "show", "ag-0001", "--json")[1])
        self.assertEqual(
            (v["turns"], v["booked_mtok"], v["unbooked_turns"], v["unbooked_mtok"], v["ctx"], v["ctx_max"]),
            (3, 0.0563, 1, 0.04, 204002, 204002),
        )
        # the numbers go out with their texts, as the lines above write them: the page formats none of its own
        self.assertEqual(
            (v["spent_text"], v["booked_text"], v["unbooked_text"], v["by_car_text"]),
            (
                "0.0096%UW (0.096 MTok)",
                "0.0056%UW (0.056 MTok)",
                "0.004%UW (0.04 MTok)",
                {"tr-0001:1": "0.0056%UW (0.056 MTok)"},
            ),
        )
        self.assertEqual((v["ctx_text"], v["ctx_max_text"], v["ctx_ceiling_text"]), ("204 тыс.", "204 тыс.", "—"))
        # it hands back again: a reading books nothing; settled, the new turns go on the car, and the bookings add up
        # to the log
        self.write(RESUMED, self.lines[9:], finished=True, mode="ab")
        rc, out, err = self.team("agents", "--all")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("дописано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.0563)
        rc, out, err = self.team("agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001: после сдачи ещё ходов 2 — на вагон tr-0001:1 дописано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], read_transcript(self.path(RESUMED))["mtok"])  # 0.1525
        for argv in (("agents", "settle"), ("agents", "--all")):  # again: nothing booked twice
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
            self.assertNotIn("дописано", out)
            self.assertNotIn("закончил: на вагон", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.1525)
        self.assertEqual(self.spent_rows(), [("ag-0001", 0.0563, 2, 2, None), ("ag-0001", 0.0962, 2, 4, None)])
        self.assertEqual(self.events(), ["start", "attach", "finish", "book"])
        ag = self.agents().get("ag-0001")
        self.assertEqual((ag["booked"]["mtok"], ag["booked"]["turns"], ag["booked_upto"]["n"]), (0.1525, 4, 4))
        self.assertEqual(
            self.car("tr-0001:1")["ctx"],
            {
                "max": 301001,
                "max_by": "ag-0001",
                "last": 301001,
                "last_by": "ag-0001",
                "last_at": "2015-11-20T10:06:00.000Z",
            },
        )

    def test_a_resumed_run_that_falls_silent_is_booked_and_a_stopped_one_too(self):
        self.write(RESUMED, self.lines[:7], finished=False)
        self.start("tr-0001:2", "sketch")
        self.team("agents", "attach", "ag-0001", RESUMED)
        _rc, out, _err = self.team("agents", "stop", "ag-0001", "--why", "эскиз готов")
        self.assertIn("ag-0001 остановлен: на вагон tr-0001:2 записано", out)
        # the same run goes on (the orchestrator gave it the build) and never says it finished: silent, it rests
        self.write(RESUMED, [self.fresh(x, now_ts(30)) for x in self.lines[7:9]], finished=False, mode="ab")
        _rc, out, _err = self.team("--set", "agents.silent_min=60", "agents", "settle")
        self.assertNotIn("дописано", out)  # 30 min: still working
        _rc, out, _err = self.team("agents", "settle")
        self.assertIn("ag-0001: после сдачи ещё ходов 1 — на вагон tr-0001:2 дописано", out)
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], 0.0963)
        self.assertEqual(self.agents().get("ag-0001")["state"], "stopped")  # its record stays as it was

    def test_lines_without_a_turn_are_read_once_and_a_gone_car_is_written_down(self):
        from depot2 import agents as agents_mod

        self.booked_first_part()
        self.write(RESUMED, [self.lines[8]], finished=True, mode="ab")  # a line, no turn
        rc, out, err = self.team("agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.events(), ["start", "attach", "finish", "book"])
        ag = self.agents().get("ag-0001")
        self.assertEqual((ag["booked_upto"]["n"], ag["booked_upto"]["bytes"]), (2, os.path.getsize(self.path(RESUMED))))
        read, real = [], agents_mod.read_transcript
        cli_agent._CACHE.clear()
        with mock_read(agents_mod, read, real):
            self.team("agents", "settle")
        self.assertNotIn(self.path(RESUMED), read)  # no longer than the bytes read: not opened
        self.assertEqual(len(self.spent_rows()), 1)
        # the car is gone (an invented ref): the turns are read, the record says where they did not go
        d = read_json(self.t.state.path("agents.json"))
        d["agents"][0]["car"] = "tr-0009:1"
        write_json(self.t.state.path("agents.json"), d)
        self.write(RESUMED, self.lines[9:], finished=True, mode="ab")
        rc, out, err = self.team("agents", "settle")
        self.assertEqual(rc, 0, err)
        self.assertIn("⚠ ag-0001: 0.0056%UW (0.056 MTok) не записано — вагона tr-0009:1 нет (нет трека tr-0009)", out)
        up = self.agents().get("ag-0001")["booked_upto"]
        self.assertEqual((up["n"], up["unbooked"]["turns"], up["unbooked"]["mtok"]), (3, 1, 0.0562))
        self.assertEqual(len(self.spent_rows()), 1)
        self.assertNotIn("⚠", self.team("agents", "settle")[1])  # once


class mock_read:
    """agents.read_transcript counted: the paths it opened go into `read`."""

    def __init__(self, mod, read, real) -> None:
        from unittest import mock

        self.p = mock.patch.object(
            mod, "read_transcript", lambda path, *rest: (read.append(path), real(path, *rest))[1]
        )

    def __enter__(self):  # noqa: ANN204
        return self.p.__enter__()

    def __exit__(self, *exc):  # noqa: ANN204
        return self.p.__exit__(*exc)


class CarSpendTest(SpendBase):
    def test_car_show_has_the_spend_and_the_context_now_and_at_its_peak(self):
        self.booked_first_part()
        self.start("tr-0001:1", "build")  # the next run on the car, live
        self.write(LIVE, [], finished=False, mode="ab")
        self.team("agents", "attach", "ag-0002", LIVE)
        rc, out, err = self.team("car", "show", "tr-0001:1")
        self.assertEqual(rc, 0, err)
        self.assertIn(
            "Потрачено: 0.0056%UW (0.056 MTok). Контекст: сейчас 52 тыс. (ag-0002); последний записанный "
            "105 тыс. (ag-0001); пик 105 тыс. (ag-0001).",
            out,
        )
        j = json.loads(self.team("car", "show", "tr-0001:1", "--json")[1])
        self.assertEqual(
            j["spend"],
            {
                "spent_mtok": 0.0563,
                "spent_text": "0.0056%UW (0.056 MTok)",
                "ctx": {
                    "max": 105002,
                    "max_by": "ag-0001",
                    "last": 105002,
                    "last_by": "ag-0001",
                    "last_at": "2015-11-20T10:01:00.000Z",
                    "now": 52001,
                    "now_by": "ag-0002",
                },
                "ctx_text": {"now": "52 тыс.", "last": "105 тыс.", "max": "105 тыс."},
            },
        )
        rc, out, _ = self.team("car", "show", "tr-0001:3")  # nothing spent, no run: no line
        self.assertNotIn("Потрачено", out)
        self.assertEqual(
            json.loads(self.team("car", "show", "tr-0001:3", "--json")[1])["spend"],
            {"spent_mtok": None, "spent_text": "—", "ctx": None, "ctx_text": None},
        )


class CatchUpTest(SpendBase):
    def old_booking(self):
        """ag-0001 booked as the depot booked before `booked_upto` (once, at its first end), then resumed: two turns
        more in its log. ag-0002: never attached; ag-0003: its log gone; ag-0004: an empty log; ag-0005: live.
        """
        self.booked_first_part()
        d = read_json(self.t.state.path("agents.json"))
        a = d["agents"][0]
        a.pop("booked_upto")
        a["booked"] = {"ts": a["booked"]["ts"], "mtok": 0.0563, "turns": 2}
        write_json(self.t.state.path("agents.json"), d)
        self.write(RESUMED, self.lines[7:], finished=True, mode="ab")
        self.start("tr-0001:2", "sketch")
        self.team("agents", "stop", "ag-0002", "--why", "не понадобился")
        for aid, ref, role, name in (
            ("ag-0003", "tr-0001:3", "sketch", "e0e0e0e0e0e0e0e1"),
            ("ag-0004", "tr-0001:2", "plan", "e0e0e0e0e0e0e0e2"),
        ):
            self.write(name, [], finished=True)
            self.start(ref, role)
            self.team("agents", "attach", aid, name)
        os.remove(self.path("e0e0e0e0e0e0e0e1"))
        self.start("tr-0001:3", "plan")
        self.team("agents", "attach", "ag-0005", LIVE)
        d = read_json(self.t.state.path("agents.json"))
        for a in d["agents"]:  # every booking as the depot made them before
            a.pop("booked_upto", None)
            if a.get("booked"):
                a["booked"] = {k: a["booked"][k] for k in ("ts", "mtok", "turns")}
        write_json(self.t.state.path("agents.json"), d)

    def files(self):
        out = {}
        for f in ("agents.json", "agents-history.jsonl", "tracks.json", "tracks-history.jsonl"):
            out[f] = slurp(self.t.state.path(f))
        return out

    def test_migrate_books_what_the_bookings_of_before_left_out_once(self):
        self.old_booking()
        rc, out, err = self.team("agents")  # a booking of before waits for the migration
        self.assertEqual(rc, 0, err)
        self.assertNotIn("дописано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.0563)
        before = self.files()
        rc, out, err = self.team("migrate", "--dry-run")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.files(), before)  # a dry run writes nothing
        self.assertIn("ПРОБНЫЙ ПРОГОН: ничего не записано", out)
        self.assertIn(
            "вагонов 1, запусков 1: дописать 0.0096%UW (0.096 MTok); без недочёта 0 (им — booked_upto); пропущено 3",
            out,
        )
        self.assertIn(
            "- tr-0001:1 «эскиз»: +0.0096%UW (0.096 MTok) — ag-0001 +2 ходов после записанных 2, "
            "0.0096%UW (0.096 MTok)",
            out,
        )
        self.assertIn("- ag-0002 (tr-0001:2): расшифровки нет (не привязан)", out)
        self.assertIn("- ag-0003 (tr-0001:3): файла расшифровки нет: ", out)
        self.assertIn("- ag-0004 (tr-0001:2): в расшифровке нет ходов", out)
        self.assertNotIn("ag-0005", out)  # live: booked at its own end
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("ПРОБНЫЙ ПРОГОН", out)
        self.assertIn("вагонов 1, запусков 1: дописать", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.1525)
        self.assertEqual(self.spent_rows()[-1], ("ag-0001", 0.0962, 2, 4, "дочтено по расшифровке"))
        ag = self.agents().get("ag-0001")
        self.assertEqual((ag["booked"]["mtok"], ag["booked"]["turns"], ag["booked_upto"]["n"]), (0.1525, 4, 4))
        hist = read_jsonl(self.t.state.path("agents-history.jsonl"))
        self.assertEqual([(h["event"], h["agent"]) for h in hist[-2:]], [("book", "ag-0001"), ("migrate", None)])
        self.assertEqual(
            (hist[-1]["booked"], hist[-1]["mtok"], hist[-1]["skipped"]), (1, 0.0962, ["ag-0002", "ag-0003", "ag-0004"])
        )
        # once: run again, nothing changes
        after = self.files()
        for argv in (("migrate",), ("migrate", "--dry-run")):
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
            self.assertIn("дописывать нечего: каждый запуск записан по ходам", out)
            self.assertEqual(self.files(), after)
        # from now on the run is booked by its turns: a later resumption goes on the car by itself
        self.write(RESUMED, [self.lines[7]], finished=True, mode="ab")  # msg_03 logged again: no new turn
        self.write(
            RESUMED, [self.fresh(self.lines[9], now_ts(90)).replace(b"msg_04", b"msg_05")], finished=True, mode="ab"
        )
        rc, out, err = self.team("agents", "settle")
        self.assertIn("ag-0001: после сдачи ещё ходов 1 — на вагон tr-0001:1 дописано", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.2088)

    def test_a_run_with_nothing_left_out_gets_its_booked_upto_alone(self):
        self.booked_first_part()
        d = read_json(self.t.state.path("agents.json"))
        d["agents"][0].pop("booked_upto")
        write_json(self.t.state.path("agents.json"), d)
        tr = Tracks(self.t.state, self.t.cfg)
        tr.car("tr-0001:1")[1].pop("ctx")  # a car of before: no context
        write_json(tr.path, tr.data)
        rc, out, err = self.team("migrate")
        self.assertEqual(rc, 0, err)
        self.assertIn("дописывать нечего; запусков, которым — только booked_upto: 1", out)
        self.assertEqual(self.agents().get("ag-0001")["booked_upto"]["n"], 2)
        self.assertEqual(
            (self.car("tr-0001:1")["ctx"]["max"], self.car("tr-0001:1")["ctx"]["max_by"]), (105002, "ag-0001")
        )
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.0563)
        self.assertEqual(len(self.spent_rows()), 1)
        self.assertEqual(self.events()[-1], "migrate")
