"""The locomotive: a car that pulls other cars — one branch, one slot, one PR and one merge for all of them.

`tracks car carry LOCO REF… [--at N]` couples cars to a locomotive (the pulled car's `in`: the locomotive; the
locomotive's `carries`: their refs, in order); `tracks car uncarry LOCO REF --why` uncouples one. A car rides one
locomotive or goes alone. Everything the depot does for one car it does for the locomotive as before, and the cars it
pulls follow it (`Tracks.follow`): from the build on its status (running, a PR, merged) and its stage; in a planning
stage, and when it is sent back, each car its own planning stage and open status; a scrapped locomotive leaves them
on their tracks, uncoupled. A train counts its slots by the stack's objects: a locomotive takes one, its cars none.

The depot answers each coupling «pulls» or «won't pull: why»:
  fit       one area (a car's `area`, else its track's id), a size of `locomotive.sizes`, none of `locomotive.solo`
  DoR       the pulled car's own section in the locomotive's brief (a heading that names its ref), no open question,
            its `after` met or a car earlier in the same coupling — the items of `gates.dor` that a pulled car has
  capacity  `locomotive.capacity` by the locomotive's model, and the context ceiling (`agents.ctx_max`) of the live
            run that pulls it
Soft gates: `--force --why` passes them, recorded on the car. The locomotive keeps the model and the effort it is
best run with (`model`, `effort`: `locomotive.model` and `locomotive.effort` when it first pulls a car; another one
with `tracks car set --model|--effort --why`); `agents start` prints them and its history keeps them, and gives the run
the pulled cars as its queue, in order.
"""

import re

from . import briefs, gates, i18n, textsrc
from .agentsbase import work_first
from .i18n import t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .modules.railway.cars import views as car_views
from .storage.texts import settings
from .store import now_iso

# What `car show`, `train` and the JSON say of a pulled car: handed in, in the run's hands now, waiting.
MARKS = {"done": "✓", "hands": "▶", "waits": "○"}


class LocomotiveError(ValueError):
    pass


def cfg_of(cfg):
    return cfg.get("locomotive") or {}


def defaults(cfg):
    """(model, effort) a locomotive is best run with by default (`locomotive.model`, `locomotive.effort`), or None."""
    lo = cfg_of(cfg)
    return lo.get("model") or None, lo.get("effort") or None


def model_of(c, cfg):
    """(model, effort) of a car: its own, else the config's default; each may be None (none named)."""
    m, e = defaults(cfg)
    return c.get("model") or m, c.get("effort") or e


def run_model(c, role, cfg):
    """(model, effort, where the model comes from) a run in `role` on car c is started with (`agents start`): a
    locomotive as model_of gives it — its own, else locomotive.model ("car" or "locomotive"); any other car its own
    ("car"), else its role's (`models`, "role"), else the config's `model` ("config"). The effort: the car's own, a
    locomotive's default, else the config's `effort`. Each may be None (none named; the source too).
    """
    lm, le = defaults(cfg)
    if role == "check":  # a fresh agent checks the car: its role's model, never the one the car was built with
        m = (cfg.get("models") or {}).get("check")
        return m or cfg.get("model"), cfg.get("effort"), "role" if m else "config" if cfg.get("model") else None
    effort = c.get("effort") or (le if c.get("carries") else None) or cfg.get("effort")
    if c.get("carries") and (c.get("model") or lm):
        own = c.get("model") and c["model"] != lm
        return c.get("model") or lm, effort, "car" if own else "locomotive"
    if c.get("model"):
        return c["model"], effort, "car"
    m = (cfg.get("models") or {}).get(role)
    if m:
        return m, effort, "role"
    return cfg.get("model"), effort, "config" if cfg.get("model") else None


def branch_of(tr, c):
    """(branch, PR) of a car: its own, else its live stack object's. One rule for the coupling (a pulled car rides its
    locomotive's branch) and for the run's gate «one branch per agent» (agents.branch_unmet).
    """
    b, pr = c.get("branch"), c.get("pr")
    if c.get("st") and tr.stack._dep_open(c["st"]):
        o = tr.stack.get(c["st"])
        b, pr = b or o.get("branch"), pr or o.get("pr")
    return b, pr


