"""The locomotive (locomotive.py): a car that pulls others in one branch, one slot and one PR — the coupling and its
answer «pulls» / «won't pull: why» for each reason, the capacity, the model by default and with a reason, several
locomotives in one train and its slots, the cars following their locomotive (back, park, scrapped, uncarry), the
runner closing them all after the merge, the marks by the principles from one PR, and the views. The data are
invented.
"""

import json
import os

from helpers import BRIEF_TEXT, GATES_ALL
from helpers import read_history as read_jsonl
from helpers import read_state as read_json
from helpers import write_state as write_json
from test_agents_hand import RUN2
from test_agents_queue import RUN, QueueBase, at
from test_marks import GOOD, DepotBase
from test_merge import MergeBase

from depot2.tracks import Tracks
from depot2.trains import Trains

LOCO_BRIEF = (
    BRIEF_TEXT + "\n## tr-0002:2 первый\n\n## tr-0002:3 второй\n\n### tr-0002:4 третий\n\n**tr-0002:5** пятый\n"
)


class LocoBase(QueueBase):
    """The agents' depot (test_agents.AgentsBase: tr-0001 with its cars 0-3) and a track of work, tr-0002: the
    locomotive 1 (its brief names the cars 2-5), the cars 2-5 (size S) and 6 (size M); tr-0003:1 (S), elsewhere.
    """

    def setUp(self):
        super().setUp()
        self.loco_brief = os.path.join(self.t.dir, "loco.md")
        with open(self.loco_brief, "w") as f:
            f.write(LOCO_BRIEF)
        tr = Tracks(self.t.state, self.t.cfg)
        tr.add("Работа")
        tr.car_add("tr-0002", "локомотив", n="1", brief=self.loco_brief, size="S")
        for n, size in (("2", "S"), ("3", "S"), ("4", "S"), ("5", "S"), ("6", "M"), ("7", "S")):
            tr.car_add("tr-0002", "вагон %s" % n, n=n, size=size, brief=self.brief)  # noqa: UP031
        tr.add("Другое")
        tr.car_add("tr-0003", "в другом месте", n="1", size="S")

    def gates_all(self):
        self.t.cfg["gates"] = json.loads(json.dumps(GATES_ALL))

    def team(self, *argv):  # every DoR item on, as the depot has them by default
        return super().team("--set", "gates.dor=" + json.dumps(GATES_ALL["dor"]), *argv)

    def carried(self, ref="tr-0002:1"):
        return list(self.car(ref).get("carries") or [])


