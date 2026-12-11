"""Existing CLI and JSON representations of a car, separate from its domain model."""

import json

from .... import i18n
from . import labels as stage_labels
from . import lifecycle as stage_lifecycle
from .lifecycle import MOVES


def gate_lines(car):
    from .... import gates

    L = []
    g = car.gate()
    if g:
        L.append(
            i18n.t(
                "stages.gate_next",
                gate=gates.GATE_LABELS[g["name"]],
                text=gates.gate_text(g, i18n.t("stages.gate_passed"), i18n.t("stages.gate_failed")),
            )
        )
        if g.get("handed"):
            L.append(i18n.t("stages.handed", handed=g["handed"]))
    need = gates.project_need(car.recs())
    if need:
        L.append(
            i18n.t("stages.project_required_passed", need=need)
            if gates.project_passed(car.recs())
            else i18n.t("stages.project_required_missing", need=need)
        )
    d = car.docs()
    if d and d["need"]:
        L.append(i18n.t("stages.docs_needed", need=d["need"], word=gates.docs_word(d)))
    v = car.verdict()
    if v is not None and v["listed"]:
        from .... import marks

        L += marks.lines(v)
    sc = car.scan_view()
    if sc is not None:  # the depot's scan of the PR's head, beside the checker's marks
        L.append(sc["line"])
    qs = [q for r in car.recs() for q in r.get("asks") or []]
    if qs:
        L.append(i18n.t("stages.questions"))
        for q in qs:
            L.append(
                i18n.t("stages.question_answered", n=q["n"], q=q["q"], at=q["answered"][:10], answer=q["answer"])
                if q.get("answered")
                else i18n.t("stages.question_open", n=q["n"], q=q["q"])
            )
    return L


def _verdict_json(car):
    v = car.verdict()
    return v if v is not None and v["listed"] else None


def show(car):
    from .... import priority as pri

    r = car.rec()
    L = [f"# {car.label} — {stage_labels.stage_name(car.stage())}", "", car.title(), ""]
    L.append(i18n.t("stages.show_priority", p=pri.cell(r), ref=car.ref))
    if car.car is not None:
        tn = car.train()
        L.append(
            i18n.t(
                "stages.show_track",
                track=car.track["id"],
                title=car.track["title"],
                train="{} «{}»".format(tn["name"], tn["title"]) if tn else i18n.t("stages.none"),
            )
        )
        sp = car.spend()
        if sp["spent_mtok"] is not None or sp["ctx"]:
            L.append(spend_line(sp))
        L += car.tracks.coupling.lines(car.track, car.car)  # a locomotive, or the one it rides
        if ":" in car.ref and car.ref != car.car_ref:
            L.append(i18n.t("stages.show_old_ref", ref=car.ref, now=car.car_ref))
        for m in car.car.get("moved_from") or ():
            L.append(
                i18n.t(
                    "stages.show_moved",
                    src=m.get("from"),
                    to=m.get("to"),
                    at=(m.get("at") or "")[:10],
                    why="; " + m["why"] if m.get("why") else "",
                )
            )
        if car.car.get("from"):
            from ....queues import source_line

            L.append(i18n.t("stages.show_came_from", sources="; ".join(source_line(x) for x in car.sources())))
    if car.left is not None:
        L.append(i18n.t("stages.show_left"))
    if car.car is not None and car.car.get("in"):  # its stage follows its locomotive: no route of its own
        L.append(i18n.t("stages.show_route_rides", lead=car.car["in"]))
    else:
        L.append(i18n.t("stages.show_route", allowed=stage_labels.allowed_text(car.stage())))
    nxt = car.arrive_line()
    if nxt:
        L.append(nxt)
    L += car.gate_lines()
    from ....claims import car_lines

    L += car_lines(car)
    notes = car.notes()
    if notes:
        L += ["", i18n.t("stages.show_notes")] + [f"- {n}" for n in notes]
    L.append("")
    L.append(i18n.t("stages.show_history"))
    L += history_markdown(r) or [
        i18n.t("stages.show_no_history_left") if car.left is not None else i18n.t("stages.show_no_history")
    ]
    if car.obj is not None and car.car is not None and (car.obj.get("stages") or []) != (r.get("stages") or []):
        L.append("")
        L.append(i18n.t("stages.show_obj_history", id=car.obj["id"]))
        L += history_markdown(car.obj) or [i18n.t("stages.show_none_row")]
    return "\n".join(L) + "\n"


def status_ru(car, r):
    s = (r or {}).get("status")
    if r is car.car and r is not None:
        from ....tracks import CAR_LABELS

        return CAR_LABELS.get(s, s)
    return s


