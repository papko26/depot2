"""One run, several cars: its queue (`agents carry|uncarry|next`), a new role on the same car (`agents role`), the
windows of the spend (each turn on the car in the run's hands at its time), the state «waiting», and a run taken
from a stopped record of the same car (`agents attach`). The depot's clock is fixed; the transcripts are invented.
"""

import datetime
import json
import os
import shutil
import tempfile
from unittest import mock

from helpers import GATES_ALL
from helpers import read_history as read_jsonl
from helpers import read_state as read_json
from helpers import write_state as write_json
from test_agents import DONE, SUB, AgentsBase

from depot2 import effort
from depot2.agents import read_transcript, windows_of
from depot2.storage.texts import Texts
from depot2.tracks import Tracks

RUN = "d4e5f6a7b8c9d0e1f"
CLOCKED = ("depot2.agents", "depot2.agentsqueue", "depot2.agentshand", "depot2.agentstables")  # every now_iso of a run
T0 = datetime.datetime(2015, 11, 20, 10, 0, tzinfo=datetime.UTC)


def at(m, s=0):
    return T0 + datetime.timedelta(minutes=m, seconds=s)


class Clock:
    """The depot's now (now_iso in CLOCKED): minutes after T0."""

    def __init__(self) -> None:
        self.m = 0

    def __call__(self) -> str:
        return at(self.m).strftime("%Y-%m-%dT%H:%M:%S+00:00")


class QueueBase(AgentsBase):
    def setUp(self):
        super().setUp()
        self.clock = Clock()
        for mod in CLOCKED:
            p = mock.patch(mod + ".now_iso", self.clock)
            p.start()
            self.addCleanup(p.stop)
        self.n = 0

    def turns(self, times, finished, ctx=10000, run=RUN):
        """Turns of the run at these (minute, second) times, appended; `finished`: its log says it handed back."""
        with open(self.path(run), "ab") as f:
            for m, s in times:
                self.n += 1
                e = {
                    "agentId": run,
                    "uuid": "t%03d" % self.n,  # noqa: UP031
                    "timestamp": at(m, s).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                    "type": "assistant",
                    "message": {
                        "id": "msg_t%03d" % self.n,  # noqa: UP031
                        "type": "message",
                        "role": "assistant",
                        "model": "test-model",
                        "content": [{"type": "text", "text": "ok"}],
                        "usage": {
                            "input_tokens": 1,
                            "cache_creation_input_tokens": 1000,
                            "cache_read_input_tokens": ctx - 1001,
                            "output_tokens": 100 * self.n,
                        },
                    },
                }
                f.write((json.dumps(e) + "\n").encode())
        meta = {"agentType": "general-purpose", "description": "invented"}
        if finished:
            meta["finished"] = True
        with open(os.path.join(self.projects, SUB, "agent-%s.meta.json" % run), "w") as f:  # noqa: UP031
            json.dump(meta, f)

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, err)
        return out

    def refused(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 1, out)
        return err

    def part(self, i, j, run=RUN):
        per = read_transcript(self.path(run))["per_turn"]

        def upto(n):
            return round(sum(x["mtok"] for x in per[:n]), 4)

        return round(upto(j) - upto(i), 4)

    def spent_rows(self):
        return [
            (h["agent"], h["car"], h["spent_mtok"], h["turns"], h["upto"], h.get("windows"))
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] == "agent_spent"
        ]

    def events(self):
        return [(h["event"], h["agent"]) for h in read_jsonl(self.t.state.path("agents-history.jsonl"))]