class CarryTest(LocoBase):
    def test_pulls_and_wont_pull_for_each_reason(self):
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        self.assertIn("tr-0002:1 потянет tr-0002:2 — 1 из 4", out)
        self.assertIn("Локомотив tr-0002:1: модель —, усилие —; тянет 1/4:\n- ○ tr-0002:2 «вагон 2»", out)
        self.assertEqual((self.carried(), self.car("tr-0002:2")["in"]), (["tr-0002:2"], "tr-0002:1"))
        # the fit: the size, the area, alone by the config
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:6")
        self.assertIn(
            "tr-0002:1 не потянет tr-0002:6: совместимость — размер M: tr-0002:6 — локомотив тянет S/doc "
            "(locomotive.sizes)",
            err,
        )
        self.assertIn(
            "Сцепить всё равно — только с причиной: depot2 tracks car carry tr-0002:1 tr-0002:6 --force --why «…»", err
        )
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0003:1")
        self.assertIn("совместимость — другая область: у tr-0003:1 «tr-0003», tr-0002:1 тянет «tr-0002»", err)
        self.assertIn(
            "DoR (вход в сборку) — у tr-0003:1 нет своего раздела в брифе tr-0002:1 (заголовок с tr-0003:1)", err
        )
        err = self.refused("--set", 'locomotive.solo=["tr-0002:3"]', "tracks", "car", "carry", "tr-0002:1", "tr-0002:3")
        self.assertIn(
            "tr-0002:1 не потянет tr-0002:3: совместимость — tr-0002:3 едет сам (tr-0002:3: locomotive.solo)", err
        )
        self.ok("trains", "add", "--name", "balance", "--title", "Баланс", "--car", "tr-0002:3")
        err = self.refused("--set", 'locomotive.solo=["balance"]', "tracks", "car", "carry", "tr-0002:1", "tr-0002:3")
        self.assertIn("tr-0002:3 едет сам (balance: locomotive.solo)", err)
        # the DoR: an open question, an `after` not met — met by a car earlier in the same coupling
        self.ok("car", "ask", "tr-0002:4", "какой формат?")
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:4")
        self.assertIn("DoR (вход в сборку) — tr-0002:4: открытые вопросы (1): 1. какой формат?", err)
        self.ok("car", "answer", "tr-0002:4", "1", "--answer", "json")
        self.ok("tracks", "car", "set", "tr-0002:4", "--after", "5")
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:4")
        self.assertIn("tr-0002:4 ждёт 5 (", err)
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:5", "tr-0002:4", "--dry-run")
        self.assertIn("tr-0002:1 потянет tr-0002:5 — 2 из 4\ntr-0002:1 потянет tr-0002:4 — 3 из 4", out)
        self.assertEqual(self.carried(), ["tr-0002:2"])  # a dry run writes nothing
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:5", "tr-0002:4")
        self.assertEqual(self.carried(), ["tr-0002:2", "tr-0002:5", "tr-0002:4"])
        self.assertEqual(
            Tracks(self.t.state, self.t.cfg).car_blockers(*Tracks(self.t.state, self.t.cfg).car("tr-0002:4")), []
        )  # its `after` rides with it
        # the area named across the tracks; the capacity by the model
        self.ok("tracks", "car", "set", "tr-0003:1", "--area", "tr-0002")
        with open(self.loco_brief, "a") as f:
            f.write("\n## tr-0003:1 из другого трека\n")
        self.ok("texts", "sync")  # the changed file is met again: a new version of the brief
        err = self.refused("--set", 'locomotive.capacity={"*": 3}', "tracks", "car", "carry", "tr-0002:1", "tr-0003:1")
        self.assertIn(
            "tr-0002:1 не потянет tr-0003:1: ёмкость — tr-0002:1 уже тянет 3 из 3 (—: locomotive.capacity)", err
        )
        self.ok("tracks", "car", "set", "tr-0002:1", "--model", "m-small")
        err = self.refused(
            "--set", 'locomotive.capacity={"m-small": 3, "*": 9}', "tracks", "car", "carry", "tr-0002:1", "tr-0003:1"
        )
        self.assertIn("уже тянет 3 из 3 (m-small: locomotive.capacity)", err)
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0003:1", "--at", "1")
        self.assertIn("tr-0002:1 потянет tr-0003:1 — 4 из 4", out)
        self.assertEqual(self.carried(), ["tr-0003:1", "tr-0002:2", "tr-0002:5", "tr-0002:4"])
        rows = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"].startswith("car_carr")]
        self.assertEqual(
            [(h["event"], h["car"], h.get("give")) for h in rows][-2:],
            [("car_carry", "1", ["tr-0003:1"]), ("car_carried", "1", None)],
        )
        self.assertEqual((rows[-1]["track"], rows[-1]["lead"], rows[-1]["at"]), ("tr-0003", "tr-0002:1", 1))

    def test_what_no_force_passes_and_what_force_with_why_passes(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:1")
        self.assertIn("tr-0002:1 не потянет tr-0002:1: tr-0002:1 — это сам локомотив", err)
        err = self.refused("tracks", "car", "carry", "tr-0002:3", "tr-0002:2")
        self.assertIn("tr-0002:2 едет за tr-0002:1: вагон едет за одним локомотивом", err)
        err = self.refused("tracks", "car", "carry", "tr-0002:3", "tr-0002:1")
        self.assertIn("tr-0002:1 сам локомотив (тянет 1): локомотив не прицепляют", err)
        err = self.refused("tracks", "car", "carry", "tr-0002:2", "tr-0002:3")
        self.assertIn("tr-0002:2 сам едет за tr-0002:1: прицепленный вагон никого не тянет", err)
        self.ok("tracks", "car", "stack", "tr-0002:7")
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:7", "--force", "--why", "x")
        self.assertIn("у tr-0002:7 свой объект стека st-0001: он едет сам", err)
        # soft: --force only with a reason, then recorded on the car and in the history
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:6", "--force")
        self.assertIn("--force — только с причиной: --why «…» (не пройдено: tr-0002:6: совместимость — размер M", err)
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:6", "--force", "--why", "владелец: одной правкой")
        self.assertIn("tr-0002:1 потянет tr-0002:6 — 2 из 4, мимо ворот: совместимость — размер M", out)
        x = self.car("tr-0002:6")["coupled"]
        self.assertEqual((x["forced"], x["why"], sorted(x["gates"])), (True, "владелец: одной правкой", ["DoR", "fit"]))
        h = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "car_carry"][-1]
        self.assertEqual((h["forced"], h["why"], list(h["gates"])), (True, "владелец: одной правкой", ["tr-0002:6"]))

    def test_the_context_ceiling_of_the_run_that_pulls_it(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False, ctx=400000)
        self.ok("agents", "attach", aid, RUN)
        err = self.refused("--set", "agents.ctx_max=350000", "tracks", "car", "carry", "tr-0002:1", "tr-0002:3")
        self.assertIn("tr-0002:1 не потянет tr-0002:3: потолок контекста — контекст ", err)
        out = self.ok("--set", "agents.ctx_max=500000", "tracks", "car", "carry", "tr-0002:1", "tr-0002:3")
        self.assertIn("tr-0002:3 поставлен и в очередь ag-0001, 2 из 2", out)  # the live run gets it too
        self.assertEqual([e["car"] for e in self.agents().get(aid)["queue"]], ["tr-0002:2", "tr-0002:3"])

    def test_a_new_run_of_the_locomotive_queues_only_the_cars_not_delivered(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3", "tr-0002:4")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        self.ok("agents", "next", aid, "--usage", "0.5")  # car 2 in its hands
        self.clock.m = 10
        self.ok("agents", "next", aid, "--usage", "0.5")  # car 2 handed in, car 3 in its hands
        self.turns([(11, 0)], finished=True)  # car 3 handed back too; then the run is stopped, not given car 4
        self.clock.m = 12
        self.ok("agents", "stop", aid, "--why", "потолок")
        self.assertTrue(self.agents().get(aid)["windows"][-1]["handed"])
        out = self.ok("agents", "start", "tr-0002:1", "--role", "build", "--usage", "0.5")
        a2 = out.splitlines()[0]
        self.assertEqual([e["car"] for e in self.agents().get(a2)["queue"]], ["tr-0002:4"])
        self.assertIn(
            "tr-0002:2 не поставлен в очередь: сдан прогоном %s (2015-11-20 10:10); дать его снова — depot2 "  # noqa: UP031
            "agents carry %s tr-0002:2" % (aid, a2),
            out,
        )
        self.assertIn("tr-0002:3 не поставлен в очередь: сдан прогоном %s (2015-11-20 10:12)" % aid, out)  # noqa: UP031
        self.assertIn("%s: вагоны, которые тянет его локомотив, — его очередь (1): tr-0002:4" % a2, out)  # noqa: UP031
        # stopped while it works on car 4: not delivered, the next run gets it again; given again, it waits again
        self.turns([(14, 0)], finished=False, run=RUN2)
        self.ok("agents", "attach", a2, RUN2)
        self.clock.m = 15
        self.ok("agents", "next", a2, "--usage", "0.5")
        self.turns([(16, 0)], finished=False, run=RUN2)
        self.clock.m = 17
        self.ok("agents", "stop", a2, "--why", "ушёл не туда")
        self.assertFalse(self.agents().get(a2)["windows"][-1]["handed"])
        a3 = self.start("tr-0002:1", "build")
        self.assertEqual([e["car"] for e in self.agents().get(a3)["queue"]], ["tr-0002:4"])
        self.assertEqual(
            self.agents().delivered("tr-0002:1"),
            {"tr-0002:2": (aid, at(10).isoformat()), "tr-0002:3": (aid, at(12).isoformat())},
        )

    def test_a_car_stopped_mid_work_shows_no_tick_and_one_handed_in_keeps_it_under_the_next_run(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        self.ok("agents", "next", aid, "--usage", "0.5")  # car 2 in its hands
        self.clock.m = 10
        self.ok("agents", "next", aid, "--usage", "0.5")  # car 2 handed in, car 3 in its hands
        self.turns([(11, 0)], finished=False)  # it works on car 3, and is stopped
        self.clock.m = 12
        self.ok("agents", "stop", aid, "--why", "ушёл не туда")

        def marks():
            return [
                (x["ref"], x["sign"])
                for x in json.loads(self.ok("car", "show", "tr-0002:1", "--json"))["locomotive"]["cars"]
            ]

        self.assertEqual(marks(), [("tr-0002:2", "✓"), ("tr-0002:3", "○")])  # car 3: no tick, it waits
        self.assertIn("- ✓ tr-0002:2 «вагон 2»\n- ○ tr-0002:3 «вагон 3»", self.ok("car", "show", "tr-0002:1"))
        show = self.ok("agents", "show", aid)
        self.assertIn(" · ✓ tr-0002:2 (сборка) · ○ tr-0002:3 (сборка, ", show)  # the run's own table: the same rule
        # the next run: car 3 in its queue, car 2 not; car 2 keeps its tick though this run never had it
        a2 = self.start("tr-0002:1", "build")
        self.assertEqual([e["car"] for e in self.agents().get(a2)["queue"]], ["tr-0002:3"])
        self.assertEqual(marks(), [("tr-0002:2", "✓"), ("tr-0002:3", "○")])


class BranchTest(LocoBase):
    """A locomotive's cars ride its branch: carry gives a car with a branch of its own the locomotive's (its own, its
    stack object's, else the name rule), so the run's gate «one branch per agent» lets it in at `agents next`.
    """

    def run_takes(self, *refs):
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        for i, ref in enumerate(refs):
            self.clock.m = 5 * (i + 1)
            out = self.ok("agents", "next", aid, "--usage", "0.5")
            self.assertNotIn("одна ветка у агента", out)
            self.assertEqual(self.agents().get(aid)["windows"][-1]["car"], ref)

    def test_a_lead_with_no_branch_gets_one_by_the_name_rule_and_its_cars_ride_it(self):
        Tracks(self.t.state, self.t.cfg).car_set("tr-0002:2", branch="feat-own")
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        self.assertIn("у tr-0002:1 не было ветки: tr-0002-1, по правилу имени — в ней едут его вагоны", out)
        self.assertIn("tr-0002:2 едет в ветке tr-0002:1 — tr-0002-1 (его своя, feat-own, осталась в его истории)", out)
        self.assertNotIn("tr-0002:3 едет в ветке", out)  # no branch of its own: nothing to take
        self.assertEqual(
            [self.car(r).get("branch") for r in ("tr-0002:1", "tr-0002:2", "tr-0002:3")],
            ["tr-0002-1", "tr-0002-1", None],
        )
        self.assertEqual(self.car("tr-0002:2")["coupled"]["branch_was"], "feat-own")
        rows = [
            h
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] in ("car_carry", "car_carried")
        ]
        self.assertEqual(
            [(h["event"], h.get("branch_named"), h.get("branch"), h.get("branch_was")) for h in rows],
            [
                ("car_carry", "tr-0002-1", None, None),
                ("car_carried", None, "tr-0002-1", "feat-own"),
                ("car_carried", None, None, None),
            ],
        )
        self.run_takes("tr-0002:2", "tr-0002:3")

    def test_a_lead_with_a_branch_gives_it_and_one_with_none_and_cars_with_none_writes_nothing(self):
        tr = Tracks(self.t.state, self.t.cfg)
        tr.car_set("tr-0002:1", branch="loco-b")
        tr.car_set("tr-0002:2", branch="feat-own")
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        self.assertIn("tr-0002:2 едет в ветке tr-0002:1 — loco-b (его своя, feat-own, осталась в его истории)", out)
        self.assertNotIn("не было ветки", out)
        self.assertEqual([self.car(r).get("branch") for r in ("tr-0002:1", "tr-0002:2")], ["loco-b", "loco-b"])
        self.run_takes("tr-0002:2")
        out = self.ok("tracks", "car", "carry", "tr-0003:1", "tr-0002:4", "--force", "--why", "другое место")
        self.assertNotIn("ветк", out)  # neither has a branch: one branch already, nothing written
        self.assertEqual([self.car(r).get("branch") for r in ("tr-0003:1", "tr-0002:4")], [None, None])

    def test_a_pr_of_its_own_is_refused_at_once_with_the_ready_command(self):
        Tracks(self.t.state, self.t.cfg).car_set("tr-0002:2", pr=7)
        err = self.refused("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        self.assertIn(
            "tr-0002:1 не потянет tr-0002:2: одна ветка у агента — у tr-0002:2 свой PR #7: у локомотива один "
            "PR (tr-0002:1); сцепленный, он берёт PR tr-0002:1, а #7 остаётся в его истории",
            err,
        )
        self.assertIn("depot2 tracks car carry tr-0002:1 tr-0002:2 --force --why «…»", err)
        self.assertEqual((self.carried(), self.car("tr-0002:2").get("in")), ([], None))  # a refusal couples nothing
        out = self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "--force", "--why", "старый PR закрыт")
        self.assertIn("tr-0002:2: его свой PR #7 остался в его истории; его PR — PR tr-0002:1", out)
        self.assertNotIn("едет в ветке", out)  # no branch of its own: none to take, none named
        c = self.car("tr-0002:2")
        self.assertEqual((c.get("pr"), c["coupled"]["pr_was"], c["coupled"]["forced"]), (None, 7, True))
        self.run_takes("tr-0002:2")

    # --- a locomotive's new branch: its cars ride it, by the same rule -------------------------------------------------

    def coupled_on(self, branch):
        """tr-0002:1 on `branch` pulls 2 (a branch of its own, taken) and 3 (none)."""
        tr = Tracks(self.t.state, self.t.cfg)
        tr.car_set("tr-0002:1", branch=branch)
        tr.car_set("tr-0002:2", branch="feat-own")
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        self.assertEqual(self.car("tr-0002:2")["branch"], branch)

    def branch_rows(self):
        return [
            (h["car"], h["lead"], h["branch"], h["branch_was"], h["by"])
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] == "car_branch"
        ]

    def branches(self):
        return [self.car(r).get("branch") for r in ("tr-0002:1", "tr-0002:2", "tr-0002:3")]

    def test_a_new_branch_by_car_set_goes_to_its_cars_and_the_run_takes_them(self):
        self.coupled_on("loco-b")
        out = self.ok("tracks", "car", "set", "tr-0002:1", "--branch", "loco-c")
        self.assertIn(
            "tr-0002:2 едет в новой ветке tr-0002:1 — loco-c (прежняя, loco-b, осталась в его сцепке и истории)", out
        )
        self.assertIn("tr-0002:3 едет в ветке tr-0002:1 — loco-c", out)  # none of its own: nothing written, said
        self.assertEqual(self.branches(), ["loco-c", "loco-c", None])
        self.assertEqual(self.car("tr-0002:2")["coupled"]["branch_was"], "loco-b")
        self.assertEqual(self.branch_rows(), [("2", "tr-0002:1", "loco-c", "loco-b", "tracks car set")])
        self.run_takes("tr-0002:2", "tr-0002:3")

    def test_a_new_branch_goes_to_the_cars_only_in_its_live_runs_queue_too(self):
        self.coupled_on("loco-b")
        Tracks(self.t.state, self.t.cfg).car_set("tr-0002:4", branch="feat-4")
        aid = self.start("tr-0002:1", "build")
        self.ok("agents", "carry", aid, "tr-0002:4")  # not coupled: it takes the run's branch
        self.assertEqual(self.car("tr-0002:4")["branch"], "loco-b")
        out = self.ok("tracks", "car", "set", "tr-0002:1", "--branch", "loco-c")
        self.assertIn(
            "tr-0002:4 (в очереди %s) едет в новой ветке tr-0002:1 — loco-c (прежняя, loco-b, осталась в его истории)"  # noqa: UP031
            % aid,
            out,
        )
        self.assertEqual(self.car("tr-0002:4")["branch"], "loco-c")
        self.assertNotIn("coupled", self.car("tr-0002:4"))
        rows = [
            (h["car"], h["branch"], h["branch_was"], h.get("agent"))
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] == "car_branch"
        ]
        self.assertEqual(rows[-2:], [("2", "loco-c", "loco-b", None), ("4", "loco-c", "loco-b", aid)])
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        for i, ref in enumerate(("tr-0002:2", "tr-0002:3", "tr-0002:4")):
            self.clock.m = 5 * (i + 1)
            self.assertNotIn("одна ветка у агента", self.ok("agents", "next", aid, "--usage", "0.5"))
            self.assertEqual(self.agents().get(aid)["windows"][-1]["car"], ref)

    def test_a_car_with_no_coupled_cars_gives_its_new_branch_to_its_runs_queue(self):
        Tracks(self.t.state, self.t.cfg).car_set("tr-0002:7", branch="feat-7")
        aid = self.start("tr-0002:6", "build")
        self.ok("agents", "carry", aid, "tr-0002:7")
        was = self.car("tr-0002:7")["branch"]
        self.ok("tracks", "car", "set", "tr-0002:6", "--branch", "solo-x")
        self.assertEqual((was != "solo-x", self.car("tr-0002:7")["branch"]), (True, "solo-x"))
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        self.ok("agents", "next", aid, "--usage", "0.5")
        self.assertEqual(self.agents().get(aid)["windows"][-1]["car"], "tr-0002:7")

    def test_a_new_branch_on_its_stack_object_by_stack_start_and_stack_set_goes_to_its_cars(self):
        self.coupled_on("loco-b")
        self.ok("tracks", "car", "stack", "tr-0002:1")  # its object st-0001, in the queue
        out = self.ok("stack", "start", "st-0001", "--branch", "loco-s")
        self.assertIn(
            "tr-0002:1 берёт ветку loco-s своего объекта st-0001 (его прежняя, loco-b, осталась в истории)", out
        )
        self.assertIn("tr-0002:2 едет в новой ветке tr-0002:1 — loco-s (прежняя, loco-b,", out)
        self.assertIn("tr-0002:3 едет в ветке tr-0002:1 — loco-s", out)
        self.assertEqual(self.branches(), ["loco-s", "loco-s", None])
        out = self.ok("stack", "set", "st-0001", "--branch", "loco-t")
        self.assertIn("tr-0002:2 едет в новой ветке tr-0002:1 — loco-t (прежняя, loco-s,", out)
        self.assertIn("tr-0002:3 едет в ветке tr-0002:1 — loco-t", out)
        self.assertEqual(self.branches(), ["loco-t", "loco-t", None])
        self.assertEqual(
            self.branch_rows(),
            [
                ("2", "tr-0002:1", "loco-s", "loco-b", "stack start"),
                ("2", "tr-0002:1", "loco-t", "loco-s", "stack set"),
            ],
        )
        rows = [
            (h["event"], h.get("branch"), h.get("branch_was"))
            for h in read_jsonl(self.t.state.path("tracks-history.jsonl"))
            if h["event"] in ("stack_start", "stack_set")
        ]
        self.assertEqual(rows, [("stack_start", "loco-s", "loco-b"), ("stack_set", "loco-t", "loco-s")])
        self.run_takes("tr-0002:2", "tr-0002:3")

    def test_a_pulled_cars_own_branch_is_refused_softly_and_passes_with_a_reason(self):
        self.coupled_on("loco-b")
        err = self.refused("tracks", "car", "set", "tr-0002:3", "--branch", "feat-x")
        self.assertIn(
            "tr-0002:3 едет с tr-0002:1: его ветка — ветка tr-0002:1, loco-b: у локомотива и его вагонов одна ветка",
            err,
        )
        self.assertIn(
            "Другая ветка ему одному — только с причиной: depot2 tracks car set tr-0002:3 --branch feat-x "
            "--force --why «…»",
            err,
        )
        self.assertIsNone(self.car("tr-0002:3").get("branch"))  # a refusal writes nothing
        self.assertIn(
            "--force — только с причиной",
            self.refused("tracks", "car", "set", "tr-0002:3", "--branch", "feat-x", "--force"),
        )
        self.assertIn(
            "--force — вместе с --branch", self.refused("tracks", "car", "set", "tr-0002:3", "--title", "x", "--force")
        )
        self.ok("tracks", "car", "set", "tr-0002:3", "--branch", "loco-b")  # its locomotive's: no gate
        out = self.ok("tracks", "car", "set", "tr-0002:3", "--branch", "feat-x", "--force", "--why", "отдельная проба")
        self.assertIn(
            "tr-0002:3: своя ветка feat-x, не tr-0002:1 — с --force (отдельная проба); agents next даст его "
            "прогону тоже только с --force",
            out,
        )
        self.assertEqual(self.car("tr-0002:3")["branch"], "feat-x")
        row = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "car_set"][-1]
        self.assertEqual(
            (row["car"], row["branch"], row["forced"], row["why"], list(row["gates"])),
            ("3", "feat-x", True, "отдельная проба", ["branch"]),
        )


