"""The run's queue (agents.py, `class Agents`): `agents carry|uncarry|next|role|set` — one car in its hands at a time."""

import contextlib

from . import gates, i18n
from .agentsbase import ROLE_LABELS, ROLES, AgentError, cars_of, hands, lead_role, windows_of
from .i18n import t
from .store import now_iso


class QueueMixin:
    # --- the run's queue: one car in its hands at a time ------------------------------------------------------------

    def _may_give(self, ag):
        """A run that gets work: live, or finished (its run resumes by the orchestrator's message). A stopped one does
        not; a record whose run went on in another one does not either.
        """
        if ag.get("run_to"):
            raise AgentError("%s passed its run on to %s: give the work there" % (ag["id"], ag["run_to"]))  # noqa: UP031
        if ag.get("state") == "stopped":
            raise AgentError(
                i18n.typed(
                    "%s is stopped: a new record takes its run — {depot2} agents start %s --role R, then "
                    "{depot2} agents attach ag-N %s"
                )
                % (ag["id"], ag["car"], ag.get("agent_id") or "<run id>")
            )

    def _not_paused(self, ag, cmd):
        """A paused run gets no work but by `agents resume` (its queue may change: carry, uncarry)."""
        if ag.get("paused"):
            raise AgentError(
                i18n.typed("%s is paused (%s): {depot2} agents resume %s --usage N first, then agents %s")
                % (ag["id"], ag["paused"]["why"], ag["id"], cmd)
            )

    def _reopen(self, ag):
        """A finished run that gets work again: live (its end stays in the history)."""
        if ag.get("state") == "finished":
            ag["state"] = "live"
            ag.pop("finished", None)
            return True
        return None

    def carry(self, aid, ref, role=None, at=None, by=None, force=False, why=None):
        """A car into the run's queue (at `at`, 1 = next; default: last), in `role` (default: the run's role now).
        Gates (soft): one live run per car (a car another live run has only in its queue, not started, moves here) and
        one PR per run; a branch of its own gives way to the run's (`carry_branch`, the coupling's rule). The car's own
        gates come when it is given (`agents next`). Returns (the run, its queue's
        entry, the runs whose queue it left).
        """
        self.settle(by="agents carry")
        ag = self.get(aid)
        self._may_give(ag)
        trk, c, ref = self.car_of(ref)
        role = role or ag["role"]
        if role not in ROLES:
            raise AgentError("a role is one of %s" % ", ".join(ROLES))  # noqa: UP031
        if ref == ag["car"]:
            raise AgentError("%s is the locomotive of %s: it comes back into its hands after its queue" % (ref, aid))  # noqa: UP031
        q = list(ag.get("queue") or [])
        if any(x["car"] == ref for x in q):
            raise AgentError("%s is in the queue of %s already" % (ref, aid))  # noqa: UP031
        if (hands(ag) or {}).get("car") == ref:
            raise AgentError("%s is in the hands of %s now" % (ref, aid))  # noqa: UP031
        if at is not None and not 1 <= int(at) <= len(q) + 1:
            raise AgentError("--at is a place in the queue, 1-%d" % (len(q) + 1))  # noqa: UP031
        unmet = {
            "agent": self.agent_unmet(ref, ag, moving=True),
            "branch": self.branch_unmet(ag, ref, c, own_branch=False),
        }
        passed = gates.check(
            unmet,
            force,
            why,
            ref,
            t("agents.target_carry", id=aid),
            i18n.command("agents carry %s %s" % (aid, ref)),  # noqa: UP031
            error=AgentError,
        )
        who = (by or t("agents.by_orchestrator")).strip()
        entry = {"car": ref, "role": role, "at": now_iso(), "by": who}
        if passed:
            entry.update(forced=True, why=why.strip(), gates=passed)
        ride = self.carry_branch(ag, trk, c, ref, who, pr="branch" in (passed or {}))
        entry.update({k: ride[k] for k in ("branch_was", "pr_was") if ride[k]})
        left = []
        for other in self.data["agents"]:
            if (
                other is not ag
                and any(x["car"] == ref for x in other.get("queue") or ())
                and other.get("state") != "stopped"
                and not other.get("run_to")
            ):
                other["queue"] = [x for x in other["queue"] if x["car"] != ref]
                left.append(other["id"])
                self._save("uncarry", other, give=ref, why=t("agents.moved_why", id=aid), by=who, to=aid)
        q.insert(len(q) if at is None else int(at) - 1, entry)
        ag["queue"] = q
        reopened = self._reopen(ag)
        self._save(
            "carry",
            ag,
            give=ref,
            role=role,
            at=q.index(entry) + 1,
            by=who,
            reopened=reopened,
            moved_from=left or None,
            forced=entry.get("forced"),
            why=entry.get("why"),
            gates=passed,
            branch=ride["branch"],
            branch_was=ride["branch_was"],
            pr_was=ride["pr_was"],
            branch_named=ride["branch_named"],
        )
        return ag, entry, left

    def carry_branch(self, ag, trk, c, ref, by, pr=False):
        """`agents carry`: the car rides the run's branch, its locomotive's — the coupling's code (locomotive.py `ride`):
        a branch of its own gives way (pr: a PR of its own forced past the gate too), the locomotive with none takes
        the name rule's; what it had goes into its queue entry and the history rows, a line for each change. A car that
        rides another locomotive keeps that one's. → {"branch", "branch_was", "pr_was", "branch_named"}, None each
        when nothing changed.
        """
        out = dict.fromkeys(("branch", "branch_was", "pr_was", "branch_named"))
        if c.get("in") and c["in"] != ag["car"]:
            return out
        tr = self.tracks
        try:
            _lt, lc = tr.car(ag["car"])
        except ValueError:
            return out
        lb, _, was, named = tr.coupling.ride(ag["car"], lc, [(trk, c)], pr=pr)
        w = was[ref]
        if not w:
            return out
        out.update(branch=lb, branch_was=w.get("branch"), pr_was=w.get("pr"), branch_named=named)
        tr._save(
            "car_branch",
            trk["id"],
            car=c["n"],
            lead=ag["car"],
            branch=lb if "branch" in w else None,
            branch_was=w.get("branch"),
            pr_was=w.get("pr"),
            by=by,
            agent=ag["id"],
            branch_named=named,
        )
        self.lines += tr.coupling.ride_lines(ag["car"], lb, was, named)
        return out

    def uncarry(self, aid, ref, why, by=None):
        """A car not started out of the run's queue, with why; a started one (it was in its hands) stays: its turns
        are on it, and its work is on the run's branch.
        """
        if not (why or "").strip():
            raise AgentError("agents uncarry needs a reason: --why «…»")
        ag = self.get(aid)
        names = {str(ref or "").strip()}
        with contextlib.suppress(ValueError):  # a car that is gone leaves the queue all the same
            names.add(self.car_of(ref)[2])  # its ref now too: a car moved since it was carried
        q = list(ag.get("queue") or [])
        hit = [x for x in q if x["car"] in names]
        ref = hit[0]["car"] if hit else str(ref or "").strip()
        if not hit:
            if names & set(cars_of(ag)):
                raise AgentError(
                    "%s was in the hands of %s: a started car stays with its run (its turns are on it, its "  # noqa: UP031
                    "work on the run's branch)" % (ref, aid)
                )
            raise AgentError("%s is not in the queue of %s" % (ref, aid))  # noqa: UP031
        ag["queue"] = [x for x in q if x is not hit[0]]
        self._save("uncarry", ag, give=ref, why=why.strip(), by=(by or t("agents.by_orchestrator")).strip())
        return ag

    def next(self, aid, usage=None, by=None, force=False, why=None):
        """The car in the run's hands handed in (its window closed, its turns booked) and the next one given: the
        first of its queue still to come (`todo`: the cars that arrived meanwhile leave the queue with it), or after
        the queue its locomotive again (its tail, unless it arrived). The gates of a start (give_unmet). Returns (the
        run, the car handed in, the text for the orchestrator's message to the run).
        """
        self.settle(by="agents next")
        ag = self.get(aid)
        self._may_give(ag)
        self._not_paused(ag, "next")
        h = hands(ag)
        q, todo = list(ag.get("queue") or []), self.todo(ag)
        arrived = [x["car"] for x in q if x not in todo]
        was = (h or windows_of(ag)[-1])["car"]  # in its hands, or handed in at its end (a finished run)
        if todo:
            give, new = todo[0], True
        elif self.tail_due(ag):
            give, new = {"car": ag["car"], "role": lead_role(ag)}, False
        else:
            why = (
                "the cars of its queue have arrived (%s)" % ", ".join(arrived)  # noqa: UP031
                if arrived
                else "its queue is empty"
            )
            where = "has arrived" if self._arrived(ag["car"]) else "is in its hands"
            raise AgentError(
                i18n.typed(
                    "nothing to give %s: %s and its locomotive %s %s — {depot2} agents carry %s REF first, or the run "
                    "ends by its hand-back"
                )
                % (aid, why, ag["car"], where, aid)
            )
        trk, c, ref = self.car_of(give["car"])
        usage = self.usage_now(usage)
        unmet = self.give_unmet(ag, trk, c, ref, give["role"], usage, new, handed=True)
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_give", ref=ref, role=ROLE_LABELS.get(give["role"], give["role"])),
            i18n.command("agents next %s" % aid),  # noqa: UP031
            error=AgentError,
        )
        self._book(ag, self.reading(ag), "agents next", key="agents.booked_part")
        w = self._open(ag, give["car"], give["role"], "next", usage, passed, why)
        if new or arrived:
            ag["queue"] = [x for x in todo if x is not give]
        reopened = self._reopen(ag)
        self._save(
            "next",
            ag,
            give=give["car"],
            role=give["role"],
            handed=was,
            arrived=arrived or None,
            usage=usage,
            reopened=reopened,
            booked=ag.get("booked"),
            forced=w.get("forced"),
            why=w.get("why"),
            gates=passed,
        )
        return ag, was, self.say(ag, ref, c, give["role"], "next" if new else "tail")

    def role(self, aid, role, usage=None, by=None, force=False, why=None):
        """The same run, the same car (the one in its hands; a finished run: its last), a new role — a sketch, then its
        build. The gates of that role: on the locomotive a start's (a build goes into a slot first), on a car of its
        queue a given car's (give_unmet); and the context ceiling. Returns (the run, the role before, the text for the
        orchestrator's message).
        """
        if role not in ROLES:
            raise AgentError("a role is one of %s" % ", ".join(ROLES))  # noqa: UP031
        self.settle(by="agents role")
        ag = self.get(aid)
        self._may_give(ag)
        self._not_paused(ag, "role")
        w0 = hands(ag) or windows_of(ag)[-1]
        if w0["role"] == role:
            raise AgentError("%s has %s as %s already" % (aid, w0["car"], ROLE_LABELS[role]))  # noqa: UP031
        trk, c, ref = self.car_of(w0["car"])
        lead = w0["car"] == ag["car"]
        usage = self.usage_now(usage)
        if lead:
            unmet, to_slot = self.start_unmet(trk, c, ref, role, usage, me=ag)
            unmet["context"] = self.ctx_unmet(ag)
        else:
            unmet, to_slot = self.give_unmet(ag, trk, c, ref, role, usage, True), False
        passed = gates.check(
            unmet,
            force,
            why,
            ref,
            t("agents.target_role", id=aid, role=ROLE_LABELS[role]),
            i18n.command("agents role %s %s" % (aid, role)),  # noqa: UP031
            error=AgentError,
        )
        if to_slot:  # its own gate again, with what --force passed (the stage's history row says forced)
            _, msgs = self.tracks.car_stack(ref, start=True, force=force and bool(passed), why=why)
            self.lines += self.tracks.stack.notes + msgs
        self._book(ag, self.reading(ag), "agents role", key="agents.booked_part")
        w = self._open(ag, w0["car"], role, "role", usage, passed, why)
        if lead:  # its stack object (a build's slot), its run's folder and worktree, as a start of that role gives them
            ag["st"] = c.get("st")
            self.files_made = self.run_folder(ag, c)
            self.worktree_made = self.make_worktree(ag, c, role)
        reopened = self._reopen(ag)
        self._save(
            "role",
            ag,
            give=w0["car"],
            role=role,
            was=w0["role"],
            usage=usage,
            reopened=reopened,
            st=ag.get("st"),
            files=ag.get("files") if lead else None,
            worktree=ag.get("worktree") if lead else None,
            booked=ag.get("booked"),
            forced=w.get("forced"),
            why=w.get("why"),
            gates=passed,
        )
        return ag, w0["role"], self.say(ag, w0["car"], c, role, "role")

    def set_usage(self, aid, usage, why, by=None):
        """`agents set ag-N --usage X --why`: the window at the run's start corrected on its record (a reading typed
        wrong); its history row keeps the one before. Returns (the run, the window before).
        """
        if not (why or "").strip():
            raise AgentError("agents set needs a reason: --why «…»")
        self.settle(by="agents set")
        ag = self.get(aid)
        was = ag.get("usage")
        ag["usage"] = usage
        self._save("set", ag, usage=usage, was=was, why=why.strip(), by=(by or t("agents.by_orchestrator")).strip())
        return ag, was