class QueueTest(QueueBase):
    def test_a_run_takes_its_queue_car_by_car_and_each_turn_goes_to_the_car_in_its_hands(self):
        aid = self.start("tr-0001:1", "build")  # 10:00: the locomotive, into a slot
        out = self.ok("agents", "carry", aid, "tr-0001:2")
        self.assertIn("ag-0001: tr-0001:2 (сборка) в очереди, 1 из 1", out)
        self.turns([(0, 30), (1, 0)], finished=False)  # the start's reading: the locomotive's
        self.ok("agents", "attach", aid, RUN)
        out = self.ok("agents")
        self.assertIn("| ag-0001 | tr-0001:1 ○ 1 | сборка |", out)
        # 10:05 the next car: the reading booked on the locomotive, the message for the run printed
        self.clock.m = 5
        out = self.ok("agents", "next", aid, "--usage", "0.5")
        self.assertIn("ag-0001: tr-0001:1 сдан; в руках tr-0001:2 (сборка); в очереди 0", out)
        self.assertIn("ag-0001: на вагон tr-0001:1 записано", out)
        self.assertIn(
            "сообщение запуску %s (SendMessage):\nСледующий вагон: tr-0001:2 «второй эскиз» (сборка). Бриф: "  # noqa: UP031
            "прочитай командой `depot2 texts show tr-0001:2 --version 1` (версия 1). Когда готов — сдай короткий отчёт по нему; потом получишь следующий (в очереди ещё 0)."
            % RUN,
            out,
        )
        # it hands car 2 back: it waits (booked so far, by settle), it has not finished
        self.turns([(6, 0), (7, 0)], finished=True)
        self.assertIn("ag-0001: на вагон tr-0001:2 записано", self.ok("agents", "settle"))
        out = self.ok("agents")
        self.assertIn("| ag-0001 | tr-0001:1 ▶ tr-0001:2 | сборка |", out)
        self.assertIn("сдал tr-0001:2; дальше — снова локомотив tr-0001:1, его хвост (depot2 agents next ag-0001)", out)
        self.assertEqual(self.agents().get(aid)["state"], "live")
        # 10:10 after the queue: the locomotive again, its tail; given, the run waits for its message
        self.clock.m = 10
        out = self.ok("agents", "next", aid, "--usage", "0.5")
        self.assertIn("ag-0001: tr-0001:2 сдан; в руках tr-0001:1 (сборка); в очереди 0", out)
        self.assertIn(
            "Очередь пройдена: снова локомотив tr-0001:1 «эскиз» (сборка). Бриф: прочитай командой "
            "`depot2 texts show tr-0001:1 --version 1` (версия 1). Доведи его и сдай отчёт.",
            out,
        )
        self.assertIn("ждёт сообщения: tr-0001:1 отдан в ", self.ok("agents"))
        # the tail, then its hand-back: finished
        self.turns([(11, 0)], finished=False)
        self.assertNotIn("записано", self.ok("agents"))
        self.turns([(12, 0)], finished=True)
        self.clock.m = 13
        out = self.ok("agents", "settle")
        self.assertIn("ag-0001 закончил: на вагон tr-0001:1 записано", out)
        ag = self.agents().get(aid)
        self.assertEqual(ag["state"], "finished")
        # the spend: by the windows, nothing twice, nothing lost
        c1, c2 = self.car("tr-0001:1")["spent_mtok"], self.car("tr-0001:2")["spent_mtok"]
        self.assertEqual(c1, round(self.part(0, 2) + self.part(4, 6), 4))
        self.assertEqual(c2, self.part(2, 4))
        self.assertEqual(round(c1 + c2, 4), read_transcript(self.path(RUN))["mtok"])
        self.assertEqual(
            self.spent_rows(),
            [
                ("ag-0001", "1", self.part(0, 2), 2, 2, [1]),
                ("ag-0001", "2", self.part(2, 4), 2, 4, [2]),
                ("ag-0001", "1", self.part(4, 6), 2, 6, [3]),
            ],
        )
        self.assertEqual(ag["booked"]["by_car"], {"tr-0001:1": c1, "tr-0001:2": c2})
        self.assertEqual(
            [(w["car"], w["by"], w["from"][11:16], (w["to"] or "")[11:16]) for w in ag["windows"]],
            [
                ("tr-0001:1", "start", "10:00", "10:05"),
                ("tr-0001:2", "next", "10:05", "10:10"),
                ("tr-0001:1", "next", "10:10", "10:13"),
            ],
        )
        self.assertEqual([e for e, _ in self.events()], ["start", "carry", "attach", "next", "book", "next", "finish"])
        self.assertEqual(self.car("tr-0001:2")["ctx"]["max_by"], "ag-0001")  # each car's context from its turns
        out = self.ok("agents", "show", aid)
        self.assertIn("- вагоны (локомотив tr-0001:1): ✓ tr-0001:1 (сборка) · ✓ tr-0001:2 (сборка, ", out)
        v = json.loads(self.ok("agents", "--all", "--json"))
        self.assertIsNone(v["ctx_max"])
        a = v["agents"][0]
        self.assertEqual(
            (a["hands"], a["queue"], len(a["windows"]), a["by_car"]), (None, [], 3, {"tr-0001:1": c1, "tr-0001:2": c2})
        )
        self.assertEqual(
            a["by_car_text"], {r: effort.fmt(m, self.t.cfg) for r, m in a["by_car"].items()}
        )  # its texts beside
        self.assertIn(
            "✓ tr-0001:2 (сборка, %s)" % a["by_car_text"]["tr-0001:2"],  # noqa: UP031
            out,
        )  # the line writes the view's text

    def test_next_has_the_gates_of_a_start_and_the_context_ceiling(self):
        dor = ["--set", "gates.dor=" + json.dumps(GATES_ALL["dor"])]
        aid = self.start("tr-0001:1", "build")
        self.ok("agents", "carry", aid, "tr-0001:3")  # no brief: its DoR comes when it is given
        self.turns([(0, 30)], finished=True, ctx=361000)
        self.ok("agents", "attach", aid, RUN)
        self.assertEqual(self.agents().get(aid)["state"], "live")  # handed back with a car in its queue: waits
        err = self.refused("agents", "next", aid)
        self.assertIn("ворота: ag-0001 → «tr-0001:3 (сборка)» не пройдены: ", err)
        self.assertIn("окно расхода — нет показания окна расхода", err)
        err = self.refused("agents", "next", aid, "--usage", "95")
        self.assertIn("окно 95 % ≥ стоп 90 %", err)
        err = self.refused(*([*dor, "agents", "next", aid, "--usage", "0.5"]))
        self.assertIn("DoR (вход в сборку) — нет брифа", err)
        self.assertNotIn("потолок контекста", err)  # off by default
        err = self.refused(*([*dor, "--set", "agents.ctx_max=350000", "agents", "next", aid, "--usage", "0.5"]))
        self.assertIn(
            "потолок контекста — контекст 361 тыс. > потолок 350 тыс. (agents.ctx_max): остаток ag-0001 — "
            "свежему агенту: depot2 agents hand ag-0001 --next --usage N --why «…»",
            err,
        )
        self.assertIn("depot2 agents next ag-0001 --force --why «…»", err)
        ag = self.agents().get(aid)
        self.assertEqual((len(ag["queue"]), len(ag["windows"])), (1, 1))  # nothing moved by a refusal
        out = self.ok(
            *(
                [
                    *dor,
                    "--set",
                    "agents.ctx_max=350000",
                    "agents",
                    "next",
                    aid,
                    "--usage",
                    "0.5",
                    "--force",
                    "--why",
                    "последний короткий вагон",
                ]
            )
        )
        self.assertIn("ag-0001: ворота пройдены с --force (последний короткий вагон): ", out)
        w = self.agents().get(aid)["windows"][-1]
        self.assertEqual((w["car"], w["forced"], sorted(w["gates"])), ("tr-0001:3", True, ["DoR", "context"]))
        # the tail is the locomotive's own: its role and DoR passed at its start; the window and the ceiling stay
        self.clock.m = 3
        out = self.ok("agents", "next", aid, "--usage", "0.5")
        self.assertIn("в руках tr-0001:1 (сборка)", out)
        err = self.refused("agents", "next", aid, "--usage", "0.5")
        self.assertIn("ag-0001 давать нечего: его очередь пуста, а его локомотив tr-0001:1 у него в руках", err)
        _rc, _, err = self.team("--set", "agents.ctx_max=0", "config")
        self.assertIn("agents.ctx_max — потолок контекста", err)

    def test_carry_and_uncarry_one_live_run_per_car_and_one_branch(self):
        a1 = self.start("tr-0001:1", "build")
        a2 = self.start("tr-0001:0", "sketch")
        self.ok("agents", "carry", a1, "tr-0001:2")
        out = self.ok("agents", "carry", a1, "tr-0001:3", "--at", "1")
        self.assertIn("ag-0001: tr-0001:3 (сборка) в очереди, 1 из 2", out)
        self.assertEqual([x["car"] for x in self.agents().get(a1)["queue"]], ["tr-0001:3", "tr-0001:2"])
        self.assertIn("tr-0001:2 уже в очереди ag-0001", self.refused("agents", "carry", a1, "tr-0001:2"))
        self.assertIn("tr-0001:1 — локомотив ag-0001", self.refused("agents", "carry", a1, "tr-0001:1"))
        self.assertIn("--at — место в очереди, 1-3", self.refused("agents", "carry", a1, "tr-0001:0", "--at", "5"))
        # a car not started in another run's queue moves; one another run works on is refused
        out = self.ok("agents", "carry", a2, "tr-0001:2", "--role", "sketch")
        self.assertIn("tr-0001:2 ушёл из очереди ag-0001 к ag-0002", out)
        self.assertEqual([x["car"] for x in self.agents().get(a1)["queue"]], ["tr-0001:3"])
        moved = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "uncarry"]
        self.assertEqual([(h["agent"], h["give"], h["to"]) for h in moved], [("ag-0001", "tr-0001:2", "ag-0002")])
        err = self.refused("agents", "carry", a2, "tr-0001:1")
        self.assertIn("агент на вагоне — ag-0001 (сборка) уже на вагоне", err)
        # one branch and one PR per run: a car with a PR of its own is not carried (a branch of its own gives way:
        # test_carry_gives_a_car_the_runs_branch_and_refuses_only_a_pr_of_its_own)
        Tracks(self.t.state, self.t.cfg).car_set("tr-0001:3", pr=9)
        err = self.refused("agents", "carry", a2, "tr-0001:3")
        self.assertIn(
            "одна ветка у агента — tr-0001:3: PR #9 — не его локомотива (tr-0001:0): у агента одна ветка и один PR", err
        )
        # a start on a car another run has in its queue: refused, with how to take it out
        err = self.refused("agents", "start", "tr-0001:3", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0001:3 в очереди ag-0001, не начат: depot2 agents uncarry ag-0001 tr-0001:3 --why «…»", err)
        out = self.ok("agents", "uncarry", a1, "tr-0001:3", "--why", "не нужен")
        self.assertIn("ag-0001: tr-0001:3 убран из очереди (не нужен); осталось 0", out)
        self.assertIn(
            "tr-0001:3 нет в очереди ag-0001", self.refused("agents", "uncarry", a1, "tr-0001:3", "--why", "x")
        )
        self.assertIn(
            "tr-0001:1 был в руках у ag-0001: начатый вагон остаётся с его прогоном",
            self.refused("agents", "uncarry", a1, "tr-0001:1", "--why", "x"),
        )
        self.assertEqual([e for e, a in self.events() if a == a1], ["start", "carry", "carry", "uncarry", "uncarry"])

    def test_carry_gives_a_car_the_runs_branch_and_refuses_only_a_pr_of_its_own(self):
        tr = Tracks(self.t.state, self.t.cfg)
        tr.car_set("tr-0001:2", branch="feat-two")
        tr.car_set("tr-0001:3", pr=9)
        aid = self.start("tr-0001:1", "build")
        # a branch of its own gives way to the run's, its locomotive's: by the name rule, written on the locomotive
        out = self.ok("agents", "carry", aid, "tr-0001:2")
        self.assertIn("у tr-0001:1 не было ветки: tr-0001-1, по правилу имени — в ней едут его вагоны", out)
        self.assertIn("tr-0001:2 едет в ветке tr-0001:1 — tr-0001-1 (его своя, feat-two, осталась в его истории)", out)
        self.assertIn("ag-0001: tr-0001:2 (сборка) в очереди, 1 из 1", out)
        lead = self.car("tr-0001:1")
        self.assertEqual((lead["branch"], self.car("tr-0001:2")["branch"]), ("tr-0001-1", "tr-0001-1"))
        self.assertEqual(Tracks(self.t.state, self.t.cfg).stack.get(lead["st"])["branch"], "tr-0001-1")
        self.assertEqual(self.agents().get(aid)["queue"][0]["branch_was"], "feat-two")
        rows = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "carry"]
        self.assertEqual(
            [(h["give"], h.get("branch"), h.get("branch_was"), h.get("branch_named"), h.get("pr_was")) for h in rows],
            [("tr-0001:2", "tr-0001-1", "feat-two", "tr-0001-1", None)],
        )
        rows = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "car_branch"]
        self.assertEqual(
            [(h["car"], h["lead"], h["branch"], h["branch_was"], h["agent"]) for h in rows],
            [("2", "tr-0001:1", "tr-0001-1", "feat-two", aid)],
        )
        # a PR of its own: a soft refusal with the ready command; forced, it takes the run's (none yet)
        err = self.refused("agents", "carry", aid, "tr-0001:3")
        self.assertIn("одна ветка у агента — tr-0001:3: PR #9 — не его локомотива (tr-0001:1)", err)
        self.assertIn("depot2 agents carry %s tr-0001:3 --force --why «…»" % aid, err)  # noqa: UP031
        self.assertEqual(len(self.agents().get(aid)["queue"]), 1)
        out = self.ok("agents", "carry", aid, "tr-0001:3", "--force", "--why", "старый PR закрыт")
        self.assertIn("tr-0001:3: его свой PR #9 остался в его истории; его PR — PR tr-0001:1", out)
        self.assertNotIn("tr-0001:3 едет в ветке", out)  # no branch of its own: nothing to take
        self.assertEqual(self.car("tr-0001:3").get("pr"), None)
        self.assertEqual(self.agents().get(aid)["queue"][1]["pr_was"], 9)
        # the run takes both: no «one branch per agent» at agents next
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        for i, ref in enumerate(("tr-0001:2", "tr-0001:3")):
            self.clock.m = 5 * (i + 1)
            out = self.ok("agents", "next", aid, "--usage", "0.5")
            self.assertNotIn("одна ветка у агента", out)
            self.assertEqual(self.agents().get(aid)["windows"][-1]["car"], ref)


