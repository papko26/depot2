"""Lossless mapping of legacy JSON records to Car; no file access or migrations.

Identity resolution and legacy stage inference belong to the owning service.
Only changed fields are written, and existing history rows remain verbatim.
"""

from copy import deepcopy

from .lifecycle import previous_planning as _previous_planning
from .model import Car, StageTransition


def _refused(key):
    """A mapping refused, in the run's language (the catalogs load only here: the domain import stays without them)."""
    from .... import i18n

    return ValueError(i18n.t(key))


def history_from_record(rows):
    return tuple(
        StageTransition(
            stage=row["stage"],
            previous=row.get("from"),
            at=row.get("at"),
            by=row.get("by"),
            why=row.get("why"),
            off_route=bool(row.get("off_route")),
            forced=bool(row.get("forced")),
            returned=bool(row.get("return")),
            gates=deepcopy(row.get("gates")),
        )
        for row in rows or ()
    )


def transition_to_record(event):
    row = {"stage": event.stage, "from": event.previous, "at": event.at, "by": event.by, "why": event.why}
    for key, value in (("off_route", event.off_route), ("forced", event.forced), ("return", event.returned)):
        if value:
            row[key] = True
    if event.gates:
        row["gates"] = deepcopy(event.gates)
    return row


class CarRecord:
    """A snapshot and field mapping for one legacy representation of a car."""

    def __init__(self, record, ref=None, default_stage=None) -> None:
        self._original = deepcopy(record)
        self._title_key = "title" if "title" in record else "topic" if "topic" in record else "title"
        self._dependencies_key = "depends_on" if "depends_on" in record else "after"
        self._baseline = Car(
            ref=ref if ref is not None else record.get("id"),
            title=record.get("title") or record.get("topic") or "",
            stage=record.get("stage") or default_stage,
            dependencies=tuple(record.get(self._dependencies_key) or ()),
            priority=record.get("priority", 5),
            history=history_from_record(record.get("stages")),
            returns=int(record.get("returns") or 0),
        )

    def load(self):
        return deepcopy(self._baseline)

    def changes(self, car, *, reset_history=False):
        if car.ref != self._baseline.ref:
            raise _refused("stages.record_ref")
        changed = {}
        for attr, key in (
            ("title", self._title_key),
            ("stage", "stage"),
            ("priority", "priority"),
            ("returns", "returns"),
            ("dependencies", self._dependencies_key),
        ):
            value = getattr(car, attr)
            if value != getattr(self._baseline, attr):
                changed[key] = list(value) if attr == "dependencies" else deepcopy(value)
        if reset_history:
            changed["stage"] = car.stage
            changed["stages"] = [transition_to_record(event) for event in car.history]
        elif tuple(car.history) != self._baseline.history:
            old = self._baseline.history
            if tuple(car.history[: len(old)]) != old:
                raise _refused("stages.record_append_only")
            changed["stages"] = deepcopy(self._original.get("stages") or []) + [
                transition_to_record(event) for event in car.history[len(old) :]
            ]
        return changed

    def dump(self, car):
        result = deepcopy(self._original)
        result.update(self.changes(car))
        return result


def from_record(record, ref=None, default_stage=None):
    return CarRecord(record, ref, default_stage).load()


def record_transition(record, stage, by, *, at, why=None, default=None, forced=False, gates=None):
    adapter = CarRecord(record, default_stage=default)
    car = adapter.load()
    event = car.record_transition(stage, by, at=at, why=why, forced=forced, gates=gates)
    if event is None:
        return None
    record.update(adapter.changes(car))
    return record["stages"][-1]


def start(record, stage, by, *, at, why=None, forced=False, gates=None):
    adapter = CarRecord(record)
    car = adapter.load()
    car.start(stage, by, at=at, why=why, forced=forced, gates=gates)
    record.update(adapter.changes(car, reset_history=True))
    return record["stages"][-1]


def previous_planning(record, default=None):
    return _previous_planning(
        history_from_record(record.get("stages")), has_brief=bool(record.get("brief")), default=default
    )
