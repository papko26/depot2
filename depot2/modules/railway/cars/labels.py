"""Localized stage labels, input parsing and command hints."""

from .... import i18n
from .errors import StageError
from .lifecycle import MOVES, STAGES

STAGE_RU = i18n.Labels("stage", STAGES)
STAGE_MEANS = i18n.Labels("stage_means", STAGES)

MOVE_NOTES = {
    ("build", "queued"): "stages.move_note.build_queued",
    ("build", "arrived"): "stages.move_note.build_arrived",
    ("build", "docs"): "stages.move_note.build_docs",
    ("docs", "queued"): "stages.move_note.docs_queued",
    ("queued", "docs"): "stages.move_note.queued_docs",
    ("acceptance", "rolling"): "stages.move_note.acceptance_rolling",
}


def stage_name(stage):
    return STAGE_RU.get(stage, stage or "—")


def allowed_text(stage):
    return ", ".join(stage_name(s) for s in MOVES.get(stage, ())) or i18n.t("stages.nowhere")


def parse_stage(text):
    """A typed stage: its code, or its name in any language (any case, the Russian yo read as ye)."""
    typed = i18n.fold(text)
    for s in STAGES:
        if typed == s or any(typed == i18n.fold(f) for f in i18n.forms("stage." + s)):
            return s
    raise StageError(
        i18n.t(
            "stages.no_stage_list",
            text=text,
            stages=", ".join((f"{s} ({STAGE_RU[s]})") if STAGE_RU[s] != s else s for s in STAGES),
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
