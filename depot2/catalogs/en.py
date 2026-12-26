"""English, the default catalog and the fallback (i18n.py). ru.py holds the same keys with the same fields."""

MESSAGES = {
    # --- the team (characters.py) ---
    "team.none": "no team configured — set `characters` in config.json (examples/demo/config.json has a team of five)",
    "team.unknown": "unknown character {name} (one of: {ids})",
    "team.role_default": "a member of the team",
    "team.agree": "agrees",
    "team.disagree": "disagrees",
    "team.spec_gender": "",
    "in.spec_gender": r"^Grammatical gender:",
    "team.config_list": "characters must be null (no team) or a list of at least two characters",
    "team.config_object": "characters: every character is an object",
    "team.config_needs": "characters: {id} needs {field}",
    "team.config_id": "characters: id {id} must be unique, latin lower-case",
    "team.config_gender": "characters: {id} default_gender must be f or m",
    "team.bad_gender": "gender must be f or m, got {got}",
    "team.spec_count": "the spec file has {got} character items, expected {want}",
    "team.spec_missing": "no spec found for {ids}",
    # --- the ledger (ledger.py) ---
    "ledger.no_tx": "no transaction {id}",
    "ledger.unknown_character": "unknown character {id}",
    "ledger.amount_int": "amount must be an int",
    "ledger.amount_zero": "{type} has amount 0, got {amount}",
    "ledger.amount_le0": "{type} needs an amount <= 0, got {amount}",
    "ledger.amount_ge0": "{type} needs an amount >= 0, got {amount}",
    "ledger.amount_negative": "{type} needs a negative amount, got {amount}",
    "ledger.amount_positive": "{type} needs a positive amount, got {amount}",
    "ledger.unknown_type": "unknown transaction type {type}",
    "ledger.overdraft": "{name} has {balance}, cannot take {amount} ({type})",
    "ledger.balance_check": "balance check failed for {id}: {got} != {want}",
    "ledger.stake_min": "a stake is at least 1",
    "ledger.payout_min": "a payout is at least 1",
    "ledger.fine_min": "a fine is at least 1",
    "ledger.fee_min": "a brainstorm fee is at least 1",
    "ledger.not_fee": "{id} is not a brainstorm fee",
    "ledger.refunded_already": "{id} already refunded",
    "ledger.order_min": "an order costs at least 1",
    "ledger.not_order": "{id} is not an order",
    "ledger.settle_as": "an order settles as one of {outcomes}",
    "ledger.settled_already": "{id} already settled",
    "ledger.lock_min": "a lock costs at least 1",
    "ledger.not_lock": "{id} is not a lock",
    "ledger.anyone": "anyone",
    "ledger.open_what": "{who} in {round}{point}",
    "ledger.no_open": "no open stakes for {what}",
    "ledger.came_back_refund": (
        "nothing open for {what}: its stakes came back by themselves when the round ended ({n} auto refunds, "
        "{first} … {last}), so the owner has nothing to refund"
    ),
    "ledger.came_back_forfeit": (
        "nothing open for {what}: its stakes came back by themselves when the round ended ({n} auto refunds, "
        "{first} … {last}), so the owner has nothing to keep"
    ),
    "ledger.fine_instead": (
        "; to take tokens, fine instead: {depot2} fine <character|all> <n> --round {round}{point} --reason …"
    ),
    "ledger.not_pending": "{id} is not an open pending item",
    # --- the executors (executors/) ---
    "executors.import": "executor {name}: {error}",
    "executors.describe": (
        "{call:<30} {model:<16} {effort:<6} {s}s  {about}{spend}  {about_tok}{tok} tok (in {input}, cache r "
        "{cache_read} w {cache_write}, out {output})  turns {turns}, tool turns {tool_turns}{window}  "
        "{status}{reason}"
    ),
    "executors.window": "  window {pct}%",
    "executors.no_bin": "executor_bin is not set: the runner's command (config executor_bin)",
    "executors.cannot_start": "cannot start {bin}: {error}",
    "executors.timeout": "timeout after {s}s",
    "executors.tool_cap": "tool-turn cap {n} reached",
    "executors.no_result": "the runner exited {code} without a result: {tail}",
    "executors.usage_limit": "usage limit: {status} ({kind})",
    "executors.budget_cap": "budget cap {cap} reached (--max-budget-usd {usd})",
    "executors.of_the_call": "of the call",
    "executors.api_error": "API error {status}: {text}",
    "executors.runner_error": "runner error {sub}: {text}",
    "executors.no_output": "no structured output",
    "executors.bad_agent_id": "an agentId is letters and digits (the runner's, e.g. a0f1c2d3e4b5a6978), got {id}",
    "executors.no_projects": (
        "agents.projects is not set: the dir the runner keeps its runs' logs in (or --transcript PATH)"
    ),
    "executors.no_transcript": "no transcript {name} under {root}/*/*/subagents/ (yet?): --transcript PATH",
    "executors.transcripts": "{n} transcripts named {name}: {paths}; say which with --transcript PATH",
    # --- the state and its storage (store.py, storage/) ---
    "store.read_back": "read-back mismatch: {path}",
    "store.jsonl_newline": "a JSONL record may not contain a newline",
    "store.path_url_strings": "storage.path and storage.url must be strings",
    "store.backend": "storage.backend must be auto, sqlite or libsql",
    "store.libsql_url": "storage.url or DEPOT2_DB_URL is required for libsql",
    "store.remote_url": "Remote storage needs a libsql://, https:// or http:// URL",
    "store.timeout": "storage.timeout_s must be positive",
    "store.not_events": "Not a state event stream: {path}",
    "store.not_record": "Not a state record: {path}",
    "store.append_only": "Existing history is append-only",
    "store.lock_busy": (
        "another depot2 has held {path} for over {s} s, nothing was written: run the command again in a moment "
        "(a write of the merge runner or the backup's snapshot holds it for about a second, a team round for its "
        "whole run)"
    ),
    "store.commit_left": "state commit left changes: {left}",
    "storage.incomplete_statement": "Incomplete database schema statement",
    "storage.remote_dependency": "Remote storage needs the optional dependency: pip install 'depot2[remote]'",
    "storage.remote_not_initialized": "Remote database is not initialized for depot2; run: {depot2} init",
    "storage.remote_schema": "Unsupported remote depot2 database schema",
    "storage.remote_not_empty": "Remote database must be empty; existing data will not be overwritten",
    "storage.unsupported_value": "Unsupported state value: {type}",
    "storage.missing_record": "Missing state record",
    "storage.duplicate_nested": "Duplicate {table} reference: {identity}",
    "storage.duplicate_ref": "Duplicate entity reference {ref} in {source}",
    "storage.duplicate_ref_two": "Duplicate entity reference {ref} in {source} and {other}",
    "storage.missing_ref": "Missing entity reference in {name}",
    "storage.embeddings_off": "Embeddings are disabled; use FTS5 search or enable search.embeddings.enabled",
    "storage.embeddings_provider": "Embeddings require a provider and model",
    "storage.embeddings_dimensions": "search.embeddings.dimensions must be an integer between 1 and 65536",
    "storage.embedding_wrong_dimensions": "Embedding provider returned the wrong dimensions",
    "storage.embedding_finite": "Embedding vectors must be finite and nonzero",
    "storage.embedding_too_large": "Embedding vector magnitude is too large",
    "storage.embedding_float32": "Embedding values must fit float32",
    "storage.embedding_endpoint": "HTTP embeddings require search.embeddings.endpoint",
    "storage.embedding_http": "Embedding HTTP request failed; check the provider configuration and availability",
    "storage.embedding_indexes": "Embedding response indexes do not match the inputs",
    "storage.embedding_count": "Embedding provider returned the wrong number of vectors",
    "storage.search_empty": "Search query cannot be empty",
    "storage.search_limit": "Search limit must be 1..100 and offset must be nonnegative",
    "storage.vector_dependency": "Vector search needs the optional dependency: pip install 'depot2[vector]'",
    "storage.not_a_database": "Not a depot2 database",
    "storage.unsupported_schema": "Unsupported depot2 database schema {version}; expected {want}",
    "storage.older_schema": (
        "the depot's database is of storage schema {version}, this depot2 writes {want}: run `{depot2} migrate` "
        "(the old one is kept beside the new)"
    ),
    "storage.read_snapshot": "Cannot write during a read snapshot",
    "storage.still_in_files": (
        "the depot's state is still in files ({file} …): run `{depot2} migrate` to move it into the database; no "
        "new database is made beside them"
    ),
    "storage.files_into_empty": "files go only into an empty database",
    "storage.integrity": "Database integrity check failed: {result}",
    "storage.integrity_snapshot": "Database integrity check failed: {name}: its JSON snapshot is not its rows",
    "storage.integrity_text": (
        "Database integrity check failed: the text {text}: its {what} is not what its versions say "
        "(`{depot2} search --rebuild` makes the chunks anew)"
    ),
    "briefs.imported": "brief {path}: version {version}",
    "briefs.same": "brief {path}: version {version}, unchanged",
    "texts.too_big": "{where}: {size} bytes, over texts.max_bytes ({max}): it stays a file",
    "texts.not_utf8": "{where}: not UTF-8 text: it stays a file",
    "texts.nul": "{where}: holds a NUL byte, not a text: it stays a file",
    "texts.not_a_file": "{where}: not a regular file",
    "texts.missing": "{where}: no such file",
    "texts.unreadable": "{where}: cannot be read ({why})",
    "texts.scan_dirty": "{where}: the scan did not pass it: not written",
    "texts.scan_unsaid": "{where}: the scan did not give a verdict: not written",
    "texts.scan_missing": "{where}: the scan is not there to run (gates.scan): not written",
    "texts.scan_timeout": "{where}: the scan did not finish in time (gates.scan_timeout_s): not written",
    "texts.last_version": "{why}: the last version the database holds is read",
    "texts.no_text": "{path}: the database holds no text of it (born in the depot, it has no file)",
    "texts.missing_closed": (
        "{text}: its file is gone and the database holds no text of it; only closed cars name it ({cars}): not "
        "taken, nothing to do"
    ),
    "texts.not_imported": "{path}: not in the database yet; `{cmd}` brings it",
    "texts.bad_key": "a text's key is a normalized path (from /, or relative, without . and ..): {text}",
    "texts.not_place": (
        "{text}: no place of the depot's own texts (depot:rounds/<id>/report.md, depot:topics/<name>.md, "
        "depot:orders/<id>/<name>…); a file is named by its path"
    ),
    "texts.not_kept": (
        "{text}: no key a record may keep (a full path, or a place of the depot's own texts: rounds/<id>/report.md, "
        "topics/<name>.md, orders/<id>/<name>…)"
    ),
    "texts.place_differs": (
        "the file {where} lies where a text born in the depot is kept, and the database keeps it otherwise: two "
        "truths, the database's is read, the file stays; `{cmd}` takes the file's as a new version"
    ),
    "texts.version_differs": (
        "the file {where} is a version of before of {text}, and the database holds no version like it: two truths, "
        "the database's is read, the file stays; `{cmd}` lists its versions"
    ),
    "texts.version_alone": (
        "the file {where} is a version of before of {text}, and the database holds no such text: the file stays, no "
        "command reads it; laid at {place}, `{cmd}` takes it as that text"
    ),
    "texts.kind": "a text's kind is one of {kinds}, not {kind}",
    "texts.folder_clash": (
        "the text {text} is not kept: the text {other} lies where its folder would be (the export writes each key as a "
        "file)"
    ),
    "texts.load_into_empty": "texts go only into a database that keeps none",
    "texts.export_differs": "{path}: the export's body is not what its texts.json says; nothing moved",
    # --- init (cli.py) ---
    "init.done": "depot initialised at {root}: {n} characters, {balance} tokens each",
    "init.done_no_team": "depot initialised at {root}: no team (set `characters` in config.json to have one)",
    # --- the stack (stack.py) ---
    "stack.lock_means": (
        "an object in the queue does not start; an object on a line is not merged (its agent may go on "
        "working to meet the condition); it holds until `stack unlock --met` or `--owner`"
    ),
    # --- the priority (priority.py) ---
    "priority.means": (
        "priority 1-10 (10 is the most important, 5 by default): `{depot2} priority ID N` or `--priority N` "
        "on add/set; a free line takes by the train's priority, then the car's, on a tie in order"
    ),
    # --- the author's note (README's first lines; the end of `depot2 --help`) ---
    "about.note": (
        "A note first: I know there are ready-made orchestrators, such as herdr, and you will most likely "
        "want to pick one of them. I built this one to understand the process myself."
    ),
    # === the command line, the board, claims, agents, priority, decisions, effort, seed, migrate ===
    # --- the priority (priority.py) ---
    "in.priority.high": r"high",
    "in.priority.normal": r"normal",
    "in.priority.later": r"later",
    "priority.is_track": (
        "{ref} is a track (a theme): a priority belongs to a train and its cars, not to a track; a car is {ref}:N"
    ),
    "priority.bad_ref": (
        "a priority belongs to a train (its name), a car tr-NNNN:N or an object st-/tm-NNNN; not {ref}"
    ),
    "priority.not_in_stack": "{ref} is not in the stack: a priority belongs to what stands in the stack",
    "priority.not_in_tstack": "{ref} is not in the team stack: a priority belongs to what stands in the stack",
    "priority.label_train": "train {ref}",
    "priority.label_twin": "{car} (object {st})",
    "priority.set": "{label}: priority P{before} → P{n}",
    "priority.same": "{label}: priority P{n} (unchanged)",
    "priority.whole": "priority is a whole number {min}-{max}, got {got}",
    "priority.whole_words": (
        "priority is a whole number {min}-{max} (10 — the most important; or high 8, normal 5, later 2), got {got}"
    ),
    "priority.range": "priority is {min}-{max} (10 — the most important), got {got}",
    # --- the owner's decisions (decisions.py) ---
    "decisions.all": "everyone",
    "decisions.head": "## The owner's decisions ({n} of {total})",
    "decisions.head_grep": "## The owner's decisions ({n} of {total}, by «{grep}»: {found} found)",
    "decisions.round": "round {round}",
    "decisions.round_point": "round {round} point {point}",
    "decisions.links": "links: {links}",
    "decisions.empty": "(empty)",
    "decisions.footer": "`{depot2} decide` writes them; this command only reads (`--grep WORDS`, `--limit N`, `--json`).",
    "decisions.bad_limit": "--limit is a number from 0",
    # --- the effort (effort.py) ---
    "effort.legend": (
        "Effort — %UW, a share of the usage window; in brackets MTok, million tokens of «input "
        "equivalent» (input x1, cache write x1.25, cache read x0.1, output x5). 1%UW ≈ {per} MTok "
        "(usage.mtok_per_pct). Sizes, %UW: {sizes}."
    ),
    "effort.size_one_of": "a size is one of {sizes} (usage.sizes, in %UW)",
    "effort.bad_mtok": "an effort is a number of MTok or a range like 10-13, got {got}",
    "effort.est_both": "give --est-pct or --est-mtok, not both",
    "effort.range_train_only": "a range is for a train's own estimate; a car or an item gets one number",
    # --- the project's plugins (hooks.py) ---
    "hooks.no_file": "plugin {plugin}: no such file",
    "hooks.import": "plugin {plugin}: {error}",
    "hooks.bad_entry": "plugins: every entry is a module name or a .py path, got {got}",
    "hooks.unknown": "unknown hook {name} (known: {known})",
    # --- seeding (seed.py): a spec and the first portrait's prompt ---
    "seed.spec": "# {name} («{full}»)\n\nFrom the team's brief ({brief}).\n\n{spec}\n",
    "seed.part_votes": "Your votes in the ballot {file}",
    "seed.part_decisions": "The owner's decisions where you are named ({file})",
    "seed.part_reviews": "You in the team reviews (newest first)",
    "seed.part_none": "(none)",
    "seed.part_cut": "[…the code left out {n} more lines…]",
    "seed.past": "# Your past",
    "seed.owner_after": "## What the owner did after the stakes (not counted yet)",
    "seed.task_first": (
        "## Task: the first self-portrait\nWrite your first self-portrait from your spec and your past positions above."
    ),
    "seed.depot_already": "{root} is a depot already (its ledger has entries)",
    "seed.ledger_not_empty": "the ledger is not empty; seeding runs once",
    "seed.balances_differ": "seeded balances {got} != expected {want}",
    "seed.has_portrait": "{name} already has a portrait (v{v}); skipped",
    "seed.rule_first": (
        "This is the FIRST portrait: there is no old one. Build it from the character's spec, its own past positions "
        "and the owner's reactions below, so it is not blank: what I stood for, where I was paid or refunded, my "
        "running disputes."
    ),
    # --- a character's portraits (persona.py) ---
    "persona.empty": "empty portrait",
    "persona.differs": "{id}: portrait.md differs from v{v}; refusing to replace",
    "persona.no_index": "{id}: portrait.md exists without an index",
    "persona.sha": "{id} v{v} does not match its sha256",
    "persona.sha_en": "{id} v{v}.en does not match its sha256",
    "persona.not_newest": "{id} portrait.md is not v{v}",
    "persona.gender_read_back": "{id}: gender did not read back",
    # --- the data migrations (migrate.py) ---
    "migrate.old_status.paused": "paused",
    "migrate.old_status.done": "arrived",
    "migrate.skip_status": "{id} «{title}» — {status}: no train",
    "migrate.skip_no_open": "{id} «{title}» — no open cars: no train",
    "migrate.why_from_train": "from the train {id} ({status}) on the move to tracks and trains",
    "migrate.head_2": "depot data migration: schema 1 → 2 (tracks and trains)",
    "migrate.tracks_count": "tracks: {tracks} (from {trains} trains), cars {cars}",
    "migrate.trains_count": "trains: {n}",
    "migrate.train_line": "{name} ← {track} «{title}»: {state}, cars {cars}",
    "migrate.no_train": "without a train: {n}",
    "migrate.nothing": "depot data migration: nothing to move (schema {v}, by {file})",
    "migrate.nothing_no_data": "depot data migration: nothing to move (no trains.json, tracks.json or queue of before: no data with a schema yet)",
    "migrate.import_head": "the state's files → the database ({db}): {docs} documents, {streams} histories ({rows} rows)",
    "migrate.import_checked": "each read back from the database and compared: the same",
    "migrate.in_tree": "{v}, its texts still files in the depot's tree",
    "migrate.in_files": "{v}, in files (before SQLite)",
    "migrate.db_kept": "the database of before is kept beside the new one as {kept} (out of git)",
    "migrate.in_old_db": "{v}, in a database of storage schema {db} (this depot2 writes {now})",
    "migrate.db_schema": (
        "the database ({db}): storage schema {old} → {new} ({what}): {docs} documents, {streams} histories "
        "({rows} rows)"
    ),
    "migrate.storage_3": "each document's JSON snapshot and each event's body beside its rows",
    "migrate.storage_4": "the texts' tables, one search index over the records and the texts",
    "migrate.storage_5": "each text's body kept once by its bytes, a copy at another path a text of its own over it",
    "migrate.round_decisions": "the rounds of before name the decisions file they read in a field of their own: {n}",
    "migrate.record_keys": "records of before that kept a text by a path now keep its key: {n}",
    "migrate.tree_met": (
        "files of the depot's tree where its texts are kept, met as `texts sync` meets them: {n} came in"
    ),
    "migrate.stays": "the file {where} stays where it is, its data in the database: {why}",
    "migrate.stays_no_git": "the depot has no git, and nothing leaves its disk",
    "migrate.stays_not_depot": (
        "no commit the depot made itself holds these bytes there (a person's file, or one changed since), and only "
        "such a file leaves"
    ),
    "migrate.files_left": "files the depot wrote itself leave its tree, one commit (its git keeps their bytes): {n}",
    "migrate.copy_differs": (
        "{where}: a file of before beside the database, which holds other data there or none: the database is read, "
        "the file stays and nothing reads it; `{cmd}` writes out what the database holds"
    ),
    "migrate.tree_texts": (
        "the texts of the depot's tree → the database ({db}): {files} files as {n} texts (a portrait's history: its "
        "text's versions), each read back and compared byte for byte"
    ),
    "migrate.in_briefs": "{v}, the texts the records and the settings name are not in the database yet",
    "migrate.texts_planned": "the texts the records and the settings name come into the database (after the steps above)",
    "migrate.texts_due": "the texts the records and the settings name come into the database: {n} to import",
    "migrate.texts_done": "the texts the records and the settings name are in the database: {n} imported",
    "migrate.texts_refused": "{path}: not imported: {why}",
    "migrate.texts": (
        "the texts → the database ({db}): {n} texts, {versions} versions, each written out again and compared byte "
        "for byte"
    ),
    "cli.db_export": (
        "exported {n} resources and {texts} texts of the database into {dir} (JSON documents, JSONL histories, each "
        "text's versions as their bytes)"
    ),
    "migrate.dry_run": "DRY RUN: nothing written",
    "migrate.history": (
        "history: {n} rows → tracks-history.jsonl; the old file — {hist}, the old trains.json — {trains}"
    ),
    "migrate.head_3": (
        "depot data migration: schema 2 → 3 (the car's principles check: the DoD item `legacy_check` → `principles`)"
    ),
    "migrate.legacy_words": "the «legacy check» words handed in are taken off the stack objects: {words}",
    "migrate.legacy_none": "the «legacy check» words handed in are taken off the stack objects: none",
    "migrate.marks_empty": (
        "the principles marks are empty: the next stack post, merge add or tracks car check "
        "--from-pr reads them from the PR"
    ),
    "migrate.queue.wishes": "wishes",
    "migrate.queue.think": "«to think over»",
    "migrate.queue.todo": "todo",
    "migrate.head_4": (
        "depot data migration: schema 3 → 4 (the priority 1-10 on trains and cars in any of their "
        "forms: a train, a track's car, a stack and a team stack object, a wish, a to-think entry, a "
        "todo; 10 — the most important)"
    ),
    "migrate.queue_prio": "{queue}: prio → priority on {n} (high 8, normal 5, later 2; no word — 5)",
    "migrate.prio_notes": "from the note «prio: …»: {ids}",
    "migrate.prio_planned": (
        "trains, track cars, stack and team stack objects: priority 5 (the default) — to each, after the steps above"
    ),
    "migrate.prio_default": (
        "priority 5 (the default): trains {trains}, track cars {cars}, stack objects {stack}, "
        "team stack {tstack} (a car's object — as its car)"
    ),
    "migrate.arrivals_by": "{depot2} migrate (schema 5)",
    "migrate.head_5": (
        "depot data migration: schema 4 → 5 (cars «rolling», merged past the merge queue before its "
        "last rollout, → «arrived»)"
    ),
    "migrate.arr_planned": (
        "cars «rolling» before the last rollout — after the steps above (the list: {depot2} migrate "
        "--dry-run on schema 4)"
    ),
    "migrate.arr_last": (
        "the merge queue's last rollout: #{pr} ({id}), merged {at}; cars «rolling» before it, merged "
        "past the queue: {n}"
    ),
    "migrate.arr_none": "no merge queue rollouts: the «rolling» cars stay",
    "migrate.arr_why": "rolled out with #{pr} ({id}, {at}): merged by hand earlier (migration)",
    "migrate.arr_line": "- {car} «{title}» (rolling since {at}) → arrived: {why}",
    "migrate.arr_left": (
        "stay «rolling» (merged after the last rollout, or the merge queue carries them, or the "
        "object is in the stack): {n} — {refs}"
    ),
    "migrate.head_6": (
        "depot data migration: schema 5 → 6 (the queues of wishes, to-think and todo → tracks of "
        "those names: an open entry is a car there, the files of before an archive)"
    ),
    "migrate.queues_none": "no queues of wishes, to-think or todo: nothing to move",
    "migrate.queue_line": (
        "{queue}: {total} entries — {n} open → cars of {where} ({prio}); {closed} closed or "
        "taken stay in the archive {archive}"
    ),
    "migrate.queue_new_track": "a new track «{name}»",
    "migrate.queue_old_track": "{id} «{title}»",
    "migrate.new_track": "the new track",
    "migrate.queue_found": "{n} of them are cars already (a run cut short): kept",
    "migrate.queue_others": "more tracks of that name, left as they are: {ids}",
    "migrate.queue_first": "the first: {list}",
    "migrate.queues_planned": "the tracks as they are on the disk now (the steps above are not written yet)",
    "migrate.queue_by": "{depot2} migrate (schema 6)",
    "migrate.queue_why": "from {id} (the queues of before → tracks)",
    "migrate.queue_track_note": (
        "the {queue} queue of before ({prefix}-NNNN), moved here by the data migration "
        "(schema 6): a car's name is its entry's number"
    ),
    "migrate.bit_by": "raised by: {v}",
    "migrate.bit_related": "related: {v}",
    "migrate.bit_round": "in the round {v}",
    "migrate.bit_in_pr": "in PR #{v}",
    "migrate.bit_links": "(links: {v})",
    "migrate.err.read_back": "{name}: the database reads back other data than the file; nothing moved",
    "migrate.err.cars_differ": "cars differ after the migration: lost {lost}, changed {changed}",
    "migrate.err.train_car": "train {name}: car {ref} is not an open car of a track, or rides twice",
    "migrate.err.not_sqlite": "migrate moves the state into the SQLite database; this depot's storage is another",
    "migrate.err.queue_riding": (
        "the merge queue is riding (pid {pid}): its old code would write the old trains.json; stop it (or let it "
        "finish), then migrate"
    ),
    "migrate.err.not_text": (
        "{name} is not a text ({why}), yet it lies where the database keeps one: no command would read it ({n} such); "
        "move it out of the depot, or make it a text; nothing written"
    ),
    # --- the board (board.py) ---
    "migrate.spend_head": (
        "the spend by the runs' transcripts: the turns the bookings of before (once, at a run's "
        "first end) left out — a run resumed after its hand-back — on its car, once"
    ),
    "migrate.spend_planned": "the spend — after the steps above ({depot2} migrate --dry-run again once they are written)",
    "migrate.spend_none": "nothing left out: every run is booked by its turns",
    "migrate.spend_same": "nothing left out; runs that get booked_upto alone: {same}",
    "migrate.spend_total": (
        "cars {cars}, runs {agents}: to add {mtok}; runs with nothing left out {same} (they get "
        "booked_upto); skipped {skipped}"
    ),
    "migrate.spend_car": "- {car} «{title}»: +{mtok} — {agents}",
    "migrate.spend_agent": "{id} +{n} turns after the {booked} booked, {mtok}",
    "migrate.spend_skipped": "skipped ({n}):",
    "migrate.spend_skip": "- {id} ({car}): {why}",
    "migrate.spend_why": "read on from the transcript",
    "migrate.spend_by": "{depot2} migrate (spend)",
    "migrate.spend_no_log": "no transcript (never attached)",
    "migrate.spend_lost": "the transcript is not there: {path}",
    "migrate.spend_empty": "the transcript has no turns",
    "migrate.spend_short": "the transcript has {n} turns, {booked} booked: shorter than its booking",
    "migrate.spend_no_car": "no car {car}",
    "migrate.spend_passed": "its run went on in {to}: that record books the rest",
    "board.kind.car": "car",
    "board.kind.stack": "stack object",
    "board.kind.left": "left the stack",
    "board.kind.merge": "PR in the merge queue",
    "board.where.slot": "line",
    "board.where.post": "post-stack",
    "board.where.queue": "stack queue",
    "board.where.parked": "parked",
    "board.where.track": "on the track",
    "board.where.merge": "merge queue",
    "board.legend": (
        "Columns are the car's stages (Kanban); the whole car — `{depot2} car show ID`. The limits are "
        "soft: the build — the lines (stack.slots), the acceptance — the post-stack's places "
        "(stack.post_max); the cars already queued from a line or the post-stack hold them too. Past a "
        "limit or a gate (DoR — into the build, DoD — into the acceptance) only with `--force --why "
        "«…»`; the stage's history marks it forced (⚑). The docs are an optional stage after the build: "
        "they hold a build line; a car that needs them (`tracks car set --docs yes` or the sketch's line "
        "«Docs: needed») is not let into the acceptance straight from the build by its DoD — first "
        "`{depot2} car stage ID docs`. On a car: «defect N» — returns to the build, «claims N» — defects "
        "in production, «repair» — a repair car (`{depot2} claims`)."
    ),
    "board.why_repair": "repair, out of turn",
    "board.why_autostart": "autostart",
    "board.why_train": "train {name}",
    "board.slots_free": "### Lines — {used}/{max} ({free} free)",
    "board.slots_over": "### Lines — {used}/{max} ⚠ over the limit",
    "board.slots_full": "### Lines — {used}/{max} (all taken)",
    "board.slots_table": "| Line | Car | What | Train | Track | On the line | Next gate |",
    "board.slot_free_row": "| {n} | free | — | — | — | — | — |",
    "board.more": "… and {n} more",
    "board.next": "Next (`{depot2} trains next`): {parts}.",
    "board.next_none": "Next (`{depot2} trains next`): nobody.",
    "board.heading": "## Board",
    "board.stages_table": "| Stage | Cars | Limit | Longest on the stage |",
    "board.empty": "(empty)",
    "board.cars_table": "| Car | Priority | What | Train | Track | Size | Where | On the stage | Next gate |",
    "board.more_limit": "… and {n} more (`{depot2} board --limit 0`).",
    "board.next_state.now": "now (a free line takes)",
    "board.next_state.next": "when a line frees",
    "board.next_state.gated": "waiting for the DoR gate",
    "board.next_state.owner": "waiting for the owner's word",
    "board.limit_over": "{what} {used}/{max} ⚠ over the limit",
    "board.limit_full": "{what} {used}/{max} (full)",
    "board.mark_repair": "repair",
    "board.mark_repair_of": "repair {of}",
    "board.mark_returns": "defect {n}",
    "board.mark_claims": "claims {n}",
    "board.where_in_merge": "merge queue {id}",
    "board.gate_passed": "{name} passed",
    "board.summary": (
        "Board (`{depot2} board`): {counts}; the stack is a view of it: build, docs, check, acceptance, "
        "queued and the stack queue."
    ),
    # --- returns and claims (claims.py) ---
    "claims.what.car": "a car",
    "claims.what.culprit": "the culprit",
    "claims.what.repair": "the repair",
    "claims.what.old_culprit": "the old culprit",
    "claims.no_pr": "#{n}: no car and no stack object with this PR",
    "claims.bad_ref": "{what} is st-NNNN, tr-NNNN:N or #PR, not {text}",
    "claims.not_on_prod": (
        "{ref} is on the stage «{stage}», not in production (a claim is for an arrived car; a "
        "defect before the merge is a return to the build, «rework»: {depot2} stack start from the "
        "post-stack)"
    ),
    "claims.of_and_bug": "--of {of} is not a car (st-NNNN, tr-NNNN:N, #PR), and --bug {bug}: one bug only",
    "claims.of_needed": "--of: the culprit (st-NNNN, tr-NNNN:N, #PR) or a bug's id from BUGS.md",
    "claims.no_bug": "no bug {bug} in {path}",
    "claims.no_bugs": "no table of defects (repair.bugs): {why}",
    "claims.gate": "claim",
    "claims.target": "repair",
    "claims.title_bug_what": "repair: {bug} — {what}",
    "claims.title_bug": "repair: {bug}",
    "claims.title_car": "repair: {ref} {title}",
    "claims.added_ref": "{id} — repair {ref}: the head of the stack queue ({n}/{max}), autostart yes, stage sketch",
    "claims.added_ref_no_brief": (
        "{id} — repair {ref}: the head of the stack queue ({n}/{max}), autostart yes, stage "
        "sketch; no brief — the DoR waits for it ({depot2} stack set {id} --brief …)"
    ),
    "claims.added_noref": (
        "{id} — repair (culprit not found): the head of the stack queue ({n}/{max}), autostart yes, stage sketch"
    ),
    "claims.added_noref_no_brief": (
        "{id} — repair (culprit not found): the head of the stack queue ({n}/{max}), "
        "autostart yes, stage sketch; no brief — the DoR waits for it ({depot2} stack set "
        "{id} --brief …)"
    ),
    "claims.claim_added": "{ref}: claim №{n} (repair {repair}); claims now {claims}",
    "claims.culprit_later": "when the culprit is found — {depot2} repair link {id} --of <st-…|tr-…:N|#PR>",
    "claims.bugs_md": "BUGS.md: in the row {bug}, under «where to», — {id}",
    "claims.forced": "{id}: checks passed with --force ({why}): {gates}",
    "claims.self_repair": "{ref} cannot be its own repair",
    "claims.already": "{repair} is already the repair of {of}: the claim is recorded",
    "claims.not_repair_car": "{ref} is not a repair car: what defect it fixed — --why «…»",
    "claims.dup": "{of} already has a claim with the repair {repair} and this reason",
    "claims.move_unmet": "{repair} is already the repair of {old}: move the claim to {of}",
    "claims.moved": "{old}: the claim with the repair {repair} moved to {of}; claims now {claims}",
    "claims.linked": "{of}: claim №{n} (repair {repair}): {why}; claims now {claims}",
    "claims.linked_inside": "{of}: claim №{n} (repair {repair}, inside a car): {why}; claims now {claims}",
    "claims.by_pre_stage": "stack start (before the stages)",
    "claims.migrated": "defects: returns written on {n} cars (returns to the build {total})",
    "claims.tail_repair": "repair {id}",
    "claims.tail_bug": "bug {id}",
    "claims.returns_line": "Defects: returns to the build — {n}; the last {at}: {why}.",
    "claims.claims_head": "Claims: {n}:",
    "claims.repair_fixes": "Repair: fixes {of}.",
    "claims.repair_fixes_bug": "Repair: fixes {of}, bug {bug} (BUGS.md).",
    "claims.repair_nocul": "Repair: culprit not found ({depot2} repair link {ref} --of …).",
    "claims.repair_nocul_bug": "Repair: culprit not found ({depot2} repair link {ref} --of …), bug {bug} (BUGS.md).",
    "claims.fixes_line": "Fixes the claims: {list}.",
    "claims.bad_day": "--{name} is a date YYYY-MM-DD, not {text}",
    "claims.period_all": "all time",
    "claims.period": "from {since} to {until}",
    "claims.since_start": "the start",
    "claims.until_today": "today",
    "claims.report_head": "## Defects and claims — {period}",
    "claims.report_means": (
        "A defect — a car came back to the build after it was handed in (from the acceptance, "
        "«rework», or from the queued). A claim — a defect in production after «arrived»: a "
        "repair car (`{depot2} repair add --of …`)."
    ),
    "claims.report_total": (
        "Total: defects {returns}, claims {claims} — on {cars} cars; repairs {repairs} ({open} in work)."
    ),
    "claims.by_tracks": "### By track",
    "claims.tracks_table": "| Track | Cars | Defects | Claims |",
    "claims.off_tracks": "off the tracks (stack)",
    "claims.cars_head": "### Cars",
    "claims.cars_table": "| Car | What | PR | Defects | Claims | Details |",
    "claims.det_return": "defect {at}: {why}",
    "claims.det_claim": "claim {link}",
    "claims.repairs_head": "### Repairs",
    "claims.repairs_table": "| Repair | What | Stage | Fixes | Bug (BUGS.md) |",
    "claims.none": "No defects and no claims {period}.",
    # --- the executors' runs (agents.py) ---
    "agents.role.sketch": "sketch",
    "agents.role.plan": "project",
    "agents.role.build": "build",
    "agents.role.docs": "docs",
    "agents.role.mergefix": "merge fix",
    "agents.role.check": "check",
    "agents.state.working": "working",
    "agents.state.silent": "silent",
    "agents.state.background": "awaits background",
    "agents.state.waiting": "waiting",
    "agents.state.finished": "finished",
    "agents.state.stopped": "stopped",
    "agents.state.unattached": "not attached",
    "agents.state.lost": "transcript not found",
    "agents.state_means": (
        "working — new lines in the transcript; silent — not a line for longer than "
        "agents.silent_min; awaits background — its turn ended while background work of its own (a heavy run, "
        "a watch) runs: alive, it resumes when that work is done; waiting — it handed in a car and has more to get "
        "(agents next) — a car of its queue or its locomotive's tail that has not arrived; "
        "paused — `agents pause`: its line kept, it gets nothing until `agents resume`; finished "
        "— the transcript is closed (the spend is booked on the car; «not settled» — not yet: "
        "`agents settle`); "
        "stopped — `agents stop` (the orchestrator stops the process); not attached — no `agents "
        "attach`"
    ),
    "agents.st_stopped": "stopped {at}: {why}",
    "agents.st_finished_at": "finished {at}",
    "agents.st_unattached": "not attached ({depot2} agents attach {id} <run id>)",
    "agents.st_lost": "transcript not found: {path}",
    "agents.st_finished_by_user": "finished (stopped by the user)",
    "agents.st_silent": "silent {age}",
    "agents.st_background": (
        "awaits background {age}: {n} background task(s) of its own open — it resumes when they end (a settle "
        "leaves it live)"
    ),
    "agents.st_unsettled": (
        "{was}, not settled: {mtok} not booked on the car yet — a reading writes nothing ({depot2} agents settle)"
    ),
    "agents.slot_n": "L{n}",
    "agents.post_n": "PS{n}",
    "agents.booked_finished": "{id} finished: {mtok} booked on the car {car} (on the car in all {total})",
    "agents.booked_stopped": "{id} stopped: {mtok} booked on the car {car} (on the car in all {total})",
    "agents.no_car": "{id}: {mtok} not booked — the car {car} is gone ({why})",
    "agents.booked_more": (
        "{id}: {turns} turns more after its hand-back — {mtok} booked on the car {car} (on the car in all {total})"
    ),
    "agents.role_build_stage": (
        "role «{role}»: the car is on the stage «{stage}» — the build starts from a sketch, a "
        "project or a build (a parked PR)"
    ),
    "agents.role_docs_stage": (
        "role «{role}»: the car is on the stage «{stage}», and the role takes the stage "
        "«{docs}» (it holds the build's line): {depot2} car stage {ref} docs"
    ),
    "agents.role_check_stage": (
        "role «{role}»: the car is on the stage «{stage}», and the role takes the stage «{check}» (after the "
        "build, on its line): {depot2} car stage {ref} check"
    ),
    "agents.check_own_run": (
        "role «check» on {ref}: a check is a fresh run of its own, never a run's new role or a car in its queue — {cmd}"
    ),
    "agents.check_rides": (
        "role «check»: {ref} rides {lead}, and a pulled car is checked in its locomotive's check: {depot2} "
        "agents start {lead} --role check"
    ),
    "agents.check_no_pr": "role «check»: {ref} has no PR — nothing to check",
    "agents.check_run_new": (
        "the run {run} is held by {id} ({car}): a check of {ref} is a new run, never one another record had "
        "(a build's, a docs', a merge fix's resumed)"
    ),
    "agents.role_docs_slot": (
        "role «{role}»: the stage «{docs}» holds the build's line, and {st} is not on a line; "
        "onto a line — {depot2} tracks car stack {ref} --start, then {depot2} car stage {ref} docs"
    ),
    "agents.role_stages": "role «{role}»: the car is on the stage «{stage}», and the role takes the stages: {stages}",
    "agents.no_usage": "no usage window reading: --usage X (a share or %), stop {stop} (usage.stop_at)",
    "agents.no_usage_read": (
        "no usage window reading: agents.usage_cmd gave none ({why}); --usage X (a share or %), stop {stop} "
        "(usage.stop_at)"
    ),
    "agents.usage_read": "the usage window {usage} (read by agents.usage_cmd; --usage beats it)",
    "agents.usage_cmd_timeout": "no answer in {s} s",
    "agents.usage_cmd_failed": "it failed: {why}",
    "agents.usage_cmd_no_number": "no number in its answer «{out}»",
    "agents.over_stop": "window {usage} ≥ stop {stop} (usage.stop_at)",
    "agents.busy": "{id} ({role}) is on the car already: {words}; to end it — {depot2} agents stop {id} --why «…»",
    "agents.target": "agent: {role}",
    "agents.by_orchestrator": "orchestrator",
    "agents.heading": "## Agents",
    "agents.none": "No live agents.",
    "agents.none_live": "No live agents (`{depot2} agents --all`: all).",
    "agents.table": "| Agent | Car | Role | Who | Started | State | Turns | Spent | Last action | Line |",
    "agents.forced_mark": "gates with --force",
    "agents.legend": (
        "State: {means}. Spent — by the transcript (%UW and MTok, as everywhere); on the car by its "
        "turns: when it ends, and again when a run resumed after its hand-back rests — never twice; a "
        "run with several cars books each turn on the car in its hands then (its locomotive: its start "
        "and its tail)."
    ),
    "agents.show_who": "- who: {by}; started {at}",
    "agents.show_who_usage": "- who: {by}; started {at}; window at the start {usage} (stop {stop})",
    "agents.show_forced": "- gates passed with --force ({why}): {gates}",
    "agents.show_state": "- state: {text}",
    "agents.show_agent": "- agent {agent}, transcript {path}",
    "agents.show_turns": "- turns: {turns}; spent: {spent}",
    "agents.show_turns_booked": "- turns: {turns}; spent: {spent} (booked on the car)",
    "agents.show_turns_part": (
        "- turns: {turns}; spent: {spent}; booked on the car {booked}, not yet {left} ({n} turns after the booking)"
    ),
    "agents.show_ctx": "- context: now {now}, peak {max}",
    "agents.ctx_k": "{k}k",
    "agents.ctx_part": "{pct}%",
    "agents.show_stack": "- stack: {slot}",
    "agents.show_files": "- the run's files: {folder} (in artifacts.dir)",
    "agents.show_worktree": "- its worktree: {path}",
    "agents.show_rules": "- rules: {paths} (rules.files, or the role's own rules.roles)",
    "agents.show_actions": "Last actions ({n} of {total}):",
    "agents.cell": "agent {id} ({role}): {state}",
    "agents.cell_last": "agent {id} ({role}): {state}; last — {action} ({at})",
    "agents.where_queue": "queue",
    "agents.st_waiting": "{car} handed in; next — {next} ({depot2} agents next {id})",
    "agents.st_given": "waiting for its message: {car} given at {at} (agents {by})",
    "agents.lead_tail": "the locomotive {car} again, its tail",
    "agents.booked_part": "{id}: {mtok} booked on the car {car} for {turns} turns (on the car in all {total})",
    "agents.busy_queued": "{id} has {ref} in its queue, not started: {depot2} agents uncarry {id} {ref} --why «…»",
    "agents.over_ctx": "context {now} > ceiling {max} (agents.ctx_max): the rest of {id} goes to a fresh agent — {cmd}",
    "agents.own_branch": "{ref}: {what} — not its locomotive's ({lead}): an agent has one branch and one PR",
    "agents.own_branch_b": "branch {branch}",
    "agents.target_carry": "the queue of {id}",
    "agents.target_give": "{ref} ({role})",
    "agents.target_role": "{id}: {role}",
    "agents.took": (
        "{id} takes the run of {other} ({state}, the same car {car}): it books from turn {n} on; {other} books no more"
    ),
    "agents.moved_why": "carried to {id}",
    "agents.say_brief": " Its brief: read it with `{cmd}` (version {version}).",
    "agents.brief_none": "Its brief is not in the database ({why}): do not go on without it, tell the orchestrator.",
    "agents.say_rules": "Rules: read each with {cmds}.",
    "agents.say_next": (
        "Next car: {ref} «{title}» ({role}).{brief} When it is done, hand back a short report on it; "
        "then you get the next one ({left} more in the queue)."
    ),
    "agents.say_tail": (
        "The queue is done: back to the locomotive {ref} «{title}» ({role}).{brief} Finish it and hand back your report."
    ),
    "agents.say_role": "{ref} «{title}»: now {role}.{brief} Go on in the same run; hand back a report at its end.",
    "agents.show_ctx_cap": "- context: now {now}, peak {max}, ceiling {cap} (agents.ctx_max)",
    "agents.show_queue": "- the cars (locomotive {lead}): {items}",
    "agents.show_took": "- the run taken from {other} at its turn {n}",
    "agents.show_passed": "- its run went on in {to}",
    "agents.state.paused": "paused",
    "agents.st_paused": "paused {at}: {why} — {now} ({depot2} agents resume {id})",
    "agents.paused_rests": "it has handed back",
    "agents.paused_works": "it works on to a commit",
    "agents.st_handed": "handed over to {to} {at}: {why}",
    "agents.over_ctx_to": (
        "the run of {id}: context {now} > ceiling {max} (agents.ctx_max) — the rest goes to a fresh "
        "agent (without --to)"
    ),
    "agents.say_pause": (
        "Pause ({why}): bring {ref} «{title}» to a commit, push it and hand back a short report — "
        "what is done and what is left. Start nothing new; the next message resumes you."
    ),
    "agents.say_resume": (
        "The pause is over: go on with {ref} «{title}» ({role}).{brief} When it is done, hand back a "
        "short report on it."
    ),
    "agents.target_resume": "{ref} ({role}) again",
    "agents.target_hand": "the rest of {ref} → {to}",
    "agents.fresh": "a fresh agent",
    "agents.hand_works": (
        "{id} still works (its last line {at}): pause it and wait for its hand-back — {depot2} agents "
        "pause {id} --why «…»"
    ),
    "agents.booked_handed": "{id} handed over: {mtok} booked on the car {car} (on the car in all {total})",
    "agents.hand_took": "{id} takes the run of {other} ({state}): it books from turn {n} on; {other} books no more",
    "agents.hand_item": "{ref} «{title}» ({role})",
    "agents.hand_head": (
        "You take over the locomotive {lead} «{title}» from {id} ({why}): the same branch, the same "
        "PR, the same run's folder."
    ),
    "agents.hand_branch": "Branch: {branch}{pr}.",
    "agents.hand_files": "The run's folder: {folder}.",
    "agents.hand_worktree": "The worktree: {path}.",
    "agents.hand_done": "Handed in (their commits are on the branch, each with its ref in its title): {cars}.",
    "agents.hand_done_none": "Handed in: none yet.",
    "agents.hand_on": (
        "In your hands: {car}.{brief} {id} worked on it, its work so far is on the branch: finish it; "
        "if it is done and pushed, hand back its short report at once."
    ),
    "agents.hand_next": "In your hands: {car}, a new car.{brief} When it is done, hand back a short report on it.",
    "agents.hand_tail": "In your hands: the locomotive's tail, {car}: the PR, its checks, the report.",
    "agents.hand_rest": "Then, one at a time, as the orchestrator gives them: {cars}.",
    "agents.hand_lead_tail": "the locomotive {lead} again, its tail",
    "agents.hand_how": (
        "After each car: its commits (its ref in each title), a push, a short report; then wait for "
        "the next message. Start no car by yourself."
    ),
    "agents.show_paused": "- paused {at}: {why} ({by}); {depot2} agents resume {id}",
    "agents.show_hand_from": "- the rest of the locomotive taken over from {other} ({why})",
    "agents.show_hand_to": "- its rest handed over to {to}",
    "agents.usage_bad": "--usage is the usage window's share: 0.62, 62 or 62%, got {text}",
    "agents.usage_range": "--usage is the usage window's share, 0-100 %, got {text}",
    "agents.no_agent": "no agent {id} ({depot2} agents --all)",
    "agents.stack_no_car": "{ref} is no track's car: an agent runs on a car (tr-NNNN:N)",
    "agents.role_one_of": "a role is one of {roles}",
    "agents.attach_live": "{id} is {state}: only a live agent is attached",
    "agents.run_id": "a run id is letters and digits (the executor's run id), got {id}",
    "agents.no_file": "no file {path}",
    "agents.attached_already": "{id} is attached to {run} already ({path})",
    "agents.run_held_live": (
        "{run} is {id}'s, and {id} is live: stop it first ({depot2} agents stop {id} --why «…») or give it the "
        "new role itself ({depot2} agents role {id} ROLE)"
    ),
    "agents.run_held_car": (
        "{run} is {id}'s, on another car ({car}): a run takes another car through its queue ({depot2} agents "
        "carry {id} {ref})"
    ),
    "agents.why_needed": "{cmd} needs a reason: --why «…»",
    "agents.state_already": "{id} is {state} already",
    "agents.pause_not_live": "{id} is {state}: nothing to pause",
    "agents.paused_already": "{id} is paused already ({why}): {depot2} agents resume {id}",
    "agents.not_paused": "{id} is not paused ({depot2} agents pause {id} --why «…»)",
    "agents.hand_not_live": (
        "{id} is {state}: nothing to hand — a new run on its locomotive: {depot2} agents start {car} --role R"
    ),
    "agents.hand_next_empty": (
        "nothing to hand with --next: the queue of {id} is empty and its locomotive {car} is in its hands "
        "(without --next it goes over in the hands)"
    ),
    "agents.to_itself": "--to is another agent's record, not {id} itself",
    "agents.to_passed": "{id} passed its run on to {to}: --to {to}",
    "agents.to_live": (
        "{id} is live, with work of its own: --to takes the run of a record that is over (finished or stopped)"
    ),
    "agents.to_no_run": "{id} has no run: it was never attached",
    "agents.to_no_transcript": "{id}: its transcript is not found ({path})",
    "agents.to_works": "the run of {id} works now (its last line {at}): it takes the rest when it rests",
    "agents.passed_on": "{id} passed its run on to {to}: give the work there",
    "agents.stopped_new": (
        "{id} is stopped: a new record takes its run — {depot2} agents start {car} --role R, then {depot2} "
        "agents attach ag-N {run}"
    ),
    "agents.run_id_ph": "<run id>",
    "agents.is_paused": (
        "{id} is paused ({why}): {depot2} agents resume {id} --usage N first, then {depot2} agents {cmd}"
    ),
    "agents.carry_lead": "{ref} is the locomotive of {id}: it comes back into its hands after its queue",
    "agents.carry_queued": "{ref} is in the queue of {id} already",
    "agents.carry_hands": "{ref} is in the hands of {id} now",
    "agents.carry_at": "--at is a place in the queue, 1-{max}",
    "agents.uncarry_started": (
        "{ref} was in the hands of {id}: a started car stays with its run (its turns are on it, its work on the "
        "run's branch)"
    ),
    "agents.uncarry_none": "{ref} is not in the queue of {id}",
    "agents.next_arrived": "the cars of its queue have arrived ({cars})",
    "agents.next_queue_empty": "its queue is empty",
    "agents.next_lead_arrived": "its locomotive {car} has arrived",
    "agents.next_lead_hands": "its locomotive {car} is in its hands",
    "agents.next_nothing": (
        "nothing to give {id}: {why} and {lead} — {depot2} agents carry {id} REF first, or the run ends by its "
        "hand-back"
    ),
    "agents.role_already": "{id} has {car} as {role} already",
    # --- the command line (cli.py) ---
    "cli.note_added": "{id}: note {n} — {note}",
    "cli.unlock_decision": "The owner lifted the lock {lock} ({id}, condition «{condition}»): {reason}",
    "cli.forced": "{id}: gates passed with --force ({why}): {gates}",
    "cli.stage_on_add": (
        "--stage on an add is bogie, sketch or project, not «{stage}»; after that the car's commands move it"
    ),
    "cli.question_open": (
        "{car}: question {n} open: {q} (the DoR waits for the answer: {depot2} car answer {id} {n} --answer «…»)"
    ),
    "cli.question_closed": "{car}: question {n} closed: {answer}",
    "cli.project_required": "{car}: the project is required: {why}",
    "cli.project_required_off": "{car}: the mark «project required» is lifted",
    "cli.priority_show": "{ref}: priority {cell} ({min}-{max}, 10 is the most important; {default} by default)",
    "cli.agent_started": (
        "{id} — {role}, {car} ({by}): now start the agent; its run id — {depot2} agents attach {id} <run id>"
    ),
    "cli.agent_files": "the run's files: {path}",
    "worktree.no_clone": "merge.clone and merge.worktrees name no main clone and no worktrees' folder",
    "worktree.bad_branch": "«{branch}» is no branch name",
    "worktree.not_a_worktree": "{path} is there and is no worktree: left as it is",
    "worktree.failed": "⚠ the worktree is not made: {why}",
    "worktree.fetch_failed": "⚠ git fetch {remote} {base} failed ({why}): from what the main clone has",
    "worktree.made": "worktree: {path} — new, branch {branch} from {source}",
    "worktree.there": "worktree: {path} — there already (on {branch}), left as it is",
    "worktree.linked": (
        "{dir} → the main clone's (a link: install nothing through it; a car that changes {lockfile} replaces it "
        "by an install of its own, removed when its run is over)"
    ),
    "worktree.link_there": "{dir}: a link there already, left as it is",
    "worktree.own_there": "{dir}: there already, no link — an install of its own, removed when its run is over",
    "worktree.no_target": "{dir}: the main clone has none — no link",
    "worktree.lockfile_differs": (
        "{dir}: no link — {lockfile} is not the main clone's: an install of its own, removed when its run is over"
    ),
    "worktree.link_failed": "⚠ {dir}: no link ({why})",
    "worktree.own_removed": "{id} is over: its own install {dirs} in {path} removed (rebuilt from its lockfile)",
    "worktree.own_kept": "⚠ {id} is over: its own install {dir} in {path} stays ({why})",
    "cli.agent_rules": "rules, read from the database: {items}",
    "cli.agent_rule_item": "`{cmd}` (version {version})",
    "cli.agent_brief": "brief, read from the database: `{cmd}` (version {version})",
    "cli.agent_brief_none": "⚠ brief: {why}",
    "cli.agent_rule_not": "rule {path} not handed to the run: {why}",
    "cli.agent_attached": "{id} → {agent} ({path}): {state}, turns {turns}, spent {spent}",
    "cli.agent_stopped": "{id} stopped ({why}): the orchestrator stops the process",
    "cli.agents_settled_none": "nothing to settle: every run that is over is booked",
    "cli.agent_next": "{id}: {was} handed in; in its hands {car} ({role}); {left} in its queue",
    "cli.agent_role": "{id}: {car} — now {role} (was {was})",
    "cli.agent_carried": "{id}: {ref} ({role}) in its queue, {n} of {total}",
    "cli.pr_or_none": "a PR number, its URL (https://github.com/OWNER/NAME/pull/N) or none, not «{value}»",
    "cli.pr_arg": "a PR number or its URL (https://github.com/OWNER/NAME/pull/N), not «{value}»",
    "cli.agent_moved": "{ref} left the queue of {other} for {id}",
    "cli.agent_uncarried": "{id}: {ref} out of its queue ({why}); {left} left",
    "cli.agent_say": "the message to the run {to} (SendMessage):",
    "cli.agent_say_no_run": "of {id} (not attached yet)",
    "cli.agent_paused": (
        "{id}: paused ({why}), its line kept; it gets its work again by {depot2} agents resume {id} --usage N"
    ),
    "cli.agent_paused_rests": "it has handed back: no message to send",
    "cli.agent_resumed": "{id}: working again — in its hands {car} ({role}); {left} in its queue",
    "cli.agent_handed": (
        "{id} → {to}: the rest of the locomotive {car} — handed in {done}, in its hands {hands}, "
        "{left} in its queue; {id} stopped"
    ),
    "cli.agent_hand_fresh": (
        "the hand-over for a fresh agent (start it with this text, then {depot2} agents attach {id} <run id>):"
    ),
    "cli.check_either": (
        "one at a time: --from-pr (the PR's lines), a mark by hand (N ok|n/a|bad --why …) or the checker's "
        "file (--agent AG --file FILE)"
    ),
    "cli.checks_empty": "the third check is empty: no principles with check: true ({depot2} principles checks)",
    "in.cli.principle_letter": r"[a-z]",
    "cli.no_principle": "no principle {n} in the third check; there are: {labels} ({depot2} principles checks)",
    "cli.none_word": "none",
    "cli.bad_mark": "a mark is ok, n/a or bad, not «{word}»",
    "cli.mark_by_hand": "{ref}: principle {label} — {mark} by hand",
    "cli.track_reopened": "{track} reopened: back in the lists, it takes new cars",
    "cli.mark_by_hand_line": "{ref}: principle {label} — {mark} by hand: {line}",
    "cli.line_pr_only": "--line, --why and --pr go only with a mark (N MARK) or with --from-pr",
    "cli.check_agent_file": "--agent AG and --file FILE go together, without --line, --pr or --why",
    "cli.check_file_unread": "{path}: not read ({error})",
    "cli.hand_needs_why": (
        "a mark by hand is the owner's word: it beats the PR's line and the checker's, so it says why — {cmd}"
    ),
    "cli.train_waits": "waits: {name} «{title}» — {why}",
    "cli.train_added": "{name} added (position {n}, «design», {prio})",
    "cli.web_port": "error: {name} web: cannot open the port {port}: {err}",
    "cli.web_url": "{name}: {url} — view only, no authorization, this computer only; Ctrl+C stops it",
    "cli.web_hosts": "{name}: also by the names in web.hosts (the same computer): {urls}",
    "cli.web_bad_host": "warning: web.hosts: not a host name, skipped: {bad}",
    "cli.web_resumed": "{name}: restarted on the new code ({code})",
    "cli.web_restart": "{name}: the code changed — restarting",
    "cli.import_dry": (
        "DRY RUN: would import {n} principles from {file}; the render equals the file line for line "
        "({lines} lines), but the banner and the sections' headings in today's words"
    ),
    "cli.principle_replaced": "{id} → replaced by {by}",
    "cli.principle_dropped": "{id} → dropped",
    "cli.queues_migrate_dry": "DRY RUN: would move {n} entries and objects",
    "cli.queues_migrate": "moved: {n} entries and objects",
    "cli.migrate_manual": (
        "the depot waits for migrate: its data are schema {old}, this depot2 reads {new}, and migrate.auto is off: "
        "nothing written. `{depot2} migrate --dry-run`, then `{depot2} migrate` (a person's step), then the command again"
    ),
    "cli.migrate_pending": (
        "the depot waits for migrate: its data are schema {old}, this depot2 reads {new}. A reading "
        "writes nothing and reads nothing until then: `{depot2} migrate`, or any command that writes, "
        "brings the data to today's form first"
    ),
    "cli.train_state_arrived": (
        "arrived is not reached by trains state: {depot2} trains done NAME (every car merged or "
        "dropped; past the gate: --force --why «…»)"
    ),
    "cli.train_state_scrapped": "scrapped is not reached by trains state: {depot2} trains drop NAME --why «…»",
    "cli.train_state_bad": (
        "a train moves to design, impl or merge, got {text}; it arrives by {depot2} trains done "
        "NAME, is scrapped by trains drop NAME --why «…»"
    ),
    # --- the command line's help (cli.py; the config's language is read before the parser is built) ---
    "cli.help.queues_json": "the entries as data (the web's «Queues»)",
    "cli.help.car_docs": (
        "its docs are needed: with yes it goes into the acceptance only through the stage «docs» "
        "(car stage REF docs); it wins over its sketch's line «Docs: needed»"
    ),
    "cli.help.car_stack": (
        "put the car into the agents' stack (linked); --start: onto a free line now (a car of a "
        "live train: its train in «implementation», within its lines)"
    ),
    "cli.help.car_check": (
        "its marks by the principles and the depot's scan of its PR's head: print them; --from-pr reads its PR's "
        "«Principles check» (and scans the head anew when the scan is missing, stale or an error); --agent AG "
        "--file FILE files a fresh checker's marks (stage «check»); N MARK --why sets one by hand (the "
        "owner's word: it wins over the PR's line and the checker's)"
    ),
    "cli.help.check_rest": "a principle's number and ok | n/a | bad",
    "cli.help.trains": (
        "the trains (trains.json): named runs of cars — design, implementation, merge queue; no action: print them"
    ),
    "cli.help.trains_add": "a new train, in «design»",
    "cli.help.owner_word": "its way into «implementation» is the owner's word",
    "cli.help.owner_word_set": (
        "yes (the flag alone, as on add) or no: its way into «implementation» is the owner's word"
    ),
    "cli.help.trains_next": (
        "what a free line takes now: a repair out of turn, then the trains in «implementation» "
        "by priority (their cars past the DoR), then the stack's autostart queue"
    ),
    "cli.help.car": (
        "one car (tr-NNNN:N or st-NNNN): its stage, show, its open questions, the stage «project» required"
    ),
    "cli.help.stage_by": "who (default: car stage), e.g. «owner»",
    "cli.help.answer_by": "whose answer, e.g. «owner»",
    "cli.help.needs_project": (
        "the stage «project» is required (the data model, the server, privacy and policy; size "
        "L is by itself): the DoR asks for it"
    ),
    "cli.help.needs_why": "why, e.g. «data schema»",
    "cli.help.board_view": "stack: the stack's view (build, docs, check, acceptance, queued, the queue): stack --md",
    "cli.help.repair": (
        "defects and claims: a claim on a car on production and its repair car (repair add --of …), "
        "its culprit found later (repair link)"
    ),
    "cli.help.repair_title": "default: «repair: <the culprit or the bug>»",
    "cli.help.repair_by": "who (default: repair add), e.g. «owner»",
    "cli.help.claims": "defects and claims: which tracks and cars gave them, for a period",
    "cli.help.agents_settle": (
        "book the runs that are over (their log says they finished) and the resumed ones that "
        "rest on their cars, and commit; a reading (agents, agents show) writes nothing"
    ),
    "cli.help.agents_start": (
        "the gates (the role and the car's stage, the usage window's stop, one live agent per "
        "car; a build: its line or the DoR, then onto a line; docs: the stage «docs», on the "
        "build's line; check: the stage «check», a car with a PR, a new run), then ag-NNNN: its id, the "
        "first line; then the run's folder (artifacts.dir) and the builders' rules (rules.files) to hand to "
        "the run; a check's: its PR, head, brief, the author's lines, the principles and how to file"
    ),
    "cli.help.agents_role": (
        "the stages it takes: sketch — bogie, sketch; plan — sketch, project; build — its car on "
        "a line, or onto one through the DoR; docs — docs (on the build's line: car stage REF "
        "docs first); mergefix — acceptance, queued; check — check (a new run: agents start only)"
    ),
    "cli.help.agents_by": "who starts it (default: orchestrator)",
    "cli.help.agents_stop_by": "who stops it (default: orchestrator)",
    "cli.help.agents_next": (
        "the car in its hands handed in (its window closed, its turns booked), the next one given: "
        "the first of its queue, after the queue its locomotive again (its tail); the gates of a "
        "start (the window, the context ceiling agents.ctx_max; a car of the queue: its role and "
        "DoR, a second agent, one branch); prints the message for the run"
    ),
    "cli.help.agents_carry": (
        "a car into the agent's queue (a car another live agent has only in its queue moves "
        "here); its own gates come at agents next"
    ),
    "cli.help.agents_carry_role": "its role (default: the agent's role now)",
    "cli.help.agents_uncarry": "a car not started out of the agent's queue, with why",
    "cli.help.agents_role_cmd": (
        "the same agent, the same car (the one in its hands), a new role — a sketch, then its "
        "build — through that role's gates; prints the message for the run"
    ),
    "cli.help.agents_give_by": "who gives it (default: orchestrator)",
    "cli.help.agents_set": (
        "correct a run's record: its usage window at the start (--usage), with why; its history keeps the one before"
    ),
    "cli.arg.agents.set.usage": "the window at its start: 0.62, 62 or 62%%",
    "cli.help.agents_set_why": "why the record is corrected (into its history)",
    "cli.agent_set_usage": "{id}: the window at its start {usage} (was {was}; its history keeps it)",
    "cli.help.agents_pause": (
        "the agent gets nothing until agents resume, its line kept: it brings the car in its "
        "hands to a commit, pushes and hands back; prints the message for the run when it works"
    ),
    "cli.help.agents_pause_by": "who pauses it (default: orchestrator)",
    "cli.help.agents_resume": (
        "a paused agent gets the car in its hands again, through the gates of agents next (the "
        "window, the context ceiling; a car of the queue: its role and DoR); prints the message "
        "for the run"
    ),
    "cli.help.agents_hand": (
        "the rest of its locomotive, whole, to another agent: a new record on the same "
        "locomotive, branch and run folder with the cars handed in, the car in its hands and the "
        "rest of its queue; the old one stopped, its spend booked; prints the hand-over"
    ),
    "cli.help.agents_hand_to": (
        "the record whose run takes it (over: finished or stopped; resting); default: a fresh agent, attached later"
    ),
    "cli.help.agents_hand_next": (
        "the car in its hands was handed in (as agents next takes it): the new record gets the next one"
    ),
    "cli.help.agents_hand_why": "why it is handed over (kept in the history; with --force, why past the gates too)",
    "cli.help.principles_checks": "the three checks: the owner's words, «Check against the code», the check principles",
    "cli.help.merge_word": "the owner's words, verbatim (e.g. «merge»)",
    "cli.help.merge_handoff": (
        "a merged PR whose ride did not end stops being watched: its deploy rides with the "
        "next merge (it stays «rolling» until that one arrives)"
    ),
    "cli.help.merge_rerun": "gh run rerun --failed for the run GitHub left unstarted («waits for GitHub»)",
    # --- the command line's help, by command (cli.py: cli.cmd.<command>, cli.arg.<command>.<option>; argparse reads %% and %(default)s in them) ---
    "cli.arg.force.why": "why it goes past the gate (with --force)",
    "cli.arg.dod.heavy": "Heavy (the full test run elsewhere): green, red, local, n/a or words",
    "cli.arg.dod.scan": (
        "the private scan: clean (its last line CLEAN), dirty, or words; with gates.principles_by: check the "
        "depot's own scan of the PR's head counts instead"
    ),
    "cli.arg.dod.shots": "the screenshots: yes (looked at), n/a (nothing to see), or words",
    "cli.arg.take.n": "the new car's name (default: the next free number; a taken one is refused)",
    "cli.arg.take.size": "the new car's size, a key of usage.sizes (doc S M L)",
    "cli.arg.take.title": "the new car's title (default: the entry's)",
    "cli.arg.effort.size": "a key of usage.sizes (doc S M L), in %%UW",
    "cli.arg.effort.est-pct": "the expected effort in %%UW (instead of the size's)",
    "cli.arg.effort.est-mtok": "… or in MTok",
    "cli.arg.effort.spent-mtok": "the spend in MTok (price-weighted input-equivalent)",
    "cli.arg.effort.transcript": "… or summed from an agent's transcript (.jsonl or a task's .output)",
    "cli.arg.state": "the state dir (default %(default)s)",
    "cli.arg.set": "override a config value for this run, e.g. stack.slots=6",
    "cli.cmd.db": "SQLite storage: inspect and back up",
    "cli.cmd.db.status": "storage and indexing status",
    "cli.cmd.db.backup": "write a consistent database snapshot to a new file",
    "cli.arg.db.backup.target": "new backup file",
    "cli.cmd.db.check": "database integrity and foreign-key checks",
    "cli.cmd.db.export": "every resource of the database into a new folder as the files of before (JSON, JSONL)",
    "cli.arg.db.export.target": "a new folder (it must not exist)",
    "cli.cmd.search": "FTS5 search over the records and the texts, or explicitly enabled vector search",
    "cli.arg.search.query": "words or quoted phrases to find",
    "cli.arg.search.type": "an entity's type (car, track, train, wish, decision…) or a text's kind (brief, doc…)",
    "cli.arg.search.stage": "lifecycle stage or status",
    "cli.arg.search.limit": "results per page, 1..100 (default 20)",
    "cli.arg.search.offset": "number of results to skip (default 0)",
    "cli.arg.search.vector": "use embeddings instead of FTS5",
    "cli.arg.search.rebuild": "rebuild derived search indexes",
    "cli.arg.search.embeddings": "with --rebuild: refresh pending embeddings",
    "cli.cmd.round": "run a team round",
    "cli.arg.round.kind": "required, but with --resume",
    "cli.arg.round.brainstorm": "brainstorm: the approved entry to run (bs-NNNN)",
    "cli.arg.round.input": "questions file (ballot), topic file (discuss), notes (review)",
    "cli.arg.round.context": "another file for the bundle (repeatable)",
    "cli.arg.round.since": "review: PRs merged after this ISO time (default: the last review)",
    "cli.arg.round.pr": "review: ONE PR (gh pr view: body and files) instead of the merges",
    "cli.arg.round.only": "a solo round: ONE character (id or name); round 1 and the lock pass, no debate",
    "cli.arg.round.item": "the team stack item this round runs: it records the round and its cost",
    "cli.arg.round.resume": (
        "go on with a round a fatal error aborted, or one whose process died while it ran: its answers saved stay, "
        "only the missing are called (a brainstorm whose process died: its fee comes back instead)"
    ),
    "cli.arg.round.dry-run": "no model calls: prompt sizes and the plan",
    "cli.cmd.report": "rebuild a round's report.md from its saved data (no model call)",
    "cli.arg.report.round": "e.g. 2031-04-02-discuss-2",
    "cli.cmd.payout": "record the owner's payout",
    "cli.arg.payout.settles": "close a pending item (pend-NNNN) with this payout",
    "cli.cmd.fine": "the owner's fine: take n tokens (never below zero)",
    "cli.arg.fine.character": "a character or 'all'",
    "cli.cmd.refund": (
        "refund open stakes of an older round (the owner's call); --auto: return them as a round does when it ends"
    ),
    "cli.arg.refund.reason": "required, except with --auto",
    "cli.arg.refund.auto": "all only: auto_refund every open stake of the round (not an owner action, no reflection)",
    "cli.cmd.forfeit": "close open stakes of an older round the owner does NOT return",
    "cli.cmd.brainstorm": "the team's own brainstorms: list, or cancel one that never ran",
    "cli.cmd.brainstorm.list": "the approved ones (--all: done, failed, cancelled too)",
    "cli.cmd.brainstorm.cancel": "it never ran: every fee comes back (brainstorm_refund)",
    "cli.cmd.orders": "the queue of measurement and test-run orders",
    "cli.arg.orders.all": "settled ones too",
    "cli.cmd.order": "an order: done (the orchestrator ran it) or settle (the owner decides)",
    "cli.cmd.order.done": "record the results (copied into orders.results_dir/<id>/)",
    "cli.cmd.order.settle": "moved = the price back + 1; burn = nothing; refund = the price back",
    "cli.cmd.stack": "the agents' lines, the post-stack and the queue (stack.json); no action: print it",
    "cli.arg.stack.md": "the markdown table (the default)",
    "cli.cmd.stack.add": "into the queue",
    "cli.arg.stack.add.at": "the queue position, from 1",
    "cli.arg.stack.add.autostart": (
        "a freed line takes it by itself (trains next); default no: the owner's word, stack start"
    ),
    "cli.arg.stack.add.stage": "its first stage: bogie, sketch or project (default: sketch with --brief, else bogie)",
    "cli.cmd.stack.start": (
        "queue → line (whatever its autostart says; a parked object comes back); post-stack → a line, or the head of "
        "the queue (back for work); refused for the object of a merged or dropped car"
    ),
    "cli.arg.stack.start.reason": "why it comes back (from the post-stack: the owner's word)",
    "cli.cmd.stack.post": (
        "line → the post-stack: its PR is ready (CI green) and waits only for the owner's merge; the line is free "
        "(stack.post_max, 4); refused for the object of a merged or dropped car"
    ),
    "cli.arg.stack.post.ci": "the PR's CI as last seen (default: the one recorded, else green)",
    "cli.cmd.stack.set": "change an object's fields",
    "cli.arg.stack.set.ci": "the PR's CI as last seen: green, red, pending or words (stamped now)",
    "cli.arg.stack.set.note": "append a dated line to the object's notes (the web shows them)",
    "cli.cmd.stack.move": "reorder the queue",
    "cli.cmd.stack.take": (
        "an object that is no car becomes a new car of the track, and stays in its place as the car's object (its "
        "stage, brief, PR, size; from: st-NNNN)"
    ),
    "cli.arg.stack.take.to": "tr-NNNN",
    "cli.cmd.stack.done": "merged, closed or dropped: it leaves the stack (a track's car's object: --car is required)",
    "cli.arg.stack.done.car": (
        "what it becomes; required for a track's car's object (never guessed): merged, dropped, or back (a car with "
        "no PR returns to its track as it was, its stack link cleared)"
    ),
    "cli.cmd.stack.park": (
        "a PR that waits frees its line: a car's object goes back to its track (status pr, PR kept); any other "
        "object → the head of the queue"
    ),
    "cli.cmd.stack.unlock": "lift a lock: --met (the condition landed) or --owner",
    "cli.cmd.ballots": "the owner's ballot queue (ballots.json); no action: print it",
    "cli.arg.ballots.all": "answered and dropped too",
    "cli.cmd.ballots.add": "a round that already exists",
    "cli.cmd.ballots.done": "the owner answered it",
    "cli.cmd.ballots.drop": "dropped without an answer",
    "cli.cmd.tstack": "the team stack (team-stack.json): every interaction with the team; no action: print it",
    "cli.cmd.tstack.add": "into the team queue",
    "cli.arg.tstack.add.input": "the topic, questions or notes file",
    "cli.arg.tstack.add.who": "all (default) or one character: a solo round",
    "cli.cmd.tstack.start": "queue → team line (prints the command that runs it)",
    "cli.cmd.tstack.set": "change an item's fields",
    "cli.arg.tstack.set.cost": "deprecated: the round's ≈$, read as --spent-mtok at usage.usd_per_mtok",
    "cli.cmd.tstack.move": "reorder the team queue",
    "cli.cmd.tstack.done": "it leaves the team stack",
    "cli.cmd.tstack.take": (
        "an item of the team queue becomes a new car of the track (a bogie, from: tm-NNNN) and leaves the team "
        "stack; one on a team line is refused (its round runs)"
    ),
    "cli.cmd.tracks": "the tracks (tracks.json): the themes and their cars; no action: print them",
    "cli.arg.tracks.all": "the done tracks (every car closed) and the closed tracks too",
    "cli.cmd.tracks.add": "a new track (a theme)",
    "cli.arg.tracks.add.est-pct": "the track's own estimate in %%UW (a number or a range like 8-11)",
    "cli.arg.tracks.add.est-mtok": "… or in MTok (a number or a range like 100-130)",
    "cli.arg.tracks.add.at": "its place in the list, from 1",
    "cli.cmd.tracks.set": "change a track",
    "cli.arg.tracks.set.est-pct": "%%UW, a number or a range; 'none' clears it",
    "cli.arg.tracks.set.est-mtok": "MTok, a number or a range; 'none' clears it",
    "cli.arg.tracks.set.at": "move it in the list",
    "cli.cmd.tracks.close": (
        "close a track with no open car: out of the lists (--all shows it), it takes no new car; --archive moves its "
        "cars into the archive track first"
    ),
    "cli.arg.tracks.close.why": "the reason, kept on the track and in the history",
    "cli.arg.tracks.close.archive": (
        "first move its cars into the archive track (tracks.archive), each with its history, the old ref finding it: "
        "all or none"
    ),
    "cli.cmd.tracks.reopen": "open a closed track again: back in the lists, it takes new cars",
    "cli.arg.tracks.reopen.why": "the reason, kept in the history",
    "cli.cmd.tracks.import": "one-off: the tracks from a JSON the orchestrator writes",
    "cli.arg.tracks.import.dry-run": "print the tables, write nothing",
    "cli.cmd.tracks.car": "a track's cars: add, set, move, stack, carry, uncarry, check",
    "cli.cmd.tracks.car.add": "a new car at the end (or --at N)",
    "cli.arg.tracks.car.add.n": "its name on the track (default: the next number)",
    "cli.arg.tracks.car.add.after": "a car of this track (2, B2a), tr-NNNN:car, tr-NNNN, st-/tm-, #PR",
    "cli.arg.tracks.car.add.spent-mtok": "its actual, in MTok",
    "cli.arg.tracks.car.add.status": "its first status (default waiting)",
    "cli.arg.tracks.car.add.stage": "its first stage: bogie, sketch or project (default: by its status and brief)",
    "cli.arg.tracks.car.add.note": "its first note, a dated line (where it was found, the version, by whom)",
    "cli.cmd.tracks.car.set": "change a car (tr-NNNN:N)",
    "cli.arg.tracks.car.set.note": "append a dated line to the car's notes",
    "cli.arg.tracks.car.set.note-replace": "replace every note line by this one ('' clears them)",
    "cli.arg.tracks.car.set.status": (
        "by hand, for a car with no object in the stack; refused while its object is there (the stack's commands "
        "move both: stack done --car, stack start, stack park)"
    ),
    "cli.arg.tracks.car.set.st": (
        "link the car to its stack object: only when its own left the stack, never to another car's"
    ),
    "cli.cmd.tracks.car.move": (
        "its place on the track (--at K); or to another track (--to tr-NNNN) or name (--n NEW), with all its "
        "history, the old ref finding it"
    ),
    "cli.arg.tracks.car.move.at": "its place in the track's list (with --to: in the new track's)",
    "cli.arg.tracks.car.move.to": (
        "the track it goes to, tr-NNNN; refused for a car that rolls out or whose PR is in the merge queue, and for "
        "an arrived car but into the archive track (tracks.archive)"
    ),
    "cli.arg.tracks.car.move.n": (
        "its new name (default with --to: its name, when free there; into the archive: its old track's number and "
        "its name, 0007-5)"
    ),
    "cli.arg.tracks.car.move.why": "the reason, kept on the car, its old place and the history",
    "cli.arg.tracks.car.carry.ref": "the locomotive, tr-NNNN:N",
    "cli.arg.tracks.car.carry.cars": "the cars it pulls, tr-NNNN:N, in order",
    "cli.arg.tracks.car.carry.at": "their place in its coupling, 1 = first (default: the end)",
    "cli.arg.tracks.car.carry.dry-run": "the answer only («pulls» or «won't pull: why»), nothing written",
    "cli.arg.tracks.car.carry.by": "who couples them (the history keeps it)",
    "cli.arg.tracks.car.uncarry.car": "the car it pulls",
    "cli.arg.tracks.car.uncarry.by": "who uncouples it (the history keeps it)",
    "cli.arg.tracks.car.check.ref": "tr-NNNN:N, or a stack object st-NNNN (its car's, else its own)",
    "cli.arg.tracks.car.check.line": "the mark's words (how it is done; what is broken and what instead)",
    "cli.arg.tracks.car.check.why": "why the mark by hand (required with N MARK): its history row keeps it",
    "cli.arg.tracks.car.check.agent": "the checker's run (ag-NNNN, role check) that files the marks of --file",
    "cli.arg.tracks.car.check.file": "the checker's file: its section «Principles check», read as a PR body's",
    "cli.arg.tracks.car.check.from-pr": "read the PR's section into the marks",
    "cli.arg.tracks.car.check.pr": "with --from-pr: this PR instead of the car's",
    "cli.cmd.track": "one track: its cars",
    "cli.arg.trains.all": "the arrived and scrapped ones too",
    "cli.arg.trains.add.name": "its name: a slug, e.g. search-v1",
    "cli.arg.trains.add.car": "a car tr-NNNN:N, in order (repeatable)",
    "cli.arg.trains.add.after": "a track tr-NNNN, a car tr-NNNN:N, a train's name, st-/tm-NNNN or #PR (repeatable)",
    "cli.arg.trains.add.not-before": "e.g. 2031-04-08T15:00 (local time)",
    "cli.arg.trains.add.when": "the start condition in words (shown, not checked)",
    "cli.arg.trains.add.lines": "max N (default trains.default_slots) or all-free",
    "cli.arg.trains.add.est-pct": "the train's own estimate in %%UW (a number or a range like 8-11)",
    "cli.cmd.trains.set": "change a train",
    "cli.arg.trains.set.name": "rename it (the start rules naming it follow)",
    "cli.arg.trains.set.no-after": "clear the after list (before any --after)",
    "cli.arg.trains.set.not-before": "'none' clears it",
    "cli.arg.trains.set.at": "move it in the queue",
    "cli.cmd.trains.state": (
        "move it: design|impl|merge — forward through its gate, back (merge → impl → design) with no gate; it "
        "arrives by `trains done`, is scrapped by `trains drop`"
    ),
    "cli.arg.trains.state.to": "design, impl or merge",
    "cli.arg.trains.state.word": (
        "merge: the owner's words (verbatim): every open car's PR goes into the merge queue, all or nothing (every "
        "car checked as `merge add` checks it first)"
    ),
    "cli.cmd.trains.done": "every car is merged or dropped: it arrived",
    "cli.cmd.trains.drop": "scrap it: its open cars stay on their tracks",
    "cli.arg.trains.next.json": "the data as JSON (`trains --json next` too; README «Tracks and trains»)",
    "cli.cmd.trains.car": "a train's cars: add, move, drop (the car stays on its track)",
    "cli.cmd.trains.car.add": "a car tr-NNNN:N at the end (or --at N)",
    "cli.cmd.trains.car.move": "its place in the train",
    "cli.cmd.trains.car.drop": "out of the train",
    "cli.cmd.train": "one train: its cars in order",
    "cli.cmd.migrate": (
        "bring the depot's data to today's form, once (schema 1 → 6: tracks and trains, the marks by the principles, "
        "the priorities, the cars merged by hand before the merge queue's last ride → arrived, the queues of wishes, "
        "to-think and todo → tracks of those names; any command runs these first); then, only here: the spend of the "
        "runs' transcripts the bookings of before left out, booked once on the cars (marked «read on from the "
        "transcript»)"
    ),
    "cli.arg.migrate.dry-run": "say what it would do, write nothing",
    "cli.cmd.priority": (
        "the priority 1-10 (10 — the most important, default 5) of a train or a car in any form: print it, or set it "
        "(the same as --priority N on its set). A free line takes the trains by it, then the cars (trains next)"
    ),
    "cli.arg.priority.id": (
        "a train's name, tr-NNNN:N, st-/tm-NNNN (a car and its live stack object are one car: both get it)"
    ),
    "cli.arg.priority.n": "1-10 (P7 too; high|normal|later = 8 / 5 / 2); left out: print it",
    "cli.cmd.car.stage": "move its stage, on the route; the moves a command makes are refused, each with its command",
    "cli.arg.car.stage.id": "st-NNNN or tr-NNNN:N",
    "cli.arg.car.stage.stage": (
        "bogie sketch project build docs check acceptance queued rolling arrived scrapped (or the Russian name); "
        "build ⇄ docs and the way into check are car stage's own, on a line; on the way into check the depot scans "
        "the PR's head (gates.principles_by: check)"
    ),
    "cli.arg.car.stage.why": "the reason; required for a step back and for scrapped",
    "cli.arg.car.stage.force": "a correction past the route and the commands' moves (with --why; recorded as forced)",
    "cli.cmd.car.show": "its stage, where it may go, the next gate, its history",
    "cli.arg.car.show.json": "a stable format (README «JSON formats»)",
    "cli.cmd.car.ask": "an open question: the DoR waits for its answer",
    "cli.arg.car.ask.text": "the question, in words",
    "cli.arg.car.ask.by": "who asks (default: car ask)",
    "cli.cmd.car.answer": "close an open question with its answer",
    "cli.arg.car.answer.n": "the question's number",
    "cli.arg.car.needs-project.off": "not required any more",
    "cli.cmd.board": (
        "the board: every live car in the column of its stage (Kanban), the columns' limits and the next gates; "
        "--view stack: the stack's table"
    ),
    "cli.arg.board.md": "the markdown (the default)",
    "cli.arg.board.all": "the arrived and scrapped cars too",
    "cli.arg.board.limit": "the cars shown per column in --md (0: all)",
    "cli.cmd.repair.add": (
        "a claim: a new repair car (kind repair) at the head of the stack's queue, autostart, out of turn; the "
        "culprit's claims += 1"
    ),
    "cli.arg.repair.add.of": (
        "the culprit: st-NNNN, tr-NNNN:N or #PR; or the bug's id in BUGS.md when the culprit is not known yet"
    ),
    "cli.arg.repair.add.bug": "the bug's id in BUGS.md, with a culprit in --of",
    "cli.arg.repair.add.brief": "the repair's brief (without one the DoR waits for it)",
    "cli.arg.repair.add.size": "S, M or L",
    "cli.arg.repair.add.why": "what the defect is (the claim's reason); with --force, why past the checks",
    "cli.arg.repair.add.force": (
        "past the checks (the culprit not on production, a bug not in BUGS.md): only with --why, recorded as forced"
    ),
    "cli.cmd.repair.link": (
        "the culprit of a repair, found later; or a defect repaired inside another car (--why: what it was): the "
        "culprit's claims += 1"
    ),
    "cli.arg.repair.link.repair": "the repair: st-NNNN, tr-NNNN:N or #PR",
    "cli.arg.repair.link.of": "the culprit: st-NNNN, tr-NNNN:N or #PR",
    "cli.arg.repair.link.why": "what the defect was (required when the repair is no repair car)",
    "cli.arg.repair.link.by": "who (default: repair link)",
    "cli.arg.repair.link.force": (
        "past the checks (the culprit not on production, a repair moved to another culprit): only with --why, recorded"
    ),
    "cli.arg.claims.since": "from this day, YYYY-MM-DD (included)",
    "cli.arg.claims.until": "to this day, YYYY-MM-DD (included)",
    "cli.cmd.agents": (
        "the agents' runs (agents.json): the gates before the orchestrator starts one, its transcript, what it does "
        "now; no action: the live ones"
    ),
    "cli.arg.agents.all": "the finished and stopped ones too",
    "cli.arg.agents.start.ref": "the car, tr-NNNN:N (or its stack object st-NNNN)",
    "cli.arg.agents.start.usage": (
        "the usage window now, as the orchestrator read it: 0.62, 62 or 62%% (stop at usage.stop_at, 0.99); "
        "without it, agents.usage_cmd reads it"
    ),
    "cli.cmd.agents.attach": (
        "link it to its transcript: found by the run id under agents.projects (the executor's log dir, agents.projects)"
    ),
    "cli.arg.agents.attach.agent_id": "the executor's id of the run",
    "cli.arg.agents.attach.transcript": "the .jsonl itself, when the search cannot find it",
    "cli.cmd.agents.show": "one agent: its fields and its last actions",
    "cli.cmd.agents.stop": "record its stop (the orchestrator stops the process): its spend so far on the car",
    "cli.arg.agents.carry.at": "its place in the queue, 1 = next (default: last)",
    "cli.arg.agents.uncarry.ref": "the car in its queue, tr-NNNN:N",
    "cli.arg.agents.hand.force": (
        "past the gates (the window, the context ceiling of --to, the old run still working; a car of the queue: its "
        "role and DoR, a second agent, one branch) (soft): recorded as forced"
    ),
    "cli.cmd.web": (
        "depot2's web view, eight tabs: tracks, trains, board, merge queue, lines (the agents), decisions and "
        "principles, queues, rules; the line of stations and the alerts on top, search, id chips, a car's panel and "
        "brief; 127.0.0.1 only, no authorization, read only (Ctrl+C stops it)"
    ),
    "cli.arg.web.port": "the port (default 8765; 0: any free one)",
    "cli.arg.web.verbose": "log every request to stderr",
    "cli.cmd.principles": (
        "the design principles (principles.json): PRINCIPLES.md is rendered from them, the three checks; no action: "
        "print them"
    ),
    "cli.arg.principles.all": "the replaced and dropped ones too",
    "cli.arg.principles.limit": "the first N rows",
    "cli.arg.principles.add_set.title": "the bold part",
    "cli.arg.principles.add_set.text": "the body, one line, verbatim",
    "cli.arg.principles.add_set.words": (
        'the owner\'s words, verbatim; "YYYY-MM-DD: …" for a date (default --date, else today); repeatable'
    ),
    "cli.arg.principles.add_set.sub": "a sub at the end (leading spaces nest it); repeatable",
    "cli.arg.principles.add_set.date": "YYYY-MM-DD (default today)",
    "cli.arg.principles.add_set.order": "its place in the section (default: the end)",
    "cli.arg.principles.add_set.check": "part of the third check (`principles checks`)",
    "cli.arg.principles.add_set.link": "dec-…, tr-…:…",
    "cli.arg.principles.add_set.sub-set": "sub N (from 1) becomes TEXT",
    "cli.arg.principles.add_set.sub-drop": "sub N (from 1) goes",
    "cli.arg.principles.add_set.gap": "blank lines after it in the file",
    "cli.arg.principles.add_set.overwrite": "the file was edited by hand: render over it",
    "cli.cmd.principles.show": "every field of one principle, and its lines in the file",
    "cli.cmd.principles.replace": "replaced by another one (out of the file, in --all)",
    "cli.arg.principles.replace.by": "the principle that replaces it",
    "cli.cmd.principles.drop": "no longer a principle (out of the file, in --all)",
    "cli.cmd.principles.head": (
        "the file's head (before the first section); --text replaces its text under the title, the history keeps the "
        "old one, the file is rendered again"
    ),
    "cli.arg.principles.head.text": (
        "the new text, verbatim (several lines allowed; a first line «# …» replaces the title too); without it: "
        "print the head"
    ),
    "cli.cmd.principles.import": "one-off: today's PRINCIPLES.md, without loss (then it is rendered, read-only)",
    "cli.arg.principles.import.dry-run": "check the round trip and print what it would make",
    "cli.cmd.principles.render": "write PRINCIPLES.md from the depot (read-only between renders)",
    "cli.arg.principles.render.out": "another file (- prints it); default: the imported one",
    "cli.cmd.merge": "the merge queue: the owner's word, one PR at a time (merge-queue.json); no action: print it",
    "cli.arg.merge.all": "merged and dropped too",
    "cli.cmd.merge.add": "a PR into the queue, on the owner's word (verbatim; refused without it)",
    "cli.arg.merge.add.at": (
        "its place among the open entries, from 1 (default: the end); never ahead of one that rides"
    ),
    "cli.cmd.merge.move": "a waiting or stopped entry to another place (a fix rides first)",
    "cli.arg.merge.move.ref": "mq-NNNN or a PR",
    "cli.cmd.merge.run": (
        "the one runner: the PRs one at a time, in order (exit 0 empty, 1 stopped, 3 left waiting for GitHub)"
    ),
    "cli.arg.merge.run.dry-run": "the plan: no push, no merge, nothing written",
    "cli.arg.merge.run.once": "ride one PR, then exit",
    "cli.arg.merge.run.ensure": (
        "a runner rides (its lock held): say so; the queue holds PRs and none rides: start one detached (log "
        ".merge/run.log)"
    ),
    "cli.cmd.merge.resume": (
        "the stopped PR waits again (after the fix): from the start, or from the deploy when it was merged"
    ),
    "cli.arg.merge.resume.ref": "mq-NNNN or a PR (default: the stopped one)",
    "cli.cmd.merge.drop": "out of the queue (a stopped one: the queue goes on)",
    "cli.cmd.merge.prune-worktrees": (
        "the worktrees of merged branches under merge.worktrees removed by the rules of the one after a merge "
        "(clean, HEAD in origin/main): what went, what stayed and why, the space freed"
    ),
    "cli.arg.merge.prune-worktrees.dry-run": "say what would go: nothing removed, nothing written",
    "cli.cmd.merge.report": (
        "short, for the owner: the last merges, their deploy, smoke, the Actions minutes and storage, the queue"
    ),
    "cli.arg.merge.report.last": "this many merges (default 1)",
    "cli.cmd.merge.resolve": "prepared conflict resolutions, keyed by the two sides' blobs",
    "cli.cmd.merge.resolve.add": "the resolved file for one conflict (ours = the branch's blob, theirs = main's)",
    "cli.arg.merge.resolve.add.file": "the conflicting path in the repo",
    "cli.arg.merge.resolve.add.ours": "git rev-parse :2:<file> (the branch's side)",
    "cli.arg.merge.resolve.add.theirs": "git rev-parse :3:<file> (main's side)",
    "cli.arg.merge.resolve.add.from": "the resolved file, worked out and tested beforehand",
    "cli.arg.merge.resolve.add.replace": "change one that is there",
    "cli.cmd.merge.resolve.list": "the prepared resolutions, with their keys",
    "cli.cmd.merge.resolve.drop": "take one out (the history keeps it)",
    "cli.arg.merge.resolve.drop.key": "<ours>-<theirs> (or its first 12+ characters)",
    "cli.cmd.queues": (
        "the heads of every queue with counts (stack, merge queue, team stack, trains, tracks, agents, ballots, "
        "decisions, principles)"
    ),
    "cli.cmd.queues.migrate": (
        "one shot, idempotent: the stack's autostart = no written explicitly, every car's stage (the priorities and "
        "the queues of before: `{depot2} migrate`)"
    ),
    "cli.arg.queues.migrate.dry-run": "print what it would move, write nothing",
    "cli.cmd.artifacts": (
        "the cars' files: a folder per car under artifacts.dir, named by its branch — its car, stage, files, size, "
        "newest file; only reads (agents start makes the folder)"
    ),
    "cli.arg.artifacts.md": "the table (the default)",
    "cli.arg.artifacts.car": (
        "the files of one folder: its name, or a car (tr-NNNN:N, st-NNNN) — every folder of that car; the newest first"
    ),
    "cli.cmd.rules": (
        "the project's rules for its builders: the Markdown files of rules.files, each with its title, size and date "
        "(or why it is not shown); only reads"
    ),
    "cli.arg.rules.json": "a stable format with each file's text (README «JSON formats»)",
    "cli.cmd.gender": "set a character's grammatical gender (meta.json + spec.md)",
    "cli.cmd.decide": "record the owner's decision about a character (or all)",
    "cli.arg.decide.text": "the decision's words (an empty one is refused)",
    "cli.cmd.decisions": "the owner's decisions (decisions.jsonl), newest first; only reads (decide writes)",
    "cli.arg.decisions.md": "the list (the default)",
    "cli.arg.decisions.grep": (
        "only those with every word of TEXT, any case, in the id, the text, who, the round or the point"
    ),
    "cli.arg.decisions.limit": "the newest N (after --grep)",
    "cli.cmd.reflect": "rewrite the portraits the owner's actions touched",
    "cli.cmd.backup": "the state's backup: a git push every 10 commits, Drive by its flag (no option: --status)",
    "cli.arg.backup.status": "the push's and Drive's last success and error (no network)",
    "cli.arg.backup.push": "the private scans, then git push <remote> <the scanned sha>:<branch>, now",
    "cli.arg.backup.drive": "the encrypted Drive backup by hand (alone: --now)",
    "cli.arg.backup.now": "--drive: run it now, in the foreground",
    "cli.arg.backup.verify": "--drive: download the newest archive, unpack it, git fsck",
    "cli.arg.backup.dry-run": "--drive: read the keys, list the folder; write nothing",
    "cli.arg.backup.archive": "--drive --verify: this archive instead of the newest",
    "cli.cmd.config": "print the effective config (defaults + config.json + --set)",
    "cli.cmd.ledger": "balances, open stakes, pending awards",
    "cli.arg.ledger.all": 'every transaction too (with --json: "transactions")',
    "cli.cmd.show": "a character's portrait and stakes",
    "cli.cmd.init": "a new, empty depot at --state: its git, config.json, the team's specs and balances",
    "cli.arg.init.balance": "each character's opening tokens (default 5)",
    "cli.cmd.seed": "one-off: state, specs, ledger, first portraits",
    "cli.arg.seed.specs": "init the state and write the specs",
    "cli.arg.seed.ledger": "seed the ledger (once)",
    "cli.arg.seed.portraits": "write the first portraits (model calls)",
    "cli.arg.seed.ballot-dir": "the past ballots' dir the first portraits read (none: no past positions)",
    "cli.arg.seed.review-dir": "the past reviews' dir the first portraits read (none: no past positions)",
    "cli.cmd.ballots.point": "mark a point answered",
    "cli.cmd.ballots.at": "where the presentation stopped",
    "cli.arg.agents.usage": (
        "the usage window now, as the orchestrator read it: 0.62, 62 or 62%% (stop at usage.stop_at); without it, "
        "agents.usage_cmd reads it"
    ),
    "cli.cmd.principles.add": "a new principle: the next number (never reused)",
    "cli.cmd.principles.set": "change one: fields replaced (the history keeps them), --words and --sub appended",
    "cli.arg.principles.section": "one of {sections} (or its heading)",
    "cli.help.car_area_set": "its area (a locomotive pulls cars of one area; default: its track's id) ('' clears)",
    "cli.arg.priority_flag": "priority {min}-{max}, 10 — the most important (default {default})",
    # --- --force of each command, a whole line (cli.py _force_args) ---
    "cli.force.stack_start": (
        "past the gate into the build: the DoR, the lines (soft): only with --why, recorded as forced"
    ),
    "cli.force.stack_post": (
        "past the gate into the acceptance: the DoD, the post-stack's places (soft): only with --why, recorded as "
        "forced"
    ),
    "cli.force.car_stack": (
        "past the gate into the build (with --start): the DoR, the lines (soft): only with --why, recorded as forced"
    ),
    "cli.force.car_carry": (
        "past the coupling's gates (the fit, the pulled car's DoR, the capacity, the context ceiling) (soft): only "
        "with --why, recorded as forced"
    ),
    "cli.force.trains_state": (
        "past the gate of the way forward: impl — the start rules and every car's DoR; merge — every PR green "
        "(soft): only with --why, recorded as forced"
    ),
    "cli.force.trains_done": "past the gate: every car closed (soft): only with --why, recorded as forced",
    "cli.force.agents_start": (
        "past the gates (the role, the window, a second agent, the DoR and the lines) (soft): only with --why, "
        "recorded as forced"
    ),
    "cli.force.agents_next": (
        "past the gates (the window, the context ceiling; a car of the queue: its role and DoR, a second agent, one "
        "branch) (soft): only with --why, recorded as forced"
    ),
    "cli.force.agents_carry": "past the gates (a second agent, one branch) (soft): only with --why, recorded as forced",
    "cli.force.agents_resume": (
        "past the gates (the window, the context ceiling; a car of the queue in its hands: its role and DoR, a "
        "second agent, one branch) (soft): only with --why, recorded as forced"
    ),
    "cli.force.agents_role": (
        "past the gates (the role and the car's stage, the window, the context ceiling; a build of the locomotive: "
        "its DoR and the lines) (soft): only with --why, recorded as forced"
    ),
    "cli.force.merge_add": (
        "past the DoD's principles (its PR's «Principles check»: priority 1 are gates) (soft): only with --why, "
        "recorded as forced"
    ),
    # --- the arguments' common help lines (cli.py ARG_HELP: cli.argdef.<dest>; {id}: the command's id) ---
    "cli.id_its": "its id",
    "cli.id_car": "the car: tr-NNNN:N or st-NNNN",
    "cli.argdef.id": "{id}",
    "cli.argdef.ids": "one or more: {id}",
    "cli.argdef.ref": "the car, tr-NNNN:N (an old ref of a moved car finds it)",
    "cli.argdef.track": "the track, tr-NNNN",
    "cli.argdef.name": "the train's name (a slug, e.g. search-v1)",
    "cli.argdef.pr": "the PR's number",
    "cli.argdef.file": "the file it reads",
    "cli.argdef.text": "what it is, in words",
    "cli.argdef.character": "a character: builder, painter, counter, chronicler, keeper, or the Russian name",
    "cli.argdef.n": "how many tokens (a whole number, 1 or more)",
    "cli.argdef.outcome": "moved: the price back + 1; burn: nothing back; refund: the price back",
    "cli.argdef.gender": "f (feminine) or m (masculine)",
    "cli.argdef.round": "the round's id (its folder under rounds/)",
    "cli.argdef.point": "the point's id in that round: B1, Q2, N3 …",
    "cli.argdef.json": "the data as JSON (README «JSON formats»)",
    "cli.argdef.all": "the closed ones too",
    "cli.argdef.reason": "why, in words (kept in the history)",
    "cli.argdef.why": "why, in words (kept in the history)",
    "cli.argdef.note": "a note, kept in its notes",
    "cli.argdef.title": "its title",
    "cli.argdef.brief": "its brief: the file's path",
    "cli.argdef.branch": "its git branch",
    "cli.argdef.status": "its status, in words",
    "cli.argdef.at": "its place in the list, from 1",
    "cli.argdef.depends": "an object it waits for, st-/tm-NNNN (repeatable)",
    "cli.argdef.autostart": (
        "yes or no: a freed line takes it by itself (trains next); no — the owner's word, stack start"
    ),
    "cli.argdef.after": (
        "what it waits for (repeatable): a car of its track (3, B2a), tr-NNNN:N, a track tr-NNNN, a train's name, "
        "st-/tm-NNNN, #PR"
    ),
    "cli.argdef.no_after": "it waits for nothing (clears --after)",
    "cli.argdef.start": "onto a free line now: the gate into the build (the DoR, the lines, its train)",
    "cli.argdef.when": "the start's condition in words (shown, never checked)",
    "cli.argdef.slots": '"max N" or all-free: the lines its cars may take at once',
    "cli.argdef.met": "the condition landed (the reason carries the evidence)",
    "cli.argdef.owner": "the owner lifts it (written as his decision about the locker)",
    "cli.argdef.kind": "its kind",
    "cli.argdef.input": "the input file the round reads",
    "cli.argdef.who": "all, or one character",
    "cli.argdef.answer": "the answer, in words",
    "cli.argdef.by": "who (kept in the history)",
    "cli.argdef.link": "a link: dec-…, tr-…:…, #PR or a URL (repeatable)",
    "cli.argdef.date": "YYYY-MM-DD (default today)",
    "cli.argdef.words": "the owner's words, verbatim",
    "cli.argdef.result": "a result file (repeatable; copied into orders.results_dir/<id>/)",
    "cli.argdef.only": "one character only",
    "cli.argdef.spec": "its spec too",
    "cli.argdef.dry_run": "say what it would do, write nothing",
    "cli.argdef.ballot_dir": "where the ballot files are",
    "cli.argdef.review_dir": "where the review files are",
    "cli.argdef.to": "tr-NNNN (a new car), tr-NNNN:N (a car that is), st-/tm-NNNN (an object, linked only)",
    # --- the command line's messages (cli.py) ---
    "cli.description": (
        "depot2 — the command line: the tracks and their cars by stage (the board and its gates), the trains, the "
        "stack and the executors' runs, the merge queue, the queues, the principles, and the team rounds. See "
        "README.md (its «Commands»: every command), or any command's --help."
    ),
    "cli.error": "error: {error}",
    "cli.fatal": "FATAL: {error}",
    "cli.no_state": "no state at {root} (run: {depot2} init)",
    "cli.exists_new_folder": "{path} exists: name a new folder",
    "cli.db_uninitialized": "Initialize a SQLite depot with: {depot2} init",
    "cli.search_rebuild_alone": "--rebuild cannot be combined with a query or --vector",
    "cli.search_text": "{ref} [{type}] {title} · {text} v{version}",
    "cli.search_text_also": "the same text at: {texts}",
    "cli.texts_refused": "{path}: not taken: {why}",
    "cli.texts_put_new": "{text}: version {version}",
    "cli.texts_put_same": "{text}: unchanged (version {version})",
    "cli.texts_sync_dry": "DRY RUN: nothing written",
    "cli.texts_sync_changed": "{text}: a new version (its source changed)",
    "cli.texts_sync_back": "{text}: its source is back",
    "cli.texts_sync_gone": "{text}: its source is gone (the text stays)",
    "cli.texts_sync_done": (
        "{checked} sources met: {changed} new versions, {back} back, {gone} gone, {same} unchanged, "
        "{kept} files that are no text, {refused} not taken"
    ),
    "cli.texts_none": (
        "no text {text} (a project's path, depot:<place> for the depot's own, a car's or an object's ref, or an "
        "owner of texts)"
    ),
    "cli.texts_many": "{text} names several texts: {keys}",
    "cli.texts_no_version": "the text {text} has no version {version}",
    "cli.texts_log_line": "v{version}  {at}  {by}  {bytes} B  sha256 {sha}  {why}",
    "cli.texts_empty": "no texts in the database yet",
    "cli.texts_changed": " · its source changed",
    "cli.texts_gone": " · its source is gone",
    "cli.texts_unreadable": " · its source cannot be read",
    "cli.texts_line": "{text}  [{kind}] {owner}  v{version}  {bytes} B  {at}{mark}",
    "cli.cmd.texts": "the depot's texts in its database: list, show, versions, import, sync",
    "cli.cmd.texts.list": "the texts: key, kind, owner, version, size, when; a source changed or gone is marked",
    "cli.cmd.texts.show": "a text's body, its bytes as kept (an earlier version with --version)",
    "cli.cmd.texts.log": "a text's versions: when, by what, size, sha256, why",
    "cli.cmd.texts.put": (
        "the project's files into texts (a new version when the bytes differ); a file that is not a text is refused"
    ),
    "cli.cmd.texts.sync": "every text's source read again: a new version when it changed, marked gone when it is missing",
    "cli.arg.texts.kind": "only the texts of this kind",
    "cli.arg.texts.owner": "only the texts of this owner (a car, a round…)",
    "cli.arg.texts.json": "as JSON (a stable format)",
    "cli.arg.texts.key": "a project's path, depot:<place> for the depot's own text, or an owner that has one text",
    "cli.arg.texts.version": "this version, not the current one",
    "cli.arg.texts.paths": "the files to take (each text's key: its path from /; depot:<place>: the depot's own)",
    "cli.arg.texts.put_kind": "the texts' kind (default: doc; a stronger kind the database holds stays)",
    "cli.arg.texts.put_owner": "the texts' owner: the reference of what they belong to",
    "cli.arg.texts.why": "why this version (kept with it)",
    "cli.arg.texts.dry_run": "say what would change, write nothing",
    "cli.search_embeddings_rebuild": "--embeddings requires --rebuild",
    "cli.search_query": "Provide a search query or --rebuild",
    "cli.round_resume_given": "round --resume {round} goes on with the round's own kind, input and cast: no {given}",
    "cli.round_kind": "round needs --kind (or --resume ROUND_ID: an aborted round, or one whose process died, goes on)",
    "cli.round_solo_other": "{item} is for {who} alone, not {only}",
    "cli.round_solo": "solo round: {who} (from {item})",
    "cli.fine": "{id} {who} -{taken} → {balance}",
    "cli.fine_short": "{id} {who} -{taken} (fine {n}; the balance had only {taken}) → {balance}",
    "cli.refund_reason": "refund needs --reason (only --auto writes its own)",
    "cli.refund_auto_all": (
        "--auto returns every open stake of the round: use `refund all --round R --auto`, without --point"
    ),
    "cli.refund_nothing": "nothing open in {round}",
    "cli.refund_nothing_back": "nothing open in {round}: its {n} stakes came back already ({first} … {last})",
    "cli.refund_auto_done": (
        "{n} stakes, {tokens} tokens back in {round} (auto_refund: not an owner action, no reflection). Rebuild its "
        "report: {depot2} report --round {round}"
    ),
    "cli.not_run": "not run",
    "cli.brainstorm_line": "{id} {status} {who} ({round}, {ran}): {topic}",
    "cli.brainstorm_run": "    run: {depot2} round --kind brainstorm --brainstorm {id}   (topic {topic})",
    "cli.brainstorms_none": "no approved brainstorms",
    "cli.brainstorms_none_all": "no brainstorms",
    "cli.brainstorm_not_cancellable": "{id} is {status}: only an approved brainstorm that never ran is cancelled",
    "cli.brainstorm_cancelled": "{id} cancelled; the fee came back ({refunds})",
    "cli.order_line": "    seeds {seeds}; {hardware}; threshold: {threshold}; forecast: {forecast}; why: {why}",
    "cli.order_result": "    result: {result}",
    "cli.order_settled": "    settled: {outcome} ({tx}): {reason}",
    "cli.orders_none": "no open orders",
    "cli.orders_none_all": "no orders",
    "cli.order_not_queued": "{id} is {status}: only a queued order is marked done",
    "cli.order_no_result": "no such result file: {files}",
    "cli.order_result_exists": "{path} exists already; results are never overwritten",
    "cli.order_done": "{id} done: {files}",
    "extras.text_shown": "{text}, in the database: `{cmd}`",
    "cli.order_not_done": "{id} is {status}: only a done order is settled",
    "cli.order_settle_line": "{id} settled {outcome}: {who} {amount} → {balance}",
    "cli.spent_or_transcript": "give --spent-mtok or --transcript, not both",
    "cli.transcript_mtok": "{path}: {mtok} MTok from the transcript",
    "cli.transcript_none": "no transcript {path}",
    "cli.transcript_no_usage": "{path}: no turn with its usage in the transcript",
    "cli.closed_car_object": (
        "{oid} is the object of {car}, which is {status}: no stack {act} — the object is left over, close it: {depot2} "
        "stack done {oid} --car {car_status} --reason «…»; new work is a new car ({depot2} tracks car add)"
    ),
    "cli.stack_added": "{id} added to the queue ({n}/{max}), autostart {autostart}, {priority}",
    "cli.stack_back_queue": (
        "{id} ← the post-stack, back for work: no free line ({used}/{slots}), the head of the queue"
    ),
    "cli.stack_to_line": "{id} → line ({used}/{slots})",
    "cli.stack_to_line_back": "{id} → line ({used}/{slots}), back from the post-stack for work",
    "cli.stack_post_blocked": (
        "{id} is the object of {car}, which waits for {gates}: its PR is blocked, not ready to merge; stack park "
        "{id} frees the line and keeps the PR on its track"
    ),
    "cli.stack_posted_line": (
        "{id} → the post-stack ({n}/{max}): PR #{pr} waits for the owner's merge; the line is free ({used}/{slots})"
    ),
    "cli.stack_posted_queue": (
        "{id} → the post-stack ({n}/{max}): PR #{pr} waits for the owner's merge; it left the queue"
    ),
    "cli.stack_moved": "{id} → queue position {at}",
    "cli.stack_back_not_car": "{id} is no track's car's object: --car back sends a car back to its track",
    "cli.stack_back_has_pr": (
        "{id} has PR #{pr}: a car with a PR goes back to its track with `stack park {id}` (the PR waits there), or "
        "waits for the merge with `stack post {id}`"
    ),
    "cli.stack_left": "{id} left the stack ({reason})",
    "cli.stack_park_no_pr": (
        "{id} is the object of {car} and has no PR: a car is parked with its PR (stack set {id} --pr N first); a car "
        "with no PR goes back to its track with stack done {id} --car back"
    ),
    "cli.stack_parked_free": "{id} parked: it left the stack, the line is free ({used}/{slots})",
    "cli.stack_parked_queue": (
        "{id} parked: line → the head of the queue, its branch, PR and status kept ({used}/{slots}); a freed line "
        "never takes it by itself: {depot2} stack start {id}"
    ),
    "cli.unlock_met": "{id}: {lock} lifted (the condition landed)",
    "cli.unlock_owner": "{id}: {lock} lifted (the owner)",
    "cli.decision_recorded": "{id} recorded for {who}",
    "cli.lock_price_back": "{id} {who} +{n} (the lock's price back)",
    "cli.no_finished_round": "no finished round {round}",
    "cli.gender_set": "{who}: gender {old} → {new} (meta.json and spec.md)",
    "cli.decide_words": "a decision needs its words: --text «…» (nothing recorded)",
    "cli.ballot_answered": "ballot {round}: {point} answered; {n} points left ({status})",
    "cli.ballot_no_point": "ballot {round}: no open point {point} (open: {left}): the ballot is as it was",
    "cli.ledger_balance": "balance",
    "cli.ledger_stakes": "open stakes",
    "cli.ledger_total": "total",
    "cli.ledger_pending": "pending (not in the balances):",
    "cli.show_head": "# {who} ({id})  balance {balance}  gender {gram}",
    "cli.show_portrait": "portrait v{v}, {n} versions in history (verified)",
    "cli.show_stakes": "open stakes",
    "cli.show_spec": "spec",
    "cli.seed_specs": "state initialised at {root}; specs written",
    "cli.seed_ledger": "ledger seeded: {got}",
    "cli.tstack_added": "{id} added to the team queue ({n}/{max}), {priority}",
    "cli.tstack_to_line": "{id} → team line ({used}/{slots})",
    "cli.tstack_run": "run: {cmd}   (then without --dry-run)",
    "cli.tstack_cost_both": "give --spent-mtok (or --transcript), not --cost too",
    "cli.tstack_cost_read": (
        "warning: --cost is deprecated (the spend is in MTok now): read as --spent-mtok {spent}, {share} ({cost} / "
        "usage.usd_per_mtok {rate})"
    ),
    "cli.tstack_moved": "{id} → team queue position {at}",
    "cli.tstack_left": "{id} left the team stack ({reason})",
    "cli.tracks_imported": "imported {tracks} tracks, {cars} cars from {file}",
    "cli.tracks_import_dry": "DRY RUN: would import {tracks} tracks, {cars} cars from {file}",
    "cli.check_no_pr": "{ref} has no PR: --pr N, or set it first (stack set … --pr N / tracks car set … --pr N)",
    "cli.car_move_how": "tracks car move: --at K (its place), or --to tr-NNNN / --n NEW (another track or name)",
    "cli.car_move_why": "--why goes with --to or --n",
    "cli.principles_counts": "words: {words}, subs: {subs}, check: {check}",
    "cli.principles_imported": (
        "imported {n} principles from {file}; the render equals it line for line, but the banner and the sections' "
        "headings"
    ),
    "cli.principles_read_only": (
        "{path} is rendered from the depot now and read-only (chmod a-w): change it with {depot2} principles"
    ),
    "cli.principles_drift_render": (
        "{path} was edited by hand ({drift}): carry the change over with {depot2} principles set|add, or write the "
        "depot's render over it: principles render --overwrite"
    ),
    "cli.principles_drift_set": (
        "{path} was edited by hand ({drift}): nothing changed. Carry the edit over with this command, then "
        "--overwrite (the render writes over the hand edit)"
    ),
    "cli.rendered_from_depot": "rendered from the depot",
    "cli.rendered_same": "already as the depot has it",
    "cli.rendered_again": "rendered again",
    "cli.rendered_unchanged": "unchanged",
    "cli.rendered_not": (
        "not rendered: it is the live depot's and this depot ({root}) another — a copy writes no live file; "
        "principles render --out PATH renders it elsewhere"
    ),
    "cli.principles_head_replaced": "the head of PRINCIPLES.md replaced (the history keeps the old one)",
    "cli.merge_ensure_alone": "merge run --ensure starts the whole runner: not with --dry-run or --once",
    "cli.resolutions_none": "no prepared resolutions",
    "cli.resolution_added": (
        "added a prepared resolution for {file}: ours {ours}, theirs {theirs} ({bytes} bytes, sha256 {sha})"
    ),
    "cli.resolution_replaced": (
        "replaced a prepared resolution for {file}: ours {ours}, theirs {theirs} ({bytes} bytes, sha256 {sha})"
    ),
    "cli.resolution_dropped": "dropped the prepared resolution for {file} ({name}): {reason}",
    "cli.refund_line": "{id} {who} +{n} ({round} {point}, ref {ref}) → {balance}",
    "cli.refund_auto_line": "{id} {who} +{n} auto ({round} {point}, ref {ref}) → {balance}",
    "cli.forfeit_line": "{id} {who}: stake {n} forfeited ({round} {point}, ref {ref}) → {balance}",
    "cli.ledger_pending_line": "  {id} {who} amount={amount}: {condition}",
    "cli.resolution_line": "{added}  {file}  ours {ours}  theirs {theirs}  {bytes} bytes  {sha}{note}",
    "cli.updated": "{id} updated",
    "cli.track_added": "{id} added (position {at})",
    "cli.car_added": "{ref} added, {priority}",
    "cli.car_moved": "{ref} → position {at}",
    "cli.principle_added": "{id} added (principle {n})",
    "cli.no_portrait": "(no portrait)",
    "cli.round_item": "{item}: round {round}, {spent}",
    "cli.unrecognized": "unrecognized arguments: {args}",
    "cli.unrecognized_quote": '{msg} — if «{value}» belongs to {opt}, the value goes in quotes: {opt} "{words}"',
    # --- the config's checks and warnings (config.py) ---
    "config.command": (
        "command is how the command is typed (depot2, or a project's own entry point such as python3 tools/run.py): "
        "one line, without braces, %, <, >, & or quotes"
    ),
    "config.models": "models is {{role: a model's name, or null: model}} for the roles {roles}",
    "config.usage_cmd": "agents.usage_cmd must be a command, a list of strings (it prints the window's share), or null",
    "config.worktree_needs": "agents.worktree needs merge.clone and merge.worktrees: the main clone and the worktrees' folder",
    "config.repo_unset": 'repo is not set: the project on GitHub, owner/name (config.json "repo", or --set repo=…)',
    "config.set_bad": "--set wants key=value, got {item}",
    "config.obsolete": "{where}: {name} is obsolete ({why}) and ignored; remove it",
    "config.gone.paid_passes": "the paid passes are gone",
    "config.gone.queue_scan": "the merge queue has no scan of its own",
    "config.gone.thoughts": "a character's answer has no thoughts to itself any more",
    "config.old_name_both": "{where}: {name} is the old name of {new}, which is set too; {name} ignored; remove it",
    "config.old_name": "{where}: {name} is the old name of {new}; used as {new}; rename it",
    "config.usage_rate": "usage.{name} must be a number > 0",
    "config.usd_both": "{where}: {old} is deprecated and {new} is set too; {old} ignored; remove it",
    "config.usd_null": "{where}: {old} is deprecated; read as {new} = null; rename it",
    "config.usd_number": "{where}: {old} must be a number",
    "config.usd_read": (
        "{where}: {old} is deprecated (the limits are in MTok now); read as {new} = {mtok}: {share} ({val} / "
        "usage.usd_per_mtok {rate}); rename it"
    ),
    "config.warning": "warning: {msg}",
    "config.project_missing": "DEPOT2_CONFIG={path}: no such file",
    "config.usage_object": "usage must be an object",
    "config.share_pct": "{name} {u} is a share of a window (0.9 = 90 %); read as {share}",
    "config.effort": "effort must be one of {efforts}, or null",
    "config.tools": "only read-only tools are allowed, got {bad}",
    "config.prompt_layout": "prompt_layout must be cache or brief",
    "config.quorum": "brainstorm.quorum must be one of {quorums}",
    "config.not_negative": "{name} must be >= 0",
    "config.slots": "{name}.slots and {name}.queue_max must be >= 0",
    "config.gates": "gates.{name}: unknown {bad} (known: {known})",
    "config.checks_since": "gates.checks_since must be a day, YYYY-MM-DD (got {got})",
    "config.mem222_since": "gates.mem222_since must be a day, YYYY-MM-DD (got {got})",
    "config.principles_since": "gates.principles_since must be a day, YYYY-MM-DD (got {got})",
    "config.principles_by": "gates.principles_by is author or check (got {got})",
    "config.mtok_per_pct": "usage.mtok_per_pct must be a number > 0 (MTok in 1% of the usage window)",
    "config.usd_per_mtok": "usage.usd_per_mtok must be a number > 0 (the CLI's ≈$ per MTok)",
    "config.mtok": "{name} must be a number of MTok > 0",
    "config.mtok_or_null": "{name} must be a number of MTok > 0 or null",
    "config.stop_at_utilization": "round.stop_at_utilization is a share of a window, 0 < x <= 1 (0.9 = 90 %)",
    "config.stop_at": "usage.stop_at is a share of the usage window, 0 < x <= 1 (0.99 = 99 %)",
    "config.silent_min": "agents.silent_min must be a number of minutes > 0",
    "config.tail": "agents.tail must be a whole number >= 1",
    "config.bg_max_min": "agents.bg_max_min must be a number of minutes > 0, or null: no bound",
    "config.ctx_max": "agents.ctx_max is the context ceiling in tokens, a whole number >= 1 (350000), or null: off",
    "config.size": "usage.sizes.{size} must be a number of %UW >= 0",
    "config.archive": "tracks.archive must be a track's id, tr-NNNN, or null (off)",
    "config.pr_repos": "pr_repos must be a list of repos on GitHub, owner/name (the project's is `repo`)",
    "config.artifacts_dir": "artifacts.dir must be a folder's path from / or ~, or null (off)",
    "config.rules_files": "rules.files must be a list of the rules' Markdown files, each a path from / or ~",
    "config.rules_roles": (
        "rules.roles is {{role: a list of the rules' Markdown files, each a path from / or ~, or null: rules.files}} "
        "for the roles {roles}"
    ),
    "config.texts_max_bytes": "texts.max_bytes must be a whole number of bytes, at least 1",
    "config.texts_extensions": 'texts.extensions must be a list of file extensions, each starting with a dot (".md")',
    "config.search_prefix_min": "search.prefix_min must be a whole number, 0 or more (0: every word as it is)",
    "config.backup_drive": "backup.drive must be true or false (the daily Drive run)",
    "config.at_least_one": "{name} must be >= 1",
    "config.standing_questions": "standing_questions: duplicate ids {ids}",
    "config.plugins": "plugins must be a list of module names or .py paths",
    "config.executor": "executor must be a module name (depot2.executors.cli_agent)",
    "config.project": 'project must be an object: {{"name": ..., "description": ...}}',
    "config.locomotive": "locomotive must be an object: {{model, effort, capacity, sizes, solo}}",
    "config.locomotive_name": "{name} is a name (a string) or null: none named",
    "config.locomotive_capacity": (
        'locomotive.capacity is {{model: cars, "*": cars}} (whole numbers >= 1), or null: no limit'
    ),
    "config.locomotive_sizes": (
        "locomotive.sizes is a list of the sizes a pulled car may have, of usage.sizes ({sizes})"
    ),
    "config.locomotive_solo": "locomotive.solo is a list of what rides alone: tracks tr-NNNN, cars tr-NNNN:N, trains",
    "config.merge_num": "{name} must be a number >= 0",
    "config.merge_num_or_null": "{name} must be a number >= 0 or null",
    "config.trial_prefix": "merge.trial_prefix must be a branch prefix ending in «/» (mq/)",
    "config.trial_run_lead": "merge.trial_run_lead must be true or false (the push of a head of its trial's tree waits until that run tests, or until it is over)",
    "config.trial_lead_step": (
        "merge.trial_lead_step must be a CI job's step name, or null (a job in progress is enough)"
    ),
    "config.gates_bool": "gates.{name} must be true or false (got {got})",
    "config.gates_scan": "gates.scan must be a command's path, null (not set: the gate holds) or false (no depot's scan)",
    "config.gates_scan_dirty": (
        "gates.scan_dirty must be one line of text (the scan's last line starts with it when it found something) "
        "or null"
    ),
    "config.gates_scan_timeout": "gates.scan_timeout_s must be a whole number of seconds, 1 or more",
    "config.gates_scan_args": "gates.scan_args must be a list of strings with {{dir}} (the PR head's tree the depot scans)",
    "config.strings": "{name} must be a list of strings",
    "config.merge_auto": "merge.auto must be an object (or null: no rule)",
    "config.merge_auto_rule": '{name} must be null or {{"{field}": a path, "cmd": [a command]}}',
    "config.merge_auto_union": "merge.auto.union must be a list of path patterns",
    "config.merge_cmd": "{name} must be a command: a list of strings, or null",
    "config.after_resolve": "merge.after_resolve must be a list of commands",
    "config.merge_str": "{name} must be a non-empty string",
    "config.merge_str_or_null": "{name} must be a non-empty string or null",
    "config.site_ok": "merge.site_ok must be a list of HTTP codes",
    "config.cd_fallback": (
        '{name} must be null or {{"var": a name, "main": [labels], "fallback": [labels]}}, with "jobs": [job names] '
        "or without (merge.deploy_job alone)"
    ),
    "config.ci_fallback": (
        '{name} must be null or {{"var": a name, "main": [labels], "fallback": [labels], "jobs": [job names]}}'
    ),
    "config.worktree": (
        'agents.worktree is null (off) or {{"links": [{{"dir": a folder of the main clone, "lockfile": the file '
        "it is installed from, or null}}]}}, each a path inside the repository"
    ),
    # === stages, tracks, trains ===
    # --- the railway car stages; a stage's English label is its code ---
    "stage.bogie": "bogie",
    "stage.sketch": "sketch",
    "stage.project": "project",
    "stage.build": "build",
    "stage.docs": "docs",
    "stage.check": "check",
    "stage.acceptance": "acceptance",
    "stage.queued": "queued",
    "stage.rolling": "rolling",
    "stage.arrived": "arrived",
    "stage.scrapped": "scrapped",
    # a stage's former name, still read when typed (the Russian name of queued changed when the stack's slots became
    # lines: railway labels.WAS)
    "in.stage_was.queued": r"queued",
    "stage_means.bogie": "a wish: the owner's words, no brief yet",
    "stage_means.sketch": "a brief: what, why, the frame, the size, open questions",
    "stage_means.project": "checked against the code, the trains and the principles",
    "stage_means.build": "an agent, a branch, a PR",
    "stage_means.docs": "the docs of the change: the README, the help, the module maps",
    "stage_means.check": (
        "a fresh agent marks the priority 1 principles by the PR's own changes (gates.principles_by)"
    ),
    "stage_means.acceptance": "the PR waits for the owner (the post-stack)",
    "stage_means.queued": "the merge queue",
    "stage_means.rolling": "merged, rolling out",
    "stage_means.arrived": "in production",
    "stage_means.scrapped": "given up, with a reason",
    "stages.move_note.build_queued": "the owner's «merge» straight from the build (a parked PR, a PR on a line)",
    "stages.move_note.build_arrived": "no PR: handed in, nothing to roll out",
    "stages.move_note.build_docs": "docs: an optional stage, it holds the build's line (car stage)",
    "stages.move_note.to_check": "check: a fresh agent marks the principles; it holds the build's line (car stage)",
    "stages.move_note.check_build": "back from the check to the build: the reason is the checker's line",
    "stages.move_note.docs_queued": "the owner's «merge» straight from the docs (a PR on a line)",
    "stages.move_note.queued_docs": "taken off the merge queue back into the docs, where it came from",
    "stages.move_note.acceptance_rolling": "merged past the merge queue",
    "stages.where.slot": "on a line",
    "stages.where.post": "in the post-stack",
    "stages.where.queue": "in the queue",
    "stages.no_stage_list": "no stage {text!r}; the stages: {stages}",
    "stages.no_stage": "no stage {stage!r}",
    "stages.nowhere": "nowhere (a final stage)",
    "stages.already": "at the stage «{stage}» already",
    "stages.off_route": "«{cur}» → «{to}» is off the route; from «{cur}»: {allowed}",
    "stages.needs_why_scrap": "«{cur}» → «{to}» — scrapping: give a reason, --why «…»",
    "stages.needs_why_back": "«{cur}» → «{to}» — a step back: give a reason, --why «…»",
    "stages.say_off_route": "stage: {ref} «{cur}» → «{to}» off the route ({by}); from «{cur}»: {allowed}",
    "stages.flag_return": "defect: back to the build",
    "stages.flag_off_route": "off the route",
    "stages.flag_gates": "gates: {gates}",
    "stages.in_merge_queue": "in the merge queue {id}",
    "stages.merged_rolling": "merged ({sha}), the merge queue {id} still rolls it out",
    "stages.hand_why": "rolled out with #{pr} ({id}): merged by hand before",
    "stages.arrive_hint": (
        "the merge queue's next roll-out sets «arrived»: it takes everything merged before it; "
        "by hand (the roll-out has passed) — {depot2} car stage {ref} arrived --why «rolled out with #N …»"
    ),
    "stages.no_object": "no object {ref} in the stack",
    "stages.left_no_record": "{ref} left the stack with no record of the object",
    "stages.bad_ref": "a car is st-NNNN or tr-NNNN:N; not {ref!r}",
    "stages.label_object": "{car} (object {obj})",
    "stages.owned_queued": "the merge queue sets «queued»: {depot2} merge add <PR> --word «the owner's words»",
    "stages.owned_back_to_brief": (
        "{oid} {where}: back to the brief — {depot2} stack done {oid} --car back (a car) or stack park {oid}"
    ),
    "stages.owned_obj_build": "build — {depot2} stack start {oid}",
    "stages.owned_obj_acceptance": "acceptance — {depot2} stack post {oid}",
    "stages.owned_obj_rolling": (
        "rolling — after the merge: {depot2} stack done {oid} --car merged --reason «…» (or the merge queue)"
    ),
    "stages.owned_obj_arrived": "arrived — {depot2} stack done {oid} --car merged --reason «…» (no PR) or the merge queue",
    "stages.owned_obj_scrapped": "scrapped — {depot2} stack done {oid} --car dropped --reason «…»",
    "stages.owned_car_build": "build — {depot2} tracks car stack {ref} --start",
    "stages.owned_car_acceptance": "acceptance — the post-stack: {depot2} tracks car stack {ref}, then stack post",
    "stages.owned_car_rolling": "rolling — {depot2} tracks car set {ref} --status merged",
    "stages.owned_car_scrapped": "scrapped — {depot2} tracks car set {ref} --status dropped --note «…»",
    "stages.owned_left": "{ref} left the stack: by hand only «rolling» → «arrived»",
    "stages.next_arrive_mq": "Next: the merge queue sets «arrived» when {id} #{pr} rolls out.",
    "stages.next_line": "Next: {hint}.",
    "stages.force_needs_why": "--force needs a reason: --why «…»",
    "stages.docs_needs_slot": "{ref}: «docs» holds the build's line, and {obj} is on no line; onto a line first: {cmd}",
    "stages.check_needs_slot": "{ref}: «check» holds the build's line, and {obj} is on no line; onto a line first: {cmd}",
    "stages.check_needs_pr": "{ref}: a check reads the PR's own changes, and the car has no PR: {cmd}",
    "stages.owned_by_command": "{ref}: «{cur}» → «{to}» is made by a command, not car stage: {cmd}",
    "stages.left_no_asks": "{ref} left the stack: questions and the project mark are a live car's only",
    "stages.empty_question": "the question is empty",
    "stages.empty_answer": "the answer is empty: --answer «…»",
    "stages.question_closed": "question {n} is closed already ({at}): {answer}",
    "stages.no_question": "{ref} has no question {n}; its questions: {qs}",
    "stages.none": "none",
    "stages.no_project_mark": "{ref}: no «project required» mark",
    "stages.project_why": "why the project is required: --why «data schema» (data, a server, privacy, a policy)",
    "stages.gate_next": "The next gate — {gate}: {text}.",
    "stages.gate_passed": "passed",
    "stages.gate_failed": "not passed: ",
    "stages.handed": "Handed in by the agent: {handed}.",
    "stages.project_required_passed": "The project is required ({need}): the stage passed.",
    "stages.project_required_missing": "The project is required ({need}): there was no «project» stage.",
    "stages.docs_needed": "Docs needed ({need}): {word}.",
    "stages.questions": "Questions:",
    "stages.question_answered": "- {n}. {q} — answered ({at}): {answer}",
    "stages.question_open": "- {n}. {q} — open",
    "stages.show_priority": "Priority: {p} (1-10, 10 is the most important; `{depot2} priority {ref} N`).",
    "stages.show_track": "Track: {track} {title}. Train: {train}.",
    "stages.show_old_ref": "{ref} is an old ref: the car moved, now {now}.",
    "stages.show_moved": "Moved: {src} → {to} ({at}{why}).",
    "stages.show_came_from": "Came from: {sources}.",
    "stages.show_left": "Left the stack.",
    "stages.show_route": "On the route from here: {allowed}.",
    "stages.show_route_rides": (
        "On the route — rides {lead}: its locomotive moves its stage ({depot2} car stage "
        "{lead} …); alone only with --force --why «…»."
    ),
    "stages.show_notes": "Notes:",
    "stages.show_history": "Stage history:",
    "stages.show_no_history_left": "- (no history: the stage by where the car stands)",
    "stages.show_no_history": "- (no history: the stage by where the car stands; to record it — {depot2} queues migrate)",
    "stages.show_obj_history": "History of the object {id}:",
    "stages.show_spend": "Spent: {spent}. Context: {ctx}.",
    "stages.ctx_now": "now {n} ({by})",
    "stages.ctx_last": "last booked {n} ({by})",
    "stages.ctx_max": "peak {n} ({by})",
    "stages.show_none_row": "- (none)",
    "stages.note_car": "car: {note}",
    "stages.note_obj": "object: {note}",
    "stages.migrated_why": "migration: {why}",
    "stages.migrate_stack": "stages: the stack — recorded on {n} objects ({counts})",
    "stages.migrate_tracks": "stages: the tracks' cars — recorded on {n} ({counts})",
    "stages.unknown_error": "unknown car transition error: {code}",
    "stages.record_ref": "a car's ref is changed by its relocation operation, not by record mapping",
    "stages.record_append_only": "a car's existing history is append-only",
    # --- the tracks (tracks.py) ---
    "tracks.car.waiting": "waiting",
    "tracks.car.ready": "ready",
    "tracks.car.running": "running",
    "tracks.car.pr": "PR open",
    "tracks.car.merged": "merged",
    "tracks.car.dropped": "dropped",
    "in.tracks.dropped": r"\b(?:drop|dropped|cancel\w*|abandon\w*)\b",
    "in.tracks.merged": r"\bmerged?\b",
    "in.tracks.not_merged": r"\bnot\s+merged\b|\bparked\b",
    "tracks.moved_note": "note: {ref} moved to {now} — the same car",
    "tracks.taken_car": "the name is taken: {track}:{n} — {title} ({status})",
    "tracks.taken_pointer": "the name is taken: {track}:{n} — the car «{title}» moved to {to}",
    "tracks.closed_note": (
        "warning: {track}:{n} «{title}» — {status}, stage «{stage}»: this writes into a closed car; "
        "a new car — {depot2} tracks car add {track} --title …"
    ),
    "tracks.marks_head": (
        "Marks by the principles (`{depot2} tracks car check <car>`; gates — priority 1, the score — priority 2):"
    ),
    "tracks.why_dropped": "dropped",
    "tracks.why_merged_before": "merged before the stages were kept — in production",
    "tracks.why_running": "running",
    "tracks.why_pr_parked": "PR #{pr} parked",
    "tracks.why_pr_open": "PR #{pr} open",
    "tracks.why_brief": "has a brief",
    "tracks.why_no_brief": "no brief",
    "tracks.why_as_object": "as its object {st}",
    "tracks.done_word": "done",
    "tracks.open_cars": "open cars: {n}",
    "tracks.no_cars": "no cars",
    "tracks.ref_out_of_stack": "{ref} (out of the stack; car {track}:{n} {status})",
    "tracks.ref_in_post": "{ref} (in the post-stack, waits for the owner's merge)",
    "tracks.ref_in_stack": "{ref} (in the stack)",
    "tracks.ref_left_stack": "{ref} (left the stack)",
    "tracks.ref_pr_merged": "PR #{n} (merged)",
    "tracks.ref_pr_not_merged": "PR #{n} (not merged)",
    "tracks.ref_pr_post": "PR #{n} (not merged; in the post-stack {post}, waits for the owner's merge)",
    "tracks.ref_train": "train {name} ({state})",
    "tracks.lock_blocker": "lock {id} ({condition})",
    "tracks.parked_waits": "{track}:{n} — {pr} parked, waits for: {blockers}",
    "tracks.parked_ready": "{track}:{n} — {pr} ready to merge (after the owner's word)",
    "tracks.name_busy": "{busy}; a free name — --n {free} (the command without --n gives it)",
    "tracks.to_not_track": "--to is a track tr-NNNN (the new car goes on it); not {tid!r}",
    "tracks.no_object": "no object {oid} in the stack",
    "tracks.no_object_team": "no object {oid} in the team's stack",
    "tracks.object_left": "{oid} left the stack: a car takes an object that stands in it",
    "tracks.object_left_team": "{oid} left the team's stack: a car takes an object that stands in it",
    "tracks.team_in_slot": (
        "{oid} is on the team's line: its round runs and writes into this object (round --item); "
        "a car takes an object from the team's queue"
    ),
    "tracks.taken_reason": "taken into the car {ref}",
    "tracks.taken_team": "{oid} → {ref}: a new car «{title}» ({stage}); {oid} left the team's stack",
    "tracks.already_object": "{oid} is the object of the car {track}:{n} already",
    "tracks.taken_obj": "{oid} → {ref}: a new car «{title}» ({status}, {stage}); {oid} is its object: «{name}»",
    "tracks.rolling_hint": "{ref} «rolling»: {hint}",
    "tracks.blocker_rolling": "it is rolling: its PR merged and rolls out under this ref",
    "tracks.blocker_arrived": "it has arrived (merged): its PR is in main under this ref; new work is a new car (tracks car add)",
    "tracks.blocker_queued": "its PR #{pr} is in the merge queue ({id}): it moves once the entry closes",
    "tracks.no_move": "{old} does not move: {blocker}",
    "tracks.blocker_arrived_archive": (
        "it has arrived (merged): its PR is in main under this ref; it moves only into the archive "
        "track {archive}; new work is a new car (tracks car add)"
    ),
    "tracks.blocker_closed": "{track} ({state}) takes no car; `{depot2} tracks reopen {track}` opens it",
    "tracks.closed_state": "closed {at}",
    "tracks.closed_state_why": "closed {at}: {why}",
    "tracks.closed_no_car": "{track} ({state}) takes no new car; `{depot2} tracks reopen {track}` opens it",
    "tracks.archive_off": "no archive track: set tracks.archive (tr-NNNN) in the config",
    "tracks.archive_missing": (
        "tracks.archive names {archive}, which is no track: `{depot2} tracks add` makes one, then name it there"
    ),
    "tracks.already_closed": "{track} is closed already ({state})",
    "tracks.archive_stays_open": (
        "{track} is the archive track (tracks.archive): it stays open, the arrived cars move into it"
    ),
    "tracks.close_live": (
        "{track} does not close: its open cars — {cars}; each one finished first (stack done, tracks "
        "car set --status) or moved to another track (tracks car move REF --to tr-NNNN)"
    ),
    "tracks.no_archive_closed": "the archive track {archive} ({state}) takes no car: `{depot2} tracks reopen {archive}` first",
    "tracks.close_stuck": "{track} does not close: these cars do not move into the archive — {cars}; nothing moved",
    "tracks.archive_why": "its track {track} closed",
    "tracks.archived": (
        "{track}: cars moved into the archive {archive}: {n}, each with all its history; the old refs find them"
    ),
    "tracks.closed_line": (
        "{track} closed: out of the lists (`{depot2} tracks --all` shows it), it takes no new car; "
        "`{depot2} tracks reopen {track}` opens it"
    ),
    "tracks.not_closed": "{track} is not closed: nothing to reopen",
    "tracks.moved": (
        "{old} → {new}: moved with all its history (stages, notes, spend, branch, PR, brief, marks); "
        "its old place holds a pointer «moved to {new}» — the old ref finds it"
    ),
    "tracks.moved_slot": "{new}: the line and the PR go with it ({st})",
    "tracks.moved_slot_pr": "{new}: the line and the PR go with it ({st}, PR #{pr})",
    "tracks.moved_waits": "waiting for it under the new ref (after): {waits}",
    "tracks.obj_renamed_title": "stack object {id}: «{title}»",
    "tracks.obj_renamed_links": "stack object {id}: the repairs and the claims now on {new}",
    "tracks.stack_why": "car {ref}",
    "tracks.forced_gates": "{ref}: the gates passed with --force ({why}): {gates}",
    "tracks.on_start": "{ref} → running ({oid} on a line)",
    "tracks.on_spent": "{ref}: spent {spent}",
    "tracks.on_priority": "{ref}: priority P{p} (the car and its object {oid})",
    "tracks.on_branch": "{ref} takes the branch {branch} of its object {oid} (its own, {was}, is kept in the history)",
    "tracks.force_with_branch": "--force goes with --branch: a pulled car's branch other than its locomotive's",
    "tracks.no_pr_to_clear": "{ref} has no PR to clear",
    "tracks.pr_cleared": "{ref}: no PR now; #{pr} is kept in pr_was and its history",
    "tracks.pr_cleared_obj": "{ref}: no PR now, nor its object {oid}; #{pr} is kept in pr_was and its history",
    "tracks.on_park": "{ref} → PR #{pr} open, parked on the track ({oid} left the stack, the line is free)",
    "tracks.on_post": "{ref} → PR #{pr} open, in the post-stack: waits for the owner's merge ({oid}, the line is free)",
    "tracks.on_requeue": "{ref} → ready ({oid} at the head of the stack queue, for more work; PR #{pr})",
    "tracks.on_back": (
        "{ref} → {status}, back on its track as it was: the brief and the branch kept, the stack link "
        "cleared ({oid} left); into the stack again: {depot2} tracks car stack {ref}"
    ),
    "tracks.open_n": "open {n}",
    "tracks.in_trains": "in trains: {names}",
    "tracks.free_n": "in no train {n}",
    "tracks.md_heading": "## Tracks",
    "tracks.md_header": "| # | Track | Cars (done / all) | Effort (expected / spent) | State | The cars' stages |",
    "tracks.md_empty": "| — | (empty) | | | | |",
    "tracks.md_hidden": "Done tracks not shown: {n} (`{depot2} tracks --all`).",
    "tracks.md_hidden_closed": "Closed tracks not shown: {n} (`{depot2} tracks --all`).",
    "tracks.md_legend": (
        "A track is a theme and its cars; who rides after whom and how many lines they take — the "
        "trains (`{depot2} trains --md`)."
    ),
    "tracks.car_md_heading": "## Track {id} {title}",
    "tracks.car_md_state": "State: {state}. Effort (expected / spent): {effort}.",
    "tracks.car_md_header": (
        "| Car | Priority | What | After | Size: effort (estimate / actual) | Branch / PR | Stack "
        "| Train | Status | Stage |"
    ),
    "tracks.car_md_empty": "| — | | (no cars) | | | | | | | |",
    "tracks.car_md_moved": "Moved from here (the old ref finds the car): {moved}.",
    "tracks.parked_list": "Parked (they hold no line): {list}.",
    "tracks.car_md_older": "The cars' earlier notes (the table shows the last):",
    "tracks.stage_docs_needed": "{stage} (docs needed)",
    "tracks.status_waits": "waits for: {blockers}",
    "tracks.status_ready": "ready",
    "tracks.status_ready_queued": "ready (in the stack queue)",
    "tracks.status_parked_waits": "PR open, parked: waits for: {blockers}",
    "tracks.status_parked_ready": "PR open, parked: ready to merge (after the owner's word)",
    "tracks.status_posted": "PR open, in the post-stack: waits for the owner's merge",
    "tracks.note_kind": "kind: {kind}",
    "tracks.note_who": "who: {who}",
    "tracks.note_input": "input: {input}",
    "tracks.note_team": "from {id} — the team's stack ({where}, {bits}; added {added}): {title}",
    "tracks.note_obj": "from {id} — a stack object ({where}; added {added}): {title}",
    "tracks.by_cars": "(by the cars ≈ {sum})",
    "tracks.dropped_n": "(+{n} dropped)",
    "tracks.stage_legend": (
        "Stage: bogie → sketch → (project) → build → (docs) → (check) → acceptance → queued → rolling "
        "→ arrived, or scrapped; check — `{depot2} car stage tr-…:N check` (gates.principles_by: check); "
        "docs — `{depot2} car stage tr-…:N docs`, whether they are needed — "
        "`tracks car set --docs yes|no` or the sketch's line «Docs: needed»; the history — "
        "`{depot2} car show tr-…:N`."
    ),
    "tracks.post_item": "{id}{car} PR #{pr} (CI {ci}, waiting {age})",
    "tracks.post_line": "The post-stack — waiting for the owner's merge ({n}/{cap}, they hold no line): {items}.",
    "tracks.unknown_key": "{where}: unknown key {keys} (allowed: {allowed})",
    "tracks.unknown_keys": "{where}: unknown keys {keys} (allowed: {allowed})",
    "tracks.no_track": "no track {id}",
    "tracks.unknown_stack": "unknown stack object {id}",
    "tracks.bad_ref": "{ref} is not a track, a car (tr-NNNN:N), a train, a stack object or a PR (#N)",
    "tracks.waits_for_itself": "a car cannot wait for itself ({ref})",
    "tracks.waits_for_itself_old": "a car cannot wait for itself ({ref} is its old ref)",
    "tracks.track_needs_title": "a track needs a title",
    "tracks.car_needs_title": "a car needs a title",
    "tracks.status_one_of": "a car's status is one of {statuses}",
    "tracks.estimate_range": "a car's estimate is one number, got the range {est}",
    "tracks.estimate_one": "a car's estimate is one number",
    "tracks.bad_car_name": "{track}: {n} is not a car's name (a number, or a name like B2a)",
    "tracks.stack_of_other": "{id} is the stack object of {ref} already",
    "tracks.note_both": "give --note (appends) or --note-replace, not both",
    "tracks.note_empty": "an empty --note adds nothing (--note-replace '' clears the notes)",
    "tracks.status_with_stack": (
        "{ref}: its stack object {id} is in the stack, the status goes with it: {depot2} stack done {id} --car "
        "merged|dropped|back --reason «…», stack start {id} or stack park {id} --reason «…» (--status is for a "
        "car with no object in the stack)"
    ),
    "tracks.linked_in_stack": (
        "{ref} is linked to {id}, which is in the stack: done with it first ({depot2} stack done {id} --car back "
        "--reason «…»), then --st"
    ),
    "tracks.stack_of_other_own": (
        "{id} is or was the stack object of {other}: a car links only to an object of its own (a new one: "
        "{depot2} tracks car stack {ref})"
    ),
    "tracks.move_nowhere": "{ref} stays where it is: --to another track, or --n another name (--at alone: its place)",
    "tracks.in_post_stack": (
        "{ref} is in the post-stack ({id}, PR #{pr}): `{depot2} stack start {id}` brings it back for work"
    ),
    "tracks.stack_only_open": "{ref} is {status}: only a waiting, a ready or a parked car goes into the stack",
    "tracks.in_stack_already": "{ref} is in the stack already ({id})",
    "tracks.waits_for": "{ref} waits for {what}",
    "tracks.after_gates_merge": "{ref}: its after ({after}) is not met; it gates the merge, not the work",
    "tracks.back_in_queue": "{ref} → {id} back in the stack queue (PR #{pr})",
    "tracks.in_queue": "{ref} → {id} in the stack queue",
    "tracks.import_once": "tracks.json has {n} tracks already: the import is one-off",
    "tracks.import_track": "track {title}",
    "tracks.import_car": "track {title} car {n}",
    "tracks.import_repo_no_pr": "{where}: pr_repo goes with pr",
    "tracks.import_unknown_stack": "car {n}: unknown stack object {id}",
    "tracks.done_needs_car": (
        "{id} is the object of {ref} ({status}): say what the car becomes: --car merged (its PR landed), --car "
        "dropped (the car is off), or --car back (no PR: back to its track as it was, the link cleared)"
    ),
    # --- the trains (trains.py) ---
    "trains.state.design": "design",
    "trains.state.impl": "implementation",
    "trains.state.merge": "merge queue",
    "trains.state.arrived": "arrived",
    "trains.state.scrapped": "scrapped",
    "trains.state_means.design": "the cars follow their sketches; a free line does not take them",
    "trains.state_means.impl": "the cars take free lines in the train's order, no more than its lines",
    "trains.state_means.merge": "the cars' PRs in the merge queue, in the train's order",
    "trains.state_means.arrived": "every car merged or dropped",
    "trains.state_means.scrapped": "the train is scrapped; its cars stay on their tracks",
    "trains.weekday.mon": "Mon",
    "trains.weekday.tue": "Tue",
    "trains.weekday.wed": "Wed",
    "trains.weekday.thu": "Thu",
    "trains.weekday.fri": "Fri",
    "trains.weekday.sat": "Sat",
    "trains.weekday.sun": "Sun",
    "in.trains.all_free": r"all-free|all|all free",
    "trains.effort_note": "roughly, by the cars' sizes",
    "trains.effort_live": "The cost of the live trains ({n}) — {note}; expected / spent: {text}.",
    "trains.effort_done": "The cost of the arrived and scrapped trains ({n}) — {note}; expected / spent: {text}.",
    "trains.slots_all_free": "all free",
    "trains.lines_used": "lines {busy}/{n}",
    "trains.lines_all_free": "lines {busy} · all free",
    "trains.not_before": "not before {when}",
    "trains.after": "after {text}",
    "trains.no_pr": "{ref}: no PR",
    "trains.gate_all_closed": "to «{state}»: every car closed",
    "trains.gate_passed": "to «{state}»: the gates passed — `{depot2} trains state {name} {to}`",
    "trains.gate_passed_owner": "to «{state}»: the gates passed — `{depot2} trains state {name} {to}` (the owner's word)",
    "trains.gate_passed_word": "to «{state}»: the gates passed — `{depot2} trains state {name} {to}` --word «…»",
    "trains.gate_waits": "to «{state}» waits for: {miss}",
    "trains.slot_only_impl": (
        "train {name} — «{state}»: its cars take a line in «implementation» only (`{depot2} trains state {name} impl`)"
    ),
    "trains.slots_full": "train {name} holds {busy} of {n} lines already ({cars})",
    "trains.why_parked": "parked: {reason}",
    "trains.why_owner_word": "waits for the owner's word (autostart — no)",
    "trains.scrap_needs_why": "scrapping a train needs a reason: --why «…»",
    "trains.merge_needs_word": "into the merge queue only on the owner's word: --word «the owner's words» (verbatim)",
    "trains.state_moved": "{name}: «{was}» → «{to}»",
    "trains.state_moved_forced": "{name}: «{was}» → «{to}» (the gates with --force: {gates})",
    "trains.pr_queued_already": "{ref}: PR #{n} is in the merge queue already",
    "trains.enqueue_failed": (
        "{name}: did not get into «merge queue» — {ref}: {said}\n{back}\nThe train's state — «{state}», as it was."
    ),
    "trains.off_hint": "or take it off the train: `{depot2} trains car drop {name} {ref} --why «…»`",
    "trains.plan_no_pr": "{ref}: no PR — `{depot2} tracks car set {ref} --pr N`, {off}",
    "trains.plan_same_pr": "{ref}: PR #{n} — the same as {other}'s: `{depot2} tracks car set {ref} --pr N`, {off}",
    "trains.plan_refused": "{ref}: {said} — fix the PR or the car (another PR: `{depot2} tracks car set {ref} --pr N`), {off}",
    "trains.plan_not_ready": (
        "{name}: the whole train gets into «merge queue» or nothing — {bad} of {all} cars are "
        "not ready:\n{list}\nNothing written: the queue and the train as they were."
    ),
    "trains.take_back_why": "rollback of trains state merge (train {name}: PR #{n} did not get in)",
    "trains.take_back_nothing": "Nothing to roll back: before it this call queued nothing.",
    "trains.take_back_head": "Rolled back ({why}):",
    "trains.take_back_dropped": "- {ref}: {id} PR #{pr} taken off the merge queue",
    "trains.take_back_failed": (
        "- {ref}: {id} PR #{pr} not taken off ({err}) — take it off by hand: `{depot2} merge drop {pr} --reason «{why}»`"
    ),
    "trains.renamed_car": "train {name}: {old} → {new}, in the same place ({pos})",
    "trains.renamed_after": "train {name}: start after {old} → after {new}",
    "trains.taken_by_hand": "note: train {name} — «{state}»: {ref} taken onto a line by hand",
    "trains.taken_with_lead": "note: train {name} — «{state}»: {ref} went with its locomotive {lead}",
    "trains.over_slots": "warning: train {name} holds {busy} lines, its lines ≤ {n}",
    "trains.last_car_closed": "the last car {ref} closed",
    "trains.closed_line": "train {name} → «{state}» ({why})",
    "trains.since": "since {date}",
    "trains.owner_word": "the owner's word",
    "trains.at_once": "at once",
    "trains.status_busy": "{state}: running {cars}",
    "trains.md_heading": "## Trains",
    "trains.md_header": (
        "| # | Train | Priority | State | Start | Cars (done / all) | Lines "
        "| Effort (expected / spent) | Next | The cars' stages |"
    ),
    "trains.md_empty": "| — | (empty) | | | | | | | | |",
    "trains.free_slots": "Free lines in the stack: {free}/{slots}.",
    "trains.repairs": "Out of turn — repairs: {list}.",
    "trains.can_now": "Can start now: {list}.",
    "trains.pick_item": "{track}:{n} «{title}» (train {train} {tp}, car {cp}) — `{cmd}`",
    "trains.then_stack": "Then from the stack queue: {list}.",
    "trains.can_now_nothing": "Can start now: nothing.",
    "trains.can_now_nothing_full": "Can start now: nothing (no free lines).",
    "trains.when_free": "When a line frees: {list}.",
    "trains.ready_impl": "Into «implementation» now: {list}.",
    "trains.ready_item_owner": "{name} — `{cmd}` (the owner's word)",
    "trains.ready_merge": "Ready to merge (no line needed): {list}.",
    "trains.gated": "Waiting for the DoR gate (a line does not take them by itself): {list}.",
    "trains.gated_item": "{ref} «{title}» — {dor} (`{cmd}`, or with --force --why «…»)",
    "trains.owner_word_head": "The stack queue, a line does not take them by itself:",
    "trains.order": (
        "The order: repairs out of turn, then the trains in «implementation» by the train's priority, "
        "within a train by the car's priority, then the stack queue by priority; on a tie, in order "
        "(P10 first)."
    ),
    "trains.car_md_heading": "## Train {name} «{title}»",
    "trains.car_md_state": (
        "State: {state}. Priority: {p}. Start: {start}. Lines: {slots}. "
        "Effort (expected / spent): {effort}. Next: {next}."
    ),
    "trains.car_md_header": "| # | Car | Priority | Track | What | Branch / PR | Stack | Status | Stage |",
    "trains.car_md_empty": "| — | (no cars) | | | | | | | |",
    "trains.unpriced": "cars with no estimate: {n}",
    "trains.states_legend": (
        "Train: design → implementation → merge queue → arrived, or scrapped; the gates — "
        "`{depot2} trains state NAME impl|merge` (with --force --why «…» past them), back — no gates."
    ),
    "trains.freed_repair": "{id} (a repair, out of turn) — `{depot2} stack start {id}`",
    "trains.freed_pick": "{track}:{n} (train {train} {tp}, car {cp}) — `{cmd}`",
    "trains.freed_takes": "A free line takes (trains next): {list}",
    "trains.freed_nothing": "A free line (trains next): nothing with autostart to take",
    "trains.freed_nothing_word": "A free line (trains next): nothing with autostart to take; waiting for the owner's word: {ids}",
    "trains.name_slug": (
        "a train's name is a slug: lower-case latin letters, digits and hyphens, with a letter, up to {max} "
        "(e.g. north-wing), and not like an id (tr-0001); got {name}"
    ),
    "trains.slots_policy": "a line policy is `max N` (N ≥ 1) or `all-free`, got {text}",
    "trains.not_a_date": "not a date-time: {text} (want 2031-04-08 or 2031-04-08T15:00)",
    "trains.no_train": "no train {name}",
    "trains.waits_for_itself": "a train cannot wait for itself or its own car ({ref})",
    "trains.car_ref": "a car is named tr-NNNN:<car>, e.g. tr-0001:2; got {ref}",
    "trains.car_closed": "{ref} is {status}: a closed car joins no train",
    "trains.car_in_already": "{ref} is in train {name} already",
    "trains.car_in_other": (
        "{ref} is in train {name} already: a car rides one train (`{depot2} trains car drop {name} {ref}`)"
    ),
    "trains.name_taken": "the name {name} is taken",
    "trains.needs_title": "a train needs a title",
    "trains.nothing_to_set": "nothing to set",
    "trains.state_one_of": "a train's state is one of {states}",
    "trains.state_already": "{name} is in «{state}» already",
    "trains.no_move": "{name}: «{was}» → «{to}» is no move (from «{was}»: {moves})",
    "trains.takes_no_cars": "{name} is {state}: it takes no cars",
    "trains.cars_stay": "{name} is {state}: its cars stay as they were",
    "trains.no_car": "{name} has no car {ref}",
    "trains.repair_item": "{id} «{title}» — `{depot2} stack start {id}`",
    "trains.stack_item": "{id} «{title}» ({priority}) — `{depot2} stack start {id}`",
    "trains.stack_item_short": "{id} ({priority}) — `{depot2} stack start {id}`",
    # === the stack, the team stack, gates, queues, extras, push, backup ===
    # --- the gates (gates.py) ---
    "gates.item.brief": "brief",
    "gates.item.questions": "questions",
    "gates.item.after": "after",
    "gates.item.project": "project",
    "gates.item.checks": "three checks",
    "gates.item.ci": "CI",
    "gates.item.heavy": "Heavy",
    "gates.item.scan": "scan",
    "gates.item.shots": "shots",
    "gates.item.principles": "principles",
    "gates.item.docs": "docs",
    "gates.gate.DoR": "DoR (into the build)",
    "gates.gate.DoD": "DoD (into the acceptance)",
    "gates.gate.limit": "the column's limit",
    "gates.gate.role": "role and stage",
    "gates.gate.window": "the usage window",
    "gates.gate.agent": "an agent on the car",
    "gates.gate.context": "the context ceiling",
    "gates.gate.branch": "one branch per agent",
    "gates.section.code": "Check against the code",
    "gates.section.principles": "Principles check",
    "in.gates.section_code": r"check\s+against\s+(?:the\s+)?code",
    "in.gates.section_principles": r"principles\s+check",
    "in.gates.docs": r"docs|documentation",
    "in.gates.docs_not": r"not\s+",
    "in.gates.docs_needed": r"needed",
    "in.gates.ok": r"green|success|passed|pass|ok|clean|yes|done",
    "in.gates.na": r"n/a|na|-|—|none",
    "in.gates.bad": r"red|failure|failed|fail|dirty|no",
    "gates.checks_old_note": "three checks: a sketch from before the rule",
    "gates.need_word": "a word is needed: green, clean, n/a or what the agent handed in",
    "gates.unchecked": "not checked",
    "gates.not_handed": "not handed in",
    "gates.cell_principles": "principles: {cell}",
    "gates.principles_gates": "principles, gates: {unmet}",
    "gates.cell_docs": "docs: {word}",
    "gates.docs_not_done": "docs: not done (needed — {need}; {cmd})",
    "gates.docs_flag": "the car's flag (tracks car set --docs yes)",
    "gates.docs_sketch": "the sketch: «Docs: needed»",
    "gates.docs_word.ahead": "not done",
    "gates.docs_word.now": "the stage is on",
    "gates.docs_word.passed": "the stage passed",
    "gates.docs_word.skipped": "no such stage",
    "gates.size_l": "size L",
    "gates.checks_missing": "the brief lacks the sections of the three checks: {sections} ({depot2} principles checks)",
    "gates.checks_no_brief": "three checks: no brief, nothing to check",
    "gates.no_brief": "no brief",
    "gates.open_questions": "open questions: {n} ({list})",
    "gates.after_unmet": "after not met: {blockers}",
    "gates.project_required": (
        "the project is required ({need}), there was no stage «project» ({depot2} car stage … project)"
    ),
    "gates.post_full_slot": (
        "the post-stack is full ({used}/{cap}): {oid} stays on its line; the owner merges one first "
        "(stack done), or one goes back for work (stack start)"
    ),
    "gates.post_full_queue": (
        "the post-stack is full ({used}/{cap}): {oid} stays in the queue; the owner merges one "
        "first (stack done), or one goes back for work (stack start)"
    ),
    "gates.limit_slots": "lines",
    "gates.limit_post": "post-stack",
    "gates.refused": (
        "gates: {ref} → «{target}» not passed: {text}. To pass anyway, give a reason: {cmd} --force "
        '--why "…" (recorded in the stage history: forced)'
    ),
    "gates.force_needs_why": '--force only with a reason: --why "…" (not passed: {text})',
    "gates.deps_waiting": "{id} depends on {deps}, not done yet",
    "gates.no_free_line": "no free line ({used}/{cap}), stack.slots",
    # --- the stack (stack.py) ---
    "stack.autostart_means": (
        "yes — the first free line takes the object itself (`trains next`, after the trains); no "
        "(the default) — it waits for the owner's word, `stack start`; car — a track car's object: "
        "its line is taken by its train in «implementation» (or `tracks car stack --start`), the "
        "flag is not read"
    ),
    "stack.post_means": (
        "the PR is ready (CI green) and waits only for the owner's «merge»; it holds no line (`stack "
        "post`); after the merge — `stack done`, back for work — `stack start` (onto a line, or to the "
        "head of the queue when no line is free)"
    ),
    "stack.stage_legend": (
        "Stage: bogie → sketch → (project) → build → (docs) → (check) → acceptance → queued → rolling "
        "→ arrived, or scrapped; the docs and the check hold the build's line; under `gates.principles_by: "
        "check` a car goes to the acceptance only through the check (`{depot2} car stage ID check`, a fresh "
        "agent's marks); a car that needs the docs (`tracks car "
        "set --docs yes` or the sketch's line «Docs: needed») goes to the acceptance only through "
        "them (`{depot2} car stage ID docs`); the history — `{depot2} car show ID`."
    ),
    "in.stack.yes": r"yes|y|true|1|on",
    "in.stack.no": r"no|n|false|0|off",
    "stack.pr_repo_unknown": "the PR's repo {repo} is neither the project's (repo) nor one of pr_repos: {repos}",
    "stack.queue_full": (
        'the queue is full ({n}): make room with {depot2} stack done ID --reason "…" (what is no longer '
        "needed) or stack start ID (the head of the queue onto a line)"
    ),
    "stack.running": "agent working",
    "stack.waiting": "waiting for a line",
    "stack.stage_needs_docs": "{stage} (docs needed)",
    "stack.why_slot": "on a line",
    "stack.why_post": "in the post-stack",
    "stack.why_parked": "parked",
    "stack.why_parked_pr": "parked, PR #{pr}",
    "stack.why_built": "in the queue, built before",
    "stack.why_built_pr": "in the queue, built before (PR #{pr})",
    "stack.why_brief": "in the queue, has a brief",
    "stack.why_no_brief": "in the queue, no brief",
    "stack.why_unpost": "from the post-stack back for work",
    "stack.why_restore": "a parked PR back to work",
    "stack.no_stage": "no stage {stage}",
    "stack.park_full": (
        "the queue is full ({n}): a parked object goes to the head of the queue; {oid} stays on its "
        "line (stack done one of the queue first)"
    ),
    "stack.park_full_post": (
        "the queue is full ({n}): a parked object goes to the head of the queue; {oid} stays on "
        "its line (stack done one of the queue first, or stack post {oid} if its PR waits only for "
        "the merge)"
    ),
    "stack.num_slot": "L{n}",
    "stack.num_slot_over": "L+",
    "stack.num_post": "PS{n}",
    "stack.where.slot": "line",
    "stack.where.post": "post",
    "stack.where.queue": "queue",
    "stack.heading": "## Stack",
    "stack.header": (
        "| # | Where | Task | Priority | Branch / PR | Status | Autostart | Effort (expected / spent) "
        "| Depends on | Lock | Stage |"
    ),
    "stack.header_places": " Train | Track |",
    "stack.part_build_board": "Build — on lines",
    "stack.part_slots": "On lines",
    "stack.part_post_board": "Acceptance — the post-stack, waiting for the owner's merge",
    "stack.part_post": "Post-stack — waiting for the owner's merge",
    "stack.part_queue_board": "Queue — waiting for a line",
    "stack.part_queue": "Waiting for a line",
    "stack.over_limit": " ⚠ over the limit",
    "stack.empty": "(empty)",
    "stack.free": "free",
    "stack.legend_post": "Post-stack: {means}.",
    "stack.legend_lock": "Lock: {means}.",
    "stack.legend_autostart": "Autostart: {means}.",
    "stack.legend_priority": "Priority: {means}.",
    "stack.marks_head": (
        "Marks by the principles (`{depot2} tracks car check <car>`; gates — priority 1, the score — priority 2):"
    ),
    "stack.ci.green": "green",
    "stack.ci.red": "red",
    "stack.ci.running": "running",
    "stack.age_m": "{m} min",
    "stack.age_hm": "{h} h {mm} min",
    "stack.age_dh": "{d} d {h} h",
    "stack.post_waits": "waiting {age}",
    "stack.autostart_car": "car",
    "stack.yes": "yes",
    "stack.no": "no",
    "stack.parked_note": " (parked {day}: {reason})",
    "stack.ballot.waiting": "waiting",
    "stack.ballot.presenting": "presenting",
    "stack.ballot.answered": "answered",
    "stack.ballot.dropped": "dropped",
    "stack.ballots_heading": "## The owner's ballot queue",
    "stack.ballots_header": "| # | Round | Topic | Status | Where we stopped | Points left |",
    "stack.title_solo": "{title} (solo: {who})",
    "stack.title_brainstorm": "The team's brainstorm ({id})",
    "stack.yes_or_no": "{flag} is yes or no, got {got}",
    "stack.no_object": "no {id} in the stack",
    "stack.needs_title": "a stack object needs a title",
    "stack.unknown_dep": "unknown dependency: {ids}",
    "stack.on_line_already": "{id} is on a line already",
    "stack.locked_no_start": "{id} is locked ({lock}, {who}: {condition}): a locked object does not start",
    "stack.no_free_line": "no free line ({used}/{cap})",
    "stack.unpost_full": "no free line ({used}/{cap}) and the queue is full ({n}): {id} stays in the post-stack",
    "stack.empty_note": "an empty --note adds nothing",
    "stack.est_or_none": "an estimate, or none: not both",
    "stack.move_on_line": "{id} is on a line: only the queue has an order",
    "stack.locked_lift": "{id} is locked ({lock}): lift it first ({depot2} stack unlock {id} --met|--owner)",
    "stack.car_one_of": "--car is one of {outcomes}",
    "stack.park_not_on_line": "{id} is not on a line: only an object on a line is parked",
    "stack.park_needs_reason": "park needs --reason",
    "stack.locked_park": (
        "{id} is locked ({lock}): lift it first ({depot2} stack unlock {id} --met|--owner); a car's object leaves the "
        "stack when it is parked"
    ),
    "stack.no_post": "this stack has no post-stack",
    "stack.posted_already": "{id} is in the post-stack already",
    "stack.post_no_pr": (
        "{id} has no PR: only a PR that waits for the owner's merge goes to the post-stack ({depot2} stack set {id} "
        "--pr N first)"
    ),
    "stack.locked_no_merge": (
        "{id} is locked ({lock}, {who}: {condition}): a locked object does not merge; lift it first ({depot2} stack "
        "unlock {id} --met|--owner)"
    ),
    "stack.in_stack_already": "{id} is in the stack already",
    "stack.locked_already": "{id} is locked already ({lock})",
    "stack.no_lock": "{id} has no lock",
    "stack.ci_needs_word": "--ci needs a word: green, red, pending, or what the CI said",
    "stack.ballot_missing": "{id} is not in the ballot queue",
    "stack.ballot_already": "{id} is in the ballot queue already",
    "stack.ballot_no_point": "{id} has no open point {point}",
    # --- the team stack (tstack.py) ---
    "tstack.kind.review": "review",
    "tstack.kind.review-10": "review after 10 merges",
    "tstack.kind.discuss": "discussion",
    "tstack.kind.ballot": "ballot",
    "tstack.kind.brainstorm": "brainstorm",
    "tstack.kind.solo": "solo round",
    "tstack.kind.question": "a question to the team",
    "tstack.kind.reflect": "reflection",
    "tstack.kind.export": "export",
    "tstack.kind.other": "other",
    "tstack.running": "running",
    "tstack.queue_full": "the team's queue is full ({n})",
    "tstack.round_done": "round done: {rid}",
    "tstack.heading": "## The team's stack",
    "tstack.header": (
        "| # | Where | What | Priority | Kind | Who | Input | Round | Status | Effort (expected / spent) | Depends on |"
    ),
    "tstack.footer": (
        "The team's lines run beside the agents' stack: the rounds are light. Spent — by the tokens of "
        "the round's own calls (costs.json)."
    ),
    "in.tstack.all": r"all",
    "tstack.all": "all",
    "tstack.kind_one_of": "kind must be one of {kinds}",
    # --- the queues (queues.py) ---
    "queues.take_note": "from {id} — {kind} of {date}: {text}",
    "queues.wishes.status.waiting": "waiting",
    "queues.wishes.status.taken": "taken",
    "queues.wishes.status.declined": "declined",
    "queues.wishes.status.done": "done",
    "queues.wishes.take_words": "; the owner's words: «{words}»",
    "queues.think.status.waiting": "waiting",
    "queues.think.status.in_round": "in a round",
    "queues.think.status.decided": "decided",
    "queues.think.status.dropped": "dropped",
    "queues.think.status.taken": "taken",
    "queues.think.take_questions": "; questions: {list}",
    "queues.kind.bug": "bug",
    "queues.kind.perf": "perf",
    "queues.kind.text": "text",
    "queues.kind.cleanup": "cleanup",
    "queues.kind.reminder": "reminder",
    "queues.todo.status.open": "open",
    "queues.todo.status.in_pr": "in a PR",
    "queues.todo.status.done": "done",
    "queues.todo.status.wont": "won't do",
    "queues.todo.status.taken": "taken",
    "queues.todo.bit_kind": "kind: {v}",
    "queues.todo.bit_version": "version: {v}",
    "queues.todo.bit_where": "where: {v}",
    "queues.todo.bit_source": "source: {v}",
    "queues.todo.bit_when": "when: {v}",
    "queues.source.wish": "wish",
    "queues.source.think": "«to think over»",
    "queues.source.todo": "todo",
    "queues.source.stack": "a stack object",
    "queues.source.tstack": "the team's stack",
    "queues.source_live": "in the stack",
    "queues.source_left": "left the stack",
    "queues.source_moved": "moved to {to}",
    "queues.migrate_autostart": "stack: autostart = no written out for {n} objects{list}",
    "queues.migrate_nothing": "nothing to move: the migration ran already",
    "queues.ov.tag_slot": " (line)",
    "queues.ov.tag_post": " (post-stack)",
    "queues.ov.stack": "The agents' stack",
    "queues.ov.stack_count": "lines {s}/{sn}, post-stack {p}/{pn}, waiting {q}/{qn}",
    "queues.ov.tstack": "The team's stack",
    "queues.ov.tstack_count": "lines {s}/{sn}, waiting {q}/{qn}",
    "queues.ov.can_now": "can start now: {list}",
    "queues.ov.to_merge": "to merge: {list}",
    "queues.ov.trains": "Trains",
    "queues.ov.tracks": "Tracks",
    "queues.ov.tracks_count": "{n} open of {total}",
    "queues.ov.ballots": "Ballots",
    "queues.ov.at_point": " (at {point})",
    "queues.ov.agents": "Agents",
    "queues.ov.agents_count": "{n} live",
    "queues.ov.decisions": "Decisions",
    "queues.ov.decisions_count": "{n} in all",
    # what each queue of the overview is, in one line: what it holds, who writes into it, how a thing leaves it
    "queues.means.stack": (
        "the executors' lines, the post-stack (PRs waiting only for the owner's merge) and the "
        "tasks waiting for a line; written by `stack` and `tracks car stack`; an object leaves by "
        "`stack done`, or when the merge queue merges its PR"
    ),
    "queues.means.merge": (
        "the PRs the owner let in, with his word verbatim, in their order; written by `merge add` "
        "(the word), `merge move|resume|drop`; the one runner (`merge run`) merges them one at a "
        "time, and a merged one leaves for `merge report`"
    ),
    "queues.means.tstack": (
        "the team rounds' lines and queue; written by `tstack add|start`; an item leaves by "
        "`tstack done` or `tstack take` (a car)"
    ),
    "queues.means.trains": (
        "named runs of cars from any tracks, design → implementation → merge; written by `trains "
        "add|set|state|car`; `trains next` says what a free line takes; a train leaves by `trains "
        "done|drop`"
    ),
    "queues.means.tracks": (
        "the themes and their cars — every piece of work, the todos and the things to think over "
        "too; written by `tracks add|car add|car set|car move`, the stack and the merge queue move "
        "the cars' stages; a car leaves the board arrived or scrapped, its track keeps it"
    ),
    "queues.means.agents": (
        "the executors' runs; written by `agents start` (its gates) and `agents attach`; a run "
        "leaves finished (its log says so, its spend booked on the car) or by `agents stop`"
    ),
    "queues.means.ballots": (
        "the team rounds' ballots waiting for the owner; written by `ballots add|point|at`; a "
        "ballot leaves by `ballots done|drop`"
    ),
    "queues.means.decisions": (
        "the owner's decisions, append-only; written by `decide` (and a lock the owner lifts); nothing leaves"
    ),
    "queues.means.principles": (
        "the project's design principles, rendered to its Markdown file; written by "
        "`principles add|set`; one leaves by `principles replace|drop` (in --all)"
    ),
    "queues.ov.principles": "Principles",
    "queues.ov.principles_count": "{n} active",
    "queues.ov.artifacts": "The cars' files",
    "queues.ov.artifacts_count": "folders: {n}",
    "queues.ov.artifacts_off": "off (artifacts.dir is not set)",
    "queues.ov.artifacts_missing": "no folder yet (agents start makes it)",
    "queues.means.artifacts": (
        "the files the cars' runs leave (screenshots, builds, logs), a folder per car under "
        "`artifacts.dir`, named by its branch; `agents start` makes the car's folder and "
        "the runs write into it; nothing in depot2 changes or deletes anything there: a "
        "folder leaves only by the owner's word, by hand"
    ),
    "artifacts.size_b": "{n} B",
    "artifacts.size_kb": "{n} KB",
    "artifacts.size_mb": "{n} MB",
    "artifacts.size_gb": "{n} GB",
    "artifacts.heading": "## The cars' files ({ts})",
    "artifacts.summary": (
        "Folder `{dir}`: folders {n}, files {files}, {size}. `agents start` makes a car's "
        "folder; nothing in depot2 changes or deletes anything there."
    ),
    "artifacts.off": "artifacts.dir is not set: the cars' files have no folder of their own (README «The cars' files»)",
    "artifacts.missing": "the folder {dir} is not there yet: the first `agents start` makes it",
    "artifacts.empty": "No folder yet: `agents start` makes <artifacts.dir>/<the car's branch>.",
    "artifacts.header": "| Folder | Car | Stage | Files | Size | Newest |",
    "artifacts.no_car": "no car",
    "artifacts.cut": "The listing stopped after {n} entries: a count marked ≥ is at least that.",
    "artifacts.bad_name": "a folder is a name in artifacts.dir, without / or \\, not {got}",
    "artifacts.no_folder": "no folder {name} in {dir}",
    "artifacts.no_car_folder": "no folder of {ref} in {dir} (a folder is named by the car's branch)",
    "artifacts.of_car": "{ref} «{title}», {stage}",
    "artifacts.files_heading": "## {folder} — {car}",
    "artifacts.files_summary": "Files: {files}, {size}, the newest {newest}.",
    "artifacts.files_header": "| File | Size | Date | In the database |",
    "artifacts.more": "… and {n} more: the newest {shown} are shown.",
    "artifacts.not_made": "the run's folder {path} is not made: {error} (the start is recorded all the same)",
    "rules.heading": "## Rules for builders ({ts})",
    "rules.none": "No rules: the config's rules.files names no file (README «Rules for builders»).",
    "rules.summary": (
        "Files: {n} (rules.files), shown {shown}. Only read; their texts: `{depot2} rules --json` and "
        "the web view's Rules tab."
    ),
    "rules.own": "Roles with a list of their own (rules.roles): {roles}; any other role is handed rules.files.",
    "rules.header": "| Title | File | Size | Date |",
    "rules.cut_mark": " (the first 2 MB)",
    "rules.not_md": "not a .md file",
    "rules.no_dirs": "web.docs.dirs is empty: no file is shown",
    "rules.outside": "not a document of web.docs.dirs",
    "rules.not_walked": "texts.extensions do not take {ext}: no document of web.docs.dirs is shown",
    "queues.ov.heading": "## Queues ({ts})",
    "queues.ov.header": "| Queue | Open | Priority | On top | Command |",
    "queues.ov.priority_legend": (
        "Priority: the open ones by priority 1-10 (P10 is the most important; `{depot2} priority "
        "ID N`); «On top» — by it too; for the principles «On top» is the principles of the "
        "third check (③, `{depot2} principles checks`)."
    ),
    "queues.ov.stages": (
        "The cars' stages (the stack, the tracks' open cars; without the arrived and the scrapped): "
        "{counts}; a car's history — `{depot2} car show ID`."
    ),
    "queues.status_one_of": "{id}: status must be one of {statuses}",
    "queues.closed_stays": (
        "{id} is «{status}»: it is closed and stays so (only an open one — {open} — changes); the history keeps it, "
        "new work is a new entry: {depot2} {queue} add …"
    ),
    # --- a round's extras: brainstorms and orders (extras.py) ---
    "extras.brainstorm.approved": "approved, waiting to run",
    "extras.brainstorm.done": "done",
    "extras.brainstorm.failed": "failed",
    "extras.brainstorm.cancelled": "cancelled",
    "extras.order.queued": "waiting for a run",
    "extras.order.done": "run, waiting for a decision",
    "extras.order.settled": "settled",
    "extras.no_topic": "no topic",
    "extras.questions_count": "{n} questions, {lo}-{hi} needed",
    "extras.quorum_majority": "more than half «yes»: {need} of {n} (who did not vote — «no»)",
    "extras.quorum_unanimous": "the whole team takes part in round 2 and everyone says «yes»",
    "extras.no_part": "{who} did not take part in round 2",
    "extras.no_vote": "{who} did not vote",
    "extras.voted_no": "{who}: «no»",
    "extras.yes_count": "«yes» {yes} of {n}, {need} needed",
    "extras.cannot_pay": "{who} cannot pay ({balance} < {fee})",
    "extras.one_per_round": "passed, but one brainstorm per round: {id} was chosen",
    "extras.topic_heading": "# The team's brainstorm: {topic}",
    "extras.topic_called": (
        "Called by: {who} ({id}, approved in round {round}). The topic, the «why» and the questions "
        "are verbatim from the proposal."
    ),
    "extras.topic_why": "## Why now",
    "extras.topic_questions": "## Questions for the round",
    "extras.order_missing": "not filled: {fields}",
    "extras.order_meta": "the command is one call of a script, without ; | & > < ` $",
    "extras.order_unparsed": "cannot parse the command: {error}",
    "extras.order_no_script": "the command must call a script from tools/",
    "extras.order_outside": "a script outside tools/: {script}",
    "extras.order_no_snapshot": "no snapshot of the repository: the script cannot be checked",
    "extras.order_not_in_snapshot": "no such script in the snapshot: {script}",
    "extras.order_hardware": "hardware: only {allowed} (anything else only with the owner's OK)",
    "extras.or": " or ",
    # --- the depot's git push (push.py) ---
    "push.bad_remote": "backup.git.remote must be a remote's name [A-Za-z0-9._-], not {remote}",
    "push.bad_branch": "backup.git.branch {branch}: a plain branch name is needed, or null (the current one)",
    "push.not_int": "backup.git.{item} must be a whole number >= 1",
    "push.no_scan_path": "backup.git.scan: the scan's path is needed (or false: a push without a scan)",
    "push.not_list": "backup.git.{item} must be a list of strings",
    "push.no_dir": "backup.git.scan_pushed_args without {{dir}}: the scan would not see what leaves",
    "push.no_git": "no git in PATH",
    "push.w_foreign": "⚠ the depot's push: the stamp is from {source}, not from this folder; no background pushes",
    "push.w_never_err": "⚠ the depot has not been pushed to {remote} yet: {reason} ({depot2} backup --status)",
    "push.w_never": "⚠ the depot has not been pushed to {remote} yet: the first push — {depot2} backup --push",
    "push.w_failed": (
        "⚠ the depot's push to {remote} failed (commits not sent: {n}): {reason} ({depot2} backup --status)"
    ),
    "push.w_hung": "⚠ the depot's push to {remote}: the background push did not finish (log {log})",
    "push.w_not_started": "⚠ the depot's push did not start: {reason}",
    "push.w_no_branch": "⚠ the depot's push to {remote}: HEAD is on no branch, no push",
    "push.started": (
        "· the depot's push to {remote}: {n} commits waiting, started in the background ({depot2} backup --status)"
    ),
    "push.started_writes": (
        "· the depot's push to {remote}: {n} commits and {w} writes to the database waiting, started in the background "
        "({depot2} backup --status)"
    ),
    "push.bad_export": "backup.git.export {folder}: a plain folder name of the depot is needed (no dots), or null",
    "push.export_foreign": (
        "the export's folder {folder} holds files but not the export's README: someone else's folder, no export into "
        "it; name another (backup.git.export) or move it away"
    ),
    "push.export_git": "the export's commit: git {step}, exit {code}",
    "push.export_busy": "the export's commit waited {s} s for the state's lock: tried again later",
    "push.quarantined": (
        "⚠ the raw stream {rel}: {why} — quarantined in {dest} (outside the depot), a marker in the depot in its place"
    ),
    "push.raw_no_scan": "no scan {path} (backup.git.scan)",
    "push.raw_timeout": "the scan did not finish in {s} s",
    "push.raw_not_clean": "the private scan is not CLEAN",
    "push.rev_list": "git rev-list: exit {code}",
    "push.git_log": "git log: exit {code}",
    "push.bad_names": "the remote's or the branch's name will not do for a push: refused",
    "push.bad_sha": "a push only of the full sha of the scanned commit: refused",
    "push.r_hostkey": "ssh: the host key is not confirmed (ssh to it once by hand)",
    "push.r_auth": "the git remote refused: the ssh key or the token (ssh-agent, credential helper)",
    "push.r_net": "no network",
    "push.r_missing": "no repository on the remote (the address or the rights)",
    "push.r_code": "git push: exit {code}",
    "push.scan_missing": "no scan {path} (backup.git.scan): no push",
    "push.scan_timeout": "the scan did not finish in {s} s: no push",
    "push.scan_dirty_push": (
        "the scan is not CLEAN (what the push carries), no push: run the scan by hand, then {depot2} backup --push"
    ),
    "push.scan_dirty_files": "the scan is not CLEAN (the files), no push: run the scan by hand, then {depot2} backup --push",
    "push.push_timeout": "git push: did not finish in {s} s",
    "push.diverged": "the remote has diverged, the owner is needed",
    "push.refused": "the remote refused: {summary}",
    "push.odd_flag": "git push reported {flag} for {ref}: this must not happen",
    "push.no_remote": "remote {remote} is not set (once: git -C {root} remote add {remote} <url>)",
    "push.mirror": "remote {remote} has mirror = true: refused (a push only <sha>:<branch>)",
    "push.detached": "HEAD is on no branch: a push only from a branch",
    "push.no_commits": "the state has no commits",
    "push.crash": "crash: {error}",
    "push.status_no_remote": (
        "git push: remote {remote} is not set: nothing is pushed and nothing warns. Add it once: "
        "git -C {root} remote add {remote} <url> (README «The state's backup»)"
    ),
    "push.what_push": "the push",
    "push.what_files": "the files",
    "push.scan_line": "scan of {what}: {verdict} in {s} s (exit {code}; its output is not shown here)",
    "push.scan_by_hand": "the scan, by hand: {argv}",
    "push.no_scan": "no scan before the push (backup.git.scan is false)",
    "push.carries": "the push carries {range}: {blobs} blobs, {mb} MB, and the commit messages",
    "push.all_history": "all the history up to {head}",
    "push.exported": (
        "export of the database to {folder}: {files} files, {mb} MB, {changed} changed, {writes} writes since "
        "the last; {commit}; in {s} s (written {written} s, committed {committed} s)"
    ),
    "push.export_commit": "commit {sha}",
    "push.export_no_commit": "no commit (the folder is as HEAD holds it)",
    "push.start": (
        "push {root} → {remote} ({url}), {head}:refs/heads/{branch}; commits the remote lacks (by the local refs): {n}"
    ),
    "push.nothing": "nothing to push: {tracking} already holds HEAD {head}",
    "push.git_push": "git push: {rows}",
    "push.ok": "ok: {remote}/{branch} at {head}, {n} commits pushed, in {s} s",
    "push.failed": "FAILED ({step}): {reason}{detail}",
    "push.busy_auto": "another push holds {lock}: nothing to do",
    "push.busy": "error: a push is running already ({lock}); see {depot2} backup --status",
    "push.quarantine": (
        "quarantine: {what} in {dir} (outside the depot: the private scan did not say CLEAN; a marker in the "
        "depot in its place)"
    ),
    "push.quarantine_one": "{n} raw stream",
    "push.quarantine_n": "{n} raw streams",
    "push.quarantine_empty": "empty",
    "push.st_head": (
        "git push of {root} → remote {remote} ({url}), <the scanned commit>:refs/heads/{branch}, every {every} "
        "commits; never a force"
    ),
    "push.st_no_branch": "? (HEAD is on no branch)",
    "push.st_last": "last push: {at} ({h} h ago): commit {commit}, {n} commits, {s} s",
    "push.st_never": (
        "last push: never. The first push is a person's: {depot2} backup --push (no background push starts before it)"
    ),
    "push.st_waiting": "waiting: {n} commits (by the local refs, no network){writes}{due}",
    "push.st_writes": "; {n} writes to the database since its last export to {folder}/",
    "push.st_due": "; the next depot2 command starts a push",
    "push.st_export": "last export: {at} ({files} files, {mb} MB, {changed} changed, commit {commit}, {s} s)",
    "push.st_error": "last error: {at}, step {step}: {reason}{then}",
    "push.st_needs_person": " (needs a person: no background push until {depot2} backup --push succeeds)",
    "push.st_retried": " (retried in the background, at most every {min} min)",
    "push.st_attempt": "last attempt: {at}",
    "push.st_running_yes": "running now: yes",
    "push.st_running_no": "running now: no",
    "push.st_scans": "the scans before each push: {pushed}; then {files}",
    "push.st_log": "log: {path}",
    # --- the cloud backup (backup.py) ---
    "backup.key_in_argv": "the key would get into argv: refused",
    "backup.bad_folder": "backup.folder must be one folder name, not {folder}",
    "backup.folder_taken": "backup.folder {folder} is taken by another backup: refused",
    "backup.no_remote": "backup.remote is not set: the cloud backup is off (set «name:» from rclone.conf)",
    "backup.no_pass": "backup.pass_password and backup.pass_salt: the pass entries with the crypt's password and salt",
    "backup.bad_crypt": "backup.crypt_name {crypt}: a name of its own [a-z0-9] is needed, not a remote from rclone.conf",
    "backup.bad_remote": "backup.remote must be «name:» (the drive's root) or /an/absolute/path/, not {remote}",
    "backup.forbidden": "backup.remote {remote} is in backup.forbidden_remotes: refused",
    "backup.not_ge1": "backup.{item} must be >= 1",
    "backup.no_pass_bin": "no pass in PATH",
    "backup.pass_silent": "pass did not answer (locked?)",
    "backup.pass_short": "the pass entry {entry} is empty or shorter than 16 characters",
    "backup.pass_missing": "no pass entry {entry} (README: pass generate)",
    "backup.pass_locked": "pass is locked",
    "backup.no_rclone": "no rclone in PATH",
    "backup.obscure_failed": "rclone obscure failed",
    "backup.same_secrets": "the crypt's password and salt are the same: two different pass entries are needed",
    "backup.bad_name": "the archive's name {name} does not fit the pattern: refused",
    "backup.rclone_timeout": "rclone {step}: did not finish in {s} s",
    "backup.r_net": "no network",
    "backup.r_auth": "rclone: the Google Drive login expired (rclone config reconnect {remote})",
    "backup.r_no_remote": "rclone: no remote {remote} in rclone.conf",
    "backup.r_code": "rclone {step}: exit {code}",
    "backup.not_json": "rclone lsjson: not JSON",
    "backup.wait_min": "{m} min",
    "backup.wait_s": "{s} s",
    "backup.busy": "the state is busy for longer than {wait} (a round running?)",
    "backup.tar": "tar: exit {code}",
    "backup.gzip": "gzip: exit {code}",
    "backup.not_uploaded": "after the upload {name} is not in the folder",
    "backup.bad_size": "after the upload the size of {name} is {got}, not {want}",
    "backup.retention_refused": "retention: the new archive is not among the kept ones: deleting nothing",
    "backup.crash": "crash: {error}",
    "backup.v_missing": "{name} is not in the folder",
    "backup.v_none": "no archives of {host} in the folder",
    "backup.v_size": "downloaded {got} bytes, but the folder has {want}",
    "backup.v_sha": "sha256 does not match the one written at the upload",
    "backup.v_tar_t": "tar -t: exit {code}",
    "backup.v_tops": "the archive is not one folder, or has unsafe paths: {tops}",
    "backup.v_tar_x": "tar -x: exit {code}",
    "backup.v_fsck": "git fsck: exit {code}",
    "backup.w_foreign": "⚠ the depot's backup: the stamp is from {source}, not from this folder; no background runs",
    "backup.w_never_err": "⚠ the depot's backup has never run: {reason} ({depot2} backup --status)",
    "backup.w_never": "⚠ the depot's backup has never run: the first run — {depot2} backup --drive --now",
    "backup.w_old_err": "⚠ the depot's backup has not run for {h} h: {reason} ({depot2} backup --status)",
    "backup.w_hung": "⚠ the depot's backup has not run for {h} h: the background run did not finish (log {log})",
    "backup.check_crashed": "⚠ the depot's backup: the check crashed: {kind}: {error}",
    "backup.push_check_crashed": "⚠ the depot's push: the check crashed: {kind}: {error}",
    "backup.started": "· the depot's backup: the last one {h} h ago, started in the background ({depot2} backup --status)",
    "backup.not_started": "⚠ the depot's backup did not start: {reason}",
    "backup.r_snapshot": "snapshot: {name}, {mb} MB, the state lock held {held} s (waited {waited} s)",
    "backup.r_deleted": "retention: deleted {name}",
    "backup.r_start": "backup {dry}{root} → {dest} (crypt {crypt}:)",
    "backup.r_dry": "(dry run) ",
    "backup.r_keys": "keys: 2 pass entries read (never shown)",
    "backup.r_folder": "folder: {files} files, {archives} archives",
    "backup.r_archive": "archive: {name}, {size} bytes, sha256 {sha}",
    "backup.r_uploaded": "uploaded and verified: lsjson size {size}, cryptcheck ok",
    "backup.r_retention_failed": "retention FAILED: {reason} {detail}",
    "backup.r_ok": "ok in {s} s",
    "backup.r_would_write": "would write: {name} (the state is {mb} MB before gzip)",
    "backup.r_would_upload": (
        "would upload: rclone copyto --immutable <tmp>/{name} {crypt}:{name}, then lsjson + cryptcheck"
    ),
    "backup.r_would_keep": "retention would keep {keep} and delete {drop}{names}",
    "backup.r_would_delete": "\n  delete {name}",
    "backup.r_dry_done": "dry run: nothing written, uploaded or deleted",
    "backup.v_download": "download: {name} ({size} bytes) → {tmp}",
    "backup.v_verified": "verified: {name}, sha256 {sha}{same}",
    "backup.v_same": " (= the upload's)",
    "backup.v_entries": "  {n} entries under {top}/; git fsck --full ok; {commits} commits; HEAD {head}",
    "backup.v_failed": "VERIFY FAILED ({step}): {reason}{detail}",
    "backup.v_removed": "temp copy removed: {tmp}",
    "backup.st_drive_on": "drive: on (backup.drive true): daily, started by any depot2 command",
    "backup.st_drive_off": (
        "drive: off (backup.drive false): only by hand, {depot2} backup --drive [--now|--dry-run|--verify]"
    ),
    "backup.st_of": "backup of {root} → {remote}{folder}/ (crypt {crypt}:, names and contents encrypted)",
    "backup.st_keys": "keys: pass {password}, {salt} (never shown)",
    "backup.st_last": "last success: {at} ({h} h ago): {archive}, {size} bytes, sha256 {sha}, {s} s",
    "backup.st_next_due": "next: due: the next depot2 command starts it in the background",
    "backup.st_next_in": "next: in {h} h, started by any depot2 command",
    "backup.st_never_on": (
        "last success: never. The first run is a person's: {depot2} backup --drive --now (no background run "
        "starts before it)"
    ),
    "backup.st_never": "last success: never",
    "backup.st_retention": "retention: kept {kept}, deleted {deleted}",
    "backup.st_retention_failed": "retention: FAILED: {error}",
    "backup.st_verify": "last verify: {at}, ok: {archive}, {n} entries, {commits} commits",
    "backup.st_verify_failed": "last verify: {at}, FAILED: {reason}",
    "backup.drive_only": (
        "error: {flag} is for Drive: {depot2} backup --drive {flags} (the git push: {depot2} backup --push)"
    ),
    "backup.auto_alone": "error: --auto goes with --push or --drive",
    "backup.busy_auto": "another backup run holds {lock}: nothing to do",
    "backup.busy_run": "error: a backup is running already ({lock}); see {depot2} backup --status",
    # === the merge queue, its worktrees and trials, principles, marks ===
    # --- the marks by the principles (marks.py) ---
    "marks.hand": "by hand",
    "marks.mark.ok": "ok",
    "marks.mark.na": "n/a",
    "marks.mark.bad": "violated",
    "marks.unchecked": "not checked",
    "marks.section": "Principles check",
    "marks.format": "`- 20: ok — how it is done`, `- 26: n/a`, `- 4: violated — what; instead …`",
    "marks.legend": (
        "Marks by the principles (`{depot2} tracks car check <car>`): priority 1 is the gates (a line for "
        "each, none «violated»: else `stack post` and `merge add` refuse); priority 2 is the car's score: "
        "ok +1, n/a 0, violated -1; no line — «not checked». The source: the section «{section}» of the "
        "PR's body; under `gates.principles_by: check` priority 1 counts a fresh checker's marks (the "
        "stage «check»), shown beside the author's; a mark by hand (--why) is the owner's word."
    ),
    "marks.gate_missing": "no line — {labels}",
    "marks.gate_bad": "violated — {labels}",
    "marks.gate_222": "violated in the memory search «222» — {ids}",
    "marks.m222_head": "222 — contradictions and known mistakes",
    "marks.m222_searched": "searched: {queries}",
    "marks.m222_none": "- no findings",
    "marks.gate_passed": "gates passed",
    "marks.gate_failed": "gates not passed: {parts}",
    "marks.score": "score {score} of {max}",
    "marks.score_bare": "{score} of {max}",
    "marks.score_counts": " (ok {ok} · n/a {na} · violated {bad})",
    "marks.score_unchecked": "; not checked: {labels}",
    "marks.score_unchecked_n": ", {n} not checked",
    "marks.text_not_needed": "no principles needed (the third check is empty: `{depot2} principles checks`)",
    "marks.text_not_read": (
        "not checked: no lines by the principles (the section «{section}» in the PR; `{depot2} tracks car check`)"
    ),
    "marks.cell_not_needed": "not needed (the third check is empty)",
    "marks.md_heading": "## {ref}: the marks by the principles",
    "marks.md_empty": "The third check is empty: no principle has `check: true` (`{depot2} principles checks`).",
    "marks.md_gates_passed": "Gates (priority 1): passed.",
    "marks.md_gates_failed": "Gates (priority 1): not passed: {parts}.",
    "marks.md_score": "Score (priority 2): {score}.",
    "marks.md_hand": "by hand: {labels}",
    "marks.md_sources": "From: {sources}.",
    "marks.md_no_marks": "no marks",
    "marks.md_header": "| Principle | Priority | Mark | Line | From |",
    "marks.md_priority_1": "1 — gates",
    "marks.md_priority_2": "2 — score",
    "marks.title": "Marks by the principles",
    "marks.kind_gate": "gates",
    "marks.kind_score": "score",
    "marks.holder_none": (
        "{ref}: marks by the principles go on a track's car or a live stack object (tr-NNNN:N, st-NNNN)"
    ),
    "marks.pr_unread": "PR #{n} not read: {error}",
    "marks.read_error": "principles: {error}; the marks stay as they were",
    "marks.read_no_section": "principles: PR #{pr} has no section «{section}» ({format})",
    "marks.read_lines": (
        "principles: PR #{pr}, the section «{section}» — {n} lines (ok {ok} · n/a {na} · violated {bad})"
    ),
    "marks.read_junk": "  line {no} not read: «{line}» ({format})",
    "marks.read_repeats": "  a number twice: {labels} — the worse mark counts",
    "marks.read_unknown": "  not in the third check: {labels}",
    "marks.read_hand_kept": "  the marks by hand beat the PR's lines: {labels}",
    "marks.gate_check_stage": "the stage «{check}» first",
    "marks.gate_no_check": "no check yet (a fresh agent: {depot2} agents start REF --role check)",
    "marks.gate_check_unread": "the check {id} not compared with the PR now: {error}",
    "marks.gate_stale": "the check {id} is stale: the PR's own changes moved ({head} → {now})",
    "marks.by_check": " (the check {id})",
    "marks.cell_hand": ", by hand: {labels}",
    "marks.check_none": "Check: none yet (the stage «{check}», a fresh agent).",
    "marks.check_state_stale": "stale",
    "marks.check_state_counts": "it counts for priority 1",
    "marks.check_state_beside": "beside the author's (gates.principles_by: author)",
    "marks.check_line": "Check: {id}, {at}, PR #{pr} at {head} — {state}.",
    "marks.md_by_check": (
        "Priority 1 counts the checker's marks (gates.principles_by: check); the author's lines give the score."
    ),
    "marks.md_by_author": (
        "Priority 1 counts the author's lines (gates.principles_by: author); the checker's are shown beside."
    ),
    "marks.md_header_two": "| Principle | Priority | Author | Checker | Counted | ≠ |",
    "marks.md_differ": "Differ (≠): {labels}.",
    "marks.line_two": " · author {author} · checker {checker}",
    "checks.diff_unread": "gh pr diff {n}: {error}",
    "checks.not_check_run": "{id} is a run of the role «{role}» on {car}, not the check of {ref}",
    "checks.no_run": "{id} has no run attached: {cmd} first (the depot checks the run is new to the car)",
    "checks.worked_self": "{id} itself worked on {car} as «{role}»",
    "checks.run_worked": "its run {run} worked on {car} as «{role}» ({id})",
    "checks.started_before": "{id} was started before the car came to the check ({at}): a new check is a new agent's",
    "checks.start_unread": "PR #{pr}: its head and changes not read ({error}); they are read when the marks are filed",
    "checks.start_head": (
        "Check PR #{pr} ({repo}), head {head}: its own changes against its base, by the brief and the principles below."
    ),
    "checks.start_diff": (
        "The changes: `{cmd}` (a new commit with code makes the check stale; the base merged in does not)."
    ),
    "checks.start_no_brief": "The car has no brief: the PR's title and body say what it is for.",
    "checks.start_carries": (
        "A locomotive: it pulls {cars}; a heading that names a car, with a section of its own, gives that car "
        "its marks, else the file's section is every car's."
    ),
    "checks.start_fix": (
        "A second check, by the fix: {id} checked {head}; since then the PR's own changes differ in {n} files (the base "
        "merged in is left out). The fix: `{cmd}`"
    ),
    "checks.start_no_fix": "A second check: the PR's own changes are the ones {id} checked at {head}.",
    "checks.start_due": (
        "Judge anew: {due}; and every other principle the fix touches, new files included. The marks left out of your "
        "file stand as {id} gave them. A big fix, or a doubt: judge them all."
    ),
    "checks.due": (
        "the check goes on from {id} ({head}), and these are judged anew, so the file needs a line for each: {what} — "
        "nothing filed"
    ),
    "checks.due_bad": "it was violated",
    "checks.due_unnamed": "its line names no file of the PR",
    "checks.due_any": "one principle at least that the fix touches",
    "checks.stood": "they stand from {id} ({head}), the fix does not touch them: {labels}",
    "checks.start_author": (
        "The author's lines (the PR's «{section}», {n}): shown beside yours; yours count for the gates."
    ),
    "checks.start_principles": "The third check (`{depot2} principles checks`):",
    "checks.start_file": "File your marks: {cmd} — FILE has a section «{section}», a line per principle: {format}",
    "checks.start_222": (
        "Step 222: search the memory by the PR's substance (3-6 queries, the check's rules above) and file a sub-section "
        "«{queries}» in the same file, first line «searched: …»; «violated» in it stops the car like a gate."
    ),
    "checks.junk_222": (
        "the sub-section «{head}» has a line that is not «searched: …», «no findings» or «<hash>: ok|violated|n/a — …»: "
        "line {no}: {line}"
    ),
    "checks.no_222": (
        "the file has no sub-section «{head}» with its line «searched: …» (filed from {day} it is required)"
    ),
    "checks.start_fresh": (
        "A fresh check: read the changes, the brief and the principles; the builder's report and its run's "
        "files are not part of it."
    ),
    "checks.file_rides": (
        "{ref} rides {lead}: its marks come with its locomotive's check (tracks car check {lead} --agent …)"
    ),
    "checks.file_stage": "{ref} is on the stage «{stage}», not «{check}»: a check is filed at its stage",
    "checks.no_pr": "{ref} has no PR: nothing to check",
    "checks.not_fresh": "{id} may not check {ref}: {why}",
    "checks.no_section": "the file has no section «{section}» ({format})",
    "checks.stale_already": (
        "the check is stale already: the PR's own changes moved since {id} was given head {head}; the gates "
        "do not count it — a new check"
    ),
    "checks.stale_unread": "whether the check is stale was not read now ({error}): the gates read it",
    "checks.bind_unread": "PR #{pr}: its changes not read, and the check is bound to them — nothing filed ({error})",
    "checks.read_lines": "check {id}: the section — {n} lines (ok {ok} · n/a {na} · violated {bad})",
    "checks.back_why": "the check {id}: violated — {lines}",
    "checks.back": "{ref} → «{build}»: {why}",
    "checks.back_refused": "{ref} not moved back to the build: {error}",
    "checks.next_post": "the gates count the check: the acceptance next — {cmd}",
    # --- the depot's own scan of a PR's head at the stage «check» (headscan.py) ---
    "headscan.state.clean": "clean",
    "headscan.state.dirty": "dirty",
    "headscan.state.error": "error",
    "headscan.state_error": "error ({what})",
    "headscan.why.exit": "exit {code}",
    "headscan.why.unsaid": "it ended with neither CLEAN nor gates.scan_dirty (exit {code})",
    "headscan.why.timeout": "it took over gates.scan_timeout_s",
    "headscan.why.fetch_timeout": "the tree took over {s} s",
    "headscan.why.missing": "gates.scan is no executable file",
    "headscan.why.not_set": "gates.scan is not set: a scan command, or false to count the words",
    "headscan.why.fetch": "the head's tree was not read: {error}",
    "headscan.why.unknown": "unknown",
    "headscan.line": "Depot's scan: {state} — PR #{pr} at {head}, {at} ({by}){tail}.",
    "headscan.line_none": "Depot's scan: none yet (it runs as the car moves into the stage «{check}»).",
    "headscan.tail_counts": "; it counts for the DoD's scan",
    "headscan.tail_held": "; it holds the gates",
    "headscan.tail_beside": "; not counted: this car's scan goes by the words of stack post --scan",
    "headscan.look": "What it found is not recorded; look yourself: {cmd}",
    "headscan.links": "Links of the tree left out: {n} — it reads files and folders only.",
    "headscan.gate_none": "no depot's scan yet (the stage «{check}»)",
    "headscan.gate_unread": "the depot's scan cannot be compared with the PR now: {error}",
    "headscan.gate_stale": "the depot's scan is stale: the PR's own changes moved ({head} → {now})",
    "headscan.gate_dirty": "the depot's scan of {head} is dirty (what it found is not recorded; how to look: {cmd})",
    "headscan.gate_error": "the depot's scan of {head} failed: {what}",
    "headscan.cell": "depot's {state} at {head}",
    "headscan.cell_none": "depot's: none yet",
    "headscan.words": (
        "--scan «{words}» is not counted: the depot's own scan of the PR's head is (gates.principles_by: check)"
    ),
    "headscan.back_why": "the depot's scan of {head}: dirty",
    "in.marks.m222": r"222",
    "in.marks.m222_searched": r"searched|queries",
    "in.marks.m222_none": r"no\s+findings|nothing\s+found",
    "in.marks.section": r"principles?\s+check",
    "in.marks.sublabel": r"priority|gates?|score",
    "in.marks.principle": r"principle",
    "in.marks.suffix_a": r"a",
    "in.marks.ok": r"ok",
    "in.marks.na": r"n/a|na",
    "in.marks.bad": r"bad|violated",
    # --- the principles (principles.py) ---
    "principles.section.core": "Priority 1 — the gates",
    "principles.section.mechanics": "Priority 2 — the car's score",
    "principles.section.work": "How we work",
    "principles.section.checks": "How we check",
    "principles.section.voice": "Voice and texts",
    "in.principles.section.core": r"core|basis|priority 1|gates",
    "in.principles.section.mechanics": r"mechanics|priority 2|score",
    "in.principles.section.work": r"work",
    "in.principles.section.checks": r"checks|check|how we check",
    "in.principles.section.voice": r"voice|texts",
    "principles.means.1": "a line for each, and none «violated» — else the car goes neither to acceptance nor to the merge",
    "principles.means.2": "ok +1, n/a 0, violated -1; no line — «not checked»",
    "principles.banner": (
        "> Rendered from the depot (`{depot2} principles render`); change it through `{depot2} principles` "
        "(add, set, replace, drop), not by hand: between renders the file is read-only."
    ),
    "principles.banner_words": "Rendered from the depot",
    "in.principles.banner": r"Rendered from the depot",
    "principles.default_head": "# Project principles",
    "in.principles.owner": r"\bowner\b",
    "principles.check1_title": "The owner's words",
    "principles.check1_text": (
        "what the owner said, verbatim and dated; the owner's later answers and the dated "
        "amendments in the head beat the rest of the sketch."
    ),
    "principles.check2_title": "«Check against the code»",
    "principles.check2_text": "what the code does now, on origin/main and with file:line; not from memory, not from an old brief.",
    "in.principles.frame": r"check",
    "in.principles.third_check": r"third check",
    "principles.status.active": "active",
    "principles.status.replaced": "replaced",
    "principles.status.dropped": "dropped",
    "principles.title": "Design principles",
    "principles.import_lossy": "the import would lose lines, nothing written: {lost}",
    "principles.md_header": "| Principle | Section | Date | The owner's words | Subs | Status |",
    "principles.md_empty": "| (empty: `{depot2} principles import FILE`) | | | | | |",
    "principles.md_footer": (
        "Active: {n} of {of}{first}; ③ — in the third check (`{depot2} principles checks`). The file: "
        "{file} — rendered from the depot (`{depot2} principles render`), changed through "
        "`{depot2} principles add|set|replace|drop`."
    ),
    "principles.md_first": "; the first {n} shown",
    "principles.md_no_file": "none yet",
    "principles.show_heading": "# {id} — principle {label} ({status})",
    "principles.show_fields": "- section: {section}; order in the section: {order}; date: {date}{check}",
    "principles.show_check": "; ③ in the third check: {mark}",
    "principles.show_words": "- the owner's words:",
    "principles.field.by": "replaced by",
    "principles.field.replaces": "replaces",
    "principles.field.reason": "reason",
    "principles.field.links": "links",
    "principles.field.source_ref": "from",
    "principles.field.notes": "notes",
    "principles.check3_text": (
        "a line for each principle below: {format} — how it is done, «n/a», or «violated» with "
        "what instead; the depot reads these lines from the PR's body and gives the car its marks."
    ),
    "principles.checks_heading": "## The three checks (`{depot2} principles checks`)",
    "principles.checks_intro": (
        "Every sketch, brief, PR and team round goes through three checks; the principles of "
        "priority 1 are gates, the others give the car its score."
    ),
    "principles.checks_third": "3. **{title}** — a line for each principle: {format}.",
    "principles.checks_none": "     - (none: `{depot2} principles set pc-… --check yes`)",
    "principles.checks_where": (
        "In the brief — the sections «Check against the code» and «{section}» (the DoR gate, its "
        "item `checks`). In the PR's body — the section «{section}», a line for each principle "
        "above: the depot reads it at `stack post` and `merge add` (the DoD gate, its item "
        "`principles`) and gives the car its marks — the gates and the score "
        "(`{depot2} tracks car check <car>`)."
    ),
    "principles.round_none": "none",
    "principles.round_no_checks": "no principle has check: true",
    "principles.round_line": (
        "The three checks (`{depot2} principles checks`): (1) the owner's words, (2) «Check against "
        "the code», (3) the principles check — {third}. Check the round's topic against them and "
        "against the principles below; name a violation plainly, with what instead."
    ),
    "principles.check_mark.1": "gates",
    "principles.check_mark.2": "score",
    "principles.diff_line": "line {n}: was {was}, the render has {got}",
    "principles.diff_eof": "the end of the file",
    "principles.parse_blank": "{name}:{no}: a blank line right after a section's heading — the render never makes one",
    "principles.parse_junk": (
        "{name}:{no}: the line is no principle («N. **…**»), no sub («   - …») and no section («## …»): «{line}»"
    ),
    "principles.owner_said": "(owner {words})",
    "principles.err.section": "{id}: section must be one of {sections}",
    "principles.err.title_or_text": "{id}: a principle needs a title or a text",
    "principles.err.one_line": "{id}: {field} is one line (its subs are --sub)",
    "principles.err.sub_line": "{id}: a sub is one line of text",
    "principles.err.word": "{id}: a word is {{date, text}}",
    "principles.err.check": "{id}: check is yes or no",
    "principles.err.gap": "{id}: gap is a number of blank lines >= 0",
    "principles.err.replaced_by": "{id}: replaced by whom (--by pc-…)",
    "principles.err.exists": "{id} is there already (a number is never reused)",
    "principles.err.not_active": "{id} is {status}: only an active principle changes",
    "principles.err.no_field": "principles have no field {field}",
    "principles.err.replace_itself": "{id} cannot replace itself",
    "principles.err.is_status": "{id} is {status}",
    "principles.err.drop_reason": "drop needs --reason",
    "principles.err.head_empty": "the head's text is empty: --text «…»",
    "principles.err.head_section": "the head cannot hold a section («## …»): the sections come from the principles",
    "principles.err.head_banner": "the banner «{banner}» is the render's own: leave it out of --text",
    "principles.err.head_same": "the head is that already: nothing to set",
    "principles.err.imported": "{path} was imported already ({ts})",
    "principles.err.no_file": "no such file: {path}",
    "principles.err.in_depot": "{id} is in the depot already: nothing imported",
    "principles.err.no_target": "no PRINCIPLES.md yet: `{depot2} principles import FILE` first, or `render --out PATH`",
    "principles.err.section_code": "section must be one of {sections}",
    "principles.err.sub_range": "{id} has subs 1..{last}, not {n}",
    # --- the merge queue's worktrees (mergewt.py) ---
    "mergewt.no_reason": "no reason",
    "mergewt.text_removed": "worktree removed ({size})",
    "mergewt.text_kept": "worktree kept: {reason}",
    "mergewt.line_removed": "worktree {path} removed: {size} freed (the branch {branch} stays)",
    "mergewt.line_kept": "worktree {path} kept: {reason}",
    "mergewt.busy_queue": "in the merge queue: {id} #{pr} ({status})",
    "mergewt.busy_slot": "on a line: {id}",
    "mergewt.no_dir": "no directory",
    "mergewt.not_a_worktree": "not a worktree of {clone}",
    "mergewt.on_branch": "on the branch {cur}, not on {branch}",
    "mergewt.on_detached": "on a detached HEAD, not on {branch}",
    "mergewt.locked": "locked (git worktree lock: {reason})",
    "mergewt.status_failed": "git status did not answer: {error}",
    "mergewt.dirty": "dirty: {lines}{more}",
    "mergewt.dirty_more": " … {n} more",
    "mergewt.no_head": "no HEAD",
    "mergewt.forced": "; with --force: git refused it for its submodules alone, and nothing in them is only here",
    "mergewt.not_forced": "no --force: {why}",
    "mergewt.sub_only_here": "commits none of its submodule's remotes has: {subs}",
    "mergewt.sub_failed": "its submodules could not be looked at: {error}",
    "mergewt.head_not_in": "HEAD {head} is not in {main} (commits beyond it: {n})",
    "mergewt.fetch_failed": "git fetch in {clone} failed ({error}): {main} is old — fewer removed, never more",
    "mergewt.detached": "a detached HEAD, not a branch",
    "mergewt.dir_not_branch": "on the branch {branch}, but the directory is {name}",
    "mergewt.pr_open": "PR #{n} is open",
    "mergewt.not_merged": "the branch is not merged ({why})",
    "mergewt.closed_unmerged": "PR #{n} closed without a merge",
    "mergewt.no_pr": "no PR",
    "mergewt.pr_merged": "PR #{n} merged; {size}",
    "mergewt.prune_head": "merge prune-worktrees{dry}: {root} — {n} directories ({wts} worktrees of {clone}), {main} {sha}",
    "mergewt.prune_dry": " --dry-run (nothing touched)",
    "mergewt.prune_removed_dry": "would remove ({n}, {size} to free):",
    "mergewt.prune_removed_real": "removed ({n}, {size} freed):",
    "mergewt.prune_kept": "kept ({n}):",
    "mergewt.prune_total_dry": "in all: would remove {n}, kept {kept}, {size} to free",
    "mergewt.prune_total_real": "in all: removed {n}, kept {kept}, {size} freed",
    "mergewt.list_failed": "git worktree list in {clone}: {error}",
    "mergewt.remove_failed": "git worktree remove: {error}",
    # --- the merge queue's trials (mergetrials.py) ---
    "mergetrials.line_conflict": (
        "{head}: #{n}: conflict {conflicts} — its own turn stops there unless that is resolved first ({reason})"
    ),
    "mergetrials.brief_pushed": "#{n} — {branch} {sha} on top of {on} (CI on {branch})",
    "mergetrials.brief_same": "#{n} — the head {sha} has {on} already: it is the trial",
    "mergetrials.brief.stop": "the trial stopped",
    "mergetrials.brief.golden": "the trial is not pushed (the golden files are retaken at its own turn)",
    "mergetrials.brief.blocked": "the trial is not built",
    "mergetrials.brief.failed": "the trial failed",
    "mergetrials.cell_pushed": "trial {branch} {sha}",
    "mergetrials.cell_riding": "the full run: trial {branch} {sha}",
    "mergetrials.cell_same": "trial = the head",
    "mergetrials.cell_conflict": "trial: conflict {conflicts}",
    "mergetrials.cell.stop": "the trial stopped",
    "mergetrials.cell.golden": "trial: the golden files at its own turn",
    "mergetrials.cell.blocked": "the trial is not built",
    "mergetrials.cell.failed": "the trial failed",
    "mergetrials.cell_other": "trial: {status}",
    "mergetrials.presync_error": "trials: {type}: {error} (the ride goes on)",
    "mergetrials.no_branch": "no {remote}/{branch}",
    "mergetrials.merged_already": "PR #{n} is merged on GitHub already",
    "mergetrials.golden": "{file} takes main's side and is re-recorded at its turn: the trial is not pushed",
    "mergetrials.on_github": "{sha} on GitHub (the branch moved)",
    "mergetrials.not_on_github": "not on GitHub",
    "mergetrials.own_moved": "no trial of #{n}: {remote}/{branch} is {where}, not the head {head} its CI tested",
    "mergetrials.own_no_head": "no trial of #{n}: its head {head} is not in {repo}",
    "mergetrials.own_same_tree": (
        "trial {name} ({sha}, built while the one ahead rode) has the tree of #{n}'s head {head} ({tree}): its "
        "run is the full run of that tree, nothing pushed again"
    ),
    "mergetrials.own_not_pushed": (
        "the trial {name} of #{n}'s head {head} is not pushed ({why}): no merge without the full run of its tree"
    ),
    "mergetrials.with_push_failed": (
        "trial {name} of #{n}'s head {head} not pushed with {branch} ({why}): the CI step pushes it after its own CI"
    ),
    "mergetrials.lead_what": "the run of its trial {branch} @ {sha}",
    "mergetrials.lead_unread": "{what}: not read ({error}): the push of {branch} goes",
    "mergetrials.lead_goes": (
        "{what} {doing}: the push of {branch} goes (its CI finds that run and takes the tree mark it writes)"
    ),
    "mergetrials.lead_timeout": "{what} is not testing after {s} s (merge.trial_lead_s): the push of {branch} goes",
    "mergetrials.run_done": "is done ({conclusion})",
    "mergetrials.run_testing": "is testing (job «{job}»)",
    "mergetrials.run_testing_past": "is testing (job «{job}», past «{step}»)",
    "mergetrials.discarded": "trial {branch} of #{n} thrown away: {why}{kept}",
    "mergetrials.discarded_kept": " (its branch not deleted: {error})",
    "mergetrials.swept": "trial {name} deleted",
    "mergetrials.swept_failed": "trial {name}: not deleted ({error})",
    "mergetrials.wait_run": (
        "{what} still goes: the push of {branch} ({head}, the same tree) waits for it, one run of a tree at a time"
    ),
    "mergetrials.wait_run_lead": "{what} still goes: the push of {branch} ({head}, the same tree) waits until it tests (merge.trial_run_lead)",
    "mergetrials.wait_run_green": "{what}: green, {branch} is pushed now",
    "mergetrials.anew_with_push": ": its head goes to its trial with the push, before it",
    "mergetrials.anew_at_ci": ": the CI step pushes its head as its trial",
    "mergetrials.tree_is_trial": (
        "the tree of {head} ({tree}) is the trial {branch}'s ({sha}): its run there is the full run of it, "
        "waited for at the CI step"
    ),
    "mergetrials.tree_is_head": "the tree of {head} ({tree}) is its trial's, which was its head (nothing pushed){anew}",
    "mergetrials.tree_other": "the tree of {head} ({tree}) is not the trial {branch}'s ({trial_tree}): CI anew{anew}",
    "mergetrials.line_head": "trial {name} (#{n} on {on})",
    "mergetrials.line_auto": "; the queue resolved: {auto}",
    "mergetrials.line_riding_with_push": (
        "trial {name} (#{n} riding, its head on {on}): {sha} pushed before the push of {branch} (the same "
        "commits), tree {tree}: the full run of its tree on {name}, waited for before the merge"
    ),
    "mergetrials.line_riding": (
        "trial {name} (#{n} riding, its head on {on}): {sha} pushed as it is (GitHub has it), "
        "tree {tree}: the full run of its tree on {name}, waited for before the merge"
    ),
    "mergetrials.line_pushed": "{head}: {sha} pushed, tree {tree}: CI on {name}{auto}",
    "mergetrials.line_same": "{head}: its head {sha} has them already: the head is the trial (nothing pushed)",
    "mergetrials.line_other": "{head}: {status}: {reason}",
    "mergetrials.line.stop": "it would stop",
    "mergetrials.line.golden": "not pushed",
    "mergetrials.line.blocked": "not built",
    "mergetrials.line.failed": "failed",
    # --- the merge queue (merge.py) ---
    "merge.status.waiting": "waiting",
    "merge.status.riding": "riding",
    "merge.status.github": "waiting for GitHub",
    "merge.status.stopped": "stopped",
    "merge.status.merged": "merged",
    "merge.status.dropped": "dropped",
    "merge.step.sync": "pulling main in, the push",
    "merge.step.ci": "CI on the head and its trial",
    "merge.step.merge": "the merge and stack done",
    "merge.step.deploy": "CI/CD of main, the deploy, the site",
    "merge.step.smoke": "smoke",
    "merge.step.usage": "minutes and storage",
    "merge.where.slot": "line",
    "merge.where.post": "the post-stack",
    "merge.where.queue": "the queue",
    "merge.smoke.ok": "ok",
    "merge.smoke.skipped": "skipped",
    "merge.smoke.bad": "NOT ok",
    "merge.means": (
        "PRs on the owner's word (kept verbatim in the depot), one at a time, in the order added "
        "(`{depot2} merge`); a failure stops the queue until `merge resume` or `merge drop`; «waiting for "
        "GitHub» (the job did not start) is no stop"
    ),
    "merge.ci_no_run": "no run",
    "merge.ci_stuck": "the job «{job}» queued {min}+ min, no runner",
    "merge.ci_running": "running ({status})",
    "merge.ci_the_run": "the run",
    "merge.ci_not_started": "GitHub did not start the job {what}, the run {conclusion}",
    "merge.ci_failed_no_job": "the run {conclusion} (no job failed)",
    "merge.fb_what.ci": "CI",
    "merge.fb_what.cd": "the deploy",
    "merge.fb_waits.ci": "CI waits for",
    "merge.fb_waits.cd": "the deploy waits for",
    "merge.fb_reason": "{main} is offline: {what} → {spare} (the run {run} cancelled, the failed ones rerun)",
    "merge.fb_var_refused": (
        "{var}: {main} is offline, «{job}» waited {waited}+ min; setting {var} to {to} failed ({error}): {waits} {main}"
    ),
    "merge.fb_cancel_refused": (
        "{var}: {main} is offline, «{job}» waited {waited}+ min; cancelling the run {run} "
        "failed ({error}), {waits} {main}"
    ),
    "merge.fb_switched": (
        "{var}: {main} is offline, «{job}» waited {waited}+ min → {what} on {spare} (the run {run}: "
        "cancelled, the failed ones rerun)"
    ),
    "merge.fb_back": "{var} is {back_to} again ({at})",
    "merge.fb_back_error": "{var} NOT set back ({error}): set it back by hand `{cmd}`",
    "merge.fb_back_later": "{var} is {to} for now: back to {back_to} once the run is over (`merge run`)",
    "merge.smoke_timeout": "did not finish in time",
    "merge.why_arrived": "rolled out: #{pr}, {outcome}",
    "merge.deploy_passed": "the deploy passed",
    "merge.why_arrived_next": "rolled out with the next one: #{pr} ({id})",
    "merge.by_hand_merged": "merge run ({id}, merged by hand)",
    "merge.arrived_by_hand": "{car}: {was} → {now} (merged by hand {at}, with #{pr})",
    "merge.done_reason": "merged #{pr} as {sha} ({id}; the owner's word: «{word}»)",
    "merge.car_merged": "{car} → merged ({reason})",
    "in.merge.log_merged": r"→ merged",
    "merge.plan_entry": "{i}. {id} PR #{pr} {title} ({branch}) — {status}{step}; the owner's word: «{word}»",
    "merge.conflict_with": "with {other} in {file}",
    "merge.conflict_n": "#{n}: conflict {conflicts}",
    "merge.sub_synced": (
        "the submodule {path} lagged its index ({head}, the index {want}): brought to it, git -C {wt} "
        "submodule update -- {path}"
    ),
    "merge.sub_lags_check": (
        "the submodule {path} lags its index ({head}, the index {want}): the run brings it to it "
        "(git submodule update -- {path}) — no edit"
    ),
    "merge.sub_update_failed": "the submodule {path}: git -C {wt} submodule update -- {path} failed: {err}",
    "merge.sub_staged": (
        "the index records another commit for the submodule {path} than HEAD: commit it or unstage it "
        "(git -C {wt} reset -q -- {path})"
    ),
    "merge.sub_edits": "edits inside the submodule {path}: git -C {wt}/{path} status",
    "merge.sub_unknown": (
        "the submodule {path} has no commit {want}, the one its index records: git -C {wt}/{path} "
        "fetch, then the queue again"
    ),
    "merge.sub_own": (
        "the submodule {path} is on {head}, not behind the index's {want}: commits of its own — git -C "
        "{wt}/{path} log {want}..{head}"
    ),
    "merge.plan_car_merged": " ({car} → merged)",
    "merge.plan_parked_merged": "car {car} → merged",
    "merge.no_word": (
        "a merge only on the owner's word: --word «the words» (verbatim); without them no PR goes into the queue"
    ),
    "merge.dod_principles": "principles, gates: {unmet}",
    "merge.dod_scan": "scan: {why}",
    "merge.forced": "{id}: gates passed with --force ({why}): {gates}",
    "merge.why_queued": "the owner's word: «{word}» ({id}){force}",
    "merge.st_status": "in the merge queue ({id})",
    "merge.why_dropped": "taken out of the merge queue: {reason}",
    "merge.ensure_cmd": "`{depot2} merge run --ensure`",
    "merge.stopped_at": "stopped at #{pr}",
    "merge.resume_or_drop": "`{depot2} merge resume {pr}` or `{depot2} merge drop {pr} --reason …`",
    "merge.runner_working": "working (pid {pid})",
    "merge.runner_idle_empty": "not running, the queue is empty",
    "merge.runner_idle": "not riding, {n} in the queue{why} — {how}",
    "merge.ensure_riding": "the merge queue's runner rides already (pid {pid}): no second one",
    "merge.ensure_empty": "the merge queue is empty: nothing to ride",
    "merge.ensure_stopped": "the merge queue is stopped at {id} #{pr}: {reason} — no runner started",
    "merge.ensure_after_fix": '  once fixed: {depot2} merge resume {pr}; or: {depot2} merge drop {pr} --reason "…"',
    "merge.ensure_start": "the runner is not riding{was}, {n} in the queue: starting it",
    "merge.ensure_stale_lock": " (the lock had pid {pid}, it is free)",
    "merge.ensure_started": "the runner rides (pid {pid}); its log: {log}",
    "merge.ensure_exited": "the runner (pid {pid}) exited at once, code {code}; its log: {log}",
    "merge.ensure_no_lock": "the runner started (pid {pid}) but has not taken the lock yet; its log: {log}",
    "merge.cell_from_step": " (from the step «{step}»)",
    "merge.cell_riding": "riding: {step} (since {since}, {age})",
    "merge.cell_merged_sha": " · merged {sha}",
    "merge.cell_head": " · the head {sha}",
    "merge.cell_github": "waiting for GitHub (the step «{step}»): {reason} (since {since}, {age}; reruns {reruns}){status}",
    "merge.cell_stopped": "stopped (the step «{step}», {at}): {reason} — `merge resume {pr}` or `merge drop {pr}`",
    "merge.cell_handoff": "; the deploy — with the next merge ({reason}){arrived}",
    "merge.cell_handoff_arrived": "; rolled out with #{pr}",
    "merge.cell_merged": "merged {sha} ({at}){outcome}{handoff}{wt}",
    "merge.cell_dropped": "dropped: {reason}",
    "merge.outcome_deploy": "the deploy {job}, the site {site}",
    "merge.md_heading": "## The merge queue",
    "merge.md_header": "| # | PR | Branch | Stack object | State | The owner's word | Added | Stage |",
    "merge.md_empty": "| — | (empty) | | | | | | |",
    "merge.md_runner": "The runner: {runner}. {means}.",
    "merge.md_idle": "**{n} in the queue, the runner is not riding**{why} — {how}. {means}.",
    "merge.md_trials": "Trials (branches {prefix}<PR>, depth {depth}): {trials}.",
    "merge.md_last": "The last merge: {last}.",
    "merge.now": "now: {state}",
    "merge.stack_heading": "| **Queued — the merge queue, one at a time ({n})** | | | | | | | | | | |",
    "merge.stack_empty": "| — | merge | (empty) | | | | | | | | |",
    "merge.stack_row": "M{n}",
    "merge.stack_kind": "merge",
    "merge.legend": "The merge queue: {means}; the runner: {runner}{last}.",
    "merge.legend_last": "; the last merge: {last}",
    "merge.overview_last": "the last: #{pr} {sha}",
    "merge.overview_title": "The merge queue",
    "merge.report_entry": "#{pr} {title} — merged {sha} ({at}); the owner's word: «{word}»",
    "merge.report_deploy": "  the deploy: CI/CD {conclusion}, the deploy job {job}, the site {site}",
    "merge.report_stack": "  the stack: {line}",
    "merge.report_wt_removed": "  the worktree: removed, {size} freed",
    "merge.report_wt_kept": "  the worktree: kept — {reason}",
    "merge.report_after": "  after the merge: {line}",
    "merge.report_after_error": "  after the merge: not counted ({error})",
    "merge.report_heading": "## The merge queue: a report ({at})",
    "merge.report_none": "no PR merged by the queue yet",
    "merge.report_queue": "The queue: {counts}; the runner: {runner}.",
    "merge.report_queue_empty": "empty",
    "config.merge_mode": "merge.mode must be sync or bors (bors: the probe is the only gate, main fast-forwards to it)",
    "merge.no_clone": "no clone of the project at {clone}: the probe is built in it (merge.clone)",
    "merge.probe_golden": "the probe of #{n} needs a recorded file re-recorded (merge.auto.golden): not in merge.mode bors; the sync mode does it",
    "merge.probe_not_pushed": "the probe {name} of #{n}'s head {head} is not pushed ({why})",
    "merge.probe_pushed": "probe {name} @ {sha} = {what} + the PR's head {own} ({note}); the PR's branch is not touched",
    "merge.probe_run": "the full run of the probe of #{n} on {branch} @ {sha}",
    "merge.probe_pr_moved": "PR #{n}'s head moved: {sha}, not the {own} its probe holds: back to the probe's step",
    "merge.head_unchecked": (
        "PR #{n}'s head is {sha}, and the checked one is {want} (`merge add` read the check and the scan against it): "
        "a commit pushed after that does not ride. The new head goes in by its own gates: {depot2} merge drop {id} "
        "--reason «…», then {depot2} merge add {n} --word «…» (--at 1: first again)"
    ),
    "merge.head_unkept": (
        "{id} keeps no checked head of PR #{n} (added before the queue kept it), and only a checked head rides ({sha} "
        "is there now): {depot2} merge drop {id} --reason «…», then {depot2} merge add {n} --word «…» (--at 1: first "
        "again)"
    ),
    "merge.probe_stale": "{base} moved on ({sha}) past the probe's base: a new probe",
    "merge.ff_refused": "the push of the probe {sha} to {base} for #{n} was refused: {why}",
    "merge.ff_done": "{base} fast-forwarded to the probe {sha} (#{n})",
    "merge.closed_comment": "Merged by the merge queue: {base} was fast-forwarded to {sha}, the commit the full run tested.",
    "merge.ff_late_commit": "#{n}: {base} has the probe {sha}, but the PR's head is now {now}, not the {own} the probe held: the new commits are not merged, the PR stays open",
    "merge.plan_probe": "  probe: would merge {what} into {branch}'s head (main first, the head second) and push it to {name}; the PR's branch is not pushed; the full run of the probe is the gate ({note})",
    "merge.plan_ff": "  merge: git push {remote} <the probe's commit>:refs/heads/{base} (no force), then #{n} counts as merged; a PR head other than the tested one is a stop",
    "merge.close_failed": "#{n}: main has the probe {sha}, but the PR was not closed ({why})",
    "merge.full_run": "the full run of #{n}'s tree {tree} on its trial {branch} @ {sha}",
    "merge.no_entry": "no {id} in the merge queue",
    "merge.bad_entry": "a merge queue entry is mq-NNNN or a PR number, got {ref}",
    "merge.pr_not_queued": "PR #{n} is not in the merge queue",
    "merge.res_bad_file": (
        "the file is the conflicting path inside the repo (as `git diff --diff-filter=U` names it), got {file}"
    ),
    "merge.res_bad_blob": "{flag} is the full blob id (`git rev-parse :{stage}:{file}`), got {got}",
    "merge.res_no_file": "no such file: {path} (--from is the resolved file)",
    "merge.res_markers": "{path} still has conflict markers: a resolution is the resolved file",
    "merge.res_exists": (
        "a resolution for {file} ({ours} / {theirs}) is there already ({added}): --replace to change it"
    ),
    "merge.res_read_back": "the resolution did not read back: {path}",
    "merge.res_none": "no prepared resolution {name}",
    "merge.res_many": "{name} names {n} resolutions: give more of the key",
    "merge.net_who.network": "network",
    "merge.net_who.github": "GitHub",
    "merge.no_answer": "no answer in time",
    "merge.net_again": "{who}: {what} failed ({why}): again in {s} s{looked} ({i} of {n})",
    "merge.net_gave_up": "{what} failed {n} times, {s} s apart ({who}, transient): {why}",
    "merge.gh_not_json": "gh {cmd}: not JSON: {out}",
    "merge.lock_waits": (
        "the state's lock ({path}) is held by another depot2: the runner waits for it, up to {s} s (merge.lock_wait_s)"
    ),
    "merge.lock_free": "the state's lock is free after {s} s: the runner goes on",
    "merge.lock_left": (
        "the state's lock is still held after {s} s: the runner leaves; `{depot2} merge run --ensure` goes on "
        "from the same step"
    ),
    "merge.run_held": "another merge run holds the queue (pid {pid}): one runner at a time",
    "merge.run_stopped": "STOP: the merge queue is stopped at {id} #{pr}: {reason}",
    "merge.run_after_fix": '  after the fix: {depot2} merge resume {pr}; or: {depot2} merge drop {pr} --reason "…"',
    "merge.queue_empty": "the merge queue is empty",
    "merge.ride_start": "== #{pr} ({branch}){start}",
    "merge.ride_from": ", from {step}",
    "merge.github_left": (
        "waiting for GitHub since {since} ({reason}): the runner leaves {id} waiting; `{depot2} merge run` goes "
        "on, `{depot2} merge rerun {pr}` reruns its run"
    ),
    "merge.dropped_riding": "{id} was dropped from the merge queue while it rode: not merged here",
    "merge.runner_error": "the runner's error at the step {step}: {kind}: {why}",
    "merge.ride_done": "== done: #{pr}",
    "merge.trials_not_swept": "trials: not swept: {kind}: {why}",
    "merge.timeout": "timeout",
    "merge.exit": "exit {code}",
    "merge.stage_error": "stage: {why}",
    "merge.stage_none": "no stack object, no car: no stage to move",
    "merge.stage_in_stack": "{st} is still in the stack: its stage moves with its stack done",
    "merge.rode_out_with": "rode out with #{pr} ({id})",
    "merge.rode_out": "#{pr} ({id}) rode out with #{with_pr}",
    "merge.arrived_with": "{car}: {was} → {now} (with #{pr})",
    "merge.stage_by_hand_error": "stage: merged by hand: {kind}: {why}",
    "merge.stop_say": "STOP: {reason}",
    "merge.after_fix_anew": (
        '  the queue is stopped. A fix pushed to the branch is a new head: {depot2} merge drop {id} --reason "…", then '
        '{depot2} merge add {pr} --word "…" --at 1. Nothing pushed (a prepared resolution, a run to repeat): {depot2} '
        "merge resume {pr}"
    ),
    "merge.stop_after_fix": (
        '  the queue is stopped: after the fix `{depot2} merge resume {pr}`, or `{depot2} merge drop {pr} --reason "…"'
    ),
    "merge.pr_stopped": "#{pr} stopped",
    "merge.trials_not_discarded": "trials: not thrown away: {kind}: {why}",
    "merge.locked": "{st} is locked ({lock}: {condition}): a locked object does not merge",
    "merge.waits_for": "{ref} waits for {cars}: its PR is blocked, not ready to merge",
    "merge.pr_state": "PR #{n} is {state}",
    "merge.pr_draft": "PR #{n} is a draft",
    "merge.pr_base": "PR #{n} goes into {base}, not {want}",
    "merge.pr_branch": "PR #{n}'s branch is {branch}, the queue has {want}",
    "merge.in_already": "{what} is in {branch} already: its head stays",
    "merge.git_merge_failed": "git merge of {what} into {branch} failed: {why}",
    "merge.conflicts_left": "conflicts left: {files}",
    "merge.commit_failed": "the merge commit failed: {why}",
    "merge.adds_nothing": "{what} adds nothing to {branch}: its head stays",
    "merge.probe_message": "Merge {own} into {base}",
    "merge.nothing_to_merge": "#{n}: the PR adds nothing to {base}: nothing to merge, the PR stays open",
    "merge.merged_into": "merged {what} ({sha}) into {branch}",
    "merge.conflict_deleted": (
        "conflict in {file}: one side deleted it ({ours} / {theirs}): no prepared resolution covers that"
    ),
    "merge.res_body": "the prepared resolution {name}… for {file}: neither its text nor its file holds the bytes it was added with",
    "merge.res_other_file": "the prepared resolution {name}… is for {its}, not {file}",
    "merge.add_failed_res": "git add {file} failed after the resolution",
    "merge.no_snapshot_test": "no {test} beside the snapshot to update it with",
    "merge.theirs_failed": "git checkout --theirs {file} failed",
    "merge.no_resolution": (
        "no prepared resolution for {file} ({o} / {th}): {depot2} merge resolve add {file} --ours {ours} "
        "--theirs {theirs} --from <the resolved file>{why}"
    ),
    "merge.also": "; also: {more}",
    "merge.union_index": "git checkout-index failed: {why}",
    "merge.union_side": "a side has no such file (both added it, or one took it away)",
    "merge.union_merge_file": "git merge-file failed: {why}",
    "merge.union_not_whole": "a conflict's markers are not whole",
    "merge.union_changed": "both sides changed the common text at line {line}",
    "merge.union_utf8": "not UTF-8 text",
    "merge.union_markers": "its conflict markers were not all read ({n} of {of})",
    "merge.add_failed": "git add {file} failed",
    "merge.snapshot_red": "{file}: main's side, then `{cmd}` is red ({how}): {why}",
    "merge.generated_fails": "{file}: main's side, then `{cmd}` fails ({how}): {why}",
    "merge.no_scratch": "no throwaway worktree for the {what} at {sha}: {why}",
    "merge.ff_failed": "{branch}: the fast-forward to the merge {sha} failed: {why}",
    "merge.after_resolve_fails": "after the prepared resolution on {branch}, `{cmd}` fails ({how}): {why}",
    "merge.merged_already": "#{pr} is merged already ({sha}): the queue takes its merge commit",
    "merge.no_worktree": "no worktree {wt} (git -C {clone} worktree add {wt} {branch})",
    "merge.detached": "a detached HEAD",
    "merge.wt_on_other": "the worktree {wt} is on {on}, not {branch}",
    "merge.wt_dirty": "the worktree of {branch} is dirty: {files}{causes}",
    "merge.fetch_failed": "git fetch in {wt} failed: {why}",
    "merge.no_remote_branch": "no {ref}",
    "merge.head_on_github": "PR #{pr}'s head on GitHub is {shown}, {ref} is {sha}{looks}",
    "merge.looks_failed": " ({n} looks, {s} s apart, one call each; the last failed: {why})",
    "merge.ff_only_failed": "git merge --ff-only {ref} failed in {wt}",
    "merge.fast_forwarded": "{branch}: fast-forwarded to {ref} ({sha})",
    "merge.local_ahead": (
        "{branch}: the local head {head} is {n} commit(s) ahead of {ref} ({commits}): pushed, not waited for"
    ),
    "merge.diverged": "{branch} and {ref} have diverged ({head} / {sha})",
    "merge.empty_commit_failed": "the empty commit on {branch} failed: {why}",
    "merge.empty_commit": "an empty commit on its head: a fresh head for the merge",
    "merge.resolved_prepared": "resolved {file} from the prepared resolution",
    "merge.resolved_auto": "the queue resolved in the merge of {what} ({sha}) into {branch}: {how}",
    "merge.ci_anew": "{what}, CI anew",
    "merge.pushed_main": "pushed {what} ({sha}) into {branch}: {head}",
    "merge.pushed_local": "pushed the local head of {branch}: {head} ({note})",
    "merge.golden_own": "{branch} has a {file} of its own since {sha}: no re-record",
    "merge.golden_rerecord": "{branch}: main's {file} is in {head}: re-recorded on it: `{cmd}`",
    "merge.golden_failed": (
        "the re-record of {file} on {branch} @ {head} failed ({how}, {n} {name}): {why} — main's {file} is in "
        "the branch: re-record it, commit, push, then `{depot2} merge resume {pr}` (on the resume the queue "
        "tries it again while the branch has no {name} of its own)"
    ),
    "merge.golden_commit_failed": "the commit of the re-recorded {file} on {branch} failed",
    "merge.golden_pushed": "re-recorded {file} on the merge: {sha}, CI anew",
    "merge.golden_same": "the re-recorded {file} is main's: nothing to commit",
    "merge.push_failed": "git push of {branch} failed: {why}",
    "merge.the_pr_head": "the PR's head",
    "merge.no_run_after": "no {workflow} run for {branch} @ {sha} after {min} min",
    "merge.what_text": "{what}: {text}",
    "merge.the_timer": "the timer ({min} min)",
    "merge.not_done_after": "{what} still not done after {min} min",
    "merge.net_rerun_refused": "gh run rerun {run} --failed (the network failed it: «{hit}») refused: {why}",
    "merge.net_rerun": (
        "{what} failed only on the network («{hit}» in its failed log): gh run rerun {run} --failed ({i} of {n})"
    ),
    "merge.github_wait": "waiting for GitHub: {text}{status} (not a failure)",
    "merge.github_back": "GitHub is back: {reason}",
    "merge.rerun_refused": "gh run rerun {run} --failed ({why}) refused: {err}",
    "merge.rerun": "gh run rerun {run} --failed ({why}, {i} of {n})",
    "merge.fb_unreadable": "the runners unreadable ({why}): {what} waits for {main}",
    "merge.fb_none_online": "no {main} runner online, and no {spare} one either: {what} waits",
    "merge.fb_set_refused": "gh variable set {var} refused ({why}): {what} waits for {main}",
    "merge.fb_switch": (
        "no {main} runner online, «{job}» queued {min}+ min: {var} → {to} ({spare}), gh run cancel {run}, then "
        "rerun --failed"
    ),
    "merge.fb_cancel_say": "gh run cancel {run} refused: {why}",
    "merge.fb_cancel_why": "the cancel was refused",
    "merge.fb_attempt": "run {run}, attempt {attempt}: {result}",
    "merge.fb_rerun_why": "{what} to {to}",
    "merge.fb_back_refused": "gh variable set {var} refused ({why}): set it back by hand: {cmd}",
    "merge.fb_back_say": "{var} → {to} again ({why})",
    "merge.fb_limit": (
        "run {run}'s attempts on the spare: {n} (merge.fallback_attempts_max): its next one, {what}, waits for {main}"
    ),
    "merge.remote_not_head": "{ref} is {sha}, not the head {head}: back to the sync, which pushes it",
    "merge.ci_of": "CI of {branch} @ {head}",
    "merge.ci_green": "CI green on {branch} @ {head}",
    "merge.green": "{what}: green",
    "merge.no_tested_head": "#{n} has no tested head",
    "merge.head_moved": "PR #{n}'s head moved: {sha}, not the {head} CI tested",
    "merge.the_merge_of": "the merge of #{n}",
    "merge.merge_refused": "the merge of #{n} was refused: {why}",
    "merge.merged_no_commit": (
        "#{n} is merged, but GitHub did not show its merge commit: {looks} looks, {s} s apart, one call each; "
        "the last failed ({why})"
    ),
    "merge.no_merge_commit": "#{n}: no merge commit after the merge ({state})",
    "merge.merged_as": "#{n} merged as {sha}",
    "merge.exit_why": "exit {code}: {why}",
    "merge.not_json": "not JSON: {out}",
    "merge.look_failed": "#{n}: look {i} of {of} at {what} failed ({why}){again}",
    "merge.again_in": ": again in {s} s",
    "merge.the_merged_pr": "the merged PR",
    "merge.stuck_look": "gh pr merge {n}: {why} after a transient failure: the PR looked at again",
    "merge.looked_first": ", the PR looked at first",
    "merge.merged_after_all": "gh pr merge {n}: merged after all (the PR looked at)",
    "merge.stuck": (
        "the merge of #{n} is stuck on GitHub: «{why}» after a transient failure, after {done} fresh head(s) "
        "(merge.merge_nudges {most}): look at the PR on GitHub, then `{depot2} merge resume {n}`"
    ),
    "merge.nudge": (
        "GitHub holds the merge of #{n} @ {head} in progress («{why}» after a transient failure): a fresh head, "
        "then CI and the merge again ({i} of {most}, merge.merge_nudges)"
    ),
    "merge.link_failed": "no stack object by its branch: {why}",
    "merge.and": " and ",
    "merge.car_ref": "car {car}",
    "merge.linked": "#{pr} by its branch {branch} (its entry named none): {what}",
    "merge.done_locked": "{st} is locked ({lock}): stack done by hand once it is lifted",
    "merge.stack_done": "stack done {st} --car merged ({reason})",
    "merge.left_stack": "{st} left the stack already: no stack done",
    "merge.no_stack_object": "no stack object: no stack done",
    "merge.cicd_of": "CI/CD of {base} @ {sha} (#{n} merged)",
    "merge.deploy_say": "CI/CD {sha} {result}; #{n} deploy {deploy}; #{n} site {site}",
    "merge.site_answers": "after #{n}'s deploy the site answers {site}",
    "merge.smoke_no_deploy": "no deploy (deploy {deploy}): nothing new to see",
    "merge.smoke_off": "merge.smoke is off",
    "merge.smoke_skipped_say": "#{n} smoke skipped: {why}",
    "merge.smoke_say": "#{n} smoke: {summary}",
    "merge.smoke_failed": "smoke after #{n}'s deploy: {summary}",
    "merge.clone_not_ff": "the main clone {clone} is {how}: not fast-forwarded{causes}",
    "merge.clone_dirty": "dirty",
    "merge.clone_on": "on {branch}",
    "merge.clone_ff": "the main clone → {sha}",
    "merge.clone_no_ff": "the main clone {clone}: no fast-forward to {ref}",
    "merge.after_merge": "after the merge: {lines}{error}",
    "merge.nothing": "nothing",
    "merge.plan_title": "DRY RUN: the merge queue's plan (no push, no merge, the depot unchanged)",
    "merge.plan_runner": "runner: {runner}",
    "merge.plan_stopped": (
        "STOPPED at {id} #{pr}: {reason} — the runner rides nothing until `{depot2} merge resume {pr}` or "
        "`{depot2} merge drop {pr}`; below, the plan after that"
    ),
    "merge.plan_no_clone": "no main clone {clone} (merge.clone)",
    "merge.plan_fetch_failed": "warning: git fetch failed: the plan reads the refs as they were",
    "merge.plan_no_scratch": "could not make a throwaway worktree in {dir}",
    "merge.plan_trials": (
        "trials: the {n} PR(s) after the one riding are tried on top of it on {prefix}<PR> while it rides "
        "(merge.presync_depth); a stop of it throws them away; the one riding has its own: a PR merges only when "
        "the full run of its tree is green"
    ),
    "merge.plan_pr": "  PR: {state}{draft}, head {head}, into {base}",
    "merge.plan_draft": ", draft",
    "merge.plan_stack": "  stack: {st} ({where}){car}{lock}",
    "merge.plan_stack_car": ", car {car}",
    "merge.plan_stack_lock": ", LOCKED {lock}: {condition}",
    "merge.plan_stack_parked": "  stack: no object; car {car} (parked)",
    "merge.plan_stack_left": "  stack: {st} has left the stack",
    "merge.plan_stack_none": "  stack: no object",
    "merge.plan_gate_stop": "  STOP at the gate: {reason}",
    "merge.plan_merged_already": "  merged already as {sha}: the runner goes on with the deploy, smoke and usage",
    "merge.plan_merged_github": "  merged on GitHub already ({sha}): the runner takes its merge commit",
    "merge.plan_wt_none": "  worktree: none at {wt} — the real run stops here",
    "merge.plan_behind": "behind {ref} (fast-forward)",
    "merge.plan_ahead": "{head} ahead of {ref} by {n} commit(s): the real run pushes it",
    "merge.plan_diverged": "diverged from {ref} ({head} / {sha}) — the real run stops here",
    "merge.plan_wt": "  worktree: {wt}, on {on}, {state}, {rel}",
    "merge.plan_dirty": "DIRTY — the real run stops here",
    "merge.plan_clean": "clean",
    "merge.plan_nothing_to_try": "  no {ref} to try",
    "merge.plan_stop": "  STOP: {reason}",
    "merge.plan_failure_stops": (
        "  (a failure stops the queue: the PRs after it would not ride; below, without this PR)"
    ),
    "merge.plan_ci": "CI on {head}: {kind}{text}",
    "merge.plan_ci_kind.green": "green",
    "merge.plan_ci_kind.failed": "FAILED",
    "merge.plan_ci_kind.github": "waiting for GitHub",
    "merge.plan_ci_kind.pending": "running",
    "merge.plan_ci_kind.none": "no run",
    "merge.plan_sync": (
        "  sync: would merge {what} into {branch} with a merge commit{resolved}{auto}; git push "
        "{remote} {branch}; CI anew on the new head (now: {ci})"
    ),
    "merge.plan_resolved": "; resolved from the prepared resolutions: {files} (then merge.after_resolve)",
    "merge.plan_auto": "; the queue resolves by itself: {how}",
    "merge.plan_sync_local": ("  sync: {note}; the local head is not on GitHub: git push {remote} {branch}, CI on it"),
    "merge.plan_sync_none": "  sync: {note} — no push; {ci}",
    "merge.plan_merge": "  merge: gh pr merge {n} --merge --match-head-commit <the head CI tested>",
    "merge.plan_stack_done": "stack done {st} --car merged{car}",
    "merge.plan_after_cicd": "CI/CD of the merge commit on {base}, the deploy job, the site, smoke; the plugins' lines",
    "merge.plan_after": "  after: {what}",
    "merge.plan_sim_failed": "  (the simulated merge of #{n} into main failed: the next PRs are tried without it)",
    "merge.plan_simulated": "simulated merge of #{n}: {sha}",
    "merge.plan_trial_none": "none yet",
    "merge.plan_trial_own": (
        "  trial: {name} = its head after the sync: pushed with the sync's push and before it, which waits until "
        "its run tests (merge.trial_lead_s at most), or, when the sync pushes nothing, as it is at its CI step "
        "(GitHub has it); it merges only when the full run of its tree there is green, with "
        "its own CI; now: {now}"
    ),
    "merge.plan_trial": (
        "  trial: {name} = #{pr} + ({label}), built while {prev} rides (the merge as above, git push {remote} {name}; "
        "CI on it); {turn}; now: {now}"
    ),
    "merge.plan_trial_turn": (
        "at its turn it merges only when the full run of its tree is green (this trial's, when the tree is the "
        "same; else its head on {name} anew)"
    ),
    "merge.pr_of_many": "PR #{n} is the PR of {objs}: one object per PR (stack set … --pr)",
    "merge.branch_of_many": "{branch} is the branch of {objs}: one object per branch (stack set … --pr {n})",
    "merge.move_not_open": "{id} #{pr} is {status}: only a waiting or stopped entry moves",
    "merge.at_from_1": "--at is a place from 1",
    "merge.moved_log": "moved: place {was} → {now}",
    "merge.moved": "{id} #{pr}: place {was} → {now} in the merge queue",
    "merge.moved_note": (
        "note: ahead of it the runner holds what rides or waits for GitHub: place {n} is the first free"
    ),
    "merge.fb_note": "note: {var} is still {to} ({what}'s fallback, run {run}): once that run is over, {cmd}",
    "merge.reason_needed": "{cmd} needs --reason",
    "merge.handoff_not_merged": (
        "{id} #{pr} is not merged: a handoff is for a merged PR whose ride did not end (an open one waits, "
        "`{depot2} merge drop` takes it out)"
    ),
    "merge.handoff_not_open": "{id} #{pr} is {status}: only an open entry is handed off",
    "merge.handoff_riding": "note: the runner rides it now: it stops watching it at its next step",
    "merge.handoff_log": "handed off: its deploy rides with the next merge ({reason})",
    "merge.handoff_done": (
        "{id} #{pr} (merged as {sha}) is no longer watched: its deploy rides with the next merge; «{stage}» "
        "until that one arrives ({reason})"
    ),
    "merge.queued_already": "PR #{n} is in the merge queue already ({id}, {status})",
    "merge.obj_branch": "{st}'s branch is {branch}, PR #{n}'s is {pr_branch}",
    "merge.added_log": "added on the owner's word: «{word}»",
    "merge.added": "{id}: PR #{n} ({branch}) is in the merge queue, place {place}; the owner's word: «{word}»",
    "merge.holds_head": "only the checked head {head} rides: a commit pushed to the branch from now on stops the ride",
    "merge.status_car": " — car {car}",
    "merge.on_a_line": (
        "note: {st} is on a line: its agent must be done with {wt} before the ride (a dirty worktree stops it)"
    ),
    "merge.parked_marked": "no stack object: car {car} (parked) is marked merged after the merge",
    "merge.no_object_pr": "no stack object with PR #{n}: no stack done after the merge",
    "merge.no_worktree_yet": "warning: no worktree {wt} yet: the ride stops there",
    "merge.ride_hint": (
        "ride: {depot2} merge run (one runner; in the background) — dry run first: {depot2} merge run --dry-run"
    ),
    "merge.status_back": "{st}: its status is back: {status}",
    "merge.not_stopped": "the merge queue is not stopped",
    "merge.entry_not_stopped": "{id} #{pr} is {status}, not stopped",
    "merge.resumed_log": "resumed{reason} (it stopped at {step}: {why})",
    "merge.resumed": "{id} #{pr} waits again, {where}; the queue goes on: {depot2} merge run",
    "merge.from_deploy": "from the deploy (merged as {sha})",
    "merge.from_start": "from the start",
    "merge.drop_not_open": "{id} #{pr} is {status}: only an open entry is dropped",
    "merge.drop_merged": (
        "note: #{pr} is merged already ({sha}): drop only stops watching it (its deploy riding with the next "
        "merge: `{depot2} merge handoff {pr} --reason …`)"
    ),
    "merge.drop_riding": "note: the runner rides it now: it stops before the merge",
    "merge.dropped_log": "dropped: {reason}",
    "merge.dropped": "{id} #{pr} left the merge queue: {reason}",
    "merge.rerun_nothing": "{id} #{pr} is {status}: nothing GitHub left unstarted to rerun",
    "merge.rerun_failed": (
        "gh run rerun {run} --failed: {why} (a run still queued has nothing to rerun: wait, or gh run cancel "
        "{run} first)"
    ),
    "merge.rerun_log": "gh run rerun {run} --failed (by hand)",
    "merge.rerun_done": "gh run rerun {run} --failed: {id} #{pr} (rerun {n}){idle}",
    "merge.runner_not_running": "; the runner is not running: {depot2} merge run",
    # === the team rounds: prompts, reports, reflection, bundles ===
    # --- the prompts (prompts.py) ---
    "prompts.pos.agree": "yes",
    "prompts.pos.disagree": "no",
    "prompts.pos.none": "—",
    "prompts.verdict_word.on_track": "on track",
    "prompts.verdict_word.drifting": "drifting",
    "prompts.verdict_word.off_course": "off course",
    "prompts.kind.ballot": "ballot",
    "prompts.kind.review": "review after 10 merges",
    "prompts.kind.discuss": "discussion with the team",
    "prompts.kind.brainstorm": "team brainstorm",
    "prompts.none": "(none)",
    "prompts.and": " and ",
    "prompts.or": " or ",
    "prompts.project_name": "the project",
    "prompts.project": (
        "The project is {name}. The orchestrator (the owner's main agent) runs team rounds; this is one "
        "of them. The owner reads English."
    ),
    "prompts.project_desc": (
        "The project is {name}: {desc}. The orchestrator (the owner's main agent) runs team rounds; "
        "this is one of them. The owner reads English."
    ),
    "prompts.team_line": "- {label}: {role}.",
    "prompts.rules": (
        "You are one member of a {n}-character team that advises the owner of a project.\n"
        "{project}\n"
        "\n"
        "## The team\n"
        "{team}\n"
        "Keep your own voice. Disagree for real when you disagree: the owner wants the friction, "
        "not a polite consensus.\n"
        "\n"
        "## Tokens\n"
        "- Every character has a token balance.\n"
        "- A plain yes or no on a point needs no stake (stake 0), with at most one short line of remark "
        "({free_max} characters).\n"
        "- A comment that wants the owner's attention gets a stake of 1 or more tokens: the stake "
        "is its priority. The owner gets the points sorted by total stake, highest first.\n"
        "- Every stake comes back to you when the round ends, before the owner reads the report.\n"
        "- Your balance caps your stakes in one round, all together: place them where they matter "
        "most to you. The balance grows only by the owner's payouts for points that prove right "
        "or useful (and a fine takes from it).\n"
        "- Reading and thinking cost no tokens; every pass has the same model and effort.\n"
        "- Besides stakes, tokens pay for three things only: the fee of a brainstorm the team calls "
        "itself, a measurement or test-run order, and a lock on a stack object (its own pass after the "
        "debate). The tasks give the terms.\n"
        "\n"
        "## How to answer\n"
        "- Answer ONLY through the structured output. All text in English. Speak as yourself, in "
        "the first person; be concise and concrete: PR numbers, files, numbers from the bundle.\n"
        "- Start from the bundle. You may check things with the read-only tools (Read, Grep, Glob) "
        "within the turn limit your task states; one message with several reads in parallel is one "
        "turn. Past the limit the process is killed and your answer is lost, so read only what "
        "changes your answer, then answer. If you don't know, write «I don't know»; never invent facts.\n"
        "- position: agree = yes to the orchestrator's recommendation (or to the proposal when a "
        "point has no recommendation), disagree = no, none = no position.\n"
        "- An open question of a topic (an id like Q3, no recommendation) asks for YOUR answer: "
        "position none, the answer in the comment, and a stake if the owner should read it. So do "
        "the standing questions every round has (X1, X2).\n"
        "- stake 0: a comment of at most one short line, or empty. stake 1 or more: the comment is "
        "what the owner reads, up to {comment_max} characters; make it worth the tokens.\n"
        "- main_point: your main point of this round, one sentence.\n"
        "\n"
        "This round: {kind}."
    ),
    "prompts.identity_head": "# You are {label}",
    "prompts.identity_body": (
        "## Your spec\n{spec}\n\n## Your self-portrait (version {version})\n{portrait}\n\n"
        "## Balance\nYou have {balance} tokens."
    ),
    "prompts.portrait_empty": "(empty so far)",
    "prompts.point_by": "- {id}. {title} (proposed by {name})",
    "prompts.no_points": "(no points ready)",
    "prompts.tools": (
        "Read tools: at most {turns} turns (past that the process is killed and the answer is lost). "
        "Available: {dirs}. Read narrowly: Grep first, then Read the lines you need."
    ),
    "prompts.stakes": (
        "A stake is your comment's priority. All your stakes in the round together are at most your "
        "balance; every stake comes back when the round ends."
    ),
    "prompts.standing": (
        "{ids} are the standing questions of every round: answer about the round's topic, or about the "
        "project when the topic gives nothing. Position none, the answer in comment."
    ),
    "prompts.brainstorm": (
        "`brainstorm_proposal` (optional, else leave it empty): the team may call a brainstorm on any topic "
        "itself, without the owner calling it; the owner gets a ballot from it. Give the topic (topic), "
        "why now (why) and {qmin}-{qmax} questions (questions). The fee: {fee_init} tokens from the initiator and "
        "{fee_other} from each of the others; the fee does not come back. The brainstorm takes place only with the "
        "quorum in round 2 ({quorum}) and only if everyone can pay from the balance after the stakes come back. One "
        "brainstorm per round."
    ),
    "prompts.order": (
        "`order` (optional, one per round, else leave it empty): an order for a measurement or a test run, {price} "
        "tokens. The protocol: command — one call of a script from the snapshot's tools/ with its arguments; seeds; "
        "hardware — {hardware} (other hardware only with the owner's OK); threshold — the number that decides; "
        "forecast — your forecast before the run; why — which point it decides. The orchestrator runs it, in turn; "
        "the results come in one of the next rounds. The price comes back +{bonus} if the measurement moves the "
        "decision; it burns if the result matches both the forecast and the recommendation; otherwise the owner "
        "decides."
    ),
    "prompts.solo": (
        "This is a solo round: the owner asks only you. There is no debate, and no brainstorm is called in "
        "a solo round (it needs the team's quorum); the stakes, the order and the lock work as in a full "
        "round."
    ),
    "prompts.task_r1": "## Task: round 1, independently of your colleagues",
    "prompts.task_r1_solo": "## Task: a solo round, only you",
    "prompts.points_head": "Points (id and title; the details are in the bundle):",
    "prompts.points_how": (
        "In `points` give your position on every point where you have one: id, position, stake, "
        "comment. Skip the points you have no opinion on."
    ),
    "prompts.proposals": (
        "In `proposals` (up to {n}) put your new points for the owner: title, question (what you "
        "propose and why), stake. Only what is not among the points above."
    ),
    "prompts.verdict_how": (
        "`verdict`: where the project is heading (or this PR, when the bundle has one PR): "
        "on_track, drifting or off_course."
    ),
    "prompts.no_positions": "(no positions)",
    "prompts.r1_title": "## Round 1 results (short)",
    "prompts.r1_point_by": "### {id}. {title} (proposed by {name})",
    "prompts.r1_rec": "Recommendation: {text}",
    "prompts.r1_voice_stake": "- {name}: {pos} (stake {n})",
    "prompts.r1_all_silent": "- everyone: —",
    "prompts.bs_head": "## Brainstorm proposals (round 1)",
    "prompts.bs_proposal": "### {id}. {topic} (proposed by {name})",
    "prompts.bs_why": "Why now: {text}",
    "prompts.bs_fee": "Fee: {fees}.",
    "prompts.r2_votes": (
        "In `brainstorm_votes` vote on every brainstorm proposal ({ids}), your own too: proposal, vote "
        "yes or no, line — one line on why. Whoever does not vote counts as no. Needed: {quorum}, and "
        "everyone can pay the fee ({fee_init} from the initiator, {fee_other} from each of the others; "
        "it does not come back)."
    ),
    "prompts.task_r2": "## Task: round 2, the debate",
    "prompts.r2_tools": "{tools} Check the others' claims.",
    "prompts.r2_own": "The round 1 results are in the bundle. Your round 1 positions:",
    "prompts.r2_rebut": (
        "Read your colleagues. You may rebut (up to {n} rebuttals in `rebuttals`: to whom, on which "
        "point, the text) or revise your positions and stakes."
    ),
    "prompts.r2_points": (
        "In `points` give your final positions; a point you skip keeps its round 1 position. You may "
        "move a stake; when someone else's point repeats yours, back one of them, do not split the "
        "stakes."
    ),
    "prompts.r2_sum": "Your stakes together are at most {n} tokens (your balance); every stake comes back when the round ends.",
    "prompts.r2_order": "{order} If you already ordered in round 1, a second order is refused.",
    "prompts.outcome_title": "## The round's results (final positions, after the debate)",
    "prompts.outcome_bs": "## The team's brainstorm in this round",
    "prompts.outcome_no_bs": "There were no proposals.",
    "prompts.outcome_approved": "approved: {id}, the fee debited",
    "prompts.outcome_failed": "not passed: {reasons}",
    "prompts.outcome_line": "- {topic} (proposed by {name}): {what}",
    "prompts.outcome_orders": "## This round's orders",
    "prompts.task_r3": (
        "## Task: round 3, the locks\n"
        "The round is over: the stakes came back, the brainstorm fee and the orders are debited. You have {balance} "
        "tokens.\n"
        "{tools}\n"
        "{lock}\n"
        "condition — a concrete condition for lifting it: a named test, a check's output line, a measurement or an "
        "answer. why — what for.\n"
        "One lock per object, one per character per round; you decide alone, no quorum. The code checks the object, "
        "the condition and the balance."
    ),
    "prompts.r3_lock": (
        "`lock` (optional, else leave it empty): a lock on one stack object (its id is in the bundle, the table "
        "«The stack»). The price is {price} tokens. A lock means: an object in the queue does not start, an object on "
        "a line is not merged, until the condition is met or the owner lifts the lock."
    ),
    "prompts.r3_lock_paid": (
        "`lock` (optional, else leave it empty): a lock on one stack object (its id is in the bundle, the table "
        "«The stack»). The price is {price} tokens, not returned. A lock means: an object in the queue does not "
        "start, an object on a line is not merged, until the condition is met or the owner lifts the lock."
    ),
    "prompts.reflect_rules": (
        "You maintain the self-portrait of one character of a {n}-character advisory team.\n"
        "{project}\n"
        "\n"
        "## The team\n"
        "{team}\n"
        "\n"
        "## The self-portrait\n"
        "- It is the character's identity, injected into every call the character makes. Write it "
        "in English, in the first person, as the character.\n"
        "- What to keep in it: who I am and what I stand for; how I talk; what I have learned "
        "about the owner and what they value (from their payouts, refunds and decisions); my record "
        "(where I was right, where wrong); my standing disagreements with colleagues; how I spend "
        "tokens.\n"
        "- Not a diary: no round-by-round retelling. Concrete beats generic.\n"
        "- At most {portrait_max} characters. Plain text or short markdown sections.\n"
        "- The code stores the new version and archives the old one; you only write the text.\n"
        "- what_changed: one or two sentences, what changed against the old portrait and why.\n"
        "- summary_en: the same portrait as a compact English summary "
        "(at most {summary_max} characters, third person): who the character is, what it stands for, its record "
        "with the owner, its running disputes, how it spends tokens.\n"
        "- Answer ONLY through the structured output."
    ),
    # --- the round's bundle (bundle.py) ---
    "bundle.duplicate_point": "duplicate point id {id} in the input",
    "bundle.gh_read_only": "gh: read-only pr list/view/diff only",
    "bundle.gh_failed": "gh {cmd} failed: {error}",
    "bundle.pr_review_only": "--pr goes with --kind review",
    "bundle.input_needed": "--input is required for a {kind} round",
    "bundle.ballot_no_points": "the ballot input has no '### B<n>. title' questions",
    "bundle.src_pr_view": "gh pr view {n} -R {repo}",
    "bundle.src_merged_since": "gh pr list -R {repo} --state merged (merged after {since})",
    "bundle.src_merged_last": "gh pr list -R {repo} --state merged (the last 10)",
    "bundle.src_open": "gh pr list -R {repo} --state open",
    "bundle.cut_note": "{what}: kept {cap} of {n} characters (the start)",
    "bundle.cut_mark": "[…cut by the code…]",
    "bundle.cut_all": "the whole bundle: kept {cap} of {n} characters",
    "bundle.head": "# The round's context bundle (gathered by the code)",
    "bundle.cuts_head": "Cut:",
    "bundle.pr_body_cut": "[…the PR body cut: {cap} of {n} characters…]",
    "bundle.pr_title": "PR #{n}: title",
    "bundle.pr_title_what": "the PR title",
    "bundle.pr_body": "PR #{n}: description",
    "bundle.pr_body_what": "the body of PR #{n}",
    "bundle.empty": "(empty)",
    "bundle.pr_files": "PR #{n}: changed files ({count})",
    "bundle.pr_files_what": "the PR's file list",
    "bundle.principles": "Design principles and the three checks ({depot2} principles)",
    "bundle.principles_what": "the principles",
    "bundle.title.ballot": "The ballot's questions",
    "bundle.title.discuss": "The topic of the discussion",
    "bundle.title.brainstorm": "The topic of the team's brainstorm",
    "bundle.title.review": "The orchestrator's input",
    "bundle.no_last_review": "no earlier review: the last 10 merges taken",
    "bundle.merged": "PRs merged after the last review ({n})",
    "bundle.merged_since": "PRs merged after the last review ({n}), from {since}",
    "bundle.merged_what": "the merged PRs",
    "bundle.open": "Open PRs ({n})",
    "bundle.open_what": "the open PRs",
    "bundle.context": "Context: {name}",
    "bundle.decisions": "The owner's decisions ({name})",
    "bundle.no_decisions": "no decisions file found ({glob})",
    # the ballot file's words: a section of questions, a point's question and recommendation fields
    "in.bundle.question": r"questions?",
    "in.bundle.question_full": r"question \(in full\)|question \(detailed\)",
    "in.bundle.rec": r"recommendation|recommended|i recommend|(?:the )?orchestrator's recommendation",
    # --- the round (round.py) ---
    "round.unknown_point": "unknown point {id} skipped",
    "round.quarantine": "{file}: the raw stream is quarantined ({why}): {to}",
    "round.orders_results": "Order results (measurements and runs)",
    "round.orders_results_what": "the order results",
    "round.stack": "The stack: agent lines and the task queue",
    "round.stack_what": "the stack",
    "round.ballots": "The owner's ballot queue (not decided yet)",
    "round.ballots_what": "the ballot queue",
    "round.window_no_cmd": "agents.usage_cmd is not set",
    "round.window_read": "the usage window before the first call: {usage} (agents.usage_cmd); the fuse checks it too",
    "round.window_unread": (
        "the first call is not checked against the usage window: {why}; the fuse reads the window from the calls' "
        "answers"
    ),
    "round.died": "its process died while it ran",
    "round.resumed_died": (
        "the round resumed after its process died while it ran: {n} answer(s) taken from that pass ({kept}), calls "
        "only for the missing ones; nothing was debited in it"
    ),
    "round.resumed": (
        "the round resumed after a fatal error ({why}): {n} answer(s) taken from the aborted pass "
        "({kept}), calls only for the missing ones"
    ),
    "round.r1_unasked": "{name}: no round 1 answer in the aborted pass; not asked again — round 2 had begun",
    "round.r1_failed": "{name}: round 1 failed ({error})",
    "round.r1_skipped": "{name}: round 1 skipped ({error})",
    "round.proposal_refused": "proposal refused: {why}",
    "round.r2_failed": "{name}: round 2 failed ({error}); the round 1 positions stay",
    "round.r2_skipped": "{name}: round 2 skipped ({error})",
    "round.stack_empty": "the stack is empty",
    "round.lock_cannot_pay": "cannot pay for a lock ({bal} < {price}): no call",
    "round.r3_failed": "{name}: round 3 (locks) failed ({error})",
    "round.r3_skipped": "{name}: round 3 (locks) skipped ({error})",
    "round.r3_stopped": "round 3 (locks) stopped: FATAL {error}",
    "round.lock_second": "a second lock in the round: one per character",
    "round.lock_unfilled": "not filled: {fields}",
    "round.lock_no_object": "no such object in the stack: {id}",
    "round.lock_taken": "{id} is already locked ({lock})",
    "round.no_tokens": "not enough tokens ({bal} < {price})",
    "round.order_second": "a second order in the round: one per character",
    "round.order_head": "### {id}: {name}, round {round}",
    "round.order_command": "- command: `{command}`; seeds {seeds}; hardware {hardware}",
    "round.order_threshold": "- threshold: {text}",
    "round.order_forecast": "- the author's forecast before the run: {text}",
    "round.order_why": "- why: {text}",
    "round.order_result": "- result: {text}",
    "round.order_note": "- the orchestrator's note: {text}",
    "round.cap_calls": "cap: {n} calls per round",
    "round.cap_budget": "cap: {spent} spent + {call} for this call > {budget} per round",
    "round.fuse": "fuse: the window {window} + {since} since + {call} for this call ≈ {ahead}%UW ≥ the stop at {stop}",
    "round.window_full": "usage window {pct}% full (stop at {stop}%)",
    "round.fetch_failed": "warning: git fetch failed, reading what is already fetched: {error}",
    "round.archive_failed": "git archive {commit} failed: {error}",
    "round.solo_kinds": "a solo round is {kinds}; a brainstorm is the whole team's",
    "round.brainstorm_kind": "--kind brainstorm goes with --brainstorm bs-NNNN, and only it",
    "round.brainstorm_not_approved": "{id} is {status}: only an approved brainstorm runs",
    "round.brainstorm_input": "a brainstorm round reads its own topic ({topic}), no --input",
    "round.no_round": "no round {id} in {dir}",
    "round.resume_status": (
        "round {id} is {status}: --resume goes on only with an aborted round (a fatal error in round 1 or 2) or "
        "one whose process died while it ran"
    ),
    "round.resume_brainstorm_aborted": (
        "round {id} is a brainstorm: its fee came back when it aborted, so it is not resumed; the owner approves "
        "it again and it runs anew"
    ),
    "round.brainstorm_died_refunded": (
        "round {id} is a brainstorm whose process died: it is not resumed; its fee came back ({refunds}) and {bs} "
        "failed: the owner approves it again and it runs anew"
    ),
    "round.brainstorm_died_plan": (
        "round {id} is a brainstorm whose process died: no calls; its fee comes back ({fees}) and {bs} fails"
    ),
    "round.brainstorm_died_settled": (
        "round {id} is a brainstorm whose process died, and {bs} is {status} already: no fee to return"
    ),
    "round.resume_paid": (
        "round {id} is «running» with its debits in the ledger already ({paid}): going on would pay them twice"
    ),
    "round.resume_no_bundle": "round {id} has no bundle.md: nothing to go on with",
    "round.snapshot_of": "<a snapshot of {what}>",
    "round.pr_head": "PR #{pr}'s head",
    "round.plan_brainstorm": "brainstorm {id}: called by {who} in {round}; topic {topic}",
    "round.plan_orders": "results of {n} done orders go into the bundle{ids}",
    "round.plan_stack": "the stack: {slots} on lines, {queue} waiting; the lock pass (round 3): {lock}",
    "round.plan_lock_skipped": "skipped, the stack is empty",
    "round.plan_lock": "up to {n} call, up to {turns} tool turns each, cap {cap}, {price} tok. a lock",
    "round.plan_lock_n": "up to {n} calls, up to {turns} tool turns each, cap {cap}, {price} tok. a lock",
    "round.plan_ballots": "the ballot queue: {n} open",
    "round.aborted": "round {id} aborted, no stakes debited{fee}: {error}{resume}",
    "round.aborted_fee": ", the brainstorm's fee returned",
    "round.aborted_resume": "; the answers saved stay: {depot2} round --resume {id} calls only for the missing ones",
    "round.lock_pass_stopped": "the lock pass stopped: {error}",
    "round.done": (
        "round {id}: {calls} calls, {turns} tool turns, {tokens} tokens, {s}s, {spend}; window {window}; report "
        "{report}"
    ),
    "round.n_call": "{n} call",
    "round.n_calls": "{n} calls",
    "round.window_na": "n/a",
    "round.dry_run": "DRY RUN: no model calls, nothing written.",
    "round.resume_died": "RESUME round {id} ({kind}), its process died while it ran",
    "round.resume_aborted": "RESUME round {id} ({kind}), aborted {at}: {reason}",
    "round.resume_kept": "kept from the aborted pass: {calls}",
    "round.nothing": "nothing",
    "round.none": "none",
    "round.resume_r1_calls": "round 1: calls for {names}",
    "round.resume_r1_none": "round 1: no calls",
    "round.resume_r1_closed": "round 1: no calls (round 2 had begun: round 1 stays as it was)",
    "round.resume_r2_solo": "round 2: none (a solo round: nobody to debate with)",
    "round.resume_r2_calls": "round 2: calls for {names}",
    "round.resume_r2_none": "round 2: no calls",
    "round.resume_lock_skipped": "the lock pass (round 3): skipped, the stack is empty",
    "round.resume_lock": "the lock pass (round 3): as in any round, cap {cap} a call",
    "round.resume_spent": (
        "spent so far: {calls} calls, {spend}; they count against the round caps now: {budget}, {max} calls"
    ),
    "round.plan_solo": "SOLO round: only {name} answers (round 1 and the lock pass; no debate, no brainstorm)",
    "round.plan_kind": "kind {kind}; sources:",
    "round.plan_cut": "  cut: {cut}",
    "round.plan_points": "points: {n} ({ids})",
    "round.plan_layout": "layout {layout}; schema {n} chars",
    "round.plan_prompt": (
        "  {name} balance {balance}  system {system} chars (~{system_tok} tok)  user {user} chars (~{user_tok} tok)"
    ),
    "round.plan_cached": (
        "  the system prompt is identical for every character: the calls after the first read it from the cache"
    ),
    "round.plan_pass": "every pass: {model}, effort {effort}, tools {tools} (read-only, deny rules on top)",
    "round.not_passed": "(not passed)",
    "round.plan_dirs": "every pass reads the same --add-dir list (round 1 and round 2):",
    "round.plan_dir_missing": "  (read_dirs: {dir} does not exist, left out)",
    "round.plan_deny": "  deny rules on top: {n} ({depot2} config lists them)",
    "round.plan_calls": (
        "planned calls, one after another (caps in %UW (MTok), 1%UW = {per_pct} MTok; the CLI's --max-budget-usd "
        "gets the cap x usage.usd_per_mtok {usd}):"
    ),
    "round.plan_r1": "  round 1: {calls}, up to {turns} tool turns each, cap {cap}, {s}s",
    "round.plan_r2_solo": "  round 2: none (a solo round: nobody to debate with)",
    "round.plan_r2": "  round 2: {calls}, up to {turns} tool turns each, cap {cap}, {s}s",
    "round.plan_caps": "round caps: {budget}, {max} calls{scaled}",
    "round.plan_scaled": " (scaled to one character)",
    "round.plan_fuse": (
        "the fuse: stop at {pct}% of a usage window, and refuse a call when the window's last reading + the "
        "spend since + its cap would reach {share}"
    ),
    "round.plan_stakes": "stakes: debited when the round ends, then at once returned (auto_refund), before the report",
    "round.plan_standing": "standing questions: {list}",
    "round.plan_brainstorm_solo": "the team's brainstorm: not in a solo round (it needs the team's quorum)",
    "round.plan_brainstorm_team": (
        "the team's brainstorm: quorum {quorum}, fee {initiator} from the initiator + {other} from each other "
        "(not returned)"
    ),
    "round.plan_orders_line": (
        "orders: {price} tok. each, one per character per round, hardware {hardware}; the orchestrator runs them"
    ),
    # --- reflection (reflect.py) ---
    "reflect.forfeit": "- {date} stake {stake} NOT returned{where}: {reason}",
    "reflect.fine": "- {date} fine {amount}{where}: {reason}",
    "reflect.fine_part": "- {date} fine {amount} (of {asked}: there was no more){where}: {reason}",
    "reflect.settle": "- {date} order {order}: {outcome}, {amount}{where}: {reason}",
    "reflect.outcome.moved": "moved the decision",
    "reflect.outcome.burn": "burned",
    "reflect.outcome.refund": "the price returned",
    "reflect.payout": "- {date} payout {amount}{where}: {reason}",
    "reflect.refund": "- {date} stake refund {amount}{where}: {reason}",
    "reflect.decision": "- {date} decision{where}: {text}",
    "reflect.decision_all": "- {date} decision{where} (for everyone): {text}",
    "reflect.facts_owner": "## What the owner did since your last reflection",
    "reflect.facts_rounds": (
        "## Your answers in the rounds since your last reflection (all you said, whole, and the objections to you)"
    ),
    "reflect.rounds_left_out": "(the {n} oldest round(s) left out: the facts were over reflect.facts_max_chars)",
    "reflect.owner_left_out": (
        "(the {n} older owner act(s), {first} to {last}, left out: the facts were over reflect.facts_max_chars)"
    ),
    "reflect.main_point": "- Your main point: {text}",
    "reflect.rebuttal_from": "- You objected to {name} on {point}: {text}",
    "reflect.rebuttal_to": "- {name} objected to you on {point}: {text}",
    "reflect.rebuttal_self": "- You objected to yourself on {point}: {text}",
    "reflect.verdict": "- Your verdict: {verdict}",
    "reflect.proposal": "- Your new point {id} «{title}» (stake {stake}): {question}",
    "reflect.bs_proposal": "- Your brainstorm proposal «{topic}»: {why}",
    "reflect.order": (
        "- Your order (round {stage}): `{command}`; seeds: {seeds}; hardware: {hardware}; threshold: {threshold}; "
        "forecast: {forecast}; why: {why}"
    ),
    "reflect.r2_positions": "- Round 2, your positions:",
    "reflect.vote_line": "- Your vote on the brainstorm {proposal}: {vote}: {line}",
    "reflect.vote.yes": "yes",
    "reflect.vote.no": "no",
    "reflect.lock": "- Your lock on {object}: condition: {condition}; why: {why}",
    "reflect.facts_stakes": "## Your open stakes",
    "reflect.task": (
        "## Task: reflection\nRead your self-portrait and the facts above and write the new "
        "self-portrait in full: it replaces the old one (the code keeps the old one in the history)."
    ),
    "reflect.plan_prompt": "  {name} system {system} chars (~{system_tok} tok)  user {user} chars (~{user_tok} tok)",
    "reflect.planned": "planned: {n} x {model} effort {effort}, no tools, cap {cap} each, portrait ≤ {chars} chars",
    "reflect.skipped": "{name}: nothing changed since the last reflection; skipped",
    "reflect.portrait_line": "  {name} → portrait v{v}, {chars} chars; {what}",
    # --- the round's report (report.py) ---
    "report.with_stake": "{text} (stake: {n} tokens)",
    "report.skipped": "skipped",
    "report.call_failed": "{turns}, the call failed",
    "report.no_stakes": "No stakes.",
    "report.stakes_all_back": (
        "Stakes: {n} tokens; all came back when the round ended: a stake is only a point's priority."
    ),
    "report.stakes_none_back": (
        "Stakes: {n} tokens; debited until the owner decides: the round ran before the stakes came back by themselves."
    ),
    "report.stakes_some_back": "Stakes: {n} tokens; {back} of them came back by themselves, the owner settled the rest.",
    "report.title_solo": "# The team: {kind}, a solo round ({name}), {rid}",
    "report.title_brainstorm": "# The team: team brainstorm (called by {name}), {rid}",
    "report.title": "# The team: {kind}, {rid}",
    "report.solo": (
        "A solo round: only {name} answers; there is no debate and no brainstorm is called; the stakes, the "
        "ledger, the payouts, the decisions and the reflection work as in a full round, for {name} alone. "
        "Caps for one: {cap}, {calls} calls."
    ),
    "report.src_input": "input `{path}`",
    "report.src_brainstorm": "brainstorm {id}, approved in round {round}",
    "report.src_pr_in": "PR #{pr} «{title}» in {repo}",
    "report.src_pr": "PR #{pr} «{title}»",
    "report.src_since": "PRs since {since}",
    "report.src_last10": "the last 10 PRs",
    "report.src_decisions": "decisions `{path}`",
    "report.sources": "Sources: {list}.",
    "report.cuts": "Cut by the code: {list}.",
    "report.calls": (
        "Calls {calls}, turns {turns} (with tools {tool_turns}), {secs} s; tokens {total}: input {input}, "
        "cache read {cache_read}, cache write {cache_write}, output {output}."
    ),
    "report.calls_approx": (
        "Calls {calls}, turns {turns} (with tools {tool_turns}), {secs} s; tokens {total}: input "
        "{input}, cache read {cache_read}, cache write {cache_write}, output {output} (≈: the killed "
        "calls counted from their stream)."
    ),
    "report.spend": (
        "Spent {spent}: the calls' tokens by weight (input x1, cache write x1.25, cache read x0.1, output "
        "x5; 1%UW ≈ {per} MTok). Usage window: {window}. Model {models}, effort {effort}."
    ),
    "report.spend_by_cost": (
        "Spent {spent}: the calls' tokens by weight (input x1, cache write x1.25, cache read x0.1, "
        "output x5; 1%UW ≈ {per} MTok); {by_cost} calls without tokens by the CLI's estimate / "
        "usage.usd_per_mtok. Usage window: {window}. Model {models}, effort {effort}."
    ),
    "report.na": "n/a",
    "report.effort_default": "default",
    "report.read_pr_head": "The passes read the PR head {commit}.",
    "report.read_main": "The passes read origin/main {commit}.",
    "report.team_head": "## The team",
    "report.team_cols_review": "| Character | Verdict | Turns | Main point |",
    "report.team_cols": "| Character | Turns | Main point |",
    "report.turns_legend": "«Turns»: the turns with the read tools in round 1, used of allowed.",
    "report.points_head": "## The points by stake",
    "report.no_points": "(no points)",
    "report.point_head_stake": "**{n}. {id}. {title} (stake: {total} tokens)**",
    "report.point_head": "**{n}. {id}. {title} (no stakes)**",
    "report.question": "- Question (in full): {text}",
    "report.rec": "- Recommended: {text}",
    "report.rec_by": "- Recommended: — (proposed by {name})",
    "report.rec_standing": "- Recommended: — (a standing question)",
    "report.rec_open": "- Recommended: — (an open question)",
    "report.rec_none": "- Recommended: — (none in the input)",
    "report.debate": "## The debate",
    "report.notes": "## The code's notes",
    "report.trimmed": "- {name}: stakes cut to the balance ({list}).",
    "report.stakes_head": "## Stakes",
    "report.besides": "Besides the stakes: {list}.",
    "report.besides_fee": "the brainstorm fee {n} tokens (not returned)",
    "report.besides_orders": "orders {n} tokens (the owner decides the refund when the order is done)",
    "report.besides_locks": "locks {n} tokens",
    "report.besides_locks_kept": "locks {n} tokens (not returned)",
    "report.stakes_cols": "| Character | Before | Stakes | Staked | Back | Brainstorm | Order | Lock | Left |",
    "report.legacy": "Old paid passes (since removed), counted in «Left»: {list}.",
    "report.total": "Total: {staked} tokens staked, {back} tokens back; {over}; {ledger}.",
    "report.within": "all within their balances",
    "report.overspent": "OVERSPENT: {names}",
    "report.ledger_mismatch": "DOES NOT MATCH the ledger: {names}",
    "report.ledger_ok": "matches the ledger ({first} … {last})",
    "report.ledger_empty": "no transactions in the ledger",
    "report.after_head": "## After the round",
    "report.after_cols": "| Character | After the round | Refunded | Paid | Fine | Other | Now |",
    "report.after_legend": (
        "«Paid»: the owner's payouts and this round's order settlements. «Other»: the transactions "
        "after the round that are not about it: payouts and fines of other rounds or of none, the "
        "fees and orders of later rounds; their stakes come back at once and sum to 0."
    ),
    "report.now_mismatch": "«Now» DOES NOT MATCH the ledger: {names}.",
    "report.now_ok": "«Now» matches the ledger (the balance at {tx}).",
    "report.settle.moved": "moved the decision, the price back and +1",
    "report.settle.burn": "matched the forecast and the recommendation, burned",
    "report.settle.refund": "the price back",
    "report.bs_head": "## The team calls a brainstorm",
    "report.quorum": "Quorum: {quorum}. The fee does not come back; one brainstorm per round.",
    "report.quorum_word.unanimous": "the whole team takes part in round 2 and everyone says yes",
    "report.quorum_word.majority": "more than half say yes",
    "report.bs_proposal": "**{id}. {topic}** (proposed by {name})",
    "report.bs_proposal_noid": "**{topic}** (proposed by {name})",
    "report.no_topic": "no topic",
    "report.bs_approved": "**approved: {id}**",
    "report.bs_passed": "passed, not chosen",
    "report.bs_failed": "not passed",
    "report.bs_why": "- Why now: {text}",
    "report.bs_question": "- Question {n}: {text}",
    "report.vote_absent": "did not take part in round 2",
    "report.vote_none": "did not vote",
    "report.vote_yes": "yes",
    "report.vote_no": "no",
    "report.bs_fee": "- Fee: {fees}.",
    "report.bs_fee_paid": "- Fee: {fees} — debited ({first} … {last}).",
    "report.bs_reason": "- Why not: {text}",
    "report.bs_run": (
        "- Topic: {topic}. Run (the orchestrator, right after this round): "
        "`{depot2} round --kind brainstorm --brainstorm {id}`"
    ),
    "report.orders_head": "## Orders",
    "report.order_placed": (
        "- {id} {name} (-{price} tokens): `{command}`; seeds {seeds}; {hardware}; threshold: "
        "{threshold}; forecast: {forecast}; why: {why}."
    ),
    "report.order_refused": "- refused, {name}: `{command}` — {reason}.",
    "report.orders_shown": "- results in this round's bundle: {ids}.",
    "report.locks_head": "## Locks",
    "report.locks_ran": "The lock pass (round 3) ran: {n} calls. A lock: {means}.",
    "report.locks_skipped": "The lock pass (round 3) skipped: {why}.",
    "report.lock_placed": (
        "- {id} {name} on {object} «{title}» (-{price} tokens): condition: {condition}; why: {why}."
    ),
    "report.lock_refused": "- refused, {name} — {reason}.",
    "report.lock_refused_obj": "- refused, {name}: {object} — {reason}.",
    "report.lock_lifted": "- lifted since the last round: {id} on {object} ({name}), {how}: {reason}.",
    "report.lift_met": "the condition met",
    "report.lift_owner": "lifted by the owner",
    "report.ow_refund": "stake refund +{n}",
    "report.ow_payout": "payout +{n}",
    "report.ow_forfeit": "stake {n} not returned",
    "report.ow_settle": "order {order}: {outcome}, {amount}",
    "report.ow_fine": "fine -{n}",
    "report.ow_fine_part": "fine -{n} of {asked} (there was no more)",
    "report.not_finished": "round {id} is {status}: only a finished round has a report",
    # --- the structured answers' check (schema.py) ---
    "schema.expected": "{path}: expected {types}, got {got}",
    "schema.not_in": "{path}: {value} not in {enum}",
    "schema.longer": "{path}: longer than {n}",
    "schema.shorter": "{path}: shorter than {n}",
    "schema.below": "{path}: below {n}",
    "schema.above": "{path}: above {n}",
    "schema.more_items": "{path}: more than {n} items",
    "schema.fewer_items": "{path}: fewer than {n} items",
    "schema.missing": "{path}: missing {field}",
    "schema.unexpected": "{path}: unexpected {field}",
    # === the web view ===
    # --- the server (webui.py) ---
    "webui.queue.ballots": "Ballots",
    "webui.queue.tstack": "Team stack",
    "webui.queue.orders": "Measurement orders",
    "webui.queue.brainstorms": "Brainstorms",
    "webui.who_all": "all",
    "webui.bad_track": "a track is tr-NNNN, not {got}",
    "webui.bad_train": "a train is its name (search-v1), not {got}",
    "webui.bad_ref": "a car is st-NNNN or tr-NNNN:N; not {got}",
    "webui.bad_limit": "limit is a number from 0, not {got}",
    "webui.bad_last": "last is a number from 1, not {got}",
    "webui.bad_queue": "a queue is one of {names}, not {got}",
    "webui.only_get": "view only: method {method} is not allowed",
    "webui.restart": "the depot's code changed: the server restarts",
    "webui.no_page": "no such page: {path}",
    "webui.localhost_only": "localhost only: {host}",
    "webui.no_host": "no Host",
    "webui.code": "code {commit} of {date}",
    "webui.code_dirty": "code {commit} of {date}, with edits",
    "webui.code_outside_git": "code outside git ({stamp})",
    "webui.no_api": "no such API: /api/{name}",
    "webui.migrate_pending": (
        "the depot's data wait for a migration (schema {old} → {new}): the next depot command "
        "that writes does it, or `{depot2} migrate`; the view writes nothing"
    ),
    "webui.read_failed": (
        "the depot's state cannot be read right now ({kind}: {error}); the page tries again at the next refresh"
    ),
    "webui.no_brief": "{ref} has no brief",
    "webui.no_text": "no text {text}",
    "webui.no_text_version": "the text {text} has no version {version}",
    "webui.brief_not_served": "the brief is not served: {path} ({why})",
    "webui.file_not_served": "the file is not served: {path} ({why})",
    "in.webui.yes": r"1|true|yes",
    "webui.loopback_only": "{name} web listens on loopback only ({hosts}), not {got}",
    # --- the page (web/index.html): T(key) there names these keys without the `web.` prefix ---
    "web.command": "{depot2}",  # how the command is typed (the config's command), filled in for the page
    "web.top.ro": "view only · 127.0.0.1",
    "web.top.tabs": "view",
    "web.top.all_fin": "arrived and scrapped",
    "web.top.all_closed": "closed",
    "web.top.all_tracks": "arrived, scrapped, closed tracks",
    "web.top.refresh": "Refresh",
    "web.top.stamp": "updated {time} · auto every {s} s",
    "web.tab.tracks": "Tracks",
    "web.tab.trains": "Trains",
    "web.tab.board": "Board",
    "web.tab.merge": "Merge queue",
    "web.tab.agents": "Lines",
    "web.tab.principles": "Decisions and principles",
    "web.tab.queues": "Queues",
    "web.tab.rules": "Rules",
    "web.aria.tracks": "tracks",
    "web.aria.trains": "trains",
    "web.aria.board": "board",
    "web.aria.merge": "merge queue",
    "web.aria.agents": "lines",
    "web.aria.principles": "decisions and principles",
    "web.aria.column": "column",
    "web.aria.pc": "principles",
    "web.aria.dec": "decisions",
    "web.aria.queues": "queues",
    "web.aria.rules": "rules for builders",
    "web.aria.panel": "car",
    "web.dp.principles": "Principles",
    "web.dp.decisions": "Decisions",
    "web.err.refresh": "Not updated at {time}: {error}. Showing the last data; trying again at the next refresh.",
    "web.err.decisions": "The search in the decisions failed: {error}",
    "web.code.title_short": "the code that serves this page",
    "web.code.commit": "code {commit} of {date}",
    "web.code.commit_dirty": "code {commit} of {date} +edits",
    "web.code.outside_git": "code outside git · {stamp}",
    "web.code.broken": "{code} · the new code does not compile: {error}",
    "web.code.title": "the code that serves this page; the server started {started}",
    "web.code.title_broken": (
        "the code that serves this page; the server started {started}; new code with an error on disk: the old one runs"
    ),
    "web.copy.name": "copy {name}",
    "web.copy.done": "copied",
    "web.copy.failed": "not copied: the browser gave no clipboard",
    "web.find.placeholder": "search: id, words, track, train",
    "web.find.aria": "search in the tab",
    "web.find.title": "/ to search, Esc to clear",
    "web.find.found": 'found for "{q}": <b>{n}</b>',
    "web.find.nothing": 'nothing found for "{q}"',
    "web.find.count_title": "found",
    "web.find.in_notes": "in the notes",
    "web.find.in_track_notes": "in the track's notes",
    "web.find.in_train_notes": "in the train's notes",
    "web.find.in_branch": "branch",
    "web.find.in_actions": "in the actions",
    "web.find.in_questions": "in the questions",
    "web.find.in_text": "in the text",
    "web.find.in_owner_words": "in the owner's words",
    "web.sort.aria": "sort",
    "web.sort.title": "sort within a column or a group",
    "web.sort.own": "own order",
    "web.sort.match": "by match",
    "web.sort.prio": "by priority",
    "web.sort.new": "newest first",
    "web.sort.old": "oldest first",
    "web.sort.stage": "by stage",
    "web.sort.group": "by track and train",
    "web.where.slot": "line",
    "web.where.post": "post-stack",
    "web.where.queue": "the stack's queue",
    "web.where.parked": "parked",
    "web.where.track": "on the track",
    "web.where.merge": "merge queue",
    "web.kind.car": "car",
    "web.kind.stack": "stack object",
    "web.kind.left": "left the stack",
    "web.kind.merge": "PR in the merge queue",
    "web.state.design": "design",
    "web.state.impl": "implementation",
    "web.state.merge": "merge queue",
    "web.state.arrived": "arrived",
    "web.state.scrapped": "scrapped",
    "web.common.loading": "loading…",
    "web.common.track": "track",
    "web.common.train": "train",
    "web.common.car": "car",
    "web.common.who": "who",
    "web.common.open_car": "open the car",
    "web.common.quoted": "“{t}”",
    "web.common.n_of": "{n} of {total}",
    "web.common.not_found": "not found",
    "web.common.empty": "empty",
    "web.common.fold": "fold",
    "web.common.more": "{n} more",
    "web.common.yes": "yes",
    "web.common.no": "no",
    "web.common.round": "round {round}",
    "web.common.round_point": "round {round} point {point}",
    "web.time.min": "{n} min",
    "web.time.h": "{n} h",
    "web.time.d": "{n} d",
    "web.time.ago": "{age} ago",
    "web.prio.title": "priority {p} of 10 (10 is the most important)",
    "web.route.or": "or",
    "web.route.aria": "route: now {stage}",
    "web.gate.unmet": '{gate} (entry to "{stage}"): {unmet}',
    "web.gate.passed": "{gate} passed",
    "web.gate.passed_notes": "{gate} passed ({notes})",
    "web.merge.place": "merge queue: {pos} of {total} ({id}, {status})",
    "web.merge.idle": "queue {n}, the runner is not running",
    "web.merge.idle_stopped": "stopped at #{pr} (<code>{depot2} merge resume {pr}</code> or <code>merge drop</code>)",
    "web.merge.wt_removed": "worktree removed ({mb} MB)",
    "web.merge.wt_kept": "worktree kept",
    # the merge queue's tab: the open entries in their order, the runner, the last merges with their report lines
    "web.mq.queue_h": "The queue",
    "web.mq.done_h": "The last merges",
    "web.mq.count": "in the merge queue: <b>{n}</b>{states}",
    "web.mq.runner_rides": 'the runner: <b class="g">riding</b>',
    "web.mq.runner_idle": 'the runner: <b class="w">not riding</b>, {n} in the queue',
    "web.mq.runner_empty": "the runner: not riding, the queue is empty",
    "web.mq.last": "the last merge: {pr} {sha} ({at})",
    "web.mq.place_title": "its place in the queue",
    "web.mq.added": "added {at}",
    "web.mq.branch": "branch {branch}",
    "web.mq.object": "object {ref}",
    "web.mq.car": "car {ref}",
    "web.mq.word": "the owner's word: «{word}»",
    "web.mq.waiting": "waits its turn",
    "web.mq.waiting_from": "waits, from the step «{step}»",
    "web.mq.trial": "trial: {status}",
    "web.mq.riding": "riding: {step} (step {k} of {n}; since {since}, {age})",
    "web.mq.head": "the head {sha}",
    "web.mq.merged_sha": "merged {sha}",
    "web.mq.github": "waiting for GitHub at the step «{step}»: {reason} (since {since}, {age}; reruns {reruns})",
    "web.mq.stopped": "stopped at the step «{step}», {at} ({ago}): {reason}",
    "web.mq.todo": (
        "what to do: once fixed, <code>{depot2} merge resume {pr}</code>; or "
        "<code>{depot2} merge drop {pr} --reason …</code> (merge.mode bors, the fix pushed to the branch: the drop, "
        "then <code>{depot2} merge add {pr} --word … --at 1</code>)"
    ),
    "web.mq.empty": "the merge queue is empty",
    "web.mq.none_merged": "no PR merged by the queue yet",
    "web.mq.merged_at": "merged {sha} · {at}",
    "web.mq.now": "now: {state}",
    "web.mq.deploy": "the deploy: CI/CD {conclusion}, the deploy job {job}, the site {site}",
    "web.mq.smoke": "smoke: {verdict}{summary}",
    "web.mq.handoff": "the deploy goes with the next merge: {reason}",
    "web.mq.after_h": "after the merge (the project's lines):",
    "web.mq.after_error": "after the merge: not counted ({error})",
    "web.mq.in_log": "in its log",
    "web.wait.owner_word": "the owner's word: {why}",
    "web.wait.slot_takes": "a free line takes it (trains next)",
    "web.wait.no_free_slot": "waits for a free line (0 of {slots} free)",
    "web.wait.train_in_design": "train {train} is in design: no line takes it",
    "web.wait.no_train": "in no train: onto a line by hand only",
    "web.wait.forced": "⚑ the last move was with --force",
    "web.wait.principles": "principles: {cell}",
    "web.wait.scan": "scan: {cell}",
    "web.car.branch": "branch {branch}",
    "web.car.after": "after {refs}",
    "web.car.no_train": "in no train",
    "web.car.aria": "car {ref}",
    "web.car.open": "open",
    "web.car.next": "next: {stage}",
    "web.car.none": "no cars",
    "web.car.fin_hide": "fold the arrived and scrapped",
    "web.car.fin_show": "arrived {arrived} · scrapped {scrapped} · show",
    "web.track.dropped": "(+{n} dropped)",
    "web.track.done": "passed",
    "web.track.open": "open",
    "web.track.closed": "closed",
    "web.track.cars_k": "Cars (done / all):",
    "web.track.effort_k": "effort (estimate / actual):",
    "web.track.moved_out": "moved from here: {list}",
    "web.tracks.summary": "open tracks: <b>{open}</b>, passed: <b>{done}</b>",
    "web.tracks.hint": "a track is a topic and its cars; who rides after whom is on the Trains tab",
    "web.tracks.done_group": "Passed tracks ({n})",
    "web.tracks.closed_group": "Closed tracks ({n})",
    "web.tracks.closed_n": "closed: <b>{n}</b>",
    "web.train.slots_all": "all free",
    "web.train.start_k": "Start:",
    "web.train.slots_k": "Lines:",
    "web.train.effort_k": "Effort (estimate / actual):",
    "web.train.counts": "cars: live {live} · arrived {arrived} · scrapped {scrapped}",
    "web.train.counts_short": "live {live} · arrived {arrived}",
    "web.train.waits": "waiting:",
    "web.cost.title": "estimate / actual — {note}",
    "web.cost.total": "{what} (estimate / actual): <b>{total}</b>",
    "web.cost.live": "price of the live ones",
    "web.cost.done": "price",
    "web.cost.done_all": "price of all {n}",
    "web.trains.count": "trains <b>{n}</b>: {states}",
    "web.trains.count_done": "arrived and dropped {n}",
    "web.trains.merge": "merge queue: <b>{n}</b>",
    "web.trains.merge_running": "(running)",
    "web.trains.ready": "may go to implementation: {trains}",
    "web.trains.none": "no live trains: {depot2} trains add --name … --title …",
    "web.trains.done_group": "Arrived and dropped trains ({n})",
    "web.trains.at_work": "Trains at work",
    "web.trains.at_work_note": "the cars coupled behind their locomotive; the colour is the stage",
    "web.trains.idle": "Nothing at work",
    "web.trains.legend": (
        "A train at work is a consist on a rail. The dark card is a locomotive: the model and the effort, «pulls k/N», "
        "the ring is its run's context against the ceiling (agents.ctx_max), the spend, the time on its line; its "
        "cars are coupled behind it: ✓ handed in · ▶ in the run's hands · ○ waiting. A car at work with no "
        "locomotive stands on the rail alone. The waiting cars are tokens under the rail, a filled one is on a "
        "line. A click opens the car or the agent."
    ),
    "web.board.over_limit": "⚠ over the limit",
    "web.board.full": "(full)",
    "web.board.docs_needed": "docs needed",
    "web.board.on_stage": "on the stage {age}",
    "web.board.forced_title": "the last move was with --force",
    "web.board.scheme": "Scheme: trains × stages",  # noqa: RUF001
    "web.board.train_h": "train",
    "web.board.bogie_show": "bogies {n} folded · show",
    "web.board.bogie_hide": "fold the bogies",
    "web.board.legend": (
        "dark — a locomotive, its cars beside it (✓ handed in · ▶ in the run's hands · ○ waiting, dashed — coupled); "
        "filled — on a line; the colour is the stage; a click opens the car"
    ),
    "web.slot.n": "line {n}",
    "web.slot.in_slot": "on the line {age}",
    "web.slot.no_agent": "no agent",
    "web.slot.no_agent_car": "no agent: {depot2} agents start {ref} --role build",
    "web.slot.and_more": "and {n} more",
    "web.slot.over": "⚠ over the limit: {used} of {max} taken",
    "web.slot.all_taken": "all taken: 0 of {max} free",
    "web.slot.title_h": "Lines",
    "web.slot.next_none": "no one next: trains next is empty",
    "web.agent.runs": "running {t}",
    "web.agent.ran": "ran {t}",
    "web.agent.unsettled": "not settled",
    "web.agent.no_actions": "no actions yet",
    "web.agent.last": "last: {action}",
    "web.agent.run_id": "run id",
    "web.agent.started": "started {at}",
    "web.agent.stack": "stack {slot} {object}",
    "web.agent.forced": "⚑ gates with --force",
    "web.agent.none": "{id}: no such agent ({depot2} agents --all)",
    "web.agent.h": "Agent",
    "web.agent.finished": "Finished",
    "web.agent.stopped": "Stopped",
    "web.agent.role": "Role",
    "web.agent.by": "Who",
    "web.agent.started_k": "Started",
    "web.agent.how_long": "How long",
    "web.agent.week_k": "The usage window at the start",
    "web.agent.week": "{pct} % (stop {stop} %)",
    "web.agent.gates_k": "Gates",
    "web.agent.gates_forced": "passed with --force: {why}",
    "web.agent.stack_k": "Stack",
    "web.agent.not_attached": "not attached",
    "web.agent.turns_k": "Turns",
    "web.agent.actions_n": "actions {n}",
    "web.agent.spent_k": "Spent",
    "web.agent.actions_h": "Last actions",
    "web.agent.actions_of": "({n} of {total})",
    "web.agent.no_transcript": "no transcript: the agent is not attached",
    "web.agent.cars_k": "Cars",
    "web.agent.queue": "cars (locomotive {lead}): {items}",
    "web.agent.ctx_cap": "context {now} (peak {max}) of {cap}",
    "web.agent.ctx": "context {now} (peak {max})",
    "web.agent.unbooked": "({left} not booked yet)",
    "web.agent.none_booked": "(not booked on the cars yet)",
    "web.agent.spent_part": "{spent}: booked on the cars {booked}, not yet {left} ({n} turns)",
    "web.agent.spent_booked": "{spent}, all booked on the cars",
    "web.agent.spent_none": "{spent}, not booked on the cars yet: booked when it hands back",
    "web.agent.ctx_k": "Context",
    "web.agent.ctx_full": "now {now}, peak {max}, ceiling {cap} (agents.ctx_max)",
    "web.agent.ctx_full_nocap": "now {now}, peak {max}",
    "web.agent.files_k": "The run's files",
    "web.agent.files": "(in artifacts.dir; listed on the {go} tab)",
    "web.agent.rules_k": "Rules",
    "web.agent.rules": "(rules.files, or the role's own rules.roles; their texts on the {go} tab)",
    "web.agent.in_run_of": "in the run of the locomotive {lead}",
    "web.agent.paused": "paused ({why})",
    "web.agent.paused_k": "Paused",
    "web.agent.hand_from": "taken over from {id}",
    "web.agent.hand_from_k": "Taken over from",
    "web.agent.hand_to": "handed over to {id}",
    "web.agent.hand_to_k": "Handed over to",
    "web.agents.live": "live agents: <b>{n}</b>",
    "web.agents.live_split": "(on lines {slots}, on sidings {out})",
    "web.agents.ended": "finished and stopped: <b>{n}</b>",
    "web.agents.stop_at": "a new agent while the usage window is below {pct} % (usage.stop_at)",
    "web.agents.out": "Sidings — live outside the lines",
    "web.agents.recent": "Recent",
    "web.agents.none_ended": "no finished agents yet: {depot2} agents --all",
    "web.agents.legend": (
        "State: working — new lines in the transcript; silent — no line for over {silent} min "
        "(agents.silent_min); awaits background — its turn ended while background work of its own runs: "
        "alive, it resumes when that work is done; finished — the transcript is closed, the spend is booked to the car "
        "(not settled — not booked yet: {depot2} agents settle); "
        "stopped — {depot2} agents stop; not attached — no {depot2} agents attach. The spend is from "
        "the transcript, in %UW and MTok."
    ),
    "web.dec.count_found": "found {n} of {total}",
    "web.dec.none": "no decisions yet",
    "web.dec.note": (
        "Newest on top. <code>{depot2} decide</code> writes them; here they are only shown (<code>{depot2} "
        "decisions</code>)."
    ),
    "web.q.stopped_at": "stopped at {point}",
    "web.q.points_left": "points left {n}: {points}",
    "web.q.no_points_left": "no points left",
    "web.q.in_slot": "on a line",
    "web.q.waits": "waits",
    "web.q.who": "who: {who}",
    "web.q.why": "why: {v}",
    "web.q.forecast": "forecast: {v}",
    "web.q.threshold": "threshold: {v}",
    "web.q.called_by": "called by: {who}",
    "web.q.ran_in": "ran in {v}",
    "web.q.added": "added {at}",
    "web.q.source": "from: {ref}",
    "web.q.notes_n": "notes {n}",
    "web.q.links_n": "links {n}",
    "web.q.notes_k": "notes:",
    "web.q.links_k": "links:",
    "web.q.tstack_lim": "lines {slots}/{max} · waiting {queue}/{queue_max}",
    "web.q.closed_n": "closed {n}",
    "web.q.total": "· all {n}",
    "web.q.overview_h": "The queues' board",
    "web.q.col_queue": "Queue",
    "web.q.col_open": "Open",
    "web.q.col_head": "On top",
    "web.art.h": "The cars' files",
    "web.art.off": "off: the config sets no artifacts.dir",
    "web.art.missing": "the folder {dir} is not there yet (the first agents start makes it)",
    "web.art.empty": "no folder yet",
    "web.art.no_car": "no car",
    "web.art.line": "folder {dir} · folders {n} · files {files} · {size}",
    "web.art.only_list": (
        "only a list: the web view serves no file; agents start makes a car's folder, nothing in depot2 deletes there"
    ),
    "web.art.hint": "a click on a row lists its files",
    "web.art.cut": "≥: at least (the listing stopped early)",
    "web.art.files_more": "files not listed: {n} (the newest {shown} are)",
    "web.rules.line": "files {n} · shown {shown} · read only: the rules are the project's files (rules.files)",
    "web.rules.none": "no rules: the config's rules.files names no file",
    "web.rules.own": "a list of their own (rules.roles): {roles}; any other role: rules.files",
    "web.rules.not_shown": "not shown: {why}",
    "web.rules.cut": "only the first 2 MB are shown",
    "web.rules.in_text": "in the text",
    "web.q.hint": (
        "trains, tracks, the agents' stack and the merge queue are on their own tabs; the "
        "<code>depot2</code> commands edit the queues, here they are only shown"
    ),
    "web.q.hint_closed": (
        "trains, tracks, the agents' stack and the merge queue are on their own tabs; the "
        "<code>depot2</code> commands edit the queues, here they are only shown (the closed ones: "
        'tick "closed")'
    ),
    "web.pc.active": "in force <b>{n}</b>",
    "web.pc.replaced": "replaced {n}",
    "web.pc.dropped": "dropped {n}",
    "web.pc.third": "third check: {checks} (<code>{depot2} principles checks</code>)",
    "web.pc.none": "none",
    "web.pc.file": "the file is built from the depot: <code>{file}</code>; edit with <code>{depot2} principles</code>",
    "web.pc.no_file": "no principles in the depot yet: <code>{depot2} principles import FILE</code>",
    "web.pc.third_title": "third check: {depot2} principles checks",
    "web.pc.gates": "gates",
    "web.pc.score": "score",
    "web.pc.words": "owner's words: {n}",
    "web.qa.h": "Defects and claims",
    "web.qa.repair_title": "a repair car",
    "web.qa.repair": "repair",
    "web.qa.repair_ref": "repair {ref}",
    "web.qa.bug": "bug {bug}",
    "web.qa.returns_title": "returns to build after handing in (defects)",
    "web.qa.returns": "defects {n}",
    "web.qa.claims_title": 'defects in production after "arrived" (claims)',
    "web.qa.claims": "claims {n}",
    "web.qa.claim_line": "#{n} {date}: {why}",
    "web.qa.claim_ref": "{of} #{n}: {why}",
    "web.qa.moved_to": "moved to {to}",
    "web.qa.repair_k": "Repair",
    "web.qa.fixes_ref": "fixes {ref}",
    "web.qa.culprit_none": "culprit not found",
    "web.qa.bug_k": "Bug (BUGS.md)",
    "web.qa.returns_k": "Defects: returns to build",
    "web.qa.before_stages": "({object}, before the stages)",
    "web.qa.claims_k": "Claims (a defect in production)",
    "web.qa.fixes_claims": "Fixes claims",
    "web.hist.none": "no history: the stage by the car's place",
    "web.hist.when": "when",
    "web.hist.stage": "stage",
    "web.hist.by": "by",
    "web.hist.why": "why",
    "web.hist.off_route": "off the route",
    "web.hist.return": "defect: back to build",
    "web.marks.legend": (
        'priority 1: gates (each has a line, none is "violated"); priority 2: score: ok +1, n/a 0, violated -1'
    ),
    "web.marks.counts": "ok {ok} · n/a {na} · violated {bad} · not checked {none}",
    "web.marks.h_principle": "principle",
    "web.marks.h_priority": "priority",
    "web.marks.h_mark": "mark",
    "web.marks.h_line": "line",
    "web.marks.h_by": "from",
    "web.marks.m222": "222 — contradictions and known mistakes",
    "web.marks.m222_searched": "searched",
    "web.marks.m222_none": "no findings",
    "web.marks.p1": "1: gates",
    "web.marks.p2": "2: score",
    "web.marks.h_author": "author",
    "web.marks.h_checker": "checker",
    "web.marks.h_counted": "counted",
    "web.panel.close": "close",
    "web.panel.back_car": "← to the car",
    "web.panel.back_agent": "← to the agent",
    "web.panel.old_ref": "{old} is an old number: the car moved, now {car}",
    "web.panel.moves": "May move to: {moves}",
    "web.panel.no_moves": "nowhere further",
    "web.panel.handed": "Handed in by the agent: {v}",
    "web.panel.ask_answered": "question {n}: {q} — answer: {answer}",
    "web.panel.ask_open": "question {n}: {q} (open)",
    "web.panel.project": "a project is required ({why}): {state}",
    "web.panel.project_passed": "the stage passed",
    "web.panel.project_skipped": 'there was no "project" stage',
    "web.panel.docs": "docs needed ({need}): {word}",
    "web.panel.waits_h": "Waiting for",
    "web.panel.waits_none": "waits for nothing",
    "web.panel.car": "Car",
    "web.panel.object": "object {ref}",
    "web.panel.track": "Track",
    "web.panel.from": "Came from",
    "web.panel.moved": "Moved",
    "web.panel.train": "Train",
    "web.panel.none": "none",
    "web.panel.prio": "Priority",
    "web.panel.prio_hint": "of 10 (10 is the most important): <code>{depot2} priority {ref} N</code>",
    "web.panel.size": "Size",
    "web.panel.effort": "Effort (estimate / actual)",
    "web.panel.status": "Status",
    "web.panel.where": "Where",
    "web.panel.docs_k": "Docs",
    "web.panel.docs_off": "not needed (the car's flag)",
    "web.panel.branch": "Branch",
    "web.panel.after": "After",
    "web.panel.dod": "Handed in (DoD)",
    "web.panel.agents": "Agents",
    "web.panel.added": "Added",
    "web.panel.started": "Started",
    "web.panel.finished": "Finished",
    "web.panel.marks_h": "Marks by the principles",
    "web.panel.rec_object": "object",
    "web.panel.notes_h": "Notes",
    "web.panel.hist_h": "Stage history",
    "web.panel.obj_hist_h": "History of the object {object}",
    "web.panel.other_h": "Other fields",
    "web.panel.brief": "Brief",
    "web.panel.no_brief": "no brief",
    "web.panel.cut": "(cut: over 2 MB)",
    "web.panel.raw": "All data ({cmd})",
    "web.panel.gone": "{ref}: no longer on the board.",
    "web.panel.place": "Place",
    "web.panel.merge_entry_h": "The merge queue entry",
    "web.panel.ctx": "Context",
    "web.panel.ctx_now": "now {n} ({by})",
    "web.panel.ctx_last": "last booked {n} ({by})",
    "web.panel.ctx_max": "peak {n} ({by})",
    "web.loco.name": "locomotive",
    "web.loco.aria": "locomotive {ref}",
    "web.loco.model_title": (
        "the model and the effort it is best run with (locomotive.model, "
        "locomotive.effort; another one: tracks car set --model --effort --why)"
    ),
    "web.loco.no_model": "no model named",
    "web.loco.why": "why: {why}",
    "web.loco.pulls": "pulls {k}/{n}",
    "web.loco.pulls_title": "the cars it pulls of its model's capacity (locomotive.capacity)",
    "web.loco.no_run": "no run yet",
    "web.loco.ctx": "context {now} of {cap}",
    "web.loco.ctx_nocap": "context {now}",
    "web.loco.spend": "spend {spent} ({id})",
    "web.loco.none": "pulls no car",
    "web.loco.rides": "rides {lead}",
    "web.loco.rides_run": "rides {lead} in {id}",
    "web.loco.mark.done": "handed in",
    "web.loco.mark.hands": "in the run's hands",
    "web.loco.mark.waits": "waiting",
    "web.loco.forced": "coupled past the gates: {why}",
    "web.loco.legend": "✓ handed in · ▶ in the run's hands · ○ waiting; a car's spend is what the run booked on it",
    "web.loco.model_k": "Model",
    "web.ctx.title": "context {now} of the ceiling {cap} (agents.ctx_max); the bar warns from 70 %, alarms from 90 %",
    "web.ring.title": "context {now} of the ceiling {cap} (agents.ctx_max); the ring warns from 70 %, alarms from 90 %",
    "web.engine.ctx": "<b>{now}</b> / {cap}",
    "web.engine.ctx_nocap": "<b>{now}</b>",
    # the frame: the line of stations, the alerts under it, (i), the empty line, the chips
    "web.line.aria": "the route's stages: the cars on each",
    "web.line.title": "{stage}: {n} — on the board",
    "web.line.folded": "folded",
    "web.limit.paths": "lines",
    "web.alert.aria": "what needs attention",
    "web.alert.ctx_over": "over the context ceiling: {ids}",
    "web.alert.ctx_near": "near the context ceiling: {ids}",
    "web.alert.state": "{state}: {ids}",
    "web.alert.unsettled": "not settled: {ids}",
    "web.alert.takes": "a free line takes {refs}",
    "web.alert.no_free": "no free line: {used} of {max} taken",
    "web.alert.over": "lines over the limit: {used} of {max} taken",
    "web.alert.merge_last": "the merge queue is empty · the last {pr} at {at}",
    "web.help.aria": "what it is and its commands",
    "web.help.commands": "Commands: {cmds}",
    "web.empty.line": "Empty: {list}",
    "web.empty.not_found": "Not found: {list}",
    "web.top.all_short": "all",
    "web.chip.open": "open {name}",
    # --- the locomotive (locomotive.py): a car that pulls others in one branch, one line, one PR ---
    "gates.gate.fit": "the fit",
    "gates.gate.capacity": "the capacity",
    "loco.lead_rides": "{lead} rides {other}: a pulled car pulls none",
    "loco.lead_done": "{lead} is {status}: a locomotive that arrived or was scrapped pulls nothing",
    "loco.self": "{lead} is the locomotive itself",
    "loco.already": "{ref} rides {lead} already",
    "loco.other_lead": (
        "{ref} rides {other}: a car rides one locomotive ({depot2} tracks car uncarry {other} {ref} --why «…» first)"
    ),
    "loco.is_lead": "{ref} is a locomotive itself (it pulls {n}): a locomotive is not pulled",
    "loco.car_done": "{ref} is {status}: nothing left to pull",
    "loco.own_object": (
        "{ref} has a stack object of its own, {st}: it rides alone ({depot2} stack done {st} --car back first)"
    ),
    "loco.own_run": "{ref} is {status} on its own: it rides alone",
    "loco.own_pr": (
        "{ref} has a PR of its own, #{pr}: a locomotive has one PR ({lead}'s); coupled, it takes "
        "{lead}'s and leaves #{pr} in its history"
    ),
    "loco.branch_taken": "{ref} rides {lead}'s branch {branch} (its own, {was}, is kept in its history)",
    "loco.pr_left": "{ref}: its own PR #{pr} is kept in its history; its PR is {lead}'s",
    "loco.branch_named": "{lead} had no branch: {branch}, by the name rule — the one its cars ride",
    "loco.branch_follows": (
        "{ref} rides {lead}'s new branch {branch} (its previous one, {was}, is kept in its coupling and history)"
    ),
    "loco.branch_queued": (
        "{ref} (in the queue of {id}) rides {lead}'s new branch {branch} (its previous one, {was}, is kept in its "
        "history)"
    ),
    "loco.branch_rides": "{ref} rides {lead}'s branch {branch}",
    "loco.branch_own": (
        "{ref} rides {lead}: its branch is {lead}'s, {lead_branch} — a locomotive and its cars ride one branch"
    ),
    "loco.branch_force_hint": "Another branch for it alone only with a reason: {cmd} --force --why «…»",
    "loco.branch_forced": (
        "{ref}: a branch of its own, {branch}, not {lead}'s — forced ({why}); agents next gives it "
        "to the run only with --force too"
    ),
    "loco.other_area": "another area: {ref} is «{area}», {lead} pulls «{lead_area}» ({depot2} tracks car set REF --area …)",
    "loco.size": "size {size}: {ref} — a locomotive pulls {sizes} (locomotive.sizes)",
    "loco.no_size": "none",
    "loco.solo": "{ref} rides alone ({solo}: locomotive.solo)",
    "loco.no_brief": "{lead} has no brief: a pulled car's DoR is a section of its own there",
    "loco.no_section": "{ref} has no section in the brief of {lead} (a heading that names {ref})",
    "loco.questions": "{ref}: open questions ({n}): {list}",
    "loco.after": "{ref} waits for {waits}",
    "loco.capacity": "{lead} pulls {has} of {cap} already ({model}: locomotive.capacity)",
    "loco.bad_at": "--at is a place in the coupling, 1-{n}",
    "loco.twice": "{ref} is named twice",
    "loco.wont_pull": "{lead} won't pull {ref}: {text}",
    "loco.pulls": "{lead} pulls {ref} — {n} of {cap}",
    "loco.pulls_forced": "{lead} pulls {ref} — {n} of {cap}, forced past: {text}",
    "loco.force_hint": "To couple anyway, give a reason: {cmd} --force --why «…»",
    "loco.uncarry_why": "tracks car uncarry needs a reason: --why «…»",
    "loco.not_pulled": "{ref} does not ride {lead}",
    "loco.arrived_with": "{ref} is {status} with {lead}: it stays in its coupling",
    "loco.uncarried": "{ref} is off {lead}: back on its track, {status}, «{stage}»; {lead} pulls {n} of {cap}",
    "loco.left_queue": "{ref} is out of the queue of {id} too",
    "loco.started_stays": (
        "{ref} was in the hands of {id}: its turns stay booked on it; its commits on the run's branch "
        "are the run's to revert"
    ),
    "loco.not_queued": "{ref} is not in the queue of {id}: {why}",
    "loco.queued": "{ref} is in the queue of {id} too, {n} of {total}",
    "loco.show_rides": "Rides {lead} «{title}»: its locomotive's line, branch and PR; its status and stage follow it.",
    "loco.show_model": "Model: {model}, effort {effort}{why}.",
    "loco.why_part": " (why: {why})",
    "loco.ctx_part": "; context {now} of {max} ({id})",
    "loco.show_head": "Locomotive {ref}: model {model}, effort {effort}{why}; pulls {k}/{n}{ctx}:",
    "loco.show_none": "{ref} pulls no car",
    "loco.short": "{ref} — model {model}, effort {effort}, pulls {k}/{n}: {cars}",
    "tracks.follows_why": "follows its locomotive {lead}",
    "tracks.follows_line": "{ref} follows {lead}: {status}, «{stage}»",
    "tracks.lead_scrapped_why": "its locomotive {lead} was scrapped",
    "tracks.lead_scrapped_left": "{ref} is off the scrapped {lead}: back on its track, {status}, «{stage}»",
    "tracks.rides_status": (
        "{ref} rides {lead}: its status follows it (to go alone: {depot2} tracks car uncarry {lead} {ref} --why «…»)"
    ),
    "tracks.rides_stack": (
        "{ref} rides {lead}: it goes into the stack with its locomotive ({depot2} tracks car stack "
        "{lead}); to go alone: {depot2} tracks car uncarry {lead} {ref} --why «…»"
    ),
    "tracks.why_with_model": "--why goes with --model or --effort",
    "tracks.model_needs_why": "not the default only with a reason: {what} — --why «…»",
    "tracks.default_word": "default",
    "tracks.status_rides": "rides {lead}: {status}",
    "stages.rides": (
        "{ref} rides {lead}: its stage follows its locomotive ({depot2} car stage {lead} …); --force "
        "--why «…» moves it alone"
    ),
    "trains.what_lead": "[locomotive, pulls {k}/{n}] {title}",
    "trains.what_rides": "↳ {title} (rides {lead})",
    "trains.locos_head": "Locomotives:",
    "agents.rides_build": (
        "{ref} rides {lead}: it is built in its locomotive's run ({depot2} agents start {lead} --role build)"
    ),
    "agents.own_branch_rides": "it rides {lead}",
    "agents.lead_not_queued": "{ref} is not in the queue: {why}",
    "agents.lead_delivered": (
        "{ref} is not in the queue: handed in by {by} ({at}); to give it again — {depot2} agents carry {id} {ref}"
    ),
    "cli.agent_model": "{car}: model {model}, effort {effort} (what it is best run with)",
    "cli.agent_model_from": "{car}: model {model} ({src}), effort {effort}",
    "agents.model_from.car": "the car's own",
    "agents.model_from.locomotive": "a locomotive's, locomotive.model",
    "agents.model_from.role": "its role's, models.{role}",
    "agents.model_from.config": "the config's, model",
    "cli.agent_lead_queue": "{id}: the cars its locomotive pulls are its queue ({n}): {cars}",
    "cli.help.car_area": "its area (a locomotive pulls cars of one area; default: its track's id)",
    "cli.help.car_model": "the model it is best run with as a locomotive ('' clears; not the default: with --why)",
    "cli.help.car_effort": "the effort it is best run with as a locomotive ('' clears; not the default: with --why)",
    "cli.help.car_model_why": (
        "why another model or effort than the default (locomotive.model, locomotive.effort), "
        "or, with --force, why a pulled car's branch is not its locomotive's"
    ),
    "cli.help.car_branch_force": (
        "with --branch and --why: a pulled car's own branch, other than its locomotive's "
        "(a soft gate, recorded as forced)"
    ),
    "cli.help.car_pr": (
        "its PR (its live stack object's too): N, or its URL — the repo it is open in is kept (pr_repo); none clears "
        "it, the old one kept in pr_was"
    ),
    "cli.help.pr_arg": (
        "its PR: N, or its URL https://github.com/OWNER/NAME/pull/N — the repo it is open in is kept (pr_repo), "
        "a bare number is found where it is open as before"
    ),
    "cli.help.car_carry": (
        "couple cars to a locomotive: it pulls them in one branch, one line and one PR; the answer "
        "«pulls» or «won't pull: why» (the fit, the pulled car's DoR, the capacity), soft gates"
    ),
    "cli.help.car_uncarry": "a car off its locomotive, with why: back on its track, its own status and stage",
    "marks.read_carried": "{ref} (pulled): the PR's section — {text}",
    "marks.read_carried_own": "{ref} (pulled): its own section — {text}",
    "web.lines.k": "line",
    "web.lines.free_k": "lines",
    "web.lines.free": "free",
    "web.lines.n_show": "{n} · show",
    "web.lines.ring_note": "the ring: the agent's context against the ceiling {cap}",
    "web.lines.recent_show": "recent: {n} · the last {id} {what} · show",
    "web.lines.recent_hide": "recent · fold",
    "web.pass.name": "the car's passport",
    "web.pass.since": "since {at}",
    "web.pass.gate_h": "Gate {gate} → {stage}",
    "web.pass.facts_h": "Facts",
    "web.q.board_empty": "empty: {list}",
    "web.art.files_size": "files: {n} · {size}",
    "web.art.group_n": "at work {live} · arrived {arrived}",
    "web.art.n_size": "folders: {n} · {size}",
    "web.art.by_train": "by train · the arrived folded",
    "web.art.idle_show": "trains and tracks with no work: {n} (folders: {folders}) · show",
    "web.art.idle_hide": "trains and tracks with no work · fold",
    "web.art.none_n": "folders: {n}",
    "web.top.lang": "the web view's language",
    "web.lang.ru": "Russian",
    "web.lang.en": "English",
    "exits.what_empty": "what left is empty: name the range, the ref or the text's id",
    "exits.what_long": "what left is longer than {n} characters: one short line",
    "exits.bad_path": "a path is a name of letters, digits, . _ - (at most 64), got {got}",
    "exits.bad_verdict": "the verdict is one of {verdicts}, got {got}",
    "exits.bad_since": "--since: a date (2026-12-01), a moment (2026-12-01T10:00:00+02:00) or days back (7d), got {got}",
    "exits.heading": "## Exits",
    "exits.empty": "No exits logged.",
    "exits.table": "| when | path | what | verdict | by |",
    "exits.board_heading": "### Exits",
    "exits.quiet": "- {path}: no exit for {days} days (last: {last})",
    "exits.never": "never",
    "exits.logged": "exit logged: {path} — {verdict}",
    "config.exits_stale_days": "exits_log.stale_days must be a whole number of days, at least 1",
    "config.exits_paths": "exits_log: paths is a list, and it and backup_path, head_path are names of letters, digits, . _ - (at most 64)",
    "cli.cmd.exits": "the log of the ways out: log a row, show the rows",
    "cli.cmd.exits.log": "one row: when (now), the path, what left, the verdict, who",
    "cli.cmd.exits.show": "the rows, newest first; --since, --path, --limit, --json",
    "exits.check_heading": "## Exits map",
    "exits.map_empty": "No ways out in the map.",
    "exits.map_table": "| path | kind | where | gate |",
    "exits.check_ok": "All {n} ways out have a gate and a recent row.",
    "exits.no_gate": "- {path}: no gate",
    "exits.unmapped": "- {path}: known to the depot, not in the map",
    "exits.unlogged": "- {path}: has a gate but no row within the window (last: {last})",
    "exits.bad_last": "{path}: the last row is {verdict} ({at}), it must be clean · {where} · rows: {depot2} exits show --path {path}",
    "exits.silent": "{path}: no row for {days} days (last: {at}, {verdict}) · {where} · rows: {depot2} exits show --path {path}",
    "exits.red": "**Red:** {line}",
    "exits.verdict.clean": "clean",
    "exits.verdict.dirty": "dirty",
    "exits.verdict.error": "error",
    "exits.verdict.skipped": "skipped",
    "config.exits_map": "exits is a list of {{name, kind, where, gate}} (and, if given: logged, last, stale_days)",
    "config.exits_map_name": "exits: a name is unique and made of letters, digits, . _ - (at most 64), got {got}",
    "config.exits_map_kind": "exits: {name}: kind is one of {kinds}",
    "config.exits_map_text": "exits: {name}: {field} is a short non-empty line (logged: true or false)",
    "config.exits_map_last": 'exits: {name}: last is "clean" or left out',
    "config.exits_map_days": "exits: {name}: stale_days is a whole number of days, at least 1",
    "cli.cmd.exits.check": "the map of the ways out: exit 1 on a way with no gate, no recent row, no place in the map or, where the map asks, a last row that is not clean",
    "cli.arg.exits.path": "the way out's name",
    "cli.arg.exits.what": "what left: a range, a ref or a text's id (one short line)",
    "cli.arg.exits.verdict": "how it went",
    "cli.arg.exits.by": "who or what did it (default: the command)",
    "cli.arg.exits.since": "from a date, a moment or days back (7d)",
    "cli.arg.exits.show_path": "only this path's rows",
    "cli.arg.exits.limit": "at most this many rows",
}
