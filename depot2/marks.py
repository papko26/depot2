"""The car's marks by the principles: priority 1 principles are gates, the others give the car a score.

The source: the section «Principles check» of the car's PR body (marks.section, read in every language), one line per
principle of the third check (`depot2 principles checks`):
  - 4: ok — how it is done            (the words in.marks.ok)
  - 7: n/a                            (in.marks.na: also «na»)
  - 2: violated — what; instead …     (in.marks.bad: also «bad»)
read at `stack post`, at `merge add` (when the DoD has its item `principles`) and by `tracks car check REF --from-pr`,
in the repo where the PR is open (`pr_where`: the project's, or one of `pr_repos` whose PR has the car's branch; a
one-PR review round reads its PR there too);
set by hand with `tracks car check REF N ok|n/a|bad --why «…» [--line «…»]` (the owner's word: it beats the PR's line
and the checker's, «by hand» in the history and the cell). A locomotive's PR (locomotive.py) gives its marks to every
car it pulls: a car's own part of the body (a heading that names its ref) with a section of its own gives that car's,
and a priority 1 principle it misses holds the PR too; else the PR's section is every car's (`split`).
The checker's marks (checks.py, `gates.principles_by: check`): a fresh agent's, filed on the car, never in the body;
under that rule the priority 1 gate counts them and the PR's lines give the score; each view shows both, side by side.
"""

import re

from . import checks, i18n
from .config import repo as config_repo
from .i18n import rx, t
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .modules.railway.cars.errors import StageError
from .modules.railway.cars.service import CarService
from .store import now_iso

MARKS = ("ok", "na", "bad")
MARK_LABELS = i18n.Labels("marks.mark", MARKS)
POINTS = {"ok": 1, "na": 0, "bad": -1}
RANK = {"bad": 0, "na": 1, "ok": 2}  # a number written twice: the worse mark counts


def hand():
    """The `by` of a mark set by hand, as it is written now (the run's language)."""
    return t("marks.hand")


def is_hand(by):
    """Whether a mark's `by` is «by hand», in any language (an old depot wrote it in Russian)."""
    return by is not None and i18n.matches(by, "marks.hand")


def section():
    """The PR body's section of the marks, as depot2 names it (any language's name is read: in.marks.section)."""
    return t("marks.section")


def format_line():
    """The lines of the section, by example."""
    return t("marks.format")


def legend():
    return t("marks.legend", section=section())


RE_SECTION = re.compile(r"(?i){}".format(rx("in.marks.section")))
RE_SUBLABEL = re.compile(r"(?i){}".format(rx("in.marks.sublabel")))  # a sub-heading inside the section, not its end
RE_222 = re.compile(r"^\s*{}\b".format(rx("in.marks.m222")))  # the sub-section of the checker's memory search
RE_222_SEARCHED = re.compile(r"^\s*[-*+]\s+(?:{})\s*:\s*(.*)$".format(rx("in.marks.m222_searched")), re.IGNORECASE)
RE_222_NONE = re.compile(r"^\s*[-*+]\s+(?:{})\b".format(rx("in.marks.m222_none")), re.IGNORECASE)
RE_BULLET = re.compile(r"^\s*[-*+]\s+\S")
RE_222_ITEM = re.compile(r"^\s*[-*+]\s+([0-9a-f]{6,40})\b\s*[:.)—\u2013-]?\s*(.*)$", re.IGNORECASE)
RE_HEAD = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
RE_BOLD = re.compile(r"^\s{0,3}\*\*(.+?)\*\*")
RE_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
# A principle's line, the one rule: the number (a «principle» word before it and an «a» after it may be), a note in
# parentheses that may follow it (`- 31 (a module): n/a`, read and set aside), the separator, the mark and its words.
RE_ITEM = re.compile(
    r"^\s*[-*+]\s+(?:{}\s+)?(\d+)((?:[a-z]|{})?)\b(?:\s*\([^()\n]*\))?\s*[:.)—\u2013-]?\s*(.*)$".format(
        rx("in.marks.principle"), rx("in.marks.suffix_a")
    ),
    re.IGNORECASE,
)
RE_MARK = re.compile(
    r"^({}|{}|{})(?![\w/])\s*[—\u2013:,.;-]*\s*(.*)$".format(rx("in.marks.na"), rx("in.marks.bad"), rx("in.marks.ok")),
    re.IGNORECASE,
)


class MarksError(ValueError):
    pass


def mark_of(word):
    w = " ".join(str(word or "").lower().split()).strip(".,;:!")
    for mark in MARKS:
        if i18n.is_word(w, "in.marks." + mark):
            return mark
    return None


def norm_label(n, suffix=""):
    s = (suffix or "").lower()
    return "%d%s" % (int(n), "a" if s and i18n.is_word(s, "in.marks.suffix_a") else s)  # noqa: UP031


