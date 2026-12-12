"""Relational records and typed child attributes: the authoritative state.

Application dictionaries are detached views. Saves compare individual rows and
update only changed records; ordered relationships are stored separately.
Beside the rows each document keeps a JSON snapshot and each history event its
JSON body, written with them, for reading in one query: a derived copy like the
search index. A resource's row in snapshots says its JSON is its rows (a
history's holds no body: its events carry theirs). Any change to a resource's
rows, through depot2 or plain SQL, drops that row (triggers), so the resource
is read from its rows until it is written again (a document) or rebuilt.
"""

import contextlib
import json
import math
from urllib.parse import quote

from ..i18n import t

# Columns used by the domain. Optional/extension fields retain their type and
# presence in record_fields; structured extensions use typed attribute rows.
TEXT_COLUMNS = (
    "id",
    "name",
    "n",
    "title",
    "topic",
    "text",
    "status",
    "state",
    "stage",
    "size",
    "brief",
    "branch",
    "st",
    "pr_url",
    "added",
    "created",
    "started",
    "finished",
    "at",
    "ts",
    "by",
    "why",
    "reason",
    "from",
    "to",
    "where",
    "role",
    "agent",
    "agent_id",
    "character",
    "type",
    "ref",
    "round",
    "point",
    "outcome",
    "ci",
    "source",
    "note",
    "date",
    "question",
    "recommendation",
    "decision",
    "section",
    "kind",
    "words",
    "area",
    "file",
    "key",
    "ours",
    "theirs",
    "who",
    "event",
    "track",
    "car",
    "object",
    "step",
    "sha256",
    "summary_en_path",
    "summary_en_sha256",
    "path",
)
NUMBER_COLUMNS = (
    "priority",
    "pr",
    "est_mtok",
    "spent_mtok",
    "est_pct",
    "spent_pct",
    "amount",
    "balance_after",
    "seq",
    "version",
    "returns",
    "next",
    "next_lock",
    "schema",
    "order",
    "gap",
    "reflected_ledger_seq",
    "reflected_decision_seq",
    "forced",
    "off_route",
    "return",
    "check",
    "autostart",
    "parked",
    "asked",
)
COLUMNS = {**dict.fromkeys(TEXT_COLUMNS, "TEXT"), **dict.fromkeys(NUMBER_COLUMNS, "NUMERIC")}
DATASETS = {
    "tracks": ("tracks", "tracks"),
    "trains": ("trains", "trains"),
    "stack": ("objects", "stack_objects"),
    "team-stack": ("objects", "team_stack_objects"),
    "wishes": ("entries", "wishes"),
    "think": ("entries", "thought_items"),
    "todo": ("entries", "todos"),
    "principles": ("entries", "principles"),
    "agents": ("agents", "agents"),
    "ballots": ("entries", "ballots"),
    "merge-queue": ("entries", "merge_entries"),
    "merge-resolutions": ("items", "merge_resolutions"),
}
DOMAIN_TABLES = tuple(
    dict.fromkeys(
        [v[1] for v in DATASETS.values()]
        + [
            "collection_heads",
            "cars",
            "car_aliases",
            "stage_transitions",
            "history_records",
        ]
    )
)

STREAM_TABLES = {
    "ledger": "ledger_transactions",
    "pending": "pending_awards",
    "decisions": "owner_decisions",
    "brainstorms": "brainstorms",
    "orders": "orders",
}
# character_thoughts is history only: old rows stay (export, backup), nothing writes or reads them now
DOMAIN_TABLES += (*tuple(STREAM_TABLES.values()), "portrait_versions", "character_thoughts")
TABLE_COLUMNS = {
    "collection_heads": ("schema", "next", "next_lock", "reflected_ledger_seq", "reflected_decision_seq"),
    "tracks": ("id", "title", "added", "est_mtok"),
    "cars": (
        "n",
        "title",
        "status",
        "stage",
        "priority",
        "size",
        "brief",
        "branch",
        "pr",
        "st",
        "added",
        "est_mtok",
        "spent_mtok",
        "returns",
    ),
    "car_aliases": ("n", "title", "to", "at", "by", "why"),
    "trains": ("name", "title", "state", "status", "priority", "added", "started", "finished"),
    "stage_transitions": ("stage", "from", "at", "by", "why", "forced", "off_route", "return"),
    "ledger_transactions": (
        "id",
        "seq",
        "ts",
        "type",
        "character",
        "amount",
        "balance_after",
        "ref",
        "round",
        "point",
        "reason",
        "asked",
    ),
    "owner_decisions": ("id", "seq", "ts", "text", "round", "point"),
    "portrait_versions": ("version", "sha256", "path", "source", "note", "summary_en_path", "summary_en_sha256"),
    "character_thoughts": ("ts", "text", "round"),
}
for _table in DOMAIN_TABLES:
    TABLE_COLUMNS.setdefault(_table, tuple(COLUMNS))


