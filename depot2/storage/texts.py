"""The depot's texts in its database (storage schema 4): each with its versions, found by the one search index.

One rule says what is a text: bytes that decode as strict UTF-8, hold no NUL and are at most `texts.max_bytes` long.
Everything else stays a file (a picture, an archive, a binary, a file over the limit). The content decides; a file's
extension decides only which files a walk over a folder the depot does not own takes (`texts.extensions`, walk()).

A text has a key, by one rule from its path (key_of): at a place of the depot's own texts, that place
(`rounds/<id>/report.md`); any other path, itself (absolute, as a car's brief). No key is a folder of another's (the
export writes each key as a file). Its head (`texts`) says what it is and which version is current; its versions
(`text_versions`, append-only) name their bodies by sha256; a new version is written only when the bytes differ. One
rule keeps the bodies: the same bytes are kept once (`text_bodies`, by sha256), whichever paths hold them — a copy of a
text at another path is a head of its own over the same body, found by its path and by the search, costing a head and
a version row. Each body some head shows now is cut into chunks at its headings (`text_chunks`: byte offsets into that
body, derived) and the one search index reads them beside the records' entities through the view `search_rows`
(storage/sqlite.py), by the owner and name of every head that shows it: a copy is found by its owner and its name as
the text it copies is, and a hit (a body) names every head that shows it. The depot's records keep keys or paths,
never a body: a body is read lazily, by its key, once per unit of work.
"""

import hashlib
import json
import os
import re
import stat as stat_

from ..config import DEFAULTS
from ..i18n import command, t

# The chunks' row ids start here (2^40): the search index's rows of the records' entities lie below. The one place of
# this number: the schema's CHECK (storage/sqlite.py) and every query that tells a chunk from a record take it here.
CHUNK_BASE = 1 << 40
# A section of a text longer than this (characters) is cut again at its last blank line within it, else at the limit:
# a bigger chunk ranks a long section lower (bm25 weighs by length) and makes its excerpt vaguer, a smaller one splits
# paragraphs. Changing it changes every text's chunks: `search --rebuild` makes them anew (`db check` says so until).
CHUNK_CHARS = 2000
# A blank line nearer than this (characters) to the start of the chunk being cut is not taken as its end: the chunk
# would be a crumb; it ends at CHUNK_CHARS instead. At most CHUNK_CHARS.
CHUNK_CUT_MIN = 500
TITLE_CHARS = 200  # a text's title (its first heading, else its name): cut to this
# A chunk's title, «the text's title > its section» (two titles and the mark): cut to this.
CHUNK_TITLE_CHARS = 400
READ_BATCH = 500  # read_many asks for this many keys in one query (well under SQLite's host parameter limit)
FETCH_ROWS = 256  # a query whose rows carry bodies (db check) is read this many rows at a time
# What a text is: the briefs, rules, documents, decisions, a round's input, a brainstorm's topic, an order's result,
# the table of defects, a car's file; born in the depot: a round's or a reflection's texts, a character's, a merge
# resolution, an archive of before.
BRIEF_KIND = "brief"  # a car's or an object's brief (briefs.py)
RULE_KIND = "rule"  # a rule of the depot (rules.py)
# Born in the depot, each by its path there (storage.depot_text):
ROUND_KIND = "round"  # a round's bundle, prompts and report
REFLECTION_KIND = "reflection"  # a reflection's prompts
CHARACTER_KIND = "character"  # a character's spec, portrait and its English summary
RESOLUTION_KIND = "resolution"  # a prepared merge resolution that is UTF-8
ARCHIVE_KIND = "archive"  # an archive of before (the trains' and the queues' files, exports/, seed/)
TOPIC_KIND = "topic"  # a brainstorm's topic, written by the depot as the team's proposal is approved
# Of the project, each by its path: a car's file in the folder of its run (the one kind a git export leaves out: a run's
# own notes and logs, not the depot's data; the database's snapshot keeps them).
FILE_KIND = "file"
DOC_KIND = "doc"  # a document of web.docs.dirs (textsrc.document, textsrc.documents) or of the topics folder (topics)
DECISIONS_KIND = "decisions"  # the newest file bundle.decisions_glob names (textsrc.decisions)
INPUT_KIND = "input"  # a round's --input and --context
BUGS_KIND = "bugs"  # the table of defects (repair.bugs)
RESULT_KIND = "result"  # an order's result that is a text, written by the depot (`order done`)
# The kinds of the folders a walk meets: a file there that is not a text (binary, over the limit, unreadable) stays a file,
# `sync` counts it (`kept`), it is no refusal; a source the settings name by its file is refused.
WALKED_KINDS = (DOC_KIND, FILE_KIND)
# The kinds whose content decides whether a file is a text: one that is not (a picture) is a file by design, never a
# refusal (migrate's walk of the tree; `sync`, which counts it as a walked folder's: `kept`).
CONTENT_KINDS = (RESOLUTION_KIND, RESULT_KIND)
KEPT_KINDS = (*WALKED_KINDS, *CONTENT_KINDS)  # sync: a file of these kinds that is no text is counted (`kept`)
EXPORT_SKIP_KINDS = (FILE_KIND,)  # the kinds `push`'s export into the depot's git leaves out (export_items(skip_kinds))
# Every kind, the strongest first: the one order that says which kind a text has when two sources name it (kind_of).
# Born in the depot first (a file never names them: source_of); then what a record or a setting names by its file (a
# brief, a rule, the table of defects, the decisions, a document); a round's input, which one command took; last a
# car's file, which only the walk over its run's folder met (the one kind the git export leaves out).
# BORN_KINDS: the kinds born in the depot, which only the depot writes (never `texts put --kind`: a file given one
# would hold the strongest kind with a source).
BORN_KINDS = (TOPIC_KIND, RESULT_KIND, ROUND_KIND, REFLECTION_KIND, CHARACTER_KIND, RESOLUTION_KIND, ARCHIVE_KIND)
KINDS = (
    *BORN_KINDS,
    BRIEF_KIND,
    RULE_KIND,
    BUGS_KIND,
    DECISIONS_KIND,
    DOC_KIND,
    INPUT_KIND,
    FILE_KIND,
)
EXPORT_HEADS = "texts.json"  # the export (migrate.export_texts): the heads and their versions' data, no body
EXPORT_BODIES = "texts"  # texts/<name>: each text's current body, its bytes as they are
EXPORT_VERSIONS = "texts-versions"  # texts-versions/<name>/<NNNN>: each version before the current one
EXPORT_VERSION_DIGITS = 4  # an earlier version's file name: its number, zero-padded to this many digits
RE_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t#]*$")
RE_BLANK = re.compile(r"\n[ \t]*\r?\n")  # a blank line (LF or CRLF, or only spaces): where a long section is cut
# A head's columns, as the export carries them: mtime is its source's as last read (ns), so a restored depot tells
# a source changed since from one as it was without reading it.
HEAD_COLUMNS = "key,kind,owner,source,version,sha256,bytes,lines,title,at,by,gone,mtime"


class NotText(ValueError):
    """The bytes are not a text by the rule (not strict UTF-8, a NUL, over the limit): they stay a file."""


# What stops a file from becoming a text, for every importer (the brief's meeting, the rules, the data step, `texts
# put|sync`): not a text by the rule, or a file that cannot be read (permission, a directory...). A file that is not
# there at all is a FileNotFoundError, which an importer may say apart.
REFUSED = (NotText, OSError)


class ScanRefused(NotText):
    """The depot's scan (gates.scan) did not let a new version in: not clean, or it could not say. Its words name the
    text and never a finding.
    """


def rank(kind):
    """A kind's place in KINDS, the strongest 0 (a kind KINDS does not know, an old database's: after all of them): the
    one order of kind_of and of a body's copies in a search's hit (storage.search: the strongest names it).
    """
    return KINDS.index(kind) if kind in KINDS else len(KINDS)


