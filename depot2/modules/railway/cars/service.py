"""Application operations for a car across the existing track and stack stores.

The legacy stores still own persistence and stage inference. Domain rules live
in model/lifecycle; the CLI and web retain their existing formats through views.
"""

from .... import i18n
from ....store import now_iso
from . import labels as stage_labels
from . import views
from .errors import StageError
from .lifecycle import ON_SLOT, PLANNING
from .records import from_record
from .transitions import validate_transition


class CarService:
    """Resolve existing refs and coordinate their records; no state is loaded at import."""

    def __init__(self, state, cfg, ref, stack=None, tracks=None) -> None:
        from ....stack import Stack
        from ....tracks import RE_CAR, Tracks

        self.state, self.cfg, self.ref = state, cfg, ref
        self.stack = stack or Stack(state, cfg)
        self.tracks = tracks or Tracks(state, cfg)
        self.tracks._stack = self.stack
        self.obj = self.left = self.track = self.car = None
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
        for r in (self.car, self.obj, self.left):
            if r is not None:
                return r
        return None

    def stage(self):
        if self.car is not None:
            return self.tracks.stage_of(self.car)
        if self.obj is not None:
            return self.stack.stage_of(self.obj)
        return self.stack.left_stage(self.ref)

    def title(self):
        return self.rec().get("title") or ""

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
            if self.car is not None and self.car.get("in"):  # it follows its locomotive (tracks.py `follow`)
                raise StageError(i18n.t("stages.rides", ref=self.car_ref, lead=self.car["in"]))
            if stage in ("docs", "check") and not self.in_slot():
                raise StageError(
                    i18n.t(
                        "stages.docs_needs_slot" if stage == "docs" else "stages.check_needs_slot",
                        ref=self.ref,
                        obj=self.ref if self.obj is None else self.obj["id"],
                        cmd=i18n.command(f"tracks car stack {self.car_ref} --start")
                        if self.car is not None
                        else i18n.command(f"stack start {self.ref}"),
                    )
                )
            if stage == "check" and not any(r.get("pr") for r in self.recs()):
                raise StageError(
                    i18n.t(
                        "stages.check_needs_pr", ref=self.ref, cmd=i18n.command(f"stack set {self.obj['id']} --pr N")
                    )
                )
            on_slot = cur in ("docs", "check") and stage in ("build", "docs") and self.in_slot()
            cmd = None if on_slot else self.owned(stage)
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
        if self.left is not None:
            rows.append(self.stack.set_stage(self.ref, stage, by, why, forced=force))
        return cur, [row for row in rows if row]

    @property
    def kind(self):
        if self.car is not None:
            return "car"
        if self.obj is not None:
            return "stack"
        return "left"

    def recs(self):
        """The records the gates read: the track's car and its live stack object (one car), or the one record."""
        return [r for r in (self.car, self.obj) if r is not None] or [self.rec()]

    def primary(self):
        """Where a car's own records live (its questions, `needs_project`): the track's car, else the object; an
        object that left the stack has none.
        """
        for r in (self.car, self.obj):
            if r is not None:
                return r
        raise StageError(i18n.t("stages.left_no_asks", ref=self.ref))

    def _save_rec(self, event, **fields):
        if self.car is not None:
            self.tracks._save(event, self.track["id"], car=self.car["n"], **fields)
        else:
            self.stack._save(event, self.obj["id"], **fields)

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
        handed in to its stack object); None where no gate is next (an object that left the stack, past the build).
        """
        from .... import gates

        s = self.stage()
        if self.left is not None:
            return None
        if s in ("sketch", "project"):
            return {
                "name": "DoR",
                "to": "build",
                "items": list(gates.dor_items(self.cfg)),
                "unmet": gates.dor_unmet(self.stack, self.tracks, obj=self.obj, car=self.car, track=self.track),
                "notes": gates.dor_notes(self.stack, obj=self.obj, car=self.car),
            }
        if s in ON_SLOT and self.obj is not None:
            from .... import headscan

            v, d, sc = self.verdict(), self.docs(), self.scan()
            sv = headscan.verdict(sc, self.car_ref or self.ref) if sc and sc["rule"] else None
            return {
                "name": "DoD",
                "to": "acceptance",
                "items": list(gates.dod_items(self.cfg)),
                "unmet": gates.dod_unmet(self.cfg, self.obj, principles=v, docs=d, scan=sv),
                "handed": gates.dod_cells(self.cfg, self.obj, principles=v, docs=d, scan=sv),
            }
        return None

    def docs(self):
        from .... import gates

        if self.left is not None:
            return None
        return gates.docs_state(self.stack.state, self.recs(), self.stage(), ref=self.car_ref or self.ref)

    def verdict(self):
        """The verdict on its marks by the principles (marks.py): a track's car's, else its live stack object's; None
        for an object that left the stack.
        """
        from .... import marks

        rec = self.car if self.car is not None else self.obj
        if rec is None:
            return None
        if not hasattr(self, "_plist"):
            self._plist = marks.plist(self.state, self.cfg)
        return marks.of_car(self.cfg, rec, self._plist, self.recs(), self.stage())

    def scan(self):
        """The depot's own scan of the car's PR head (headscan.py) as the views read it, no GitHub: its side, None for
        an object that left the stack.
        """
        from .... import headscan

        rec = self.car if self.car is not None else self.obj
        if rec is None:
            return None
        return headscan.of_car(self.cfg, rec, self.recs(), self.stage())

    def scan_view(self):
        from .... import headscan

        sd = self.scan()
        return headscan.view(sd, self.car_ref or self.ref, self.cfg) if sd is not None else None

    def gate_lines(self):
        return views.gate_lines(self)

    def _verdict_json(self):
        return views._verdict_json(self)

    def train(self):
        """The live train the car rides (trains.py), or None."""
        return self.tracks.train_of(self.car_ref) if self.car is not None else None

    def show(self):
        return views.show(self)

    def spend(self):
        """What is booked on the car (`spent_mtok`) and its context (`ctx`): the peak and the newest booked turn of its
        runs (agents.car_ctx), and `now`/`now_by`: a live run's context now, read from its transcript; their texts
        beside them (`spent_text`, `ctx_text`: now, last, max), as every view writes them. None: no car.
        """
        if self.car is None:
            return None
        from .... import effort
        from ....agents import Agents, ctx_text, work_first

        cx = dict(self.car.get("ctx") or {})
        if self.state.path_exists(self.state.path("agents.json")):
            ags = Agents(self.state, self.cfg, tracks=self.tracks)
            for a in work_first(ags.holding(self.car_ref)):  # the run with the car in its hands now
                rd = ags.reading(a)
                if rd is not None and rd.get("ctx") is not None:
                    cx.update(now=rd["ctx"], now_by=a["id"])
                    break
        texts = {k: ctx_text(cx[k]) for k in ("now", "last", "max") if cx.get(k) is not None}
        return {
            "spent_mtok": self.car.get("spent_mtok"),
            "spent_text": effort.fmt(self.car.get("spent_mtok"), self.cfg),
            "ctx": cx or None,
            "ctx_text": texts or None,
        }

    def status_ru(self, r):
        return views.status_ru(self, r)

    def notes(self):
        return views.notes(self)

    def sources(self):
        from ....queues import source

        return [source(self.state, self.cfg, r) for r in (self.car or {}).get("from") or ()]

    def to_json(self):
        return views.to_json(self)
