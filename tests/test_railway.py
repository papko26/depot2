"""Domain rules, lossless legacy records and the railway application boundary."""

import ast
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from helpers import write_state as write_json
from test_extras import Base

from depot2 import webui
from depot2.modules.railway import Car, StageTransition, TransitionError
from depot2.modules.railway.cars.errors import StageError
from depot2.modules.railway.cars.records import CarRecord, record_transition, start
from depot2.modules.railway.cars.service import CarService
from depot2.tracks import Tracks

AT = "2026-12-02T12:00:00+00:00"


class CarDomainTest(unittest.TestCase):
    def test_new_car_starts_as_a_bogie_with_independent_history(self):
        car, other = Car(title="Search"), Car(title="Accounts")
        self.assertEqual((car.stage, car.priority, car.dependencies, car.returns), ("bogie", 5, (), 0))
        car.move("sketch", by="owner", at=AT)
        self.assertEqual((other.stage, other.history), ("bogie", ()))

    def test_public_domain_import_does_not_load_application_or_storage(self):
        code = """
import sys
from depot2.modules.railway import Car
car = Car(ref="tr-0001:0", stage="sketch")
car.move("project", by="owner", at="fixed")
assert car.stage == "project"
for name in ("depot2.store", "depot2.config", "depot2.i18n", "depot2.stages", "depot2.webui"):
    assert name not in sys.modules, name
"""
        subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).resolve().parents[1])

    def test_application_no_longer_imports_the_removed_stages_module(self):
        package = Path(__file__).resolve().parents[1] / "depot2"
        self.assertFalse((package / "stages.py").exists())
        for path in package.rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    self.assertFalse(any(n.name == "depot2.stages" for n in node.names), str(path))
                elif isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "depot2.stages", str(path))
                    if node.level:
                        self.assertNotEqual(node.module, "stages", str(path))
                    if node.level and node.module is None:
                        self.assertFalse(any(n.name == "stages" for n in node.names), str(path))
                    if node.module == "depot2":
                        self.assertFalse(any(n.name == "stages" for n in node.names), str(path))

    def test_manual_move_records_actor_time_and_reason(self):
        car = Car(ref="tr-0001:0", title="Search", stage="sketch", dependencies=("st-0001",), priority=8)
        event = car.move("project", by="owner", at=AT, why="  inspect the code  ")
        self.assertEqual((car.ref, car.title, car.dependencies, car.priority), ("tr-0001:0", "Search", ("st-0001",), 8))
        self.assertEqual((car.stage, car.history), ("project", (event,)))
        self.assertEqual(event, StageTransition("project", "sketch", AT, "owner", "inspect the code"))

    def test_rejected_move_leaves_the_entity_unchanged(self):
        car = Car(stage="bogie")
        before = deepcopy(car)
        with self.assertRaises(TransitionError) as error:
            car.move("build", by="owner", at=AT)
        self.assertEqual(
            (error.exception.code, error.exception.current, error.exception.target), ("off_route", "bogie", "build")
        )
        self.assertEqual(car, before)

    def test_backwards_and_scrapping_moves_need_a_reason(self):
        for current, target, code in (
            ("project", "sketch", "needs_why_back"),
            ("scrapped", "bogie", "needs_why_back"),
            ("project", "scrapped", "needs_why_scrap"),
        ):
            with self.subTest(current=current, target=target):
                car = Car(stage=current)
                with self.assertRaises(TransitionError) as error:
                    car.move(target, by="owner", at=AT, why=" ")
                self.assertEqual(error.exception.code, code)
                car.move(target, by="owner", at=AT, why="reconsidered")
                self.assertEqual(car.stage, target)

    def test_forced_correction_needs_a_reason_and_copies_gate_details(self):
        car = Car(stage="bogie")
        with self.assertRaises(TransitionError) as error:
            car.move("build", by="owner", at=AT, force=True)
        self.assertEqual(error.exception.code, "force_needs_why")
        gates = {"DoR": ["brief"]}
        event = car.move("build", by="owner", at=AT, force=True, why="migration correction", gates=gates)
        gates["DoR"].append("after")
        self.assertTrue(event.forced and event.off_route)
        self.assertEqual(event.gates, {"DoR": ["brief"]})

    def test_unknown_target_is_not_recorded_even_when_forced(self):
        car = Car(stage="bogie")
        with self.assertRaises(TransitionError) as error:
            car.move("unknown", by="owner", at=AT, force=True, why="correction")
        self.assertEqual(error.exception.code, "no_stage")
        self.assertEqual((car.stage, car.history), ("bogie", ()))

    def test_recording_allows_off_route_but_manual_moves_do_not(self):
        car = Car(stage="sketch")
        event = car.record_transition("acceptance", by="stack post", at=AT)
        self.assertTrue(event.off_route)
        self.assertFalse(event.forced)

    def test_repeating_a_record_is_noop_but_manual_repeat_is_rejected(self):
        car = Car(stage="build")
        self.assertIsNone(car.record_transition("build", by="sync", at=AT))
        self.assertEqual(car.history, ())
        with self.assertRaises(TransitionError) as error:
            car.move("build", by="owner", at=AT)
        self.assertEqual(error.exception.code, "already")

    def test_only_returns_to_work_increment_the_counter(self):
        for current, target, expected in (
            ("acceptance", "build", 1),
            ("queued", "docs", 1),
            ("queued", "acceptance", 0),
            ("docs", "build", 0),
        ):
            with self.subTest(current=current, target=target):
                car = Car(stage=current, returns=2)
                event = car.record_transition(target, by="command", at=AT)
                self.assertEqual((car.returns, event.returned), (2 + expected, bool(expected)))

    def test_start_replaces_history_without_resetting_return_count(self):
        car = Car(stage="queued", returns=3)
        car.record_transition("build", by="retry", at=AT)
        car.start("sketch", by="initialize", at=AT)
        self.assertEqual((car.returns, len(car.history), car.history[0].previous), (4, 1, None))

    def test_previous_planning_uses_history_then_explicit_or_brief_default(self):
        car = Car(stage="project")
        car.record_transition("build", by="start", at=AT)
        car.record_transition("acceptance", by="post", at=AT)
        self.assertEqual(car.previous_planning(), "project")
        self.assertEqual(Car().previous_planning(has_brief=True), "sketch")
        self.assertEqual(Car().previous_planning(), "bogie")
        self.assertEqual(Car().previous_planning(default="project"), "project")