def canonical(key):
    return key.removesuffix(".jsonl").removesuffix(".json")


def quoted(name):
    # All identifiers come from the fixed schema, never from a caller's SQL.
    return '"' + name.replace('"', '""') + '"'


DATA_SCHEMA = """
CREATE TABLE resources(name TEXT PRIMARY KEY, mode TEXT NOT NULL CHECK(mode IN ('object','events')),
    revision INTEGER NOT NULL DEFAULT 0, root_id INTEGER REFERENCES records(id) DEFERRABLE INITIALLY DEFERRED);
CREATE TABLE records(id INTEGER PRIMARY KEY, resource TEXT NOT NULL REFERENCES resources(name),
    table_name TEXT NOT NULL, record_key TEXT NOT NULL, parent_id INTEGER REFERENCES records(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL, position INTEGER NOT NULL, immutable INTEGER NOT NULL DEFAULT 0,
    UNIQUE(resource,record_key));
CREATE INDEX records_parent ON records(parent_id,field_name,position);
CREATE INDEX records_resource ON records(resource,table_name);
CREATE TABLE record_fields(record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    name TEXT NOT NULL, kind TEXT NOT NULL, storage TEXT NOT NULL, PRIMARY KEY(record_id,name));
CREATE TABLE attributes(id INTEGER PRIMARY KEY, record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL, parent_id INTEGER REFERENCES attributes(id) ON DELETE CASCADE,
    name TEXT, position INTEGER NOT NULL, kind TEXT NOT NULL, text_value TEXT, integer_value INTEGER, real_value REAL);
CREATE INDEX attributes_record ON attributes(record_id,field_name);
CREATE TABLE dependencies(record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL, position INTEGER NOT NULL, target_ref TEXT NOT NULL,
    PRIMARY KEY(record_id,field_name,position));
CREATE TABLE record_notes(record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(record_id,position));
CREATE TABLE train_cars(record_id INTEGER NOT NULL REFERENCES records(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, car_ref TEXT NOT NULL, PRIMARY KEY(record_id,position));
CREATE INDEX attributes_parent ON attributes(parent_id);
CREATE TABLE history_events(seq INTEGER PRIMARY KEY AUTOINCREMENT,
    resource TEXT NOT NULL REFERENCES resources(name), record_id INTEGER NOT NULL UNIQUE REFERENCES records(id),
    body TEXT);
CREATE TABLE snapshots(id INTEGER PRIMARY KEY AUTOINCREMENT,
    resource TEXT NOT NULL UNIQUE REFERENCES resources(name), body TEXT);
CREATE INDEX history_resource ON history_events(resource,seq);
CREATE TABLE command_log(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, message TEXT NOT NULL);
CREATE TRIGGER history_no_update BEFORE UPDATE OF seq,resource,record_id ON history_events
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TRIGGER history_no_delete BEFORE DELETE ON history_events BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TRIGGER records_no_update BEFORE UPDATE ON records WHEN old.immutable=1
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
CREATE TRIGGER records_no_delete BEFORE DELETE ON records WHEN old.immutable=1
    BEGIN SELECT RAISE(ABORT,'history is append-only'); END;
"""
for _table in DOMAIN_TABLES:
    _columns = ",".join(f"{quoted(k)} {COLUMNS[k]}" for k in TABLE_COLUMNS[_table])
    _parent = (
        ",track_record_id INTEGER NOT NULL REFERENCES tracks(record_id) DEFERRABLE INITIALLY DEFERRED"
        if _table in ("cars", "car_aliases")
        else ""
    )
    DATA_SCHEMA += (
        f"CREATE TABLE {_table}(record_id INTEGER PRIMARY KEY REFERENCES records(id) ON DELETE CASCADE,"
        f"{_columns}{_parent});\n"
    )
    for _operation in ("UPDATE", "DELETE"):
        DATA_SCHEMA += (
            f"CREATE TRIGGER {_table}_immutable_{_operation.lower()} BEFORE {_operation} ON {_table} "
            "WHEN (SELECT immutable FROM records WHERE id=old.record_id)=1 "
            "BEGIN SELECT RAISE(ABORT,'history is append-only'); END;\n"
        )