def _clip(text, n=120):
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


# --- the PR's section ------------------------------------------------------------------------------------------


def parse(body, labels=None):
    """The section starts at a heading (or a bold label at a line's start) that names it and ends at the next heading of
    its level or higher (a bold label's: at the next heading or bold label); a heading or a bold label that names a
    a number but has no mark word is junk; any other line is ignored, and so is a code block. A note in parentheses
    after the number (`- 31 (a module): n/a — …`) is set aside: the line is the number's (RE_ITEM). labels: the numbers of
    the third check; a number not among them is `unknown`. A number written twice is a repeat: the worse mark counts.
    """
    out = {"found": False, "marks": {}, "junk": [], "repeats": [], "unknown": []}
    m222 = {"found": False, "searched": [], "none": False, "items": [], "junk": []}
    inside, level, fence, in222 = False, 0, False, False
    for no, line in enumerate((body or "").replace("\r\n", "\n").split("\n"), 1):
        if RE_FENCE.match(line):
            fence = not fence
            continue
        if fence:
            continue
        h = RE_HEAD.match(line)
        b = None if h else RE_BOLD.match(line)
        if h or b:
            title = h.group(2) if h else b.group(1)
            lv = len(h.group(1)) if h else 7
            in222 = False
            if RE_222.search(title):
                in222, m222["found"] = True, True
                if inside and (lv <= level or level == 7):
                    inside = False
            elif RE_SECTION.search(title):
                inside, level, out["found"] = True, lv, True
            elif inside and not RE_SUBLABEL.search(title) and (lv <= level or level == 7):
                inside = False
            continue
        if in222:
            if _read_222(m222, no, line):
                continue
            in222 = False  # a principle's line ends the sub-section: it is read below as a principle's
        if not inside:
            continue
        m = RE_ITEM.match(line.replace("**", "").replace("`", ""))
        if not m:
            continue
        label = norm_label(m.group(1), m.group(2))
        mk = RE_MARK.match(m.group(3).strip())
        if not mk:
            out["junk"].append([no, _clip(line.strip())])
            continue
        if labels is not None and label not in labels:
            if label not in out["unknown"]:
                out["unknown"].append(label)
            continue
        mark, text = mark_of(mk.group(1)), " ".join(mk.group(2).split()) or None
        old = out["marks"].get(label)
        if old is not None:
            if label not in out["repeats"]:
                out["repeats"].append(label)
            if RANK[mark] >= RANK[old["mark"]]:
                continue
        out["marks"][label] = {"mark": mark, "text": text, "line": no}
    out["m222"] = m222
    return out


def _read_222(m222, no, line):
    """A line of the sub-section «222 — …» (the checker's memory search): `- searched: «query», …`, `- no findings`,
    or `- <hash>: ok|violated|n/a — what the entry says and how the PR stands`. Returns False for a principle's line
    (`- N: …`: the sub-section is over), else True. A list line that is none of these is junk (the filing is refused);
    a line that is not a list line is ignored.
    """
    line = line.replace("**", "").replace("`", "")
    m = RE_222_SEARCHED.match(line)
    if m:
        found = [next(x for x in g if x) for g in re.findall(r"«([^»]+)»|\"([^\"]+)\"|“([^”]+)”", m.group(1))]
        qs = found or [q.strip() for q in m.group(1).split(",")]
        m222["searched"] += [q for q in qs if q]
        return True
    if RE_222_NONE.match(line):
        m222["none"] = True
        return True
    m = RE_222_ITEM.match(line)
    if not m:
        if RE_ITEM.match(line):
            return False
        if RE_BULLET.match(line):
            m222["junk"].append([no, _clip(line.strip())])
        return True
    mk = RE_MARK.match(m.group(2).strip())
    if not mk:
        m222["junk"].append([no, _clip(line.strip())])
        return True
    m222["items"].append(
        {"id": m.group(1).lower()[:8], "mark": mark_of(mk.group(1)), "text": " ".join(mk.group(2).split()) or None}
    )
    return True


def car_part(body, ref):
    """The part of a PR body under the first heading that names the car `ref` (a whole ref: tr-0001:3, not
    tr-0001:31), to the next heading of its level or higher; None when no heading names it.
    """
    rx_ = re.compile(r"(?<![\w:-])%s(?![\w-])" % re.escape(ref))  # noqa: UP031
    out, level, fence = None, 0, False
    for line in (body or "").replace("\r\n", "\n").split("\n"):
        if RE_FENCE.match(line):
            fence = not fence
        h = None if fence else RE_HEAD.match(line)
        if h and out is not None and len(h.group(1)) <= level:
            break
        if h and out is None and rx_.search(h.group(2)):
            out, level = [], len(h.group(1))
        if out is not None:
            out.append(line)
    return "\n".join(out) if out is not None else None


