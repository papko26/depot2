"""The project config: the defaults, and how a depot retunes them.

The state dir's config.json is deep-merged over DEFAULTS, then each `--set a.b=value` from the
command line. Values in --set are parsed as JSON when they parse (numbers, lists, true), else kept
as strings. Obsolete keys (OBSOLETE) are dropped with one warning on stderr, never a crash.
"""

import copy
import json
import os
import re
import sys

from . import effort, i18n
from .i18n import t

DEFAULT_STATE = "~/.local/share/depot2/depot"  # or $DEPOT2_STATE, or --state

# how long a private scan may run, whole seconds: the depot's of a PR's head (gates.scan_timeout_s), the backup's before
# its push (backup.git.scan_timeout_s)
SCAN_TIMEOUT_S = 1800
RE_EXIT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,63}$")  # a way out's name (exits.RE_NAME is this)
SCAN_ARGS = ("{dir}",)  # gates.scan_args by default: the scan's args, {dir} the head's tree (DEFAULTS and its readers)
DEFAULTS = {
    "storage": {"backend": "sqlite", "path": None, "url": None, "token_env": "DEPOT2_DB_AUTH_TOKEN", "timeout_s": 10.0},
    "search": {
        # A word typed without quotes and at least this long is found by its beginning («brief» finds «briefs»); in
        # quotes, as it is. 0: every word as it is. No extra index: FTS5 reads the prefix from its terms.
        "prefix_min": 4,
        "embeddings": {
            "enabled": False,
            "provider": None,
            "model": None,
            "dimensions": None,
            "endpoint": None,
            "api_key_env": "DEPOT2_EMBEDDING_API_KEY",
            "timeout_s": 30.0,
        },
    },
    # The texts in the database (storage/texts.py): a file is a text when it is strict UTF-8 without a NUL and at most
    # max_bytes long (else it stays a file); extensions say only which files a walk over a folder the depot does not
    # own takes (never node_modules, never a folder whose name starts with a dot).
    "texts": {"max_bytes": 2 * 1024 * 1024, "extensions": [".md", ".markdown", ".txt"]},
    # The project this depot plans and merges, in one line for the team rounds' prompts.
    "project": {"name": "example", "description": "A software project; set project.description in config.json."},
    # The language of every message (i18n.py): en or ru; $DEPOT2_LANG, when set, beats it.
    "language": "en",
    # How a person types the command, in every hint and message that names one ({depot2} in the catalogs) and in
    # --help: a project that runs depot2 through its own entry point names that one ("python3 tools/run.py").
    "command": "depot2",
    # The team of the rounds (characters.py): null is no team (rounds, tokens, reflection and brainstorms are off,
    # everything else works); a list of characters turns it on (examples/demo/config.json has one).
    "characters": None,
    # Project hooks (hooks.py): module names or paths to .py files, called in this order.
    "plugins": [],
    # The executor (executors/__init__.py): the module that runs a capped call and reads a run's log, its command,
    # and the model and effort it is asked for (null: the runner's own default).
    "executor": "depot2.executors.cli_agent",
    "executor_bin": None,
    "model": None,
    "effort": None,
    # The model a run of each role is started with (`agents start` prints it, its history keeps it): a role not named
    # (null) takes `model`. A car's own model beats its role's; a locomotive's run takes locomotive.model, as before.
    "models": {"sketch": None, "plan": None, "build": None, "docs": None, "mergefix": None, "check": None},
    # Read-only tools on every round pass; the deny rules below come on top.
    "tools": ["Read", "Grep", "Glob"],
    "free": {
        "max_tool_turns_r1": 4,
        "max_tool_turns_r2": 2,
        "budget_mtok_r1": 0.16,
        "budget_mtok_r2": 0.20,
        "timeout_s": 900,
    },
    # What every round pass may read (--restricted confines the file tools to these): the repo
    # as a fresh read-only snapshot of origin/main (git fetch + git archive into a temp dir,
    # removed after the round; for `--pr N` it is that PR's head), plus read_dirs. Round 1 and
    # the debate get the same --add-dir list.
    "deep_repo": {
        "clone": None,  # the project's clone; null: the rounds read no repo
        "ref": "origin/main",
        "fetch": True,
    },
    "read_dirs": [],  # more dirs every round pass may read
    "reflect": {
        "budget_mtok": 0.28,
        "timeout_s": 900,
        "portrait_max_chars": 3000,
        # The one bound on a reflection's facts (reflect.facts_text): the newest round goes in whole even over it;
        # older rounds, then the owner's acts, fill up to it, newest first, each whole or not at all. A character that
        # comments on a dozen points in both passes at round.comment_max_chars, with its rebuttals and orders, says
        # some 15000 characters in one round; 40000 (about ten thousand tokens) holds the newest two such rounds and
        # leaves the rest for the owner's latest acts.
        "facts_max_chars": 40000,
        "summary_en_max_chars": 1500,
    },
    "round": {
        "budget_mtok": 1.8,
        "max_calls": 16,
        "stop_at_utilization": 0.90,
        "proposals_max": 3,  # new points a character may raise (review, discuss)
        "comment_max_chars": 600,
        "free_comment_max_chars": 140,  # a comment without a stake is one short line
        "rebuttals_max": 2,
    },
    "bundle": {
        "max_chars": 120000,
        "decisions_glob": None,  # the latest file matching it goes into every bundle
        "decisions_max_chars": 16000,
        "context_max_chars": 30000,
        "merged_pr_limit": 30,
        "pr_body_max_chars": 3000,
        "open_pr_body_max_chars": 1200,
        "principles_max_chars": 24000,
    },
    # Points every round adds after its input's own: [{"id": "X1", "title": "...", "question": "..."}].
    "standing_questions": [],
    "brainstorm": {
        "quorum": "unanimous",
        "fee_initiator": 10,
        "fee_other": 5,
        "questions_min": 3,
        "questions_max": 5,
        "topics_dir": None,  # null: <state>/topics
    },
    "orders": {
        "price": 5,
        "moved_bonus": 1,
        "hardware": ["cpu"],  # what an order may run on; anything else needs the owner's OK
        "results_dir": None,  # null: <state>/orders
    },
    "stack": {"slots": 4, "queue_max": 10, "post_max": 4},
    "gates": {
        "dor": ["brief", "questions", "after", "project", "checks"],
        "dod": ["ci", "heavy", "scan", "shots", "principles", "docs"],
        "checks_since": None,
        # Who sets the priority 1 marks the DoD's `principles` counts (checks.py): "author" — the PR body's lines, as
        # before; "check" — a fresh agent of the role `check` at the stage «check» (the author's lines still give the
        # score). principles_since (YYYY-MM-DD): a car handed in before that day keeps the author's; null: every car.
        "principles_by": "author",
        "principles_since": None,
        # A check starts while the run that built the car is still live, once the car is at the stage «check» with its PR
        # on it (checks.beside); false: it waits for that run's end, as every other run of the car.
        "check_beside_build": True,
        # A check after another one judges only what the fix since touches (checks.second): the marks that were violated,
        # those whose line names a file of the fix or none, what the checker adds; the rest stand. false: every check
        # is a whole one. The scan of the PR's head is not eased by it.
        "recheck_by_fix": True,
        # The checker's sub-section «222» (memory search; marks.py): a check filed from this day (YYYY-MM-DD) must carry
        # it with its line «searched»; null: not required. A «violated» in it holds the car at the same gate as priority 1.
        "mem222_since": None,
        # Under that rule ("check", its day) the DoD's `scan` counts the depot's own scan of the PR's head at the stage
        # «check» (headscan.py), not the words of `stack post --scan`: `scan` run with `scan_args` ({dir}: the
        # head's tree, a plain folder, as GitHub archives it). The one private scan of a PR: the merge queue has none
        # of its own. scan: the command (its last line must be exactly CLEAN); null: none, the gate holds; false: the
        # project goes without one and the words count as before. scan_timeout_s: how long it may run. scan_dirty: the
        # word the scan's last line starts with when it found something; set, any other end but CLEAN is an error (a
        # scan that failed is no finding); null: any other last line with exit 0 or 1 is dirty.
        "scan": None,
        "scan_dirty": None,
        "scan_args": list(SCAN_ARGS),
        "scan_timeout_s": SCAN_TIMEOUT_S,
    },
    # the log of the ways out (exits.py): a watched path with no row for stale_days is quiet; paths: the names to watch;
    # backup_path, head_path: the names the backup and the scan of a PR's head log under
    "exits_log": {"stale_days": 7, "paths": [], "backup_path": "backup", "head_path": "head"},
    # the map of the ways out (exits.py): [{name, kind (git|gh|backup|upload|deploy), where, gate[, logged]}]; a way whose
    # gate is none fails `exits check`, and so does a logged one with no row for exits_log.stale_days, and a path the depot
    # knows (rows, exits_log.paths, backup_path, head_path) that the map leaves out
    "exits": [],
    "repair": {"bugs": None},  # the bug table (a Markdown file whose first column is the bug id); null: none
    "team_stack": {"slots": 2, "queue_max": 4},
    "usage": {
        "mtok_per_pct": 10.0,  # MTok in 1 % of the usage window (%UW): set it to your runner's own budget
        "usd_per_mtok": 2.5,  # the runner's rough $ per MTok (it takes its caps in $)
        "sizes": {"doc": 0.4, "S": 0.3, "M": 1.0, "L": 1.4},
        "stop_at": 0.9,  # no new agent past this share of the usage window
    },
    # projects: where the executor keeps the runs' logs. ctx_max: the context ceiling, in tokens, of a run that gets
    # its next car (`agents next|role`): over it the rest goes to a fresh run (a soft gate); null: off.
    # worktree (worktree.py): `agents start` of a build or a mergefix makes the car's worktree in
    # merge.worktrees/<branch> from merge.clone, linked to the main clone's dependency folders while their lockfile is
    # the same — {"links": [{"dir": "node_modules", "lockfile": "package-lock.json"}]}; a run's own install there is
    # removed by `agents settle` when the run is over; null: off, the runs make their own.
    # usage_cmd: a command that prints the usage window's share (0.62, 62 or 62 %) as its first number: `agents start`,
    # `next`, `role`, `resume` and `hand` without --usage read the window by it (--usage beats it), and a team round
    # before its first call (round.Guard); null: --usage only, and a round's first call goes unchecked.
    "agents": {
        "projects": None,
        "silent_min": 20,
        "tail": 10,
        "ctx_max": None,
        "bg_max_min": 240,
        "worktree": None,
        "usage_cmd": None,
    },
    # The locomotive (locomotive.py): a car that pulls others in one branch, one slot and one PR. model, effort: what
    # a locomotive is best run with, by default (null: none named; another one on a car only with a reason).
    # capacity: how many cars it pulls, by its model ("*": any other model, or none named); a model missing and no
    # "*": no limit; null: no limit. sizes: the sizes a pulled car may have. solo: what rides alone (tracks tr-NNNN,
    # cars tr-NNNN:N, trains by name).
    "locomotive": {"model": None, "effort": None, "capacity": {"*": 4}, "sizes": ["S", "doc"], "solo": []},
    "trains": {"default_slots": "max 1"},
    # The archive track (tracks.py), tr-NNNN: the one track an arrived car may move to (`tracks car move REF --to` it,
    # `tracks close ID --archive`), its old ref finding it; null: off, an arrived car stays on its track.
    "tracks": {"archive": None},
    "solo": {"budget_mtok": None},
    "lock": {
        "price": 10,
        "returned": False,
        "max_tool_turns": 2,
        "budget_mtok": 0.60,
        "timeout_s": 900,
    },
    "backup": {
        "drive": False,  # the daily Drive run from any command (off: by hand only)
        "git": {
            "remote": "backup",  # the remote's NAME in the state's git; the URL is the owner's to add
            "branch": None,  # null: the current branch
            "every_commits": 10,  # this many commits the remote lacks (and writes to the exported database) start a push
            # A folder of the depot (a plain name, e.g. "db-export"): before each push the database is exported into
            # it as text, the files of before (`depot2 db export`, the backup's own stamps left out), and committed,
            # so the push carries the state and its history of changes. Null: the push carries the files only.
            "export": None,
            "retry_min": 30,  # at most one background start per this many min, doubled per failure
            "timeout_s": 600,  # per git push
            # The scan before every push (null: no scan), twice; the last line of each must be exactly CLEAN. First
            # what the push carries (its blobs and commit messages, exported to {dir}), then the files on disk.
            "scan": None,
            "scan_pushed_args": ["{dir}"],
            "scan_args": ["{state}"],
            "scan_timeout_s": SCAN_TIMEOUT_S,
            "quarantine": "~/.local/state/depot2/quarantine",
        },
        "remote": None,  # the cloud remote in rclone.conf (its root), e.g. "mycloud:"
        "folder": "depot2-backup",  # our own top-level folder, nothing else's
        "crypt_name": "depot2backupcrypt",  # the env-only crypt remote over remote+folder
        "pass_password": None,  # the pass entries of the crypt password and salt
        "pass_salt": None,
        "forbidden_remotes": [],  # remote names the backup must never write to
        "forbidden_folders": [],  # folder names it must never write into
        "rclone_bin": "rclone",
        "pass_bin": "pass",
        "host": None,  # null: the short hostname, in the archive's name
        "every_h": 24,  # a success older than this starts a run
        "retry_min": 15,  # at most one background start per this many min
        "keep_daily": 14,  # + the first archive of every month, kept
        "drive_trash": True,  # deleted archives go to Drive's trash (30 days)
        "lock_wait_s": 1800,  # the snapshot waits this long for the state lock
        "timeout_s": 1800,  # per rclone call
    },
    "repo": None,  # the project on GitHub, owner/name (gh -R)
    # Other repos on GitHub (owner/name) the cars open PRs in too, a tool the project ships with: a car's PR is read in
    # the one whose PR N has the car's branch for its head (marks.pr_body), `repo` first.
    "pr_repos": [],
    # The cars' files (artifacts.py): a folder per car, named by its branch, under `dir` (from / or ~; null: off).
    # `agents start` makes the car's folder (and `dir`) when it is not there, 0700; the runs write there; nothing in
    # depot2 deletes or rewrites anything in it: `depot2 artifacts` and the web view's Queues tab only list it.
    "artifacts": {"dir": None},
    # The project's rules for its builders (rules.py): its Markdown files, each from / or ~; `depot2 rules` and the web
    # view's Rules tab show them, read only, and only a .md document of web.docs.dirs (as the briefs: textsrc.document).
    # roles: a role's own list (as models): a run of that role is handed it in place of files; null takes files.
    "rules": {
        "files": [],
        "roles": {"sketch": None, "plan": None, "build": None, "docs": None, "mergefix": None, "check": None},
    },
    "web": {"hosts": []},
    # The data's move to today's form (migrate.py) when a depot2 brings a new schema or the depot is still in files:
    # auto, the first command that writes runs it before itself; false, only `depot2 migrate` runs it and a command
    # that writes refuses (nothing written) until then, as a reading waits: a person moves a depot that matters.
    "migrate": {"auto": True},
    "merge": {
        # how a PR reaches main. sync: its branch gets main merged in and pushed, CI runs on that head, then the PR
        # is merged on GitHub. bors: the probe (main + the PR, merged in a throwaway worktree, pushed to
        # <trial_prefix><PR>) is the only gate; the PR's branch is never touched and main fast-forwards to the
        # probe's commit (the PR is then closed as merged); main moved on: a new probe
        "mode": "sync",
        "clone": None,  # the project's main clone: fetch, the dry run's throwaway worktree, the smoke's cwd
        "worktrees": None,  # a PR's branch rides in <worktrees>/<branch>
        "remote": "origin",
        "base": "main",
        "ci_workflow": "ci.yml",  # the workflow whose runs gate a PR and main's merge commit
        "deploy_job": None,  # the job of that workflow that deploys main; null: no deploy to wait for
        "poll_s": 60,
        "run_appear_min": 10,
        "ci_timeout_min": 120,  # the branch's CI on its head, running (not waiting for GitHub)
        "deploy_timeout_min": 60,  # main's CI/CD of the merge commit
        "queued_max_min": 15,
        "github_rerun_after_min": 5,  # a run GitHub left unstarted: `gh run rerun --failed` after this; null: by hand
        "github_reruns_max": 3,
        "github_wait_max_min": 240,  # waiting for GitHub this long: the runner exits, the entry still waits
        # The runners' fallbacks (null: off): a repository variable `var` holds the runs-on labels; when a job waits
        # past queued_max_min and no runner with every label of `main` is online, it is set to `fallback`, the run is
        # cancelled and rerun --failed, and set back once that rerun is over. ci_fallback names its `jobs` too:
        # {"var": "CI_RUNNER", "main": ["self-hosted", "fast"], "fallback": ["self-hosted", "spare"], "jobs": ["Test"]};
        # cd_fallback may (default: deploy_job alone): name every job on the deploy's runners, a gate before it too
        "cd_fallback": None,
        "ci_fallback": None,
        # a run's attempts the fallback takes, each one queued with no main runner online (the rerun of a job that
        # failed on the spare too, by the queue or by hand); past it the job waits for the main runner
        "fallback_attempts_max": 3,
        "githubstatus": ["curl", "-s", "--max-time", "15", "https://www.githubstatus.com/api/v2/components.json"],
        # after a prepared resolution, in the worktree, before the merge commit
        "after_resolve": [],  # commands, e.g. [["make", "check"]]
        "after_resolve_timeout_s": 1800,
        "auto": {
            # each rule null: off. generated: {"file": a generated file, "cmd": its generator}, rebuilt after every
            # merge; snapshots: {"glob": snapshot files, "cmd": a command with {test}}; golden: {"file": a recorded
            # file, "cmd": a command with {remote}, {branch} and {out}}, re-recorded after the push; union: path
            # patterns joined when both sides only added text.
            "generated": None,
            "snapshots": None,
            "golden": None,
            "union": [],
        },
        "generate_timeout_s": 1800,
        "golden_timeout_s": 5400,
        # the trials (mergetrials.py): the PRs after the one riding tried on top of it, this many deep, and the one
        # riding on its own head: a PR merges only when the full run of its tree is green; 0: no trials at all, the
        # PR's own CI is the gate
        "presync_depth": 2,
        "trial_prefix": "mq/",
        "trial_retry_min": 10,
        # the riding PR's sync pushes its head to its trial first; the branch's push then waits until that run tests
        # (a job of it in progress, past the step trial_lead_step names when set: e.g. the CI's own look for a run
        # testing the same tree), this many seconds at most (0: no wait), so its CI finds that run and takes its tree
        # mark rather than testing the tree twice (mergetrials.trial_with_push)
        "trial_lead_s": 120,
        "trial_lead_step": None,
        # a head whose tree is its trial's (pushed while the PR ahead rode) and whose trial's run still goes: false,
        # its push waits until that run is over (green: it goes; red: the queue stops); true, it waits only until
        # that run tests, as trial_lead_s and trial_lead_step say (mergetrials.wait_trial_run) — sooner, but the
        # branch's CI job then waits for that run on a runner of its own, which it holds meanwhile
        "trial_run_lead": False,
        # A transient failure of git fetch/push/ls-remote or gh — the network's, or GitHub's own (a 50x, GraphQL's
        # «Something went wrong», which has lasted a quarter of an hour) — is tried again this many times, this many
        # seconds apart, before the queue stops; `gh pr merge` looks at the PR before each new try. A stop waits for
        # a person, so more tries cost only time. 0 tries: stop at once.
        "net_retries": 15,
        "net_retry_s": 60,
        # GitHub holding a PR's merge in progress for ever (`gh pr merge` failed transiently, then every try answers
        # «Merge already in progress»): the runner gives the PR a fresh head (main's sync when main moved, else an
        # empty commit; the scan, a plain push), CI on it, and merges again — this many times a ride at most, then
        # it stops (0: stop at once)
        "merge_nudges": 2,
        # the runner's write waits this long for the state's lock another command holds (a team round: its whole
        # run), with a line in its log, rather than leaving after the 10 s a command waits; past it the runner leaves
        # and `merge run --ensure` goes on from the same step
        "lock_wait_s": 1800,
        "ci_net_reruns": 2,
        "ci_net_patterns": [
            "HttpClient.Timeout",
            "download has timed out",
            "Failed to download action",
            "Could not resolve host",
            "TLS handshake timeout",
            "Connection timed out",
            "ETIMEDOUT",
            "ECONNRESET",
        ],
        # After the deploy: the site's HTTP status (a command that prints it; null: none), then the smoke check (a
        # command in the main clone; its verdict: the plugins' smoke_verdict, else its exit code; null: none), then
        # the plugins' after_merge (usage: false skips it).
        "site_check": None,  # e.g. ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "https://example.org/"]
        "site_ok": [200],
        "smoke": None,
        "smoke_timeout_s": 900,
        "usage": True,
    },
    # "cache": the shared rules and the bundle are the system prompt (identical for every
    # character, so the calls after the first read it from the prompt cache) and the character comes first in the user
    # turn. "brief": the character in the system prompt, the bundle in the user turn.
    "prompt_layout": "cache",
    # Never readable, on top of --restricted.
    "deny_read": [
        "Read(//proc/**)",
        "Read(//sys/**)",
        "Read(//dev/**)",
        "Read(**/.env*)",
        "Read(**/.dev.vars*)",
        "Read(**/*.pem)",
        "Read(**/*.key)",
        "Read(**/.git/**)",
        "Read(**/node_modules/**)",
    ],
}