class ModelTest(LocoBase):
    def test_the_model_by_default_another_with_a_reason_and_the_start_prints_it(self):
        sets = ("--set", "locomotive.model=m-big", "--set", "locomotive.effort=high")
        self.ok(*(*sets, "tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3"))
        self.assertEqual((self.car("tr-0002:1")["model"], self.car("tr-0002:1")["effort"]), ("m-big", "high"))
        err = self.refused(*(*sets, "tracks", "car", "set", "tr-0002:1", "--model", "m-small"))
        self.assertIn("не по умолчанию — только с причиной: model m-small (по умолчанию m-big) — --why «…»", err)
        err = self.refused(*(*sets, "tracks", "car", "set", "tr-0002:1", "--why", "дешевле"))
        self.assertIn("--why — вместе с --model или --effort", err)
        self.ok(*(*sets, "tracks", "car", "set", "tr-0002:1", "--model", "m-small", "--why", "мелочь, дешевле"))
        c = self.car("tr-0002:1")
        self.assertEqual((c["model"], c["model_why"]), ("m-small", "мелочь, дешевле"))
        show = self.ok(*(*sets, "car", "show", "tr-0002:1"))
        self.assertIn(
            "Локомотив tr-0002:1: модель m-small, усилие high (причина: мелочь, дешевле); тянет 2/4:\n"
            "- ○ tr-0002:2 «вагон 2»\n- ○ tr-0002:3 «вагон 3»",
            show,
        )
        out = self.ok(*(*sets, "agents", "start", "tr-0002:1", "--role", "build", "--usage", "0.5"))
        self.assertIn("tr-0002:1: модель m-small (своя у вагона), усилие high", out)
        self.assertIn("ag-0001: вагоны, которые тянет его локомотив, — его очередь (2): tr-0002:2, tr-0002:3", out)
        ag = self.agents().get("ag-0001")
        self.assertEqual(
            (ag["model"], ag["effort"], [(e["car"], e["role"]) for e in ag["queue"]]),
            ("m-small", "high", [("tr-0002:2", "build"), ("tr-0002:3", "build")]),
        )
        h = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "start"][-1]
        self.assertEqual(
            (h["model"], h["model_from"], h["effort"], h["queue"]),
            ("m-small", "car", "high", ["tr-0002:2", "tr-0002:3"]),
        )
        # back to the default: no reason needed, the old one goes
        self.ok(*(*sets, "tracks", "car", "set", "tr-0002:1", "--model", "m-big"))
        self.assertNotIn("model_why", self.car("tr-0002:1"))
        # a car of its own, no role's model: the config's model
        out = self.ok("agents", "start", "tr-0001:2", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0001:2: модель model-a (общая, model), усилие xhigh", out)
        out = self.ok("--set", "model=", "agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        self.assertNotIn("модель", out)  # nothing named: nothing printed

    def test_a_run_takes_its_roles_model_its_cars_own_beats_it_and_a_locomotive_keeps_its_own(self):
        models = ("--set", 'models={"sketch": "m-deep", "build": "m-fast"}', "--set", "effort=high")
        out = self.ok(*models, "agents", "start", "tr-0001:1", "--role", "sketch", "--usage", "0.5")
        self.assertIn("tr-0001:1: модель m-deep (его роли, models.sketch), усилие high", out)
        out = self.ok(*models, "agents", "start", "tr-0001:2", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0001:2: модель m-fast (его роли, models.build), усилие high", out)
        h = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "start"][-1]
        self.assertEqual((h["model"], h["model_from"], h["effort"]), ("m-fast", "role", "high"))
        out = self.ok(*models, "agents", "start", "tr-0002:7", "--role", "plan", "--usage", "0.5")
        self.assertIn("tr-0002:7: модель model-a (общая, model), усилие high", out)  # a role not named
        Tracks(self.t.state, self.t.cfg).car_set("tr-0002:6", model="m-own")
        out = self.ok(*models, "agents", "start", "tr-0002:6", "--role", "sketch", "--usage", "0.5")
        self.assertIn("tr-0002:6: модель m-own (своя у вагона), усилие high", out)
        # a locomotive: locomotive.model, as before, whatever its role
        lo = ("--set", "locomotive.model=m-big", "--set", "locomotive.effort=xhigh")
        self.ok(*(*lo, "tracks", "car", "carry", "tr-0002:1", "tr-0002:2"))
        out = self.ok(*models, *lo, "agents", "start", "tr-0002:1", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0002:1: модель m-big (локомотива, locomotive.model), усилие xhigh", out)
        for bad in ('{"review": "m"}', '{"build": ""}', '"m"'):
            err = self.refused("--set", "models=" + bad, "config")
            self.assertIn("models — {роль: имя модели или null: model} для ролей sketch, plan", err)

    def test_a_run_takes_its_cars_one_by_one_and_each_shows_its_sign(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 5
        self.ok("agents", "next", aid, "--usage", "0.5")
        show = self.ok("car", "show", "tr-0002:1")
        self.assertIn("- ▶ tr-0002:2 «вагон 2»\n- ○ tr-0002:3 «вагон 3»", show)
        self.clock.m = 10
        self.ok("agents", "next", aid, "--usage", "0.5")
        js = json.loads(self.ok("car", "show", "tr-0002:1", "--json"))
        self.assertEqual(
            [(x["ref"], x["mark"], x["sign"]) for x in js["locomotive"]["cars"]],
            [("tr-0002:2", "done", "✓"), ("tr-0002:3", "hands", "▶")],
        )
        self.assertEqual(
            (js["locomotive"]["pulls"], js["locomotive"]["capacity"], js["locomotive"]["run"]), (2, 4, aid)
        )
        js = json.loads(self.ok("car", "show", "tr-0002:3", "--json"))
        self.assertEqual((js["rides"], js["locomotive"]), ("tr-0002:1", None))
        self.assertIn(
            "Едет за tr-0002:1 «локомотив»: путь, ветка и PR — локомотива; статус и этап — за ним.",
            self.ok("car", "show", "tr-0002:3"),
        )
        # a pulled car gets no build run of its own; it gets its locomotive's branch
        err = self.refused("agents", "start", "tr-0002:2", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0002:2 едет за tr-0002:1: его собирают в запуске локомотива", err)


class ArrivedTest(LocoBase):
    """One rule for a single car and a locomotive: a run whose queue holds only cars that arrived has nothing to get —
    its settle finishes it; a car of its queue still to come keeps it waiting for that car.
    """

    def arrive(self, *refs, status="merged"):
        """The cars have arrived (merged, or dropped on their own), as the merge runner leaves them."""
        path = self.t.state.path("tracks.json")
        d = read_json(path)
        for trk in d["tracks"]:
            for c in trk["cars"]:
                if "%s:%s" % (trk["id"], c["n"]) in refs:  # noqa: UP031
                    c.update(status=status, stage="arrived")
        write_json(path, d)

    def test_a_locomotive_whose_run_built_its_cars_in_one_pr_is_finished_once_they_arrived(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3", "tr-0002:4")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.turns([(1, 0)], finished=True)  # its hand-back with the one PR: its queue never given
        self.assertIn("сдал tr-0002:1; дальше — tr-0002:2 (depot2 agents next " + aid, self.ok("agents"))
        self.ok("agents", "settle")
        self.assertEqual(self.agents().get(aid)["state"], "live")  # the PR not merged yet: its cars still to come
        self.arrive("tr-0002:1", "tr-0002:2", "tr-0002:3", "tr-0002:4")  # the PR merged: its cars arrive with it
        v = json.loads(self.ok("agents", "show", aid, "--json"))
        self.assertEqual((v["state"], v["unsettled"]), ("finished", True))  # over by its log, not settled yet
        self.ok("agents", "settle")
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag["windows"][-1]["handed"]), ("finished", True))  # as a single car's run
        v = json.loads(self.ok("agents", "show", aid, "--json"))
        self.assertEqual((v["state"], v["live"], v["unsettled"]), ("finished", False, False))
        js = json.loads(self.ok("car", "show", "tr-0002:1", "--json"))
        self.assertEqual([x["mark"] for x in js["locomotive"]["cars"]], ["done"] * 3)
        err = self.refused("agents", "next", aid, "--usage", "0.5")
        self.assertIn(
            aid + " давать нечего: вагоны его очереди прибыли (tr-0002:2, tr-0002:3, tr-0002:4), а его локомотив "
            "tr-0002:1 прибыл",
            err,
        )
        # a finished run still gets its next car: carry and next reopen it
        self.ok("agents", "carry", aid, "tr-0002:5")
        self.clock.m = 2
        self.ok("agents", "next", aid, "--usage", "0.5")
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag["windows"][-1]["car"], ag["queue"]), ("live", "tr-0002:5", []))

    def test_a_car_still_to_come_keeps_the_run_waiting_for_it(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        aid = self.start("tr-0002:1", "build")
        for ref in ("tr-0002:4", "tr-0002:5"):  # in its queue, not coupled: they do not follow the locomotive
            self.ok("agents", "carry", aid, ref)
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.turns([(1, 0)], finished=True)  # its hand-back with the one PR
        self.arrive("tr-0002:1", "tr-0002:2", "tr-0002:3")  # merged: the coupled cars arrive with it
        self.arrive("tr-0002:5", status="dropped")  # closed on its own: no work to get
        self.ok("agents", "settle")
        v = json.loads(self.ok("agents", "show", aid, "--json"))
        self.assertEqual((v["state"], v["live"], self.agents().get(aid)["state"]), ("waiting", True, "live"))
        self.assertEqual(v["state_text"], "сдал tr-0002:1; дальше — tr-0002:4 (depot2 agents next " + aid + ")")
        self.clock.m = 2
        self.ok("agents", "next", aid, "--usage", "0.5")
        ag = self.agents().get(aid)
        self.assertEqual((ag["windows"][-1]["car"], ag.get("queue")), ("tr-0002:4", []))
        row = [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == "next"][-1]
        self.assertEqual((row["give"], row["arrived"]), ("tr-0002:4", ["tr-0002:2", "tr-0002:3", "tr-0002:5"]))
        # its hand-back on the last car: nothing to get (its locomotive arrived, no tail) — over
        self.turns([(3, 0)], finished=True)
        self.ok("agents", "settle")
        ag = self.agents().get(aid)
        self.assertEqual((ag["state"], ag["windows"][-1]["handed"]), ("finished", True))

    def test_the_locomotives_tail_keeps_the_run_waiting_until_it_arrived(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2")
        aid = self.start("tr-0002:1", "build")
        self.turns([(0, 30)], finished=False)
        self.ok("agents", "attach", aid, RUN)
        self.clock.m = 1
        self.ok("agents", "next", aid, "--usage", "0.5")
        self.turns([(3, 0)], finished=True)
        self.ok("agents", "settle")
        self.assertIn("сдал tr-0002:2; дальше — снова локомотив tr-0002:1, его хвост", self.ok("agents"))
        self.arrive("tr-0002:1", "tr-0002:2")
        self.ok("agents", "settle")
        self.assertEqual(self.agents().get(aid)["state"], "finished")


class TrainTest(LocoBase):
    def test_several_locomotives_in_a_train_each_takes_one_slot(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        with open(self.loco_brief, "a") as f:
            f.write("\n## tr-0002:5 за четвёртым\n")
        self.ok("tracks", "car", "set", "tr-0002:4", "--brief", self.loco_brief)
        self.ok("tracks", "car", "carry", "tr-0002:4", "tr-0002:5")
        cars = []
        for n in ("1", "2", "3", "4", "5", "7"):
            cars += ["--car", "tr-0002:" + n]
        self.ok("trains", "add", "--name", "north", "--title", "Север", "--slots", "max 2", *cars)
        self.ok("--set", "stack.slots=4", "trains", "state", "north", "impl")
        nx = json.loads(self.ok("--set", "stack.slots=4", "trains", "next", "--json"))
        self.assertEqual([p["car"] for p in nx["picks"]], ["tr-0002:1", "tr-0002:4"])  # a pulled car starts with it
        for ref in ("tr-0002:1", "tr-0002:4"):
            self.ok("--set", "stack.slots=4", "tracks", "car", "stack", ref, "--start")
        trs = Trains(self.t.state, self.t.cfg)
        self.assertEqual([c["n"] for c in trs.busy(trs.get("north"))], ["1", "4"])  # two slots, five cars running
        self.assertEqual([self.car("tr-0002:" + n)["status"] for n in ("2", "3", "5")], ["running"] * 3)
        err = self.refused("--set", "stack.slots=4", "tracks", "car", "stack", "tr-0002:7", "--start")
        self.assertIn("north", err)  # the train's two slots are taken
        out = self.ok("--set", "stack.slots=4", "train", "north")
        self.assertIn("| 1 | tr-0002:1 | P5 | tr-0002 Работа | [локомотив, тянет 2/4] локомотив |", out)
        self.assertIn("| 2 | tr-0002:2 | P5 | tr-0002 Работа | ↳ вагон 2 (за tr-0002:1) |", out)
        self.assertIn("за tr-0002:1: в работе | сборка |", out)
        self.assertIn(
            "Локомотивы:\n- tr-0002:1 — модель —, усилие —, тянет 2/4: ○ tr-0002:2, ○ tr-0002:3\n"
            "- tr-0002:4 — модель —, усилие —, тянет 1/4: ○ tr-0002:5",
            out,
        )
        self.assertIn("Локомотивы:", self.ok("--set", "stack.slots=4", "trains"))
        js = json.loads(self.ok("--set", "stack.slots=4", "trains", "--json"))
        north = next(x for x in js["trains"] if x["name"] == "north")
        self.assertEqual(
            [(c["ref"], (c["locomotive"] or {}).get("pulls"), c["rides"]) for c in north["cars"]][:3],
            [("tr-0002:1", 2, None), ("tr-0002:2", None, "tr-0002:1"), ("tr-0002:3", None, "tr-0002:1")],
        )

    def test_a_pulled_car_starts_with_its_locomotive_and_its_show_says_it_rides(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        self.ok("trains", "add", "--name", "south", "--title", "Юг", "--car", "tr-0002:2")  # not in implementation
        out = self.ok("agents", "start", "tr-0002:1", "--role", "build", "--usage", "0.5")
        self.assertIn("tr-0002:2 за tr-0002:1: в работе, «сборка»", out)
        self.assertIn("note: поезд south — «дизайн»: tr-0002:2 поехал за локомотивом tr-0002:1", out)
        self.assertNotIn("взят на путь вручную", out)  # it holds no slot: its locomotive does
        self.assertEqual(self.car("tr-0002:2")["status"], "running")
        show = self.ok("car", "show", "tr-0002:2")
        self.assertIn(
            "По маршруту — едет за tr-0002:1: этап двигает локомотив (depot2 car stage tr-0002:1 …); "
            "отдельно — только с --force --why «…».",
            show,
        )
        self.assertNotIn("Отсюда по маршруту", show)
        self.assertIn("Отсюда по маршруту: ", self.ok("car", "show", "tr-0002:1"))  # the locomotive keeps its route


class FollowTest(LocoBase):
    def start_loco(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        out = self.ok("tracks", "car", "stack", "tr-0002:1", "--start")
        self.assertIn("tr-0002:2 за tr-0002:1: в работе, «сборка»", out)
        return out

    def test_the_cars_follow_it_back_and_park_return_them_with_their_stages(self):
        self.ok("car", "stage", "tr-0002:3", "bogie", "--why", "без брифа", "--force")
        self.start_loco()
        for n in ("2", "3"):
            c = self.car("tr-0002:" + n)
            self.assertEqual((c["status"], c["stage"], c["stacked_from"]), ("running", "build", "waiting"))
        rows = [h for h in read_jsonl(self.t.state.path("tracks-history.jsonl")) if h["event"] == "car_follow"]
        self.assertEqual(
            [(h["track"], h["car"], h["lead"], h["status"]) for h in rows],
            [("tr-0002", "2", "tr-0002:1", "running"), ("tr-0002", "3", "tr-0002:1", "running")],
        )
        # by hand: refused, they follow it
        self.assertIn(
            "tr-0002:2 едет за tr-0002:1: его статус — за локомотивом",
            self.refused("tracks", "car", "set", "tr-0002:2", "--status", "pr"),
        )
        self.assertIn(
            "tr-0002:2 едет за tr-0002:1: его этап — за локомотивом", self.refused("car", "stage", "tr-0002:2", "docs")
        )
        self.assertIn(
            "tr-0002:2 едет за tr-0002:1: в стек идёт с локомотивом",
            self.refused("tracks", "car", "stack", "tr-0002:2"),
        )
        # back: each to its own planning stage and open status; still coupled
        out = self.ok("stack", "done", "st-0001", "--car", "back", "--reason", "переделать")
        self.assertIn("tr-0002:3 за tr-0002:1: ждёт, «тележка»", out)
        self.assertEqual(
            [(self.car("tr-0002:" + n)["status"], self.car("tr-0002:" + n)["stage"]) for n in "23"],
            [("waiting", "sketch"), ("waiting", "bogie")],
        )
        self.assertEqual(self.carried(), ["tr-0002:2", "tr-0002:3"])
        # again, then parked: they wait with its PR, no slot
        self.ok("tracks", "car", "stack", "tr-0002:1", "--start")
        self.ok("stack", "set", "st-0002", "--pr", "41")
        self.assertEqual(self.car("tr-0002:2")["status"], "pr")
        self.ok("stack", "park", "st-0002", "--reason", "ждёт поезда")
        self.assertEqual(
            [(self.car("tr-0002:" + n)["status"], self.car("tr-0002:" + n)["stage"]) for n in "23"],
            [("pr", "build"), ("pr", "build")],
        )
        self.assertTrue(Tracks(self.t.state, self.t.cfg).parked(self.car("tr-0002:1")))
        self.assertEqual(
            Tracks(self.t.state, self.t.cfg).busy_cars(
                [Tracks(self.t.state, self.t.cfg).car("tr-0002:" + n) for n in "123"]
            ),
            [],
        )

    def test_a_scrapped_locomotive_leaves_its_cars_on_their_tracks(self):
        self.start_loco()
        out = self.ok("stack", "done", "st-0001", "--car", "dropped", "--reason", "закрыт без мерджа")
        self.assertIn("tr-0002:2 отцеплен от списанного tr-0002:1: назад на свой трек, ждёт, «эскиз»", out)
        for n in "23":
            c = self.car("tr-0002:" + n)
            self.assertEqual((c["status"], c["stage"], c.get("in")), ("waiting", "sketch", None))
        self.assertEqual(self.carried(), [])
        self.assertTrue(Tracks(self.t.state, self.t.cfg).startable(*Tracks(self.t.state, self.t.cfg).car("tr-0002:2")))

    def test_uncarry_sends_it_back_and_out_of_the_runs_queue(self):
        self.ok("tracks", "car", "carry", "tr-0002:1", "tr-0002:2", "tr-0002:3")
        aid = self.start("tr-0002:1", "build")
        self.assertEqual(self.car("tr-0002:3")["status"], "running")
        err = self.refused("tracks", "car", "uncarry", "tr-0002:1", "tr-0002:4", "--why", "x")
        self.assertIn("tr-0002:4 не едет за tr-0002:1", err)
        out = self.ok("tracks", "car", "uncarry", "tr-0002:1", "tr-0002:3", "--why", "не нужен")
        self.assertIn("tr-0002:3 отцеплен от tr-0002:1: назад на свой трек, ждёт, «эскиз»; tr-0002:1 тянет 1 из 4", out)
        self.assertIn("tr-0002:3 снят и из очереди ag-0001", out)
        self.assertEqual([e["car"] for e in self.agents().get(aid)["queue"]], ["tr-0002:2"])
        c = self.car("tr-0002:3")
        self.assertEqual((c["status"], c["stage"], c.get("in"), c.get("coupled")), ("waiting", "sketch", None, None))
        h = read_jsonl(self.t.state.path("tracks-history.jsonl"))[-1]
        self.assertEqual((h["event"], h["car"], h["lead"], h["why"]), ("car_uncarried", "3", "tr-0002:1", "не нужен"))


class RunnerTest(MergeBase):
    def test_the_runner_closes_the_locomotive_and_every_car_it_pulls(self):
        tr = Tracks(self.t.state, self.t.cfg)
        t = tr.add("Трек")
        tr.car_add(t["id"], "локомотив", n="1", branch="feat-a")
        tr.car_add(t["id"], "первый", n="2", size="S")
        tr.car_add(t["id"], "второй", n="3", size="S", after=["2"])
        self.ok("tracks", "car", "carry", "tr-0001:1", "tr-0001:2", "tr-0001:3")
        self.pr(301, "feat-a", {"a.txt": "A\n"}, stack=False)
        self.ok("trains", "add", "--name", "one", "--title", "Один", "--car", "tr-0001:2", "--car", "tr-0001:3")
        self.ok("trains", "state", "one", "impl")
        self.ok("tracks", "car", "stack", "tr-0001:1", "--start")
        self.ok("stack", "set", "st-0001", "--pr", "301")
        self.ok("stack", "post", "st-0001")
        self.assertEqual([self.car(n)["stage"] for n in "123"], ["acceptance"] * 3)
        self.ok("merge", "add", "301", "--word", "локомотив — мердж")
        self.assertEqual([self.car(n)["stage"] for n in "123"], ["queued"] * 3)
        rc, out, err = self.team("merge", "run")
        self.assertEqual(rc, 0, out + err)
        self.assertEqual([(self.car(n)["status"], self.car(n)["stage"]) for n in "123"], [("merged", "arrived")] * 3)
        self.assertIn("tr-0001:2 за tr-0001:1: слит", out)
        self.assertIn("tr-0001:3 за tr-0001:1: слит, «прибыл»", out)
        self.assertEqual(Trains(self.t.state, self.t.cfg).get("one")["state"], "arrived")  # its cars closed with it

    def ok(self, *argv):
        rc, out, err = self.team(*argv)
        self.assertEqual(rc, 0, "%s: %s" % (" ".join(argv), err))  # noqa: UP031
        return out

    def car(self, n):
        return Tracks(self.t.state, self.t.cfg).car("tr-0001:" + n)[1]


SECTIONS = (
    GOOD
    + """
## tr-0001:2 второй вагон
### Проверка по принципам
- 5: ок — своё
- 11: ок
"""
)


class MarksTest(DepotBase):
    def test_one_pr_marks_every_car_and_a_cars_own_section_its_own(self):
        brief = os.path.join(self.t.dir, "loco.md")
        with open(brief, "w") as f:
            f.write(BRIEF_TEXT + "\n## tr-0001:1 первый\n\n## tr-0001:2 второй\n")
        self.ok("tracks", "add", "--title", "Поиск")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "локомотив", "--brief", brief)
        for n in ("1", "2"):
            self.ok("tracks", "car", "add", "tr-0001", "--title", "вагон " + n, "--size", "S")
        self.ok("tracks", "car", "carry", "tr-0001:0", "tr-0001:1", "tr-0001:2")
        self.ok("tracks", "car", "stack", "tr-0001:0", "--start")
        self.ok("stack", "set", "st-0001", "--pr", "301", "--branch", "feat")
        self.prs({301: SECTIONS})
        out = self.ok("tracks", "car", "check", "tr-0001:0", "--from-pr")
        self.assertIn("tr-0001:1 (прицеплен): раздел PR — ", out)
        self.assertIn("tr-0001:2 (прицеплен): свой раздел — ", out)
        lead, one, two = (self.car("tr-0001:" + n)["marks"] for n in "012")
        self.assertEqual({k: v["mark"] for k, v in lead.items()}, {"5": "ok", "26": "na", "11": "ok", "4": "bad"})
        self.assertEqual({k: v["mark"] for k, v in one.items()}, {k: v["mark"] for k, v in lead.items()})
        self.assertEqual({k: (v["mark"], v["text"]) for k, v in two.items()}, {"5": ("ok", "своё"), "11": ("ok", None)})
        # its own section misses gate 26: the locomotive's PR does not go into the queue
        self.ok("stack", "post", "st-0001", *self.handed("st-0001"), "--force", "--why", "проба")
        rc, out, err = self.team("merge", "add", "301", "--word", "301 — мердж")
        self.assertEqual(rc, 1)
        self.assertIn("принципы, ворота: tr-0001:2: нет строки — 26", err)
        # a pulled car's own check reads its locomotive's PR
        out = self.ok("tracks", "car", "check", "tr-0001:2", "--from-pr")
        self.assertIn("tr-0001:2: ", out)