def kind_of(held, given):
    """(kind, owner) of a text a source names as `given` ((kind, owner) as the source has them) when the database holds
    it as `held` ((kind, owner); None: not yet): the stronger kind by KINDS (rank) with the owner of the side that has
    it, so a weaker source never lowers the kind nor takes the owner — a brief in a run's folder stays its car's brief
    when the run closes, edited there or not; one a round takes as its --input too. The one decision, made in
    Texts.write, whose every writer hands it the source's kind and owner as they are (meet, import_file, sync, `texts
    put`, a run's folder at its end); `sync` asks it only beforehand (whether a source changes what is held: read then
    even as last read; how a file that is no text is counted), the sources' listing (textsrc.sources) to keep the
    stronger of two sources of one file.
    """
    return given if held is None or rank(given[0]) <= rank(held[0]) else held


def refusal(e, where):
    """The words for what a file met (one of REFUSED): the one set of words of every importer and reader — no file
    there; a file that cannot be read (its name and the system's words: permission, a loop of links...); a file that is
    no text (the rule's own words, which name it: it stays a file).
    """
    if isinstance(e, FileNotFoundError):
        return t("texts.missing", where=where)
    if isinstance(e, OSError):
        return t("texts.unreadable", where=where, why=e.strerror or e)
    return str(e)


def _count(out, said, key):
    """sync's answer (out) for a text met: «same» counted, any other (changed, back) named."""
    if said == "same":
        out["same"] += 1
    else:
        out[said].append(key)


def _refuse(out, key, path, kind, e):
    """sync's answer (out) for a file it could not take (e: one of REFUSED), by the kind it has (kind_of): a walked
    folder's file, or an order's result, that is no text is counted and stays a file (KEPT_KINDS); any other is
    refused, named (a brief kept in a run's folder is).
    """
    if kind in KEPT_KINDS:
        out["kept"] += 1
    else:
        out["refused"].append((key, refusal(e, path)))


def refused_words(err, where):
    """The words of what a meeting met (Texts.meet's error) when the last version stays because of it — no file there,
    a file that is no text now or cannot be read (refusal) — in the one phrase that says the last version is read
    (texts.last_version: a command's line, a run's hand-over, a brief's, a rule's, a round's input, the table of
    defects'); None for none. Asked only where the database holds a version: with none, the refusal alone is the error
    (no file there: textsrc.not_imported's words).
    """
    if err is None:
        return None
    return t("texts.last_version", why=refusal(err, where))


# The metadata key that says the data step `texts` of `migrate` (the files the records and the settings name come in)
# has run: a depot born at this storage schema has it from its start (sqlite.py, remote.py), one moved from schema 3
# gets it from the step.
STEP_TEXTS = "data_step.texts"
# The metadata key that says the data step `tree` of `migrate` (the texts a depot2 of before left in the depot's tree
# as files come into the database: storage.depot_text) has run; a depot born with it has it from its start.
STEP_TREE = "data_step.tree"
DATA_STEPS = (STEP_TREE, STEP_TEXTS)  # migrate's data steps in their order, each known by its mark (steps_due)


# The records that name a brief by path (storage/rows.py), written once for every query that asks who names one: a car
# (`CAR_REFS`: the car, its track; its ref is `CAR_REF`) and a stack object. BRIEF_OWNERS: (brief, ref) of each.
CAR_REFS = "cars c JOIN tracks t ON t.record_id=c.track_record_id"
CAR_REF = "t.id || ':' || c.n"
BRIEF_OWNERS = (
    f"SELECT c.brief AS brief, {CAR_REF} AS ref FROM {CAR_REFS} WHERE c.brief IS NOT NULL AND c.brief<>'' "
    "UNION SELECT brief, id FROM stack_objects WHERE brief IS NOT NULL AND brief<>''"
)


def mark_step(db, steps=DATA_STEPS):
    """The one write of the data steps' marks (when, in the depot's own time format): every one at a depot's birth (it
    has nothing of before), a step's own at its end.
    """
    from ..store import now_iso  # store imports storage: taken when called

    at = now_iso()
    db.executemany("INSERT OR REPLACE INTO metadata(key,value) VALUES(?,?)", [(step, at) for step in steps])


def steps_due(repo):
    """The data steps (DATA_STEPS) whose mark the repository's database lacks, in their order: the one rule `pending`
    reads, one query and none of the disk. () while there is no database or it keeps no texts yet (the move of its
    storage schema comes first, and leaves them due).
    """
    if not repo.available():
        return ()
    with repo.connection() as db:
        if not repo.keeps_texts():
            return ()
        marks = ",".join("?" * len(DATA_STEPS))
        done = {r[0] for r in db.execute(f"SELECT key FROM metadata WHERE key IN ({marks})", DATA_STEPS)}
    return tuple(step for step in DATA_STEPS if step not in done)


def settings(cfg):
    """(max_bytes, extensions) of the config's `texts` (config.check has checked them), else config.DEFAULTS'."""
    c, d = (cfg or {}).get("texts") or {}, DEFAULTS["texts"]
    return c.get("max_bytes", d["max_bytes"]), tuple(e.lower() for e in c.get("extensions", d["extensions"]))


def as_text(data, max_bytes, where):
    """The bytes as a text (str), or NotText: the one rule (strict UTF-8, no NUL, at most max_bytes)."""
    if len(data) > max_bytes:
        raise NotText(t("texts.too_big", where=where, size=len(data), max=max_bytes))
    try:
        body = data.decode("utf-8")
    except UnicodeDecodeError:
        raise NotText(t("texts.not_utf8", where=where)) from None
    if "\0" in body:
        raise NotText(t("texts.nul", where=where))
    return body


def file_text(path, max_bytes):
    """(body, stat) of a file by the one rule (as_text), or NotText: the one place that says whether a file is a text;
    a missing file: FileNotFoundError. At most max_bytes+1 bytes are read, so a file over the limit is told by its size.
    """
    st = os.stat(path)
    if not stat_.S_ISREG(st.st_mode):
        raise NotText(t("texts.not_a_file", where=path))
    if st.st_size > max_bytes:
        raise NotText(t("texts.too_big", where=path, size=st.st_size, max=max_bytes))
    with open(path, "rb") as f:
        data = f.read(max_bytes + 1)
    return as_text(data, max_bytes, path), st


def check_key(key):
    """A key: a normalized path, absolute (a text of the project) or relative (one born in the depot)."""
    segments = key[1:].split("/") if isinstance(key, str) and key.startswith("/") else str(key).split("/")
    if (
        not isinstance(key, str)
        or not key
        or any(c in key for c in "\0\n\r")
        or any(s in ("", ".", "..") for s in segments)
    ):
        raise ValueError(t("texts.bad_key", text=key))
    return key


def full_path(path):
    """A path as the depot names a file: absolute, `~` expanded (a record's brief, a text's source)."""
    return os.path.abspath(os.path.expanduser(os.fspath(path)))


def key_of(root, path):
    """The key of the text a path names: the one rule from a path to a key, for every command that writes a text, reads
    one or names one (a text the depot writes, a project's file it meets, a path a person types). The path is a path:
    a relative one is read from the current folder (full_path), whatever its form. A path below the depot `root` at a
    place of the depot's own texts (storage.depot_text: `rounds/<id>/report.md`, `topics/<name>.md`,
    `orders/<id>/<name>`) is keyed by that place, so a depot moved or restored elsewhere keeps its keys; every other
    path by itself (a project's file, as a record keeps a brief's; a folder the settings set anywhere else, inside the
    depot or not). A key a record keeps never comes here again (kept_key); a word a person types comes through
    typed_key. root None: a database of no depot (a copy of one), whose every path is its own key.
    """
    from .repository import depot_text  # repository imports this module: taken when called

    full = full_path(path)
    top = os.path.join(root, "") if root else None
    if top and full.startswith(top):
        place = full[len(top) :].replace(os.sep, "/")
        if depot_text(place):
            return place
    return full


