"""The car's marks by the principles: priority 1 principles are gates, the others give the car a score.

The source: the section «Principles check» of the car's PR body (marks.section, read in every language), one line per
principle of the third check (`depot2 principles checks`):
  - 4: ok — how it is done            (the words in.marks.ok)
  - 7: n/a                            (in.marks.na: also «na»)
  - 2: violated — what; instead …     (in.marks.bad: also «bad»)
read at `stack post`, at `merge add` (when the DoD has its item `principles`) and by `tracks car check REF --from-pr`,
in the repo where the PR is open (`pr_where`: the project's, or one of `pr_repos` whose PR has the car's branch; a
one-PR review round reads its PR there too);
set by hand with `tracks car check REF N ok|n/a|bad [--line «…»]`. A locomotive's PR (locomotive.py) gives its marks to
every car it pulls: a car's own part of the body (a heading that names its ref) with a section of its own gives that
car's, and a priority 1 principle it misses holds the PR too; else the PR's section is every car's.
"""

import re

from . import i18n
from .config import repo as config_repo
from .i18n import rx, t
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
RE_HEAD = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
RE_BOLD = re.compile(r"^\s{0,3}\*\*(.+?)\*\*")
RE_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
RE_ITEM = re.compile(
    r"^\s*[-*+]\s+(?:{}\s+)?(\d+)((?:[a-z]|{})?)\b\s*[:.)—\u2013-]?\s*(.*)$".format(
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
    a number but has no mark word is junk; any other line is ignored, and so is a code block. labels: the numbers of
    the third check; a number not among them is `unknown`. A number written twice is a repeat: the worse mark counts.
    """
    out = {"found": False, "marks": {}, "junk": [], "repeats": [], "unknown": []}
    inside, level, fence = False, 0, False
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
            if RE_SECTION.search(title):
                inside, level, out["found"] = True, lv, True
            elif inside and not RE_SUBLABEL.search(title) and (lv <= level or level == 7):
                inside = False
            continue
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
    return out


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


def by_hand(old, label, mark, text=None, at=None):
    new = {k: dict(v) for k, v in (old or {}).items()}
    new[label] = {"mark": mark, "text": " ".join(str(text or "").split()) or None, "by": hand(), "at": at or now_iso()}
    return new


# --- the verdict: the gates and the score ----------------------------------------------------------------------


def signed(n):
    return "+%d" % n if n > 0 else ("-%d" % -n if n < 0 else "0")  # noqa: UP031


def evaluate(marks, plist):
    """The marks against the third check (plist: `Principles.check_list()`): every principle with its mark, the gate of
    priority 1 (passed: each has a line, none is bad), the score of priority 2 and what is not checked.
    """
    marks = marks or {}
    items = []
    for p in plist or ():
        m = marks.get(p["label"]) or {}
        mark = m.get("mark") if m.get("mark") in MARKS else None
        items.append(
            dict(
                p,
                mark=mark,
                mark_ru=MARK_LABELS.get(mark) or t("marks.unchecked"),
                text=m.get("text"),
                by=m.get("by"),
                at=m.get("at"),
            )
        )
    p1 = [i for i in items if i["priority"] == 1]
    p2 = [i for i in items if i["priority"] != 1]
    missing = [i["label"] for i in p1 if i["mark"] is None]
    bad = [i["label"] for i in p1 if i["mark"] == "bad"]
    counts = {k: len([i for i in p2 if i["mark"] == k]) for k in MARKS}
    counts["none"] = len([i for i in p2 if i["mark"] is None])
    v = {
        "listed": bool(items),
        "read": any(i["mark"] for i in items),
        "gate": {"passed": not missing and not bad, "missing": missing, "bad": bad, "of": [i["label"] for i in p1]},
        "score": counts["ok"] - counts["bad"],
        "max": len(p2),
        "counts": counts,
        "unchecked": [i["label"] for i in p2 if i["mark"] is None],
        "items": items,
        "hand": [i["label"] for i in items if is_hand(i["by"])],
        "sources": sorted({i["by"] for i in items if i["by"] and not is_hand(i["by"])}),
    }
    v["passed"] = v["gate"]["passed"]
    v["unmet"] = [] if v["passed"] else ["; ".join(gate_parts(v))]
    v["text"] = text(v)
    v["cell"] = cell(v)
    return v


def gate_parts(v):
    g = v["gate"]
    return ([t("marks.gate_missing", labels=", ".join(g["missing"]))] if g["missing"] else []) + (
        [t("marks.gate_bad", labels=", ".join(g["bad"]))] if g["bad"] else []
    )


def gate_ru(v):
    return t("marks.gate_passed") if v["gate"]["passed"] else t("marks.gate_failed", parts="; ".join(gate_parts(v)))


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
    if not v["read"]:
        return t("marks.text_not_read", section=section())
    return f"{gate_ru(v)} · {score_ru(v)}"


def cell(v):
    if not v["listed"]:
        return t("marks.cell_not_needed")
    if not v["read"]:
        return t("marks.unchecked")
    return f"{gate_ru(v)}, {score_ru(v, full=False)}"


def compact(v):
    """The verdict without its items, for a car's row, a slot and a board card (None: nothing to check)."""
    if v is None or not v["listed"]:
        return None
    return {
        "read": v["read"],
        "passed": v["gate"]["passed"],
        "missing": v["gate"]["missing"],
        "bad": v["gate"]["bad"],
        "score": v["score"],
        "max": v["max"],
        "counts": v["counts"],
        "unchecked": v["unchecked"],
        "cell": v["cell"],
    }


def md(ref, v, heading=True):
    """`tracks car check REF`: the verdict, then every principle with its mark, its line and where it came from."""
    L = [t("marks.md_heading", ref=ref), ""] if heading else []
    if not v["listed"]:
        L.append(t("marks.md_empty"))
        return "\n".join(L) + "\n"
    L.append(
        t("marks.md_gates_passed")
        if v["gate"]["passed"]
        else t("marks.md_gates_failed", parts="; ".join(gate_parts(v)))
    )
    L.append(t("marks.md_score", score=score_ru(v, bare=True)))
    src = list(v["sources"]) + ([t("marks.md_hand", labels=", ".join(v["hand"]))] if v["hand"] else [])
    L.append(t("marks.md_sources", sources="; ".join(src) if src else t("marks.md_no_marks")))
    L.append("")
    L.append(t("marks.md_header"))
    L.append("|---|---|---|---|---|")
    for i in v["items"]:
        L.append(
            "| {}. {} | {} | {} | {} | {} |".format(
                i["label"],
                _cell(i["title"]),
                t("marks.md_priority_1") if i["priority"] == 1 else t("marks.md_priority_2"),
                i["mark_ru"],
                _cell(i["text"] or "—"),
                _cell(i["by"] or "—"),
            )
        )
    L.append("")
    L.append(legend())
    return "\n".join(L) + "\n"


def _cell(x):
    return " ".join(str(x or "—").split()).replace("|", "/")


def lines(v, title=None):
    """`car show`: the verdict and the principles with a mark or a gate's missing line, one line each."""
    L = ["{}: {}.".format(title or t("marks.title"), v["text"])]
    if v["read"]:
        for i in v["items"]:
            if i["mark"] or i["priority"] == 1:
                L.append(
                    "- {} ({}) {} — {}{}{}".format(
                        i["label"],
                        t("marks.kind_gate") if i["priority"] == 1 else t("marks.kind_score"),
                        _clip(i["title"], 50),
                        i["mark_ru"],
                        ": " + _clip(i["text"], 100) if i["text"] else "",
                        " ({})".format(i["by"]) if i["by"] else "",
                    )
                )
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


def of(rec, pl):
    """The verdict on a record's marks (a track's car, a stack object)."""
    return evaluate((rec or {}).get("marks"), pl)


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


def pr_body(state, cfg, n, branch=None):
    """The body of PR N in the repo where it is open (pr_where, by the car's `branch`). MarksError when the project's
    cannot be read and no other fits.
    """
    from .merge import MergeError, Rider

    rider = Rider(state, cfg)

    def view(repo):
        try:
            return rider.gh_json("pr", "view", str(n), "-R", repo, "--json", "body,headRefName") or {}, None
        except MergeError as e:
            return None, e

    _, d, error = pr_where(cfg, view, [branch])
    if d is None:
        raise MarksError(t("marks.pr_unread", n=n, error=error))
    return str(d.get("body") or "")


class Reading:
    """One command's reading of a car's PR: the marks it has, the PR's section read into them (saved by `save`), and
    the verdict. ref: the car (tr-NNNN:N) or the stack object (st-NNNN), None for a PR with neither (its verdict only);
    body: the PR's body when the caller has it, else read with gh; fetch=False: no read (the marks as they are).
    """

    def __init__(self, state, cfg, ref, pr=None, body=None, fetch=True, pl=None) -> None:
        self.state, self.cfg, self.ref, self.pr = state, cfg, ref, pr
        self.plist = plist(state, cfg) if pl is None else pl
        self.old = dict(holder(state, cfg, ref)[1].get("marks") or {}) if ref else {}
        self.parsed, self.error = None, None
        self.carried: list = []  # a locomotive's: [{ref, old, new, own, verdict}] for every car it pulls (locomotive.py)
        self.at = now_iso()
        if fetch and self.plist and pr:
            if body is None:
                try:
                    body = pr_body(state, cfg, pr, self.branch())
                except MarksError as e:
                    self.error = str(e)
            if body is not None:
                self._read(body)
        self.new = from_pr(self.old, self.parsed, pr, self.at) if self.parsed is not None else self.old
        self.verdict = evaluate(self.new, self.plist)
        for x in self.carried:  # a car's own section that misses a gate holds the locomotive's PR too
            if x["own"] and x["verdict"]["unmet"]:
                self.verdict["unmet"] = self.verdict["unmet"] + [
                    "%s: %s" % (x["ref"], u)  # noqa: UP031
                    for u in x["verdict"]["unmet"]
                ]

    def branch(self):
        """The car's branch (its record's, else its stack object's): the head its PR has, wherever it is open."""
        if not self.ref:
            return None
        car = holder(self.state, self.cfg, self.ref)[0]
        return next((r["branch"] for r in car.recs() if r.get("branch")), None)

    def _read(self, body):
        """The PR's section into the marks; a locomotive's PR: each car it pulls from its own part of the body when
        that has a section of its own, else from the PR's section (the body without those parts).
        """
        labels = {p["label"] for p in self.plist}
        body = body.replace("\r\n", "\n")
        lead, cars = coupling(self.state, self.cfg, self.ref)
        own = {}
        for r in cars:
            part = car_part(body, r)
            if part and parse(part, labels)["found"]:
                own[r] = part
        rest = body
        for part in own.values():
            rest = rest.replace(part, "", 1)
        me = holder(self.state, self.cfg, self.ref)[0].car_ref if lead else None
        self.parsed = parse(own.get(me, rest), labels)
        if lead is None or me != lead:
            return
        for r in cars:
            p = parse(own[r], labels) if r in own else self.parsed
            old = dict(holder(self.state, self.cfg, r)[1].get("marks") or {})
            new = from_pr(old, p, self.pr, self.at)
            self.carried.append(
                {"ref": r, "old": old, "new": new, "own": r in own, "parsed": p, "verdict": evaluate(new, self.plist)}
            )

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
            L.append(
                t(
                    "marks.read_lines",
                    pr=self.pr,
                    section=section(),
                    n=len(ms),
                    ok=ms.count("ok"),
                    na=ms.count("na"),
                    bad=ms.count("bad"),
                )
            )
            for no, junk in self.parsed["junk"]:
                L.append(t("marks.read_junk", no=no, line=junk, format=format_line()))
            if self.parsed["repeats"]:
                L.append(t("marks.read_repeats", labels=", ".join(self.parsed["repeats"])))
            if self.parsed["unknown"]:
                L.append(t("marks.read_unknown", labels=", ".join(self.parsed["unknown"])))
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
    car, rec = holder(state, cfg, ref)
    rec["marks"] = new
    car._save_rec("marks", marks=new, by=by, **{k: v for k, v in row.items() if v is not None})
    return rec
