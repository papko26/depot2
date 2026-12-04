"""Idempotent upgrades for existing depot records; schema and history are retained."""

from .... import i18n
from .lifecycle import count_stages
from .transitions import initialize_stage
from .views import stage_counts_text


def migrate(state, cfg, dry_run=False):
    from ....queues import Think, Wishes
    from ....stack import Stack
    from ....tracks import Tracks

    by = "queues migrate"
    L, changed = [], 0
    stk = Stack(state, cfg)
    moved = {}
    for o in stk.objects():
        if o.get("stage"):
            continue
        s, why = stk.stage_default_why(o)
        initialize_stage(o, s, by, i18n.t("stages.migrated_why", why=why))
        moved[o["id"]] = s
    if moved and not dry_run:
        stk._save("migrate_stage", None, objects=moved)
    L.append(i18n.t("stages.migrate_stack", n=len(moved), counts=stage_counts_text(count_stages(moved.values()))))
    changed += len(moved)
    tr = Tracks(state, cfg)
    tr._stack = stk  # the objects' stages as just written (a dry run writes nothing)
    moved = {}
    for t in tr.data["tracks"]:
        for c in t["cars"]:
            if c.get("stage"):
                continue
            s, why = tr.stage_default_why(t, c)
            initialize_stage(c, s, by, i18n.t("stages.migrated_why", why=why))
            moved["{}:{}".format(t["id"], c["n"])] = s
    if moved and not dry_run:
        tr._save("migrate_stage", None, cars=moved)
    L.append(i18n.t("stages.migrate_tracks", n=len(moved), counts=stage_counts_text(count_stages(moved.values()))))
    changed += len(moved)
    from ....claims import migrate as returns_migrate

    lines, n = returns_migrate(state, cfg, stk, tr, dry_run=dry_run)
    L += lines
    changed += n
    for q in (Wishes(state), Think(state)):
        moved, asked = {}, []
        for e in q.entries():
            if not e.get("stage"):
                s, why = q.stage_default_why(e)
                initialize_stage(e, s, by, i18n.t("stages.migrated_why", why=why))
                moved[e["id"]] = s
            if q.NAME == "think" and not e.get("question"):
                e["question"] = question_of(e)
                asked.append(e["id"])
        if (moved or asked) and not dry_run:
            q._save("migrate_stage", None, entries=moved, question=asked or None)
        cell = stage_counts_text(count_stages(moved.values()))
        L.append(
            i18n.t("stages.migrate_think", n=len(moved), counts=cell, asked=len(asked))
            if q.NAME == "think"
            else i18n.t("stages.migrate_wishes", n=len(moved), counts=cell)
        )
        changed += len(moved) + len(asked)
    return L, changed


def question_of(e):
    """A to-think bogie's question: its first question, else its topic."""
    qs = [q for q in e.get("questions") or [] if (q or "").strip()]
    return (qs[0] if qs else e.get("topic") or "").strip()
