"""A paused run (`agents pause|resume`) and the rest of a locomotive handed to another run (`agents hand`): a fresh
agent's record, or the run of a record that is over (`--to`). The depot's clock is fixed; the transcripts are
invented. A run's last line is old against the real clock, so a run «works» only with a long agents.silent_min.
"""

import json
import os

from helpers import read_history as read_jsonl
from test_agents import SUB
from test_agents_queue import RUN, QueueBase

from depot2.agents import read_transcript

RUN2 = "a1b2c3d4e5f6a7b8c"
WORKS = ("--set", "agents.silent_min=100000000")  # the last line is not «silent»: the run works


class PauseTest(QueueBase):
    def test_a_paused_run_keeps_its_slot_and_gets_its_work_again_through_the_gates_of_next(self):
        aid = self.start("tr-0001:1", "build")
        self.ok("agents", "carry", aid, "tr-0001:2")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 2
        out = self.ok(*((*WORKS, "agents", "pause", aid, "--why", "окно к концу")))
        self.assertIn(
            "ag-0001: пауза (окно к концу), путь за ним; работу снова даёт depot2 agents resume ag-0001 --usage N", out
        )
        self.assertIn(
            "сообщение запуску %s (SendMessage):\nПауза (окно к концу): доведи tr-0001:1 «эскиз» до "  # noqa: UP031
            "коммита, запушь и сдай короткий отчёт — что сделано и что осталось. Нового не начинай; "
            "продолжишь по следующему сообщению." % RUN,
            out,
        )
        self.assertIn("уже на паузе (окно к концу)", self.refused("agents", "pause", aid, "--why", "x"))
        # a paused run gets no work but by resume; its queue may change
        self.assertIn(
            "ag-0001 на паузе (окно к концу): сначала depot2 agents resume ag-0001 --usage N, затем depot2 agents next",
            self.refused("agents", "next", aid, "--usage", "0.5"),
        )
        self.assertIn("затем depot2 agents role", self.refused("agents", "role", aid, "docs", "--usage", "0.5"))
        self.ok("agents", "carry", aid, "tr-0001:3")
        # it hands back at its pause: booked when settled, still live, the slot its own
        self.turns([(3, 0)], finished=True)
        self.assertNotIn("записано", self.ok("agents"))  # a reading books nothing
        self.assertIn("ag-0001: на вагон tr-0001:1 записано", self.ok("agents", "settle"))
        self.assertIn("— сдал (depot2 agents resume ag-0001)", self.ok("agents"))
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag["paused"]["why"]), ("live", "окно к концу"))
        self.assertEqual(self.agents().view(ag)["state"], "paused")
        self.assertEqual(self.agents().slot_of(ag)["object"], "st-0001")
        self.assertIn("- пауза с ", self.ok("agents", "show", aid))
        # nothing more to send to a run that handed back
        self.ok("agents", "resume", aid, "--usage", "0.5")
        self.clock.m = 4
        out = self.ok("agents", "pause", aid, "--why", "ещё раз")
        self.assertIn("он уже сдал: сообщение не нужно", out)
        self.assertNotIn("SendMessage", out)
        # resume: the gates of next — the window, the ceiling (over it: hand, the car in its hands goes on)
        err = self.refused("agents", "resume", aid)
        self.assertIn("окно расхода — нет показания окна расхода", err)
        err = self.refused("--set", "agents.ctx_max=5000", "agents", "resume", aid, "--usage", "0.5")
        self.assertIn("свежему агенту: depot2 agents hand ag-0001 --usage N --why «…»", err)
        self.assertTrue(self.agents().get(aid).get("paused"))  # nothing moved by a refusal
        self.clock.m = 5
        out = self.ok("agents", "resume", aid, "--usage", "0.5")
        self.assertIn("ag-0001: снова в работе — в руках tr-0001:1 (сборка); в очереди 2", out)
        self.assertIn(
            "сообщение запуску %s (SendMessage):\nПауза окончена: продолжай tr-0001:1 «эскиз» (сборка). "  # noqa: UP031
            "Бриф: прочитай командой `depot2 texts show %s` (версия 1). Когда готов — сдай короткий отчёт по нему."
            % (RUN, self.brief),
            out,
        )
        self.assertIn("ждёт сообщения: tr-0001:1 отдан в ", self.ok("agents"))
        self.assertIn("(agents resume)", self.ok("agents"))
        self.assertIn("ag-0001 не на паузе", self.refused("agents", "resume", aid, "--usage", "0.5"))
        self.turns([(6, 0)], finished=False)  # the message resumed it
        self.assertNotIn("ждёт сообщения", self.ok("agents"))
        rows = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] in ("pause", "resume")]
        self.assertEqual(
            [(h["event"], h.get("why"), h.get("works"), h.get("usage")) for h in rows],
            [
                ("pause", "окно к концу", True, None),
                ("resume", None, None, 0.5),
                ("pause", "ещё раз", False, None),
                ("resume", None, None, 0.5),
            ],
        )
        self.assertEqual(rows[1]["paused"]["why"], "окно к концу")
        # the run's turns, each booked once
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], self.part(0, 2))

    def test_pause_needs_a_live_record(self):
        aid = self.start("tr-0001:1", "sketch")
        self.turns([(0, 30)], finished=True)
        self.ok("agents", "attach", aid, RUN)  # the sketch handed in, nothing more: finished
        self.assertIn("ag-0001 — закончил: ставить на паузу нечего", self.refused("agents", "pause", aid, "--why", "x"))
        a2 = self.start("tr-0001:2", "sketch")
        self.ok("agents", "stop", a2, "--why", "хватит")
        self.assertIn("ag-0002 остановлен", self.refused("agents", "pause", a2, "--why", "x"))

    def test_a_paused_run_its_user_stopped_is_over(self):
        aid = self.start("tr-0001:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.ok("agents", "pause", aid, "--why", "окно")
        self.turns([(1, 0)], finished=True)
        meta = os.path.join(self.projects, SUB, "agent-%s.meta.json" % RUN)  # noqa: UP031
        with open(meta) as f:
            m = json.load(f)
        m["stoppedByUser"] = True
        with open(meta, "w") as f:
            json.dump(m, f)
        self.assertIn("ag-0001 закончил: на вагон tr-0001:1 записано", self.ok("agents", "settle"))
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag.get("paused")), ("finished", None))
        self.assertIn("ag-0001 не на паузе", self.refused("agents", "resume", aid, "--usage", "0.5"))