def coupling(state, cfg, ref):
    """(the locomotive's ref, the refs of the cars it pulls) when `ref` is a locomotive or a car it pulls; else
    (None, []).
    """
    if not ref:
        return None, []
    try:
        car, _ = holder(state, cfg, ref)
    except MarksError:
        return None, []
    c = car.car
    if c is None:
        return None, []
    if c.get("carries"):
        return car.car_ref, list(c["carries"])
    if c.get("in"):
        lt, lc = car.tracks.lead_of(c)
        if lc is not None:
            return "%s:%s" % (lt["id"], lc["n"]), list(lc.get("carries") or [])  # noqa: UP031
    return None, []


def from_pr(old, parsed, pr, at=None):
    """The marks after a read of PR `pr`: the hand marks stay, every other mark is the read's (a number the read has
    no line for loses the mark an earlier read gave).
    """
    at = at or now_iso()
    new = {k: dict(v) for k, v in (old or {}).items() if is_hand(v.get("by"))}
    for label, m in parsed["marks"].items():
        if label not in new:
            new[label] = {"mark": m["mark"], "text": m["text"], "by": f"PR #{pr}", "at": at}
    return new


def by_hand(old, label, mark, text=None, at=None, why=None):
    """A mark by hand (the owner's word, with its reason `why`): it beats the PR's line and the checker's."""
    new = {k: dict(v) for k, v in (old or {}).items()}
    why = " ".join(str(why or "").split()) or None
    new[label] = {
        "mark": mark,
        "text": " ".join(str(text or "").split()) or why,
        "by": hand(),
        "at": at or now_iso(),
    }
    if why:
        new[label]["why"] = why
    return new


# --- the verdict: the gates and the score ----------------------------------------------------------------------


def signed(n):
    return "+%d" % n if n > 0 else ("-%d" % -n if n < 0 else "0")  # noqa: UP031


def _mark(m):
    return m.get("mark") if m.get("mark") in MARKS else None


def evaluate(marks, plist, side=None):
    """The marks against the third check (plist: `Principles.check_list()`): every principle with its mark, the gate of
    priority 1 (passed: each has a line, none is bad), the score of priority 2 and what is not checked.
    side: the checker's (checks.side). Under its rule the priority 1 gate counts the check filed on the car (a hand
    mark still beats it) — none filed, a stale one, one that could not be checked, or a car still in its work (the
    stage «check» comes first) do not pass; the PR's lines give the score. A check under the author's rule is shown
    beside the lines. Each item has both sides (`author`, `checker`) and `differ` where they part.
    """
    marks, side = marks or {}, side or {}
    filed, rule = side.get("filed") or None, bool(side.get("rule"))
    cmarks = (filed or {}).get("marks") or {}
    counts_check = rule and filed is not None and side.get("stale") is not True and not side.get("error")
    names = {k: MARK_LABELS.get(k) for k in MARKS}  # once per verdict: a view evaluates every car
    names[None] = t("marks.unchecked")
    m222 = checker_222(filed, names)
    bad222 = [i["id"] for i in m222["items"] if i["mark"] == "bad"] if m222 and counts_check else []
    items, hands = [], set()
    for p in plist or ():
        m, c = marks.get(p["label"]) or {}, cmarks.get(p["label"]) or {}
        if m.get("by") is not None and is_hand(m["by"]):
            hands.add(p["label"])
        am, cm = _mark(m), _mark(c) if c else None
        own, mark = m, am
        if rule and p["priority"] == 1 and p["label"] not in hands:
            # (a mark that stood from the check before keeps the run that gave it: checks.stand)
            own = dict({"at": filed.get("at")}, **c, by=c.get("agent") or filed["agent"]) if counts_check and cm else {}
            mark = cm if own else None
        items.append(
            dict(
                p,
                mark=mark,
                mark_ru=names[mark],
                text=own.get("text"),
                by=own.get("by"),
                at=own.get("at"),
                why=own.get("why"),
                author=am,
                author_ru=names[am],
                author_text=m.get("text"),
                author_by=m.get("by"),
                checker=cm,
                checker_ru=names[cm],
                checker_text=c.get("text"),
                differ=filed is not None and (cm is not None or p["priority"] == 1) and am != cm,
            )
        )
    p1 = [i for i in items if i["priority"] == 1]
    p2 = [i for i in items if i["priority"] != 1]
    missing = [i["label"] for i in p1 if i["mark"] is None]
    bad = [i["label"] for i in p1 if i["mark"] == "bad"]
    why = []
    if rule and p1:
        if side.get("stage") in stage_lifecycle.WORK:
            why.append(t("marks.gate_check_stage", check=stage_labels.stage_name("check")))
        if filed is None:
            why.append(t("marks.gate_no_check"))
        elif side.get("error"):
            why.append(t("marks.gate_check_unread", id=filed["agent"], error=side["error"]))
        elif side.get("stale"):
            why.append(
                t(
                    "marks.gate_stale",
                    id=filed["agent"],
                    head=str(filed.get("head") or "?")[:7],
                    now=str((side.get("now") or {}).get("head") or "?")[:7],
                )
            )
    counts = {k: len([i for i in p2 if i["mark"] == k]) for k in MARKS}
    counts["none"] = len([i for i in p2 if i["mark"] is None])
    v = {
        "listed": bool(items),
        "read": any(i["mark"] or i["author"] or i["checker"] for i in items),
        "by": "check" if rule else "author",
        "check": None
        if filed is None
        else {
            "agent": filed.get("agent"),
            "run": filed.get("run"),
            "at": filed.get("at"),
            "pr": filed.get("pr"),
            "head": filed.get("head"),
            "changes": filed.get("changes"),
            "stale": side.get("stale"),
            "counts": rule,
        },
        "gate": {
            "passed": not missing and not bad and not why and not bad222,
            "missing": missing,
            "bad": bad,
            "bad222": bad222,
            "why": why,
            "of": [i["label"] for i in p1],
        },
        "score": counts["ok"] - counts["bad"],
        "max": len(p2),
        "counts": counts,
        "unchecked": [i["label"] for i in p2 if i["mark"] is None],
        "items": items,
        "m222": m222,
        "hand": [i["label"] for i in items if i["label"] in hands],
        "differ": [i["label"] for i in items if i["differ"]],
        "sources": sorted(
            {i["author_by"] for i in items if i["author_by"] and i["label"] not in hands}
            | ({filed["agent"]} if filed is not None and filed.get("agent") else set())
        ),
    }
    v["passed"] = v["gate"]["passed"]
    v["unmet"] = [] if v["passed"] else ["; ".join(gate_parts(v))]
    v["text"] = text(v)
    v["cell"] = cell(v)
    v["check_text"] = check_line(v) if two_sides(v) else None
    return v


