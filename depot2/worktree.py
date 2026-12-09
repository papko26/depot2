"""A run's worktree: `agents start` (and `agents role` on its locomotive) of a build or a mergefix makes the car's
worktree, with links to the main clone's dependency folders.

Config `agents.worktree` (null: off, the runs make their own): {"links": [{"dir": a folder of the main clone that
holds its dependencies (node_modules, .venv), "lockfile": the file they are installed from, or null}]}. The worktree
is <merge.worktrees>/<the car's branch>, where the merge queue looks for it, made from merge.clone: the branch as the
clone has it, else as merge.remote has it, else a new one from merge.remote/merge.base. A worktree that is there is
left as it is (said); only a link that is missing is added.

In the worktree each folder of `links` that is not there becomes a link to the main clone's while its lockfile is the
main clone's; where the lockfile differs there is no link: the run makes an install of its own. A run that changes
the lockfile replaces the link by an install of its own (the link alone goes; nothing is ever installed through it,
into the main clone's folder). When the run is over, `agents settle` removes such an install (a folder of `links`
that is a folder, not a link: it is rebuilt from the lockfile) unless another live run holds the worktree. Nothing
else in a worktree is touched here; the merge queue removes it after the merge.
"""

import filecmp
import os
import shutil
import subprocess

from .i18n import t

GIT_TIMEOUT_S = 300


def links_of(cfg):
    """The dependency folders a worktree links to, [{"dir", "lockfile"}]; None: `agents.worktree` is off."""
    w = cfg["agents"].get("worktree")
    if not w:
        return None
    return [{"dir": x["dir"], "lockfile": x.get("lockfile")} for x in w.get("links") or ()]


DEFAULT_LINKS = ("node_modules",)  # the links the merge queue knows without `agents.worktree`


def link_dirs(cfg):
    """The folders a worktree holds as links to the main clone's: the dirs of `agents.worktree.links`, or without
    `agents.worktree` node_modules. In the merge queue such a link is no change of the worktree's own, and it goes
    (the link alone: what it points at is never touched) before the worktree is removed; a throwaway worktree of the
    queue gets the same links.
    """
    links = links_of(cfg)
    if links is None:
        return list(DEFAULT_LINKS)
    return [x["dir"].rstrip("/") for x in links]


def check(w):
    """config.check: `agents.worktree` is null or {"links": [{"dir": a relative path, "lockfile": one or null}]}."""
    if w is None:
        return
    links = w.get("links") if isinstance(w, dict) else None

    def rel(p):
        return isinstance(p, str) and p and "\0" not in p and not os.path.isabs(p) and ".." not in p.split("/")

    if not isinstance(links, list) or not all(
        isinstance(x, dict) and rel(x.get("dir")) and (x.get("lockfile") is None or rel(x["lockfile"])) for x in links
    ):
        raise ValueError(t("config.worktree"))