class RoleTest(QueueBase):
    def test_the_same_run_sketches_then_builds_its_car(self):
        aid = self.start("tr-0001:1", "sketch")
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)
        self.assertEqual(self.agents().get(aid)["state"], "finished")  # the sketch handed in, nothing more
        self.clock.m = 5
        out = self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.assertIn("tr-0001:1 → st-0001 в очереди стека", out)  # the build's slot, as a start of it gives
        self.assertIn("ag-0001: tr-0001:1 — теперь сборка (было: эскиз)", out)
        self.assertIn(
            "tr-0001:1 «эскиз»: теперь сборка. Бриф: прочитай командой `depot2 texts show tr-0001:1 --version 1` (версия 1). "
            "Продолжай в том же запуске; в конце сдай отчёт.",
            out,
        )
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag["role"], ag["st"]), ("live", "build", "st-0001"))
        self.assertEqual(self.car("tr-0001:1")["stage"], "build")
        self.assertIn("ждёт сообщения: tr-0001:1 отдан в ", self.ok("agents"))
        self.assertIn(
            "у ag-0001 уже tr-0001:1 в роли «сборка»", self.refused("agents", "role", aid, "build", "--usage", "0.5")
        )
        self.turns([(6, 0)], finished=False)  # the orchestrator's message resumed it
        self.assertEqual(self.agents().get(aid)["state"], "live")
        self.turns([(7, 0)], finished=True)
        self.clock.m = 8
        self.assertIn("ag-0001 закончил: на вагон tr-0001:1 записано", self.ok("agents", "settle"))
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], read_transcript(self.path(RUN))["mtok"])
        self.assertEqual([e for e, _ in self.events()], ["start", "attach", "finish", "role", "finish"])
        # a stopped record gets no role: a new one takes its run
        a2 = self.start("tr-0001:2", "sketch")
        self.ok("agents", "stop", a2, "--why", "хватит")
        self.assertIn("ag-0002 остановлен: его прогон берёт новая запись", self.refused("agents", "role", a2, "build"))