EFFORTS = ("low", "medium", "high", "xhigh", "max")
RE_REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")  # a repo on GitHub, owner/name
QUORUMS = ("unanimous", "majority")

# An old key of the config → (its new name, None) or (None, the catalog key of the reason it is gone).
OBSOLETE = {
    "deep_levels": (None, "config.gone.paid_passes"),  # the price list of the paid passes
    "deep_dirs": ("read_dirs", None),  # every pass read them already; the new name says so
    # the merge queue has no scan of its own: the one private scan of a PR is the depot's at the stage «check»
    "merge.scan": ("gates.scan", None),
    "merge.scan_timeout_s": ("gates.scan_timeout_s", None),
    "merge.scan_args": (None, "config.gone.queue_scan"),  # the queue's scan of the worktree before its push
    "merge.trial_scan_args": (None, "config.gone.queue_scan"),  # the queue's scan of a trial's push
    # a character's answer no longer has "thoughts to itself": nothing asks for them, nothing shows them
    "thoughts_in_prompt": (None, "config.gone.thoughts"),  # how many latest thoughts the character prompt listed
    "reflect.thoughts": (None, "config.gone.thoughts"),  # how many thoughts a reflection read
}
USD_KEYS = (
    ("free", "budget_usd_r1", "budget_mtok_r1"),
    ("free", "budget_usd_r2", "budget_mtok_r2"),
    ("reflect", "budget_usd", "budget_mtok"),
    ("round", "budget_usd", "budget_mtok"),
    ("solo", "budget_usd", "budget_mtok"),
    ("lock", "budget_usd", "budget_mtok"),
)
# Every cap on the spend, in MTok (solo's may be null).
MTOK_KEYS = tuple((sect, new) for sect, _, new in USD_KEYS)
_warned = set()


