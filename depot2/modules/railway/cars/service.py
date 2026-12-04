"""Application operations for a car across the existing track, stack and queue stores.

The legacy stores still own persistence and stage inference. Domain rules live
in model/lifecycle; the CLI and web retain their existing formats through views.
"""

from .... import i18n
from ....store import now_iso
from . import labels as stage_labels
from . import views
from .errors import StageError
from .lifecycle import PLANNING, WORK
from .records import from_record
from .transitions import validate_transition


class CarService:
    """Resolve existing refs and coordinate their records; no state is loaded at import."""

    def __init__(self, state, cfg, ref, stack=None, tracks=None) -> None:
        from ....queues import Think, Wishes
        from ....stack import Stack
        from ....tracks import RE_CAR, Tracks

        self.state, self.cfg, self.ref = state, cfg, ref
        self.stack = stack or Stack(state, cfg)
        self.tracks = tracks or Tracks(state, cfg)
        self.tracks._stack = self.stack
        self.queue: Wishes | Think | None = None
        self.obj = self.left = self.track = self.car = self.entry = None
        if ref.startswith("st-"):
            if not self.stack._known(ref):
                raise StageError(i18n.t("stages.no_object", ref=ref))
            t, c = self.tracks.car_of_stack(ref)
            if c is not None and (c.get("st") == ref or not self.stack._dep_open(ref)):
                self.track, self.car = t, c
            if self.stack._dep_open(ref):
                self.obj = self.stack.get(ref)
            elif self.car is None:
                self.left = self.stack.left_obj(ref)
                if self.left is None:
                    raise StageError(i18n.t("stages.left_no_record", ref=ref))
        elif RE_CAR.match(ref):
            self.track, self.car = self.tracks.car(ref)
            if self.car.get("st") and self.stack._dep_open(self.car["st"]):
                self.obj = self.stack.get(self.car["st"])
        elif ref.startswith("wl-"):
            self.queue = Wishes(state)
            self.entry = self.queue.get(ref)
        elif ref.startswith("th-"):
            self.queue = Think(state)
            self.entry = self.queue.get(ref)
        else:
            raise StageError(i18n.t("stages.bad_ref", ref=ref))

    @property
    def car_ref(self):
        return "{}:{}".format(self.track["id"], self.car["n"]) if self.car is not None else None

    @property
    def label(self):
        if self.car is not None:
            return i18n.t("stages.label_object", car=self.car_ref, obj=self.obj["id"]) if self.obj else self.car_ref
        return self.ref

    def rec(self):
        for r in (self.car, self.obj, self.entry, self.left):
            if r is not None:
                return r
        return None

    def stage(self):
        if self.car is not None:
            return self.tracks.stage_of(self.car)
        if self.obj is not None:
            return self.stack.stage_of(self.obj)
        if self.entry is not None:
            return self.queue.stage_of(self.entry)
        return self.stack.left_stage(self.ref)

    def title(self):
        r = self.rec()
        return r.get("title") or r.get("topic") or ""

    def entity(self):
        """A detached domain model; aliases resolve to the current track-car ref."""
        return from_record(self.rec(), ref=self.car_ref or self.ref, default_stage=self.stage())

    def owned(self, stage):
        """The command that makes this move, when one does (`car stage` refuses it and names it)."""
        if stage == "queued":
            return i18n.t("stages.owned_queued")
        if self.obj is not None:
            oid = self.obj["id"]
            if self.obj["where"] != "queue":
                where = {"slot": i18n.t("stages.where.slot"), "post": i18n.t("stages.where.post")}[self.obj["where"]]
                if stage in PLANNING:
                    return i18n.t("stages.owned_back_to_brief", oid=oid, where=where)
            return {
                "build": i18n.t("stages.owned_obj_build", oid=oid),
                "acceptance": i18n.t("stages.owned_obj_acceptance", oid=oid),
                "rolling": i18n.t("stages.owned_obj_rolling", oid=oid),
                "arrived": i18n.t("stages.owned_obj_arrived", oid=oid),
                "scrapped": i18n.t("stages.owned_obj_scrapped", oid=oid),
            }.get(stage)
        if self.car is not None:
            ref = self.car_ref
            return {
                "build": i18n.t("stages.owned_car_build", ref=ref),
                "acceptance": i18n.t("stages.owned_car_acceptance", ref=ref),
                "rolling": i18n.t("stages.owned_car_rolling", ref=ref),
                "scrapped": i18n.t("stages.owned_car_scrapped", ref=ref),
            }.get(stage)
        if self.entry is not None:
            name = "wishes" if self.ref.startswith("wl-") else "think"
            if stage == "scrapped":
                return i18n.t("stages.owned_entry_scrapped", name=name, ref=self.ref)
            if stage == "arrived" and name == "wishes":
                return i18n.t("stages.owned_wish_arrived", ref=self.ref)
            if stage not in PLANNING:
                if name == "wishes":
                    return i18n.t("stages.owned_wish_take", ref=self.ref)
                return i18n.t("stages.owned_think_take", ref=self.ref)
            return None
        if stage != "arrived":  # an object that left the stack
            return i18n.t("stages.owned_left", ref=self.ref)
        return None

    def in_slot(self):
        return self.obj is not None and self.obj.get("where") == "slot"

    def arrive_line(self):
        if self.obj is not None or self.kind not in ("car", "left") or self.stage() != "rolling":
            return None
        idx = self.stack.mq_index()
        r = self.rec()
        e = (
            (idx["car"].get(self.car_ref) if self.car is not None else None)
            or idx["st"].get(r.get("st") or self.ref)
            or (idx["pr"].get(r.get("pr")) if r.get("pr") else None)
        )
        if e is not None:
            return i18n.t("stages.next_arrive_mq", id=e["id"], pr=e["pr"])
        return i18n.t("stages.next_line", hint=stage_labels.arrive_hint(self.car_ref or self.ref))

    def move(self, stage, why=None, by="car stage", force=False):
        entity = self.entity()
        cur = entity.stage
        validate_transition(entity, stage, why, force)
        if not force:
            if stage == "docs" and not self.in_slot():
                raise StageError(
                    i18n.t(
                        "stages.docs_needs_slot",
                        ref=self.ref,
                        obj=self.ref if self.obj is None else self.obj["id"],
                        cmd=f"depot2 tracks car stack {self.car_ref} --start"
                        if self.car is not None
                        else f"depot2 stack start {self.ref}",
                    )
                )
            cmd = None if (cur, stage) == ("docs", "build") and self.in_slot() else self.owned(stage)
            if cmd:
                raise StageError(
                    i18n.t(
                        "stages.owned_by_command",
                        ref=self.ref,
                        cur=stage_labels.stage_name(cur),
                        to=stage_labels.stage_name(stage),
                        cmd=cmd,
                    )
                )
        rows = []
        if self.car is not None:
            rows.append(self.tracks.car_stage(self.car_ref, stage, by, why, forced=force))
        if self.obj is not None:
            rows.append(self.stack.set_stage(self.obj["id"], stage, by, why, forced=force))
        if self.entry is not None:
            rows.append(self.queue.set_stage(self.ref, stage, by, why, forced=force))
        if self.left is not None:
            rows.append(self.stack.set_stage(self.ref, stage, by, why, forced=force))
        return cur, [row for row in rows if row]

    @property
    def kind(self):
        if self.car is not None:
            return "car"
        if self.obj is not None:
            return "stack"
        if self.entry is not None:
            return "wish" if self.ref.startswith("wl-") else "think"
        return "left"

    def recs(self):
        """The records the gates read: the track's car and its live stack object (one car), or the one record."""
        return [r for r in (self.car, self.obj) if r is not None] or [self.rec()]

    def primary(self):
        """Where a car's own records live (its questions, `needs_project`): the track's car, else the object, else
        the wish or the to-think entry; an object that left the stack has none.
        """
        for r in (self.car, self.obj, self.entry):
            if r is not None:
                return r
        raise StageError(i18n.t("stages.left_no_asks", ref=self.ref))

    def _save_rec(self, event, **fields):
        if self.car is not None:
            self.tracks._save(event, self.track["id"], car=self.car["n"], **fields)
        elif self.obj is not None:
            self.stack._save(event, self.obj["id"], **fields)
        else:
            self.queue._save(event, self.ref, **fields)

    def ask(self, text, by="car ask"):
        """An open question: the DoR waits for its answer."""
        if not (text or "").strip():
            raise StageError(i18n.t("stages.empty_question"))
        r = self.primary()
        qs = list(r.get("asks") or [])
        q = {
            "n": max([x["n"] for x in qs] or [0]) + 1,
            "q": " ".join(text.split()),
            "at": now_iso(),
            "by": by,
            "answer": None,
            "answered": None,
        }
        r["asks"] = [*qs, q]
        self._save_rec("ask", question=q["n"], text=q["q"], by=by)
        return q

    def answer(self, n, text, by="car answer"):
        if not (text or "").strip():
            raise StageError(i18n.t("stages.empty_answer"))
        r = self.primary()
        for q in r.get("asks") or []:
            if q["n"] == int(n):
                if q.get("answered"):
                    raise StageError(
                        i18n.t("stages.question_closed", n=q["n"], at=q["answered"][:10], answer=q["answer"])
                    )
                q.update(answer=" ".join(text.split()), answered=now_iso(), answered_by=by)
                self._save_rec("answer", question=q["n"], text=q["answer"], by=by)
                return q
        raise StageError(
            i18n.t(
                "stages.no_question",
                ref=self.ref,
                n=n,
                qs=", ".join(str(q["n"]) for q in r.get("asks") or []) or i18n.t("stages.none"),
            )
        )

    def needs_project(self, why=None, off=False, by="car needs-project"):
        r = self.primary()
        if off:
            if not r.get("needs_project"):
                raise StageError(i18n.t("stages.no_project_mark", ref=self.ref))
            r.pop("needs_project")
            self._save_rec("needs_project", off=True, by=by)
            return None
        if not (why or "").strip():
            raise StageError(i18n.t("stages.project_why"))
        r["needs_project"] = {"why": " ".join(why.split()), "at": now_iso(), "by": by}
        self._save_rec("needs_project", why=r["needs_project"]["why"], by=by)
        return r["needs_project"]

    def gate(self):
        """The next gate, as it stands: the DoR for a planning stage, the DoD for the build (by what the agent
        handed in to its stack object); None where no gate is next (a wish, a to-think entry, past the build).
        """
        from .... import gates

        s = self.stage()
        if self.entry is not None or self.left is not None:
            return None
        if s in ("sketch", "project"):
            return {
                "name": "DoR",
                "to": "build",
                "items": list(gates.dor_items(self.cfg)),
                "unmet": gates.dor_unmet(self.stack, self.tracks, obj=self.obj, car=self.car, track=self.track),
                "notes": gates.dor_notes(self.stack, obj=self.obj, car=self.car),
            }
        if s in WORK and self.obj is not None:
            v, d = self.verdict(), self.docs()
            return {
                "name": "DoD",
                "to": "acceptance",
                "items": list(gates.dod_items(self.cfg)),
                "unmet": gates.dod_unmet(self.cfg, self.obj, principles=v, docs=d),
                "handed": gates.dod_cells(self.cfg, self.obj, principles=v, docs=d),
            }
        return None

    def docs(self):
        from .... import gates

        if self.entry is not None or self.left is not None:
            return None
        return gates.docs_state(self.recs(), self.stage(), ref=self.car_ref or self.ref)

    def verdict(self):
        """The verdict on its marks by the principles (marks.py): a track's car's, else its live stack object's; None
        for a wish, a to-think entry or an object that left the stack.
        """
        from .... import marks

        rec = self.car if self.car is not None else self.obj
        if rec is None:
            return None
        if not hasattr(self, "_plist"):
            self._plist = marks.plist(self.state, self.cfg)
        return marks.of(rec, self._plist)

    def gate_lines(self):
        return views.gate_lines(self)

    def _verdict_json(self):
        return views._verdict_json(self)

    def train(self):
        """The live train the car rides (trains.py), or None."""
        return self.tracks.train_of(self.car_ref) if self.car is not None else None

    def show(self):
        return views.show(self)

    def status_ru(self, r):
        return views.status_ru(self, r)

    def notes(self):
        return views.notes(self)

    def sources(self):
        from ....queues import source

        return [source(self.state, self.cfg, r) for r in (self.car or {}).get("from") or ()]

    def to_json(self):
        return views.to_json(self)