for _table in ("record_fields", "attributes", "dependencies", "record_notes", "train_cars"):
    for _operation in ("UPDATE", "DELETE"):
        DATA_SCHEMA += (
            f"CREATE TRIGGER {_table}_immutable_{_operation.lower()} BEFORE {_operation} ON {_table} "
            "WHEN (SELECT immutable FROM records WHERE id=old.record_id)=1 "
            "BEGIN SELECT RAISE(ABORT,'history is append-only'); END;\n"
        )
# Indexes for the foreign keys a delete looks up (an attribute's children; a track's cars and aliases).
DATA_SCHEMA += (
    "CREATE INDEX cars_track ON cars(track_record_id);\n"
    "CREATE INDEX car_aliases_track ON car_aliases(track_record_id);\n"
)
# The rows stay authoritative: any change to a resource's rows, through depot2 or plain SQL, drops its snapshot row.
for _table in ("records", *DOMAIN_TABLES, "record_fields", "attributes", "dependencies", "record_notes", "train_cars"):
    for _operation, _rows in (("INSERT", ("new",)), ("UPDATE", ("new", "old")), ("DELETE", ("old",))):
        _of = (
            (lambda r: f"{r}.resource")
            if _table == "records"
            else (lambda r: f"(SELECT resource FROM records WHERE id={r}.record_id)")
        )
        DATA_SCHEMA += (
            f"CREATE TRIGGER {_table}_snapshot_{_operation.lower()} AFTER {_operation} ON {_table} BEGIN "
            + "".join(f"DELETE FROM snapshots WHERE resource={_of(r)}; " for r in _rows)
            + "END;\n"
        )