class RoleFolderTest(QueueBase):
    """`agents role` gives the run the folder of its new role: the one it leaves is taken in first (Agents._files_in),
    as a run's end takes its folder.
    """

    def setUp(self):
        super().setUp()
        self.art = os.path.realpath(tempfile.mkdtemp(prefix="depot2-runs-"))
        self.addCleanup(shutil.rmtree, self.art, True)

    def team(self, *argv):
        return super().team("--set", "artifacts.dir=" + self.art, *argv)

    def test_the_folder_it_leaves_comes_in(self):
        aid = self.start("tr-0001:1", "sketch")
        self.turns([(0, 30), (1, 0)], finished=True)
        self.ok("agents", "attach", aid, RUN)  # the sketch handed in: its folder taken in at its end
        notes = os.path.join(self.art, "sketch-tr-0001-1", "notes.md")
        with open(notes, "w", encoding="utf-8") as f:  # written after that
            f.write("# Notes\n")
        self.clock.m = 5
        self.ok("agents", "role", aid, "build", "--usage", "0.5")
        self.assertEqual(self.agents().get(aid)["files"], "tr-0001-1")
        self.assertIsNotNone(Texts(self.t.state.repository).head(notes))


class TakeTest(QueueBase):
    def test_attach_takes_the_run_of_a_stopped_record_of_the_same_car(self):
        a1 = self.start("tr-0001:1", "sketch")
        self.turns([(0, 30), (1, 0)], finished=False)
        self.ok("agents", "attach", a1, RUN)
        self.clock.m = 3
        self.assertIn(
            "ag-0001 остановлен: на вагон tr-0001:1 записано", self.ok("agents", "stop", a1, "--why", "эскиз")
        )
        a2 = self.start("tr-0001:2", "sketch")
        self.assertIn(
            f"{RUN} принадлежит ag-0001, на другом вагоне (tr-0001:1)", self.refused("agents", "attach", a2, RUN)
        )
        self.clock.m = 4
        a3 = self.start("tr-0001:1", "build")
        out = self.ok("agents", "attach", a3, RUN)
        self.assertIn(
            "ag-0003 берёт запуск ag-0001 (остановлен, тот же вагон tr-0001:1): пишет с хода 2; ag-0001 "
            "больше не пишет",
            out,
        )
        self.turns([(5, 0), (6, 0)], finished=True)  # the same run builds, then hands back
        self.clock.m = 7
        out = self.ok("agents", "settle")
        self.assertIn("ag-0003 закончил: на вагон tr-0001:1 записано", out)
        self.assertNotIn("ag-0001: после сдачи", out)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], read_transcript(self.path(RUN))["mtok"])  # once
        self.assertEqual([(r[0], r[3], r[4]) for r in self.spent_rows()], [("ag-0001", 2, 2), ("ag-0003", 2, 4)])
        ags = self.agents()
        self.assertEqual((ags.get(a1)["run_to"], ags.get(a3)["run_from"]), ("ag-0003", {"agent": "ag-0001", "n": 2}))
        self.assertIn(("pass", "ag-0001"), self.events())
        out = self.ok("agents", "show", a3)
        self.assertIn("- ходов: 2;", out)  # its own turns
        self.assertIn("- запуск взят у ag-0001 с хода 2", out)
        self.assertIn("- его запуск продолжен в ag-0003", self.ok("agents", "show", a1))
        self.ok("agents", "settle")
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], read_transcript(self.path(RUN))["mtok"])

    def test_a_record_from_before_the_windows_books_on_its_car(self):
        aid = self.start("tr-0001:1", "build")
        data = read_json(self.t.state.path("agents.json"))
        data["agents"][0].pop("windows")
        write_json(self.t.state.path("agents.json"), data)
        self.ok("agents", "attach", aid, DONE)
        ag = self.agents().get(aid)
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], 0.1525)
        self.assertEqual(
            [(w["car"], w["from"], w["to"]) for w in windows_of(ag)], [("tr-0001:1", ag["started"], ag["finished"])]
        )
