"""Application operations: supply timestamps and translate domain failures."""

from ....store import now_iso
from . import records
from .errors import as_stage_error
from .lifecycle import TransitionError


def validate_transition(car, target, why=None, force=False):
    try:
        car.validate_move(target, why, force)
    except TransitionError as error:
        raise as_stage_error(error) from error


def record_stage(record, stage, by, why=None, default=None, at=None, forced=False, gates=None):
    try:
        return records.record_transition(record, stage, by, at=at or now_iso(), why=why, default=default,
                                         forced=forced, gates=gates)
    except TransitionError as error:
        raise as_stage_error(error) from error


def initialize_stage(record, stage, by, why=None, forced=False, gates=None):
    try:
        return records.start(record, stage, by, at=now_iso(), why=why, forced=forced, gates=gates)
    except TransitionError as error:
        raise as_stage_error(error) from error