def checker_222(filed, names=None):
    """The checker's sub-section «222» as filed (`m222` of the check), with its words for the views; None when none was
    filed (a check from before the day `gates.mem222_since`). It counts at the gate beside priority 1 (evaluate).
    """
    m = (filed or {}).get("m222")
    if not m:
        return None
    names = names or {k: MARK_LABELS.get(k) for k in MARKS}
    return {
        "searched": list(m.get("searched") or ()),
        "none": bool(m.get("none")),
        "items": [dict(i, mark_ru=names.get(i.get("mark"))) for i in m.get("items") or ()],
    }


def lines_222(m):
    """The sub-section «222» in words, one line each (`car show`, `tracks car check`): what was searched, then each
    entry with its verdict, or that nothing was found.
    """
    if not m:
        return []
    L = [t("marks.m222_searched", queries="; ".join(m["searched"]) or "—")]
    if not m["items"]:
        L.append(t("marks.m222_none"))
    for i in m["items"]:
        L.append("- {}: {}{}".format(i["id"], i["mark_ru"], " — " + _clip(i["text"], 160) if i.get("text") else ""))
    return L


def gate_parts(v):
    """What holds the gate of priority 1: why the check does not count (`why`), else the principles with no line; and
    the «violated» ones.
    """
    g = v["gate"]
    out = list(g.get("why") or ())
    if g["missing"] and not out:
        out.append(t("marks.gate_missing", labels=", ".join(g["missing"])))
    if g["bad"]:
        out.append(t("marks.gate_bad", labels=", ".join(g["bad"])))
    if g.get("bad222"):
        out.append(t("marks.gate_222", ids=", ".join(g["bad222"])))
    return out


def by_check_ru(v):
    """« (the check ag-NNNN)» after the gates' word when the checker's marks count for them, else ""."""
    c = v.get("check")
    return t("marks.by_check", id=c["agent"]) if v.get("by") == "check" and c else ""


def gate_ru(v):
    if v["gate"]["passed"]:
        return t("marks.gate_passed") + by_check_ru(v)
    return t("marks.gate_failed", parts="; ".join(gate_parts(v)))


def score_ru(v, full=True, bare=False):
    """The score: «score +2 of 5 (…)»; bare: without its first word (after a label that says it)."""
    s = t("marks.score_bare" if bare else "marks.score", score=signed(v["score"]), max=v["max"])
    c = v["counts"]
    if full and v["max"]:
        s += t("marks.score_counts", ok=c["ok"], na=c["na"], bad=c["bad"])
    if v["unchecked"]:
        s += (
            t("marks.score_unchecked", labels=", ".join(v["unchecked"]))
            if full
            else t("marks.score_unchecked_n", n=len(v["unchecked"]))
        )
    return s