def notes(car):
    out = []
    for key, r in (("stages.note_car", car.car), ("stages.note_obj", car.obj)):
        if not r:
            continue
        if r.get("note"):
            out.append(i18n.t(key, note=r["note"]))
        ns = r.get("notes") or ()
        for n in [ns] if isinstance(ns, str) else ns:
            out.append(n if isinstance(n, str) else json.dumps(n, ensure_ascii=False))
    return out


def to_json(car):
    from .... import gates

    r = car.rec()
    o = car.obj or car.left or {}
    entity = car.entity()
    s = entity.stage
    tn = car.train()
    out = {
        "v": 1,
        "ref": car.ref,
        "kind": car.kind,
        "car": car.car_ref,
        "object": o.get("id") if o else None,
        "track": {"id": car.track["id"], "title": car.track["title"]} if car.track else None,
        "train": ({"name": tn["name"], "title": tn["title"], "state": tn["state"]} if tn else None),
        "title": entity.title,
        "stage": s,
        "stage_ru": stage_labels.stage_name(s),
        "moves": list(MOVES.get(s, ())),
        "stages": r.get("stages") or [],
        "object_stages": (car.obj.get("stages") or []) if car.obj is not None and car.car is not None else None,
        "brief": next((x.get("brief") for x in car.recs() if x.get("brief")), None),
        "size": next((x.get("size") for x in car.recs() if x.get("size")), None),
        "branch": next((x.get("branch") for x in car.recs() if x.get("branch")), None),
        "pr": next((x.get("pr") for x in car.recs() if x.get("pr")), None),
        "where": o.get("where") if car.obj is not None else None,
        "status": r.get("status"),
        "status_ru": car.status_ru(r),
        "priority": r.get("priority"),
        "asks": [q for x in car.recs() for q in x.get("asks") or []],
        "project": gates.project_need(car.recs()),
        "project_passed": gates.project_passed(car.recs()),
        "docs": car.docs(),
        "gate": car.gate(),
        "ci": o.get("ci"),
        "dod": o.get("dod") or {},
        "principles": car._verdict_json(),
        "scan": car.scan_view(),
        "left": car.left is not None,
        "from": car.sources(),
        "spend": car.spend(),
        "locomotive": None,
        "rides": None,
        "records": {"car": car.car, "object": car.obj, "left": car.left},
    }
    if car.car is not None:
        out.update(car.tracks.coupling.view(car.track, car.car))
    from ....claims import car_json

    out.update(car_json(car))
    return out


def spend_line(sp):
    """`car show`'s line of the spend and the context: booked on the car; its runs' peak, the newest booked turn's,
    and a live run's now — the texts of CarService.spend.
    """
    cx, tx = sp["ctx"] or {}, sp["ctx_text"] or {}
    bits = [
        i18n.t(key, n=tx[k], by=cx[k + "_by"])
        for k, key in (("now", "stages.ctx_now"), ("last", "stages.ctx_last"), ("max", "stages.ctx_max"))
        if k in tx
    ]
    return i18n.t("stages.show_spend", spent=sp["spent_text"], ctx="; ".join(bits) if bits else "—")


def transition_text(row):
    if not row:
        return None
    return "{}→{}".format(row.get("from") or "", row["stage"])


def off_route_note(ref, row):
    if not row or not row.get("off_route"):
        return None
    return i18n.t(
        "stages.say_off_route",
        ref=ref,
        cur=stage_labels.stage_name(row["from"]),
        to=stage_labels.stage_name(row["stage"]),
        by=row["by"],
        allowed=stage_labels.allowed_text(row["from"]),
    )


def stage_counts_text(c, sep=" · "):
    return sep.join(f"{stage_labels.STAGE_LABELS[s]} {c[s]:d}" for s in stage_lifecycle.STAGES if c.get(s)) or "—"


def history_markdown(rec):
    """A record's history, one line each, oldest first."""
    out = []
    for r in rec.get("stages") or []:
        move = (
            ("{} → {}".format(stage_labels.stage_name(r["from"]), stage_labels.stage_name(r["stage"])))
            if r.get("from")
            else "→ {}".format(stage_labels.stage_name(r["stage"]))
        )
        tail = [x for x in (r.get("why"), r.get("by")) if x]
        flags = [
            x
            for x, on in (
                (i18n.t("stages.flag_return"), r.get("return")),
                (i18n.t("stages.flag_off_route"), r.get("off_route")),
                ("--force", r.get("forced")),
            )
            if on
        ]
        if r.get("gates"):
            from ....gates import gates_text

            flags.append(i18n.t("stages.flag_gates", gates=gates_text(r["gates"])))
        out.append(
            "- {} {}{}{}".format(
                (r.get("at") or "?")[:16].replace("T", " "),
                move,
                (" ({})".format("; ".join(tail))) if tail else "",
                (" [{}]".format(", ".join(flags))) if flags else "",
            )
        )
    return out
