"""Car lifecycle rules, independent of storage, clocks and message catalogs."""

STAGES = (
    "bogie",
    "sketch",
    "project",
    "build",
    "docs",
    "check",
    "acceptance",
    "queued",
    "rolling",
    "arrived",
    "scrapped",
)
PLANNING = ("bogie", "sketch", "project")
TERMINAL = ("arrived", "scrapped")
WORK = ("build", "docs")
# The stages on a build's slot: the work, then the check of its principles by a fresh agent (checks.py).
ON_SLOT = (*WORK, "check")
# Past the build: the car was handed in (checks.py: the day of the first such move dates it for the check's rule).
HANDED = ("acceptance", "queued", "rolling", "arrived")
ORDER = {stage: index for index, stage in enumerate(STAGES)}
MOVES = {
    "bogie": ("sketch", "scrapped"),
    "sketch": ("project", "build", "bogie", "scrapped"),
    "project": ("build", "sketch", "scrapped"),
    "build": ("acceptance", "docs", "check", "queued", "arrived", "project", "sketch", "scrapped"),
    "docs": ("acceptance", "check", "queued", "build", "scrapped"),
    "check": ("acceptance", "build", "scrapped"),
    "acceptance": ("queued", "rolling", "build", "scrapped"),
    "queued": ("rolling", "acceptance", "build", "docs", "scrapped"),
    "rolling": ("arrived",),
    "arrived": (),
    "scrapped": ("bogie", "sketch"),
}
RETURN_FROM = ("acceptance", "queued")


class TransitionError(ValueError):
    """A stable error code and stage values; callers choose the message language."""

    def __init__(self, code, current=None, target=None) -> None:
        self.code, self.current, self.target = code, current, target
        super().__init__(code)


def check_stage(stage):
    if stage not in STAGES:
        raise TransitionError("no_stage", target=stage)


def is_back(current, target):
    return current == "scrapped" or (target != "scrapped" and ORDER[target] < ORDER[current])


def needs_why(current, target):
    return target == "scrapped" or (current is not None and is_back(current, target))


def is_return(current, target):
    return target in WORK and current in RETURN_FROM


def check_move(current, target, why=None, force=False):
    """Validate a manual move; a forced correction still needs a reason."""
    if force:
        if not (why or "").strip():
            raise TransitionError("force_needs_why", current, target)
        if target == current:
            raise TransitionError("already", current, target)
        check_stage(target)
        return
    if target == current:
        raise TransitionError("already", current, target)
    if target not in MOVES.get(current, ()):
        raise TransitionError("off_route", current, target)
    if needs_why(current, target) and not (why or "").strip():
        raise TransitionError("needs_why_scrap" if target == "scrapped" else "needs_why_back", current, target)


def previous_planning(history, has_brief=False, default=None):
    for event in reversed(history):
        if event.stage in PLANNING:
            return event.stage
        if event.previous in PLANNING:
            return event.previous
    return default or ("sketch" if has_brief else "bogie")


def count_stages(stages_):
    out = {}
    for s in stages_:
        out[s] = out.get(s, 0) + 1
    return out
