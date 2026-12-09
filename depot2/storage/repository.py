"""SQLite resource and event contracts.

Domain records live in typed tables. Paths are logical resource names, never a
filesystem state backend. Configuration and external API inputs use ordinary IO.
"""

from typing import Protocol

DATABASE = "depot.sqlite3"
DOCUMENTS = frozenset(
    f"{name}.json"
    for name in (
        "tracks",
        "trains",
        "stack",
        "team-stack",
        "wishes",
        "think",
        "todo",
        "principles",
        "ballots",
        "agents",
        "merge-queue",
        "merge-resolutions",
    )
)
STREAMS = frozenset(
    [
        f"{name}-history.jsonl"
        for name in (
            "tracks",
            "trains",
            "stack",
            "team-stack",
            "wishes",
            "think",
            "todo",
            "principles",
            "agents",
            "merge",
        )
    ]
    + ["ledger.jsonl", "pending.jsonl", "decisions.jsonl", "brainstorms.jsonl", "orders.jsonl"]
)


def managed(key):
    if key.startswith(("rounds/", "reflections/")) and key.endswith(".json") and "/raw/" not in key:
        return True
    if key.startswith(".backup/") and key.endswith(".json"):
        return True
    if key in DOCUMENTS or key in STREAMS:
        return True
    parts = key.split("/")
    return (
        len(parts) == 3
        and parts[0] == "characters"
        and parts[2]
        in (
            "meta.json",
            "portraits.jsonl",
            "thoughts.jsonl",
        )
        and parts[1] not in ("", ".", "..")
    )


class Repository(Protocol):
    def read(self, key, default=None): ...
    def write(self, key, value): ...
    def records(self, key): ...
    def append(self, key, record): ...
    def exists(self, key): ...
    def revision(self, key): ...
    def transaction(self): ...
    def snapshot(self): ...
    def checkpoint(self): ...
