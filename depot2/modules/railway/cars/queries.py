"""Read models that resolve cars across the current stores and merge queue."""

from .... import i18n
from . import lifecycle as stage_lifecycle
from .errors import StageError
from .service import CarService


def merge_index(state):
    """The merge queue's open entries by their object, car and PR."""
    from ....merge import MergeQueue

    idx = {"st": {}, "car": {}, "pr": {}}
    for e in MergeQueue(state).entries(open_only=True):
        if e.get("st"):
            idx["st"][e["st"]] = e
        if e.get("car"):
            idx["car"][e["car"]] = e
        idx["pr"][e["pr"]] = e
    return idx


def entry_stage(e):
    if e["status"] == "dropped":
        return None
    if e["status"] == "merged":
        return "rolling" if (e.get("handoff") and not e["handoff"].get("arrived")) else "arrived"
    return "rolling" if e.get("merged") else "queued"


def entry_default(e):
    """(stage, why) of a car in an open merge queue entry."""
    s = entry_stage(e)
    if s == "queued":
        return s, i18n.t("stages.in_merge_queue", id=e["id"])
    return s, i18n.t("stages.merged_rolling", sha=((e.get("merged") or {}).get("sha") or "?")[:7], id=e["id"])


def rides(state):
    """The merge queue's rides that ended, oldest first: [(its merge's time, entry)] — its `merged` entries but the
    handoffs (a handoff's deploy rode with another ride). What merged into main before a ride's merge is in it.
    """
    from ....merge import MergeQueue, epoch

    out = [
        (e["merged"]["ts"], e)
        for e in MergeQueue(state).entries()
        if e["status"] == "merged" and not e.get("handoff") and (e.get("merged") or {}).get("ts")
    ]
    return sorted(out, key=lambda x: epoch(x[0]) or 0)


def rolled_in(rec):
    for r in reversed(rec.get("stages") or []):
        if r.get("stage") == "rolling":
            return r.get("at")
    return None


def rolled_before(state, cfg, cutoff):
    from ....board import Board
    from ....merge import epoch

    cut = epoch(cutoff)
    if cut is None:
        return []
    b = Board(state, cfg)
    out = []
    for it in b.items(with_gates=False):
        if it["stage"] != "rolling" or it["kind"] not in ("car", "left") or it["object"] or it["merge"]:
            continue
        car = CarService(state, cfg, it["ref"], stack=b.stk, tracks=b.tr)
        at = rolled_in(car.rec())
        if epoch(at) is not None and epoch(at) < cut:
            out.append((car, at))
    return sorted(out, key=lambda x: epoch(x[1]))


def stage_of_ref(state, cfg, ref, ctx=None):
    """The live stage of what a wish was taken to (st-, tr-NNNN:N); None for a track or a team item. ctx: a
    dict that keeps the stack and the tracks read once for a table's rows.
    """
    from ....stack import Stack
    from ....tracks import Tracks

    if not (ref.startswith("st-") or ":" in ref):
        return None
    if ctx is not None and "stack" not in ctx:
        ctx["stack"] = Stack(state, cfg)
        ctx["tracks"] = Tracks(state, cfg)
    try:
        return CarService(state, cfg, ref, **(ctx or {})).stage()
    except (StageError, ValueError):
        return None


def summary(state, cfg):
    """{stage: n} over the live cars: the stack's objects, the tracks' cars (a car with a
    live object counts once), the open wishes and to-think entries; the terminal stages left out.
    """
    from ....queues import Think, Wishes
    from ....stack import Stack
    from ....tracks import Tracks

    stk = Stack(state, cfg)
    tr = Tracks(state, cfg)
    tr._stack = stk
    live = {o["id"] for o in stk.objects()}
    out = [stk.stage_of(o) for o in stk.objects()]
    for t in tr.tracks():
        for c in t["cars"]:
            if c.get("st") in live:
                continue
            out.append(tr.stage_of(c))
    for q in (Wishes(state), Think(state)):
        out += [q.stage_of(e) for e in q.entries(open_only=True)]
    return stage_lifecycle.count_stages(s for s in out if s not in stage_lifecycle.TERMINAL)