def text(v):
    if not v["listed"]:
        return t("marks.text_not_needed")
    if not v["read"] and v["by"] != "check":
        return t("marks.text_not_read", section=section())
    return f"{gate_ru(v)} · {score_ru(v)}"


def cell(v):
    """The verdict in one cell (a board's card, the stack's lines): the gates, the score, the marks by hand."""
    if not v["listed"]:
        return t("marks.cell_not_needed")
    if not v["read"] and v["by"] != "check":
        return t("marks.unchecked")
    hand = t("marks.cell_hand", labels=", ".join(v["hand"])) if v["hand"] else ""
    return f"{gate_ru(v)}, {score_ru(v, full=False)}{hand}"


def compact(v):
    """The verdict without its items, for a car's row, a slot and a board card (None: nothing to check)."""
    if v is None or not v["listed"]:
        return None
    return {
        "read": v["read"],
        "passed": v["gate"]["passed"],
        "missing": v["gate"]["missing"],
        "bad": v["gate"]["bad"],
        "bad222": v["gate"].get("bad222") or [],
        "score": v["score"],
        "max": v["max"],
        "counts": v["counts"],
        "unchecked": v["unchecked"],
        "cell": v["cell"],
        "by": v["by"],
        "check": v["check"],
        "hand": v["hand"],
        "differ": v["differ"],
        "check_text": v["check_text"],
    }


def two_sides(v):
    """Whether a view shows the author's and the checker's marks side by side: the checker's rule, or a check filed."""
    return v.get("by") == "check" or v.get("check") is not None


def check_line(v):
    """Who checked, when, on which head, and whether it counts (`car show`, `tracks car check`)."""
    c = v.get("check")
    if c is None:
        return t("marks.check_none", check=stage_labels.stage_name("check"))
    state = (
        t("marks.check_state_stale")
        if c.get("stale")
        else t("marks.check_state_counts")
        if c.get("counts")
        else t("marks.check_state_beside")
    )
    return t(
        "marks.check_line",
        id=c["agent"],
        at=str(c.get("at") or "?")[:16].replace("T", " "),
        pr=c.get("pr"),
        head=str(c.get("head") or "?")[:7],
        state=state,
    )


def _side_cell(mark_ru, text_, by=None):
    s = mark_ru + (" — " + text_ if text_ else "")
    return _cell(s + (f" ({by})" if by else ""))


def md(ref, v, heading=True):
    """`tracks car check REF`: the verdict, then every principle with its mark, its line and where it came from; with
    a check (or under its rule) the author's and the checker's side by side, «≠» where they part.
    """
    L = [t("marks.md_heading", ref=ref), ""] if heading else []
    if not v["listed"]:
        L.append(t("marks.md_empty"))
        return "\n".join(L) + "\n"
    two = two_sides(v)
    L.append(
        t("marks.md_gates_passed")
        if v["gate"]["passed"]
        else t("marks.md_gates_failed", parts="; ".join(gate_parts(v)))
    )
    if two:
        L.append(t("marks.md_by_" + v["by"]))
        L.append(check_line(v))
    L.append(t("marks.md_score", score=score_ru(v, bare=True)))
    src = list(v["sources"]) + ([t("marks.md_hand", labels=", ".join(v["hand"]))] if v["hand"] else [])
    L.append(t("marks.md_sources", sources="; ".join(src) if src else t("marks.md_no_marks")))
    L.append("")
    if two:
        L.append(t("marks.md_header_two"))
        L.append("|---|---|---|---|---|---|")
    else:
        L.append(t("marks.md_header"))
        L.append("|---|---|---|---|---|")
    for i in v["items"]:
        pri = t("marks.md_priority_1") if i["priority"] == 1 else t("marks.md_priority_2")
        head = "| {}. {} | {} | ".format(i["label"], _cell(i["title"]), pri)
        if two:
            L.append(
                head
                + " | ".join(
                    (
                        _side_cell(i["author_ru"], i["author_text"], i["author_by"]),
                        _side_cell(i["checker_ru"], i["checker_text"]),
                        _side_cell(i["mark_ru"], None, i["by"]),
                        "≠" if i["differ"] else "",
                    )
                )
                + " |"
            )
        else:
            L.append(head + "{} | {} | {} |".format(i["mark_ru"], _cell(i["text"] or "—"), _cell(i["by"] or "—")))
    if v["differ"]:
        L.append("")
        L.append(t("marks.md_differ", labels=", ".join(v["differ"])))
    if v.get("m222"):
        L += ["", t("marks.m222_head"), *lines_222(v["m222"])]
    L.append("")
    L.append(legend())
    return "\n".join(L) + "\n"


def _cell(x):
    return " ".join(str(x or "—").split()).replace("|", "/")


