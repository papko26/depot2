"""The runs' tables (agents.py, `class Agents`): `agents`, `agents show`, `agents --json`, and the cells the stack and
the locomotive show a run by.
"""

from . import gates
from .agentsbase import ROLE_LABELS, ROLES, _pct, parse_ts, state_means, window_handed
from .i18n import t
from .storage.texts import shown_key
from .store import now_iso


class TablesMixin:
    # --- the tables ------------------------------------------------------------------------------------------------

    def views(self, include_all=False, now=None):
        """The agents as the tables show them. Without include_all only the live ones and those over, not settled
        (`unsettled`), and only their transcripts are read: one whose record says finished or stopped is not live
        (is_live), so its log is never opened (a depot with hundreds of finished runs would read every one of them on
        each listing).
        """
        ags = (
            self.data["agents"]
            if include_all
            else [a for a in self.data["agents"] if a.get("state") not in ("finished", "stopped")]
        )
        out = [self.view(a, now) for a in ags]
        return out if include_all else [v for v in out if v["live"] or v["unsettled"]]

    def md(self, include_all=False, now=None):
        rows = self.views(include_all, now)
        L = [t("agents.heading"), ""]
        if not rows:
            L.append(t("agents.none") if include_all else t("agents.none_live"))
        else:
            L.append(t("agents.table"))
            L.append("|---|---|---|---|---|---|---|---|---|---|")
            for v in rows:
                L.append(
                    "| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                        v["id"],
                        _cell(car_cell(v)),
                        v["role_ru"],
                        _cell(v["by"]),
                        _when(v["started"], now),
                        _cell(v["state_text"] + (" · " + t("agents.forced_mark") if v.get("forced") else "")),
                        v["turns"] if v["turns"] is not None else "—",
                        v["spent_text"],
                        _cell(action_text(v["last_action"])),
                        _cell(slot_text(v["slot"])),
                    )
                )
        L.append("")
        L.append(t("agents.legend", means=state_means()))
        return "\n".join(L) + "\n"

    def show_md(self, aid, now=None):
        v = self.view(self.get(aid), now)
        L = ["## {} — {}, {}".format(v["id"], v["role_ru"], v["car"]), ""]
        L.append(
            t(
                "agents.show_who_usage",
                by=v["by"],
                at=_when(v["started"], now),
                usage=_pct(v["usage"]),
                stop=_pct(v["stop_at"]),
            )
            if v.get("usage") is not None
            else t("agents.show_who", by=v["by"], at=_when(v["started"], now))
        )
        if v.get("forced"):
            L.append(t("agents.show_forced", why=v.get("why"), gates=gates.gates_text(v.get("gates"))))
        L.append(t("agents.show_state", text=v["state_text"]))
        if v.get("agent_id"):
            L.append(
                t("agents.show_agent", agent=v["agent_id"], path=v["transcript"])
                + (
                    (", {} {}".format(v.get("model") or "", v.get("effort") or "")).rstrip(", ")
                    if v.get("model")
                    else ""
                )
            )
        turns = v["turns"] if v["turns"] is not None else "—"
        if v.get("unbooked_turns") and v.get("booked"):  # turns after the booking, not booked yet: a run resumed
            # after its hand-back, or one over and not settled (`unsettled`: its state line says how much)
            L.append(
                t(
                    "agents.show_turns_part",
                    turns=turns,
                    spent=v["spent_text"],
                    booked=v["booked_text"],
                    n=v["unbooked_turns"],
                    left=v["unbooked_text"],
                )
            )
        else:
            L.append(
                t(
                    "agents.show_turns_booked" if v.get("booked") else "agents.show_turns",
                    turns=turns,
                    spent=v["spent_text"],
                )
            )
        if v.get("ctx") is not None:
            L.append(
                t(
                    "agents.show_ctx_cap" if v.get("ctx_ceiling") else "agents.show_ctx",
                    now=v["ctx_text"],
                    max=v["ctx_max_text"],
                    cap=v["ctx_ceiling_text"],
                )
            )
        if len(v["windows"]) > 1 or v["queue"]:
            L.append(t("agents.show_queue", lead=v["car"], items=queue_text(v)))
        if v.get("paused"):
            L.append(
                t(
                    "agents.show_paused",
                    at=_when(v["paused"]["ts"], now),
                    why=v["paused"]["why"],
                    by=v["paused"]["by"],
                    id=v["id"],
                )
            )
        if v.get("hand_from"):
            L.append(t("agents.show_hand_from", other=v["hand_from"]["agent"], why=v["hand_from"]["why"]))
        if (v.get("stopped") or {}).get("hand_to"):
            L.append(t("agents.show_hand_to", to=v["stopped"]["hand_to"]))
        if v.get("run_from"):
            L.append(t("agents.show_took", other=v["run_from"]["agent"], n=v["run_from"]["n"]))
        if v.get("run_to"):
            L.append(t("agents.show_passed", to=v["run_to"]))
        if v["slot"]:
            L.append(t("agents.show_stack", slot=slot_text(v["slot"])))
        if v.get("files"):
            L.append(t("agents.show_files", folder=v["files"]))
        if v.get("worktree"):
            L.append(t("agents.show_worktree", path=v["worktree"]))
        if v.get("rules"):
            L.append(t("agents.show_rules", paths=", ".join(shown_key(k) for k in v["rules"])))  # their keys, kept
        if v["actions"]:
            L.append("")
            L.append(t("agents.show_actions", n=len(v["actions"]), total=v.get("actions_n")))
            for x in v["actions"]:
                L.append("- {} {}".format(_hm(x.get("at")), action_text(x)))
        return "\n".join(L) + "\n"

    def to_json(self, include_all=False, now=None):
        return {
            "v": 1,
            "generated": now_iso(),
            "all": bool(include_all),
            "silent_min": self.cfg["agents"]["silent_min"],
            "stop_at": self.cfg["usage"]["stop_at"],
            "ctx_max": self.cfg["agents"].get("ctx_max"),
            "ctx_max_text": ctx_text(self.cfg["agents"].get("ctx_max")),
            "roles": [{"role": r, "ru": ROLE_LABELS[r]} for r in ROLES],
            "agents": self.views(include_all, now),
        }


