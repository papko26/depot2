"""Localized stage labels, input parsing and command hints."""

from .... import i18n
from .errors import StageError
from .lifecycle import MOVES, STAGES

STAGE_LABELS = i18n.Labels("stage", STAGES)
STAGE_MEANS = i18n.Labels("stage_means", STAGES)
# A stage renamed in a catalog is still read by its former name (catalog key in.stage_was.<code>): the Russian
# name of queued meant «on the lines» until the stack's slots became lines, so it changed.
WAS = {"queued": "in.stage_was.queued"}

MOVE_NOTES = {
    ("build", "queued"): "stages.move_note.build_queued",
    ("build", "arrived"): "stages.move_note.build_arrived",
    ("build", "docs"): "stages.move_note.build_docs",
    ("build", "check"): "stages.move_note.to_check",
    ("docs", "check"): "stages.move_note.to_check",
    ("check", "build"): "stages.move_note.check_build",
    ("docs", "queued"): "stages.move_note.docs_queued",
    ("queued", "docs"): "stages.move_note.queued_docs",
    ("acceptance", "rolling"): "stages.move_note.acceptance_rolling",
}


def stage_name(stage):
    return STAGE_LABELS.get(stage, stage or "—")


def allowed_text(stage):
    return ", ".join(stage_name(s) for s in MOVES.get(stage, ())) or i18n.t("stages.nowhere")


def parse_stage(text):
    """A typed stage: its code, or its name in any language (any case, the Russian yo read as ye), or a name it had
    before (WAS).
    """
    typed = i18n.fold(text)
    for s in STAGES:
        if typed == s or any(typed == i18n.fold(f) for f in i18n.forms("stage." + s)):
            return s
    for s, key in WAS.items():
        if i18n.is_word(typed, key):
            return s
    raise StageError(
        i18n.t(
            "stages.no_stage_list",
            text=text,
            stages=", ".join((f"{s} ({STAGE_LABELS[s]})") if STAGE_LABELS[s] != s else s for s in STAGES),
        )
    )


def move_note(cur, stage):
    key = MOVE_NOTES.get((cur, stage))
    return i18n.t(key) if key else None


def arrive_hint(ref):
    """Who sets «arrived» on a rolling car, and the command by hand."""
    return i18n.t("stages.arrive_hint", ref=ref)


def hand_why(e):
    return i18n.t("stages.hand_why", pr=e["pr"], id=e["id"])