# How a person names a place of the depot's own texts as its key (`depot:topics/x.md`): the one form, which texts
# list, order done and every hint print (shown_key) and every command that takes a text reads (typed_key). Any other
# word is a path from the current folder; a file whose name starts so is typed `./depot:…`.
PLACE_PREFIX = "depot:"


def kept_key(root, value):
    """The key of a text a record keeps or the depot hands on (a brief handed from a car to its stack object, a round's
    input, a brainstorm's topic): a key as it is — a place of the depot's own texts (relative: storage.depot_text)
    never passes through key_of, so it is never a path from the current folder —; a full path by key_of (a place below
    the root, as a depot2 of before kept it, is that place). Any other word (relative, `~/…`) is no key: a ValueError
    (texts.not_kept) — a record keeps a key, never a path from some folder (migrate's step `tree` keys the words a
    depot2 of before kept: migrate.record_keys).
    """
    from .repository import depot_text  # repository imports this module: taken when called

    name = os.fspath(value)
    if os.path.isabs(name):
        return key_of(root, name)
    if not depot_text(name):
        raise ValueError(t("texts.not_kept", text=name))
    return name


def typed_key(root, word):
    """The key of the text a word a person types names (`--brief`, `--input`, `--context`, `texts show|log|put`, a
    track's import): `depot:<place>` names that place of the depot's own texts (PLACE_PREFIX; one that is no place is
    a ValueError); any other word is a path from the current folder (key_of), as it always was. Nothing is guessed from
    a path's form or from what is on disk.
    """
    from .repository import depot_text  # repository imports this module: taken when called

    word = os.fspath(word)
    if not word.startswith(PLACE_PREFIX):
        return key_of(root, word)
    place = word[len(PLACE_PREFIX) :]
    if not depot_text(place):
        raise ValueError(t("texts.not_place", text=word))
    return place


def shown_key(key):
    """What a person types for a key (typed_key's way back): a place of the depot's own texts as `depot:<place>`, a
    project's file as its path; a word that is no key (one kept_key or a sync refuses) as it is. texts list, put and
    sync, the search, order done, migrate and every hint print it.
    """
    from .repository import depot_text  # repository imports this module: taken when called

    return PLACE_PREFIX + key if not key.startswith("/") and depot_text(key) else key


# born()'s first rule in SQL: the keys that may name a file (a place's key is relative and never does).
FILE_KEYS = "key LIKE '/%'"


def born(key, head=None, kind=None):
    """Whether the text a key names is born in the depot — the database's alone, never read from a file: the one
    answer, for every writer and reader (Texts.write, sync, meet, import_file — `texts put` —, source_of and through it
    the listing's marks, not_imported and the web view's brief). A key of a place of the depot's own texts (relative:
    storage.depot_text; FILE_KEYS in SQL) is. Else the head the database holds decides: one with no source is born; one
    with a source is a project's file and stays one, whatever kind a source names it by later (write never takes a
    source away). With no head yet, a kind only the depot writes (BORN_KINDS: a topic or an order's result a depot2 of
    before left as a file, which a record names) is: read once from that file, then kept with no source.
    """
    if not key.startswith("/"):
        return True
    if head is not None:
        return not head.get("source")
    return kind in BORN_KINDS


def source_of(key, head=None):
    """The file a text is met from, by its key — key_of's way back, for every command that meets a key the records keep
    (a brief) or one key_of gave it: a project's file is keyed by its full path, which is its file; a text born in the
    depot (born, the one answer, asked with the text's head) has none. With no head (None): a key the database holds no
    text of (textsrc.not_imported), or one a source names to be read for the first time (meet, sync, import_file: write
    then keeps no source when born says so).
    """
    return None if born(key, head) else key


def name_of(key):
    return key.rsplit("/", 1)[-1]


def lines_of(body):
    return body.count("\n") + (1 if body and not body.endswith("\n") else 0)


def heading(line):
    """A markdown heading's words ("" for a bare #), None for any other line (a text's first may start with a BOM)."""
    m = RE_HEADING.match(line.lstrip("\ufeff").rstrip("\r\n"))
    return (m.group(2) or "").strip() if m else None


def body_title(body):
    """The body's first markdown heading, "" without one (a body's chunks: one body, whichever paths hold it)."""
    if "#" in body:  # no heading without one (a long text's lines are many: told at once)
        for line in body.splitlines():
            h = heading(line) if "#" in line else None
            if h:
                return h[:TITLE_CHARS]
    return ""


def title_of(key, body):
    """The text's first markdown heading, else its name (a head's title)."""
    return body_title(body) or name_of(key)[:TITLE_CHARS]


def chunks(body):
    """[(start, length, heading)]: the text cut at its markdown headings, a section longer than CHUNK_CHARS cut again at
    its last blank line within the limit (else at the limit). Offsets and lengths count characters.
    """
    sections, start, pos, head = [], 0, 0, ""
    for line in body.splitlines(keepends=True):
        h = heading(line) if "#" in line else None  # no heading without one: most lines are told here, at once
        if h is not None:
            if pos > start:
                sections.append((start, pos - start, head))
                start = pos
            head = h
        pos += len(line)
    if pos > start:
        sections.append((start, pos - start, head))
    out = []
    for s, n, h in sections:
        end = s + n
        while end - s > CHUNK_CHARS:
            blanks = list(RE_BLANK.finditer(body, s, s + CHUNK_CHARS))  # the last one within the limit is the cut
            cut = blanks[-1].end() if blanks and blanks[-1].start() > s + CHUNK_CUT_MIN else s + CHUNK_CHARS
            out.append((s, cut - s, h))
            s = cut
        if end > s:
            out.append((s, end - s, h))
    return out


def plan(body):
    """[(n, start, length, title)] of the body's chunks, start and length in the body's UTF-8 bytes (the view slices
    the body as a blob: a cut between characters, never inside one). A chunk's title is «the body's title > its
    section» (with U+203A, a single right-pointing angle quotation mark, for the >), either alone when the other is
    none; the names of the paths that hold the body are the chunk's ref (the view).
    """
    title = body_title(body)
    out, at = [], 0
    for n, (s, ln, h) in enumerate(chunks(body), 1):
        size = len(body[s : s + ln].encode("utf-8"))
        out.append((n, at, size, " \u203a ".join(x for x in dict.fromkeys((title, h)) if x)[:CHUNK_TITLE_CHARS]))
        at += size
    return out


def export_name(key):
    """The key's place under texts/ and texts-versions/: its segments as they are, an absolute key's below the folder
    `%2F` (and a segment's own `%` written `%25`, so no key takes another's place).
    """
    segments = [s.replace("%", "%25") for s in key.split("/")]
    if key.startswith("/"):
        segments[0] = "%2F"
    return "/".join(segments)


def is_export_key(key):
    """A path of the texts' export (texts.json, texts/…, texts-versions/…), relative to the export's folder."""
    return key == EXPORT_HEADS or key.startswith((EXPORT_BODIES + "/", EXPORT_VERSIONS + "/"))


def walked_folder(name):
    """Whether a walk over a folder the depot does not own goes into the folder `name`: never node_modules, never one
    whose name starts with a dot. The one rule of every such walk (walk; textsrc.document, the web view's too).
    """
    return name != "node_modules" and not name.startswith(".")


def has_extension(name, extensions):
    """Whether a file's name ends with one of the extensions, case aside (`X.MD` is Markdown): the one check of a file's
    extension — a walk's and a document's (walked_file), the web view's and a rule's (textsrc.served_extensions, then
    textsrc.document), a place of the depot's own texts (repository.depot_text).
    """
    return name.lower().endswith(tuple(e.lower() for e in extensions))


def walked_file(name, extensions):
    """Whether such a walk takes the file `name`: one of the extensions, never a name that starts with a dot."""
    return not name.startswith(".") and has_extension(name, extensions)