def repo(cfg):
    """The project on GitHub (config `repo`, owner/name), or a ValueError that says how to set it."""
    r = cfg.get("repo")
    if not isinstance(r, str) or "/" not in r:
        raise ValueError(t("config.repo_unset"))
    return r


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def parse_set(items):
    over = {}
    for item in items or []:
        if "=" not in item:
            raise ValueError(t("config.set_bad", item=repr(item)))
        key, raw = item.split("=", 1)
        try:
            val = json.loads(raw)
        except ValueError:
            val = raw
        _put(over, key, val)
    return over


def _has(over, key):
    """Whether the dotted key (`merge.scan`: over["merge"]["scan"]) is in the override dict."""
    node = over
    for p in key.split("."):
        if not isinstance(node, dict) or p not in node:
            return False
        node = node[p]
    return True


def _pop(over, key):
    parts = key.split(".")
    node = over
    for p in parts[:-1]:
        node = node[p]
    return node.pop(parts[-1])


def _put(over, key, val):
    """The dotted key's value (`gates.scan`: over["gates"]["scan"]), its dicts made on the way: the one walk."""
    parts = key.split(".")
    node = over
    for p in parts[:-1]:
        node = node.setdefault(p, {})
    node[parts[-1]] = val


def drop_obsolete(over, where, warn=None):
    """Remove OBSOLETE keys from one override dict (config.json or --set), in place. An old name
    passes its value to the new one unless the new one is set too. Returns the warnings.
    """
    msgs = []
    for key, (new, why) in OBSOLETE.items():
        if not _has(over, key):
            continue
        val = _pop(over, key)
        if new is None:
            msgs.append(t("config.obsolete", where=where, name=key, why=t(why)))
        elif _has(over, new):
            msgs.append(t("config.old_name_both", where=where, name=key, new=new))
        else:
            _put(over, new, val)
            msgs.append(t("config.old_name", where=where, name=key, new=new))
    for m in msgs:
        if warn is not None:
            warn(m)
    return msgs


