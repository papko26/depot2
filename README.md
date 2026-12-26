> A note first: I know there are ready-made orchestrators, such as [herdr](https://herdr.dev), and you will most likely want to pick
> one of them. I built this one to understand the process myself.

# depot2

<img width="1292" height="953" alt="image" src="https://github.com/user-attachments/assets/f4a4ed8e-e104-438e-9bcc-e37c0ea6eb5e" />


depot2 is a planning and merge depot for a small team that works through outside runners ("executors"): a command
line tool and a read-only web view that keep everything a project has in flight — the
themes and their pieces of work, the order they go in, who is working on what, the gates each piece passes, and the
queue that merges the finished pull requests one at a time.

It grew inside one project and was cut out of it: everything that was that project's own (its checks, its deploy,
its paths and machines, its team) now comes from a project config and from plugins, and the depot itself knows
nothing about what it plans. Requires Python 3.11 through 3.15. Local SQLite and full-text search use the standard
library; remote libSQL and vector search have optional dependencies.

**Status: extracted, not released.** The command line, the reports, the web view and the round prompts speak English
by default; Russian is the second language (`language` in the config, or `$DEPOT2_LANG`; see [Languages](#languages)).
The team of characters is optional: without one, depot2 is the planner and the merge queue. Licensed under the Apache
License 2.0 ([License](#license)).

## Contents

- [Install](#install)
- [Quick start: the demo depot](#quick-start-the-demo-depot)
- [Docker: try the web view](#docker-try-the-web-view)
- [How it works](#how-it-works)
- [Tracks and trains](#tracks-and-trains)
- [The merge queue](#the-merge-queue)
- [Queues](#queues)
- [The cars' files](#the-cars-files)
- [Rules for builders](#rules-for-builders)
- [Connecting your project](#connecting-your-project)
- [Plugins (hooks)](#plugins-hooks)
- [Executors](#executors)
- [Storage and search](#storage-and-search)
- [Texts](#texts)
- [Briefs in the database](#briefs-in-the-database)
- [The state's backup](#the-states-backup)
- [Exits](#exits)
- [JSON formats](#json-formats)
- [Languages](#languages)
- [Glossary](#glossary)
- [Commands](#commands)
- [Tests](#tests)
- [License](#license)

## Install

```sh
git clone <this repository> depot2 && cd depot2
python3 -m depot2 --help          # from the checkout, nothing to install
pip install .                     # or install it: the `depot2` command
```

What it calls, when the commands that need them run: `git` (configuration and artifact history, the merge queue),
`gh` (GitHub: pull requests, CI runs, repository variables), and whatever your config names (a scan, a smoke check,
an executor).

The depot lives in a directory of its own (`--state DIR`, or `$DEPOT2_STATE`; by default
`~/.local/share/depot2/depot`). Nothing is written outside it except where your config points.

## Quick start: the demo depot

```sh
export DEPOT2_STATE=/tmp/depot2-demo
sh examples/demo/make-demo.sh "$DEPOT2_STATE"   # an invented project: two tracks, a train, a stack, queues, files
python3 -m depot2 board                          # every live car in the column of its stage
python3 -m depot2 trains next                    # what a free line would take now
python3 -m depot2 stack                          # the executors' lines, the queue, the post-stack
python3 -m depot2 web                            # the same, in a browser, on 127.0.0.1:8765
```

Everything in the demo is made up: the tracks, the cars, the decisions, the names. The script is a plain list of
`depot2` commands, so it doubles as a tour of the command line. A new, empty depot of your own starts with
`depot2 init`.

## Docker: try the web view

With Docker Engine and Docker Compose installed, run from the repository root:

```sh
docker compose up --build -d
docker compose ps
```

Open **http://localhost:8765**. The first start creates the invented demo project from
`examples/demo/make-demo.sh`: two themes, two trains, cars, queues, principles and a team. The interface shows
the trains, tracks, board, executor slots and runs, merge queue, principles and other queues. It is read-only:
you can search and open details; changes are made through the CLI.

The demo state is kept in the `depot-data` named volume at `/data/depot`, including its git history. Rebuilding
or restarting the container keeps it; the demo is seeded only when that directory does not exist. To try a CLI
change and see it in the browser after refresh:

```sh
docker compose exec depot python3 -m depot2 tracks add --title "My first theme"
docker compose exec depot python3 -m depot2 trains --json
```

Useful commands:

```sh
docker compose logs -f depot
docker compose down                 # stop; keep the demo state
```

Compose defaults to Russian; set `DEPOT2_LANG=en` for English. If port 8765 is busy, use
`DEPOT2_WEB_PORT=8877 docker compose up --build -d` and open http://localhost:8877.

To open the view from another computer, copy `.env.example` to `.env` and set the server's IPv4 address or
DNS name (replace the example address below with your server's address):

```dotenv
DEPOT2_WEB_BIND=192.168.1.10
DEPOT2_WEB_PORT=8765
DEPOT2_WEB_HOSTS=192.168.1.10 depot.local
```

Run `docker compose up --build -d`, then open `http://192.168.1.10:8765` from another computer. The view has no
login: anyone who can reach the published port and uses an allowed Host can read the depot. Keep access within
your trusted network. `DEPOT2_WEB_HOSTS` accepts space-separated IPv4 addresses or DNS names without ports;
Host headers for localhost and 127.0.0.1 are always allowed, and other Host names are rejected. The address you
connect to depends on `DEPOT2_WEB_BIND`. `.env` is local and ignored by Git.
To restrict access to the server again, set `DEPOT2_WEB_BIND=127.0.0.1` and rerun `docker compose up -d`.

To build and run without Compose:

```sh
docker build -t depot2:local .
docker run --rm --name depot2-demo -p 127.0.0.1:8765:8765 \
  -e DEPOT2_LANG=ru -v depot2-demo-data:/data depot2:local
```

For an empty depot instead of the demo, initialize a separate volume and start it with `web`:

```sh
docker run --rm -v depot2-empty-data:/data depot2:local init
docker run --rm -p 127.0.0.1:8765:8765 -v depot2-empty-data:/data depot2:local web
```

The image runs as user `depot` (UID/GID 10001). A bind-mounted state directory must be writable by that user.
The application still listens on loopback inside the container; nginx forwards the view from port 8765 to
127.0.0.1:8766. Compose publishes it on the host's loopback by default; `.env` can enable network access as
described above. Only the proxy accepts remote connections; the core server remains on loopback.
The image includes Git for configuration and file artifacts; integrations with GitHub or external executors need
their own tools and configuration. It runs the current checkout. New demo depots use relational SQLite. Recreate
disposable volumes from earlier JSON or snapshot-based versions as described under Storage and search.

## How it works

**Roles.** The *owner* decides: their word lets a PR into the merge queue, they answer the open questions, pay out
or fine the team's tokens. The *orchestrator* runs the depot day to day — a person or a main agent that types the
commands, starts the executors' runs and reads the reports. depot2 itself only keeps the books and checks the gates.

**The depot** stores operational data in relational SQLite tables. Changes and append-only history commit together;
CLI and web use the same repositories. Git tracks configuration and file artifacts; the database and WAL files are
ignored. Domain data, round records, saved answers, reflection metadata and backup stamps are database records.
JSON remains the configuration and CLI/HTTP interchange format. Markdown and raw executor logs remain artifacts.
See [Storage and search](#storage-and-search).
A running `depot2 web` follows its own code on disk, committed or not: a change of any `.py` of the package (the
strings' catalogs too) or of `depot2/web/` re-executes it on the same port, unless the new code does not compile.

**The web view** draws every tab by one rule. On top, the line of stations: the board's stages in the route's order,
each with its count and its limit (the arrived folded unless asked for); a click goes to its column on the board. Under
it, the alerts: the runs over the context ceiling or near it, the ones lost, silent or not settled, what a free line
takes, the merge queue. An id is a chip: a click opens what it names (a car, an agent, a decision, a train, a track),
its copy icon shows on hover (on a touch screen, in the panel's header). A stage is a chip of its colour and its shape.
What a thing is and its commands sit behind (i). An empty queue, stage or line is one line, and the arrived and the
scrapped fold into one line with their numbers. The stack's slots are *lines* (Russian «пути») in the view and in
every message and help of the command line, and the agents' tab is *Lines*; the data and the config keep `slots`
(`stack.slots`, a train's `slots`; `trains add|set --lines` is `--slots`). Its theme follows the system's, light or
dark, and its fonts are named, never loaded. A train at work is drawn as its consists on a rail — a locomotive's dark
card at the head of the cars it pulls, coupled; a car at work alone on the rail — with its waiting cars as tokens under
it and the lines it holds and its counts from `trains --json` (`lines`, `counts`); a train with nothing at work is one
row. The board is a scheme, the trains × the stages: a token per car in its cell, a locomotive dark with its cars beside
it, the bogies folded.

**Tracks and cars.** A track (`tr-NNNN`) is a theme of the project; a car (`tr-NNNN:N`) is one piece of work on it — a
design document, a pull request, a measurement. A car moves along a route of stages:

    bogie → sketch → project → build → (docs) → (check) → acceptance → queued → rolling → arrived
                                                                                  (scrapped, with a reason, from anywhere)

A *bogie* is a wish in the owner's words; a *sketch* has a brief; *project* checks it against the code and the other
cars; *build* is an executor's run with a branch and a PR; *docs* and *check* (optional) keep its line: the docs of the
change, and a fresh run's marks of the PR by the principles; *acceptance* is the PR waiting for the owner; *queued* is the
merge queue; *rolling* is merged and on its way out; *arrived* is in production. `depot2 car show` prints a car's
history of moves; `depot2 board` (and the web view) shows every live car in the column of its stage.

**Gates.** Moving into the build passes the DoR (definition of ready: the brief exists — its text is in the database, [Briefs](#briefs-in-the-database) — no open question, its `after`
is met, the *project* stage passed where required, the brief has the sections of the checks); moving into the
acceptance passes the DoD (definition of done: CI, the heavy test run, the scan, screenshots, the principles' marks,
the docs — each item on or off in `gates.dod`); with `gates.principles_by: check` a car enters the acceptance from the
stage *check* only, and the scan item is the depot's own scan of the PR's head there (below). The gates are soft:
`--force --why "…"` passes one and records it.

**The stack** holds the executors' lines (`stack.slots`), a queue of tasks waiting for one (`stack.queue_max`), and the
post-stack: PRs that wait only for the owner's merge and hold no line (`stack.post_max`). A task in the queue starts on
a freed line only with `autostart`. Any stack object can carry a lock. The team stack (`tstack`) is a second, lighter
stack for the team rounds.

**Small things are cars too.** A wish, a thing to think over, a leftover found during a build: each is a car on a
track, a bogie until it gets a brief. A depot that wants them apart keeps tracks of their own (`todo`, `to-think`,
`wishes`); a car's note says where it was found (`tracks car add … --note`), an open question waits on the car itself
(`car ask`). Everything — trains, cars, stack objects — has a priority from 1 to 10.

**Principles** (`pc-`) are the project's design rules, kept in the depot and rendered to a Markdown file. The *three
checks* every brief and PR passes are: the owner's words, a check against the code as it is, and a line per principle
in the PR body (`- 4: ok — how`, `- 7: n/a`, `- 2: violated — what instead`; a note in parentheses after the number,
`- 7 (a module): n/a`, is set aside; the Russian words of the glossary are read too). The depot reads those lines into the car's marks: priority 1 principles are gates, the others give the car a
score.

**The principles' check** (`gates.principles_by: check`; the default, `author`, counts the PR body's lines). The
author's lines are the author's word on its own work; with the check on, the gates count priority 1 by the marks of a
fresh run. The car moves from its build (or docs) to the stage *check* (`depot2 car stage REF check`: it keeps its line
and needs its PR). `depot2 agents start REF --role check` starts a run that never worked on the car — not its build,
docs or mergefix run, nor one of their runs resumed — and gives it the PR, its head, `gh pr diff`, the brief, the
author's lines and the principles, not the builder's report. It starts beside the build: the run that built the car may
still live (`gates.check_beside_build`; false: it must be over first), a commit it pushes later makes the check stale
as any other, and it stays the car's run in every view and for its locomotive. The run files its marks in the depot:
`depot2 tracks car check REF --agent ag-N --file FILE`, a «Principles check» section as a PR body has one (a
locomotive's file has a part per car it pulls, as its PR body does). The check is bound to the PR's own changes (the
rule of `git patch-id --stable` over `gh pr diff`, a binary file with its `index` line, which alone tells its versions
apart): a commit with code makes it stale and the gates refuse until a new check; the base merged in does not. A
priority 1 «violated» sends the car back to its build with the checker's line; the next check is a new run's. `stack
post` and `merge add` take priority 1 from the check and the score from the author's lines; `tracks car check`, `car
show` and the web view show both sides, a «≠» where they part. A mark by hand (`tracks car check REF N MARK --why "…"`)
is the owner's word and beats both. The cars handed in before the day `gates.principles_since` keep the author's lines
(null: every car); no record changes form, so nothing is migrated.

**A second check, by the fix** (`gates.recheck_by_fix`; false: every check is a whole one). A stale check never counts,
so a commit with code after a check always needs another; but that one judges only what the fix touches. The fix is the
files whose own changes differ between the two heads, so the base merged in between is not in it. `agents start REF
--role check` names the run it goes on from, the `git diff` of the fix and what is judged anew: every mark that was
violated (the memory check's too), every line that names a file of the fix, an «ok» that names no file of the PR. The
checker adds whatever else the fix touches — a big fix it judges whole — and leaves the rest out of its file: those
marks stand on the new check under the name of the run that gave them. A file that leaves out one of the named, or
judges nothing of a fix, is refused and nothing is written. After a check filed before the depot kept its files the
next one is whole, and so is a locomotive's when a car was coupled to it since. The depot's scan of the PR's head is
not eased: stale, it is run anew on the whole tree.

**The memory check («222»).** The checker's file carries a second sub-section next to the principles: a heading `###
222 — contradictions and known mistakes` with a first line `- searched: «query», «query»` and then one line per entry
found, `- <8 chars of the hash>: ok|violated|n/a — what the entry says and how the PR stands`, or `- no findings`. From
the day `gates.mem222_since` (YYYY-MM-DD, null: never required) a check filed without the sub-section or without its
`searched` line is refused with one line, and nothing is written. A «violated» in it is the same gate as a priority 1
«violated»: it counts only where the checker's marks count and are not stale, sends the car back to its build, and
`stack post` and `merge add` refuse until a new check. `agents start REF --role check` names the step in one line;
`tracks car check`, `car show` and the web view show the sub-section beside the gates. A check filed before the day
keeps its form; no record changes shape, so nothing is migrated.

**The depot's scan** (the same rule and day; the DoD has `scan`, and `gates.scan` is not `false`). With the default
`gates.principles_by: author`, depot2 scans no PR by itself: `gates.scan` is not used, and the DoD's `scan` counts the
word the author hands in (`stack post --scan`). The stage *check* holds a second independent check: the private scan of
the PR's head, run by the depot itself, so the DoD's `scan` counts its verdict, not the words of `stack post --scan`
(they are printed as overridden; with no PR there is nothing to scan, and they still do not count). The depot scans as
the car moves into the stage *check* and at the gates (`stack post`, `merge add`, `tracks car check REF --from-pr`) when
the scan on the car is missing, stale or an error; stale goes by the check's rule (a commit with code; the base merged
in keeps it). It reads the head's tree where the PR is open (the project's repo or one of `pr_repos`), as GitHub
archives it (`gh api repos/OWNER/NAME/tarball/SHA`), into a throwaway folder removed after the scan, and runs
`gates.scan` with `gates.scan_args` (`{dir}`: that folder). Only files and folders are unpacked: a link in the tree
(symbolic or hard) is left out, so neither it nor its target is scanned; the scan's line says how many were left out.
Its last line exactly `CLEAN` is clean; another last line with exit 0 or 1 is dirty; anything else (another exit code,
`gates.scan_timeout_s`, no scan, no tree) is an error, which holds the gates and is tried again at the next one. Set
`gates.scan_dirty` to the word your scan's last line starts with when it finds something, and only that line is dirty:
any other end is an error, so a scan that crashed never sends a car back. The car keeps the verdict, the exit code or
why it could not run, the PR, its head and own changes, when, which gate and which command — never what the scan found:
the depot's records go into its backup, whose own scan would stop on a finding. A dirty scan at the stage *check* sends
the car back to its build (as a checker's «violated» does); past it the gate holds. The views (`car show`, `tracks car
check`, the board, the web view) read the record only, beside the checker's marks, and a dirty or failed scan's line
ends with a command that shows the findings in your console. `gates.scan: false` keeps the words. This is the PR's one
private scan: the merge queue and its trials push without one.

**Decisions** (`dec-`) are the owner's decisions, append-only; `depot2 decisions` reads them with their links.

**Team rounds** (optional) ask a configurable team of characters for their views through capped executor calls:
each character has a token balance, stakes tokens on the points it wants the owner to read first, and gets the stakes
back when the round ends. The ledger, the structured round data and the rounds' texts (the bundle, the prompts, the
report; the characters' specs and portraits, every portrait a version) are in SQLite ([Texts](#texts)); only the
executors' raw streams stay files in the depot. The team comes from the config's `characters`; null, the default, is
no team:
the rounds, the tokens, the reflection and the brainstorms
answer «no team configured — set `characters`», and everything else (the stack, the cars, the trains, the gates, the
merge queue, the backup) works the same. `examples/demo/config.json` has a team of five that shows the shape; a
depot's `init` seeds the team its config names. A round saves its answers and costs call by call through its first two
rounds; from its first debit (the stakes) to its end it is one unit. `round --resume ID` goes on with a round a fatal
error aborted, or one whose process died while it ran (still «running» when `--resume` has the state's lock, which a
round holds for its whole run): the answers kept, only the missing calls, nothing debited twice, and the dead pass's
files committed with the round. A brainstorm is not resumed: an abort returns its fee, and `round --resume` of one
whose process died returns it then (a refund per fee, once), the brainstorm failed.

## Tracks and trains

**Moving, archiving, closing.** `depot2 tracks car move tr-0001:2 --to tr-0002` moves a car to another track (`--n`: to
another name) with all its history; its old place keeps a pointer, so the old ref — in a PR, a commit, `depot2 car show`
— still finds the car. A car that rolls out, or whose PR is in the merge queue, does not move. An arrived car moves only
into the archive track, the one `tracks.archive` names (null, the default: off, and an arrived car stays where it is);
its name there is its old track's number and its name (`tr-0007:5` → `tr-0012:0007-5`, or the next free number), its
stage, PR, spend and history as they were. `depot2 tracks close tr-0007 --why "…"` closes a track with no open car
(refused, with the list of the open ones): a closed track is out of `depot2 tracks` and the web view unless asked for
(`--all`; the web's «arrived, scrapped, closed tracks»), and it takes no new car; `--archive` first moves all its cars
into the archive, all of them or none. `depot2 tracks reopen tr-0007` opens it again; the cars it gave the archive stay
there.

A **train** is a named run of cars from any tracks (`north-wing`), in one of three states: `design`, `impl` (being
built) and `merge` (in the merge queue), and then `arrived` or `scrapped`. A train has start rules (`after` another
train, `not before` a time, the owner's word), a line policy (`--lines`: `max N` or `all-free`), notes and a priority. A
car is in at most one live train. `depot2 trains next` answers what a free line takes now: a repair car out of turn,
then the trains in `impl` by priority, within their line policies. `depot2 trains --json` and `trains --json next` are
the stable formats the web view reads.

**The locomotive: one car pulls others.** Small cars of one area need not each take a line, a branch, a PR, a CI run
and a ride through the merge queue: a **locomotive** — a car like any other — pulls them, and everything the depot does
for one car it does for the locomotive as before. `depot2 tracks car carry tr-0001:1 tr-0001:2 tr-0001:3 [--at N]`
couples cars to it (the locomotive's `carries`, in order; each car's `in`); a car rides one locomotive or goes alone.
The depot answers each car «pulls» (`tr-0001:1 pulls tr-0001:2 — 1 of 4`) or «won't pull: why», for each of:

- **the fit** — one area: a car's `area` (`tracks car add|set --area`), else its track's id, so `--area tr-0002` on a
  locomotive of another track pulls that track's cars; a size of `locomotive.sizes` (S and doc); not one of
  `locomotive.solo` (its ref, its track or its live train: what rides alone);
- **the pulled car's DoR** — the items of `gates.dor` it has: a section of its own in the locomotive's brief (a heading
  that names its ref), no open question, its `after` met or a car earlier in the same coupling;
- **the capacity** — `locomotive.capacity`, the cars a locomotive pulls by its model (`{"*": 4}`: four whatever the
  model), and the context ceiling `agents.ctx_max` of the live run that pulls it.
- **one branch** — a pulled car with a PR of its own (one that is not the locomotive's): coupled, it takes the
  locomotive's PR, and its own stays in its coupling and history. A PR that is no longer the car's is cleared by
  `tracks car set REF --pr none` (its live stack object's too); the old one stays in `pr_was` and its history.

A pulled car with a branch of its own rides the locomotive's: `carry` gives it the locomotive's branch (its own, else
its stack object's, else the name rule, `tr-0001-1` for tr-0001:1, then written on the locomotive too) and says so;
the branch it had stays in its coupling (`branch_was`) and history. So the run's gate «one branch per agent» lets it in.
It is one rule for every command that changes the locomotive's branch — `tracks car set --branch` on it, `stack set
--branch` and `stack start --branch` on its stack object (the car takes its object's branch): its cars ride the new
one, each with its line in the answer, the branch it had in its coupling and history — and so do the cars only in
the queue of its live run (`agents carry`, not coupled; the branch they had in their history), so `agents next`
gives them on the run's one branch. `tracks car set --branch` on a pulled car other than its locomotive's is refused
softly, with the ready `--force --why` command.

The gates are soft: `--force --why «…»` passes them, recorded on the car and in the history; `--dry-run` gives the
answer and writes nothing. What no `--force` passes: a car that rides another locomotive, a locomotive itself, a car
with a stack object or a run of its own, one that arrived or was scrapped. `depot2 tracks car uncarry tr-0001:1
tr-0001:3 --why «…»` takes one off: back on its track, its own status and planning stage, out of the live run's queue
when it has not started there; its spend stays on it.

The cars a locomotive pulls **follow it**: from the build on its status (running, a PR, merged) and its stage, so the
merge queue's runner, merging the locomotive's PR, closes it and every car it pulls — merged, then arrived — and their
trains may arrive; `stack done --car back` sends them back with it, each to its own planning stage and open status,
still coupled; `stack park` parks them with it; a scrapped locomotive leaves them on their tracks, uncoupled. By hand
their status and stage do not move (`car stage --force --why` moves one alone). A train counts its lines by the
stack's objects: a locomotive takes one, the cars it pulls none, so a train of N lines runs N locomotives at once and
`trains next` never starts a pulled car by itself. The merge queue holds the locomotive's PR until every car it pulls
has its `after` met; the train's way into the merge queue takes the locomotive's PR for its pulled cars. The marks by
the principles of the locomotive's PR go to every car it pulls; a car with its own part of the body (a heading that
names its ref) holding its own «Principles check» takes that one, and a priority 1 principle it misses holds the PR.

A locomotive keeps what it is best run with: `model` and `effort`, from `locomotive.model` and `locomotive.effort`
when it first pulls a car; another one only with a reason (`tracks car set REF --model M --effort E --why «…»`, kept
as `model_why`). `agents start` of a locomotive prints its model and effort (whatever the run's role: the
role's model, `models`, is for the other cars), its history keeps them, and the run gets
the cars it pulls and its earlier runs did not hand in as its queue, in order ([Executors](#executors)). `car show`
shows a locomotive's model, «pulls k/N» and its cars — ✓ handed in, ▶ in the run's hands, ○ waiting (a car a run
was stopped on mid-work too: one rule with the next run's queue and `agents show`) — and a pulled car «rides LOCO»,
in place of a route of its own (its locomotive moves its stage), its train told when it starts with its locomotive;
`train` and `trains` mark the locomotives in their tables and list each with its coupling; `--json` has `locomotive`
(`model`, `effort`, `pulls`, `capacity`, `cars` with `mark`) and `rides` on every car.

The web view draws a locomotive as **its own card at the head of its coupling**, by one rule wherever a car is drawn
(the trains, the tracks, the board, the lines, the panels): a plate with its icon, its own frame and ground (the
theme's `--loco` tokens), the model and the effort it is best run with, «pulls k/N», its run's context against the
ceiling (`agents.ctx_max`: it warns from 70 %, alarms from 90 %; a bar, on the trains' tab a ring) and its spend, and
its cars ✓ ▶ ○ with what the run booked on each. On the trains' tab it is a dark engine with its cars coupled behind
it on a rail; on the board, a dark token with its cars beside it. In a list that holds the cars it pulls they hang under it in its coupling's order, not in
the row as cars of their own; a pulled car shown apart from it says «rides LOCO in ag-N», and so does its panel.

## The merge queue

A PR goes into the queue only on the owner's word, kept verbatim (`depot2 merge add 42 --word "merge"`). One runner
(`depot2 merge run`, its own lock) takes the PRs one at a time, in order, so each is tested on top of the one before:

1. **sync** — the PR's worktree (`merge.worktrees/<branch>`) gets the fresh base branch as a merge commit, made in a
   throwaway worktree; conflicts are solved by a prepared resolution (`merge resolve add`: its body a text of the
   database when it is UTF-8, else a file; the very bytes it was added with go in) or by the queue's own rules
   (`merge.auto`: a generated file rebuilt, snapshot files rebuilt by their test, a recorded file re-recorded after the
   push, docs joined when both sides only added text); then `merge.after_resolve`, the push (the queue has no scan of its own: a PR's one private scan is the stage *check*'s, below);
2. **ci** — the PR's CI run on its new head (`merge.ci_workflow`), green, and the full run of its tree on its trial
   (below), green: a PR merges only when the full run of its tree is green;
3. **merge** — `gh pr merge`, the car and its stack object done: the object with the PR, else the one of its branch
   (its own `branch`, or its car's: the link `agents start` and `stack add` make, when nobody set the PR on it), which
   `merge add` takes too;
4. **deploy** — the base branch's run of the merge commit, its deploy job (`merge.deploy_job`, or none), the site's
   HTTP status (`merge.site_check`, or none);
5. **smoke** — the main clone fast-forwarded and `merge.smoke` run in it; its verdict comes from the plugins'
   `smoke_verdict`, else from its exit code;
6. **usage** — the plugins' `after_merge` lines for the report.

A worktree must be clean for the sync and the main clone for its fast-forward (`git status`, untracked files aside).
A submodule whose checkout only lags the commit its index records — nothing edited, staged or untracked inside it, its
HEAD behind that commit (a merge of the base moved it and left the checkout where it was) — is no edit: the runner
brings it to the index (`git submodule update -- PATH`) and says so, and the dry run says it will. Edits inside a
submodule, a commit of its own there, or another commit staged for it still stop, with the cause and the command to
look.

A failure stops the queue until `merge resume` or `merge drop`, and so does any error the runner hits inside a ride (a
`gh` call that fails, a bug): the entry is stopped with its reason, never left riding with no runner. GitHub not
starting a job is no failure: the entry waits («waiting for GitHub») and the runner reruns what GitHub left unstarted.
A transient failure is no stop at first either: a `git fetch`/`push` or a `gh` call that the network failed (a
timeout, a hang-up, TLS) or GitHub itself did (a 50x, GraphQL's «Something went wrong») is tried again
`merge.net_retries` times (15), `merge.net_retry_s` apart (60 s), with a line that says who failed it and how; before
each new try of `gh pr merge` the PR is looked at (merged after all: done). Past the last try the entry stops with
the count, the pause, who failed it and the text, for a `gh` read as for the merge. GitHub may also hold a merge in
progress for ever: a try failed that way, then every try again answers «Merge already in progress». When one more look
after the pause finds the PR still open, the runner gives it a fresh head — main's sync when main moved, else an empty
commit on its head, a plain push — waits for CI on it (its trial's run stands for the same tree) and
merges again, `merge.merge_nudges` (2) times a ride at most, then stops. Where GitHub may lag, the PR is
looked at again: after a push until it shows the new head (6 looks), after the merge until it shows the merge commit
(12 looks); the looks are up to 5 s apart, each one call with no tries of its own. A GitHub that fails then stops the
entry in a minute or less, with the last look's text; `merge resume` goes on from there (a merged PR: its commit).
While one PR rides, the next ones are tried on top of it on branches of their own (`merge.presync_depth`,
`merge.trial_prefix`), so their CI runs early. The one riding has its trial too. When its sync pushes a new head,
that head goes to `mq/<PR>` first, with the same commits, and the branch's push waits until
the trial's run tests — a job of it in progress, past the step `merge.trial_lead_step` names when set — for
`merge.trial_lead_s` (120 s) at most: a CI that waits for a full run testing the same tree then takes that run's tree
mark rather than testing the tree a second time. When the sync pushes nothing, the head goes to `mq/<PR>` at its CI
step, once its own CI is green, as it is. Either way the trial built while the one
ahead rode is that run when it has the same tree, and nothing is pushed again; the base branch's run after the merge
then has a tree CI has run in full already (a CI that marks the trees it tested in full skips it). When the sync's
head has the tree of that trial and its run still goes, the branch's push waits until that run is over (green: it
goes; red: the queue stops), so two runs of one tree never race for its tree mark; with `merge.trial_run_lead` (false)
it waits only until that run tests, as above — sooner, but the branch's CI job then waits for the trial's run on a
runner of its own, which it holds meanwhile. A trial that cannot
be pushed with the sync stops nothing: the CI step pushes it. Neither push is ever forced (an older trial the head
does not contain is deleted first: `mq/<PR>` is the queue's own branch, never a PR's). A red run of that tree stops
the queue, as a red CI on the head does; a trial of another tree does not count. A stop keeps the stopped PR's own
trial: a resume with the same tree waits for that same run (`gh run rerun` it when it failed by chance), a new head
gets a new trial. `merge.presync_depth` 0 turns the trials off, the riding one's too:
the PR's own CI is then the gate.

**Bors mode.** `merge.mode` is `sync` (the default: everything above) or `bors`. In `bors` the trial is the only gate and
a PR's branch is never touched: the queue merges the base branch into the PR's head in a throwaway worktree of
`merge.clone` (the same merge and automatic resolutions as the sync's), pushes the result to `mq/<PR>` as the probe,
and waits for its full run, with no push and no CI run on the PR's own branch. A green probe is merged by a plain
fast-forward push of its commit to the base branch (`<probe>:refs/heads/<base>`, never forced), after two checks: the PR's
head is still the one the probe holds, and the base has not moved past the probe's base (when it has, the queue builds a
new probe). Only the checked head rides: `merge add` keeps the PR's head its gates read (`checked_head` of the entry), and
a probe of any other — a commit pushed after it — is a stop that names both; `merge resume` does not take the new head
in, `merge drop` and a new `merge add` do, by its own gates. An entry from before the queue kept that head stops the same
way. No setting turns this off (in `sync` mode the queue itself moves the PR's branch, and no head is held). Once the
base holds the PR's head GitHub shows the PR as merged (`gh pr merge` is not used); if it does not, the queue closes the
PR with a comment naming the commit. The merge commit the queue records, and the deploy it waits for, are the probe's. A recorded file that needs re-recording after the push
(`merge.auto.golden`) is a stop in this mode. The probe's first parent is the base branch and its second the PR's head
(as `gh pr merge` makes it), so the base's first-parent history stays its own. Just before closing a PR GitHub has not
marked as merged, the queue looks at its head once more: a commit that came after the check stops the queue and the PR
stays open. No trial is built ahead of its turn (`merge.presync_depth` is not used), and a dry run plans the probe and
the push in this mode. The base branch's rules must let the push through: the probe's commit has the
checks that passed on `mq/<PR>`.

When a runner pool is offline, `merge.cd_fallback` / `merge.ci_fallback` can move
the jobs to a spare pool through a repository variable and move them back after the attempt; each attempt queued with
no main runner online gets its own (a failed job rerun too), `merge.fallback_attempts_max` a run, and each fallback
counts its own: one run can take CI's and then the deploy's. CI's names its `jobs`; the deploy's watches
`merge.deploy_job` alone unless it names its `jobs` too — every job on the deploy's runners, a gate before it as well. After a merge the PR's
worktree is removed when nothing in it can be lost (its links to the main clone's dependency folders —
`agents.worktree.links`, else `node_modules` — do not count, and only the links go); `merge prune-worktrees` takes the old ones. Where git refuses a
worktree for its submodules alone, it goes with `--force` only when its status (the submodules' changes counted) is
still empty and no submodule holds a commit none of its remotes has; the line says it was forced. A command waits 10 s
for the state's lock; when another one holds it longer (a team round holds it for its whole run), a write of the
runner waits up to `merge.lock_wait_s` (30 min), with a line in its log, and goes on; past that the runner leaves and
`merge run --ensure` goes on from the same step.

## Queues

`depot2 queues` shows every queue the depot keeps, a row each — its count, what is on top and the command that prints
it; `queues --json` and the web view's Queues tab carry the same rows with the line of what each one is:

| Queue | What it holds | Who writes into it | How a thing leaves it |
|---|---|---|---|
| The agents' stack | the executors' lines, the post-stack (PRs waiting only for the owner's merge), the tasks waiting for a line | `stack`, `tracks car stack` | `stack done`, or the merge queue merging its PR |
| The merge queue | the PRs the owner let in, with his word verbatim, in their order | `merge add` (the word), `merge move/resume/drop` | the runner (`merge run`) merges them one at a time; a merged one is in `merge report` |
| The team's stack | the team rounds' lines and queue | `tstack add/start` | `tstack done`, or `tstack take` into a car |
| Trains | named runs of cars from any tracks: design → implementation → merge | `trains add/set/state/car` | `trains done/drop`; `trains next` says what a free line takes |
| Tracks | the themes and their cars — every piece of work, the todos and the things to think over too; a locomotive and the cars it pulls | `tracks add/car add/car set/car move`, `tracks car carry/uncarry`; the stack and the merge queue move the cars' stages | a car leaves the board arrived or scrapped; its track keeps it |
| Agents | the executors' runs, each with its queue of cars (one in its hands at a time) | `agents start` (its gates), `agents attach`; `agents carry`, `agents next`, `agents role`, `agents pause`/`resume`; `agents hand` (a new record takes the rest of a locomotive) | finished (its log says so, its turns booked on its cars), `agents stop`, or `agents hand` |
| Ballots | the team rounds' ballots waiting for the owner | `ballots add/point/at` | `ballots done/drop` |
| Decisions | the owner's decisions, append-only | `decide` (and a lock the owner lifts) | nothing leaves |
| Principles | the project's design principles, rendered to its Markdown file | `principles add/set` | `principles replace/drop` (in `--all`) |
| The cars' files | the files the cars' runs leave (screenshots, builds, logs), a folder per car under `artifacts.dir` ([below](#the-cars-files)) | the runs, into the folder `agents start` makes | only by the owner's word, by hand |

A depot of schema 5 kept three more queues — wishes (`wl-`), things to think over (`th-`) and todos (`td-`).
`depot2 migrate` (any command that writes runs it first; a reading says «the depot waits for migrate» and reads
nothing, as the web view does; `--dry-run` says what it would do) makes each one a track of the same name: every open
entry becomes a car there, named by its entry's number where that is free, with `from` naming the
entry and its text, date and place in the car's note; a track whose title (before a colon) is the name is used, else
one is added. The closed and taken entries stay in an archive (`wishes-v5.json`, `think-v5.json`, `todo-v5.json`
and their histories) that an old ref still reads: a car's `from` shows the entry, and where it moved. The schema is
told by `trains.json` (stamped last, the gate), by `tracks.json` in a depot that never wrote a train, and by the
queues of before while they are still there; `migrate` names the file it went by.

A depot from before SQLite keeps its state in files: JSON documents (`tracks.json`, `stack.json`, …) and JSONL
histories beside them. `depot2 migrate` (or the first command that writes) moves them into `depot.sqlite3`: the
schema steps above run on a copy in a work folder, the whole is loaded into a new database (the archives the steps
write become its [texts](#texts), never files of the tree), every document and history is read back and compared, and
only then does the new database take its place. A database of an older schema goes the same way through its export,
and the database of before is kept beside the new one as `depot.sqlite3-schema-N`. Cut short anywhere, the depot is as
it was; no command makes an empty database beside a depot's files. `depot2 db export DIR` writes everything the
database holds back out as those files (the way back, or a text copy for a backup).

One rule decides which file a move takes off the disk, for every move of `migrate` (this one, and the data step `tree`
below): only a file the depot wrote itself, whose very bytes a commit of its own wrote at its path. The depot makes
each commit in its git as itself, `depot2 <depot2@localhost>` (author and committer, whatever the caller's git settings
say), so a person's commit, even of a file at the depot's place, is never one of them. Such files leave in one commit,
and the line says the depot's git keeps them. Any other file stays where it is, its data in the database, named in one
line with why: a person's file, one changed since the depot's commit, and every file of a depot with no git — a depot
with no git keeps every file it had. Once the database is there, a file of before beside it is a copy: nothing waits
for it, no command reads or takes it, nothing removes it, and `migrate` names one that differs from the database in one
line (one the same says nothing). To have files of before taken in, lay them in a depot with no database yet.

`migrate.auto: false` keeps every such move a person's: a command that writes then refuses (nothing written, the
message names `depot2 migrate --dry-run` and `depot2 migrate`) while a migration waits, as a reading waits; only
`depot2 migrate` moves the data. For a depot that matters, where a new depot2 may arrive before the person who moves
its data (a merge runner or a background job could otherwise be the first writer).

## The cars' files

A run leaves files besides its pull request: screenshots, builds, logs. Their one place is the config's
`artifacts.dir` (a path from `/` or `~`; null, the default, is off): a folder per car, named by the car's branch
(`tr-0001-2` when it has none), with a sketch's and a plan's word first — `sketch-tr-0001-2`, `plan-tr-0001-2` — so
that their files stay apart from the build's. A good place is `~/.local/share/depot2/artifacts`, beside the default
depot: keep it outside the depot's directory, so that the depot's git and its backup never carry those files.

`agents start` makes the run's folder when it is not there (and `artifacts.dir` itself), its owner's alone (0700),
records its name in the agent (`files`) and prints it (`the run's files: ~/…/tr-0001-2/`), for the orchestrator to
hand to the run; a folder that is there is left as it is. A folder that cannot be made stops nothing: the start is
recorded, and its answer says why. The runs (and the orchestrator) write there. Nothing in depot2 ever deletes or
rewrites anything in it — not `agents stop`, not a car's arrival, not `merge prune-worktrees`: a folder leaves only
by the owner's word, by hand.

`depot2 artifacts` prints a row per folder, the newest first: its car (the car an agent's start made it for; else the
car or stack object whose `branch` is the folder's name, a sketch's or plan's word before it; else the name read as
`[<word>-]tr-NNNN-<car>`; else «no car»), the car's stage, the number of files, their size and the newest file's date.
`depot2 artifacts --car REF` lists the files of one folder (REF is its name) or of every folder of a car
(`tr-NNNN:N`, `st-NNNN`), the newest first, at most 1000 a folder. Both only read, without the depot's lock, and never
make a folder. The web view's Queues tab draws the same table under the queues; a click on a row lists its files. It
shows names, sizes and dates alone and serves no file; nothing follows a symbolic link (a link is not listed either),
a name that starts with a dot is left out, and a folder is opened only as one the listing found in `artifacts.dir`,
never by a path a request names.

**The car's worktree.** With `agents.worktree` on (null, the default, is off: the runs make their own), `agents
start` of a build or a mergefix — and `agents role` that makes a locomotive's run one — makes the car's worktree
where the merge queue looks for it, `merge.worktrees/<branch>` (the locomotive's branch), from the main clone
`merge.clone`: the branch as the clone has it, else as `merge.remote` has it, else a new one from
`merge.remote/merge.base` that tracks nothing. In it each dependency folder the config names — `{"links": [{"dir":
"node_modules", "lockfile": "package-lock.json"}]}` — becomes a link to the main clone's folder while the lockfile
is the main clone's; where it differs there is no link, and the run makes an install of its own. A run that changes
the lockfile does the same: it removes the link (the link alone: nothing is ever installed through it, into the main
clone's folder) and installs its own. The answer says what was done, the agent records the path (`worktree`, in
`agents show`, `agents --json` and the hand-over), and a worktree that is there is left as it is (only a link that
is missing is added). One that cannot be made stops nothing: the start is recorded, its answer says why. When the
run is over, `agents settle` removes its own installs (a folder of `links` that is a folder, not a link; it is
rebuilt from the lockfile), unless another live run holds the worktree; its finish row says what went
(`dropped`). Nothing else in a worktree is touched; the merge queue removes the worktree after the merge.

## Rules for builders

depot2 keeps no rules of its own: a project names the Markdown files its builders follow in the config's
`rules.files` (a list of paths from `/` or `~`), and the depot shows them. `depot2 rules` lists them — each one's
title (its text's title: its first heading, else the file's name), path, size and date — and `rules --json`
carries their texts; the web view shows them on its Rules tab, a fold per file, drawn as a brief is. A file is shown
only as a brief is: a `.md` document of `web.docs.dirs`, at most 2 MB of it. A rule is a text of the database (kind
`rule`): it comes in when `agents start` hands it on or `texts sync` meets it, and the list and the Rules tab read the
database, never the file; a rule not brought yet says which command brings it. Any other file (not `.md`, not a
document of `web.docs.dirs`, not there) is listed with the reason, and nothing of it is read. No request names a path: the list
is the config's alone.

`agents start` (and `agents hand`) hands them on from the database: each file shown (the same check) comes in as a
text of kind `rule`, or as a new version when it changed, and a line
`rules, read from the database: `depot2 texts show <path> --version N` (version N), …` under the run's folder names the command
that reads each and its version (the paths as the config names them, in their order); the paths are also recorded in the
agent (`rules`, in `agents show` and `agents --json`) and in its start's history row. A file not shown, or one the
database refuses (a binary, over `texts.max_bytes`), gets its own line, `⚠ rule <path> not handed to the run: <why>`;
when `rules.files` names no file, the answer says nothing of rules.

**A role's own list.** `rules.roles.<role>` (as `models.<role>`) names the files a run of that role is handed in place
of `rules.files` — a checker its own rules, say — and a role not named (null) takes `rules.files`. The one rule holds
for every hand-over (`agents start`, `next`, `role`, `resume`, `hand`): the role the run is given the car in picks the
list. `depot2 rules`, the Rules tab and `texts sync` take every file of both, each once; a file of a role's own list
carries its roles (`roles` in `rules --json`, `(rules.roles.<role>)` after its path), and `own` names the roles with
a list of their own.

```json
"rules": {
  "files": ["~/project/docs/build-rules.md", "~/project/docs/reading.md"],
  "roles": {"check": ["~/project/docs/check-rules.md", "~/project/docs/reading.md"]}
}
```

## Connecting your project

The config is read in layers, each deep-merged over the one before:

1. the defaults (`depot2/config.py`, `DEFAULTS`: every key with a comment);
2. the project's config file, when `$DEPOT2_CONFIG` names one (it can live in the project's repository);
3. the depot's own `config.json`;
4. each `--set key.path=value` of the command line (values parsed as JSON when they parse).

`depot2 config` prints the effective values. The keys a project usually sets:

| Key | Default | What it is |
|---|---|---|
| `project.name`, `project.description` | `example` | the project, in a line, for the team rounds |
| `repo` | null | the project on GitHub, `owner/name` (pull requests, CI, the merge queue) |
| `pr_repos` | `[]` | other repos on GitHub (`owner/name`) the cars open PRs in too, a tool the project ships with: the principles' marks read a car's PR in the repo kept with it (`--pr https://github.com/OWNER/NAME/pull/N` on `stack add|set` and `tracks car add|set` keeps `pr_repo` on the record; a bare number keeps none), else in the one whose PR N has the car's branch for its head, `repo` first; `round --kind review --pr N` reads PR N there too, by the branches of the cars with PR N (another repo's PR: the passes read the project's origin/main) |
| `merge.clone`, `merge.worktrees` | null | the main clone; where a PR's branch has its worktree |
| `merge.remote`, `merge.base` | `origin`, `main` | the remote and the base branch |
| `merge.ci_workflow` | `ci.yml` | the workflow whose runs gate a PR and the merge commit |
| `merge.deploy_job` | null | the job of that workflow that deploys; null: no deploy to wait for |
| `merge.site_check`, `merge.site_ok` | null, `[200]` | a command that prints the site's HTTP status, and the good ones |
| `merge.smoke` | null | the smoke check after the deploy, run in the main clone |
| `merge.after_resolve` | `[]` | commands run after a prepared resolution, before the merge commit |
| `merge.auto` | all off | the queue's own conflict rules: `generated`, `snapshots`, `golden`, `union` |
| `merge.cd_fallback`, `merge.ci_fallback` | null | the spare runner pools (see the comment in `config.py`) |
| `merge.fallback_attempts_max` | 3 | a run's attempts the spare pool takes, one at a time; past it the job waits for the main pool |
| `plugins` | `[]` | the project's hooks (below) |
| `executor`, `executor_bin`, `model`, `effort` | the bundled adapter, null… | the runner of capped calls and runs (below) |
| `agents.projects` | null | where the executor keeps its runs' logs |
| `agents.bg_max_min` | 240 | how long a run whose turn ended while background work of its own runs (**awaits background**, `background`: alive, never settled) is waited for since its last line; after it the run is over all the same (that work never reported); null: no bound |
| `agents.worktree` | null (off) | `agents start` of a build or a mergefix makes the car's worktree, linked to the main clone's dependency folders ([The car's worktree](#the-cars-files)) |
| `agents.usage_cmd` | null (`--usage` only) | a command that prints the usage window's share as its first number (`0.62`, `62`, `62 %`): `agents start`, `next`, `role`, `resume` and `hand` without `--usage` read the window by it; `--usage` beats it; a team round reads it before its first call |
| `agents.ctx_max` | null (off) | the context ceiling, in tokens, of a run that gets its next car: over it `agents next`, `agents role` and `agents resume` refuse (soft) with the `agents hand` that gives the rest to a fresh run |
| `models.sketch`, `models.plan`, `models.build`, `models.docs`, `models.mergefix`, `models.check` | null (each: `model`) | the model a run of that role is started with (`agents start` prints it); a car's own model beats it (not a check's: that run is not the car's), a locomotive's run takes `locomotive.model` |
| `locomotive.model`, `locomotive.effort` | null (none named) | what a locomotive is best run with by default; another one on a car only with a reason |
| `locomotive.capacity` | `{"*": 4}` | how many cars a locomotive pulls, by its model (`"*"`: any other); null: no limit |
| `locomotive.sizes`, `locomotive.solo` | `["S", "doc"]`, `[]` | the sizes a pulled car may have; what rides alone (tracks, cars, trains) |
| `stack.slots`, `stack.queue_max`, `stack.post_max` | 4, 10, 4 | the stack's sizes: its lines, its queue, its post-stack |
| `gates.dor`, `gates.dod` | every item | the gates' items |
| `gates.principles_by`, `gates.principles_since` | `author`, null | who gives the priority 1 marks the gates count: the PR body's lines (`author`) or a fresh run at the stage *check* (`check`, [How it works](#how-it-works)), whose stage also counts the depot's own scan of the PR's head for the DoD's `scan`; the cars handed in before the day (YYYY-MM-DD) keep the author's, null: every car |
| `gates.check_beside_build` | `true` | a check starts while the run that built the car is still live, once the car is at the stage *check* with its PR; `false`: only after that run is over |
| `gates.recheck_by_fix` | `true` | a check after another judges what was violated and what the fix since touches, and the other marks stand ([How it works](#how-it-works)); `false`: every check is a whole one |
| `gates.mem222_since` | null | the day (YYYY-MM-DD) from which a filed check must carry the sub-section «222» with its `searched` line; null: not required ([How it works](#how-it-works)) |
| `gates.scan`, `gates.scan_args`, `gates.scan_timeout_s`, `gates.scan_dirty` | null, `["{dir}"]`, 1800, null | the one private scan of a PR, the depot's own, of its head at the stage *check* (`{dir}`: the head's tree, a plain folder): its command (last line exactly `CLEAN`; null: not set, which holds the gate only with `gates.principles_by: check` — with the default `author` no scan runs and the words count; `false`: none, the words count), its args, its time limit, the word its last line starts with when it found something (null: any other last line with exit 0 or 1 is dirty). The merge queue has no scan of its own; the old `merge.scan` and `merge.scan_timeout_s` are read as these, `merge.scan_args` and `merge.trial_scan_args` are dropped, each with a warning |
| `usage.mtok_per_pct`, `usage.sizes`, `usage.stop_at` | 10, …, 0.9 | the effort unit (below) and the stop for new runs |
| `language` | `en` | the language of every message: `en` or `ru` (`$DEPOT2_LANG` beats it) |
| `command` | `depot2` | how the command is typed in every hint, in `--help` and in the web view: a project that runs depot2 through its own entry point names that one (`python3 tools/run.py`) |
| `characters` | null (no team) | the team of the rounds (`examples/demo/config.json` has one) |
| `deep_repo.clone`, `read_dirs` | null, `[]` | what a team round may read |
| `repair.bugs` | null | a Markdown bug table whose first column is the bug's id |
| `web.hosts`, `web.docs.base`, `web.docs.dirs` | `[]`, null, `[]` | more names of this computer for the web view; where its briefs live |
| `backup.git.*`, `backup.*` | push off until a remote exists | the depot's own backup (below) |
| `artifacts.dir` | null (off) | the cars' files: a folder per car, named by its branch ([The cars' files](#the-cars-files)) |
| `rules.files` | `[]` | the project's rules for its builders, Markdown files ([Rules for builders](#rules-for-builders)) |
| `rules.roles.sketch`, `.plan`, `.build`, `.docs`, `.mergefix`, `.check` | null (each: `rules.files`) | a role's own rules, handed to a run of that role in place of `rules.files` |
| `tracks.archive` | null (off) | the archive track, `tr-NNNN`: the one track an arrived car moves to ([Tracks and trains](#tracks-and-trains)) |

**The effort unit.** Spend is stored in MTok: millions of price-weighted input-equivalent tokens (input x1, cache
write x1.25, cache read x0.1, output x5). It prints as `X%UW (Y MTok)`: the share of a usage window, at
`usage.mtok_per_pct` MTok per percent. Set it to your runner's own budget; the sizes of cars (`usage.sizes`) are in
`%UW`.

A minimal project config:

```json
{
  "project": {"name": "Acme", "description": "a web shop for garden tools"},
  "repo": "acme/shop",
  "merge": {"clone": "~/src/shop", "worktrees": "~/src/shop-wt", "ci_workflow": "ci.yml",
            "deploy_job": "Deploy",
            "site_check": ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "https://shop.example/"],
            "smoke": ["make", "smoke"]},
  "plugins": ["~/src/shop/tools/depot2_hooks.py"],
  "stack": {"slots": 2}
}
```

With it, depot2 runs no private scan of a PR: the DoD's `scan` counts the author's word (`stack post --scan`). For the
depot's own scan of each PR's head, add `"gates": {"principles_by": "check", "scan": "~/bin/my-scan"}`; a car then
passes the stage *check* ([How it works](#how-it-works)).

## Plugins (hooks)

A plugin is a Python module named in `plugins` (a module on the path, or a path to a `.py` file). It defines any of
these functions; depot2 calls them in the order the plugins are listed (`depot2/hooks.py` has the contract):

| Hook | Called | Returns |
|---|---|---|
| `smoke_verdict(code, out)` | after `merge.smoke` ran (`code` None: it timed out) | `(ok, summary)`, or None to let the next decide |
| `after_merge(cfg, entry)` | the merge queue's last step | `{"line": "…", …}` for the report, or None |
| `snapshot_test(path)` | `merge.auto.snapshots`: which test a snapshot file is | a test path, or None |
| `round_context(cfg, kind)` | building a team round's bundle | `[(title, text), …]`, or None |

`examples/plugins/example_checks.py` is a neutral example of all four. A project's own checks — its smoke output, its
reports after a merge, its file layout — stay in the project, as its plugin.

## Executors

depot2 never runs a model or an agent itself; an executor does. The config's `executor` names a module with three
functions (`depot2/executors/__init__.py` has the interface):

- `run_call(spec, cfg, validate=None)` — one capped call (a team round's pass, a reflection): the prompts, the
  answer's JSON schema, the read-only tools and dirs, the turn and spend caps, the timeout; a result, or `CallFailed`
  (refunded, the round goes on) or `FatalError` (stop; never retried);
- `find_transcript(cfg, run_id)` and `read_transcript(path, tail)` — a run's log, for `agents attach|show|list`.

The runs themselves are started by whoever orchestrates the work: `depot2 agents start <car> --role build --usage N`
asks the gates (the car's stage, the role, the usage window's stop, one live run per car and its checker) and gives a
line, the run's folder and the builders' rules to hand to it. Without `--usage` the window is read by the config's
`agents.usage_cmd` (a command that prints its share first; null, the default: `--usage` is needed): the answer says so,
and the history row has `usage_read`; `--usage` beats the reading. `depot2 agents set ag-N --usage X --why «…»`
corrects the window a record started with (a reading typed wrong); its history row (`set`) keeps the one before
(`was`). `depot2 agents attach ag-N <run id>` links the run to its log; the depot reads the log when asked and books
the spend on the car by its turns. A reading (`agents`, `agents show`, their `--json`, the web view) reads the logs of
the runs it shows (the live ones and those over, not settled; `--all`: every one) without the state's lock and writes
nothing: a run that is over shows «not settled», with the spend not booked yet counted from its log (the web view: a
badge of its own beside the state). `depot2 agents settle` books it under the lock and commits, and so does every
`agents` action that writes, first thing. The runs themselves may be given `agents` and `agents show`: they never write
to the depot.

**The spend, by the turns.** A booking takes the turns of the log after the last one booked (`booked_upto` on the
run: the turn's number and time, and the bytes read) and no other, with one rule for every role and every end: a
run is booked when its log says it finished or `agents stop` records it, and again when a finished or stopped run
was resumed (a message after its hand-back) and rests — its log says it finished again, or it is silent for
`agents.silent_min`. So a resumed run's turns reach its car, and nothing is booked twice: the bookings of a run add
up to its log's MTok. Only the logs longer than the bytes read at their last booking are opened. A run whose car is
gone keeps what could not be booked on its record (`booked_upto.unbooked`) and a ⚠ line says so. The log's turns
also give the context (the tokens the model read in a turn: input, cache write, cache read): `agents show` and
`agents --json` have the run's context now and its peak (`ctx`, `ctx_max`) and what is not booked yet
(`unbooked_turns`, `unbooked_mtok`; `unsettled`: over, not settled yet); a car keeps the peak of its runs and the
newest booked turn's (`ctx`), and `car show` (and its `--json`, `spend`) adds a live run's context now. Every such
number goes out with its text beside it, as the tables write it (`spent_text`, `booked_text`, `unbooked_text`,
`by_car_text`, `ctx_text`, `ctx_max_text`, `ctx_ceiling_text` on a run; `spent_text` and `ctx_text` in a car's
`spend`): the web view shows these texts and formats no number of its own.

**One run, several cars: its queue.** A run holds one branch and one PR, its locomotive's — the car it starts on —
and gets every other piece of work as a car of its queue (car and role, in order): `depot2 agents carry ag-N REF
[--role R] [--at N]` puts a car in (a car another live run has only in its queue, not started, moves here; one
another run works on, or with a PR of its own, is refused — soft gates; a branch of its own gives way to the run's, by
the locomotive's rule, said in the answer), `depot2 agents uncarry ag-N REF
--why «…»` takes one not started out. One car is in the run's hands at a time: `depot2 agents next ag-N --usage N`
closes the window of the car in its hands, books its turns, and gives the next one — the first of the queue, and after
the queue the locomotive again, for its tail (the PR, its checks, the report). Its gates are a start's: the usage
window, the context ceiling `agents.ctx_max` (the run's context now, its last turn's; over it the answer is the
`agents hand` that gives the rest to a fresh run), and for a car of the queue its role and stage, its DoR, one live run per car and one branch; `--force
--why` passes them, recorded on the window. `depot2 agents role ag-N ROLE` keeps the run and the car in its hands
and changes the role (a sketch, then its build) through that role's gates — on the locomotive a start's, a build
going onto a line first; never to `check`, nor `agents carry` in it: a check is a new run of its own. Both print the message the orchestrator sends the run (its executor's message to a run
that rests, e.g. SendMessage): the car, its title, its brief (the command that reads it from the database and its
version: [Briefs](#briefs-in-the-database)), what to do at its end. The depot still starts and stops
nothing. A run started on a locomotive that pulls cars ([Tracks and trains](#tracks-and-trains)) gets them as its
queue, in order, in its role (one another live run works on stays there, said; one an earlier run of the locomotive
handed in — moved on from it, or handed it back before its `agents stop` — is delivered and stays out, said with the
`agents carry` that gives it again); a car coupled later goes into the live
run's queue too, one uncoupled leaves it; `agents start` prints the model the run is started with and where it
comes from — the car's own; a locomotive's, `locomotive.model`; any other car's role's, `models.<role>`; else the
config's `model` — and the effort (the car's own, a locomotive's default, else `effort`), and its history row keeps
them (`model`, `model_from`, `effort`). A pulled car gets no build run of its own, and a run gets
no car another locomotive pulls (its work lands with that one's PR). The web view's Lines tab shows the same for every
run: its cars in order (✓ handed in, ▶ in its hands, ○ its queue) with the spend booked on each (`by_car`), its context
now, its peak and the ceiling, what of its spend is booked on the cars and what is not yet, its files' folder and the
rules it was given. A paused run has a colour of its own and says why («paused (…)»; the panel adds when, by whom and
`agents resume`); a run that took over a locomotive's rest says «taken over from ag-N», the one that gave it «handed
over to ag-M», on its card and in its panel.

**The spend, by the windows.** Every turn goes to the car that was in the run's hands at the turn's time (`windows` on
the run: car, role, from, to, by); a turn outside every window — the reading before the first, a resumed run's turns
after its end — goes to the locomotive. So the start and the tail are the locomotive's, each car of the queue gets its
own work, and a car's `spent_mtok` is the sum of its windows at every run. A booking takes the turns after `booked_upto`
as before and splits them by car: a history row per car (`agent_spent`, with `windows` and the whole booking `of_mtok`
when the run has several cars), and `booked.by_car` on the run. A run that hands a car back with more to get — a car in
its queue, the locomotive's tail, or a car the depot gave it after that hand-back, its message not sent yet — is
**waiting** (`waiting`), not finished: its turns so far are booked, its line stays. A car of its queue that has arrived
meanwhile (with its locomotive, or on its own) is no work to get: `agents next` passes it by and it leaves the queue.
One rule for a single car and a locomotive: a run whose queue holds only cars that arrived — a locomotive whose run
built every pulled car in its one PR, once that PR is merged — has nothing to get, and its settle finishes it; `agents
carry` and `agents next` still give it its next car (it reopens). A run whose turn ended while background work of its
own runs — a command or an agent it started in the background, a watch, none of them closed by its notice, its stop, the
run's hand-back or (a watch) its expiry, by its log — **awaits background** (`background`), not finished either: alive
on its car and its line, a settle leaves it, and it resumes when that work is done (up to `agents.bg_max_min` after its
last line). An agent it started is done by its hand-back or by a notice that it stopped; one that says it stopped to
wait for background work of its own is not. A record from before the windows had its car in its hands from its start to
its end.

**One run, one record booking it.** `agents attach` takes the run of a record that is over (finished or stopped) on
the same car — a sketch and its build by one run, started as two records: the new record books from the turn the old
one booked up to (`run_from`), the old one books no more (`run_to`), and nothing is booked twice. A live record keeps
its run (`agents stop` it, or `agents role` it); a record on another car gives none (`agents carry` the car to it).

**A pause, and the hand-over.** `depot2 agents pause ag-N --why «…»` gives the run nothing until `depot2 agents resume
ag-N --usage N`: its record stays live and its line its own, and a hand-back at its pause is no end (**paused**,
`paused`; its turns are booked as a waiting run's). When the run has not handed back yet, the depot prints the message
for it: bring the car in its hands to a commit, push it, hand back a short report. `agents next` and `agents role`
refuse a paused run; `agents carry|uncarry` still change its queue. `agents resume` has the gates of `agents next`
(the window, the context ceiling; a car of the queue in its hands: its role and DoR, one live run, one branch) and
prints the message that sends the run on. `depot2 agents hand ag-N --usage N --why «…» [--next] [--to ag-M]` gives
the rest of the run's locomotive, whole, to another run — a started car leaves a run no other way, its commits being
on the run's branch. A new record on the same locomotive (its branch and PR, its stack object and line, its run's
folder, its model and effort) takes the old record's windows, each marked with the run that had it (the cars handed
in), the car in its hands and the rest of the queue; with `--next` the car in its hands was handed in, as `agents
next` takes it, and the new record gets the next one. The old record is stopped (`stopped.hand_to`), its turns booked
on its cars; turns its run writes later still reach its locomotive, as a stopped run's — nothing is lost, nothing is
booked twice. The new record is for a fresh agent: the depot prints **the hand-over**, the text to start it with — the
locomotive and its brief, the branch and PR, the run's folder, the cars handed in (their commits on the branch, each
with its ref in its title), the car in its hands, the rest and the locomotive's tail — and the agent is attached as
any (`agents attach`). With `--to ag-M` it takes the run of that record instead — over (finished or stopped) and
resting — from the turn it booked up to (`run_from`, as an attach takes one), and the hand-over is the message for
that run. Its gates (soft, `--force --why`): the usage window, the context ceiling of the run that takes it, a car of
the queue its role and DoR, one live run per car, one branch, and the old run rests (one that still works is paused
first). The history keeps `pause`, `resume` and `hand` (a row on each record, with `to` and `from`).

**Catching up the bookings of before.** A depot that booked a run once, at its first end, missed the turns of a run
resumed after it. `depot2 migrate --dry-run` prints by car what its runs' logs have beyond their bookings — the
cars, the runs, the MTok and %UW to add — and the runs it skips with why (never attached, the log gone or empty, a
log shorter than its booking, a car that is gone); `depot2 migrate` books them once, each row marked «read on from
the transcript» in the tracks' history, and gives every run `booked_upto`. Run again, it finds nothing to do. Unlike
the schema steps, no other command runs it: it waits for whoever decides that the depot books it.

**Who needs one.** Only the team rounds (`round`, with its brainstorms and solo rounds) and `reflect` make calls,
and only `agents attach|show|settle|list` read a run's log. The stack, the cars, the trains, the gates, the merge
queue, the backup and the web view work without an executor; a depot with no team (`characters` null) and no
attached runs never starts one.

**The bundled executor: Claude Code.** `depot2/executors/cli_agent.py`, the default `executor`, runs Claude Code
headless. `executor_bin` is the command that starts it (`claude`; null refuses every call); `model` and `effort` go to
every call as they are (`effort` is left out when null). One capped call is one process in its own process group,
with the user prompt on its stdin:

    claude -p --safe-mode --restricted --strict-mcp-config --disable-slash-commands --no-session-persistence \
      --output-format stream-json --verbose --permission-prompts none [--model M] [--effort E] \
      --system-prompt-file FILE --json-schema SCHEMA --max-budget-usd USD --tools Read,Grep,Glob \
      [--add-dir DIR …] [--disallowedTools RULE …]

- no project instructions, settings, hooks, plugins, MCP servers, skills or slash commands reach the call, nothing is
  saved to resume, and anything that would ask for a permission is denied;
- the system prompt and the answer's JSON schema are depot2's; the tools are read-only (`tools`: Read, Grep, Glob or
  fewer; a reflection gets none), confined to the round's dirs (a snapshot of `deep_repo`, and `read_dirs`) with `deny_read` on top;
- `--max-budget-usd` is the call's cap in MTok x `usage.usd_per_mtok`, since the runner takes its cap in dollars; the
  runner has no turn-cap flag, so depot2 counts the tool turns in the stream and kills the process group at the cap or
  the timeout;
- the child's environment is the caller's without `CLAUDECODE`, any `CLAUDE_CODE_*` variable, `ANTHROPIC_API_KEY` and
  `ANTHROPIC_AUTH_TOKEN`: a call started from inside another session inherits neither that session nor an API key, and
  runs on the runner's own login.

From the event stream depot2 reads the tool uses (for the turn cap), the rate-limit events (the shares of the runner's
usage windows: a round stops before a call that would take a window past `round.stop_at_utilization`; its first call,
which no answer has told the window yet, is checked against `agents.usage_cmd`'s reading, or goes unchecked with a
line that says why) and the final result (its token usage, its cost and the structured answer). A login, quota or API
error, a rejected rate limit, or a runner that exits without a result is fatal (`FatalError`: the round stops, nothing
is retried); the turn cap, the timeout, the budget cap and an answer that breaks its schema fail only that call
(`CallFailed`: refunded, the round goes on).

**Run logs.** `agents.projects` is the folder the runner keeps its sessions in (for Claude Code, `~/.claude/projects`).
`agents attach ag-N <agentId>` finds `<agents.projects>/*/*/subagents/agent-<agentId>.jsonl` (or takes
`--transcript PATH`); `agents show|list` read that file and the `.meta.json` beside it on demand, from where the last
read stopped: the turns (each with its time, its price in MTok and its context), the last tool calls with short
arguments, the token usage (weighted into MTok), finished or stopped. Nothing else in the log is read. The spend a
command takes from a log by hand (`--transcript FILE` of `stack set`, `tstack set`, `tracks car set`) is the same
reading's: one reader, the executor's, for a run's bookings and for that flag.

**Another runner**, with `tests/fake_executor.py` as the model:

- a runner that speaks the same stream (one JSON event per line: `rate_limit_event`, `assistant` messages with their
  `tool_use` blocks and `usage`, a final `result` with `usage`, `total_cost_usd` and `structured_output`) needs only
  `executor_bin` pointed at it. `tests/fake_executor.py` is the smallest such runner: it answers the schema with its
  minimal value and has a mode for every failure the adapter tells apart (the tests run every round through it);
- any other runner is a module of its own with the three functions, named in `executor`. `run_call` gets a `CallSpec`
  (`depot2/executors/__init__.py`: the prompts, the schema, the tools, the dirs, the caps in turns, MTok and seconds)
  and returns a dict with `structured` (the answer), `usage` (`input`, `cache_write`, `cache_read`, `output`; or
  `cost_usd` alone), `status`, and `utilization` / `week_utilization` (window shares, 0-1) when the runner reports
  them; it raises `CallFailed` or `FatalError` with that dict. `find_transcript` returns a log's path;
  `read_transcript` returns `{turns, mtok, first_at, last_at, actions, finished, background, waits_bg,
  stopped_by_user, per_turn, ctx, ctx_max, bytes}` (`background`: its own background work still open; `finished`
  false and `waits_bg` true while its turn ended with some) — `per_turn` is every turn in order, `{at, mtok, ctx}`, which the bookings count — or None.
  The modes of `tests/fake_executor.py` are the failures such a module has to tell apart.

## Storage and search

SQLite is the only operational state backend. New depots use `<state>/depot.sqlite3`; there is no JSON/JSONL fallback,
state-file importer or automatic JSON export to Git. `config.json` and CLI/HTTP JSON formats remain supported.
The earlier snapshot database schema is deliberately unsupported: the current demo is disposable and is recreated.

Tracks, cars, aliases, trains, stack objects, planning queues, principles, agents and merge entries have their own
SQL tables. Dependencies, notes, train membership and stage transitions are ordered child rows. Token transactions,
decisions and other events are append-only rows. Extensible structured metadata uses typed attribute rows rather than
serialized JSON. The existing application dictionaries are detached views of these rows; saving a changed collection
updates only changed records and relationships. Record IDs stay stable when unrelated records change.

The rows are the state. For reading, each document also keeps a JSON snapshot and each history event its JSON body,
written in the same transaction as the rows, so a read is one query: a derived copy, like the search index. Any change
to a resource's rows, through depot2 or plain SQL, drops its snapshot (triggers), and the resource is read from its rows
until it is written again or `depot2 search --rebuild` makes the snapshots anew; `depot2 db check` compares each
snapshot with its rows. A command or a web request reads each resource once and hands every reader its own copy.
A command that writes runs in one transaction under the state's lock, and prints only after it: what it says is
held until the transaction commits, so a reader that goes away early (`depot2 tracks car add … | head -1`) never rolls
the write back, and the command still ends with 0.
A database of an earlier storage schema (4, before each text's body was kept once; 3, before the [texts](#texts); 2,
before the snapshots) is read but never written: `depot2 migrate`, or the first command that writes, moves it through its export into a new database and keeps
the old one beside it.

Connections enable foreign keys and use a configurable lock timeout. Local SQLite uses WAL; web responses read a
consistent snapshot. State and history share a transaction. Long-running commands retain their existing checkpoints.
Unsupported database schema versions are refused rather than silently replaced.

### Creating and checking a depot

```sh
depot2 init                             # create an empty SQLite depot
depot2 db status                        # backend, record counts and embedding readiness/errors
depot2 db check                         # integrity, foreign keys; each JSON snapshot against its rows, each text's
                                        # head against its version, each body against its sha256, the chunks against
                                        # the bodies shown
depot2 db backup /safe/new-backup.sqlite3 # consistent, portable database snapshot
depot2 db export /safe/new-folder        # every document and history as JSON/JSONL files, every text's versions as
                                        # their bytes (the way back from SQLite)
```

Use the same `--state DIR` or `DEPOT2_STATE` for these commands. Database-only backups contain structured state,
history and search data. To restore, stop destination processes, place the backup in a new depot as `depot.sqlite3`,
and copy configuration and artifacts separately. Run `db check` before use. Encrypted full-depot backups include a
consistent database snapshot and portable local storage settings, including when the live database is external.
Git backups contain configuration and file artifacts, **not database state**.

To discard an existing Docker demo and seed the new schema directly with fresh test data:

```sh
docker compose down --volumes            # deletes this Compose project's disposable demo data
docker compose up --build -d
```

The first start runs `examples/demo/make-demo.sh`; every demo record is written directly into SQL tables.

### Inspecting the database

In the default Docker setup, the database is `/data/depot/depot.sqlite3` inside the `depot` container.
Check its status and create a consistent snapshot to inspect on your computer:

```sh
docker compose exec depot python3 -m depot2 db status
docker compose exec depot python3 -m depot2 db backup /tmp/depot-view.sqlite3
docker compose cp depot:/tmp/depot-view.sqlite3 ./depot-view.sqlite3
```

The backup target must not already exist; choose a new name for each snapshot. Use the backup command to capture
committed data consistently while the application is running. Open the copied snapshot in a SQLite viewer, or,
if the `sqlite3` command is installed on your computer, start a read-only session:

```sh
sqlite3 -readonly depot-view.sqlite3
```

```sql
.tables
.headers on
.mode column
SELECT id, title FROM tracks;
SELECT t.id AS track, c.n, c.title, c.status, c.stage, c.priority
FROM cars AS c JOIN tracks AS t ON t.record_id = c.track_record_id;
SELECT name, title, state FROM trains;
SELECT * FROM ledger_transactions LIMIT 10;
.schema cars
.quit
```

The snapshot shows the state at backup time. Database-only backups omit configuration and Markdown/log artifacts;
keep those separately when backing up the whole depot.

### Choosing the database location

The default `storage.backend=sqlite` uses a local file. Set `storage.path` in `config.json`, or `DEPOT2_DB_PATH`, to
choose another local directory or Docker volume. Relative paths resolve under the state directory.

For a database on another server, use a SQLite-compatible **libSQL server**:

```sh
pip install '.[remote]'
export DEPOT2_DB_URL=https://your-libsql-server.example
# Supply DEPOT2_DB_AUTH_TOKEN through your environment or secret manager.
depot2 init                             # initialize an empty remote database
```

Equivalent config fields are `storage.backend=libsql`, `storage.url`, `storage.token_env` (default
`DEPOT2_DB_AUTH_TOKEN`) and `storage.timeout_s` (default 10). Do not put credentials in the URL or config. The driver
connects directly over HTTP; no local replica is created. Initialization refuses an unrelated nonempty database.
An unavailable remote database produces an error; it never falls back to local files.

Connection settings select a database; they do not copy it. Use a consistent backup to move local state.
The remote database does not synchronize configuration, Markdown, raw logs or worktrees. These remain on the
application host. A SQLite file on a network filesystem is not a remote-server backend.

For Docker, set `DEPOT2_EXTRAS=remote` (or `vector,remote`) before rebuilding. Compose passes `DEPOT2_DB_PATH`,
`DEPOT2_DB_URL`, `DEPOT2_DB_AUTH_TOKEN` and `DEPOT2_EMBEDDING_API_KEY`. A custom local path must be writable and mounted.

### Searching

```sh
depot2 search "index ranking" --json
depot2 search '"query parser"' --type car --stage sketch --limit 10 --offset 0
depot2 search --rebuild                 # rebuild derived indexes from authoritative records
```

FTS5 searches titles, descriptions and notes across tracks, cars, trains, stack objects, planning queues, principles,
agents, decisions and orders, and the [texts](#texts), in one index and one query. Words are combined with AND. A word
typed without quotes and at least `search.prefix_min` letters long (default 4) is found by its beginning (`brief`
finds `briefs`); in quotes a word or a phrase is found as it is (`"brief"`; `search.prefix_min: 0` finds every word as
it is). Results include stable references, type, stage/status, title, excerpt and score; a text gives one hit, its
best chunk (`type` is the text's kind, `ref` its owner or its key, plus `key` and `version`). Excerpts are made only
for the results returned. Type/stage filters and pagination are applied before returning results (a stage filter
leaves the texts out: they have none). The read-only HTTP equivalent is
`/api/search?q=index&type=car&limit=10&offset=0`.

**Embeddings are disabled by default.** FTS5 never imports an embedding provider or sqlite-vec. To enable vectors,
install `pip install '.[vector]'` and configure `search.embeddings`, for example:

```json
{
  "search": {
    "embeddings": {
      "enabled": true,
      "provider": "http",
      "endpoint": "http://127.0.0.1:8081/v1/embeddings",
      "model": "your-embedding-model",
      "dimensions": 384
    }
  }
}
```

The HTTP provider accepts an OpenAI-compatible embedding response. A remote API key, when needed, is read from the
environment variable named by `api_key_env` (default `DEPOT2_EMBEDDING_API_KEY`). A local model can use the same HTTP
interface, or `provider` can name a Python module exposing `embed(texts, settings)` and returning one numeric vector
per text. The configured dimensions must match the provider's output.

```sh
depot2 search --rebuild --embeddings     # explicitly generate missing/changed embeddings; retry failures
depot2 search "related search work" --vector --json
depot2 db status                        # inspect ready, pending and failed embeddings
```

Generation is explicit, outside normal writes. Model, dimensions and source hashes prevent mixing incompatible or
stale vectors. Changed records become pending and their old vectors are excluded immediately. Provider failures are
reported by the rebuild command and status; state changes and FTS5 continue to work. Until refreshed, vector results
cover only records with current embeddings. The initial implementation filters candidates, then computes exact
cosine distances locally with sqlite-vec for both SQLite and libSQL, requiring no server-side extension.
MCP integration is deferred to a separate task.

## Texts

The depot keeps its texts in its database too, beside the records: each text with its versions, found by the same
search. One rule says what a text is: bytes that decode as strict UTF-8, hold no NUL and are at most
`texts.max_bytes` long (default 2 MiB). Anything else (a picture, an archive, a binary, a bigger file) stays a file,
kept by its path as before. The content decides; the extension (`texts.extensions`, default `.md`, `.markdown`,
`.txt`, case aside: `X.MD` is Markdown for the walk, the web view and the rules alike) only says which files a walk
over a folder the depot does not own takes (never inside `node_modules` or a folder whose name starts with a dot).

A text has a key, by one rule from its path, for every command that writes, reads or names one: a path at a place of
the depot's own texts (below) is keyed by that place (`rounds/<id>/report.md`), so a depot moved elsewhere keeps its
keys; any other path by itself (from `/`, as a car's brief and as the record keeps it). No key is a folder of another's.
A person names such a place as `depot:<place>` (`depot2 texts show depot:rounds/<id>/report.md`): `texts`, `order done` and every hint print it so, `texts show|log|put`, `--brief`, `--input` and `--context` take it, and any other word is a path from the current folder (a file named `depot:…` is typed `./depot:…`).
Every new version passes the depot's scan before it is written, whoever writes it (`texts put`, `texts sync`, a run's
brief and rules as a run starts, a round's texts, a decision, an order's result, a topic, `migrate`): the one gate is
where a version is born, so bytes the same as the current version's are not scanned again. The text goes into a
throwaway folder and `gates.scan` runs on it with `gates.scan_args` (`{dir}`: that folder) and `gates.scan_timeout_s`:
the same scan of a folder as that of a PR's head and of the backup's push (`depot2/scan.py`). `texts sync` (and the
end of a run, and `migrate`) puts all its new versions into one folder and scans it once; a folder the scan does not
pass is halved until each text it holds is found, and the others are written. A last line other than exactly `CLEAN`
(or a scan that failed, is missing or runs out of time) refuses the text like any other a command cannot take: the line
names the text and says the scan did not pass it, never what it found, and the database keeps the version before (a
meeting reads that one; `order done` and `migrate` write nothing then). With `gates.scan` null the text is written as
before (the gates of the DoD hold); with `false` no scan runs.
Its head says its kind
(`brief`, `rule`, `doc`, `decisions`, `input`, `topic`, `result`, `bugs`, `file`, `round`, `reflection`, `character`,
`resolution`, `archive`), its owner (the record it belongs to, when there is one), its source (the file it was read
from), its current version, size, lines and title (its first heading, else its name), when and by what that version
was written, and since when its source is gone. A version names its body by sha256; a new version is written only when
the bytes differ from the current one's; versions are append-only. One rule keeps the bodies: the same bytes are kept
once, its bytes as they were (a BOM, CRLF kept), whichever paths hold them. A copy of a text at another path (a folder
copied into a car's) is a text of its own over the same body: `texts show` finds it by its path, the search names it,
an edit of either leaves the other as it was, and it costs the database a head and a version row, not a body. The records never hold a body: they keep a key or a path, and a body is read by its key, once per command
or web request.

The texts born in the depot live only in its database, written and read by their keys, never as files: a round's
Markdown (`rounds/<id>/bundle.md`, `report.md`, `prompts/*.md`), a reflection's prompts (`reflections/<id>/*.md`), a
character's `spec.md`, `portrait.md` (each portrait a version of it; `portraits.jsonl` indexes them by sha256) and
`portrait.en.md` (the English summaries), a merge resolution's body (`merge-resolutions/<ours>-<theirs>`, when it is
UTF-8), a brainstorm's topic (`topics/<name>.md`), an order's result (`orders/<id>/<name>`, when it is a text), and
the archives of before (`trains-v1.json`, `<queue>-v5.json` and their histories, `exports/*`, `seed/*`).
The executors' raw streams (`rounds/<id>/raw/`, `reflections/<id>/raw/`) are machine output and stay files, as does a
resolution or a result that is no text (a picture); an executor that reads its system prompt from a file gets a copy of the text
for the call, removed when the round ends. Such texts a depot2 of before left in the tree as files come in once, in
`depot2 migrate` (the data step `tree`, before the step `texts`): each becomes its text (a portrait's `history/vNNNN.md`
the versions of its `portrait.md`, a `vNNNN.en.md` those of its `portrait.en.md`), is read back and compared byte for
byte in the transaction that leaves the step's mark. Only then do the files leave the tree, by the one rule of a move
(above): a file a commit of the depot's own wrote as it is goes, in one commit; any other (a person's, committed by the
person or never; one changed since; every file of a depot with no git) stays where it is, its text in the database the
same, named in one line. Each data step leaves its
mark in the database, and `migrate` counts as pending by the marks alone, never by the disk; a depot born with this
depot2 has every mark from its start. Once the step has run, a file of the tree at such a place (a person's, one git
brought back, a move cut short after its commit) is met by `migrate` and `texts sync` alike, by one rule, over one walk
of the same folders: it comes in when the database holds no text there, is that text when its bytes are a version of it,
and is otherwise named in one line with the command for it (`texts put` takes the file's; a portrait's version of
before: `texts log` lists the portrait's versions, or, with no portrait in the database, `texts put` takes the file laid
at the portrait's place). Neither ever removes it.

```sh
depot2 texts                              # key, kind, owner, version, size, when; a source changed or gone marked
depot2 texts put notes/plan.md --kind doc # a project's file into a text (after an edit, again: a new version)
depot2 texts show notes/plan.md           # its body, its bytes as kept; --version N: an earlier one; --json
depot2 texts log notes/plan.md            # its versions: when, by what, size, sha256, why
depot2 texts sync --dry-run               # every text's source read again (size and mtime first): what would change
```

A file of the project stays its author's draft: depot2 reads it and never writes it. It comes in when a command meets
it (`texts put`, `texts sync`), and again, as a new version, when one meets it changed; a source that went missing
leaves its text as it is, marked gone. Its size and mtime as last read are kept with the head (and in the export):
`texts` marks a source whose size or mtime differs, without reading it; a head without an mtime is not marked, and
`texts sync` reads its source and keeps its mtime. `texts sync` (and `migrate`, once) meets every path the records
name, by the kind the record gives it: a car's and a stack object's brief (`brief`), the rules a run was handed
(`rule`), a round's `--input` and `--context` and a team-stack item's input (`input`, whatever the round's or the
item's kind; also when a round takes them),
the decisions file a round read (`decisions`: the round's record keeps it in a field of its own, as its input and
contexts; a record of before gets it once from `migrate`), a brainstorm's topic (`topic`) and an order's results
(`result`). Beside them it meets `rules.files` (kind `rule`), the documents of `web.docs.dirs` (kind `doc`; `/api/doc`
serves the Markdown among them), every file `bundle.decisions_glob` names (`decisions`; a round reads the newest),
the whole folder `brainstorm.topics_dir` (`doc`: a file a person put there, named by a record or not; a brainstorm's
topic stays `topic`; in the depot's own `topics/` a person's Markdown lies at a place of the depot: it comes in as
that place's text, and one that differs from it later is named, `texts put` takes it; so is a topic's file in a
folder set elsewhere once its text is born), `repair.bugs` (`bugs`) and the
text files of the cars' folders under `artifacts.dir` (kind `file`, owner the folder; also when a run ends; never
node_modules or a dot-folder; the `artifacts --car` listing marks them). A file two of them name keeps the stronger kind, whoever
meets it last: born in the depot, then `brief`, `rule`, `bugs`, `decisions`, `doc`, `input`, `file` (a brief kept in
its run's folder stays a brief, in the git export, when the run ends; `texts put --kind` never lowers a kind). An order's text results (`result`: a picture or a file over
the limit is copied as before) and a brainstorm's topic (`topic`) are born in the database wherever their folder is
set (`orders.results_dir`, `brainstorm.topics_dir`; by default the depot's own `orders/`, `topics/`), keyed by the
same rule, with no file there and no source, so `texts sync` has nothing to miss: the record keeps the key (a
relative folder is read once, from the current one), `order done`, `orders`, `brainstorm list`, a round's plan and
report name such a result or topic by it and the `texts show` command (no file is there), and the round reads its
topic by its key. A record keeps a key, never a word from some folder (a run's rules too: `~/…` expanded): `migrate`
keys the paths a record of before kept, once. One a depot2
of before left as a file, which its record names, is read once — by `migrate` or `texts sync`, whichever meets it
first — and kept as a new one is: the same kind, no source; a result that is no text stays
a file and is counted, not refused. A path the settings name whose text the database
does not hold says why, in one set of words (a brief's gate, `/api/brief`, `agents start`, the rules' list, `/api/doc`,
`repair add`): no file there, a file that is no text (it stays a file), or the command that brings it. A document of
`web.docs.dirs` is one rule for the web view and `texts sync` alike: a file below one of them by its path, one of
`texts.extensions`, no folder or file whose name starts with a dot, no `node_modules`, a link (a folder's or the file's)
only to a place inside the dirs and never back to a folder on its own way. The backup's git export leaves the cars' files out
(the database's snapshot keeps them). A file `texts put` or `texts sync` could not take (not a text, not
there, a name with a line break) is named on stderr with why, and the command ends with 1 (else 0). A car's brief
that is not there and was never taken, which only closed cars name (merged or dropped; no live car, no stack object),
is a warning line on stderr naming those cars instead, and does not change the end (`migrate` says it the same way). `/api/text?key=K` (and `&version=N`) serves a
text, read only: its head, its versions' data and the body.

The current version is cut into chunks at its markdown headings (a section longer than 2000 characters again at a
blank line), and the one FTS5 index reads the records' entries and the texts' chunks together, through a view (no body
is stored twice: a chunk is a byte range of a body some text shows, cut once however many paths hold it; the chunks'
rows lie at 2^40 and above). A chunk is indexed with the name and owner of every text that shows its body and the title
«the body's title › its section», so a copy is found by its owner and its name as the text it copies is; a hit is a
body, and names every path that shows it now (`keys`), the strongest kind first, then by path — the same path
`db check` names a body by. `search --rebuild` makes the
chunks anew, and `db check` compares them with the current versions. The export (`db export`, `backup.git.export`) writes `texts.json` (the heads and each version's
data, no body), `texts/<key>` (each current body) and `texts-versions/<key>/<NNNN>` (each earlier one), as their
bytes; a key from `/` lies below the folder `%2F`. Restoring from the export (its files in the depot's top, then
`depot2 migrate`) brings every version back byte for byte, written out again and compared before the files leave.

## Briefs in the database

A car's or a stack object's brief is a text of the database (kind `brief`; its key is the path the record keeps in
`brief`). The file stays the author's draft: depot2 never writes it. One rule brings it in: the depot meets the file,
it enters (version 1); it meets it changed, a new version enters. It meets it
- in the command that names it: `--brief PATH` of `tracks car add|set` and `stack add|set` (the line printed names the
  version: `brief <path>: version 2`; the same command with the same path after an edit makes the new version), and
  `texts put`;
- in the command that hands it on: `agents start`, `next`, `role`, `resume` (the locomotive's tail is a `next`) and `hand`
  all go the same way: the car's brief and the rules (`rules.files`) are met again, a changed file entering as a new
  version, and the message to the run names the command that reads each, pinned to its version: `depot2 texts show
  <car or object ref> --version N` for the brief (`texts show` leads a car's ref to its brief and to nothing else),
  `depot2 texts show <path> --version N` for a rule. No file there, or a file that stopped being a text, leaves the
  last version, and the message says so in one phrase (as a round's input and the defects table do);
- in `depot2 texts sync`, which takes every path the records name beside every text with a source;
- once in `depot2 migrate` (the data step `texts`): every path the records and the settings name, as `texts sync`
  takes them; a file that is gone or is no text is said. Until then `migrate` counts as pending, as for any other step.

The gates (the DoR's brief and checks, the sketch's `Docs:` line), the locomotive's sections of its pulled cars, `GET
/api/brief/<ref>` (with the version, when and by whom) and the agents' hand-over read only the database: no command of
reading opens a brief's file (the one place that looks at the disk is the gate's refusal, to tell `brief not found` from
`brief not imported`). A car's brief is its own, else its stack object's, by one rule. A record whose brief has no text yet fails its DoR with `brief not imported: <command>`
instead of passing silently; a file edited since the depot last met it shows its text as it was until a command above
meets it. The search finds a brief by its words and answers with the cars and objects that name it (`refs`; `ref` is
the first) instead of the path.

## The state's backup

Git backup covers configuration and file artifacts; by default it does not include SQLite data or SQL command history.
Use `depot2 db backup TARGET` for a database snapshot, or the encrypted archive below for the whole depot. With
`backup.git.export` (a folder of the depot, e.g. `"db-export"`) the push carries the state as well: before each push
the database is exported into that folder as text — the files of before, as `depot2 db export` writes them (keys
sorted, a stable layout: the same data, the same bytes; the backup's own stamps in `.backup/` left out), with the
texts' `texts.json`, `texts/` and `texts-versions/` (each version written once, as its bytes) — and committed on its
own, so the remote keeps the state and a readable history of its changes. Only the files that changed are rewritten,
so each export commit is the diff of the writes since the last one; the database is read in one snapshot outside the
state's lock, which only the commit takes. The writes to the database since the last export (a resource's revision, a
text's version) count toward `backup.git.every_commits` beside the commits. The folder holds a `README` that marks it as the
export's; a folder without one is never written into. To restore from the remote alone: clone it, copy the export's
files (all but its `README`) to the top of a depot with no database yet, and run `depot2 migrate`, which imports them
into a new database (the copied files stay, as the rule of a move says).

The depot can push its own git to any remote you add by name (`git -C <state> remote add backup <url>`;
`backup.git.remote`): after a command, when the remote lacks `backup.git.every_commits` commits, a detached
`depot2 backup --push --auto` pushes them, after the scan of what the push carries and of the files
(`backup.git.scan`: null refuses to push, `false` pushes without a scan). No such remote: nothing happens. A second,
optional way is a daily encrypted archive to a cloud folder through an `rclone` crypt remote defined only in the
child's environment, its keys from `pass` (`backup.remote`, `backup.pass_password`, `backup.pass_salt`; off until
set; `depot2 backup --drive` by hand). The archive includes a consistent database snapshot, configuration and file
artifacts, including when the live database is remote. Raw executor streams are scanned too before the depot's git
takes them; a stream that is not CLEAN goes to a quarantine outside the depot.

## Exits

The log of the ways out: each time something leaves the depot's reach, one row — when, the path (a name the project
gives the way), what left (a range, a ref or a text's id: one short line), the verdict (`clean`, `dirty`, `error`,
`skipped`) and who. The rows are append-only (`exits.jsonl`) and hold no finding and no text: a scan's verdict is all
the log takes. The backup's git export leaves the log out (the backup's own scans write it); the database's snapshot keeps it.

```
depot2 exits log --path P --what W --verdict V [--by WHO]   # one row, stamped now
depot2 exits show [--since DATE|Nd] [--path P] [--limit N] [--json]   # newest first
```

The backup writes a row for each of its two scans (the range it carries, then the files) and the scan of a PR's head
writes one per scan, both through the one scan of a folder (`depot2/scan.py`: its `journal` argument). A log that
cannot be written never stops the way it logs. The board's last section shows the newest rows and the watched paths
that have been quiet too long. Settings (`exits_log`):

| key | default | meaning |
|---|---|---|
| `stale_days` | `7` | a watched path with no row for this many days is quiet |
| `paths` | `[]` | the names to watch on the board |
| `backup_path` | `"backup"` | the name the backup logs under |
| `head_path` | `"head"` | the name the scan of a PR's head logs under |

### The map of the ways out

A project lists every way out in one setting, `exits`, and `depot2 exits check` fails when a way holds no gate:

```json
{"exits": [
  {"name": "mirror", "kind": "git", "where": "the public remote", "gate": "scan"},
  {"name": "pages", "kind": "deploy", "where": "the site", "gate": "ci", "logged": false}
]}
```

| key | meaning |
|---|---|
| `name` | the way's name; the same name its writer logs under (letters, digits, . _ -) |
| `kind` | `git`, `gh`, `backup`, `upload` or `deploy` |
| `where` | where it goes: one short line |
| `gate` | what a thing passes before it leaves: a word; `none` says there is none |
| `logged` | default `true`: the way writes rows, so one older than `exits_log.stale_days` fails; `false`: its gate leaves no row |
| `last` | `"clean"`, or left out: the way's newest row must be clean (for a way that looks again at what already left; a gate's `dirty` row is its normal work) |
| `stale_days` | the way's own silence term, in place of `exits_log.stale_days` |

```
depot2 exits check [--json]   # the map and each gap; exit 1 on a way with no gate, no recent row, no place in the map
                              # or a bad last row
```

A way with no gate also shows on the board's exits section. So does a path the depot knows by itself and the map
does not describe: a path in a row of the log, in `exits_log.paths`, or the names `backup_path` and `head_path`. That
fails the check too, an empty map included. The logged ways are watched like `exits_log.paths`.

A way with `last: "clean"` whose newest row is `dirty`, `error` or `skipped` is red: `exits check` fails on it
(`bad_last`), and its line (the path, the verdict, the time, `where` and the command that shows the rows; never what
was found) is on the board's exits section, in the web view's alerts and at the top of `depot2 stack`
(`board --json`: `exits.alarms`). There a way of this kind that had rows and fell silent past its term is said too;
one with no row yet is only quiet.

## JSON formats

Every `--json` output is a stable format; the web view reads nothing else:
`board --json` (the columns, their cars and limits), `tracks --json`, `track ID --json`, `trains --json [next]`,
`stack --json`, `merge --json`, `agents --json`, `car show --json`, `principles --json`,
`decisions --json`, `exits show --json`, `exits check --json`, `queues --json`, `artifacts --json`, `artifacts --car REF --json` (the web view asks it for a
folder's name alone), `rules --json`, `texts list --json`, `texts show --json` and `texts log --json`. Each is one JSON object; new fields may be added, existing ones keep their meaning.
`merge report --json [--last N]` (the merge queue's tab reads it too) is a list: the last merges' entries, the same
ones `merge report` shows (a PR dropped from the queue after its merge is not among them).

## Languages

Every text depot2 shows — the command line's messages and its `--help`, the config's checks, the stage names, the
reports, the web view and the prompts of the team rounds — is a key in a message catalog: `depot2/catalogs/en.py`
(English, the default and the fallback) and `depot2/catalogs/ru.py` (Russian). The language of a run is `$DEPOT2_LANG`
when it is set, else the config's `language`, else `en`; one rule for every text (`--help` too: the config is read
before the parser is built). A message is a `str.format` template with named fields; in Russian a message about one
character may have two forms, by the character's grammatical gender (`default_gender`, then `depot2 gender`), which no
other language reads. The words depot2 reads — a stage typed by name, yes and no, the principles section of a PR body,
the sections of a brief — are accepted in every language at once (the catalogs' `in.` keys), so a depot reads what was
written in either. `tests/test_i18n.py` checks that both catalogs hold the same keys with the same fields, that no
Russian text is left outside `ru.py` and that the command line and the config write no text of their own in the code. A
new language is one more catalog with the same keys, and its name in `depot2/i18n.py` `LANGS`.

## Glossary

The command line's words in both languages, with the keys the data use:

| Key | English | Russian | Meaning |
|---|---|---|---|
| `bogie` | bogie | тележка | a wish, no brief yet |
| `sketch` | sketch | эскиз | a brief: what, why, the frame, the size, open questions |
| `project` | project | проект | checked against the code, the other cars and the principles |
| `build` | build | сборка | an executor's run, a branch, a PR |
| `docs` | docs | документация | the docs of the change (optional) |
| `check` | check | проверка | a fresh run's marks of the PR by the principles and the depot's own scan of its head (optional, `gates.principles_by: check`) |
| `acceptance` | acceptance | приёмка | the PR waits for the owner (the post-stack) |
| `queued` | queued | в очереди | in the merge queue (typed «на путях», its former name, it is still read) |
| `rolling` | rolling | в пути | merged, rolling out |
| `arrived` | arrived | прибыл | in production |
| `scrapped` | scrapped | списан | given up, with a reason |
| `design`, `impl` | design, implementation | дизайн, имплементация | a train's states before the merge queue |
| `car` (of a run) | locomotive | локомотив | the car an agent's run starts on and ends with: its branch, its PR, its start and its tail |
| `carries`, `in` | locomotive, pulled car | локомотив, прицепленный вагон | a car that pulls others in one branch, one line and one PR (`tracks car carry`); a car it pulls |
| `queue`, `hands` | queue, in its hands | очередь, в руках | the cars a run gets next (`agents carry`); the one it works on now (`agents next`) |
| `waiting` | waiting | ждёт | a run that handed a car back and has more to get (`agents next`) |
| `paused` | paused | пауза | a run that gets nothing until `agents resume`; its line stays its own (`agents pause`) |
| `slots` | line, siding | путь, запасной путь | a slot of the stack, where a run goes, is a line in every message, help and the web view; a live run outside the lines is on a siding |
| `hand_from`, `hand_to` | the hand-over | сдача | the rest of a locomotive given to another run, whole, with the text to start it (`agents hand`) |
| — | defect / claim / repair | брак / рекламация / ремонт | a car sent back after hand-in / a defect found in production / the car that repairs it |
| — | the owner's word | слово владельца | the word that lets a PR into the merge queue |
| — | gates, the car's score | ворота, балл вагона | priority 1 principles (gates), the others (the car's score) |
| `ok`, `na`, `bad` | ok, n/a, violated | ок, не касается, нарушен | a principle's mark in a PR body |
| — | «Check against the code», «Principles check» | «Сверка с кодом», «Проверка по принципам» | the sections of the three checks in a brief and a PR body |

## Commands

Every command and subcommand has `--help`. Aliases: `agent` = `agents`, `train` = `trains` (one train), `track` =
`tracks` (one track), `principle` = `principles`.

```
depot2 db                          # SQLite storage commands (choose a subcommand)
depot2 db status                   # storage and indexing status
depot2 db backup TARGET            # write a consistent SQLite snapshot to a new file
depot2 db check                    # check database integrity and foreign keys
depot2 db export DIR               # every document and history into a new folder as JSON and JSONL files
depot2 search QUERY                # FTS5 search; --vector opts into configured embeddings; --rebuild rebuilds indexes
depot2 texts                       # the texts in the database (list): key, kind, owner, version, size, when
depot2 texts list                  # the same; --kind, --owner, --json
depot2 texts show KEY|REF          # a text's body as its bytes; --version N, --json
depot2 texts log KEY|REF           # a text's versions: when, by what, size, sha256, why
depot2 texts put PATH …            # the project's files into texts (--kind, --owner, --why); not a text: refused
depot2 texts sync                  # every text's source read again: new versions, gone sources; --dry-run
depot2 round                       # run a team round
depot2 report                      # rebuild a round's report.md from its saved data (no model call)
depot2 payout                      # record the owner's payout
depot2 fine                        # the owner's fine: take n tokens (never below zero)
depot2 refund                      # refund open stakes of an older round (the owner's call); --auto: return them as …
depot2 forfeit                     # close open stakes of an older round the owner does NOT return
depot2 brainstorm                  # the team's own brainstorms: list, or cancel one that never ran
depot2 brainstorm list             # the approved ones (--all: done, failed, cancelled too)
depot2 brainstorm cancel           # it never ran: every fee comes back (brainstorm_refund)
depot2 orders                      # the queue of measurement and test-run orders
depot2 order                       # an order: done (the orchestrator ran it) or settle (the owner decides)
depot2 order done                  # record the results (copied into orders.results_dir/<id>/)
depot2 order settle                # moved = the price back + 1; burn = nothing; refund = the price back
depot2 stack                       # the agents' lines, the post-stack and the queue; no action: print it
depot2 stack add                   # into the queue
depot2 stack start                 # queue → line (whatever its autostart says; a parked object comes back); …
depot2 stack post                  # line → the post-stack: its PR is ready (CI green) and waits only for the owner's …
depot2 stack set                   # change an object's fields
depot2 stack move                  # reorder the queue
depot2 stack take                  # an object that is no car becomes a new car of the track, and stays in its place …
depot2 stack done                  # merged, closed or dropped: it leaves the stack (a track's car's object: --car is …
depot2 stack park                  # a PR that waits frees its line: a car's object goes back to its track (status …
depot2 stack unlock                # lift a lock: --met (the condition landed) or --owner
depot2 ballots                     # the owner's ballot queue; no action: print it
depot2 ballots add                 # a round that already exists
depot2 ballots point               # mark a point answered
depot2 ballots at                  # where the presentation stopped
depot2 ballots move                # reorder the queue
depot2 ballots done                # the owner answered it
depot2 ballots drop                # dropped without an answer
depot2 tstack                      # the team stack: every interaction with the team; no action: print it
depot2 tstack add                  # into the team queue
depot2 tstack start                # queue → team line (prints the command that runs it)
depot2 tstack set                  # change an item's fields
depot2 tstack move                 # reorder the team queue
depot2 tstack done                 # it leaves the team stack
depot2 tstack take                 # an item of the team queue becomes a new car of the track (a bogie, from: …
depot2 tracks                      # the tracks: the themes and their cars; no action: print them
depot2 tracks add                  # a new track (a theme)
depot2 tracks set                  # change a track
depot2 tracks close                # close a track with no open car: out of the lists (--all shows it), it takes no …
depot2 tracks reopen               # open a closed track again: back in the lists, it takes new cars
depot2 tracks import               # one-off: the tracks from a JSON the orchestrator writes
depot2 tracks car                  # a track's cars: add, set, move, stack, carry, uncarry, check
depot2 tracks car add              # a new car at the end (or --at N)
depot2 tracks car set              # change a car (tr-NNNN:N)
depot2 tracks car move             # its place on the track (--at K); or to another track (--to tr-NNNN) or name (--n …
depot2 tracks car stack            # put the car into the agents' stack (linked); --start: onto a free line now (a …
depot2 tracks car carry            # couple cars to a locomotive: it pulls them in one branch, one line and one PR; …
depot2 tracks car uncarry          # a car off its locomotive, with why: back on its track, its own status and stage
depot2 tracks car check            # its marks by the principles: print them; --from-pr reads its PR's «Principles check …
depot2 track                       # one track: its cars
depot2 trains                      # named runs of cars — design, implementation, merge, arrived or scrapped
depot2 trains add                  # a new train, in «design»
depot2 trains set                  # change a train
depot2 trains state                # move it: design|impl|merge — forward through its gate, back (merge → impl → …
depot2 trains done                 # every car is merged or dropped: it arrived
depot2 trains drop                 # scrap it: its open cars stay on their tracks
depot2 trains next                 # what a free line takes now: a repair out of turn, then the trains in …
depot2 trains car                  # a train's cars: add, move, drop (the car stays on its track)
depot2 trains car add              # a car tr-NNNN:N at the end (or --at N)
depot2 trains car move             # its place in the train
depot2 trains car drop             # out of the train
depot2 train                       # one train: its cars in order
depot2 migrate                     # bring the depot's data to today's form, once (schema 1 → 6: tracks and trains, …
depot2 priority                    # the priority 1–10 (10 — the most important, default 5) of a train or a car in …
depot2 car                         # one car (tr-NNNN:N or st-NNNN): its stage, show, its open questions, the stage …
depot2 car stage                   # move its stage, on the route; the moves a command makes are refused, each with …
depot2 car show                    # its stage, where it may go, the next gate, its history
depot2 car ask                     # an open question: the DoR waits for its answer
depot2 car answer                  # close an open question with its answer
depot2 car needs-project           # the stage «project» is required (the data model, the server, privacy and policy; …
depot2 board                       # the board: every live car in the column of its stage (Kanban), the columns' …
depot2 repair                      # defects and claims: a claim on a car on production and its repair car (repair add …
depot2 repair add                  # a claim: a new repair car (kind repair) at the head of the stack's queue, …
depot2 repair link                 # the culprit of a repair, found later; or a defect repaired inside another car …
depot2 claims                      # defects and claims: which tracks and cars gave them, for a period
depot2 agents                      # the agents' runs: the gates before the orchestrator starts one, …
depot2 agents start                # the gates (the role and the car's stage, the usage window's stop, one live agent …
depot2 agents attach               # link it to its transcript: found by the agentId under agents.projects (the …
depot2 agents show                 # one agent: its fields and its last actions
depot2 agents stop                 # record its stop (the orchestrator stops the process): its spend so far on the car
depot2 agents settle               # book the runs that are over (their log says they finished) and the resumed ones …
depot2 agents next                 # the car in its hands handed in (its window closed, its turns booked), the next …
depot2 agents carry                # a car into the agent's queue (a car another live agent has only in its queue …
depot2 agents uncarry              # a car not started out of the agent's queue, with why
depot2 agents role                 # the same agent, the same car (the one in its hands), a new role — a sketch, then …
depot2 agents pause                # the agent gets nothing until agents resume, its line kept: it brings the car in …
depot2 agents resume               # a paused agent gets the car in its hands again, through the gates of agents next …
depot2 agents hand                 # the rest of its locomotive, whole, to another agent: a new record on the same …
depot2 agents set                  # correct a run's record: its usage window at the start (--usage), with why; its …
depot2 web                         # depot2's web view, eight tabs: tracks, trains, board, merge queue, lines, …
depot2 principles                  # the design principles (principles.json): PRINCIPLES.md is rendered from them, …
depot2 principles add              # a new principle: the next number (never reused)
depot2 principles set              # change one: fields replaced (the history keeps them), --words and --sub appended
depot2 principles show             # every field of one principle, and its lines in the file
depot2 principles replace          # replaced by another one (out of the file, in --all)
depot2 principles drop             # no longer a principle (out of the file, in --all)
depot2 principles head             # the file's head (before the first section); --text replaces its text under the …
depot2 principles import           # one-off: today's PRINCIPLES.md, without loss (then it is rendered, read-only)
depot2 principles render           # write PRINCIPLES.md from the depot (read-only between renders)
depot2 principles checks           # the three checks: the owner's words, «Check against the code», the check principles
depot2 merge                       # the merge queue: the owner's word, one PR at a time; no action: print it
depot2 merge add                   # a PR into the queue, on the owner's word (verbatim; refused without it)
depot2 merge move                  # a waiting or stopped entry to another place (a fix rides first)
depot2 merge handoff               # a merged PR whose ride did not end stops being watched: its deploy rides with …
depot2 merge run                   # the one runner: the PRs one at a time, in order (exit 0 empty, 1 stopped, 3 left …
depot2 merge resume                # the stopped PR waits again (after the fix): from the start, or from the deploy …
depot2 merge drop                  # out of the queue (a stopped one: the queue goes on)
depot2 merge rerun                 # gh run rerun --failed for the run GitHub left unstarted («waiting for GitHub»)
depot2 merge prune-worktrees       # the worktrees of merged branches under merge.worktrees removed by the rules of …
depot2 merge report                # short, for the owner: the last merges, their deploy, smoke, the Actions minutes …
depot2 merge resolve               # prepared conflict resolutions, keyed by the two sides' blobs
depot2 merge resolve add           # the resolved file for one conflict (ours = the branch's blob, theirs = main's)
depot2 merge resolve list          # the prepared resolutions, with their keys
depot2 merge resolve drop          # take one out (the history keeps it)
depot2 queues                      # the heads of every queue with counts (stack, merge queue, team stack, trains, …
depot2 queues migrate              # one shot, idempotent: the stack's autostart = no written explicitly, every car's …
depot2 artifacts                   # the cars' files: a folder per car under artifacts.dir, named by its branch — its …
depot2 rules                       # the project's rules for its builders: the Markdown files of rules.files, …
depot2 gender                      # set a character's grammatical gender (meta.json + spec.md)
depot2 decide                      # record the owner's decision about a character (or all)
depot2 decisions                   # the owner's decisions, newest first; only reads (decide writes)
depot2 exits                       # the log of the ways out (log, show, check)
depot2 exits log --path P --what W --verdict V   # one row: when (now), path, what left, verdict, who
depot2 exits show                  # the rows, newest first; --since DATE|Nd, --path, --limit, --json
depot2 exits check                 # the map of the ways out; exit 1 on a way with no gate, no recent row or no place in the map
depot2 reflect                     # rewrite the portraits the owner's actions touched
depot2 backup                      # artifact Git backup or encrypted full-depot archive; no option: status
depot2 config                      # print the effective config (defaults + config.json + --set)
depot2 ledger                      # balances, open stakes, pending awards
depot2 show                        # a character's portrait and stakes
depot2 init                        # a new depot at --state: SQLite, git, config.json, the team's specs and balances
depot2 seed                        # one-off: state, specs, ledger, first portraits
```

## Tests

```sh
make test                                   # full suite in parallel with line coverage
uv run --locked pytest tests/test_merge.py  # one module, serially
python3 -m unittest discover -s tests       # standard-library runner
```

The default suite reaches no external service: `tests/` has stand-ins for `gh`, `git` (a logging wrapper), `rclone`,
`pass`, the scan and the executor (`fake_executor.py`), and the test project's config (`tests/project-config.json`,
through `$DEPOT2_CONFIG`). `tests/test_demo.py` builds the demo depot and reads it back. `tests/test_cli_docs.py`
checks that every command this README names exists, and that the «Commands» block above names every command.
`uv run --locked --all-extras pytest tests/test_storage.py` also checks optional sqlite-vec and libSQL drivers.
To test a real network connection, start a disposable, empty libSQL server and set `DEPOT2_TEST_LIBSQL_URL`; this
opt-in test initializes that database. Leave the variable unset for the normal offline suite.

CI: `.github/workflows/ci.yml` runs ruff (lint and format), mypy and the same suite on GitHub-hosted runners
(Linux and macOS, Python 3.11 and 3.15), with the optional storage drivers in a job of their own, for every pull
request and every push to `main` and to the working branch; no secrets.
The Docker smoke check is separate and opt-in. After `docker build -t depot2:local .`, run:

```sh
python3 tests/docker_smoke.py depot2:local
```

It checks the published web view, APIs, read-only access, persistence across a restart and clean shutdown using
its own temporary container and volume, which it removes afterwards. It requires access to the Docker daemon.

### Development checks

From the repository root, use uv to create `.venv` and install the project and development tools from `uv.lock`.

```sh
make install      # uv sync --locked
make check        # check lint, formatting, types, and tests
```

Run checks individually with `make lint`, `make typecheck`, or `make test`.
`make lint` applies safe Ruff fixes and reports any remaining violations.
`make format` formats all Python files under the repository with Ruff. Run
`uv run --locked ruff format path/to/file.py` on files you edit, or add `--check` to preview which files need formatting.

When changing dependencies in `pyproject.toml`, run `uv lock` and commit the updated `uv.lock` alongside it.

## Layout

```
depot2/              the package: cli.py (the command line), one module per command or store
depot2/modules/      subject-area modules; railway is the first
depot2/storage/      repository contract, relational SQLite/libSQL, texts, backup and search
depot2/modules/railway/cars/
                    Car model, lifecycle, record mapping, service, queries, migrations and views
depot2/executors/    the executor interface; cli_agent.py, the bundled adapter
depot2/hooks.py      the plugin interface
depot2/checks.py     the principles' check by a fresh run: its rule, its staleness, its filing
depot2/headscan.py   the depot's own scan of a PR's head at the stage check: its rule, its run, its record
depot2/scan.py       the one scan of a folder: a PR's head, the backup's push and raw streams, the texts written
depot2/web/          the web view's one page (HTML, CSS and JS, nothing from outside)
examples/demo/       make-demo.sh: an invented project's depot; builder-rules.md, its rules for builders
examples/plugins/    example_checks.py: a neutral plugin
depot2/catalogs/     the message catalogs: en.py (the default) and ru.py; depot2/i18n.py reads them
tests/               the tests and their stand-ins
.github/workflows/    ci.yml: lint, types and the suite in CI
```

The railway module currently contains only `Car`. `Track`, `Train`, execution and delivery remain in the
existing modules until their own extraction. The domain API is independent of files, Git, HTTP and message
catalogs:

```python
from depot2.modules.railway import Car

car = Car(ref="tr-0001:0", title="Improve search", stage="sketch")
car.move("project", by="owner", at="2026-12-02T12:00:00+00:00")
```

`cars/model.py` owns car state and transition events; `cars/lifecycle.py` owns the route and validation.
Time and actor are supplied by the caller. A manual `move` validates the route; command-driven
`record_transition` can record an `off_route` move, and recording the current stage again is a no-op.
`TransitionError` contains a language-independent code and stage values; application code translates it.

`cars/records.py` maps application records without file access. It preserves unknown fields, missing fields
and existing history rows; defaults inferred for an old record are not written back on a read. Track, stack,
wish and think identifiers are kept as they are. A service resolves moved refs and stack aliases to the
current car ref; relocation continues to belong to the existing track operation.

`cars/service.py` exposes `CarService`, which coordinates the existing stores, slot/command restrictions and
gates. `cars/transitions.py` supplies timestamps and translates domain errors for store operations;
`cars/queries.py` resolves cross-store lookups, and `cars/migrations.py` retains upgrades for existing records.
`cars/labels.py` owns localized names and input parsing; `cars/views.py` retains CLI text and JSON representations.
CLI and web import the railway module directly. The old Python entry point `depot2.stages` has been removed;
commands and existing HTTP responses retain their formats. Storage goes through `State` repositories and typed SQL tables; Python views preserve the CLI/HTTP record formats.

## License

Apache License 2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).