def walk(top, extensions=None):
    """The files a walk over a run's folder takes as texts to read: by their extension (the config's `texts.extensions`
    by default), never inside node_modules or a folder whose name starts with a dot (walked_folder, walked_file), never
    a link (to a folder or a file: the folder's own files only, as its listing shows them); sorted. The content still
    decides (as_text). The documents' walk (textsrc.documents) follows a link inside web.docs.dirs, as the web does.
    """
    extensions = settings(None)[1] if extensions is None else extensions
    for d, dirs, names in os.walk(top):
        dirs[:] = sorted(x for x in dirs if walked_folder(x))
        for n in sorted(names):
            p = os.path.join(d, n)
            if walked_file(n, extensions) and not os.path.islink(p):
                yield p


def _each(cursor, n=FETCH_ROWS):
    """A query's rows a few at a time (a libSQL cursor is not iterable; all at once, every body would be in memory)."""
    while True:
        rows = cursor.fetchmany(n)
        if not rows:
            return
        yield from rows


def source_state(st, size, mtime, gone=None):
    """A source met again (its os.stat) against its text's head, by size and mtime only, no read: «same» as last read;
    «changed» (another size or mtime, or a text marked gone); «unknown» (no mtime kept for it: only a read tells, as
    `texts sync` does, which keeps the mtime then).
    """
    if gone or st.st_size != size:
        return "changed"
    if mtime is None:
        return "unknown"
    return "same" if st.st_mtime_ns == mtime else "changed"


def _head(row):
    return dict(zip(HEAD_COLUMNS.split(","), row, strict=True))


def _index(db, body_id, insert):
    """The body's chunks into the search index (insert) or out of it, by what the view gives for them now: the same SQL
    both ways, so a removal names exactly the tokens its insertion put in (a chunk's ref names every head that shows
    its body: a change of them is a removal before and an insertion after).
    """
    db.execute(
        "INSERT INTO search_fts(" + ("" if insert else "search_fts,") + "rowid,ref,title,body) "
        "SELECT " + ("" if insert else "'delete',") + "rid,ref,title,body FROM search_rows "
        "WHERE rid IN (SELECT id FROM text_chunks WHERE body_id=?)",
        (body_id,),
    )


def index_chunks(db):
    """Every chunk into the search index at once (a database filled without it: a restore, a remote's backup)."""
    db.execute(
        "INSERT INTO search_fts(rowid,ref,title,body) SELECT rid,ref,title,body FROM search_rows WHERE rid >= ?",
        (CHUNK_BASE,),
    )


def _chunk(db, body_id, body):
    """The body's chunk rows made anew (not indexed: _index, or the index's rebuild)."""
    db.execute("DELETE FROM text_chunks WHERE body_id=?", (body_id,))
    rows = plan(body)
    if rows:
        nid = db.execute("SELECT coalesce(max(id), ?) + 1 FROM text_chunks", (CHUNK_BASE - 1,)).fetchone()[0]
        db.executemany(
            "INSERT INTO text_chunks(id,body_id,n,start,length,title) VALUES(?,?,?,?,?,?)",
            [(nid + i, body_id, *r) for i, r in enumerate(rows)],
        )


def _body_id(db, digest):
    """The id of the body with these bytes (its sha256), None when no text holds them yet."""
    row = db.execute("SELECT id FROM text_bodies WHERE sha256=?", (digest,)).fetchone()
    return row[0] if row else None


def _store_body(db, digest, body):
    """The body's id: kept once by its bytes (the row made when no text holds them yet)."""
    found = _body_id(db, digest)
    if found is not None:
        return found
    return db.execute("INSERT INTO text_bodies(sha256,body) VALUES(?,?)", (digest, body)).lastrowid


def _chunked(db, body_id):
    """Whether the body has chunks: some head shows it (an empty body has none)."""
    return db.execute("SELECT 1 FROM text_chunks WHERE body_id=? LIMIT 1", (body_id,)).fetchone() is not None


def _shown(db, digest):
    """Whether some head shows the body with these bytes as its current version (its chunks stay while one does)."""
    return db.execute("SELECT 1 FROM texts WHERE sha256=? LIMIT 1", (digest,)).fetchone() is not None


def _shown_bodies(db):
    """[id] of the bodies some head shows (each once, however many paths hold it)."""
    return [
        r[0] for r in db.execute("SELECT id FROM text_bodies WHERE sha256 IN (SELECT sha256 FROM texts)").fetchall()
    ]


def _chunk_shown(db):
    """Every shown body's chunks made anew, one body read at a time (not indexed). → the chunks."""
    db.execute("DELETE FROM text_chunks")
    for body_id in _shown_bodies(db):
        _chunk(db, body_id, db.execute("SELECT body FROM text_bodies WHERE id=?", (body_id,)).fetchone()[0])
    return db.execute("SELECT count(*) FROM text_chunks").fetchone()[0]


def _folder_clash(db, key):
    """Another text whose key is a folder of this one's, or lies below it (the export writes each key as a file)."""
    below = db.execute("SELECT key FROM texts WHERE key > ? AND key < ? LIMIT 1", (key + "/", key + "0")).fetchone()
    if below:
        return below[0]
    cuts = [i for i, c in enumerate(key) if c == "/" and i > 0]
    if not cuts:
        return None
    parents = [key[:i] for i in cuts]
    above = db.execute(f"SELECT key FROM texts WHERE key IN ({','.join('?' * len(parents))})", parents).fetchone()
    return above[0] if above else None