class HandTest(QueueBase):
    def test_the_rest_of_a_locomotive_goes_to_a_fresh_agent_whole(self):
        aid = self.start("tr-0001:1", "build")  # 10:00: the locomotive
        self.ok("agents", "carry", aid, "tr-0001:2")
        self.ok("agents", "carry", aid, "tr-0001:3")
        self.turns([(0, 30), (1, 0)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        self.ok("agents", "next", aid, "--usage", "0.5")  # car 2 in its hands
        self.turns([(6, 0), (7, 0)], finished=False)
        # it still works on the branch: not handed while it does (pause it first)
        self.clock.m = 8
        err = self.refused(*((*WORKS, "agents", "hand", aid, "--usage", "0.5", "--why", "потолок контекста")))
        self.assertIn("агент на вагоне — ag-0001 ещё работает (последняя строка ", err)
        self.assertIn("поставь на паузу и дождись сдачи — depot2 agents pause ag-0001 --why «…»", err)
        self.assertIn("окно расхода", self.refused("agents", "hand", aid, "--why", "потолок контекста"))
        self.assertIn("agents hand требует причину", self.refused("agents", "hand", aid, "--why", " "))
        self.ok("agents", "pause", aid, "--why", "потолок контекста")
        self.turns([(9, 0)], finished=True)  # it brings car 2 to a commit and hands back
        self.clock.m = 10
        out = self.ok("agents", "hand", aid, "--usage", "0.5", "--why", "потолок контекста")
        lines = out.splitlines()
        self.assertEqual(lines[0], "ag-0002")
        self.assertIn(
            "ag-0001 → ag-0002: остаток локомотива tr-0001:1 — сдано 0, в руках tr-0001:2 (сборка), в "
            "очереди 1; ag-0001 остановлен",
            out,
        )
        text = out.split(
            "сдача для свежего агента (запусти его с этим текстом, затем depot2 agents attach ag-0002 <id запуска>):\n",
            1,
        )[1]
        self.assertEqual(
            text.splitlines(),
            [
                (
                    "Ты принимаешь локомотив tr-0001:1 «эскиз» у ag-0001 (потолок контекста): та же ветка, тот же PR, та же "
                    "папка прогона."
                ),
                "Бриф: прочитай командой `depot2 texts show %s` (версия 1)." % self.brief,  # noqa: UP031
                "Ветка: —.",
                "Сданных вагонов пока нет.",
                (
                    "В руках: tr-0001:2 «второй эскиз» (сборка). Над ним работал ag-0001, его работа — на ветке: доведи вагон; "
                    "если он готов и запушен — сразу сдай короткий отчёт по нему."
                ),
                (
                    "Дальше, по одному, как их отдаёт оркестратор: tr-0001:3 «без брифа» (сборка), снова локомотив tr-0001:1, "
                    "его хвост."
                ),
                (
                    "После каждого вагона: коммиты (его номер в заголовке каждого), пуш, короткий отчёт; потом жди следующего "
                    "сообщения. Сам вагон не начинай."
                ),
            ],
        )
        # the old record: stopped, its turns booked, each on the car in its hands then (nothing lost)
        ags = self.agents()
        a1, a2 = ags.get(aid), ags.get("ag-0002")
        self.assertEqual((a1["state"], a1["stopped"]["hand_to"], a1.get("paused")), ("stopped", "ag-0002", None))
        self.assertEqual(self.car("tr-0001:1")["spent_mtok"], self.part(0, 2))
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], self.part(2, 5))
        # the new one: the same locomotive, slot and queue; the windows of the old one, marked, and the car in hands
        self.assertEqual(
            (a2["car"], a2["role"], a2["st"], a2["state"], a2["hand_from"]),
            ("tr-0001:1", "build", a1["st"], "live", {"agent": aid, "why": "потолок контекста"}),
        )
        self.assertEqual(
            [(w["car"], w["by"], w.get("agent"), bool(w["to"])) for w in a2["windows"]],
            [("tr-0001:1", "start", aid, True), ("tr-0001:2", "next", aid, True), ("tr-0001:2", "hand", None, False)],
        )
        self.assertEqual([x["car"] for x in a2["queue"]], ["tr-0001:3"])
        self.assertEqual(ags.view(a2)["state"], "unattached")
        out = self.ok("agents", "show", "ag-0002")
        self.assertIn(
            "- вагоны (локомотив tr-0001:1): ✓ tr-0001:1 (сборка, ag-0001) · ✓ tr-0001:2 (сборка, ag-0001) "
            "· ▶ tr-0001:2 (сборка) · ○ tr-0001:3 (сборка)",
            out,
        )
        self.assertIn("- остаток локомотива принят у ag-0001 (потолок контекста)", out)
        self.assertIn("- остаток передан ag-0002", self.ok("agents", "show", aid))
        self.assertIn("передан ag-0002 ", self.ok("agents", "--all"))
        # one live run per car: the new record holds the locomotive and its cars
        err = self.refused("agents", "start", "tr-0001:1", "--role", "build", "--usage", "0.5")
        self.assertIn("ag-0002 (сборка) уже на вагоне", err)
        self.assertIn("ag-0001 остановлен", self.refused("agents", "hand", aid, "--usage", "0.5", "--why", "x"))
        # a fresh run attached: it hands car 2 in, waits, and gets car 3
        self.turns([(11, 0)], finished=False, run=RUN2)
        self.ok("agents", "attach", "ag-0002", RUN2)
        self.turns([(12, 0)], finished=True, run=RUN2)
        self.assertIn("ag-0002: на вагон tr-0001:2 записано", self.ok("agents", "settle"))
        self.clock.m = 13
        self.assertIn("в руках tr-0001:3 (сборка)", self.ok("agents", "next", "ag-0002", "--usage", "0.5"))
        # the old run's turns after the hand: booked on its record, on the locomotive — once
        self.turns([(14, 0)], finished=True)
        self.assertIn("ag-0001: после сдачи ещё ходов 1 — на вагон tr-0001:1 дописано", self.ok("agents", "settle"))
        self.ok("agents", "settle")
        total = read_transcript(self.path(RUN))["mtok"] + read_transcript(self.path(RUN2))["mtok"]
        spent = sum(self.car(r)["spent_mtok"] or 0 for r in ("tr-0001:1", "tr-0001:2"))
        self.assertEqual(round(spent, 4), round(total, 4))
        hand = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "hand"]
        self.assertEqual(
            [(h["agent"], h.get("to"), h.get("from"), h["give"], h.get("queue")) for h in hand],
            [(aid, "ag-0002", None, "tr-0001:2", None), ("ag-0002", None, aid, "tr-0001:2", ["tr-0001:3"])],
        )
        v = json.loads(self.ok("agents", "show", "ag-0002", "--json"))
        self.assertEqual((v["hand_from"]["agent"], v["hands"]["car"]), (aid, "tr-0001:3"))

    def test_next_the_car_in_its_hands_handed_in_and_to_the_run_of_a_record_that_is_over(self):
        aid = self.start("tr-0001:1", "build")
        self.ok("agents", "carry", aid, "tr-0001:2")
        self.turns([(0, 30)], finished=True)  # the locomotive's part handed back; car 2 in its queue: it waits
        self.ok("agents", "attach", aid, RUN)
        a2 = self.start("tr-0001:0", "sketch")
        self.assertIn(
            "ag-0001 жив, у него своя работа",
            self.refused("agents", "hand", a2, "--to", aid, "--usage", "0.5", "--why", "x"),
        )
        self.turns([(0, 40)], finished=True, ctx=361000, run=RUN2)
        self.ok("agents", "attach", a2, RUN2)  # its sketch handed in: finished
        self.assertEqual(self.agents().get(a2)["state"], "finished")
        self.clock.m = 5
        self.assertIn(
            "--to — запись другого агента",
            self.refused("agents", "hand", aid, "--to", aid, "--usage", "0.5", "--why", "x"),
        )
        self.assertIn(
            "ag-0002 — закончил: передавать нечего", self.refused("agents", "hand", a2, "--usage", "0.5", "--why", "x")
        )
        # the run that takes it: the context ceiling on it
        err = self.refused(
            "--set",
            "agents.ctx_max=350000",
            "agents",
            "hand",
            aid,
            "--to",
            a2,
            "--next",
            "--usage",
            "0.5",
            "--why",
            "свободный запуск",
        )
        self.assertIn(
            "потолок контекста — запуск ag-0002: контекст 361 тыс. > потолок 350 тыс. (agents.ctx_max) — "
            "остаток свежему агенту (без --to)",
            err,
        )
        out = self.ok("agents", "hand", aid, "--to", a2, "--next", "--usage", "0.5", "--why", "свободный запуск")
        self.assertEqual(out.splitlines()[0], "ag-0003")
        self.assertIn("ag-0003 берёт запуск ag-0002 (закончил): пишет с хода 1; ag-0002 больше не пишет", out)
        self.assertIn(
            "ag-0001 → ag-0003: остаток локомотива tr-0001:1 — сдано 0, в руках tr-0001:2 (сборка), в "
            "очереди 0; ag-0001 остановлен",
            out,
        )
        self.assertIn("сообщение запуску %s (SendMessage):\nТы принимаешь локомотив tr-0001:1" % RUN2, out)  # noqa: UP031
        self.assertIn(
            "\nВ руках: tr-0001:2 «второй эскиз» (сборка), новый вагон. Когда готов — сдай короткий отчёт по "
            "нему.\nДальше, по одному, как их отдаёт оркестратор: снова локомотив tr-0001:1, его хвост.\n",
            out,
        )
        ags = self.agents()
        a3 = ags.get("ag-0003")
        self.assertEqual(
            (ags.get(a2)["run_to"], a3["run_from"], a3["agent_id"]), ("ag-0003", {"agent": a2, "n": 1}, RUN2)
        )
        self.assertEqual(
            [(w["car"], bool(w["to"])) for w in a3["windows"]], [("tr-0001:1", True), ("tr-0001:2", False)]
        )
        self.assertIn("ждёт сообщения: tr-0001:2 отдан в ", self.ok("agents"))  # its message not sent yet
        self.assertIn("(agents hand)", self.ok("agents"))
        self.assertIn(("pass", a2), self.events())
        # the taken run works on car 2 and hands it back: booked by the new record, from turn 1 on
        self.turns([(6, 0), (7, 0)], finished=True, run=RUN2)
        self.assertIn("ag-0003: на вагон tr-0001:2 записано", self.ok("agents", "settle"))
        self.assertEqual(self.car("tr-0001:2")["spent_mtok"], self.part(1, 3, run=RUN2))
        self.assertEqual(self.car("tr-0001:0")["spent_mtok"], self.part(0, 1, run=RUN2))
        # --next with nothing after the car in its hands
        a4 = self.start("tr-0001:3", "sketch")
        err = self.refused("agents", "hand", a4, "--next", "--usage", "0.5", "--why", "x")
        self.assertIn("с --next передавать нечего: очередь %s пуста, а его локомотив tr-0001:3" % a4, err)  # noqa: UP031
