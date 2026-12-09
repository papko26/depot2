"""Car domain API. Importing it does not load storage or presentation code."""

from .lifecycle import TransitionError
from .model import Car, StageTransition

__all__ = ["Car", "StageTransition", "TransitionError"]