class CarRecordTest(unittest.TestCase):
    def test_roundtrip_keeps_all_representations_and_unknown_fields(self):
        records = [
            {},
            {
                "n": "parser",
                "title": "Search",
                "after": ["0"],
                "priority": 7,
                "stage": "sketch",
                "stages": [{"stage": "sketch", "future": {"nested": [1]}, "forced": False}],
                "future": [None, {"keep": True}],
            },
            {"id": "st-0001", "title": "Search", "depends_on": ["st-0002"], "where": "queue", "returns": "2"},
            {"id": "wl-0001", "title": "A wish", "stage": None, "stages": None},
            {"id": "th-0001", "topic": "Offline search?", "priority": None, "questions": ["How?"]},
        ]
        for raw in records:
            with self.subTest(record=raw):
                before = deepcopy(raw)
                adapter = CarRecord(raw, default_stage="bogie")
                self.assertEqual(adapter.dump(adapter.load()), before)
                self.assertEqual(adapter.changes(adapter.load()), {})
                self.assertEqual(raw, before)

    def test_old_defaults_are_not_materialized_by_a_read_or_noop(self):
        raw = {"id": "st-0001", "title": "Legacy", "stage": None, "future": {"keep": True}}
        before = deepcopy(raw)
        adapter = CarRecord(raw, default_stage="build")
        entity = adapter.load()
        self.assertEqual((entity.stage, entity.priority, entity.history), ("build", 5, ()))
        self.assertEqual(adapter.dump(entity), raw)
        self.assertIsNone(record_transition(raw, "build", "sync", at=AT, default="build"))
        self.assertEqual(raw, before)

    def test_topic_and_stack_dependencies_keep_their_original_keys(self):
        adapter = CarRecord({"id": "th-0001", "topic": "Old", "depends_on": ["st-0001"], "future": 42})
        entity = adapter.load()
        entity.title, entity.dependencies, entity.priority = "New", ("st-0002",), 8
        self.assertEqual(
            adapter.dump(entity),
            {"id": "th-0001", "topic": "New", "depends_on": ["st-0002"], "priority": 8, "future": 42},
        )

    def test_appending_preserves_old_history_rows_verbatim(self):
        raw = {
            "n": "0",
            "stage": "queued",
            "returns": "2",
            "stages": [{"stage": "queued", "from": "acceptance", "future": {"flags": [1]}, "forced": False}],
            "extension": {"opaque": [1, 2]},
        }
        before, extension = deepcopy(raw), raw["extension"]
        row = record_transition(raw, "build", "merge drop", at=AT, why=" retry ", forced=True, gates={"DoR": ["brief"]})
        self.assertEqual(raw["stages"][0], before["stages"][0])
        self.assertIs(raw["extension"], extension)
        self.assertIs(row, raw["stages"][-1])
        self.assertEqual(
            row,
            {
                "stage": "build",
                "from": "queued",
                "at": AT,
                "by": "merge drop",
                "why": "retry",
                "forced": True,
                "return": True,
                "gates": {"DoR": ["brief"]},
            },
        )
        self.assertEqual(raw["returns"], 3)

    def test_mapping_ref_change_requires_the_existing_relocation_operation(self):
        adapter = CarRecord({"n": "0"}, ref="tr-0001:0")
        entity = adapter.load()
        entity.ref = "tr-0002:0"
        with self.assertRaises(ValueError):
            adapter.dump(entity)

    def test_mapping_rejects_rewriting_old_history(self):
        adapter = CarRecord({"stage": "build", "stages": [{"stage": "build", "at": AT}]})
        entity = adapter.load()
        entity.history = (replace(entity.history[0], stage="arrived"),)
        with self.assertRaises(ValueError):
            adapter.dump(entity)

    def test_start_initializes_stage_and_keeps_unrelated_fields(self):
        raw = {"title": "Old", "returns": "2", "stages": [{"stage": "build", "extra": True}], "extension": []}
        row = start(raw, "sketch", "init", at=AT)
        self.assertEqual(raw, {"title": "Old", "returns": "2", "stage": "sketch", "stages": [row], "extension": []})
        self.assertEqual(row, {"stage": "sketch", "from": None, "at": AT, "by": "init", "why": None})

    def test_invalid_target_does_not_change_raw_records(self):
        raw = {"stage": "sketch", "stages": [], "opaque": {"data": [1]}}
        before = deepcopy(raw)
        with self.assertRaises(TransitionError):
            record_transition(raw, "unknown", "command", at=AT)
        self.assertEqual(raw, before)


