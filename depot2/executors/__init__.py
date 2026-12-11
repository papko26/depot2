"""Executors: the outside runners that do a car's work or answer a team round's call.

depot2 never thinks for itself. Two kinds of work leave the process, and both go through the executor named in the
config (`executor`: a module name, `depot2.executors.cli_agent` by default):

- a capped call (`run_call`): a team round's pass or a reflection. depot2 hands over a `CallSpec` (the prompts, the
  answer's JSON schema, the read-only tools and dirs, the caps) and gets back a result dict, or `CallFailed` (this call
  failed: refunded, the round goes on) or `FatalError` (stop everything: never retried);
- a run's log (`find_transcript`, `read_transcript`): `agents attach` links a car's run to the log its executor
  writes, and `agents show|list` read that log on demand: the last actions, the tokens, done or not (a run whose
  turn ended while background work of its own runs is not done: `waits_bg`), and every turn with its time, price and
  context (`per_turn`: the depot books a run's spend by the turns it has not booked yet).

An executor module defines `run_call(spec, cfg, validate=None)`, `find_transcript(cfg, run_id)` and
`read_transcript(path, tail=10)`. The adapter shipped here (`cli_agent.py`) runs a command-line agent that streams
JSON events on stdout and writes a JSONL log per run; it is one module, and the tests reach it only through
`tests/fake_executor.py`. Another runner is another module with the same three functions.
"""

import importlib

from .. import effort
from ..i18n import t

DEFAULT = "depot2.executors.cli_agent"


class FatalError(RuntimeError):
    """Stop everything: auth, quota, API, or a broken runner. Never retried."""

    def __init__(self, msg, result=None) -> None:
        RuntimeError.__init__(self, msg)
        self.result = result


class CallFailed(RuntimeError):
    """This call failed (its cap, timeout, or a bad answer). Refund it; the round goes on."""

    def __init__(self, msg, result=None) -> None:
        RuntimeError.__init__(self, msg)
        self.result = result


class CallSpec:
    """One capped call: what the executor runs and within which limits. The system prompt: system_path, a file with it
    for an executor that reads one (the depot keeps the text itself: round.system_file), and system, its text.
    """

    def __init__(
        self,
        call_id,
        model,
        effort,
        system_path,
        user,
        schema,
        tools=(),
        max_tool_turns=0,
        budget_usd=1.0,
        timeout_s=300,
        cwd=None,
        add_dirs=(),
        deny=(),
        raw_path=None,
        budget_mtok=None,
        system=None,
    ) -> None:
        self.call_id = call_id
        self.model = model
        self.effort = effort
        self.system_path = system_path
        self.user = user
        self.schema = schema
        self.tools = list(tools)
        self.max_tool_turns = int(max_tool_turns)
        self.budget_usd = float(budget_usd)  # the runner's own cap, in its currency
        self.budget_mtok = None if budget_mtok is None else float(budget_mtok)  # the depot's cap, MTok
        self.timeout_s = float(timeout_s)
        self.cwd = cwd
        self.add_dirs = list(add_dirs)
        self.deny = list(deny)
        self.raw_path = raw_path
        self.system = system


def adapter(cfg):
    """The executor module the config names."""
    name = (cfg or {}).get("executor") or DEFAULT
    try:
        return importlib.import_module(name)
    except ImportError as e:
        raise FatalError(t("executors.import", name=name, error=e))  # noqa: B904


def run_call(spec, cfg, validate=None):
    return adapter(cfg).run_call(spec, cfg, validate=validate)


def find_transcript(cfg, run_id):
    return adapter(cfg).find_transcript(cfg, run_id)


def read_transcript(cfg, path, tail=10):
    return adapter(cfg).read_transcript(path, tail)


def total_tokens(usage):
    """input + cache write + cache read + output: what a call made the model process."""
    u = usage or {}
    return u.get("input", 0) + u.get("cache_write", 0) + u.get("cache_read", 0) + u.get("output", 0)


def describe(res, cfg):
    """One line per call: what it was, its spend (MTok and the window's share), the tokens and turns it took."""
    u = res.get("usage") or {}
    util = res.get("utilization")
    mtok = res.get("mtok") if res.get("mtok") is not None else effort.call_mtok(res, cfg)
    return t(
        "executors.describe",
        call=str(res.get("call")),
        model=str(res.get("model")),
        effort=res.get("effort") or "-",
        s=f"{res.get('duration_s') or 0:6.1f}",
        about="≈" if res.get("usage_from_stream") or effort.by_cost_only(res) else "",
        spend=effort.fmt(mtok, cfg),
        about_tok="≈" if res.get("usage_from_stream") else "",
        tok=total_tokens(u),
        input=u.get("input", 0),
        cache_read=u.get("cache_read", 0),
        cache_write=u.get("cache_write", 0),
        output=u.get("output", 0),
        turns=res.get("num_turns"),
        tool_turns=res.get("tool_turns", 0),
        window=t("executors.window", pct=f"{util * 100:.0f}") if util is not None else "",
        status=res.get("status"),
        reason=(": " + res["reason"]) if res.get("reason") else "",
    )