def _rate(usage):
    for key in ("usd_per_mtok", "mtok_per_pct"):
        v = usage.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            raise ValueError(t("config.usage_rate", name=key))
    return float(usage["usd_per_mtok"]), float(usage["mtok_per_pct"])


def convert_usd(over, where, usage, warn=None):
    """The old $ caps (USD_KEYS) of one override dict (config.json or --set), in place: each becomes
    its MTok key, value / usage.usd_per_mtok, unless that key is set in the same dict too. Returns
    the warnings.
    """
    rate, per_pct = _rate(usage)
    msgs = []
    for sect, old, new in USD_KEYS:
        node = over.get(sect)
        if not isinstance(node, dict) or old not in node:
            continue
        val = node.pop(old)
        if new in node:
            msgs.append(t("config.usd_both", where=where, old=f"{sect}.{old}", new=f"{sect}.{new}"))
            continue
        if val is None:
            node[new] = None
            msgs.append(t("config.usd_null", where=where, old=f"{sect}.{old}", new=f"{sect}.{new}"))
            continue
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            raise ValueError(t("config.usd_number", where=where, old=f"{sect}.{old}"))  # noqa: TRY004
        mtok = round(float(val) / rate, 6)
        node[new] = mtok
        msgs.append(
            t(
                "config.usd_read",
                where=where,
                old=f"{sect}.{old}",
                new=f"{sect}.{new}",
                mtok=f"{mtok:.6g}",
                share=effort.fmt(mtok, {"usage": {"mtok_per_pct": per_pct}}),
                val=f"{val:g}",
                rate=f"{rate:g}",
            )
        )
    for m in msgs:
        if warn is not None:
            warn(m)
    return msgs


