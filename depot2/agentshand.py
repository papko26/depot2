"""A pause and the rest of a locomotive handed to another run (agents.py, `class Agents`): `agents pause|resume|hand`."""

import contextlib

from . import briefs, gates, i18n
from .agentsbase import ROLE_LABELS, STATE_LABELS, AgentError, hands, lead_role, windows_of
from .agentstables import _hm
from .i18n import t
from .storage.texts import key_of, shown_key
from .store import now_iso


class HandMixin:
    # --- a pause; the rest of a locomotive handed to another run --------------------------------------------------

    def pause(self, aid, why, by=None):
        """The run gets nothing until `agents resume`: it brings the car in its hands to a commit, pushes it and hands
        back (the orchestrator's message, when it has not handed back yet); its record stays live and its slot its own
        (a hand-back at its pause is no end: `waits`). Returns (the run, whether it works now — the message is sent —,
        the text of that message).
        """
        if not (why or "").strip():
            raise AgentError(t("agents.why_needed", cmd="agents pause"))
        self.settle(by="agents pause")
        ag = self.get(aid)
        self._may_give(ag)
        if ag.get("state") != "live":
            raise AgentError(
                t("agents.pause_not_live", id=aid, state=STATE_LABELS.get(ag.get("state"), ag.get("state")))
            )
        if ag.get("paused"):
            raise AgentError(t("agents.paused_already", id=aid, why=ag["paused"]["why"]))
        rd = self.reading(ag)
        h = hands(ag)
        ag["paused"] = {"ts": now_iso(), "why": why.strip(), "by": (by or t("agents.by_orchestrator")).strip()}
        works = rd is not None and not rd["finished"]
        self._save("pause", ag, give=h["car"], why=ag["paused"]["why"], by=ag["paused"]["by"], works=works)
        return ag, works, t("agents.say_pause", ref=h["car"], title=self._title(h["car"]), why=ag["paused"]["why"])

    def resume(self, aid, usage=None, by=None, force=False, why=None):
        """A paused run gets its work again — the car in its hands — through the gates of `agents next` (give_unmet:
        the usage window, the context ceiling; a car of its queue in its hands: its role and DoR, one live run, one
        branch). Its turns so far booked. Returns (the run, its pause, the text for the orchestrator's message).
        """
        self.settle(by="agents resume")
        ag = self.get(aid)
        self._may_give(ag)
        if not ag.get("paused"):
            raise AgentError(t("agents.not_paused", id=aid))
        h = hands(ag)
        trk, c, ref = self.car_of(h["car"])
        usage = self.usage_now(usage)
        unmet = self.give_unmet(ag, trk, c, ref, h["role"], usage, h["car"] != ag["car"])
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_resume", ref=ref, role=ROLE_LABELS.get(h["role"], h["role"])),
            i18n.command("agents resume %s" % aid),  # noqa: UP031
            error=AgentError,
        )
        self._book(ag, self.reading(ag), "agents resume", key="agents.booked_part")
        p = ag.pop("paused")
        who = (by or t("agents.by_orchestrator")).strip()
        ag["resumed"] = {"ts": now_iso(), "by": who}
        if usage is not None:
            ag["resumed"]["usage"] = usage
        if passed:
            ag["resumed"].update(forced=True, why=why.strip(), gates=passed)
        self._save(
            "resume",
            ag,
            give=h["car"],
            paused=p,
            usage=usage,
            by=who,
            booked=ag.get("booked"),
            forced=ag["resumed"].get("forced"),
            why=ag["resumed"].get("why"),
            gates=passed,
        )
        return ag, p, self.say(ag, ref, c, h["role"], "resume")

    def hand(self, aid, why, to=None, usage=None, by=None, handed=False, force=False):
        """The rest of the run's locomotive to another run, whole (a started car leaves a run no other way: its commits
        are on the run's branch): a new record on the same locomotive — its branch and PR, its stack object (its slot),
        its run's folder, its model — with the cars handed in (the old record's windows, each marked with the run that
        had it), the car in its hands (or, `handed` — `--next` —, that car handed in and the next one, as `agents next`
        gives it) and the rest of its queue. The new record is for a fresh agent, attached later; or, `to`, it takes the
        run of that record — over (finished or stopped) and resting — from the turn it booked up to (`run_from`).
        Gates (soft), give_unmet's: the usage window, the ceiling on the run that takes it, a car of the queue its role
        and DoR, one live run, one branch; and the old run rests (else it still works on the branch). The old record is
        stopped, its turns booked, its window closed. Returns (the old run, the new record, «the hand-over»: the text
        for the run that takes it).
        """
        if not (why or "").strip():
            raise AgentError(t("agents.why_needed", cmd="agents hand"))
        why = why.strip()
        self.settle(by="agents hand")
        ag = self.get(aid)
        self._may_give(ag)
        if ag.get("state") != "live":
            raise AgentError(
                t(
                    "agents.hand_not_live",
                    id=aid,
                    state=STATE_LABELS.get(ag.get("state"), ag.get("state")),
                    car=ag["car"],
                )
            )
        h = hands(ag)
        q = list(ag.get("queue") or [])
        if not handed:
            give, rest = {"car": h["car"], "role": h["role"]}, q
        elif q:
            give, rest = q[0], q[1:]
        elif h["car"] != ag["car"]:
            give, rest = {"car": ag["car"], "role": lead_role(ag)}, []
        else:
            raise AgentError(t("agents.hand_next_empty", id=aid, car=ag["car"]))
        trk, c, ref = self.car_of(give["car"])
        other = self._taker(ag, to) if to else None
        usage = self.usage_now(usage)
        unmet = {
            "role": [],
            "DoR": [],
            "window": self.window_unmet(usage),
            "context": self.ctx_unmet(other, to=True) if other is not None else [],
            "agent": [],
            "branch": [],
        }
        if give["car"] != ag["car"]:  # a car of its queue in the hands: as agents next gives it
            unmet.update(self.role_unmet(trk, c, ref, give["role"]))
            unmet["agent"] = self.agent_unmet(ref, ag)
            unmet["branch"] = self.branch_unmet(ag, ref, c)
        rd = self.reading(ag)
        if rd is not None and not self.rests(rd):
            unmet["agent"].append(t("agents.hand_works", id=aid, at=_hm(rd["last_at"])))
        passed = gates.check(
            unmet,
            force,
            why,
            aid,
            t("agents.target_hand", ref=ag["car"], to=other["id"] if other else t("agents.fresh")),
            i18n.command(
                "agents hand %s%s%s" % (aid, " --to " + other["id"] if other else "", " --next" if handed else "")  # noqa: UP031
            ),
            error=AgentError,
        )
        ts, who, nid = now_iso(), (by or t("agents.by_orchestrator")).strip(), "ag-%04d" % int(self.data["next"])  # noqa: UP031
        ag["state"] = "stopped"
        ag["stopped"] = {"ts": ts, "why": why, "by": who, "hand_to": nid}
        ag.pop("paused", None)
        self._book(ag, rd, "agents hand", key="agents.booked_handed")
        if hands(ag) is not None:  # --next: handed in; else it goes over in the hands (window_handed)
            self._windows(ag)[-1]["handed"] = bool(handed)
        self._close(ag, ts)
        w = {"car": give["car"], "role": give["role"], "from": ts, "to": None, "by": "hand"}
        if usage is not None:
            w["usage"] = usage
        if passed:
            w.update(forced=True, why=why, gates=passed)
        nag = {
            "id": nid,
            "car": ag["car"],
            "role": give["role"],
            "by": who,
            "started": ts,
            "state": "live",
            "usage": usage,
            "stop_at": float(self.cfg["usage"]["stop_at"]),
            "st": ag.get("st"),
            "windows": [dict(x, agent=x.get("agent") or aid) for x in windows_of(ag)] + [w],
            "queue": [dict(x) for x in rest],
            "hand_from": {"agent": aid, "why": why},
        }
        if passed:
            nag.update(forced=True, why=why, gates=passed)
        for k in ("model", "effort", "files", "worktree"):
            if ag.get(k):
                nag[k] = ag[k]
        if nag.get("files"):  # the same run's folder (made again when it is gone)
            from . import artifacts

            self.files_made = artifacts.ensure(self.cfg, nag["files"])
        else:
            with contextlib.suppress(ValueError):
                self.files_made = self.run_folder(nag, self.tracks.car(ag["car"])[1])
        self.give_texts(ag["car"], give["role"], "agents hand")
        if self.rules_named[0]:
            nag["rules"] = list(self.rules_named[0])
        n = None
        if other is not None:
            n = self.booked_n(other)
            up = other.get("booked_upto") or {}
            nag.update(
                agent_id=other["agent_id"],
                transcript=other["transcript"],
                attached=ts,
                run_from={"agent": other["id"], "n": n},
                booked_upto={"n": n, "at": up.get("at"), "bytes": up.get("bytes")},
            )
            other["run_to"] = nid
            self.lines.append(t("agents.hand_took", id=nid, other=other["id"], state=STATE_LABELS[other["state"]], n=n))
        self.data["next"] = int(self.data["next"]) + 1
        self.data["agents"].append(nag)
        self._save(
            "hand",
            ag,
            to=nid,
            give=give["car"],
            why=why,
            by=who,
            next=handed or None,
            booked=ag.get("booked"),
            upto=ag.get("booked_upto"),
        )
        if other is not None:
            self._save("pass", other, to=nid, n=n)
        self._save(
            "hand",
            nag,
            why=why,
            by=who,
            give=give["car"],
            role=give["role"],
            usage=usage,
            st=nag["st"],
            queue=[x["car"] for x in rest] or None,
            took=other["id"] if other else None,
            n=n,
            files=nag.get("files"),
            rules=nag.get("rules"),
            model=nag.get("model"),
            effort=nag.get("effort"),
            forced=nag.get("forced"),
            gates=passed,
            **{"from": aid},
        )
        return ag, nag, self.hand_text(ag, nag, c, ref, handed)

    def _taker(self, ag, to):
        """`agents hand --to`: the record whose run takes the rest — another one, over (finished or stopped), attached,
        its run not passed on yet and resting; else AgentError.
        """
        other = self.get(str(to).strip())
        if other is ag:
            raise AgentError(t("agents.to_itself", id=ag["id"]))
        if other.get("run_to"):
            raise AgentError(t("agents.to_passed", id=other["id"], to=other["run_to"]))
        if other.get("state") not in ("finished", "stopped"):
            raise AgentError(t("agents.to_live", id=other["id"]))
        if not other.get("agent_id"):
            raise AgentError(t("agents.to_no_run", id=other["id"]))
        rd = self.reading(other)
        if rd is None:
            raise AgentError(t("agents.to_no_transcript", id=other["id"], path=other.get("transcript")))
        if not self.rests(rd):
            raise AgentError(t("agents.to_works", id=other["id"], at=_hm(rd["last_at"])))
        return other

    def _title(self, ref):
        try:
            return self.tracks.car(ref)[1].get("title") or ""
        except ValueError:
            return ""

    def _item(self, ref, role):
        return t("agents.hand_item", ref=ref, title=self._title(ref), role=ROLE_LABELS.get(role, role))

    def meet_brief(self, ref, by):
        """The car's brief met again (the one rule of a car's brief: briefs.of_ref): changed since the database took it,
        it enters as a new version; one that stopped being a text leaves the last version → (ref, path, version or
        None, the refusal's words or None), None when the car has no brief.
        """
        path = briefs.of_ref(self.state, ref)[1]
        return (ref, path, *briefs.version_of(self.state, self.cfg, path, by)) if path else None

    def give_rules(self, by, role):
        """The rules of a run of `role` (rules.files, or the role's own rules.roles.<role>: rules.files_for) met again the
        one way a brief is (rules.give: Texts.meet), as `self.rules_given`
        ([(path, version, the refusal's words or None)]); `self.rules_named`: the keys they were met by (key_of, the
        one rule: a `~/…` of the settings expanded once — the run's record keeps them, `agents.rules`) and the others,
        «not shown», with why.
        """
        from . import rules

        self.rules_given, not_given = rules.give(self.state, self.cfg, role, by)
        self.rules_named = ([key_of(self.state.root, p) for p, _, _ in self.rules_given], not_given)

    def give_texts(self, ref, role, by="agents start"):
        """The one hand-over of texts, for every way a run is given a car (start, next, role, resume, the locomotive's tail,
        hand): the car's brief and the rules of the role it is given the car in met again, their versions named:
        `self.brief_given` and `self.rules_given`.
        """
        self.brief_given = self.meet_brief(ref, by)
        self.give_rules(by, role)

    def brief_words(self, given):
        """The words that hand a brief on, from `meet_brief`'s answer: the command that reads it from the database, pinned
        to the version, and that version; what the meeting said against it; "" when the car has no brief.
        """
        if not given:
            return ""
        ref, path, version, refused = given
        if version is None:  # why, in the one set of words of a key with no text
            from . import textsrc
            from .storage.texts import settings

            return " " + t("agents.brief_none", why=textsrc.not_imported(path, settings(self.cfg)[0]))
        out = t("agents.say_brief", cmd=briefs.show_command(ref, version), version=version)
        return out + (" " + refused if refused else "")  # the last version: refused_words, the one phrase

    def rules_words(self):
        """The words that hand the rules on: the commands that read them, pinned to their versions; "" when none."""
        if not self.rules_given:
            return ""
        cmds = ", ".join(
            f"`{briefs.show_command(shown_key(key_of(self.state.root, p)), v)}`" for p, v, _ in self.rules_given
        )
        stale = "".join(" " + w for _, _, w in self.rules_given if w)
        return " " + t("agents.say_rules", cmds=cmds) + stale

    def hand_text(self, old, nag, c, ref, handed):
        """«The hand-over»: what the run that takes a locomotive's rest is told — the locomotive, its brief, its branch
        and PR, the run's folder; the cars handed in (their commits on the branch, each with its ref in its title); the
        car in its hands now; the rest of the queue and the locomotive's tail; how to go on.
        """
        lead = nag["car"]
        try:
            lc = self.tracks.car(lead)[1]
        except ValueError:
            lc = {}
        b, pr = self.branch_of(lc) if lc else (None, None)
        w = nag["windows"][-1]
        L = [t("agents.hand_head", lead=lead, title=lc.get("title") or "", id=old["id"], why=nag["hand_from"]["why"])]
        if self.brief_given:
            L.append(self.brief_words(self.brief_given).strip())
        L.append(t("agents.hand_branch", branch=b or "—", pr=" · PR #%s" % pr if pr else ""))  # noqa: UP031
        if nag.get("files"):
            L.append(t("agents.hand_files", folder=self.files_made[0] or nag["files"]))
        if nag.get("worktree"):
            L.append(t("agents.hand_worktree", path=nag["worktree"]))
        done = []
        for x in nag["windows"][:-1]:
            if x["car"] != lead and (handed or x["car"] != w["car"]) and x["car"] not in [d[0] for d in done]:
                done.append((x["car"], x["role"]))
        self.hand_done = [r for r, _ in done]
        L.append(
            t("agents.hand_done", cars=", ".join(self._item(r, ro) for r, ro in done))
            if done
            else t("agents.hand_done_none")
        )
        mine = self.meet_brief(ref, "agents hand")  # the car in its hands: its brief, when it is not the locomotive's
        brief = self.brief_words(mine) if mine and mine[1] != (self.brief_given or (None, None))[1] else ""
        key = "agents.hand_on" if not handed else "agents.hand_next" if w["car"] != lead else "agents.hand_tail"
        L.append(t(key, car=self._item(ref, w["role"]), brief=brief, id=old["id"]))
        rest = [self._item(x["car"], x["role"]) for x in nag["queue"]]
        if rest or w["car"] != lead:
            L.append(t("agents.hand_rest", cars=", ".join([*rest, t("agents.hand_lead_tail", lead=lead)])))
        if self.rules_given:
            L.append(self.rules_words().strip())
        L.append(t("agents.hand_how"))
        return "\n".join(L)

    def _open(self, ag, ref, role, cmd, usage, passed, why):
        """The window in the run's hands closed now, and a new one opened: `ref` in `role`."""
        at = now_iso()
        self._close(ag, at)
        w = {"car": ref, "role": role, "from": at, "to": None, "by": cmd}
        if usage is not None:
            w["usage"] = usage
        if passed:
            w.update(forced=True, why=why.strip(), gates=passed)
        self._windows(ag).append(w)
        ag["role"] = role
        return w

    def say(self, ag, ref, c, role, kind):
        """What the orchestrator sends the run (its message, SendMessage): the car given, its brief, what to do at its
        end. kind: next (a car of its queue), tail (its locomotive again), role (the same car, a new role).
        """
        self.give_texts(ref, role, "agents " + kind)
        brief = self.brief_words(self.brief_given) + self.rules_words()
        left = len(ag.get("queue") or [])
        return t(
            "agents.say_" + kind,
            ref=ref,
            title=c.get("title") or "",
            role=ROLE_LABELS.get(role, role),
            brief=brief,
            left=left,
            lead=ag["car"],
        )