class RailwayServiceTest(Base):
    def setUp(self):
        super().setUp()
        self.ok("tracks", "add", "--title", "Search")
        self.ok("tracks", "add", "--title", "Accounts")
        self.ok("tracks", "car", "add", "tr-0001", "--title", "Parser", "--stage", "sketch")

    def ok(self, *args):
        code, out, err = self.team(*args)
        self.assertEqual(code, 0, err)
        return out

    def test_service_uses_the_domain_entity(self):
        service = CarService(self.t.state, self.t.cfg, "tr-0001:0")
        self.assertIsInstance(service.entity(), Car)
        previous, rows = service.move("project", by="owner")
        self.assertEqual((previous, len(rows), service.entity().stage), ("sketch", 1, "project"))
        self.assertEqual(Tracks(self.t.state, self.t.cfg).car("tr-0001:0")[1]["stage"], "project")

    def test_old_and_stack_refs_resolve_to_the_moved_car_identity(self):
        self.ok("tracks", "car", "stack", "tr-0001:0", "--start", "--force", "--why", "fixture")
        self.ok("tracks", "car", "move", "tr-0001:0", "--to", "tr-0002", "--why", "another theme")
        for ref in ("tr-0001:0", "st-0001", "tr-0002:0"):
            with self.subTest(ref=ref):
                service = CarService(self.t.state, self.t.cfg, ref)
                self.assertEqual(service.entity().ref, "tr-0002:0")
                payload = service.to_json()
                self.assertEqual((payload["ref"], payload["car"], payload["object"]), (ref, "tr-0002:0", "st-0001"))

    def test_queue_representations_use_the_same_model(self):
        # the queues (wishes, to-think, todo) are tracks: an entry is a car on its track, the same model
        self.ok("tracks", "add", "--title", "Wishes")
        self.ok("tracks", "car", "add", "tr-0003", "--title", "Dark mode")
        service = CarService(self.t.state, self.t.cfg, "tr-0003:0")
        self.assertEqual((service.entity().ref, service.entity().title), ("tr-0003:0", "Dark mode"))
        service.move("sketch", by="owner")
        self.assertEqual(service.to_json()["stage"], "sketch")
        with self.assertRaises(StageError):
            CarService(self.t.state, self.t.cfg, "wl-0001")

    def test_reading_a_legacy_entity_does_not_write_defaults(self):
        tracks = Tracks(self.t.state, self.t.cfg)
        raw = tracks.car("tr-0001:0")[1]
        for key in ("stage", "stages", "priority"):
            raw.pop(key, None)
        write_json(tracks.path, tracks.data)
        before = self.t.state.load(tracks.path)
        service = CarService(self.t.state, self.t.cfg, "tr-0001:0")
        entity = service.entity()
        self.assertEqual((entity.stage, entity.priority), ("bogie", 5))
        self.assertIsNone(service.to_json()["priority"])
        self.assertEqual(self.t.state.load(tracks.path), before)


class RailwaySourceDiscoveryTest(unittest.TestCase):
    def test_nested_sources_and_assets_are_watched_but_bytecode_is_not(self):
        with tempfile.TemporaryDirectory(prefix="depot2-nested-code-") as root:
            nested = Path(root) / "depot2/modules/railway/cars/model.py"
            nested.parent.mkdir(parents=True)
            nested.write_text("VALUE = 1\n")
            cache = nested.parent / "__pycache__/cached.py"
            cache.parent.mkdir()
            cache.write_text("this is not valid Python\n")
            asset = Path(root) / "depot2/web/assets/car.svg"
            asset.parent.mkdir(parents=True)
            asset.write_text("<svg/>\n")
            self.assertEqual(webui.code_files(root), sorted([str(nested), str(asset)]))
            stamp = webui.code_stamp(root)
            nested.write_text("VALUE = 1000\n")
            self.assertNotEqual(webui.code_stamp(root), stamp)
            self.assertIsNone(webui.code_broken(root))
            nested.write_text("def broken(:\n")
            self.assertIn("modules/railway/cars/model.py", webui.code_broken(root))