class Texts:
    """The texts of a repository (storage/sqlite.py, also libSQL), with the config's `texts` (max_bytes) and the
    depot's folder the State names to its repository (`state_root`: a path's key, key_of).
    """

    def __init__(self, repo, cfg=None) -> None:
        self.repo = repo
        self.max_bytes, self.extensions = settings(cfg)
        self.cfg = cfg
        self.root = getattr(repo, "state_root", None)
        self._passed: set = set()  # the bodies (sha256) the scan let in, this object's life: never scanned again
        self._held: dict = {}  # the bodies it held back: {sha256: its word, "dirty", "unsaid", "missing", "timeout"}

    # --- writing -----------------------------------------------------------------------------------------------

    def write(self, key, body, kind, owner=None, source=None, by="depot2", why=None, mtime=None):
        """The text's body as its key's current version → {key, version, changed}. The kind and the owner: the one
        decision (kind_of) between those held and those given — every caller gives its source's as they are, none
        decides them itself. The source: born, the one answer, asked with the head held and the kind given — a text
        born in the depot keeps none, whatever file it was read from (a topic or an order's result a depot2 of before
        left as a file); a head that has a source keeps it, whatever kind is given; a writer that names none leaves the
        one held. Bytes the same as the current version's write no version (its head takes the kind,
        owner and source so given); else a new version over the body those bytes have (kept once: a copy of another
        text's bytes adds no body and no chunk). A body's chunks are
        indexed by the owner and name of every head that shows it: a body whose heads the write changes (the one this
        head leaves, the one it takes, an owner changed) leaves the index with what it holds and comes back as the view
        now gives it; a body no head shows any more loses its chunks, one shown for the first time gets them. One
        transaction with the command.
        """
        check_key(key)
        if kind not in KINDS:
            raise ValueError(t("texts.kind", kind=kind, kinds=", ".join(KINDS)))
        try:
            data = body.encode("utf-8")
        except (AttributeError, UnicodeEncodeError):
            raise NotText(t("texts.not_utf8", where=key)) from None
        as_text(data, self.max_bytes, key)  # the one rule
        owner = owner or None
        digest = hashlib.sha256(data).hexdigest()
        from ..store import now_iso  # store imports storage: taken when called

        at = now_iso()
        with self.repo.connection(write=True) as db:
            row = db.execute(
                "SELECT id,version,sha256,owner,kind,source,mtime FROM texts WHERE key=?", (key,)
            ).fetchone()
            self._forget(key)
            held = None if row is None else {"source": row[5]}
            no_file = born(key, held, kind)  # born in the depot: no source, no mtime, whatever file the body came from
            if row is not None:  # the one decision: a weaker source leaves the kind and the owner held
                kind, owner = kind_of((row[4], row[3]), (kind, owner))
                source = row[5] or source  # a source held is never taken away; a writer that names none leaves it
            if no_file:
                source = mtime = None
            if row is None:
                clash = _folder_clash(db, key)
                if clash:
                    raise ValueError(t("texts.folder_clash", text=shown_key(key), other=shown_key(clash)))
            elif row[2] == digest:
                text_id, version, _, old_owner, *_ = row
                body_id = _body_id(db, digest) if old_owner != owner else None
                renamed = body_id is not None and _chunked(db, body_id)  # its chunks' ref names this head's owner
                if renamed:
                    _index(db, body_id, False)
                db.execute(
                    "UPDATE texts SET kind=?,owner=?,source=?,gone=NULL,mtime=? WHERE id=?",
                    (kind, owner, source, None if no_file else row[6] if mtime is None else mtime, text_id),
                )
                if renamed:
                    _index(db, body_id, True)
                return {"key": key, "version": version, "changed": False}
            self._gate(key, body, digest)  # a new version: the scan lets it in, or nothing is written
            old_id = _body_id(db, row[2]) if row is not None else None
            new_id = _store_body(db, digest, body)
            # Out of the index with what it holds: each body whose heads change (the one left, the one taken) and that
            # has chunks (a body no head showed has none: it gets them below).
            out = [b for b in (old_id, new_id) if b is not None and _chunked(db, b)]
            for b in out:
                _index(db, b, False)
            if row is None:
                version = 1
                text_id = db.execute(
                    "INSERT INTO texts(key,kind,owner,source,version,sha256,bytes,lines,title,at,by,mtime) "
                    "VALUES(?,?,?,?,1,?,?,?,?,?,?,?)",
                    (key, kind, owner, source, digest, len(data), lines_of(body), title_of(key, body), at, by, mtime),
                ).lastrowid
            else:
                text_id, version = row[0], row[1] + 1
                db.execute(
                    "UPDATE texts SET kind=?,owner=?,source=?,version=?,sha256=?,bytes=?,lines=?,"
                    "title=?,at=?,by=?,gone=NULL,mtime=? WHERE id=?",
                    (kind, owner, source, version, digest, len(data), lines_of(body), title_of(key, body), at, by,
                     mtime, text_id),
                )  # fmt: skip
            self._version(db, text_id, version, digest, len(data), at, by, why)
            if old_id in out:
                if _shown(db, row[2]):
                    _index(db, old_id, True)  # by the heads that still show it
                else:
                    db.execute("DELETE FROM text_chunks WHERE body_id=?", (old_id,))  # no head shows it now
            if new_id not in out:
                _chunk(db, new_id, body)  # shown for the first time
            _index(db, new_id, True)
            return {"key": key, "version": version, "changed": True}

    @staticmethod
    def _version(db, text_id, version, digest, size, at, by, why):
        """A version's row; its body (by digest) is stored before (_store_body)."""
        db.execute(
            "INSERT INTO text_versions(text_id,version,sha256,bytes,at,by,why) VALUES(?,?,?,?,?,?,?)",
            (text_id, version, digest, size, at, by, why),
        )

    def read_file(self, path):
        """(body, stat) of a file by the rule, or NotText; a missing file: FileNotFoundError."""
        return file_text(path, self.max_bytes)

    def import_file(self, path, kind, owner=None, by="depot2", why=None):
        """`texts put`: the file a path names into its text → write's. Its key by the one rule from what a person types
        (typed_key: a path from the current folder; `depot:<place>` a place of the depot's own texts), its file by the
        way back (source_of, asked with the text's head): a project's file is its key, read again by `texts sync` and
        every meeting. A text born in the depot takes the file's body and keeps no source — the database's alone,
        never met from the file again: one in a folder set elsewhere (a topic) from the file at its key; one at its
        place, from that place in the depot (State.text_key's: the place gives its kind and owner, as the depot's own
        writes do).
        """
        from .repository import depot_text  # repository imports this module: taken when called

        key = typed_key(self.root, path)
        source = source_of(key, self.head(key))
        file = key if source is None else source  # born in the depot: the file at its key
        place = depot_text(key) if source is None else None  # a place of the depot's own texts: the one rule says
        if place is not None:
            file, (kind, owner) = os.path.join(self.root or os.curdir, key), place
        return self._take(key, file, source, kind, owner, by, why)

    # --- the scan: the one gate of a new version ------------------------------------------------------------------

    def scanning(self):
        """`gates.scan` set: every new version passes the depot's scan before it is written (write). Null: none, the
        gates of the DoD hold as before; false: the project goes without one.
        """
        return bool(((self.cfg or {}).get("gates") or {}).get("scan"))

    def vet(self, items, strict=False):
        """The texts a caller is about to write ([(key, body)]), scanned at once before it writes (scan.scan_files: one
        folder for them all, by `gates`): sync's, migrate's, an order's results. A folder the scan does not pass is
        halved till each text it holds is found; one that could not say holds them all. What it lets in and holds back
        is kept for write's gate (no second scan). strict: the first held back raises ScanRefused (a caller that
        writes all or nothing, before it writes any).
        """
        if not self.scanning():
            return
        todo: dict = {}
        for key, body in items:
            digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
            if digest not in self._passed and digest not in self._held:
                todo.setdefault(digest, (key, body))
        self._vet(list(todo.items()))
        if strict:
            for key, body in items:
                self._refuse_held(key, hashlib.sha256(body.encode("utf-8")).hexdigest())

    def _vet(self, todo):
        from ..scan import scan_files  # scan imports the merge's call: taken when called

        if not todo:
            return
        verdict = scan_files(self.cfg["gates"], [kb for _, kb in todo])[0]
        if verdict == "clean":
            self._passed.update(d for d, _ in todo)
        elif verdict == "dirty" and len(todo) > 1:
            self._vet(todo[: len(todo) // 2])
            self._vet(todo[len(todo) // 2 :])
        else:
            self._held.update((d, verdict) for d, _ in todo)

    def _refuse_held(self, key, digest):
        if digest in self._held:
            raise ScanRefused(t("texts.scan_" + self._held[digest], where=shown_key(key)))

    def _gate(self, key, body, digest):
        """The one gate of a new version (write): its body scanned alone unless vet scanned it; not clean, or a scan
        that could not say → ScanRefused, and nothing is written. No scan set: no hold.
        """
        if not self.scanning():
            return
        if digest not in self._passed and digest not in self._held:
            self._vet([(digest, (key, body))])
        self._refuse_held(key, digest)

    def _take(self, key, file, source, kind, owner, by, why):
        """The file's body as the key's text (write), the file kept as its source (None: a text born in the depot)."""
        body, st = self.read_file(file)
        return self.write(key, body, kind, owner, source=source, by=by, why=why,
                          mtime=st.st_mtime_ns if source else None)  # fmt: skip

    def meet(self, key, kind, owner=None, by="depot2", why=None):
        """The depot meets the text a key names as a command takes it or hands it on — the one way for a run's brief
        and rules, a round's input, context and decisions, the table of defects: its file (source_of) enters, or enters
        again as a new version when its bytes differ, as the key asked (never a key of the file's again); a text born
        in the depot is the database's alone. What the database holds then is the answer, the file or no file → (its
        head or None, what the file met or None: one of REFUSED — FileNotFoundError, no file there: the text stays as
        it was; a file that is no text now or cannot be read: the last version stays). Words for it: refusal.
        """
        head = self.head(key)
        source = source_of(key, head)
        if source is None:
            return head, None
        try:
            self._take(key, source, source, kind, owner, by, why)
        except REFUSED as e:
            return head, e
        return self.head(key), None

    def sync(self, sources=(), dry_run=False, by="depot2", all_known=True, may_miss=()):
        """Every text read from a source, and the sources given ([(key, kind, owner)]: a key, or a full path, as
        kept_key takes it), met again: a source whose size and mtime are as last read is not read; a changed one
        becomes a new version when its bytes differ; a missing one leaves its text as it is, marked gone; one that is no longer a
        text leaves it as it is too. `all_known` False: only the sources given are met again, not every text that has
        one (a run's folder at its end). A copy of a text (the same bytes at another path) is a text of its own like
        any, over the one body (write). A path no key may be (a line break in its name: check_key) or one whose key a
        folder of another text's holds is refused, named, and the others go on; so is a file that cannot be read (its
        words: refusal). A source's key and file: kept_key, then source_of with the text's head — a text born in the
        depot (born) is never met from a file, whatever a source names. Each source goes to write with its own kind
        and owner (write decides: kind_of); asked beforehand, kind_of says only whether a source would change what is held (a
        stronger one is read and taken even when its file is as last read) and how a file that is no text is counted.
        A source of a kind born in the depot (a topic or an order's result a depot2 of before left as a file, which a
        record names) is read once, when the database holds no text of it, and kept with no source (write: the
        database's alone from then on, as the depot's own place keeps it). A file where a text born in the depot is kept
        is met by the one rule of meet_born (migrate's too): every file of the depot's tree at a place of its own texts
        (repository.tree_texts, the one walk: migrate's), a source at such a place, and a source keyed by a full path
        whose text is born (a topic a depot2 of before wrote elsewhere, edited since); no source is ever named by a
        place, and no such file is ever removed. A word no key may be (kept_key) is refused, named. The run's new
        versions pass the depot's scan together, one folder (_write_all): one it holds back is refused, named.
        → {"checked", "changed", "gone", "back", "refused": [(key, why)], "missing", "same", "kept"}; "kept": the files of a
        walked folder (WALKED_KINDS) or of a kind whose content decides (CONTENT_KINDS: an order's result that is a
        picture) that are no text or cannot be read, counted and not refused. may_miss: the keys whose file may be gone
        (briefs.closed: a closed car's brief) — one that is gone with no text of it goes to "missing", not refused.
        """
        from .repository import tree_texts  # repository imports this module: taken when called

        with self.repo.connection() as db:  # every text a file may name (FILE_KEYS: born's first rule, in SQL)
            heads = {r[0]: _head(r) for r in db.execute(f"SELECT {HEAD_COLUMNS} FROM texts WHERE {FILE_KEYS}")}
        todo: dict = {}
        writes: list = []  # written once each is read: after one scan of the new versions (_write_all)
        born_files: dict = {}  # a file where a text born in the depot is kept: {key: that file} (meet_born)
        out: dict = {
            "checked": 0,
            "changed": [],
            "gone": [],
            "back": [],
            "refused": [],
            "missing": [],
            "same": 0,
            "kept": 0,
        }
        if all_known:
            for key, h in heads.items():
                source = source_of(key, h)
                if source is not None:
                    todo[key] = (source, h["kind"], h["owner"])
            born_files.update(tree_texts(self.root))  # the one walk of the depot's tree (migrate's)
        for path, kind, owner in sources:
            try:
                key = kept_key(self.root, path)
            except ValueError as e:  # a word a record keeps that is no key: named, the others go on
                out["refused"].append((os.fspath(path), str(e)))
                continue
            source = source_of(key, heads.get(key))
            file = key if key.startswith("/") else os.path.join(self.root, key) if self.root else None
            if source is not None:
                todo[key] = (source, kind, owner)
            elif file and os.path.isfile(file):  # born: at a place of the depot, or a full path whose head has none
                born_files[key] = file

        for key, (path, kind, owner) in sorted(todo.items()):
            out["checked"] += 1
            try:
                check_key(key)  # a name no key may hold (a line break in it): said and left, the others go on
            except ValueError as e:
                out["refused"].append((key, str(e)))
                continue
            head = heads.get(key)
            held = (head["kind"], head["owner"]) if head else None
            has = kind_of(held, (kind, owner or None))  # what write will keep (it decides; asked here only to know)
            try:
                st = os.stat(path)
            except FileNotFoundError as e:
                if head is None and key in may_miss:  # a closed car's brief: said, not refused
                    out["missing"].append(key)
                elif head is None:
                    out["refused"].append((key, refusal(e, path)))
                elif not head["gone"]:
                    out["gone"].append(key)
                    if not dry_run:
                        self._mark_gone(key)
                continue
            except (
                OSError
            ) as e:  # permission, a loop of links, a folder on the way that is a file: named, the rest go on
                _refuse(out, key, path, has[0], e)
                continue
            if (
                head is not None
                and has == held
                and source_state(st, head["bytes"], head["mtime"], head["gone"]) == "same"
            ):
                out["same"] += 1
                continue
            try:
                body, st = self.read_file(path)
            except REFUSED as e:
                _refuse(out, key, path, has[0], e)
                continue
            same = head is not None and head["sha256"] == hashlib.sha256(body.encode("utf-8")).hexdigest()
            said = "changed" if not same else "back" if head["gone"] else "same"
            if dry_run:
                _count(out, said, key)
            else:
                writes.append((key, body, kind, owner, path, st.st_mtime_ns, said))
        writes += [(*w, None, None, "changed") for w in self._born(born_files, out, dry_run)]
        self._write_all(writes, out, by)
        return out

    def _write_all(self, writes, out, by):
        """sync's writes ([(key, body, kind, owner, source, mtime, what it is: changed, back, same)]), after one scan of
        the new versions among them (vet: one folder a run, not one a file): each counted in out as it is, or refused
        — by the scan, or a key a folder of another's holds (write) — named, and the others go on.
        """
        self.vet([(w[0], w[1]) for w in writes if w[6] == "changed"])
        for key, body, kind, owner, source, mtime, said in writes:
            try:
                self.write(key, body, kind, owner, source=source, by=by, why="sync", mtime=mtime)
            except ValueError as e:
                out["refused"].append((key, str(e)))
                continue
            _count(out, said, key)

    def meet_born(self, files, out=None, dry_run=False, by="depot2"):
        """The one rule for a file where a text born in the depot is kept (files: {key: that file}), for texts sync and
        migrate alike: a place of the depot's own texts in its tree (repository.tree_texts: a person's Markdown in the
        depot's own topics folder, a person's note in an order's results folder, a file git brought back; a portrait's
        version file of before stands for its portrait), or the full path a born text is keyed by (a topic a depot2 of
        before wrote into a folder set elsewhere). Such a file is never the text's source, and is never removed. The
        database holds no text there: the file's body comes in, by the place's kind and owner (depot_text, as `texts
        put` and migrate's step `tree` take it; a portrait's version of before never does: its step was the one time).
        It holds one: a file whose bytes are a version of it is that text (`same`); any other is two truths — named in
        one line with the command for it (`texts put` takes the file's; a portrait's version: `texts log` lists the
        portrait's versions, or, with no portrait in the database, `texts put` takes the file laid at its place), never
        read over the database's. A file that is no text: refused, or kept when its kind's content decides (a picture
        of a result). → out, sync's answer (checked, changed, refused, same, kept).
        """
        if out is None:
            out = {"checked": 0, "changed": [], "refused": [], "same": 0, "kept": 0}
        self._write_all([(*w, None, None, "changed") for w in self._born(files, out, dry_run)], out, by)
        return out

    def _born(self, files, out, dry_run):
        """meet_born's rule over the files, counted in out → the texts it comes to write [(key, body, kind, owner)]
        (a dry run: none, each counted as changed).
        """
        from .repository import depot_text, portrait_version, tree_order  # repository imports this module

        writes = []
        for key in sorted(files, key=tree_order):
            file = files[key]
            out["checked"] += 1
            pv = portrait_version(key)
            target = pv[0] if pv else key
            head = self.head(target)
            kind, owner = (head["kind"], head["owner"]) if head else depot_text(target)
            try:
                body = self.read_file(file)[0]
            except REFUSED as e:
                _refuse(out, key, file, kind, e)
                continue
            if head is not None and hashlib.sha256(body.encode("utf-8")).hexdigest() in {
                v["sha256"] for v in self.versions(target)
            }:
                out["same"] += 1
            elif pv and head is None:  # no versions to list: the portrait's place is where `texts put` takes it
                place, cmd = os.path.join(self.root or os.curdir, target), command("texts put " + shown_key(target))
                out["refused"].append(
                    (key, t("texts.version_alone", where=file, text=shown_key(target), place=place, cmd=cmd))
                )
            elif pv:
                cmd = command("texts log " + shown_key(target))
                out["refused"].append((key, t("texts.version_differs", where=file, text=shown_key(target), cmd=cmd)))
            elif head is not None:
                out["refused"].append((key, t("texts.place_differs", where=file, cmd=command("texts put " + file))))
            elif dry_run:
                out["changed"].append(key)
            else:
                writes.append((key, body, kind, owner))
        return writes

    def _mark_gone(self, key):
        from ..store import now_iso  # store imports storage: taken when called

        with self.repo.connection(write=True) as db:
            db.execute("UPDATE texts SET gone=? WHERE key=? AND gone IS NULL", (now_iso(), key))

    # --- reading -----------------------------------------------------------------------------------------------

    def _forget(self, key):
        cache = self.repo.unit_cache()
        if cache is not None:
            for k in [k for k in cache if isinstance(k, tuple) and k[:2] == ("text", key)]:
                del cache[k]

    def read(self, key, version=None):
        """The text's body (its current version, or the one named), None when there is none; read once per unit of
        work (a command, a web request).
        """
        cache = self.repo.unit_cache()
        slot = ("text", key, version)
        if cache is not None and slot in cache:
            return cache[slot]
        with self.repo._reading() as db:
            row = db.execute(
                "SELECT b.body FROM texts t JOIN text_versions v ON v.text_id=t.id AND v.version=coalesce(?,t.version) "
                "JOIN text_bodies b ON b.sha256=v.sha256 WHERE t.key=?",
                (version, key),
            ).fetchone()
        body = row[0] if row else None
        if cache is not None:
            cache[slot] = body
        return body

    def read_many(self, keys):
        """{key: current body} of the keys that have a text, in one query a few hundred at a time (a board's briefs)."""
        cache = self.repo.unit_cache()
        out, ask = {}, []
        for key in dict.fromkeys(keys):
            if cache is not None and ("text", key, None) in cache:
                if cache["text", key, None] is not None:
                    out[key] = cache["text", key, None]
            else:
                ask.append(key)
        with self.repo._reading() as db:
            for i in range(0, len(ask), READ_BATCH):
                part = ask[i : i + READ_BATCH]
                found = dict(
                    db.execute(
                        "SELECT t.key,b.body FROM texts t JOIN text_bodies b ON b.sha256=t.sha256 "
                        f"WHERE t.key IN ({','.join('?' * len(part))})",
                        part,
                    ).fetchall()
                )
                out.update(found)
                if cache is not None:
                    for key in part:
                        cache["text", key, None] = found.get(key)
        return out

    def head(self, key):
        with self.repo._reading() as db:
            row = db.execute(f"SELECT {HEAD_COLUMNS} FROM texts WHERE key=?", (key,)).fetchone()
        return _head(row) if row else None

    def versions(self, key):
        """[{version, sha256, bytes, at, by, why}] of the text, oldest first; [] when there is none."""
        with self.repo._reading() as db:
            rows = db.execute(
                "SELECT v.version,v.sha256,v.bytes,v.at,v.by,v.why FROM text_versions v JOIN texts t ON t.id=v.text_id "
                "WHERE t.key=? ORDER BY v.version",
                (key,),
            ).fetchall()
        return [dict(zip(("version", "sha256", "bytes", "at", "by", "why"), r, strict=True)) for r in rows]

    def listing(self, kind=None, owner=None):
        """The heads (no body), by key; only a kind's, an owner's when named."""
        sql, args = f"SELECT {HEAD_COLUMNS} FROM texts WHERE 1=1", []
        for column, value in (("kind", kind), ("owner", owner)):
            if value is not None:
                sql += f" AND {column}=?"
                args.append(value)
        with self.repo._reading() as db:
            return [_head(r) for r in db.execute(sql + " ORDER BY key", args).fetchall()]

    def below(self, top):
        """[source] of the texts not gone whose file lies below the folder `top`, of any kind (a car's file, or a brief or
        a document kept there: the stronger kind stays, the file is in the database all the same); one query by the
        sources' range.
        """
        with self.repo.connection() as db:
            rows = db.execute(
                "SELECT source FROM texts WHERE source > ? AND source < ? AND gone IS NULL", (top + os.sep, top + "0")
            ).fetchall()  # "0" follows "/": every path below top, and no other
        return [r[0] for r in rows]

    def find(self, word):
        """The keys a person's word names: the text it names by typed_key (`depot:<place>` a place of the depot's own
        texts; any other word a path from the current folder: so what a command printed — shown_key — finds the text it
        wrote); else the texts an owner has.
        """
        key = typed_key(self.root, word)
        if self.head(key) is not None:
            return [key]
        return [h["key"] for h in self.listing(owner=word)]

    def source_states(self, heads):
        """{key: «changed», «gone» or «unreadable»} of the heads whose source is not as it was last read (size and
        mtime only, no read): «gone» only when there is no file (as `texts sync` marks it), «unreadable» when the file
        cannot be looked at (permission...); the others are not named.
        """
        out = {}
        for h in heads:
            source = source_of(h["key"], h)  # the one way back: a text born in the depot has no file to look at
            if source is None:
                continue
            try:
                st = os.stat(source)
            except FileNotFoundError:
                out[h["key"]] = "gone"
                continue
            except OSError:
                out[h["key"]] = "unreadable"
                continue
            if source_state(st, h["bytes"], h.get("mtime"), h.get("gone")) == "changed":
                out[h["key"]] = "changed"
        return out


# --- the export and the way back (migrate.py), the check and the index's rebuild -----------------------------------


def export_items(repo, skip_kinds=()):
    """(path, data) of the texts' export, by key: texts.json (the heads and each version's data, no body: JSON, keys
    sorted), texts/<name> (each current body) and texts-versions/<name>/<NNNN> (each earlier one), the bodies as bytes,
    exactly as kept. Nothing when the database keeps no text. Read inside the caller's snapshot. skip_kinds: the kinds
    left out altogether (heads, bodies, versions).
    """
    with repo._reading() as db:
        if not repo.keeps_texts():
            return
        heads = [
            h
            for h in db.execute(f"SELECT id,{HEAD_COLUMNS} FROM texts ORDER BY key").fetchall()
            if h[2] not in skip_kinds  # HEAD_COLUMNS[1] is the kind
        ]
        if not heads:
            return
        meta: dict = {}
        for r in db.execute(
            "SELECT text_id,version,sha256,bytes,at,by,why FROM text_versions ORDER BY text_id,version"
        ).fetchall():
            meta.setdefault(r[0], []).append(
                {"version": r[1], "sha256": r[2], "bytes": r[3], "at": r[4], "by": r[5], "why": r[6]}
            )
        value = {"texts": [dict(_head(h[1:]), versions=meta.get(h[0], [])) for h in heads]}
        yield EXPORT_HEADS, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        bodies = (  # storage schema 4 kept each version's own body: its export is how it moves to today's
            "SELECT v.version,b.body FROM text_versions v JOIN text_bodies b ON b.sha256=v.sha256 WHERE v.text_id=? "
            "ORDER BY v.version"
            if repo.keeps_bodies()
            else "SELECT version,body FROM text_versions WHERE text_id=? ORDER BY version"
        )
        for h in heads:
            for version, body in db.execute(bodies, (h[0],)).fetchall():
                yield export_path(h[1], version, version == h[5]), body.encode("utf-8")


def export_path(key, version, current):
    """The export's path of a text's version: texts/<name> for its current one, texts-versions/<name>/<NNNN> for an
    earlier one (export_items writes it, load_export reads it).
    """
    name = export_name(key)
    if current:
        return f"{EXPORT_BODIES}/{name}"
    return f"{EXPORT_VERSIONS}/{name}/{version:0{EXPORT_VERSION_DIGITS}d}"


def export_files(folder):
    """The texts' export files in a folder (relative path → absolute path): texts.json and all below texts/ and
    texts-versions/.
    """
    out = {}
    if os.path.isfile(os.path.join(folder, EXPORT_HEADS)):
        out[EXPORT_HEADS] = os.path.join(folder, EXPORT_HEADS)
    for top in (EXPORT_BODIES, EXPORT_VERSIONS):
        base = os.path.join(folder, top)
        for d, dirs, names in os.walk(base):
            dirs.sort()
            prefix = os.path.relpath(d, folder).replace(os.sep, "/") + "/"
            for n in sorted(names):
                out[prefix + n] = os.path.join(d, n)
    return out


def counts(folder):
    """(texts, versions) of an export's texts.json in the folder; (0, 0) without one."""
    path = os.path.join(folder, EXPORT_HEADS)
    if not os.path.isfile(path):
        return 0, 0
    with open(path, encoding="utf-8") as f:
        heads = json.load(f).get("texts") or []
    return len(heads), sum(len(h.get("versions") or []) for h in heads)


def load_export(repo, folder):
    """The texts of an export (export_items' files in folder) into this database, which keeps none yet: each version's
    body read as bytes and held to its sha256 (kept once, as write keeps it), the shown bodies' chunks made and indexed
    once at the end. → the texts loaded.
    """
    path = os.path.join(folder, EXPORT_HEADS)
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        heads = json.load(f)["texts"]
    with repo.connection(write=True) as db:
        if db.execute("SELECT count(*) FROM texts").fetchone()[0]:
            raise ValueError(t("texts.load_into_empty"))
        for h in heads:
            key = check_key(h["key"])
            text_id = db.execute(
                f"INSERT INTO texts({HEAD_COLUMNS}) VALUES({','.join('?' * len(HEAD_COLUMNS.split(',')))})",
                tuple(h[c] for c in HEAD_COLUMNS.split(",")),
            ).lastrowid
            current = False
            for v in h["versions"]:
                current = current or v["version"] == h["version"]
                part = export_path(key, v["version"], v["version"] == h["version"])
                with open(os.path.join(folder, *part.split("/")), "rb") as f:
                    data = f.read()
                if hashlib.sha256(data).hexdigest() != v["sha256"]:
                    raise ValueError(t("texts.export_differs", path=part))
                _store_body(db, v["sha256"], data.decode("utf-8"))
                Texts._version(db, text_id, v["version"], v["sha256"], len(data), v["at"], v["by"], v["why"])
            if not current:
                raise ValueError(t("texts.export_differs", path=export_path(key, h["version"], True)))
        _chunk_shown(db)
        index_chunks(db)
    return len(heads)


def rechunk(db):
    """Every shown body's chunks made anew (the index's rebuild then reads them). → chunks."""
    return _chunk_shown(db)


def kind_filter(alias, kind, stage=None):
    """(SQL, args): the one filter of a search by kind and stage, on the columns of the table `alias` — the vector
    search's records, the FTS hits' heads (a record's; a text's by its kind: copies, a text has no stage). Each column
    behind `+`: a page of hits is looked up by its ids, never by walking every row of a kind through its index.
    """
    named = [(column, value) for column, value in (("kind", kind), ("stage", stage)) if value is not None]
    return "".join(f" AND +{alias}.{column}=?" for column, _ in named), [value for _, value in named]


def copies(db, body_ids, kind=None):
    """{body id: [(key, kind, owner, version, title)]}: the heads that show each body now (their current version holds
    it), only those of `kind` when one is asked; the strongest kind first (rank, kind_of's order), then by key. The one
    answer to «which path names a body»: its first copy names a search's hit (storage.search) and a body in the words
    of `db check` (check_texts). A body no head shows has none.
    """
    out: dict = {}
    ids = list(dict.fromkeys(body_ids))
    for i in range(0, len(ids), READ_BATCH):
        part = ids[i : i + READ_BATCH]
        where, args = kind_filter("t", kind)
        sql = (
            "SELECT b.id,t.key,t.kind,t.owner,t.version,t.title FROM text_bodies b JOIN texts t ON t.sha256=b.sha256 "
            f"WHERE b.id IN ({','.join('?' * len(part))}){where}"
        )
        for body_id, *head in db.execute(sql, [*part, *args]).fetchall():
            out.setdefault(body_id, []).append(tuple(head))
    for heads in out.values():
        heads.sort(key=lambda h: (rank(h[1]), h[0]))
    return out


def _key_of_body(db, body_id):
    """A key that names the body (a check's words): its first copy (copies, as a search's hit is named); a body no
    head shows (only an earlier version holds it) by its sha256.
    """
    named = copies(db, [body_id]).get(body_id)
    if named:
        return named[0][0]
    row = db.execute("SELECT sha256 FROM text_bodies WHERE id=?", (body_id,)).fetchone()
    return row[0] if row else str(body_id)


def check_texts(db):
    """Each head names its current version with that version's sha256 and size; each body is what its sha256 says and
    each version's size is its body's (every version has its body: the foreign keys); each shown body's chunks are its
    own (derived, like a snapshot: `search --rebuild` remakes them), and no other body has any.
    """
    for key, digest, size, have, have_size in db.execute(
        "SELECT t.key,t.sha256,t.bytes,v.sha256,v.bytes FROM texts t "
        "LEFT JOIN text_versions v ON v.text_id=t.id AND v.version=t.version"
    ).fetchall():
        if (have, have_size) != (digest, size):
            raise ValueError(t("storage.integrity_text", text=shown_key(key), what="head"))
    for body_id, digest, body in _each(db.execute("SELECT id,sha256,body FROM text_bodies")):
        if hashlib.sha256(body.encode("utf-8")).hexdigest() != digest:
            raise ValueError(t("storage.integrity_text", text=shown_key(_key_of_body(db, body_id)), what="body"))
    wrong = db.execute(
        "SELECT t.key,v.version FROM text_versions v JOIN texts t ON t.id=v.text_id JOIN text_bodies b ON "
        "b.sha256=v.sha256 WHERE v.bytes<>length(CAST(b.body AS BLOB)) LIMIT 1"
    ).fetchone()
    if wrong:
        raise ValueError(t("storage.integrity_text", text=shown_key(wrong[0]), what=f"v{wrong[1]}"))
    have_chunks: dict = {}
    for body_id, n, s, ln, title in db.execute(
        "SELECT body_id,n,start,length,title FROM text_chunks ORDER BY body_id,n"
    ).fetchall():
        have_chunks.setdefault(body_id, []).append((n, s, ln, title))
    for body_id in _shown_bodies(db):
        body = db.execute("SELECT body FROM text_bodies WHERE id=?", (body_id,)).fetchone()[0]
        if have_chunks.pop(body_id, []) != plan(body):
            raise ValueError(t("storage.integrity_text", text=shown_key(_key_of_body(db, body_id)), what="chunks"))
    if have_chunks:
        raise ValueError(
            t("storage.integrity_text", text=shown_key(_key_of_body(db, next(iter(have_chunks)))), what="chunks")
        )
