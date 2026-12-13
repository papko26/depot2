"""The private scan, one rule of the call for every caller: a folder, the scan over it, its last line the verdict.

- Who: the depot's scan of a PR's head (headscan, the settings' `gates`), the backup's two scans before its push and
  an executor's raw stream (push, `backup.git`), the texts on their way into the database (storage.texts, `gates`).
- The settings: one dict (`gates` or `backup.git`): `scan` (the command), its args under a key (`scan_args`,
  `scan_pushed_args`: {dir} the folder, {state} the depot), `scan_timeout_s`, `scan_dirty`.
- The verdict: "clean" (its last line exactly CLEAN), "dirty" (it found something: its last line starts with
  `scan_dirty`; with none set, any other last line with exit 0 or 1), "unsaid" (it ended with neither: it failed, or
  the folder could not be made), "missing" (no executable file), "timeout". Its lines never come back: they name
  private things.
- The journal: a caller that logs the way it guards (exits.py) hands `journal`, a callable (exits.sink); it gets the
  verdict word, once, whichever way the scan ended, and nothing else.
"""

import os
import shutil
import tempfile

from .config import SCAN_ARGS, SCAN_TIMEOUT_S

# with no `scan_dirty`: a scan that ran and did not say CLEAN; any other exit code is its own failure (unsaid)
DIRTY_CODES = (0, 1)


def last_line(out):
    """A scan's last line, the one that says its verdict: trailing empty lines left out; "" when it printed none."""
    lines = (out or "").split("\n")
    while lines and lines[-1] == "":
        lines.pop()
    return lines[-1].rstrip("\r") if lines else ""


def is_clean(out):
    """The scan's verdict: its last line is exactly CLEAN (whatever its exit code)."""
    return last_line(out) == "CLEAN"


def command(settings, args="scan_args"):
    """The scan's command as the settings name it, {dir} for the folder: the one assembly (a record keeps it, a
    user's console runs it, the depot runs it).
    """
    return [str(settings.get("scan") or ""), *(str(x) for x in settings.get(args) or SCAN_ARGS)]


def timeout_s(settings):
    """Whole seconds (the config's check refuses any other), never floored."""
    return int(settings.get("scan_timeout_s") or SCAN_TIMEOUT_S)


def scan_folder(settings, folder, args="scan_args", sh=None, journal=None, **subs):
    """The one scan of a folder: the settings' command ({dir}: the folder, other {name}s by subs), run at a low
    priority from the temp folder, for at most `scan_timeout_s`. → (verdict, argv, exit code or None). journal:
    called with the verdict (the journal's gate: every scan of a folder passes here).
    """
    verdict, argv, code = _scan_folder(settings, folder, args, sh, **subs)
    if journal is not None:
        journal(verdict)
    return verdict, argv, code


def _scan_folder(settings, folder, args, sh, **subs):
    from .backup import _nice
    from .merge import Sh, argv_of

    argv = argv_of(command(settings, args), dir=folder, **subs)
    if not (os.path.isfile(argv[0]) and os.access(argv[0], os.X_OK)):
        return "missing", argv, None
    code, out, _ = (sh or Sh()).run(_nice(argv), cwd=tempfile.gettempdir(), timeout=timeout_s(settings))
    if code is None:
        return "timeout", argv, None
    if is_clean(out):
        return "clean", argv, code
    word = settings.get("scan_dirty") or None
    said = code in DIRTY_CODES if word is None else last_line(out).startswith(word)
    return ("dirty" if said else "unsaid"), argv, code


def scan_files(settings, files, args="scan_args", sh=None, journal=None, **subs):
    """Files that are not on disk yet, or not alone (files: [(name, bytes or str)]), in one throwaway folder by their
    names (one file: at its top; more: each in a folder of its own, so no two names meet), scanned once (scan_folder)
    and removed. → scan_folder's.
    """
    d = tempfile.mkdtemp(prefix="depot2-scan-")
    try:
        try:
            for i, (name, data) in enumerate(files):
                name = os.path.basename(name) or "text"
                path = os.path.join(d, name) if len(files) == 1 else os.path.join(d, str(i), name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as f:
                    f.write(data.encode("utf-8") if isinstance(data, str) else data)
        except OSError:  # no folder to scan: the scan could not say
            if journal is not None:
                journal("unsaid")
            return "unsaid", command(settings, args), None
        return scan_folder(settings, d, args, sh, journal, **subs)
    finally:
        shutil.rmtree(d, ignore_errors=True)
