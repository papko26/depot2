#!/bin/sh
# The demo depot: an invented project (a library catalogue app), built with plain depot2 commands.
# Usage: sh examples/demo/make-demo.sh DIR   (DIR and DIR-artifacts must not exist yet). Everything in it is made up.
# $PYTHON: the interpreter (Python 3.11+, depot2's need), python3 when it is not set.
set -eu
DIR=${1:?usage: make-demo.sh DIR}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
PY=${PYTHON:-python3}
export DEPOT2_BACKUP=off
d() { "$PY" "$ROOT/depot2/__main__.py" --state "$DIR" "$@" >/dev/null; }

# the config first: its `characters` is the team that init seeds (a depot without them has no team)
mkdir "$DIR"
cp "$HERE/config.json" "$DIR/config.json"
# the cars' files: a folder per car, named by its branch, beside the depot (artifacts.dir: `agents start` makes a
# car's folder); the rules for the builders: builder-rules.md here (rules.files, shown from web.docs.dirs)
ART="$(cd "$DIR" && pwd)-artifacts"
mkdir -m 700 "$ART"
"$PY" -c 'import json, sys; c = json.load(open(sys.argv[1])); c["artifacts"] = {"dir": sys.argv[2]}
c["rules"] = {"files": [sys.argv[3] + "/builder-rules.md"]}; c["web"] = {"docs": {"dirs": [sys.argv[3]]}}
json.dump(c, open(sys.argv[1], "w"), indent=2, ensure_ascii=False)' "$DIR/config.json" "$ART" "$HERE"
d init --balance 5

# two themes and their cars
d tracks add --title "Search"
d tracks add --title "Accounts"
d tracks car add tr-0001 --title "Search: a design note on ranking" --size doc --stage sketch
d tracks car add tr-0001 --title "Search: the index and the query parser" --size M --after tr-0001:0
d tracks car add tr-0001 --title "Search: results page" --size S --after tr-0001:1
d tracks car add tr-0002 --title "Accounts: sign-in with a one-time code" --size L
d tracks car add tr-0002 --title "Accounts: export my data" --size S

# a train that builds the search cars in order, one slot at a time
d trains add --name search-v1 --title "Search, first version" --car tr-0001:0 --car tr-0001:1 --car tr-0001:2 \
  --slots "max 1" --priority 7
d trains add --name accounts --title "Accounts" --car tr-0002:0 --car tr-0002:1 --after search-v1

# the stack: one task waiting for a slot
d stack add --title "Fix the flaky date test" --size S --autostart no

# the small things are cars too: a track of leftovers, a wish in the owner's words, an open question on a car
d tracks add --title "todo"
d tracks car add tr-0003 --title "The catalogue import logs every row at debug level" \
  --note "found in src/catalogue/import.py:88, version 0.4.1" --priority 3
d tracks car add tr-0002 --title "Dark mode for the reader" --note "the owner: would be nice for night reading"
d car ask tr-0001:0 "Should search be offline-first? What do we lose without a server?"

# principles: one gate, one scored
d principles add --section core --title "The answer first" --text "The first line of a search result is what was asked for." --check yes
d principles add --section mechanics --title "A dry run first" --text "An import shows its report before it writes anything." --check yes

# a decision of the owner, about one of the example characters
d decide builder --text "Keep the index in one file until it is over 50 MB."

# what the runs left (made up here; a run's start makes its folder): the index car's test log and timings, the ranking
# sketch's notes, a spike that is no car
mkdir -m 700 "$ART/tr-0001-1" "$ART/sketch-tr-0001-0" "$ART/spike-cover-cache"
mkdir "$ART/tr-0001-1/bench"
printf 'ran 42 tests: 42 passed\n' > "$ART/tr-0001-1/test-run.log"
printf 'query,ms\ntitle,3\nauthor,5\n' > "$ART/tr-0001-1/bench/query-times.csv"
printf 'rank by title first, then by author\n' > "$ART/sketch-tr-0001-0/ranking-notes.txt"
printf 'covers cached by their ISBN\n' > "$ART/spike-cover-cache/notes.txt"

# the texts the settings name (the rules, the documents, the cars' text files) come into the database
d texts sync

echo "demo depot at $DIR, its cars' files at $ART"