def _git(cwd, *args):
    """→ (exit code, stdout, stderr); a git that cannot run is exit 1 with its error."""
    try:
        p = subprocess.run(
            ["git", "-C", cwd, *args],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=GIT_TIMEOUT_S,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, "", str(e)
    return p.returncode, p.stdout, p.stderr


def _clip(text, n=160):
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def where(cfg, branch):
    """(the main clone, the worktree's path, the path as the config names it) of `branch`, or ValueError: why not."""
    m = cfg["merge"]
    if not m.get("clone") or not m.get("worktrees"):
        raise ValueError(t("worktree.no_clone"))
    parts = (branch or "").split("/")
    if not branch or any(p in ("", ".", "..") for p in parts) or "\0" in branch:
        raise ValueError(t("worktree.bad_branch", branch=branch))
    clone = os.path.abspath(os.path.expanduser(m["clone"]))
    path = os.path.join(os.path.abspath(os.path.expanduser(m["worktrees"])), *parts)
    return clone, path, m["worktrees"].rstrip("/") + "/" + branch


def _same(a, b):
    """Two lockfiles the same: both missing, or both there with the same bytes."""
    if not os.path.isfile(a) or not os.path.isfile(b):
        return not os.path.exists(a) and not os.path.exists(b)
    return filecmp.cmp(a, b, shallow=False)


def ensure(cfg, branch):
    """The worktree of `branch` made when it is not there, then the links missing in it (links_of). Returns (the lines
    that say what it did, the worktree as the config names it, or None — when it is off or could not be made, the
    last line says why).
    """
    links = links_of(cfg)
    if links is None:
        return [], None
    try:
        clone, path, shown = where(cfg, branch)
    except ValueError as e:
        return [t("worktree.failed", why=str(e))], None
    if os.path.lexists(path):
        code, out, _ = _git(path, "rev-parse", "--show-toplevel")
        if code != 0 or os.path.realpath(out.strip()) != os.path.realpath(path):
            return [t("worktree.failed", why=t("worktree.not_a_worktree", path=shown))], None
        on = _git(path, "symbolic-ref", "--short", "-q", "HEAD")[1].strip()
        lines = [t("worktree.there", path=shown, branch=on or "HEAD")]
    else:
        m = cfg["merge"]
        remote, base = m["remote"], m["base"]
        if _git(clone, "check-ref-format", "--branch", branch)[0] != 0:
            return [t("worktree.failed", why=t("worktree.bad_branch", branch=branch))], None
        lines = []
        code, _, err = _git(clone, "fetch", "-q", remote, base)
        if code != 0:
            lines.append(t("worktree.fetch_failed", remote=remote, base=base, why=_clip(err)))
        _git(clone, "fetch", "-q", remote, branch)  # its branch on the remote, when it has one
        if _git(clone, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")[0] == 0:
            args, source = ["worktree", "add", path, branch], branch
        elif _git(clone, "rev-parse", "--verify", "-q", f"refs/remotes/{remote}/{branch}")[0] == 0:
            args, source = ["worktree", "add", "-b", branch, path, f"{remote}/{branch}"], f"{remote}/{branch}"
        else:
            args, source = ["worktree", "add", "--no-track", "-b", branch, path, f"{remote}/{base}"], f"{remote}/{base}"
        code, out, err = _git(clone, *args)
        if code != 0:
            return [*lines, t("worktree.failed", why=_clip(err or out))], None
        lines.append(t("worktree.made", path=shown, branch=branch, source=source))
    for x in links:
        lines.append(_link(clone, path, x["dir"], x["lockfile"]))
    return lines, shown


def _link(clone, path, d, lockfile):
    """One dependency folder in the worktree: a link to the main clone's when nothing is there and the lockfile is
    the main clone's. → the line that says what it did.
    """
    target, link = os.path.join(clone, d), os.path.join(path, d)
    if os.path.islink(link):
        return t("worktree.link_there", dir=d)
    if os.path.lexists(link):
        return t("worktree.own_there", dir=d)
    if not os.path.isdir(target):
        return t("worktree.no_target", dir=d)
    if lockfile and not _same(os.path.join(clone, lockfile), os.path.join(path, lockfile)):
        return t("worktree.lockfile_differs", dir=d, lockfile=lockfile)
    try:
        os.symlink(target, link)
    except OSError as e:
        return t("worktree.link_failed", dir=d, why=_clip(e))
    return t("worktree.linked", dir=d, lockfile=lockfile or "—")


def own_installs(cfg, shown):
    """The folders of `links` in the worktree `shown` (as the config names it) that are folders, not links: its run's
    own installs. [] when it is off, or the path is not a worktree under merge.worktrees.
    """
    links = links_of(cfg)
    if not links or not shown or not cfg["merge"].get("worktrees"):
        return []
    root = os.path.realpath(os.path.expanduser(cfg["merge"]["worktrees"]))
    path = os.path.realpath(os.path.expanduser(shown))
    if not path.startswith(root + os.sep) or path == os.path.realpath(os.path.expanduser(cfg["merge"]["clone"] or "/")):
        return []
    out = []
    for x in links:
        p = os.path.join(path, x["dir"])
        if os.path.isdir(p) and not os.path.islink(p):
            out.append(x["dir"])
    return out


def drop_own(cfg, shown):
    """`agents settle`, a run over: its own installs in its worktree removed (own_installs; a link inside one is
    removed, never followed). → (the folders removed, [(a folder, why it stayed)]).
    """
    path = os.path.expanduser(shown or "")
    gone, kept = [], []
    for d in own_installs(cfg, shown):
        try:
            shutil.rmtree(os.path.join(path, d))
        except OSError as e:
            kept.append((d, _clip(e)))
        else:
            gone.append(d)
    return gone, kept