def booked_by_car(ag):
    """What the run booked, by car: {ref: MTok}. A booking from before `by_car` was all its car's."""
    b = ag.get("booked") or {}
    if b.get("by_car") is not None:
        return dict(b["by_car"])
    return {ag["car"]: b["mtok"]} if b.get("mtok") is not None else {}


def car_ctx(c, aid, rd, turns=None):
    """A car's context, from a reading of one of its runs (`ctx` on the car): the largest of any turn booked on it
    (`max`, `max_by`: the run) and the newest booked turn's (`last`, `last_by`, `last_at`). turns: the turns of the
    reading booked on this car (a run with several cars); default: all of them.
    """
    per = turns if turns is not None else rd.get("per_turn") or []
    if not per:
        return
    top = max(x["ctx"] for x in per)
    cx = dict(c.get("ctx") or {})
    if top > (cx.get("max") or 0):
        cx.update(max=top, max_by=aid)
    at, prev = parse_ts(per[-1]["at"]), parse_ts(cx.get("last_at"))
    if prev is None or (at is not None and at >= prev):
        cx.update(last=per[-1]["ctx"], last_by=aid, last_at=per[-1]["at"])
    c["ctx"] = cx


def ctx_text(n):
    """A context in tokens -> thousands, in the run's language (agents.ctx_k); None -> «—»."""
    return t("agents.ctx_k", k=round(n / 1000.0)) if n is not None else "—"


def ctx_part_text(n, cap):
    """A context's share of the ceiling (agents.ctx_max) in whole percent, in the run's language (agents.ctx_part): the
    words inside the web view's ring; no context or no ceiling -> None.
    """
    if n is None or not cap:
        return None
    return t("agents.ctx_part", pct=round(100.0 * n / cap))


def car_cell(v):
    """The agents table's car: the locomotive, ▶ the car in its hands when it is another one, ○ n: its queue."""
    out = v["car"]
    h = v.get("hands")
    if h and h["car"] != v["car"]:
        out += " ▶ " + h["car"]
    if v.get("queue"):
        out += " ○ %d" % len(v["queue"])  # noqa: UP031
    return out


def queue_text(v):
    """A run's windows in order — ✓ handed in (window_handed), ▶ in its hands, ○ stopped or ended mid-work — then ○
    its queue; a window another run had (taken over by `agents hand`) names it; a car's spend by this run at its last
    window (the view's `by_car_text`).
    """
    by_car = v.get("by_car_text") or {}
    ws, h = v["windows"], v.get("hands")
    last = {w["car"]: i for i, w in enumerate(ws)}
    items = []
    for i, w in enumerate(ws):
        spent = by_car.get(w["car"]) if last[w["car"]] == i else None
        sign = "▶" if h is not None and i == len(ws) - 1 else "✓" if window_handed(v, i) else "○"
        items.append(
            "%s %s (%s%s%s)"  # noqa: UP031
            % (
                sign,
                w["car"],
                ROLE_LABELS.get(w["role"], w["role"]),
                ", " + w["agent"] if w.get("agent") and w["agent"] != v["id"] else "",
                ", " + spent if spent is not None else "",
            )
        )
    items += ["○ %s (%s)" % (x["car"], ROLE_LABELS.get(x["role"], x["role"])) for x in v.get("queue") or []]  # noqa: UP031
    return " · ".join(items)


def action_text(act):
    if not act:
        return "—"
    return "{}: {}".format(act["name"], act["arg"]) if act.get("arg") else act["name"]


def agent_cell(a):
    if not a:
        return ""
    last = a.get("last_action")
    if last:
        return t(
            "agents.cell_last",
            id=a["id"],
            role=a["role_ru"],
            state=a["state_text"],
            action=action_text(last),
            at=_hm(last.get("at")),
        )
    return t("agents.cell", id=a["id"], role=a["role_ru"], state=a["state_text"])


def slot_text(slot):
    if not slot:
        return "—"
    where = t("agents.where_queue") if slot["where"] == "queue" else slot["where"]
    return "{} {}".format(slot["n"] or where, slot["object"])


def _hm(iso):
    d = parse_ts(iso)
    return d.astimezone().strftime("%H:%M") if d else "--:--"


def _when(iso, now=None):
    from .stack import age_ru

    d = parse_ts(iso)
    if d is None:
        return "—"
    return "{} ({})".format(d.astimezone().strftime("%Y-%m-%d %H:%M"), age_ru(d.isoformat(), now))


def _cell(text):
    return str(text or "").replace("|", "\\|").replace("\n", " ")