def _warn_once(msg):
    if msg not in _warned:
        _warned.add(msg)
        print(t("config.warning", msg=msg), file=sys.stderr)


def load(state_root, sets=None, warn=_warn_once):
    """DEFAULTS, then the project's config file ($DEPOT2_CONFIG, when set: it can live in the project's repo), then
    the depot's own config.json, then each --set.
    """
    layers = []
    project = os.environ.get("DEPOT2_CONFIG")
    if project:
        project = os.path.expanduser(project)
        if not os.path.isfile(project):
            raise ValueError(t("config.project_missing", path=project))
        with open(project, encoding="utf-8") as f:
            over = json.load(f)
        drop_obsolete(over, project, warn)
        layers.append((project, over))
    path = os.path.join(state_root, "config.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            over = json.load(f)
        drop_obsolete(over, path, warn)
        layers.append((path, over))
    over = parse_set(sets)
    drop_obsolete(over, "--set", warn)
    layers.append(("--set", over))
    # The rate the old $ keys convert at: the effective one, whichever layer sets it.
    probe = copy.deepcopy(DEFAULTS)
    for _, over in layers:
        probe = deep_merge(probe, over)
    if not isinstance(probe.get("usage"), dict):
        raise ValueError(t("config.usage_object"))  # noqa: TRY004
    cfg = copy.deepcopy(DEFAULTS)
    for where, over in layers:
        convert_usd(over, where, probe["usage"], warn)
        cfg = deep_merge(cfg, over)
    for sect, key in (("round", "stop_at_utilization"), ("usage", "stop_at")):
        u = cfg[sect].get(key)
        if isinstance(u, (int, float)) and not isinstance(u, bool) and 1 < u <= 100:
            # a share above 1 can only be meant as percent: the fuse would never fire
            cfg[sect][key] = u / 100.0
            if warn is not None:
                warn(t("config.share_pct", name=f"{sect}.{key}", u=f"{u:g}", share=f"{u / 100.0:g}"))
    i18n.configure(cfg.get("language"))  # first: the checks speak the depot's language
    check(cfg)
    i18n.set_command(cfg["command"])
    from .storage.repository import RESULT_DIR, TOPIC_DIR

    for sect, key, sub in (("brainstorm", "topics_dir", TOPIC_DIR), ("orders", "results_dir", RESULT_DIR)):
        if not cfg[sect].get(key):  # null: the depot's own folder (its texts keyed by their place there)
            cfg[sect][key] = os.path.join(state_root, sub)
    from . import characters

    characters.configure(cfg.get("characters"))
    return cfg


def check(cfg):
    i18n.check_language(cfg.get("language"))
    c = cfg.get("command")
    if not isinstance(c, str) or not c.strip() or c != c.strip() or any(ch in c for ch in '{}%<>&"\n'):
        raise ValueError(t("config.command"))
    if cfg["effort"] is not None and cfg["effort"] not in EFFORTS:
        raise ValueError(t("config.effort", efforts=", ".join(EFFORTS)))
    ms = cfg.get("models")
    if (
        not isinstance(ms, dict)
        or set(ms) - set(DEFAULTS["models"])
        or not all(v is None or (isinstance(v, str) and v.strip()) for v in ms.values())
    ):
        raise ValueError(t("config.models", roles=", ".join(DEFAULTS["models"])))
    bad = [x for x in cfg["tools"] if x not in ("Read", "Grep", "Glob")]
    if bad:
        raise ValueError(t("config.tools", bad=", ".join(map(str, bad))))
    if cfg["prompt_layout"] not in ("cache", "brief"):
        raise ValueError(t("config.prompt_layout"))
    if cfg["brainstorm"]["quorum"] not in QUORUMS:
        raise ValueError(t("config.quorum", quorums=", ".join(QUORUMS)))
    for k in ("fee_initiator", "fee_other"):
        if int(cfg["brainstorm"][k]) < 0:
            raise ValueError(t("config.not_negative", name=f"brainstorm.{k}"))
    for key in ("stack", "team_stack"):
        if int(cfg[key]["slots"]) < 0 or int(cfg[key]["queue_max"]) < 0:
            raise ValueError(t("config.slots", name=key))
    if int(cfg["stack"].get("post_max", 0)) < 0:
        raise ValueError(t("config.not_negative", name="stack.post_max"))
    from .gates import DOD, DOR

    for key, known in (("dor", DOR), ("dod", DOD)):
        bad = [i for i in cfg["gates"].get(key) or [] if i not in known]
        if bad:
            raise ValueError(t("config.gates", name=key, bad=", ".join(map(str, bad)), known=", ".join(known)))
    for key in ("checks_since", "principles_since", "mem222_since"):
        since = cfg["gates"].get(key)
        if since is not None and not (isinstance(since, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", since)):
            raise ValueError(t("config." + key, got=repr(since)))
    if cfg["gates"].get("principles_by", "author") not in ("author", "check"):
        raise ValueError(t("config.principles_by", got=repr(cfg["gates"].get("principles_by"))))
    bad = [k for k in ("check_beside_build", "recheck_by_fix") if not isinstance(cfg["gates"].get(k, True), bool)]
    if bad:
        raise ValueError(t("config.gates_bool", name=bad[0], got=repr(cfg["gates"].get(bad[0]))))
    gscan = cfg["gates"].get("scan")
    if gscan not in (None, False) and (not isinstance(gscan, str) or not gscan):
        raise ValueError(t("config.gates_scan"))
    gst = cfg["gates"].get("scan_timeout_s", SCAN_TIMEOUT_S)
    if isinstance(gst, bool) or not isinstance(gst, int) or gst < 1:  # whole seconds: 0.5 is refused, never floored
        raise ValueError(t("config.gates_scan_timeout"))
    gsd = cfg["gates"].get("scan_dirty")
    if gsd is not None and (not isinstance(gsd, str) or not gsd.strip() or "\n" in gsd):
        raise ValueError(t("config.gates_scan_dirty"))
    gsa = cfg["gates"].get("scan_args", list(SCAN_ARGS))
    if not isinstance(gsa, list) or not all(isinstance(x, str) for x in gsa) or not any("{dir}" in x for x in gsa):
        raise ValueError(t("config.gates_scan_args"))
    xl = cfg["exits_log"]
    if isinstance(xl.get("stale_days"), bool) or not isinstance(xl.get("stale_days"), int) or xl["stale_days"] < 1:
        raise ValueError(t("config.exits_stale_days"))
    names = [xl.get("backup_path"), xl.get("head_path"), *(xl.get("paths") or [])]
    if not isinstance(xl.get("paths"), list) or not all(isinstance(x, str) and RE_EXIT_NAME.match(x) for x in names):
        raise ValueError(t("config.exits_paths"))
    from .exits import check_map

    bad_map = check_map(cfg)
    if bad_map:
        raise ValueError(t(bad_map[0], **bad_map[1]))
    if not isinstance(cfg["usage"]["mtok_per_pct"], (int, float)) or cfg["usage"]["mtok_per_pct"] <= 0:
        raise ValueError(t("config.mtok_per_pct"))
    if not isinstance(cfg["usage"]["usd_per_mtok"], (int, float)) or cfg["usage"]["usd_per_mtok"] <= 0:
        raise ValueError(t("config.usd_per_mtok"))
    for sect, key in MTOK_KEYS:
        v = cfg[sect].get(key)
        if v is None and sect == "solo":
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            raise ValueError(t("config.mtok_or_null" if sect == "solo" else "config.mtok", name=f"{sect}.{key}"))
    u = cfg["round"]["stop_at_utilization"]
    if isinstance(u, bool) or not isinstance(u, (int, float)) or not 0 < u <= 1:
        raise ValueError(t("config.stop_at_utilization"))
    u = cfg["usage"].get("stop_at")
    if isinstance(u, bool) or not isinstance(u, (int, float)) or not 0 < u <= 1:
        raise ValueError(t("config.stop_at"))
    ag = cfg["agents"]
    if (
        isinstance(ag.get("silent_min"), bool)
        or not isinstance(ag.get("silent_min"), (int, float))
        or ag["silent_min"] <= 0
    ):
        raise ValueError(t("config.silent_min"))
    if isinstance(ag.get("tail"), bool) or not isinstance(ag.get("tail"), int) or ag["tail"] < 1:
        raise ValueError(t("config.tail"))
    bgm = ag.get("bg_max_min")
    if bgm is not None and (isinstance(bgm, bool) or not isinstance(bgm, (int, float)) or bgm <= 0):
        raise ValueError(t("config.bg_max_min"))
    cap = ag.get("ctx_max")
    if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap < 1):
        raise ValueError(t("config.ctx_max"))
    uc = ag.get("usage_cmd")
    if uc is not None and (not isinstance(uc, list) or not uc or not all(isinstance(x, str) and x for x in uc)):
        raise ValueError(t("config.usage_cmd"))
    from . import worktree

    worktree.check(ag.get("worktree"))
    if ag.get("worktree") and not (cfg["merge"].get("clone") and cfg["merge"].get("worktrees")):
        raise ValueError(t("config.worktree_needs"))
    for size, pct in cfg["usage"]["sizes"].items():
        if not isinstance(pct, (int, float)) or pct < 0:
            raise ValueError(t("config.size", size=size))
    check_locomotive(cfg)
    tk = cfg.get("tracks")
    if not isinstance(tk, dict) or (
        tk.get("archive") not in (None, "")
        and not (isinstance(tk.get("archive"), str) and re.match(r"^tr-\d{4}$", tk["archive"]))
    ):
        raise ValueError(t("config.archive"))
    a = cfg.get("artifacts")
    d = a.get("dir") if isinstance(a, dict) else 0
    if not isinstance(a, dict) or (
        d not in (None, "") and not (isinstance(d, str) and "\0" not in d and os.path.isabs(os.path.expanduser(d)))
    ):
        raise ValueError(t("config.artifacts_dir"))
    tx = cfg.get("texts")
    mb = tx.get("max_bytes") if isinstance(tx, dict) else None
    if isinstance(mb, bool) or not isinstance(mb, int) or mb < 1:
        raise ValueError(t("config.texts_max_bytes"))
    ex = tx.get("extensions")
    if not isinstance(ex, list) or not all(
        isinstance(e, str) and len(e) > 1 and e.startswith(".") and "/" not in e and "\0" not in e for e in ex
    ):
        raise ValueError(t("config.texts_extensions"))
    pm = (cfg.get("search") or {}).get("prefix_min")
    if isinstance(pm, bool) or not isinstance(pm, int) or pm < 0:
        raise ValueError(t("config.search_prefix_min"))
    r = cfg.get("rules")

    def paths(fs):  # rules.files and a role's own list: the one check
        return isinstance(fs, list) and all(
            isinstance(f, str) and f and "\0" not in f and os.path.isabs(os.path.expanduser(f)) for f in fs
        )

    if not paths(r.get("files") if isinstance(r, dict) else None):
        raise ValueError(t("config.rules_files"))
    rr = r.get("roles")
    if (
        not isinstance(rr, dict)
        or set(rr) - set(DEFAULTS["rules"]["roles"])
        or not all(v is None or paths(v) for v in rr.values())
    ):
        raise ValueError(t("config.rules_roles", roles=", ".join(DEFAULTS["rules"]["roles"])))
    if not isinstance(cfg["backup"].get("drive"), bool):
        raise ValueError(t("config.backup_drive"))  # noqa: TRY004
    if int(cfg["lock"]["price"]) < 1:
        raise ValueError(t("config.at_least_one", name="lock.price"))
    if int(cfg["orders"]["price"]) < 1:
        raise ValueError(t("config.at_least_one", name="orders.price"))
    ids = [q["id"] for q in cfg["standing_questions"]]
    if len(set(ids)) != len(ids):
        raise ValueError(t("config.standing_questions", ids=", ".join(map(str, ids))))
    if not isinstance(cfg.get("plugins"), list) or not all(isinstance(x, str) and x for x in cfg["plugins"]):
        raise ValueError(t("config.plugins"))
    if not isinstance(cfg.get("executor"), str) or not cfg["executor"]:
        raise ValueError(t("config.executor"))
    prs = cfg.get("pr_repos")
    if not isinstance(prs, list) or not all(isinstance(x, str) and RE_REPO.match(x) for x in prs):
        raise ValueError(t("config.pr_repos"))
    if not isinstance(cfg.get("project"), dict):
        raise ValueError(t("config.project"))  # noqa: TRY004
    from . import characters

    characters.check_config(cfg.get("characters"))
    check_merge(cfg["merge"])


def check_locomotive(cfg):
    """The locomotive's settings (locomotive.py): names where names go, whole numbers in the capacity."""
    lo = cfg.get("locomotive")
    if not isinstance(lo, dict):
        raise ValueError(t("config.locomotive"))  # noqa: TRY004
    for key in ("model", "effort"):
        v = lo.get(key)
        if v is not None and not (isinstance(v, str) and v.strip()):
            raise ValueError(t("config.locomotive_name", name=f"locomotive.{key}"))
    cap = lo.get("capacity")
    if cap is not None and not (
        isinstance(cap, dict)
        and all(
            isinstance(k, str) and k and not isinstance(v, bool) and isinstance(v, int) and v >= 1
            for k, v in cap.items()
        )
    ):
        raise ValueError(t("config.locomotive_capacity"))
    sizes = lo.get("sizes")
    if not isinstance(sizes, list) or not all(s in cfg["usage"]["sizes"] for s in sizes):
        raise ValueError(t("config.locomotive_sizes", sizes=", ".join(sorted(cfg["usage"]["sizes"]))))
    solo = lo.get("solo")
    if not isinstance(solo, list) or not all(isinstance(x, str) and x.strip() for x in solo):
        raise ValueError(t("config.locomotive_solo"))


def check_merge(m):
    """The merge queue's settings: numbers where numbers go, every command a list of strings (or null)."""

    def num(key, nullable=False):
        v = m.get(key)
        if v is None and nullable:
            return
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(t("config.merge_num_or_null" if nullable else "config.merge_num", name=f"merge.{key}"))

    for key in (
        "poll_s",
        "run_appear_min",
        "ci_timeout_min",
        "deploy_timeout_min",
        "queued_max_min",
        "github_reruns_max",
        "github_wait_max_min",
        "fallback_attempts_max",
        "after_resolve_timeout_s",
        "smoke_timeout_s",
        "generate_timeout_s",
        "golden_timeout_s",
        "presync_depth",
        "trial_retry_min",
        "trial_lead_s",
        "net_retries",
        "net_retry_s",
        "merge_nudges",
        "ci_net_reruns",
        "lock_wait_s",
    ):
        num(key)
    if not isinstance(m.get("trial_prefix"), str) or not m["trial_prefix"].endswith("/") or len(m["trial_prefix"]) < 2:
        raise ValueError(t("config.trial_prefix"))
    if m.get("trial_lead_step") is not None and (not isinstance(m["trial_lead_step"], str) or not m["trial_lead_step"]):
        raise ValueError(t("config.trial_lead_step"))
    if m.get("mode") not in ("sync", "bors"):
        raise ValueError(t("config.merge_mode"))
    if not isinstance(m.get("trial_run_lead"), bool):
        raise ValueError(t("config.trial_run_lead"))  # noqa: TRY004
    pats = m.get("ci_net_patterns")
    if not isinstance(pats, list) or not all(isinstance(x, str) and x for x in pats):
        raise ValueError(t("config.strings", name="merge.ci_net_patterns"))
    auto = m.get("auto")
    if auto is not None:
        if not isinstance(auto, dict):
            raise ValueError(t("config.merge_auto"))
        for rule, key in (("generated", "file"), ("snapshots", "glob"), ("golden", "file")):
            r = auto.get(rule)
            if r is None:
                continue
            if (
                not isinstance(r, dict)
                or not isinstance(r.get(key), str)
                or not r[key]
                or not isinstance(r.get("cmd"), list)
                or not r["cmd"]
                or not all(isinstance(x, str) for x in r["cmd"])
            ):
                raise ValueError(t("config.merge_auto_rule", name=f"merge.auto.{rule}", field=key))
        if not isinstance(auto.get("union") or [], list) or not all(
            isinstance(x, str) and x for x in auto.get("union") or []
        ):
            raise ValueError(t("config.merge_auto_union"))
    num("github_rerun_after_min", nullable=True)

    def cmd(key, value):
        if value is None:
            return
        if not isinstance(value, list) or not value or not all(isinstance(x, str) for x in value):
            raise ValueError(t("config.merge_cmd", name=f"merge.{key}"))

    for key in ("githubstatus", "site_check", "smoke"):
        cmd(key, m.get(key))
    if not isinstance(m.get("after_resolve"), list):
        raise ValueError(t("config.after_resolve"))  # noqa: TRY004
    for c in m["after_resolve"]:
        cmd("after_resolve", c)
    for key in ("remote", "base", "ci_workflow"):
        if not isinstance(m.get(key), str) or not m[key]:
            raise ValueError(t("config.merge_str", name=f"merge.{key}"))
    for key in ("clone", "worktrees", "deploy_job"):
        if m.get(key) is not None and (not isinstance(m[key], str) or not m[key]):
            raise ValueError(t("config.merge_str_or_null", name=f"merge.{key}"))
    if not isinstance(m.get("site_ok"), list) or not m["site_ok"]:
        raise ValueError(t("config.site_ok"))
    for key in ("cd_fallback", "ci_fallback"):  # the runners' fallbacks (merge.py FALLBACKS)
        fb = m.get(key)
        if fb is None:
            continue
        if (
            not isinstance(fb, dict)
            or not isinstance(fb.get("var"), str)
            or not fb["var"]
            or not all(
                isinstance(fb.get(k), list) and fb[k] and all(isinstance(x, str) and x for x in fb[k])
                for k in ("main", "fallback") + (("jobs",) if key == "ci_fallback" or "jobs" in fb else ())
            )
        ):
            raise ValueError(
                t("config.ci_fallback" if key == "ci_fallback" else "config.cd_fallback", name=f"merge.{key}")
            )