def snapshot_text(value):
    """A document's or an event's JSON snapshot: compact, every value as it is (kind() admits only JSON's)."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def kind(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float) and math.isfinite(value):
        return "float"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "list"
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return "dict"
    raise ValueError(t("storage.unsupported_value", type=type(value).__name__))


def equivalent(left, right):
    """Preserve API types: False, 0 and 0.0 are distinct stored values."""
    if kind(left) != kind(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(equivalent(left[k], right[k]) for k in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(equivalent(a, b) for a, b in zip(left, right, strict=True))
    return left == right


def atom(value_kind, value):
    if value_kind == "null":
        return None
    return {"bool": bool, "int": int, "float": float, "str": str}[value_kind](value)


def insert_value(db, rid, field, value, parent=None, name=None, position=0):
    value_kind = kind(value)
    text = value if value_kind == "str" else None
    integer = int(value) if value_kind in ("int", "bool") else None
    real = value if value_kind == "float" else None
    cursor = db.execute(
        "INSERT INTO attributes(record_id,field_name,parent_id,name,position,kind,text_value,integer_value,real_value) "
        "VALUES(?,?,?,?,?,?,?,?,?) RETURNING id",
        (rid, field, parent, name, position, value_kind, text, integer, real),
    )
    node_id = cursor.fetchone()[0]
    if value_kind in ("list", "dict"):
        items = value.items() if value_kind == "dict" else enumerate(value)
        for i, (key, child) in enumerate(items):
            insert_value(db, rid, field, child, node_id, str(key) if value_kind == "dict" else None, i)


def read_values(db, rid):
    nodes = db.execute(
        "SELECT id,field_name,parent_id,name,position,kind,text_value,integer_value,real_value "
        "FROM attributes WHERE record_id=? ORDER BY id",
        (rid,),
    ).fetchall()
    values, roots = {}, {}
    for node, field, parent, name, _position, value_kind, text, integer, real in nodes:
        value = (
            {}
            if value_kind == "dict"
            else []
            if value_kind == "list"
            else atom(value_kind, text if value_kind == "str" else real if value_kind == "float" else integer)
        )
        values[node] = value
        if parent is None:
            roots[field] = value
        elif isinstance(values[parent], dict):
            values[parent][name] = value
        else:
            values[parent].append(value)
    return roots


_SELECT_ROW: dict = {}  # table → its row's SELECT: built once, not for every record read


def _select_row(table):
    sql = _SELECT_ROW.get(table)
    if sql is None:
        sql = _SELECT_ROW[table] = (
            f"SELECT {','.join(map(quoted, TABLE_COLUMNS[table]))} FROM {table} WHERE record_id=?"
        )
    return sql


def read_record(db, rid):
    record = db.execute("SELECT table_name FROM records WHERE id=?", (rid,)).fetchone()
    if record is None:
        raise ValueError(t("storage.missing_record"))
    table = record[0]
    fields = TABLE_COLUMNS[table]
    row = db.execute(_select_row(table), (rid,)).fetchone()
    columns = dict(zip(fields, row, strict=True))
    values = read_values(db, rid)
    result = {}
    for name, value_kind, storage in db.execute(
        "SELECT name,kind,storage FROM record_fields WHERE record_id=? ORDER BY rowid", (rid,)
    ).fetchall():
        if storage == "column":
            result[name] = atom(value_kind, columns[name])
        elif storage == "attributes":
            result[name] = values[name]
        elif storage == "children":
            result[name] = [
                read_record(db, r[0])
                for r in db.execute(
                    "SELECT id FROM records WHERE parent_id=? AND field_name=? ORDER BY position", (rid, name)
                ).fetchall()
            ]
        elif storage == "dependencies":
            result[name] = [
                r[0]
                for r in db.execute(
                    "SELECT target_ref FROM dependencies WHERE record_id=? AND field_name=? ORDER BY position",
                    (rid, name),
                ).fetchall()
            ]
        elif storage == "notes":
            result[name] = [
                r[0]
                for r in db.execute(
                    "SELECT body FROM record_notes WHERE record_id=? ORDER BY position", (rid,)
                ).fetchall()
            ]
        elif storage == "train-cars":
            result[name] = [
                r[0]
                for r in db.execute(
                    "SELECT car_ref FROM train_cars WHERE record_id=? ORDER BY position", (rid,)
                ).fetchall()
            ]
    return result


_ATOM = {"bool": bool, "int": int, "float": float, "str": str}


def _tuples(db, sql, args):
    """The rows as plain tuples: in bulk, a Row object per row costs more than reading it."""
    cursor = db.cursor()
    with contextlib.suppress(AttributeError, TypeError):
        cursor.row_factory = None
    return cursor.execute(sql, args)


def _of_resource(sql, resource, *args):
    """The rows of a table whose records belong to the resource, by the records' (resource, table_name) index."""
    return (
        sql + " WHERE record_id IN (SELECT id FROM records WHERE resource=?" + (" AND table_name=?)" if args else ")")
    )


class RowTree:
    """A resource's whole tree of rows read at once: a few queries for the resource (its records, each domain table,
    record_fields, attributes and the ordered lists), the values built in memory. read_record's values, without a query
    per record and per child list.
    """

    def __init__(self, db, resource) -> None:
        self.tables: dict = {}
        self.children: dict = {}
        for rid, table, parent, field in _tuples(
            db,
            "SELECT id,table_name,parent_id,field_name FROM records WHERE resource=? "
            "ORDER BY parent_id,field_name,position",
            (resource,),
        ):
            self.tables[rid] = table
            if parent is not None:
                self.children.setdefault((parent, field), []).append(rid)
        self.columns: dict = {}
        self.index: dict = {}
        for table in set(self.tables.values()):
            names = TABLE_COLUMNS[table]
            self.index[table] = {name: i for i, name in enumerate(names, 1)}
            sql = _of_resource(f"SELECT record_id,{','.join(map(quoted, names))} FROM {table}", resource, table)
            for row in _tuples(db, sql, (resource, table)):
                self.columns[row[0]] = row
        self.fields: dict = {}
        for rid, name, value_kind, storage in _tuples(
            db,
            _of_resource("SELECT record_id,name,kind,storage FROM record_fields", resource) + " ORDER BY rowid",
            (resource,),
        ):
            self.fields.setdefault(rid, []).append((name, value_kind, storage))
        self.attributes: dict = {}
        nodes: dict = {}
        for rid, node, field, parent, name, value_kind, text, integer, real in _tuples(
            db,
            _of_resource(
                "SELECT record_id,id,field_name,parent_id,name,kind,text_value,integer_value,real_value FROM attributes",
                resource,
            )
            + " ORDER BY id",
            (resource,),
        ):
            if value_kind == "str":
                value = text
            elif value_kind == "dict":
                value = {}
            elif value_kind == "list":
                value = []
            elif value_kind == "null":
                value = None
            else:
                value = atom(value_kind, real if value_kind == "float" else integer)
            nodes[node] = value
            if parent is None:
                self.attributes.setdefault(rid, {})[field] = value
            elif isinstance(nodes[parent], dict):
                nodes[parent][name] = value
            else:
                nodes[parent].append(value)
        self.lists: dict = {}
        for sql in (
            "SELECT record_id,'dependencies',field_name,target_ref FROM dependencies",
            "SELECT record_id,'notes','',body FROM record_notes",
            "SELECT record_id,'train-cars','',car_ref FROM train_cars",
        ):
            order = (
                " ORDER BY record_id,field_name,position" if "dependencies" in sql else " ORDER BY record_id,position"
            )
            for rid, storage, field, item in _tuples(db, _of_resource(sql, resource) + order, (resource,)):
                self.lists.setdefault((rid, storage, field), []).append(item)

    def record(self, rid):
        table = self.tables.get(rid)
        if table is None:
            raise ValueError(t("storage.missing_record"))
        row = self.columns[rid]
        index = self.index[table]
        result = {}
        for name, value_kind, storage in self.fields.get(rid, ()):
            if storage == "column":
                value = row[index[name]]
                result[name] = None if value_kind == "null" else _ATOM[value_kind](value)
            elif storage == "attributes":
                result[name] = self.attributes[rid][name]
            elif storage == "children":
                result[name] = [self.record(child) for child in self.children.get((rid, name), ())]
            elif storage in ("dependencies", "notes", "train-cars"):
                result[name] = list(self.lists.get((rid, storage, name if storage == "dependencies" else ""), ()))
        return result


