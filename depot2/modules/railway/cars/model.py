"""The Car entity and its transition value object. No I/O or implicit clock."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from . import lifecycle


@dataclass(frozen=True)
class StageTransition:
    stage: str
    previous: str | None
    at: str | None
    by: str | None
    why: str | None = None
    off_route: bool = False
    forced: bool = False
    returned: bool = False
    gates: Any = None


@dataclass
class Car:
    # A full ref is supplied by the owning repository. Anonymous records are
    # supported by the legacy stage helpers before a car is assigned its ref.
    ref: str | None = None
    title: str = ""
    stage: str | None = "bogie"
    dependencies: tuple[str, ...] = ()
    priority: int | None = 5
    history: tuple[StageTransition, ...] = ()
    returns: int = 0

    def validate_move(self, target, why=None, force=False):
        lifecycle.check_move(self.stage, target, why, force)

    def move(self, target, by, *, at, why=None, force=False, gates=None):
        """Apply a manual move. Application services also check slots and gates."""
        self.validate_move(target, why, force)
        return self.record_transition(target, by, at=at, why=why, forced=force, gates=gates)

    def record_transition(self, target, by, *, at, why=None, forced=False, gates=None):
        """Record a command's move, allowing off-route events for compatibility.

        Unlike a manual move, repeating the current stage is a no-op. The
        command owns its gate checks; this method records their result.
        """
        lifecycle.check_stage(target)
        if target == self.stage:
            return None
        event = StageTransition(
            stage=target,
            previous=self.stage,
            at=at,
            by=by,
            why=(why or "").strip() or None,
            off_route=bool(self.stage and target not in lifecycle.MOVES.get(self.stage, ())),
            forced=bool(forced),
            returned=lifecycle.is_return(self.stage, target),
            gates=deepcopy(gates) if gates else None,
        )
        self.stage = target
        self.history = (*self.history, event)
        if event.returned:
            self.returns += 1
        return event

    def start(self, stage, by, *, at, why=None, forced=False, gates=None):
        """Initialize a record's history, keeping an existing return count."""
        lifecycle.check_stage(stage)
        self.stage, self.history = None, ()
        return self.record_transition(stage, by, at=at, why=why, forced=forced, gates=gates)

    def previous_planning(self, has_brief=False, default=None):
        return lifecycle.previous_planning(self.history, has_brief, default)
