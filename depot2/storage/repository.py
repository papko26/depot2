"""SQLite resource and event contracts.

Domain records live in typed tables. Paths are logical resource names, never a
filesystem state backend. Configuration and external API inputs use ordinary IO.

The texts born in the depot (a round's, a reflection's, a character's, a merge resolution, an archive of before, a
brainstorm's topic, an order's result) are texts of the database too (storage/texts.py), keyed by their path in the
depot: depot_text() names them.
"""

import os
import re
from typing import Protocol

from .texts import (
    ARCHIVE_KIND,
    CHARACTER_KIND,
    REFLECTION_KIND,
    RESOLUTION_KIND,
    RESULT_KIND,
    ROUND_KIND,
    TOPIC_KIND,
    has_extension,
)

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
    + ["ledger.jsonl", "pending.jsonl", "decisions.jsonl", "brainstorms.jsonl", "orders.jsonl", "exits.jsonl"]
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
            "thoughts.jsonl",  # history only: the old thoughts are kept and exported, no longer written or read
        )
        and parts[1] not in ("", ".", "..")
    )


# The archives of before in the depot's top: the trains of schema 1 and the queues of schema 5 with their histories,
# as the steps of migrate.py leave them (migrate.ARCHIVE_TRAINS, ARCHIVE_HISTORY; queues.ARCHIVE, ARCHIVE_HISTORY).
ARCHIVES = frozenset(
    ["trains-v1.json", "trains-history-v1.jsonl"]
    + [f"{name}{tail}" for name in ("wishes", "think", "todo") for tail in ("-v5.json", "-history-v5.jsonl")]
)
# The folders of the depot whose every file is an archive text (a person's or an old command's, read by no command):
# the characters' export of before, a seed's input.
ARCHIVE_DIRS = ("exports", "seed")
# The depot's own folders of the texts it writes by the settings' paths: a brainstorm's topics (brainstorm.topics_dir
# by default, config.load), an order's results (orders.results_dir by default; orders/<id>/<name>).
TOPIC_DIR = "topics"
RESULT_DIR = "orders"
RESOLUTION_DIR = "merge-resolutions"  # a resolution's body, by the two sides' blobs (merge.RES_DIR is this)
BLOB = "[0-9a-f]{40}(?:[0-9a-f]{24})?"  # a git blob id, sha1 or sha256 (merge.BLOB_RE is this)
RE_RESOLUTION = re.compile(rf"^{BLOB}-{BLOB}$")
RE_PORTRAIT_VERSION = re.compile(r"^v(\d{4,})(\.en)?\.md$")  # characters/<id>/history/vNNNN(.en).md, of before
CHARACTER_TEXTS = ("spec.md", "portrait.md", "portrait.en.md")  # characters/<id>/: the spec, the portrait, its summary


# The top folders of the depot's tree that hold texts born in the depot (depot_text, below): the one list that the
# walk of the tree (tree_texts: migrate's and texts sync's) and the export's taken names (push.EXPORT_TAKEN) are
# made of.
TEXT_DIRS = ("rounds", "reflections", "characters", RESOLUTION_DIR, TOPIC_DIR, RESULT_DIR, *ARCHIVE_DIRS)


def text_walk(top, depth, name):
    """Whether a walk of the tree goes into the folder `name` found `depth` folders below the depot's top (a top
    folder's own files are depth 1): the folders depot_text and portrait_version can name a file in, never a round's
    raw/ nor anything else. The one place that says where below a top folder texts lie.
    """
    if top in ("rounds", "reflections"):
        return name != "raw"
    if top == "characters":
        return depth == 1 or (depth == 2 and name == "history")
    return top == RESULT_DIR and depth == 1


def _plain(name):
    return bool(name) and name not in (".", "..") and not name.startswith(".") and ".tmp-" not in name


def depot_text(key):
    """(kind, owner) of a text born in the depot, which its database keeps by its path in the depot (the key), or None:
    a round's or a reflection's Markdown (rounds/<id>/…/*.md, reflections/<id>/…/*.md, never below raw/: the raw
    streams stay files), a character's spec, portrait and the portrait's English summary, a merge resolution's body
    (merge-resolutions/<ours>-<theirs>: the content decides, a picture stays a file), a brainstorm's topic
    (topics/<name>.md), an order's result (orders/<id>/<name>: the content decides, as a resolution's), an archive of
    before (ARCHIVES, ARCHIVE_DIRS).
    """
    parts = key.split("/")
    if not all(_plain(p) for p in parts):
        return None
    top = parts[0]
    if (
        top in ("rounds", "reflections")
        and len(parts) >= 3
        and has_extension(key, (".md",))
        and "raw" not in parts[2:-1]
    ):
        return (ROUND_KIND if top == "rounds" else REFLECTION_KIND), parts[1]
    if top == "characters" and len(parts) == 3 and parts[2] in CHARACTER_TEXTS:
        return CHARACTER_KIND, parts[1]
    if top == RESOLUTION_DIR and len(parts) == 2 and RE_RESOLUTION.match(parts[1]):
        return RESOLUTION_KIND, parts[1]
    if top == TOPIC_DIR and len(parts) == 2 and has_extension(key, (".md",)):
        return TOPIC_KIND, None
    if top == RESULT_DIR and len(parts) == 3:
        return RESULT_KIND, parts[1]
    if (len(parts) == 1 and key in ARCHIVES) or (top in ARCHIVE_DIRS and len(parts) == 2):
        return ARCHIVE_KIND, None
    return None


def portrait_version(key):
    """(the text's key, the version) of a portrait's version file of before (characters/<id>/history/vNNNN.md, and its
    English summary vNNNN.en.md): migrate makes it that version of the text characters/<id>/portrait.md (the summary's:
    of portrait.en.md); None for any other key.
    """
    parts = key.split("/")
    if len(parts) != 4 or parts[0] != "characters" or parts[2] != "history" or not _plain(parts[1]):
        return None
    m = RE_PORTRAIT_VERSION.match(parts[3])
    if not m:
        return None
    return f"characters/{parts[1]}/portrait{'.en' if m.group(2) else ''}.md", int(m.group(1))


def tree_texts(root):
    """{key: path} of the files the depot's tree holds where its own texts are kept: a place (depot_text) or a
    portrait's version of before (portrait_version). The one walk of the tree — the top's own files, then each folder
    of TEXT_DIRS as text_walk goes — for migrate's step `tree` and `texts sync` alike.
    """
    out: dict = {}
    if not root or not os.path.isdir(root):
        return out

    def take(key, path):
        if (depot_text(key) or portrait_version(key)) and os.path.isfile(path):
            out[key] = path

    for name in sorted(os.listdir(root)):
        take(name, os.path.join(root, name))
    for top in TEXT_DIRS:
        for d, dirs, names in os.walk(os.path.join(root, top)):
            prefix = os.path.relpath(d, root).replace(os.sep, "/") + "/"
            depth = prefix.count("/")
            dirs[:] = sorted(x for x in dirs if text_walk(top, depth, x))
            for n in sorted(names):
                take(prefix + n, os.path.join(d, n))
    return out


def tree_order(key):
    """The order the tree's texts are met in: a portrait's versions of before first, each portrait's in its versions'
    order (its history/ makes its text's versions), then the others by key (a portrait.md after its history).
    """
    pv = portrait_version(key)
    return (0, pv[0], pv[1], key) if pv else (1, key, 0, key)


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