def lines(v, title=None):
    """`car show`: the verdict and the principles with a mark or a gate's missing line, one line each; with a check
    (or under its rule) who checked and, on each line, the author's and the checker's marks, «≠» where they part.
    """
    L = ["{}: {}.".format(title or t("marks.title"), v["text"])]
    two = two_sides(v)
    if two:
        L.append(check_line(v))
    if v["read"]:
        for i in v["items"]:
            if i["mark"] or i["priority"] == 1 or i["author"] or i["checker"]:
                L.append(
                    "- {} ({}) {} — {}{}{}{}".format(
                        i["label"],
                        t("marks.kind_gate") if i["priority"] == 1 else t("marks.kind_score"),
                        _clip(i["title"], 50),
                        i["mark_ru"],
                        ": " + _clip(i["text"], 100) if i["text"] else "",
                        " ({})".format(i["by"]) if i["by"] else "",
                        t("marks.line_two", author=i["author_ru"], checker=i["checker_ru"])
                        + (" ≠" if i["differ"] else "")
                        if two
                        else "",
                    )
                )
    if v.get("m222"):
        L.append(t("marks.m222_head") + ":")
        L += ["  " + x for x in lines_222(v["m222"])]
    return L


# --- where the marks live, the reading and the saving ----------------------------------------------------------


def plist(state, cfg=None):
    from .principles import Principles

    return Principles(state, cfg).check_list()


def wanted(cfg):
    """The DoD checks the principles (`gates.dod` has `principles`): `stack post` and `merge add` read the PR."""
    from .gates import dod_items

    return "principles" in dod_items(cfg)


def holder(state, cfg, ref):
    """(the CarService, the record whose `marks` these are): the track's car, else the stack object."""

    from .stack import StackError
    from .tracks import TrackError

    try:
        car = CarService(state, cfg, ref)
    except (StageError, TrackError, StackError) as e:
        raise MarksError(str(e))  # noqa: B904
    rec = car.car if car.car is not None else car.obj
    if rec is None:
        raise MarksError(t("marks.holder_none", ref=ref))
    return car, rec


def of(rec, pl, side=None):
    """The verdict on a record's marks (a track's car, a stack object); side: the checker's (checks.side)."""
    return evaluate((rec or {}).get("marks"), pl, side)


def of_car(cfg, rec, pl, recs=None, stage=None):
    """The verdict as a view shows it, with no read of the PR: the record's marks and its checker's side by its stage
    (recs: the car's records, for the day it was handed in; stage: its stage, else the record's own).
    """
    from . import checks

    return evaluate(
        (rec or {}).get("marks"), pl, checks.side(cfg, recs or [rec or {}], stage or (rec or {}).get("stage"), rec)
    )


def pr_repos(cfg):
    """The repos a car's PR may be open in: the project's (`repo`) first, then `pr_repos`."""
    own = config_repo(cfg)
    return [own] + [r for r in cfg.get("pr_repos") or () if r != own]


def pr_where(cfg, view, branches=()):
    """Where a PR is open → (the repo, its view, None), or (the project's, None, the first error) when none could be
    read. The project's (`repo`), unless its PR has a head none of `branches` names — then the first of `pr_repos`
    whose PR has one of them (none has: the project's, as with no branch). view(repo) reads the PR there (`gh pr view N
    -R REPO --json …,headRefName`) → (its view, None) or (None, why it could not). One rule for the marks (pr_body)
    and a one-PR review round (bundle).
    """
    repos, want = pr_repos(cfg), [b for b in branches if b]
    own, error = None, None
    for repo in repos if want else repos[:1]:
        d, why = view(repo)
        if d is None:
            error = error if error is not None else why
            continue
        if repo == repos[0]:
            own = d
        if not want or d.get("headRefName") in want:
            return repo, d, None
    return repos[0], own, None if own is not None else error


def pr_branches(state, cfg, n):
    """The branches of the cars whose PR is N (a track's car, a stack object, one that left): the heads PR N has
    where it is open (pr_where), for a reader that has the number alone.
    """
    from .stack import Stack
    from .tracks import Tracks

    stk = Stack(state, cfg)
    recs = [c for trk in Tracks(state, cfg).data["tracks"] for c in trk["cars"]]
    recs += stk.objects() + [h.get("obj") or {} for h in stk.history()]
    return list(dict.fromkeys(r["branch"] for r in recs if r.get("branch") and str(r.get("pr")) == str(n)))


def kept_repo(recs, n):
    """Where PR N is open when a record keeps it (`pr_repo`, set with that number from the PR's URL: stack.put_pr), or
    None: found as before (pr_where). recs: the car's records (CarService.recs), its locomotive's after them.
    """
    return next((r["pr_repo"] for r in recs if r and r.get("pr_repo") and str(r.get("pr")) == str(n)), None)