def capacity(cfg, model):
    """How many cars a locomotive run with `model` pulls (`locomotive.capacity`: its model's, else "*"), or None: no
    limit. A model's name is matched without regard to case.
    """
    cap = cfg_of(cfg).get("capacity")
    if not cap:
        return None
    by = {str(k).lower(): v for k, v in cap.items()}
    if model and str(model).lower() in by:
        return int(by[str(model).lower()])
    return int(by["*"]) if "*" in by else None


def area_of(t, c):
    """A car's area: its own `area`, else its track's id (one rule: the orchestrator names an area across tracks with
    `--area`, a track's id too).
    """
    return c.get("area") or t["id"]


def ref_of(t, c):
    return "%s:%s" % (t["id"], c["n"])  # noqa: UP031


def solo_of(tracks, t, c, cfg):
    """What of `locomotive.solo` names the car — its ref, its track, its live train — or None."""
    ref = ref_of(t, c)
    names = [str(x).strip() for x in cfg_of(cfg).get("solo") or ()]
    tn = tracks.train_of(ref)
    for x in names:
        if x in (ref, t["id"]) or (tn is not None and x == tn["name"]):
            return x
    return None


def section_named(state, path, refs):
    """Whether the brief at `path` (its text in the database) has a heading (or a bold label at a line's start) that
    names one of `refs` as a whole ref (tr-0001:3, not tr-0001:31).
    """
    text = briefs.read(state, path) if path else None
    if not text:
        return False
    rx = re.compile(r"(?<![\w:-])(?:%s)(?![\w-])" % "|".join(re.escape(r) for r in refs if r))  # noqa: UP031
    return any(gates.RE_SECTION.match(ln) and rx.search(ln) for ln in text.splitlines())


def status_word(c):
    from .tracks import CAR_LABELS

    return CAR_LABELS[c["status"]]


def is_terminal(tracks, c):
    return c["status"] in ("merged", "dropped") or tracks.stage_of(c) in stage_lifecycle.TERMINAL