def read_stream(db, resource, bodies=True):
    """A history's records in order: each event's JSON body, one query for the whole history (bodies=False, or an
    event without one: from its rows, RowTree's few queries).
    """
    if not bodies:
        tree = RowTree(db, resource)
        return [
            tree.record(r[0])
            for r in db.execute("SELECT record_id FROM history_events WHERE resource=? ORDER BY seq", (resource,))
        ]
    rows = _tuples(
        db, "SELECT record_id,body FROM history_events WHERE resource=? ORDER BY seq", (resource,)
    ).fetchall()
    if all(r[1] is not None for r in rows):
        return json.loads("[" + ",".join(r[1] for r in rows) + "]")
    tree = None
    out = []
    for rid, body in rows:
        if body is not None:
            out.append(json.loads(body))
            continue
        if tree is None:
            tree = RowTree(db, resource)
        out.append(tree.record(rid))
    return out


def child_table(table, resource, field):
    if table == "collection_heads" and resource in DATASETS and field == DATASETS[resource][0]:
        return DATASETS[resource][1]
    if table == "tracks" and field in ("cars", "moved_out"):
        return "cars" if field == "cars" else "car_aliases"
    if field == "stages":
        return "stage_transitions"
    return None


def save_record(db, resource, table, record_key, value, parent=None, field="", position=0, old=None, row=None):
    """The record's rows brought to value, only what differs. old: its value as its rows hold it now, when the caller
    has it (no read of the record then); row: its (id, position), when the caller has them.
    """
    if not isinstance(value, dict):
        raise TypeError(f"Expected a record for {table}")
    old_row = row
    if old_row is None:
        old_row = db.execute(
            "SELECT id,position FROM records WHERE resource=? AND record_key=?", (resource, record_key)
        ).fetchone()
    if old_row is not None:
        rid = old_row[0]
        if old is None:
            old = read_record(db, rid)
        if old_row[1] != position:
            db.execute("UPDATE records SET position=? WHERE id=?", (position, rid))
        if equivalent(old, value):
            return rid
    else:
        old = {}
        rid = db.execute(
            "INSERT INTO records(resource,table_name,record_key,parent_id,field_name,position) VALUES(?,?,?,?,?,?) RETURNING id",
            (resource, table, record_key, parent, field, position),
        ).fetchone()[0]
        extra, args = (",track_record_id", [parent]) if table in ("cars", "car_aliases") else ("", [])
        db.execute(f"INSERT INTO {table}(record_id{extra}) VALUES(?{',?' if args else ''})", [rid, *args])
    for name in set(old) - set(value):
        clear_field(db, rid, name)
        if name in TABLE_COLUMNS[table]:
            db.execute(f"UPDATE {table} SET {quoted(name)}=NULL WHERE record_id=?", (rid,))
    for name, item in value.items():
        value_kind = kind(item)
        if name in old and equivalent(old[name], item):
            continue
        nested_table = child_table(table, resource, name)
        if nested_table and value_kind == "list":
            previous_storage = db.execute(
                "SELECT storage FROM record_fields WHERE record_id=? AND name=?", (rid, name)
            ).fetchone()
            if previous_storage is not None and previous_storage[0] != "children":
                clear_field(db, rid, name)
            previous = {
                r[0]: (r[1], r[2])
                for r in db.execute(
                    "SELECT record_key,id,position FROM records WHERE parent_id=? AND field_name=? ORDER BY position",
                    (rid, name),
                ).fetchall()
            }
            # The old list is these children in the same order (read from them): each child's old value, no read.
            before = old.get(name) if previous_storage is not None and previous_storage[0] == "children" else None
            olds = (
                dict(zip(previous, before, strict=True))
                if isinstance(before, list) and len(before) == len(previous)
                else {}
            )
            seen = set()
            for i, child in enumerate(item):
                identity = child.get("id", child.get("name", child.get("n", child.get("key", i))))
                if nested_table == "ballots":
                    identity = child.get("round", i)
                key = record_key + "/" + name + "/" + quote(str(identity), safe="")
                if key in seen:
                    raise ValueError(t("storage.duplicate_nested", table=nested_table, identity=identity))
                seen.add(key)
                save_record(db, resource, nested_table, key, child, rid, name, i, olds.get(key), previous.get(key))
            for key, (child_id, _position) in previous.items():
                if key not in seen:
                    db.execute("DELETE FROM records WHERE id=?", (child_id,))
            storage = "children"
        else:
            clear_field(db, rid, name)
            if name in TABLE_COLUMNS[table] and (
                value_kind == "null"
                or (COLUMNS[name] == "TEXT" and value_kind == "str")
                or (COLUMNS[name] == "NUMERIC" and value_kind in ("int", "float", "bool"))
            ):
                db.execute(f"UPDATE {table} SET {quoted(name)}=? WHERE record_id=?", (item, rid))
                storage = "column"
            elif name in ("after", "depends_on") and value_kind == "list" and all(isinstance(x, str) for x in item):
                db.executemany(
                    "INSERT INTO dependencies(record_id,field_name,position,target_ref) VALUES(?,?,?,?)",
                    [(rid, name, i, v) for i, v in enumerate(item)],
                )
                storage = "dependencies"
            elif name == "notes" and value_kind == "list" and all(isinstance(x, str) for x in item):
                db.executemany(
                    "INSERT INTO record_notes(record_id,position,body) VALUES(?,?,?)",
                    [(rid, i, v) for i, v in enumerate(item)],
                )
                storage = "notes"
            elif (
                table == "trains" and name == "cars" and value_kind == "list" and all(isinstance(x, str) for x in item)
            ):
                db.executemany(
                    "INSERT INTO train_cars(record_id,position,car_ref) VALUES(?,?,?)",
                    [(rid, i, v) for i, v in enumerate(item)],
                )
                storage = "train-cars"
            else:
                if name in TABLE_COLUMNS[table]:
                    db.execute(f"UPDATE {table} SET {quoted(name)}=NULL WHERE record_id=?", (rid,))
                insert_value(db, rid, name, item)
                storage = "attributes"
        db.execute(
            "INSERT INTO record_fields(record_id,name,kind,storage) VALUES(?,?,?,?) ON CONFLICT(record_id,name) "
            "DO UPDATE SET kind=excluded.kind,storage=excluded.storage",
            (rid, name, value_kind, storage),
        )
    return rid


def clear_field(db, rid, name):
    db.execute("DELETE FROM record_fields WHERE record_id=? AND name=?", (rid, name))
    db.execute("DELETE FROM attributes WHERE record_id=? AND field_name=?", (rid, name))
    db.execute("DELETE FROM dependencies WHERE record_id=? AND field_name=?", (rid, name))
    if name == "notes":
        db.execute("DELETE FROM record_notes WHERE record_id=?", (rid,))
    if name == "cars":
        db.execute("DELETE FROM train_cars WHERE record_id=?", (rid,))
    # Children are synchronized in place when a list changes. Removing the
    # field altogether must also remove its owned rows.
    db.execute("DELETE FROM records WHERE parent_id=? AND field_name=?", (rid, name))