def pr_view(state, cfg, n, branch=None, repo=None):
    """(the repo, the view) of PR N where it is open: in `repo` when a record keeps it (kept_repo), else pr_where, by
    the car's `branch`: its body, head branch and head SHA. MarksError when it cannot be read there (a kept repo), or
    the project's cannot be read and no other fits.
    """
    from .merge import MergeError, Rider

    rider = Rider(state, cfg)

    def view(repo):
        try:
            return rider.gh_json("pr", "view", str(n), "-R", repo, "--json", "body,headRefName,headRefOid") or {}, None
        except MergeError as e:
            return None, e

    if repo is not None:
        d, error = view(repo)
    else:
        repo, d, error = pr_where(cfg, view, [branch])
    if d is None:
        raise MarksError(t("marks.pr_unread", n=n, error=error))
    return repo, d


def pr_body(state, cfg, n, branch=None):
    """The body of PR N in the repo where it is open (pr_view)."""
    return str(pr_view(state, cfg, n, branch)[1].get("body") or "")


def split(state, cfg, ref, body, labels):
    """A body (a PR's, a checker's file) read for the car `ref`: (its parse, {a car it pulls: (its parse, own)} when
    `ref` is a locomotive, else {}). Each car it pulls reads its own part of the body (a heading that names it) when
    that has a section of its own (own), else the body's section — the body without those parts; a pulled car its own
    part, the same way.
    """
    body = (body or "").replace("\r\n", "\n")
    lead, cars = coupling(state, cfg, ref)
    own = {}
    for r in cars:
        part = car_part(body, r)
        if part and parse(part, labels)["found"]:
            own[r] = part
    rest = body
    for part in own.values():
        rest = rest.replace(part, "", 1)
    me = holder(state, cfg, ref)[0].car_ref if lead else None
    mine = parse(own.get(me, rest), labels)
    carried = {}
    if lead is not None and me == lead:
        for r in cars:
            carried[r] = (parse(own[r], labels) if r in own else mine, r in own)
    return mine, carried


def parsed_lines(p, head):
    """A parse's lines under its head line: the lines it could not read, the numbers written twice, the ones not in
    the third check.
    """
    L = [head]
    for no, junk in p["junk"]:
        L.append(t("marks.read_junk", no=no, line=junk, format=format_line()))
    if p["repeats"]:
        L.append(t("marks.read_repeats", labels=", ".join(p["repeats"])))
    if p["unknown"]:
        L.append(t("marks.read_unknown", labels=", ".join(p["unknown"])))
    return L