class Coupling:
    """The couplings of one command: reads and writes through the depot's Tracks (tracks.py), which keeps the pulled
    cars following their locomotive.
    """

    def __init__(self, tracks) -> None:
        self.tracks = tracks
        self.cfg = tracks.cfg
        self.state = tracks.state
        self._agents = None

    @property
    def agents(self):
        """The runs (agents.py), read once, sharing the Tracks; None when the depot has none."""
        if self._agents is None and self.state.path_exists(self.state.path("agents.json")):
            from .agents import Agents

            self._agents = Agents(self.state, self.cfg, tracks=self.tracks)
        return self._agents

    def lead_run(self, lref):
        """The live run whose locomotive this car is (the newest, its checker after it: work_first; a record whose run
        went on elsewhere left out), or None.
        """
        ags = self.agents
        if ags is None:
            return None
        for a in work_first(ags.data["agents"]):
            if a["car"] == lref and a.get("state") == "live" and not a.get("run_to"):
                return a
        return None

    # --- the answer: «pulls» or «won't pull: why» -------------------------------------------------------------------

    def hard(self, lt, lc, xt, x):
        """What no --force passes: the coupling itself makes no sense. None, or the reason."""
        tr = self.tracks
        lref, xref = ref_of(lt, lc), ref_of(xt, x)
        if lc.get("in"):
            return t("loco.lead_rides", lead=lref, other=lc["in"])
        if is_terminal(tr, lc):
            return t("loco.lead_done", lead=lref, status=status_word(lc))
        if x is lc:
            return t("loco.self", lead=lref)
        if x.get("in") == lref:
            return t("loco.already", ref=xref, lead=lref)
        if x.get("in"):
            return t("loco.other_lead", ref=xref, other=x["in"], lead=lref)
        if x.get("carries"):
            return t("loco.is_lead", ref=xref, n=len(x["carries"]))
        if is_terminal(tr, x):
            return t("loco.car_done", ref=xref, status=status_word(x))
        if x.get("st") and (tr.stack._dep_open(x["st"]) or tr.parked(x)):
            return t("loco.own_object", ref=xref, st=x["st"])
        if x["status"] in ("running", "pr"):
            return t("loco.own_run", ref=xref, status=status_word(x))
        return None

    def unmet(self, lt, lc, xt, x, before, pulled):
        """What the coupling misses, {"fit"|"DoR"|"capacity"|"context": [text]}. before: the refs ahead of it in the
        coupling (its `after` may name them); pulled: how many cars the locomotive pulls with this one.
        """
        tr, cfg = self.tracks, self.cfg
        lref, xref = ref_of(lt, lc), ref_of(xt, x)
        out = {"fit": [], "DoR": [], "capacity": [], "context": [], "branch": []}
        la, xa = area_of(lt, lc), area_of(xt, x)
        if la != xa:
            out["fit"].append(t("loco.other_area", ref=xref, area=xa, lead=lref, lead_area=la))
        sizes = list(cfg_of(cfg).get("sizes") or ())
        if sizes and x.get("size") not in sizes:
            out["fit"].append(t("loco.size", ref=xref, size=x.get("size") or t("loco.no_size"), sizes="/".join(sizes)))
        for car_t, car, who in ((xt, x, xref), (lt, lc, lref)):
            solo = solo_of(tr, car_t, car, cfg)
            if solo:
                out["fit"].append(t("loco.solo", ref=who, solo=solo))
        out["DoR"] = self.dor_unmet(lt, lc, xt, x, before)
        model, _ = model_of(lc, cfg)
        cap = capacity(cfg, model)
        if cap is not None and pulled > cap:
            out["capacity"].append(t("loco.capacity", lead=lref, has=pulled - 1, cap=cap, model=model or "—"))
        run = self.lead_run(lref)
        if run is not None and self.agents is not None:
            out["context"] = self.agents.ctx_unmet(run)
        (_, lpr), (_, pr) = branch_of(tr, lc), branch_of(tr, x)
        if pr and pr != lpr:  # its branch it takes from the locomotive (carry); a PR of its own it would leave behind
            out["branch"].append(t("loco.own_pr", ref=xref, pr=pr, lead=lref))
        return out

    def lead_branch(self, lref, lc):
        """The branch a locomotive's cars ride: its own, else its live stack object's, else the name rule
        (artifacts.base_name: tr-0001-0 for tr-0001:0). → (branch, its PR or None, True when the rule named it).
        """
        b, pr = branch_of(self.tracks, lc)
        if b:
            return b, pr, False
        from .artifacts import base_name

        return base_name(lref), pr, True

    # --- one branch: a locomotive and its cars ride `lead_branch` -----------------------------------------------------

    def ride(self, lref, lc, cars, pr=False):
        """The cars `[(track, car)]` ride the locomotive's branch (lead_branch), in memory: each with a branch of its
        own other than it takes it (pr: a PR of its own too — the locomotive's PR); a locomotive with no branch gets the
        name rule's, on it and on its live stack object, when a car needs one. One code for `tracks car carry`,
        `agents carry` and a locomotive's new branch (`rebranch`). → (branch, PR, {ref: {"branch"|"pr": what it had}},
        the branch named or None).
        """
        tr = self.tracks
        lb, lpr, ruled = self.lead_branch(lref, lc)
        was = {
            ref_of(xt, x): {
                k: v
                for k, v, lead_v in (("branch", x.get("branch"), lb), ("pr", x.get("pr"), lpr))
                if v and v != lead_v and (pr or k == "branch")
            }
            for xt, x in cars
        }
        named = None
        if ruled and any("branch" in w for w in was.values()):
            lc["branch"] = named = lb
            if lc.get("st") and tr.stack._dep_open(lc["st"]):
                tr.stack.set(lc["st"], branch=lb)
        for xt, x in cars:
            w = was[ref_of(xt, x)]
            if "branch" in w:
                x["branch"] = lb
            if "pr" in w:
                x["pr"] = lpr
        return lb, lpr, was, named

    @staticmethod
    def ride_lines(lref, lb, was, named):
        """What `ride` did, a line for each change: the branch named, each car's branch taken, each car's PR left."""
        lines = [t("loco.branch_named", lead=lref, branch=lb)] if named else []
        for xref, w in was.items():
            if "branch" in w:
                lines.append(t("loco.branch_taken", ref=xref, branch=lb, lead=lref, was=w["branch"]))
            if "pr" in w:
                lines.append(t("loco.pr_left", ref=xref, pr=w["pr"], lead=lref))
        return lines

    def rebranch(self, lt, lc, by):
        """A locomotive's branch changed (`tracks car set --branch`, `stack set|start --branch` on its object): its
        cars ride the new one, by `ride`, in memory — the cars it pulls, and the cars only in its live run's queue
        (`agents carry`, not coupled: `queued`), which `agents next` gives on the run's one branch. The branch a pulled
        car had goes into its coupling (`branch_was`); its history row and a line for each car go with the Tracks' next
        `_save` (`_pending`, `follow_lines`). A car that arrived (merged, dropped) keeps the branch it arrived in.
        """
        tr = self.tracks
        lref = ref_of(lt, lc)
        cars = [(xt, x) for xt, x in tr.coupled(lc) if not is_terminal(tr, x)]
        run, queued = self.queued(lref, lc)
        if not cars and not queued:
            return
        lb, _, was, named = self.ride(lref, lc, cars + queued)
        if named:
            tr.follow_lines.append(t("loco.branch_named", lead=lref, branch=lb))
        for xt, x in cars + queued:
            xref, pulled = ref_of(xt, x), x.get("in") == lref
            b = was[xref].get("branch")
            if b:
                row = {"car": x["n"], "lead": lref, "branch": lb, "branch_was": b, "by": by}
                if pulled:
                    x.setdefault("coupled", {})["branch_was"] = b
                else:
                    row["agent"] = run["id"]
                tr._pending.append(("car_branch", xt["id"], row))
            if not pulled:
                tr.follow_lines.append(
                    t("loco.branch_queued", ref=xref, id=run["id"], lead=lref, branch=lb, was=b)
                    if b
                    else t("loco.branch_rides", ref=xref, lead=lref, branch=lb)
                )
                continue
            tr.follow_lines.append(
                t("loco.branch_follows", ref=xref, lead=lref, branch=lb, was=b)
                if b
                else t("loco.branch_rides", ref=xref, lead=lref, branch=lb)
            )

    def queued(self, lref, lc):
        """(the locomotive's live run, [(track, car)]): the cars only in that run's queue — not coupled to it, not
        arrived, not riding another locomotive (they keep that one's branch); (None, []) when it has no live run.
        """
        run = self.lead_run(lref)
        if run is None:
            return None, []
        pulled, out = set(lc.get("carries") or ()), []
        for e in run.get("queue") or ():
            try:
                xt, x = self.tracks.car(e["car"])
            except ValueError:
                continue
            xref = ref_of(xt, x)
            if xref in pulled or x.get("in") or is_terminal(self.tracks, x) or any(y is x for _, y in out):
                continue
            out.append((xt, x))
        return run, out

    def branch_gate(self, xt, x, branch, force=False, why=None):
        """`tracks car set --branch` on a pulled car: its branch is its locomotive's (lead_branch); another one is a
        soft refusal with the ready command (`--force --why`, recorded on the car's row). → None, or what --force
        passed.
        """
        lt, lc = self.tracks.lead_of(x)
        if lc is None:
            return None
        lref, xref = ref_of(lt, lc), ref_of(xt, x)
        lb, _, _ = self.lead_branch(lref, lc)
        if branch == lb:
            return None
        text = t("loco.branch_own", ref=xref, branch=branch, lead=lref, lead_branch=lb)
        if not force:
            cmd = i18n.command("tracks car set %s --branch %s" % (xref, branch))  # noqa: UP031
            raise LocomotiveError(text + "\n" + t("loco.branch_force_hint", cmd=cmd))
        if not (why or "").strip():
            raise LocomotiveError(t("gates.force_needs_why", text=text))
        return {"branch": [text]}

    def dor_unmet(self, lt, lc, xt, x, before, after=True):
        """A pulled car's DoR (the items of `gates.dor` it has): its own section in the locomotive's brief, no open
        question, its `after` met or a car ahead of it in the coupling (`before`; after=False: its `after` aside).
        """
        tr, items = self.tracks, gates.dor_items(self.cfg)
        lref, xref = ref_of(lt, lc), ref_of(xt, x)
        out = []
        if "brief" in items:
            named, brief = briefs.of_ref(
                self.tracks.state, lref
            )  # the lead's brief by the one rule: its own, else its object's
            if not named:
                brief = briefs.brief_in([lc])
            if not brief:
                out.append(t("loco.no_brief", lead=lref))
            elif briefs.read(self.tracks.state, brief) is None:
                out.append(textsrc.not_imported(brief, settings(self.cfg)[0]))
            elif not section_named(
                self.tracks.state, brief, [xref] + [m.get("from") for m in x.get("moved_from") or ()]
            ):
                out.append(t("loco.no_section", ref=xref, lead=lref))
        if "questions" in items:
            qs = gates.open_questions([x])
            if qs:
                out.append(
                    t(
                        "loco.questions",
                        ref=xref,
                        n=len(qs),
                        list="; ".join("%d. %s" % (q["n"], q["q"]) for q in qs[:3]) + (" …" if len(qs) > 3 else ""),  # noqa: UP031
                    )
                )
        if "after" in items and after:
            mates = {lref} | set(before)
            waits = []
            for r in x.get("after") or ():
                if tr.names_car(r, xt) in mates:
                    continue
                met, text = tr.ref_state(r, xt)
                if not met:
                    waits.append(text)
            if waits:
                out.append(t("loco.after", ref=xref, waits=", ".join(waits)))
        return out

    def dor(self, xt, x):
        """The DoR of a car its locomotive pulls, where it stands in the coupling (its `after` aside: what holds a
        start is the locomotive's).
        """
        lt, lc = self.tracks.lead_of(x)
        if lc is None:
            return []
        xref, q = ref_of(xt, x), lc.get("carries") or []
        return self.dor_unmet(lt, lc, xt, x, q[: q.index(xref)] if xref in q else q, after=False)

    @staticmethod
    def unmet_text(unmet):
        return "; ".join("%s — %s" % (gates.GATE_LABELS.get(k, k), ", ".join(v)) for k, v in unmet.items() if v)  # noqa: UP031

    # --- carry, uncarry -----------------------------------------------------------------------------------------------

    def carry(self, lead, refs, at=None, by=None, force=False, why=None, dry_run=False):
        """Couple the cars `refs` to the locomotive `lead` (at `at` in its coupling, 1 = first; default: the end), all
        of them or none. Returns the lines to print: «pulls» for each, and what follows. dry_run: the answer only.
        """
        tr = self.tracks
        lt, lc = tr.car(lead)
        lref = ref_of(lt, lc)
        by = (by or "tracks car carry").strip()
        q = list(lc.get("carries") or [])
        if at is not None and not 1 <= int(at) <= len(q) + 1:
            raise LocomotiveError(t("loco.bad_at", n=len(q) + 1))
        pos = len(q) if at is None else int(at) - 1
        cars, seen, missing = [], set(), {}
        for r in refs:
            xt, x = tr.car(r)
            xref = ref_of(xt, x)
            if xref in seen:
                raise LocomotiveError(t("loco.twice", ref=xref))
            seen.add(xref)
            hard = self.hard(lt, lc, xt, x)
            if hard:
                raise LocomotiveError(t("loco.wont_pull", lead=lref, ref=xref, text=hard))
            before = q[:pos] + [ref_of(*c) for c in cars]
            unmet = self.unmet(lt, lc, xt, x, before, len(q) + len(cars) + 1)
            cars.append((xt, x))
            if any(unmet.values()):
                missing[xref] = {k: v for k, v in unmet.items() if v}
        added = [ref_of(*c) for c in cars]

        def answer(i, xref, forced):
            if xref not in missing:
                return t("loco.pulls", lead=lref, ref=xref, n=len(q) + i + 1, cap=self.cap_text(lc))
            text = self.unmet_text(missing[xref])
            return (
                t("loco.pulls_forced", lead=lref, ref=xref, n=len(q) + i + 1, cap=self.cap_text(lc), text=text)
                if forced
                else t("loco.wont_pull", lead=lref, ref=xref, text=text)
            )

        if dry_run or (missing and not force):
            answers = [answer(i, r, False) for i, r in enumerate(added)]
            if dry_run:
                return answers
            raise LocomotiveError(
                "\n".join(
                    [
                        *answers,
                        t("loco.force_hint", cmd=i18n.command(f"tracks car carry {lref} {' '.join(added)}")),
                    ]
                )
            )
        if missing and not (why or "").strip():
            raise LocomotiveError(
                t(
                    "gates.force_needs_why",
                    text="; ".join("%s: %s" % (r, self.unmet_text(u)) for r, u in missing.items()),  # noqa: UP031
                )
            )
        now = now_iso()
        model, effort = defaults(self.cfg)
        if model and not lc.get("model"):
            lc["model"] = model
        if effort and not lc.get("effort"):
            lc["effort"] = effort
        lc["carries"] = q[:pos] + added + q[pos:]
        # one branch and one PR: a pulled car with a branch (or, forced, a PR) of its own takes its locomotive's, so the
        # run's gate «one branch per agent» (agents next) lets it in; what it had stays in its coupling and history
        lb, _, was, named = self.ride(lref, lc, cars, pr=True)
        for (_xt, x), xref in zip(cars, added, strict=False):
            x["in"] = lref
            x["coupled"] = {
                k: v
                for k, v in (
                    ("at", now),
                    ("by", by),
                    ("forced", True if xref in missing else None),
                    ("why", why.strip() if xref in missing else None),
                    ("gates", missing.get(xref)),
                    ("branch_was", was[xref].get("branch")),
                    ("pr_was", was[xref].get("pr")),
                )
                if v
            }
        tr._save(
            "car_carry",
            lt["id"],
            car=lc["n"],
            give=added,
            at=pos + 1,
            by=by,
            model=lc.get("model"),
            effort=lc.get("effort"),
            forced=True if missing else None,
            why=why.strip() if missing else None,
            gates=missing or None,
            branch_named=named,
        )
        for (xt, x), xref in zip(cars, added, strict=False):
            tr._hist(
                "car_carried",
                xt["id"],
                car=x["n"],
                lead=lref,
                at=lc["carries"].index(xref) + 1,
                by=by,
                forced=True if xref in missing else None,
                why=why.strip() if xref in missing else None,
                gates=missing.get(xref),
                branch=lb if was[xref] else None,
                branch_was=was[xref].get("branch"),
                pr_was=was[xref].get("pr"),
            )
        lines = [answer(i, r, True) for i, r in enumerate(added)] + self.ride_lines(lref, lb, was, named)
        lines += tr.pop_follow_lines()
        lines += self.queue_follows(lref, added)
        return lines

    def uncarry(self, lead, ref, why, by=None):
        """A car out of the coupling, with why: back on its track, its own open status and planning stage (a car of a
        live run's queue that it has not started leaves the queue too; its spend stays on it).
        """
        if not (why or "").strip():
            raise LocomotiveError(t("loco.uncarry_why"))
        tr = self.tracks
        lt, lc = tr.car(lead)
        lref = ref_of(lt, lc)
        xt, x = tr.car(ref)
        xref = ref_of(xt, x)
        if x.get("in") != lref:
            raise LocomotiveError(t("loco.not_pulled", ref=xref, lead=lref))
        if is_terminal(tr, x):
            raise LocomotiveError(t("loco.arrived_with", ref=xref, lead=lref, status=status_word(x)))
        by = (by or "tracks car uncarry").strip()
        row = tr.uncouple(lc, xt, x, by, why.strip())
        tr._save("car_uncarry", lt["id"], car=lc["n"], give=xref, why=why.strip(), by=by)
        tr._hist(
            "car_uncarried",
            xt["id"],
            car=x["n"],
            lead=lref,
            why=why.strip(),
            by=by,
            status=x["status"],
            stage=car_views.transition_text(row),
        )
        lines = [
            t(
                "loco.uncarried",
                ref=xref,
                lead=lref,
                status=status_word(x),
                stage=stage_labels.stage_name(tr.stage_of(x)),
                n=len(lc.get("carries") or []),
                cap=self.cap_text(lc),
            )
        ]
        lines += tr.pop_follow_lines()
        ags, run = self.agents, self.lead_run(lref)
        if run is not None and any(e["car"] == xref for e in run.get("queue") or ()):
            run["queue"] = [e for e in run["queue"] if e["car"] != xref]
            ags._save("uncarry", run, give=xref, why=why.strip(), by=by)
            lines.append(t("loco.left_queue", ref=xref, id=run["id"]))
        elif run is not None and xref in [w["car"] for w in run.get("windows") or ()]:
            lines.append(t("loco.started_stays", ref=xref, id=run["id"]))
        return lines

    def queue_follows(self, lref, added):
        """The live run of the locomotive gets the new cars in its queue, in the coupling's order."""
        ags, run = self.agents, self.lead_run(lref)
        if run is None:
            return []
        from .agents import cars_of

        _, lc = self.tracks.car(lref)
        held = set(cars_of(run))
        q = list(run.get("queue") or [])
        order = lc.get("carries") or []
        out = []
        for xref in added:
            if xref in held:
                continue
            busy = ags.agent_unmet(xref, run, moving=True)
            if busy:
                out.append(t("loco.not_queued", ref=xref, id=run["id"], why="; ".join(busy)))
                continue
            for other in ags.data["agents"]:  # a car another live run has only in its queue moves here
                if (
                    other is not run
                    and any(e["car"] == xref for e in other.get("queue") or ())
                    and other.get("state") != "stopped"
                    and not other.get("run_to")
                ):
                    other["queue"] = [e for e in other["queue"] if e["car"] != xref]
                    ags._save(
                        "uncarry",
                        other,
                        give=xref,
                        why=t("agents.moved_why", id=run["id"]),
                        by="tracks car carry",
                        to=run["id"],
                    )
            entry = {"car": xref, "role": run["role"], "at": now_iso(), "by": "tracks car carry"}
            later = [i for i, e in enumerate(q) if e["car"] in order and order.index(e["car"]) > order.index(xref)]
            q.insert(later[0] if later else len(q), entry)
            out.append(t("loco.queued", ref=xref, id=run["id"], n=q.index(entry) + 1, total=len(q)))
        if q != list(run.get("queue") or []):
            run["queue"] = q
            ags._save("carry", run, give=[e["car"] for e in q], by="tracks car carry")
        return out

    # --- what the views show -------------------------------------------------------------------------------------------

    def cap_text(self, lc):
        model, _ = model_of(lc, self.cfg)
        cap = capacity(self.cfg, model)
        return str(cap) if cap is not None else "∞"

    def marks(self, lref, refs):
        """{ref: done|hands|waits} for the pulled cars: arrived or merged, or delivered by a run of the locomotive
        (Agents.delivered: handed in, by the rule of the runs' tables and of its next run's queue) — done; in its newest
        run's hands now — hands; else waits (a car a run was stopped on mid-work too: the next run gets it).
        """
        run = None
        ags = self.agents
        delivered = {}
        if ags is not None:
            for a in work_first(ags.data["agents"]):
                if a["car"] == lref:
                    run = a
                    break
            delivered = ags.delivered(lref)
        from .agents import hands

        h = (hands(run) or {}).get("car") if run is not None else None
        out = {}
        for r in refs:
            try:
                _xt, x = self.tracks.car(r)
            except ValueError:
                out[r] = "waits"
                continue
            if x["status"] == "merged" or self.tracks.stage_of(x) == "arrived":
                out[r] = "done"
            elif r == h:
                out[r] = "hands"
            elif r in delivered:
                out[r] = "done"
            else:
                out[r] = "waits"
        return out

    def view(self, t_, c):
        """A car as a locomotive or a pulled car, for `car show`, the trains and the JSON: {"locomotive": {model,
        effort, why, pulls, capacity, cars: [{ref, title, mark, sign}], run, ctx}} or {"rides": ref}, or {}.
        """
        ref = ref_of(t_, c)
        out = {}
        if c.get("in"):
            out["rides"] = c["in"]
        if c.get("carries"):
            model, effort = model_of(c, self.cfg)
            cap = capacity(self.cfg, model)
            ms = self.marks(ref, c["carries"])
            cars = []
            for r in c["carries"]:
                try:
                    title = self.tracks.car(r)[1]["title"]
                except ValueError:
                    title = ""
                cars.append({"ref": r, "title": title, "mark": ms[r], "sign": MARKS[ms[r]]})
            run = self.lead_run(ref)
            ctx = None
            if run is not None and self.agents is not None:
                rd = self.agents.reading(run)
                ctx = {"now": (rd or {}).get("ctx"), "max": self.cfg["agents"].get("ctx_max")}
            out["locomotive"] = {
                "model": model,
                "effort": effort,
                "why": c.get("model_why"),
                "pulls": len(cars),
                "capacity": cap,
                "cars": cars,
                "run": run["id"] if run else None,
                "ctx": ctx,
            }
        return out

    def lines(self, t_, c):
        """`car show`'s lines: a locomotive's model, «pulls k/N» and its cars ✓ ▶ ○; a pulled car's «rides LOCO»; a
        car with a model of its own, its model.
        """
        v = self.view(t_, c)
        out = []
        if v.get("rides"):
            try:
                title = self.tracks.car(v["rides"])[1]["title"]
            except ValueError:
                title = ""
            out.append(t("loco.show_rides", lead=v["rides"], title=title))
        lo = v.get("locomotive")
        if lo:
            out.append(self.head_line(ref_of(t_, c), lo))
            for x in lo["cars"]:
                out.append("- %s %s «%s»" % (x["sign"], x["ref"], x["title"]))  # noqa: UP031
        elif c.get("model") or c.get("effort"):
            out.append(
                t(
                    "loco.show_model",
                    model=c.get("model") or "—",
                    effort=c.get("effort") or "—",
                    why=t("loco.why_part", why=c["model_why"]) if c.get("model_why") else "",
                )
            )
        return out

    def head_line(self, ref, lo):
        ctx = ""
        if lo.get("ctx") and lo["ctx"].get("now") is not None:
            from .agents import ctx_text

            ctx = t(
                "loco.ctx_part",
                now=ctx_text(lo["ctx"]["now"]),
                max=ctx_text(lo["ctx"]["max"]) if lo["ctx"].get("max") else "—",
                id=lo["run"],
            )
        return t(
            "loco.show_head",
            ref=ref,
            model=lo["model"] or "—",
            effort=lo["effort"] or "—",
            why=t("loco.why_part", why=lo["why"]) if lo.get("why") else "",
            k=lo["pulls"],
            n=lo["capacity"] if lo["capacity"] is not None else "∞",
            ctx=ctx,
        )

    def short(self, ref, lo):
        """One line for a train: the locomotive, its model, «pulls k/N» and its cars with their signs."""
        return t(
            "loco.short",
            ref=ref,
            model=lo["model"] or "—",
            effort=lo["effort"] or "—",
            k=lo["pulls"],
            n=lo["capacity"] if lo["capacity"] is not None else "∞",
            cars=", ".join("%s %s" % (x["sign"], x["ref"]) for x in lo["cars"]) or "—",  # noqa: UP031
        )
