"""Localized application errors; domain errors carry only codes and values."""

from .... import i18n


class StageError(ValueError):
    """Localized failure exposed by car operations to CLI and web callers."""


def as_stage_error(error):
    from .labels import allowed_text, stage_name

    code, current, target = error.code, error.current, error.target
    if code == "no_stage":
        message = i18n.t("stages.no_stage", stage=target)
    elif code == "already":
        message = i18n.t("stages.already", stage=stage_name(target))
    elif code == "off_route":
        message = i18n.t(
            "stages.off_route", cur=stage_name(current), to=stage_name(target), allowed=allowed_text(current)
        )
    elif code == "needs_why_scrap":
        message = i18n.t("stages.needs_why_scrap", cur=stage_name(current), to=stage_name(target))
    elif code == "needs_why_back":
        message = i18n.t("stages.needs_why_back", cur=stage_name(current), to=stage_name(target))
    elif code == "force_needs_why":
        message = i18n.t("stages.force_needs_why")
    else:
        raise ValueError(i18n.t("stages.unknown_error", code=code))
    return StageError(message)