class Reading:
    """One command's reading of a car's PR: the marks it has, the PR's section read into them (saved by `save`), and
    the verdict. ref: the car (tr-NNNN:N) or the stack object (st-NNNN), None for a PR with neither (its verdict only);
    body: the PR's body when the caller has it, else read with gh; fetch=False: no read (the marks as they are).
    """

    def __init__(self, state, cfg, ref, pr=None, body=None, fetch=True, pl=None, head=None, repo=None) -> None:
        self.state, self.cfg, self.ref, self.pr = state, cfg, ref, pr
        self.plist = plist(state, cfg) if pl is None else pl
        self.old = dict(holder(state, cfg, ref)[1].get("marks") or {}) if ref else {}
        self.parsed, self.error = None, None
        self.carried: list = []  # a locomotive's: [{ref, old, new, own, verdict}] for every car it pulls (locomotive.py)
        self.at = now_iso()
        self.repo, self.head = repo, head  # where the PR is open and its head, when read (checks.staleness)
        if self.repo is None and ref and pr:
            self.repo = self.kept_repo()  # a record keeps it: read there, never guessed
        if fetch and self.plist and pr:
            if body is None:
                try:
                    self.repo, d = pr_view(state, cfg, pr, self.branch(), self.repo)
                    body, self.head = str(d.get("body") or ""), d.get("headRefOid")
                except MarksError as e:
                    self.error = str(e)
            if body is not None:
                self._read(body)
        self.new = from_pr(self.old, self.parsed, pr, self.at) if self.parsed is not None else self.old
        self.side = self._side(ref, fetch) if ref and self.plist else None
        self.verdict = evaluate(self.new, self.plist, self.side)
        for x in self.carried:
            xcar, xrec = holder(state, cfg, x["ref"])
            x["side"] = dict(
                checks.side(cfg, xcar.recs(), xcar.stage(), xrec),
                **{k: self.side[k] for k in ("stale", "now", "error")} if self.side else {},
            )
            x["verdict"] = evaluate(x["new"], self.plist, x["side"])
        for x in self.carried:  # a car's own section that misses a gate holds the locomotive's PR too
            if x["own"] and x["verdict"]["unmet"]:
                self.verdict["unmet"] = self.verdict["unmet"] + [
                    "%s: %s" % (x["ref"], u)  # noqa: UP031
                    for u in x["verdict"]["unmet"]
                ]

    def _side(self, ref, fetch):
        """The checker's side of the car (checks.side); at a gate (a read of the PR), under the rule with a check
        filed, whether that check is stale against the PR now.
        """
        car, rec = holder(self.state, self.cfg, ref)
        side = checks.side(self.cfg, car.recs(), car.stage(), rec)
        if fetch and self.pr and side["rule"] and side["filed"]:
            stale, now, error = checks.staleness(
                self.state, self.cfg, self.pr, side["filed"], self.branch(), self.repo, self.head
            )
            side.update(stale=stale, now=now, error=error)
        return side

    def kept_repo(self):
        """Where the car's PR is open when a record keeps it (kept_repo): its own records', else its locomotive's."""
        car = holder(self.state, self.cfg, self.ref)[0]
        lead = car.tracks.lead_of(car.car)[1] if car.car is not None and car.car.get("in") else None
        return kept_repo([*car.recs(), lead], self.pr)

    def branch(self):
        """The car's branch (its record's, else its stack object's): the head its PR has, wherever it is open."""
        if not self.ref:
            return None
        car = holder(self.state, self.cfg, self.ref)[0]
        return next((r["branch"] for r in car.recs() if r.get("branch")), None)

    def _read(self, body):
        """The PR's section into the marks; a locomotive's PR: each car it pulls from its own part of the body when
        that has a section of its own, else from the PR's section (split).
        """
        self.parsed, carried = split(self.state, self.cfg, self.ref, body, {p["label"] for p in self.plist})
        for r, (p, own) in carried.items():
            old = dict(holder(self.state, self.cfg, r)[1].get("marks") or {})
            new = from_pr(old, p, self.pr, self.at)
            self.carried.append({"ref": r, "old": old, "new": new, "own": own, "parsed": p})

    @property
    def changed(self):
        return self.new != self.old

    def lines(self):
        """What the reading says: what the PR's section gave, what it could not read, and the verdict."""
        who = self.ref or (f"PR #{self.pr}")
        if not self.plist:
            return []
        L = []
        if self.error:
            L.append(t("marks.read_error", error=self.error))
        elif self.parsed is not None and not self.parsed["found"]:
            L.append(t("marks.read_no_section", pr=self.pr, section=section(), format=format_line()))
        elif self.parsed is not None:
            ms = [m["mark"] for m in self.parsed["marks"].values()]
            L += parsed_lines(
                self.parsed,
                t(
                    "marks.read_lines",
                    pr=self.pr,
                    section=section(),
                    n=len(ms),
                    ok=ms.count("ok"),
                    na=ms.count("na"),
                    bad=ms.count("bad"),
                ),
            )
            kept = [k for k in self.new if is_hand(self.new[k].get("by")) and k in self.parsed["marks"]]
            if kept:
                L.append(t("marks.read_hand_kept", labels=", ".join(sorted(kept))))
        L.append("%s: %s" % (who, self.verdict["text"]))  # noqa: UP031
        for x in self.carried:
            L.append(
                t(
                    "marks.read_carried_own" if x["own"] else "marks.read_carried",
                    ref=x["ref"],
                    text=x["verdict"]["text"],
                )
            )
        return L

    def row(self):
        """The history row's fields for this reading."""
        p = self.parsed or {}
        return {
            "pr": self.pr,
            "found": p.get("found") if self.parsed is not None else None,
            "junk": p.get("junk") or None,
            "repeats": p.get("repeats") or None,
            "unknown": p.get("unknown") or None,
            "error": self.error,
            "score": self.verdict["score"],
            "passed": self.verdict["gate"]["passed"],
        }

    def save(self, by):
        """Write the new marks on the car (or the object), read fresh from the disk; nothing when they did not change
        (or there is no car or object to hold them). → whether it wrote.
        """
        wrote = False
        for x in self.carried:  # the cars a locomotive pulls: their marks from its PR
            if x["new"] != x["old"]:
                save(
                    self.state,
                    self.cfg,
                    x["ref"],
                    x["new"],
                    by=by,
                    pr=self.pr,
                    own=x["own"] or None,
                    score=x["verdict"]["score"],
                    passed=x["verdict"]["gate"]["passed"],
                )
                wrote = True
        if not self.ref or not self.changed:
            return wrote
        save(self.state, self.cfg, self.ref, self.new, by=by, **self.row())
        return True


def save(state, cfg, ref, new, by, **row):
    """The marks on the car's record (or its stack object's), with its history row."""
    car, rec = holder(state, cfg, ref)
    rec["marks"] = new
    car._save_rec("marks", marks=new, by=by, **{k: v for k, v in row.items() if v is not None})
    return rec
