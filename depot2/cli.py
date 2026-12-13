"""depot2 — the command line: the tracks and their cars by stage (the board and its gates), the trains, the stack and
the executors' runs, the merge queue, the queues, the principles, and the team rounds. See README.md (its «Commands»:
every command), or any command's --help.
"""  # noqa: EXE002

import argparse
import contextlib
import io
import json
import os
import re
import sqlite3
import sys

from . import (
    characters,
    config,
    i18n,
)
from . import priority as pri
from .executors import FatalError
from .i18n import t
from .ledger import Decisions, Ledger, LedgerError, Pending
from .modules.railway.cars import labels as stage_labels
from .modules.railway.cars import lifecycle as stage_lifecycle
from .modules.railway.cars.service import CarService
from .persona import Persona
from .store import LockBusy, State, now_iso, today


def cmd_db(state, cfg, a):
    from .storage.remote import RemoteRepository
    from .storage.search import embedding_status

    repo = state.repository
    if a.action == "export":
        from .migrate import export_files

        target = os.path.abspath(os.path.expanduser(a.target))
        if os.path.exists(target):
            raise ValueError(t("cli.exists_new_folder", path=target))
        os.makedirs(target)
        from .storage.texts import EXPORT_BODIES, is_export_key

        with repo.snapshot():
            keys = export_files(state, target)
        texts = sum(1 for k in keys if k.startswith(EXPORT_BODIES + "/"))
        print(t("cli.db_export", n=sum(1 for k in keys if not is_export_key(k)), texts=texts, dir=target))
        return 0
    if a.action == "status" and not repo.available():
        result = {"backend": "sqlite", "initialized": False}
    elif a.action == "backup":
        target = os.path.abspath(os.path.expanduser(a.target))
        repo.backup(target)
        result = {"backup": target, "integrity": "ok"}
    elif a.action == "check":
        result = {"integrity": repo.check()}
    else:
        with repo.snapshot(), repo.connection() as db:
            result = {
                "backend": "libsql" if isinstance(repo, RemoteRepository) else "sqlite",
                "initialized": True,
                "records": db.execute("SELECT count(*) FROM records").fetchone()[0],
                "events": db.execute("SELECT count(*) FROM history_events").fetchone()[0],
                "entities": db.execute("SELECT count(*) FROM entities").fetchone()[0],
                "texts": db.execute("SELECT count(*) FROM texts").fetchone()[0],
                "text_versions": db.execute("SELECT count(*) FROM text_versions").fetchone()[0],
                "text_bodies": db.execute("SELECT count(*) FROM text_bodies").fetchone()[0],
                "text_chunks": db.execute("SELECT count(*) FROM text_chunks").fetchone()[0],
                "embeddings": embedding_status(repo, cfg),
            }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_search(state, cfg, a):
    from .storage.index import rebuild
    from .storage.search import refresh_embeddings, search

    if not state.is_sqlite:
        raise ValueError(t("cli.db_uninitialized"))
    if a.rebuild:
        if a.query or a.vector:
            raise ValueError(t("cli.search_rebuild_alone"))
        with state.lock():
            result = {"indexed": rebuild(state.repository)}
        if a.embeddings:
            result["embeddings"] = refresh_embeddings(state.repository, cfg)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("embeddings", {}).get("failed") else 0
    if a.embeddings:
        raise ValueError(t("cli.search_embeddings_rebuild"))
    if not a.query:
        raise ValueError(t("cli.search_query"))
    result = search(
        state.repository, a.query, kind=a.type, stage=a.stage, limit=a.limit, offset=a.offset, vector=a.vector, cfg=cfg
    )
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        from .storage.texts import shown_key

        for row in result["results"]:
            if "key" in row:  # a text: its key (as a person types it) and version beside its owner, its other paths
                print(t("cli.search_text", ref=row["ref"], type=row["type"], title=row["title"],
                        text=shown_key(row["key"]), version=row["version"]))  # fmt: skip
                if row.get("keys"):
                    print("  " + t("cli.search_text_also", texts=", ".join(shown_key(k) for k in row["keys"][1:])))
            else:
                print(f"{row['ref']} [{row['type']}] {row['title']}")
            if row["excerpt"]:
                print("  " + row["excerpt"].replace("\n", " "))
    return 0


def _texts_out(body):
    """A text's body on stdout as its bytes (its CRLF, its BOM kept), whatever the terminal's encoding."""
    out = getattr(sys.stdout, "buffer", None)
    if out is None:
        sys.stdout.write(body)
        return
    sys.stdout.flush()
    out.write(body.encode("utf-8"))
    out.flush()


def _texts_refused(refused):
    """The files a texts command could not take, one line each on stderr ((path, why)): the one exit rule of
    `texts put` and `texts sync`, 1 when any was refused, else 0.
    """
    for path, why in refused:  # a line break in a name is shown escaped: one line per file
        line = t("cli.texts_refused", path=path, why=why)
        print(line.replace("\r", "\\r").replace("\n", "\\n"), file=sys.stderr)
    return 1 if refused else 0


def _texts_given(ags):
    """The lines of a start or a hand-over that name what the run reads from the database (the brief, the rules): the
    command to type and the version of each, then the rules not handed on, with why.
    """
    from . import briefs, textsrc
    from .storage.texts import key_of, settings, shown_key

    root = ags.state.root
    out = []
    if ags.brief_given:
        ref, path, version, refused = ags.brief_given
        if version is None:  # met just now and still no text: why, in the one set of words
            out.append(t("cli.agent_brief_none", why=textsrc.not_imported(path, settings(ags.cfg)[0])))
        else:
            out.append(t("cli.agent_brief", cmd=briefs.show_command(ref, version), version=version))
            if refused:
                out.append("⚠ " + refused)
    shown = [(briefs.show_command(shown_key(key_of(root, p)), v), v) for p, v, _ in ags.rules_given]
    items = [t("cli.agent_rule_item", cmd=cmd, version=v if v is not None else "—") for cmd, v in shown]
    if items:
        out.append(t("cli.agent_rules", items=", ".join(items)))
    out += ["⚠ " + w for _, _, w in ags.rules_given if w]  # the last version is handed on: refused_words
    out += ["⚠ " + t("cli.agent_rule_not", path=p, why=why) for p, why in ags.rules_named[1]]
    return out


def cmd_texts(state, cfg, a):
    """The depot's texts (storage/texts.py): list, show, log, put (a project's files in), sync (their sources again)."""
    from .storage.texts import REFUSED, Texts, refusal, shown_key

    if not state.is_sqlite:
        raise ValueError(t("cli.db_uninitialized"))
    texts = Texts(state.repository, cfg)
    act = a.action or "list"
    if act == "put":
        refused = []
        for path in a.paths:
            try:
                r = texts.import_file(path, a.kind, a.owner, by="texts put", why=a.why)
            except REFUSED as e:  # named by the file it read (a place of the depot's own texts: there, key_of)
                refused.append((path, refusal(e, getattr(e, "filename", None) or path)))
                continue
            print(t("cli.texts_put_new" if r["changed"] else "cli.texts_put_same", text=shown_key(r["key"]),
                    version=r["version"]))  # fmt: skip
            if r["changed"]:
                state.repository.audit(now_iso(), "texts put %s v%d" % (r["key"], r["version"]))  # noqa: UP031
        return _texts_refused(refused)
    if act == "sync":
        from . import textsrc

        r, missing = textsrc.sync(state, cfg, texts, dry_run=a.dry_run, by="texts sync")
        head = [t("cli.texts_sync_dry")] if a.dry_run else []
        for key in r["changed"]:
            head.append(t("cli.texts_sync_changed", text=shown_key(key)))
        for key in r["back"]:
            head.append(t("cli.texts_sync_back", text=shown_key(key)))
        for key in r["gone"]:
            head.append(t("cli.texts_sync_gone", text=shown_key(key)))
        for line in head:
            print(line)
        print(t("cli.texts_sync_done", checked=r["checked"], changed=len(r["changed"]), back=len(r["back"]),
                gone=len(r["gone"]), same=r["same"], kept=r["kept"], refused=len(r["refused"])))  # fmt: skip
        if not a.dry_run and (r["changed"] or r["back"] or r["gone"]):
            state.repository.audit(now_iso(), "texts sync: %d new versions" % len(r["changed"]))  # noqa: UP031
        for line in missing:  # a closed car's brief whose file is gone: a warning, not a refusal (exit 0)
            print("⚠ " + line, file=sys.stderr)
        return _texts_refused([(shown_key(key), why) for key, why in r["refused"]])
    if act in ("show", "log"):
        from . import briefs

        named, key = briefs.of_ref(state, a.key)  # a car's or an object's ref leads to its brief and to nothing else
        keys = ([key] if key and texts.head(key) else []) if named else texts.find(a.key)
        if not keys:
            raise ValueError(t("cli.texts_none", text=a.key))
        if len(keys) > 1:
            raise ValueError(t("cli.texts_many", text=a.key, keys=", ".join(shown_key(k) for k in keys)))
        key = keys[0]
        if act == "log":
            versions = texts.versions(key)
            if a.json:
                print(json.dumps({"key": key, "versions": versions}, ensure_ascii=False, indent=1))
            for v in [] if a.json else versions:
                print(t("cli.texts_log_line", version=v["version"], at=v["at"], by=v["by"], bytes=v["bytes"],
                        sha=v["sha256"][:12], why=v["why"] or ""))  # fmt: skip
            return 0
        body = texts.read(key, a.version)
        if body is None:
            raise ValueError(t("cli.texts_no_version", text=shown_key(key), version=a.version))
        if a.json:
            h = texts.head(key)
            print(json.dumps(dict(h, shown=a.version or h["version"], text=body), ensure_ascii=False, indent=1))
        else:
            _texts_out(body)
        return 0
    heads = texts.listing(getattr(a, "kind", None), getattr(a, "owner", None))
    states = texts.source_states(heads)
    if getattr(a, "json", False):
        rows = [dict(h, source_state=states.get(h["key"])) for h in heads]
        print(json.dumps({"texts": rows}, ensure_ascii=False, indent=1))
        return 0
    if not heads:
        print(t("cli.texts_empty"))
    for h in heads:
        mark = {"changed": t("cli.texts_changed"), "gone": t("cli.texts_gone"),
                "unreadable": t("cli.texts_unreadable")}.get(states.get(h["key"]), "")  # fmt: skip
        print(t("cli.texts_line", text=shown_key(h["key"]), kind=h["kind"], owner=h["owner"] or "—",
                version=h["version"], bytes=h["bytes"], at=h["at"], mark=mark))  # fmt: skip
    return 0


def cmd_round(state, cfg, a):
    from .round import RoundAborted, run_round

    if a.resume:
        given = [
            f
            for f, v in (
                ("--kind", a.kind),
                ("--input", a.input),
                ("--context", a.context),
                ("--since", a.since),
                ("--pr", a.pr),
                ("--only", a.only),
                ("--brainstorm", a.brainstorm),
            )
            if v
        ]
        if given:
            raise ValueError(t("cli.round_resume_given", round=a.resume, given=", ".join(given)))
    elif not a.kind:
        raise ValueError(t("cli.round_kind"))
    only = characters.resolve(a.only) if a.only else None
    if a.item and not a.resume:  # the team stack's item this round runs: its `who` makes it solo
        from .tstack import TeamStack

        who = TeamStack(state, cfg).get(a.item).get("who")
        if who not in (None, "all"):
            if only and only != who:
                raise ValueError(
                    t("cli.round_solo_other", item=a.item, who=characters.name(who), only=characters.name(only))
                )
            if not only:
                only = who
                print(t("cli.round_solo", who=characters.name(who), item=a.item))
    try:
        r = run_round(
            state,
            cfg,
            a.kind,
            a.input,
            a.context or (),
            since=a.since,
            dry_run=a.dry_run,
            pr=a.pr,
            brainstorm=a.brainstorm,
            only=only,
            resume=a.resume,
        )
    except RoundAborted as e:
        print(t("cli.fatal", error=e), file=sys.stderr)
        return 2
    if r and a.item:
        from . import effort
        from .tstack import TeamStack

        o = TeamStack(state, cfg).record_round(a.item, r["id"], r["costs"])
        print(t("cli.round_item", item=a.item, round=r["id"], spent=effort.fmt(o["spent_mtok"], cfg)))
        state.commit("team: tstack {} ← round {}".format(a.item, r["id"]))
    if r:
        print()
        print(r["report"])
        if r.get("fatal"):  # the round is done and saved; its lock pass hit a fatal error
            print(t("cli.fatal", error=r["fatal"]), file=sys.stderr)
            return 2
    return 0


def cmd_report(state, cfg, a):
    """Rebuild a round's report.md from what the round saved and the ledger. No model call."""
    from .report import render

    text = render(state, a.round, cfg)
    state.atomic_write(os.path.join(state.rounds_dir(), a.round, "report.md"), text)  # its text, a new version
    print(text, end="")
    state.commit(f"team: report {a.round} rebuilt")
    return 0


def cmd_payout(state, cfg, a):
    cid = characters.resolve(a.character)
    led = Ledger(state)
    tx = led.payout(cid, a.n, a.reason, round_id=a.round, point=a.point, settles=a.settles)
    if a.settles:
        Pending(state).close(a.settles, a.reason, tx_id=tx["id"])
    print("%s %s +%d → %d" % (tx["id"], characters.name(cid), a.n, tx["balance_after"]))  # noqa: UP031
    state.commit("team: payout %s +%d (%s)" % (cid, a.n, a.reason[:80]))  # noqa: UP031
    return 0


def cmd_fine(state, cfg, a):
    """The owner's fine: n tokens from one character or all. Never below zero: prints what was taken."""
    cids = list(characters.IDS) if a.character == "all" else [characters.resolve(a.character)]
    led = Ledger(state)
    for cid in cids:
        tx = led.fine(cid, a.n, a.reason, round_id=a.round, point=a.point)
        taken = -tx["amount"]
        print(
            t(
                "cli.fine" if taken == a.n else "cli.fine_short",
                id=tx["id"],
                who=characters.name(cid),
                taken=taken,
                n=a.n,
                balance=tx["balance_after"],
            )
        )
    state.commit(
        "team: fine %s %d%s (%s)"  # noqa: UP031
        % (
            "all" if a.character == "all" else cids[0],
            a.n,
            "".join(" " + x for x in (a.round, a.point) if x),
            a.reason[:80],
        )
    )
    return 0


def cmd_refund(state, cfg, a):
    if a.auto:
        return cmd_auto_refund(state, cfg, a)
    if not a.reason:
        raise ValueError(t("cli.refund_reason"))
    cid = None if a.character == "all" else characters.resolve(a.character)
    txs = Ledger(state).refund_stakes(cid, a.round, point=a.point, reason=a.reason)
    for tx in txs:
        print(
            t(
                "cli.refund_line",
                id=tx["id"],
                who=characters.name(tx["character"]),
                n=tx["amount"],
                round=tx["round"],
                point=tx.get("point"),
                ref=tx["ref"],
                balance=tx["balance_after"],
            )
        )
    state.commit(
        "team: refund {} {}{} ({})".format(
            a.character, a.round, " " + a.point if a.point else "", (a.reason or "")[:80]
        )
    )
    return 0


def cmd_auto_refund(state, cfg, a):
    """`refund all --round R --auto`: what a round does as it ends, applied to an older round that
    still has open stakes. auto_refund transactions, not an owner action: no reflection.
    """
    from .ledger import AUTO_REASON

    if a.character != "all" or a.point:
        raise ValueError(t("cli.refund_auto_all"))
    led = Ledger(state)
    txs = led.auto_refund_round(a.round, a.reason or AUTO_REASON)
    if not txs:
        back = led.auto_refunds(a.round)
        raise LedgerError(
            t("cli.refund_nothing_back", round=a.round, n=len(back), first=back[0]["id"], last=back[-1]["id"])
            if back
            else t("cli.refund_nothing", round=a.round)
        )
    for tx in txs:
        print(
            t(
                "cli.refund_auto_line",
                id=tx["id"],
                who=characters.name(tx["character"]),
                n=tx["amount"],
                round=tx["round"],
                point=tx.get("point"),
                ref=tx["ref"],
                balance=tx["balance_after"],
            )
        )
    print(t("cli.refund_auto_done", n=len(txs), tokens=sum(x["amount"] for x in txs), round=a.round))
    state.commit("team: auto refund %s (%d stakes, %d tokens)" % (a.round, len(txs), sum(t["amount"] for t in txs)))  # noqa: UP031
    return 0


def cmd_forfeit(state, cfg, a):
    cid = None if a.character == "all" else characters.resolve(a.character)
    txs = Ledger(state).forfeit_stakes(cid, a.round, point=a.point, reason=a.reason)
    for tx in txs:
        print(
            t(
                "cli.forfeit_line",
                id=tx["id"],
                who=characters.name(tx["character"]),
                n=tx["stake"],
                round=tx["round"],
                point=tx.get("point"),
                ref=tx["ref"],
                balance=tx["balance_after"],
            )
        )
    state.commit(
        "team: forfeit {} {}{} ({})".format(
            a.character, a.round, " " + a.point if a.point else "", (a.reason or "")[:80]
        )
    )
    return 0


def cmd_brainstorm(state, cfg, a):
    """`brainstorm list [--all]` / `brainstorm cancel bs-NNNN --reason …` (it never ran: the fee back)."""
    from .extras import Brainstorms, kept_shown
    from .round import _brainstorm_failed

    log = Brainstorms(state)
    if a.action == "list":
        items = log.listing(all_=a.all)
        if a.json:
            print(json.dumps(items, ensure_ascii=False, indent=1))
            return 0
        for b in items:
            print(
                t(
                    "cli.brainstorm_line",
                    id=b["id"],
                    status=f"{b['status']:<9}",
                    who=characters.name(b["initiator"]),
                    round=b["round"],
                    ran=b.get("ran_in") or t("cli.not_run"),
                    topic=b["topic"],
                )
            )
            if b["status"] == "approved":
                print(t("cli.brainstorm_run", id=b["id"], topic=kept_shown(state, b["topic_file"])))
        if not items:
            print(t("cli.brainstorms_none_all" if a.all else "cli.brainstorms_none"))
        return 0
    b = log.get(a.id)
    if b["status"] != "approved":
        raise ValueError(t("cli.brainstorm_not_cancellable", id=a.id, status=b["status"]))
    refunds = _brainstorm_failed(state, Ledger(state), b, None, "never ran: " + a.reason)
    print(t("cli.brainstorm_cancelled", id=a.id, refunds=", ".join(refunds)))
    state.commit(f"team: brainstorm {a.id} cancelled ({a.reason[:80]})")
    return 0


def cmd_orders(state, cfg, a):
    from .extras import Orders, kept_shown

    items = Orders(state).listing(all_=a.all)
    if a.json:
        print(json.dumps(items, ensure_ascii=False, indent=1))
        return 0
    for o in items:
        print("%s %-8s %s (%s): %s" % (o["id"], o["status"], characters.name(o["character"]), o["round"], o["command"]))  # noqa: UP031
        print(
            t(
                "cli.order_line",
                seeds=o["seeds"],
                hardware=o["hardware"],
                threshold=o["threshold"],
                forecast=o["forecast"],
                why=o["why"],
            )
        )
        for r in o.get("results") or []:
            print(t("cli.order_result", result=kept_shown(state, r)))
        if o.get("outcome"):
            print(
                t("cli.order_settled", outcome=o["outcome"], tx=o.get("settle_tx"), reason=o.get("settle_reason") or "")
            )
    if not items:
        print(t("cli.orders_none_all" if a.all else "cli.orders_none"))
    return 0


def cmd_order(state, cfg, a):
    """`order done ord-NNNN --result F…` (the orchestrator ran it) / `order settle ord-NNNN moved|burn|refund`."""
    import shutil

    from .extras import Orders, kept_shown
    from .storage.texts import REFUSED, RESULT_KIND, Texts, full_path, key_of, shown_key

    log = Orders(state)
    o = log.get(a.id)
    if a.action == "done":
        if o["status"] != "queued":
            raise ValueError(t("cli.order_not_queued", id=a.id, status=o["status"]))
        missing = [f for f in a.result if not os.path.isfile(f)]
        if missing:
            raise ValueError(t("cli.order_no_result", files=", ".join(missing)))
        d = os.path.join(os.path.expanduser(cfg["orders"]["results_dir"]), a.id)
        texts = Texts(state.repository, cfg)  # a command runs after the migration that makes the database
        todo = []  # (the result's place in the results folder, its body when it is a text by the one rule)
        for f in a.result:
            to = os.path.join(d, os.path.basename(f))
            if os.path.exists(to):
                raise ValueError(t("cli.order_result_exists", path=to))
            if texts.head(key_of(state.root, to)) is not None:  # a text there, no file: named as a person types it
                raise ValueError(t("cli.order_result_exists", path=shown_key(key_of(state.root, to))))
            try:
                body = texts.read_file(f)[0]
            except REFUSED:  # a picture, a binary, a file over the limit: a file, copied as it is
                body = None
            todo.append((f, to, body))
        # the texts scanned at once (gates.scan): one held back stops the order before anything is copied or written
        texts.vet([(key_of(state.root, to), body) for _, to, body in todo if body is not None], strict=True)
        dest = []
        with state.transaction():
            for f, to, body in todo:
                if body is None:
                    os.makedirs(d, exist_ok=True)
                    shutil.copy2(f, to)
                    dest.append(full_path(to))  # a file: its full path (a relative folder from the current one)
                else:  # a text: in the database, keyed by its path (no copy, so no source); the record keeps its key
                    dest.append(key_of(state.root, to))
                    texts.write(dest[-1], body, RESULT_KIND, owner=a.id, by="order done", why=a.note)
        log.add(a.id, "done", results=dest, note=a.note)
        print(t("cli.order_done", id=a.id, files=", ".join(kept_shown(state, r) for r in dest)))
        state.commit(f"team: order {a.id} done")
        return 0
    if o["status"] != "done":
        raise ValueError(t("cli.order_not_done", id=a.id, status=o["status"]))
    led = Ledger(state)
    tx = led.order_settle(led.get(o["tx"]), a.outcome, cfg["orders"]["moved_bonus"], a.reason)
    log.add(a.id, "settled", outcome=a.outcome, settle_tx=tx["id"], settle_reason=a.reason)
    print(
        t(
            "cli.order_settle_line",
            id=a.id,
            outcome=a.outcome,
            who=characters.name(tx["character"]),
            amount=f"{tx['amount']:+d}",
            balance=tx["balance_after"],
        )
    )
    state.commit(f"team: order {a.id} settled {a.outcome} ({a.reason[:80]})")
    return 0


def _est(cfg, a, allow_range=False):
    """None when neither is given."""
    from . import effort

    pct, mt = getattr(a, "est_pct", None), getattr(a, "est_mtok", None)
    if pct is None and mt is None:
        return None
    return effort.est_from(cfg, pct, mt, allow_range=allow_range)


def _clears(a):
    """`--est-pct none` / `--est-mtok none` clears an estimate."""
    return any(str(getattr(a, k, None) or "").strip().lower() in ("none", "-") for k in ("est_pct", "est_mtok"))


def _spent(a, cfg):
    """--spent-mtok, or --transcript: the spend of a run's log as its executor reads it (agents.read_transcript), the
    one reading `agents attach` books a run from too.
    """
    from .agents import read_transcript

    spent, path = getattr(a, "spent_mtok", None), getattr(a, "transcript", None)
    if spent is not None and path:
        raise ValueError(t("cli.spent_or_transcript"))
    if path:
        rd = read_transcript(os.path.expanduser(path), cfg=cfg)
        if rd is None:
            raise ValueError(t("cli.transcript_none", path=path))
        if not rd["turns"]:
            raise ValueError(t("cli.transcript_no_usage", path=path))
        v = rd["mtok"]
        print(t("cli.transcript_mtok", path=path, mtok=f"{v:.4f}"))
        return v
    return spent


def _freed_slot(state, cfg):
    from .trains import freed_slot_lines

    return freed_slot_lines(state, cfg)


def _closed_car_object(state, cfg, oid, act):
    from .tracks import CAR_DONE, CAR_LABELS, Tracks

    t, c = Tracks(state, cfg).car_by_stack(oid)
    if c is not None and c["status"] in CAR_DONE:
        raise ValueError(
            i18n.t(
                "cli.closed_car_object",
                oid=oid,
                car=f"{t['id']}:{c['n']}",
                status=CAR_LABELS[c["status"]],
                act=act,
                car_status=c["status"],
            )
        )


def cmd_stack(state, cfg, a):
    """The stack: the agents' slots, the post-stack and the queue waiting for a slot; locks on any object."""
    from .stack import Stack, parse_yes_no
    from .tracks import done_needs_car

    stk = Stack(state, cfg)
    act = a.action
    auto = parse_yes_no(a.autostart) if getattr(a, "autostart", None) is not None else None
    if not act:
        if a.json:
            print(json.dumps(stk.to_json(), ensure_ascii=False, indent=1))
        else:
            print(stk.md(), end="")
        return 0
    from .tracks import Tracks

    link = []  # the stack link: what this means for a track's car (tracks.py on_stack)
    if act == "add":
        o = stk.add(
            a.title,
            brief=a.brief,
            branch=a.branch,
            depends=a.depends or (),
            at=a.at,
            pr=_pr_n(a.pr),
            pr_repo=_pr_repo(a.pr),
            status=a.status,
            size=a.size,
            est_mtok=_est(cfg, a),
            autostart=bool(auto),
            stage=_planning(a),
            priority=a.priority,
        )
        print(
            t(
                "cli.stack_added",
                id=o["id"],
                n=len(stk.queue()),
                max=stk.queue_max,
                autostart=t("stack.yes") if o["autostart"] else t("stack.no"),
                priority=pri.cell(o),
            )
        )
    elif act == "start":
        _closed_car_object(state, cfg, a.id, "start")
        was = stk.get(a.id)["where"]
        o = stk.start(a.id, branch=a.branch, reason=a.reason, force=a.force, why=a.why)
        _forced_line(a.id, stk.last_forced, a.why)
        if was == "post" and o["where"] == "queue":
            print(t("cli.stack_back_queue", id=o["id"], used=len(stk.in_slots()), slots=stk.slots_n))
        else:
            print(
                t(
                    "cli.stack_to_line_back" if was == "post" else "cli.stack_to_line",
                    id=o["id"],
                    used=len(stk.in_slots()),
                    slots=stk.slots_n,
                )
            )
        link = Tracks(state, cfg).on_stack(
            "start" if o["where"] == "slot" else "requeue",
            a.id,
            reason=a.reason,
            forced=stk.last_forced,
            why=a.why,
            branch=a.branch,
        )
    elif act == "post":
        tr = Tracks(state, cfg)
        _closed_car_object(state, cfg, a.id, "post")
        trk, c = tr.car_by_stack(a.id)
        was = stk.get(a.id)["where"]
        pr = stk.get(a.id).get("pr") or (c.get("pr") if c is not None else None)
        if c is not None:
            gate = tr.car_blockers(trk, c, lock=False)
            if gate:
                raise ValueError(
                    t("cli.stack_post_blocked", id=a.id, car=f"{trk['id']}:{c['n']}", gates=", ".join(gate))
                )
        reading = _post_reading(state, cfg, stk, a.id, pr)
        scan = _post_scan(state, cfg, stk, a, pr, reading)
        if scan is not None and scan["wrote"]:  # kept when the gates refuse the post: committed, the stack read anew
            state.commit("team: scan {} (stack post): {}".format(a.id, scan["side"]["filed"]["verdict"]))
            stk, tr = Stack(state, cfg), Tracks(state, cfg)
        o = stk.post(
            a.id,
            reason=a.reason,
            ci=a.ci,
            pr=pr,
            force=a.force,
            why=a.why,
            dod=_dod(a),
            principles=reading.verdict if reading else None,
            scan=scan["verdict"] if scan else None,
        )
        _forced_line(a.id, stk.last_forced, a.why)
        print(
            t(
                "cli.stack_posted_line" if was == "slot" else "cli.stack_posted_queue",
                id=a.id,
                n=len(stk.posted()),
                max=stk.post_max,
                pr=o["pr"],
                used=len(stk.in_slots()),
                slots=stk.slots_n,
            )
        )
        link = tr.on_stack("post", a.id, pr=o["pr"], forced=stk.last_forced, why=a.why)
        if reading:
            reading.save("stack post")  # read fresh from the disk: after the post and its car's link wrote
        if was == "slot":
            link += _freed_slot(state, cfg)
    elif act == "set":
        spent = _spent(a, cfg)
        o = stk.set(
            a.id,
            status=a.status,
            pr=_pr_n(a.pr),
            pr_repo=_pr_repo(a.pr),
            branch=a.branch,
            title=a.title,
            brief=a.brief,
            size=a.size,
            est_mtok=_est(cfg, a),
            spent_mtok=spent,
            autostart=auto,
            clear_est=_clears(a),
            ci=a.ci,
            dod=_dod(a),
            note=a.note,
            priority=a.priority,
        )
        print(t("cli.updated", id=a.id))
        if a.note is not None:
            print(t("cli.note_added", id=a.id, n=len(o["notes"]), note=o["notes"][-1]))
        if a.pr or spent is not None or a.priority is not None or a.branch:
            link = Tracks(state, cfg).on_stack(
                "set",
                a.id,
                pr=_pr_n(a.pr),
                pr_repo=o.get("pr_repo") if a.pr else None,  # as put_pr kept it (the config's spelling)
                spent_mtok=spent,
                priority=a.priority,
                branch=a.branch,
            )
    elif act == "move":
        stk.move(a.id, a.at)
        print(t("cli.stack_moved", id=a.id, at=[o["id"] for o in stk.queue()].index(a.id) + 1))
    elif act == "take":
        tr = Tracks(state, cfg)
        tr._stack = stk
        trk, c, lines = tr.take_object(a.id, a.to, n=a.n, size=a.size, title=a.title)
        for line in lines:
            print(line)
        print()
        print(tr.car_md(trk["id"]), end="")
    elif act == "done":
        tr = Tracks(state, cfg)
        trk, c = tr.car_by_stack(a.id)
        o = stk.get(a.id)
        if c is not None and not a.car:
            raise ValueError(done_needs_car(a.id, trk, c))
        if a.car == "back":
            if c is None:
                raise ValueError(t("cli.stack_back_not_car", id=a.id))
            pr = o.get("pr") or c.get("pr")
            if pr:
                raise ValueError(t("cli.stack_back_has_pr", id=a.id, pr=pr))
        stk.done(a.id, a.reason, outcome=a.car)
        print(t("cli.stack_left", id=a.id, reason=a.reason))
        link = tr.on_stack("done", a.id, reason=a.reason, car_status=a.car)
        if o["where"] == "slot":
            link += _freed_slot(state, cfg)
    elif act == "park":  # a PR that waits (blocked, e.g. by a train) and no agent works: the slot is freed
        tr = Tracks(state, cfg)
        trk, c = tr.car_by_stack(a.id)
        if c is not None:
            has = stk.get(a.id) if stk.get(a.id).get("pr") else c  # the record whose PR it is: its repo goes with it
            pr = has.get("pr")
            if not pr:
                raise ValueError(t("cli.stack_park_no_pr", id=a.id, car=f"{trk['id']}:{c['n']}"))
            stk.park(a.id, a.reason, leave=True)
            print(t("cli.stack_parked_free", id=a.id, used=len(stk.in_slots()), slots=stk.slots_n))
            link = tr.on_stack("park", a.id, reason=a.reason, pr=pr, pr_repo=has.get("pr_repo"))
        else:
            stk.park(a.id, a.reason)
            print(t("cli.stack_parked_queue", id=a.id, used=len(stk.in_slots()), slots=stk.slots_n))
        link += _freed_slot(state, cfg)
    elif act == "unlock":
        how = "met" if a.met else "owner"
        lock = stk.unlock(a.id, how, a.reason)
        print(t("cli.unlock_met" if how == "met" else "cli.unlock_owner", id=a.id, lock=lock["id"]))
        if how == "owner":  # the owner's act on the locker: it opens its reflection gate
            d = Decisions(state).add(
                lock["by"],
                t("cli.unlock_decision", lock=lock["id"], id=a.id, condition=lock["condition"], reason=a.reason),
                round_id=lock.get("round"),
            )
            print(t("cli.decision_recorded", id=d["id"], who=lock["by"]))
        if cfg["lock"]["returned"] and lock.get("tx"):
            led = Ledger(state)
            tx = led.lock_refund(led.get(lock["tx"]), "unlock {}: {}".format(lock["id"], a.reason))
            print(t("cli.lock_price_back", id=tx["id"], who=characters.name(tx["character"]), n=tx["amount"]))
    for line in stk.notes + link:
        print(line)
    print()
    print(stk.md(), end="")
    state.commit(
        "team: stack {} {}{}".format(
            act,
            getattr(a, "id", None) or getattr(a, "title", "")[:60],
            " → {}:{}".format(trk["id"], c["n"]) if act == "take" else "",
        )
    )
    return 0


def _dod(a):
    """`--heavy --scan --shots`: what the agent handed in for the DoD (gates.py)."""
    return {k: getattr(a, k, None) for k in ("heavy", "scan", "shots") if getattr(a, k, None) is not None}


def _post_reading(state, cfg, stk, oid, pr):
    from . import marks

    if not marks.wanted(cfg) or oid in stk.mq_index()["st"]:
        return None
    reading = marks.Reading(state, cfg, oid, pr=pr)
    for line in reading.lines():
        print(line)
    return reading


def _post_scan(state, cfg, stk, a, pr, reading):
    """The depot's own scan of the PR's head at `stack post` (headscan.py), on the PR as the reading read it: None
    when its rule does not count for the object (or it is in the merge queue already); the words of `--scan` are then
    the DoD's, else the scan's — with no PR too: they are kept as words, and the gate says there is nothing to scan.
    """
    from . import headscan

    if a.id in stk.mq_index()["st"]:
        return None
    side = (reading.side or {}) if reading else {}
    g = headscan.gate(
        state,
        cfg,
        a.id,
        pr,
        "stack post",
        repo=reading.repo if reading else None,
        head=reading.head if reading else None,
        now=side.get("now"),
    )
    if g is None:
        return None
    if getattr(a, "scan", None) is not None:
        print(t("headscan.words", words=a.scan))
    for line in g["lines"]:
        print(line)
    return g


def _yes_no(text, flag):
    """`--docs yes|no` and the like: a bool, or None when the flag was not given."""
    from .stack import parse_yes_no

    return None if text is None else parse_yes_no(text, flag)


def _forced_line(oid, forced, why):
    """A move forced past a gate says so, with what it missed (the stage's history keeps it)."""
    from . import gates

    if forced:
        print(t("cli.forced", id=oid, why=why, gates=gates.gates_text(forced)))


def _planning(a):
    """`--stage` on an add: a planning stage (bogie, sketch, project), by its key or its name in any language."""

    if getattr(a, "stage", None) is None:
        return None
    s = stage_labels.parse_stage(a.stage)
    if s not in stage_lifecycle.PLANNING:
        raise ValueError(t("cli.stage_on_add", stage=stage_labels.stage_name(s)))
    return s


def cmd_car(state, cfg, a):

    car = CarService(state, cfg, a.id)
    if a.action == "show":
        if a.json:
            print(json.dumps(car.to_json(), ensure_ascii=False, indent=1))
        else:
            print(car.show(), end="")
        return 0
    if a.action in ("ask", "answer", "needs-project"):
        by = a.by or "car " + a.action
        if a.action == "ask":
            q = car.ask(a.text, by=by)
            print(t("cli.question_open", car=car.label, n=q["n"], q=q["q"], id=a.id))
        elif a.action == "answer":
            q = car.answer(a.n, a.answer, by=by)
            print(t("cli.question_closed", car=car.label, n=q["n"], answer=q["answer"]))
        else:
            need = car.needs_project(a.why, off=a.off, by=by)
            print(
                t("cli.project_required", car=car.label, why=need["why"])
                if need
                else t("cli.project_required_off", car=car.label)
            )
        print()
        print(CarService(state, cfg, a.id).show(), end="")
        state.commit(f"team: car {a.action} {a.id}")
        return 0
    stage = stage_labels.parse_stage(a.stage)
    warn = [car.tracks.moved_note(a.id), car.tracks.closed_note(car.track, car.car) if car.car is not None else None]
    was, _rows = car.move(stage, why=a.why, by=a.by or "car stage", force=a.force)
    for line in warn:
        if line:
            print(line)
    print(
        "{}: {} → {}{}{}".format(
            car.label,
            stage_labels.stage_name(was),
            stage_labels.stage_name(stage),
            (f" ({a.why})") if a.why else "",
            " [--force]" if a.force else "",
        )
    )
    for line in car.tracks.pop_follow_lines():  # the cars a locomotive pulls followed it
        print(line)
    if stage == "check":  # the depot's own scan of the PR's head, on the way in (headscan.py)
        from . import headscan

        g = headscan.gate(state, cfg, a.id, None, "car stage")
        for line in g["lines"] if g else ():
            print(line)
    print()
    print(CarService(state, cfg, a.id).show(), end="")
    state.commit(f"team: car stage {a.id} {stage}")
    return 0


def cmd_priority(state, cfg, a):
    if a.n is None:
        _kind, ref, rec = pri.get_any(state, cfg, a.id)
        print(t("cli.priority_show", ref=ref, cell=pri.cell(rec), min=pri.MIN, max=pri.MAX, default=pri.DEFAULT))
        return 0
    for line in pri.set_any(state, cfg, a.id, a.n):
        print(line)
    state.commit(f"team: priority {a.id} {pri.parse(a.n)}")
    return 0


def cmd_repair(state, cfg, a):
    from . import claims

    by = a.by or "repair " + a.action
    if a.action == "add":
        obj, ref, claim, lines = claims.add(  # noqa: RUF059
            state,
            cfg,
            a.of,
            bug=a.bug,
            title=a.title,
            brief=a.brief,
            why=a.why,
            size=a.size,
            by=by,
            force=a.force,
        )
        for line in lines:
            print(line)
        for line in _freed_slot(state, cfg):
            print(line)
        state.commit("team: repair add {} ({})".format(obj["id"], ref or obj.get("bug")))
    else:
        _claim, lines = claims.link(state, cfg, a.repair, a.of, why=a.why, by=by, force=a.force)
        for line in lines:
            print(line)
        state.commit(f"team: repair link {a.repair} --of {a.of}")
    return 0


def cmd_claims(state, cfg, a):
    from . import claims

    data = claims.report(state, cfg, since=a.since, until=a.until)
    if a.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    else:
        print(claims.report_md(data), end="")
    return 0


def cmd_board(state, cfg, a):
    from .board import Board

    b = Board(state, cfg)
    if a.json:
        print(json.dumps(b.to_json(all_=a.all, view=a.view), ensure_ascii=False, indent=1))
    else:
        print(b.md(all_=a.all, view=a.view, limit=a.limit), end="")
    return 0


def cmd_exits(state, cfg, a):
    from . import exits

    if a.action == "log":
        row = exits.log(state, a.path, a.what, a.verdict, a.by)
        state.commit(f"exits: {row['path']} {row['verdict']}")
        print(t("exits.logged", path=row["path"], verdict=row["verdict"]))
        return 0
    if a.action == "check":
        bad = exits.check(state, cfg)
        if a.json:
            print(json.dumps({"v": exits.V, "map": exits.exit_map(cfg), "bad": bad}, ensure_ascii=False, indent=1))
        else:
            print(exits.check_md(exits.exit_map(cfg), bad), end="")
        return 1 if bad else 0
    rows = exits.show(state, since=a.since, path=a.path, limit=a.limit)
    if a.json:
        print(json.dumps({"v": exits.V, "rows": rows, "quiet": exits.quiet(state, cfg)}, ensure_ascii=False, indent=1))
    else:
        print(exits.md(rows), end="")
    return 0


def _agents_try(state, ags, fn, *args, **kw):
    """An agents command that writes: refused, it still prints and commits what its settle booked first (an agent
    that finished meanwhile).
    """
    try:
        return fn(*args, **kw)
    except ValueError:
        for line in ags.lines:
            print(line)
        state.commit("team: agents: %s" % "; ".join(ags.lines)[:200])  # noqa: UP031
        raise


def _agents_given(ags, ag, say, forced):
    """What `agents next|role` print after their first line: the bookings, a forced gate, the run's folder, and the
    message the orchestrator sends the run.
    """
    from .gates import gates_text

    for line in ags.lines:
        print(line)
    if forced:
        print(t("cli.forced", id=ag["id"], why=forced["why"], gates=gates_text(forced["gates"])))
    for line in _texts_given(ags):  # the brief and the rules met again: the same lines as a start's
        print(line)
    print(t("cli.agent_say", to=ag.get("agent_id") or t("cli.agent_say_no_run", id=ag["id"])))
    print(say)


def cmd_agents(state, cfg, a):
    from .agents import ROLE_LABELS, Agents, _pct, hands, parse_usage

    ags = Agents(state, cfg)
    act = a.action
    usage = parse_usage(a.usage) if getattr(a, "usage", None) is not None else None
    if act == "start":
        ag = _agents_try(state, ags, ags.start, a.ref, a.role, by=a.by, usage=usage, force=a.force, why=a.why)
        print(ag["id"])  # the first line: the id alone
        for line in ags.lines:
            print(line)
        if ag.get("forced"):
            from .gates import gates_text

            print(t("cli.forced", id=ag["id"], why=ag["why"], gates=gates_text(ag["gates"])))
        print(t("cli.agent_started", id=ag["id"], role=ags.view(ag)["role_ru"], car=ag["car"], by=ag["by"]))
        if ag.get("model"):  # what it is run with, and why that one (locomotive.run_model)
            src = t("agents.model_from." + ags.model_from, role=ag["role"])
            print(t("cli.agent_model_from", model=ag["model"], effort=ag.get("effort") or "—", car=ag["car"], src=src))
        if ag.get("queue"):
            print(
                t(
                    "cli.agent_lead_queue",
                    id=ag["id"],
                    cars=", ".join(e["car"] for e in ag["queue"]),
                    n=len(ag["queue"]),
                )
            )
        shown, why = ags.files_made
        if shown or why:
            print(t("cli.agent_files", path=shown) if shown else "⚠ " + why)
        for line in ags.worktree_made:  # a build's or a mergefix's worktree (agents.worktree)
            print(line)
        for line in _texts_given(ags):  # the brief and the rules the run reads from the database
            print(line)
        if ag["role"] == "check":  # what the fresh agent checks and how it files its marks (checks.py)
            from .checks import start_lines

            for line in start_lines(state, cfg, ag, ags.check_given):
                print(line)
        state.commit("team: agents start %s %s %s" % (ag["id"], ag["car"], ag["role"]))  # noqa: UP031
        return 0
    if act == "attach":
        ag = ags.attach(a.id, a.agent_id, transcript=a.transcript)
        v = ags.view(ag)
        print(
            t(
                "cli.agent_attached",
                id=ag["id"],
                agent=ag["agent_id"],
                path=ag["transcript"],
                state=v["state_text"],
                turns=v["turns"] if v["turns"] is not None else "—",
                spent=v["spent_text"],
            )
        )
        for line in ags.lines:
            print(line)
        state.commit("team: agents attach {} {}".format(ag["id"], ag["agent_id"]))
        return 0
    if act == "stop":
        ag = ags.stop(a.id, a.why, by=a.by)
        print(t("cli.agent_stopped", id=ag["id"], why=ag["stopped"]["why"]))
        for line in ags.lines:
            print(line)
        state.commit("team: agents stop {}".format(ag["id"]))
        return 0
    if act == "next":
        ag, was, say = _agents_try(state, ags, ags.next, a.id, usage=usage, by=a.by, force=a.force, why=a.why)
        h = hands(ag)
        print(
            t(
                "cli.agent_next",
                id=ag["id"],
                was=was,
                car=h["car"],
                role=ROLE_LABELS[h["role"]],
                left=len(ag.get("queue") or []),
            )
        )
        _agents_given(ags, ag, say, h if h.get("forced") else None)
        state.commit("team: agents next %s %s" % (ag["id"], h["car"]))  # noqa: UP031
        return 0
    if act == "role":
        ag, was, say = _agents_try(state, ags, ags.role, a.id, a.role, usage=usage, by=a.by, force=a.force, why=a.why)
        h = hands(ag)
        print(t("cli.agent_role", id=ag["id"], car=h["car"], role=ROLE_LABELS[h["role"]], was=ROLE_LABELS[was]))
        shown, why = ags.files_made
        if shown or why:
            ags.lines.append(t("cli.agent_files", path=shown) if shown else "⚠ " + why)
        ags.lines += ags.worktree_made
        _agents_given(ags, ag, say, h if h.get("forced") else None)
        state.commit("team: agents role %s %s %s" % (ag["id"], h["car"], h["role"]))  # noqa: UP031
        return 0
    if act == "pause":
        ag, works, say = _agents_try(state, ags, ags.pause, a.id, a.why, by=a.by)
        for line in ags.lines:
            print(line)
        print(t("cli.agent_paused", id=ag["id"], why=ag["paused"]["why"]))
        if works:
            print(t("cli.agent_say", to=ag.get("agent_id") or t("cli.agent_say_no_run", id=ag["id"])))
            print(say)
        else:
            print(t("cli.agent_paused_rests"))
        state.commit("team: agents pause %s" % ag["id"])  # noqa: UP031
        return 0
    if act == "resume":
        ag, _, say = _agents_try(state, ags, ags.resume, a.id, usage=usage, by=a.by, force=a.force, why=a.why)
        h = hands(ag)
        print(
            t(
                "cli.agent_resumed",
                id=ag["id"],
                car=h["car"],
                role=ROLE_LABELS[h["role"]],
                left=len(ag.get("queue") or []),
            )
        )
        r = ag["resumed"]
        _agents_given(ags, ag, say, r if r.get("forced") else None)
        state.commit("team: agents resume %s %s" % (ag["id"], h["car"]))  # noqa: UP031
        return 0
    if act == "hand":
        old, ag, text = _agents_try(
            state, ags, ags.hand, a.id, a.why, to=a.to, usage=usage, by=a.by, handed=a.handed, force=a.force
        )
        h = hands(ag)
        print(ag["id"])  # the first line: the new record's id alone, as agents start prints it
        for line in ags.lines:
            print(line)
        print(
            t(
                "cli.agent_handed",
                id=old["id"],
                to=ag["id"],
                car=ag["car"],
                done=len(ags.hand_done),
                hands="%s (%s)" % (h["car"], ROLE_LABELS[h["role"]]),  # noqa: UP031
                left=len(ag.get("queue") or []),
            )
        )
        if ag.get("forced"):
            from .gates import gates_text

            print(t("cli.forced", id=ag["id"], why=ag["why"], gates=gates_text(ag["gates"])))
        if ag.get("model") or ag.get("effort"):
            print(t("cli.agent_model", model=ag.get("model") or "—", effort=ag.get("effort") or "—", car=ag["car"]))
        shown, why = ags.files_made
        if shown or why:
            print(t("cli.agent_files", path=shown) if shown else "⚠ " + why)
        for line in _texts_given(ags):  # the brief and the rules the run reads from the database
            print(line)
        if ag.get("agent_id"):  # --to: the run that rests gets it by the orchestrator's message
            print(t("cli.agent_say", to=ag["agent_id"]))
        else:
            print(t("cli.agent_hand_fresh", id=ag["id"]))
        print(text)
        state.commit("team: agents hand %s %s" % (old["id"], ag["id"]))  # noqa: UP031
        return 0
    if act == "carry":
        ag, entry, left = _agents_try(
            state, ags, ags.carry, a.id, a.ref, role=a.role, at=a.at, by=a.by, force=a.force, why=a.why
        )
        for line in ags.lines:
            print(line)
        q = ag["queue"]
        print(
            t(
                "cli.agent_carried",
                id=ag["id"],
                ref=entry["car"],
                role=ROLE_LABELS[entry["role"]],
                n=q.index(entry) + 1,
                total=len(q),
            )
        )
        for other in left:
            print(t("cli.agent_moved", ref=entry["car"], other=other, id=ag["id"]))
        if entry.get("forced"):
            from .gates import gates_text

            print(t("cli.forced", id=ag["id"], why=entry["why"], gates=gates_text(entry["gates"])))
        state.commit("team: agents carry %s %s" % (ag["id"], entry["car"]))  # noqa: UP031
        return 0
    if act == "uncarry":
        ag = _agents_try(state, ags, ags.uncarry, a.id, a.ref, a.why, by=a.by)
        for line in ags.lines:
            print(line)
        print(t("cli.agent_uncarried", id=ag["id"], ref=a.ref, why=a.why.strip(), left=len(ag.get("queue") or [])))
        state.commit("team: agents uncarry %s %s" % (ag["id"], a.ref))  # noqa: UP031
        return 0
    if act == "set":  # a reading typed wrong, corrected; the history keeps the one before
        ag, was = ags.set_usage(a.id, usage, a.why, by=a.by)
        for line in ags.lines:
            print(line)
        print(t("cli.agent_set_usage", id=ag["id"], usage=_pct(usage), was=_pct(was) if was is not None else "—"))
        state.commit("team: agents set %s usage" % ag["id"])  # noqa: UP031
        return 0
    if act == "settle":  # under the state's lock (main): the runs that are over, booked on their cars
        ags.settle(by="agents settle")
        for line in ags.lines:
            print(line)
        if not ags.lines:
            print(t("cli.agents_settled_none"))
        state.commit("team: agents settle: %s" % ("; ".join(ags.lines)[:200] or "booked_upto"))
        return 0
    # reading writes nothing, without the state's lock: a run that is over shows «not settled», with its spend not
    # booked yet counted from its log in memory (Agents.unsettled); `agents settle` or a writing action books it
    if act == "show":
        if a.json:
            print(json.dumps(ags.view(ags.get(a.id)), ensure_ascii=False, indent=1))
        else:
            print(ags.show_md(a.id), end="")
    elif a.json:
        print(json.dumps(ags.to_json(include_all=a.all), ensure_ascii=False, indent=1))
    else:
        print(ags.md(include_all=a.all), end="")
    return 0


def cmd_ballots(state, cfg, a):
    """The owner's ballot queue (ballots.json): every finished round, in order."""
    from .stack import Ballots

    bq = Ballots(state)
    act = a.action
    if not act:
        if a.json:
            print(json.dumps(bq.entries(open_only=not a.all), ensure_ascii=False, indent=1))
        else:
            print(bq.md(open_only=not a.all), end="")
        return 0
    if act == "add":
        from .round import add_to_ballots

        rec = state.load(os.path.join(state.rounds_dir(), a.round, "round.json"))
        if not rec or rec.get("status") != "done":
            raise ValueError(t("cli.no_finished_round", round=a.round))
        add_to_ballots(state, rec)
    elif act == "point":
        bq.point(a.round, a.point)
    elif act == "at":
        bq.at(a.round, a.point)
    elif act == "move":
        bq.move(a.round, a.at)
    elif act == "done":
        bq.close(a.round, "answered", a.reason)
    elif act == "drop":
        bq.close(a.round, "dropped", a.reason)
    print(Ballots(state).md(open_only=False), end="")
    state.commit(f"team: ballots {act} {a.round}")
    return 0


def cmd_gender(state, cfg, a):
    cid = characters.resolve(a.character)
    p = Persona(state, cid)
    old = p.meta().get("gender") or f"unset (default {p.gender()})"
    p.set_gender(a.gender)
    print(t("cli.gender_set", who=characters.name(cid), old=old, new=a.gender))
    state.commit(f"team: gender {cid} = {a.gender}")
    return 0


def cmd_decide(state, cfg, a):
    who = "all" if a.character == "all" else characters.resolve(a.character)
    if not (a.text or "").strip():
        raise ValueError(t("cli.decide_words"))
    from .stack import Ballots

    bq = Ballots(state)
    point = a.point
    if a.round and a.point and bq.has(a.round):  # the ballot's own spelling of the point (q3 → Q3)
        point = next((p for p in bq.get(a.round)["points_left"] if p.lower() == a.point.lower()), a.point)
    d = Decisions(state).add(who, a.text, round_id=a.round, point=point)
    print(t("cli.decision_recorded", id=d["id"], who=who))
    if a.round and a.point and bq.has(a.round):
        if bq.point(a.round, point, quiet=True):
            e = bq.get(a.round)
            print(t("cli.ballot_answered", round=a.round, point=point, n=len(e["points_left"]), status=e["status"]))
        else:
            left = bq.get(a.round)["points_left"]
            print(t("cli.ballot_no_point", round=a.round, point=a.point, left=", ".join(left) or t("cli.none_word")))
    state.commit("team: decision {} for {}".format(d["id"], who))
    return 0


def cmd_decisions(state, cfg, a):
    from . import decisions

    if a.json:
        print(json.dumps(decisions.to_json(state, grep=a.grep, limit=a.limit), ensure_ascii=False, indent=1))
    else:
        print(decisions.md(state, grep=a.grep, limit=a.limit), end="")
    return 0


def cmd_reflect(state, cfg, a):
    from .reflect import reflect

    only = characters.resolve(a.only) if a.only else None
    try:
        _status, _ = reflect(state, cfg, only=only, dry_run=a.dry_run)
    except FatalError as e:
        state.commit(f"team: reflect stopped: {str(e)[:100]}")
        print(t("cli.fatal", error=e), file=sys.stderr)
        return 2
    if not a.dry_run:
        state.commit("team: reflect")
    return 0


def cmd_backup(state, cfg, a):
    from . import backup

    return backup.command(state, cfg, a)


def cmd_config(state, cfg, a):
    print(json.dumps(cfg, ensure_ascii=False, indent=1, sort_keys=True))
    return 0


def cmd_ledger(state, cfg, a):
    led = Ledger(state)
    entries = led.entries()
    if a.json:
        out = {
            "balances": led.balances(entries),
            "open_stakes": led.open_stakes(entries=entries),
            "pending": Pending(state).open_items(),
        }
        if a.all:
            out["transactions"] = entries
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    if a.all:
        for e in entries:
            print(
                "%s %s %-12s %-10s %+4d → %3d  %s %s %s"  # noqa: UP031
                % (
                    e["id"],
                    e["ts"][:16],
                    e["type"],
                    characters.name(e["character"]),
                    e["amount"],
                    e["balance_after"],
                    e.get("round") or "",
                    e.get("point") or "",
                    e.get("reason") or "",
                )
            )
        print()
    bal = led.balances(entries)
    print(f"{'':<17} {t('cli.ledger_balance'):>7}  {t('cli.ledger_stakes')}")
    for cid in characters.IDS:
        st = led.open_stakes(cid=cid, entries=entries)
        print(
            "%-17s %7d  %s"  # noqa: UP031
            % (
                characters.name(cid),
                bal[cid],
                ", ".join("%s %s: %d" % (e["round"], e["point"], -e["amount"]) for e in st) or "—",  # noqa: UP031
            )
        )
    print(f"{t('cli.ledger_total'):<17} {sum(bal.values()):>7}")
    pend = Pending(state).open_items()
    if pend:
        print("\n" + t("cli.ledger_pending"))
        for p in pend:
            print(
                t(
                    "cli.ledger_pending_line",
                    id=p["id"],
                    who=characters.name(p["character"]),
                    amount="null" if p["amount"] is None else p["amount"],
                    condition=p["condition"],
                )
            )
    return 0


def cmd_show(state, cfg, a):
    cid = characters.resolve(a.character)
    p = Persona(state, cid)
    led = Ledger(state)
    print(t("cli.show_head", who=characters.name(cid), id=cid, balance=led.balance(cid), gram=p.gender()))
    print(t("cli.show_portrait", v=f"{p.version():04d}", n=p.verify()) + "\n")
    print(p.portrait().strip() or t("cli.no_portrait"))
    st = led.open_stakes(cid=cid)
    if st:
        print("\n## " + t("cli.show_stakes"))
        for e in st:
            print("- %s %s %s: %d (%s)" % (e["id"], e["round"], e["point"], -e["amount"], e.get("reason") or ""))  # noqa: UP031
    if a.spec:
        print("\n## " + t("cli.show_spec") + "\n" + p.spec())
    return 0


def cmd_init(state, cfg, a):
    """A new, empty depot: its git, config.json, the team's specs and balances (the config's `characters`)."""
    from . import seed as seed_mod

    ids = seed_mod.init_empty(state, a.balance)
    print(
        t("init.done", root=state.root, n=len(ids), balance=a.balance)
        if ids
        else t("init.done_no_team", root=state.root)
    )
    state.commit("team: init")
    return 0


def cmd_seed(state, cfg, a):
    from . import seed as seed_mod

    did = False
    if a.specs:
        seed_mod.init_state(state, a.specs)
        print(t("cli.seed_specs", root=state.root))
        did = True
    if a.ledger:
        got = seed_mod.seed_ledger(state, seed_mod.load_seed(a.ledger))
        print(t("cli.seed_ledger", got=", ".join(f"{characters.name(c)} {got[c]}" for c in characters.IDS)))
        did = True
    if did:
        state.commit("team: seed ({})".format(", ".join(x for x, y in (("specs", a.specs), ("ledger", a.ledger)) if y)))
    if a.portraits:
        cfg = config.load(state.root, a.set)
        only = characters.resolve(a.only) if a.only else None
        try:
            seed_mod.seed_portraits(
                state,
                cfg,
                os.path.expanduser(a.ballot_dir or "") or None,
                os.path.expanduser(a.review_dir or "") or None,
                only=only,
                dry_run=a.dry_run,
            )
        except FatalError as e:
            state.commit(f"team: seed portraits stopped: {str(e)[:100]}")
            print(t("cli.fatal", error=e), file=sys.stderr)
            return 2
        if not a.dry_run:
            state.commit("team: seed portraits")
    return 0


def cmd_tstack(state, cfg, a):
    """The team stack: every interaction with the team, 2 slots + 4 waiting, beside the agents' stack."""
    from .tstack import TeamStack

    ts = TeamStack(state, cfg)
    act = a.action
    if not act:
        if a.json:
            print(json.dumps(ts.to_json(), ensure_ascii=False, indent=1))
        else:
            print(ts.md(), end="")
        return 0
    if act == "add":
        o = ts.add(
            a.kind,
            title=a.title,
            input_path=a.input,
            who=a.who,
            depends=a.depends or (),
            at=a.at,
            status=a.status,
            size=a.size,
            est_mtok=_est(cfg, a),
            priority=a.priority,
        )
        print(i18n.t("cli.tstack_added", id=o["id"], n=len(ts.queue()), max=ts.queue_max, priority=pri.cell(o)))
    elif act == "start":
        o = ts.start(a.id)
        print(i18n.t("cli.tstack_to_line", id=o["id"], used=len(ts.in_slots()), slots=ts.slots_n))
        cmd = ts.command(o)
        if cmd:
            print(i18n.t("cli.tstack_run", cmd=cmd))
    elif act == "set":
        spent = _spent(a, cfg)
        if a.cost is not None:  # deprecated: the spend is MTok now; converted once
            from . import effort

            if spent is not None:
                raise ValueError(i18n.t("cli.tstack_cost_both"))
            spent = round(effort.from_usd(a.cost, cfg), 4)
            print(
                i18n.t(
                    "cli.tstack_cost_read",
                    spent=f"{spent:g}",
                    share=effort.fmt(spent, cfg),
                    cost=f"{a.cost:g}",
                    rate=f"{effort.usd_per_mtok(cfg):g}",
                ),
                file=sys.stderr,
            )
        ts.set(
            a.id,
            status=a.status,
            title=a.title,
            input=a.input,
            who=a.who,
            kind=a.kind,
            round=a.round,
            cost_usd=a.cost,
            size=a.size,
            est_mtok=_est(cfg, a),
            spent_mtok=spent,
            clear_est=_clears(a),
            priority=a.priority,
        )
        print(i18n.t("cli.updated", id=a.id))
    elif act == "move":
        ts.move(a.id, a.at)
        print(i18n.t("cli.tstack_moved", id=a.id, at=[o["id"] for o in ts.queue()].index(a.id) + 1))
    elif act == "done":
        ts.done(a.id, a.reason)
        print(i18n.t("cli.tstack_left", id=a.id, reason=a.reason))
    elif act == "take":
        from .tracks import Tracks

        tr = Tracks(state, cfg)
        tr._tstack = ts
        t, c, lines = tr.take_object(a.id, a.to, n=a.n, size=a.size, title=a.title)
        for line in lines:
            print(line)
        print()
        print(tr.car_md(t["id"]), end="")
    print()
    print(ts.md(), end="")
    state.commit(
        "team: tstack {} {}{}".format(
            act,
            getattr(a, "id", None) or (a.title or a.kind or "")[:60],
            " → {}:{}".format(t["id"], c["n"]) if act == "take" else "",
        )
    )
    return 0


def cmd_tracks(state, cfg, a):
    """The tracks (tracks.json): the themes and their cars."""
    from .tracks import Tracks

    tr = Tracks(state, cfg)
    act = a.action
    if not act:
        if a.json:
            print(json.dumps(tr.to_json(), ensure_ascii=False, indent=1))
        else:
            print(tr.md(include_done=a.all), end="")
        return 0
    if act == "import":
        made = tr.import_json(a.file, dry_run=a.dry_run)
        print(
            i18n.t(
                "cli.tracks_import_dry" if a.dry_run else "cli.tracks_imported",
                tracks=len(made),
                cars=sum(len(x["cars"]) for x in made),
                file=a.file,
            )
        )
        print()
        print(tr.md(include_done=True), end="")
        for t in made:
            print()
            print(tr.car_md(t["id"]), end="")
        if not a.dry_run:
            state.commit("team: tracks import (%d tracks)" % len(made))  # noqa: UP031
        return 0
    if act == "car":
        return _cmd_car(state, cfg, tr, a)
    if act == "add":
        t = tr.add(a.title, at=a.at, est_mtok=_est(cfg, a, allow_range=True), note=a.note)
        print(i18n.t("cli.track_added", id=t["id"], at=tr.data["tracks"].index(t) + 1))
        tid = t["id"]
    elif act == "set":
        tr.set(
            a.id, title=a.title, est_mtok=_est(cfg, a, allow_range=True), clear_est=_clears(a), at=a.at, add_note=a.note
        )
        print(i18n.t("cli.updated", id=a.id))
        tid = a.id
    elif act == "close":
        _, lines = tr.close(a.id, why=a.why, archive=a.archive)
        for line in lines:
            print(line)
        tid = a.id
    elif act == "reopen":
        tr.reopen(a.id, why=a.why)
        print(i18n.t("cli.track_reopened", track=a.id))
        tid = a.id
    print()
    print(tr.md(include_done=True), end="")
    state.commit(f"team: tracks {act} {tid}")
    return 0


def _cmd_check(state, cfg, a):
    """`tracks car check REF [--from-pr] | REF N MARK --why … [--line …] | REF --agent ag-NNNN --file FILE`: a car's
    marks by the principles (marks.py), the checker's (checks.py).
    """
    from . import checks, marks

    if sum(map(bool, (a.from_pr, a.rest, a.agent or a.file))) > 1:
        raise ValueError(t("cli.check_either"))
    car, rec = marks.holder(state, cfg, a.ref)
    ref = car.car_ref or a.ref
    side, g = None, None
    if a.agent or a.file:
        if not (a.agent and a.file) or a.line or a.pr or a.why:
            raise ValueError(t("cli.check_agent_file"))
        try:
            with open(os.path.expanduser(a.file), encoding="utf-8") as f:
                body = f.read()
        except OSError as e:
            raise ValueError(t("cli.check_file_unread", path=a.file, error=e.strerror or e)) from e
        done = checks.file(state, cfg, a.ref, a.agent, body)
        for line in done["lines"]:
            print(line)
        wrote, ref = True, done["ref"]
        what = f"check {a.agent}"
    elif a.from_pr:
        pr = a.pr or next((r.get("pr") for r in car.recs() if r.get("pr")), None)
        if not pr and car.car is not None and car.car.get("in"):  # a pulled car's PR is its locomotive's
            pr = (car.tracks.lead_of(car.car)[1] or {}).get("pr")
        if not pr:
            raise ValueError(t("cli.check_no_pr", ref=ref))
        reading = marks.Reading(state, cfg, ref, pr=pr)
        if not reading.plist:
            raise ValueError(t("cli.checks_empty"))
        for line in reading.lines():
            print(line)
        if reading.error:
            raise ValueError(reading.error)
        from . import headscan

        g = headscan.gate(
            state,
            cfg,
            ref,
            pr,
            "tracks car check",
            repo=reading.repo,
            head=reading.head,
            now=(reading.side or {}).get("now"),
        )
        wrote = reading.save("tracks car check") or bool(g and g["wrote"])
        side = reading.side
        what = f"PR #{pr}"
    elif a.rest:
        pl = marks.plist(state, cfg)
        n, word = a.rest[0], " ".join(a.rest[1:])
        labels = [p["label"] for p in pl]
        m = re.match(r"^(\d+)({}?)$".format(i18n.rx("in.cli.principle_letter")), n, re.IGNORECASE)
        label = marks.norm_label(m.group(1), m.group(2)) if m else None
        if label not in labels:
            raise ValueError(t("cli.no_principle", n=n, labels=", ".join(labels) or t("cli.none_word")))
        mark = marks.mark_of(word)
        if mark is None:
            raise ValueError(t("cli.bad_mark", word=word))
        if not (a.why or "").strip():  # the owner's word: it beats the PR's line and the checker's, so it says why
            raise ValueError(t("cli.hand_needs_why", cmd=i18n.command(f"tracks car check {ref} {n} {word} --why «…»")))
        new = marks.by_hand(rec.get("marks"), label, mark, a.line, why=a.why)
        marks.save(state, cfg, a.ref, new, by="tracks car check", hand=label, mark=mark, line=a.line, why=a.why)
        wrote = True
        what = f"{label} {marks.MARK_LABELS[mark]}"
        print(
            t("cli.mark_by_hand_line", ref=ref, label=label, mark=marks.MARK_LABELS[mark], line=a.line)
            if a.line
            else t("cli.mark_by_hand", ref=ref, label=label, mark=marks.MARK_LABELS[mark])
        )
    else:
        if a.line or a.pr or a.why:
            raise ValueError(t("cli.line_pr_only"))
        wrote = False
    car, rec = marks.holder(state, cfg, a.ref)
    if side is None or side.get("stage") != car.stage():  # the reading's (it read the PR's changes), else the views'
        side = checks.side(cfg, car.recs(), car.stage(), rec)
    print()
    print(marks.md(ref, marks.of(rec, marks.plist(state, cfg), side)), end="")
    from . import headscan

    sd = g["side"] if a.from_pr and g and g["side"].get("stage") == car.stage() else car.scan()
    sc = headscan.view(sd, ref, cfg) if sd is not None else None
    if sc is not None:  # the depot's scan of the PR's head, beside the checker's marks
        print(sc["line"])
    if wrote:
        state.commit(f"team: tracks car check {ref} ({what})")
    return 0


def _cmd_car(state, cfg, tr, a):
    act = a.car_action
    if act == "check":
        return _cmd_check(state, cfg, a)
    if act == "add":
        t, c = tr.car_add(
            a.track,
            a.title,
            n=a.n,
            after=a.after or (),
            size=a.size,
            est_mtok=_est(cfg, a),
            brief=a.brief,
            branch=a.branch,
            pr=_pr_n(a.pr),
            pr_repo=_pr_repo(a.pr),
            status=a.status or "waiting",
            spent_mtok=a.spent_mtok,
            at=a.at,
            stage=_planning(a),
            priority=a.priority,
            area=a.area,
            note="%s: %s" % (today(), a.note.strip()) if (a.note or "").strip() else None,  # noqa: UP031
        )
        print(i18n.t("cli.car_added", ref=f"{t['id']}:{c['n']}", priority=pri.cell(c)))
        for line in tr.stage_lines:
            print(line)
    elif act == "set":
        before = [tr.moved_note(a.ref), tr.closed_note(*tr.car(a.ref))]  # the car as it was, before the write
        t, c = tr.car_set(
            a.ref,
            title=a.title,
            after=a.after,
            no_after=a.no_after,
            size=a.size,
            est_mtok=_est(cfg, a),
            clear_est=_clears(a),
            spent_mtok=_spent(a, cfg),
            brief=a.brief,
            branch=a.branch,
            pr=None if a.pr == "none" else _pr_n(a.pr),
            pr_repo=None if a.pr == "none" else _pr_repo(a.pr),
            status=a.status,
            st=a.st,
            note=a.note,
            note_replace=a.note_replace,
            clear_pr=a.pr == "none",
            docs=_yes_no(a.docs, "--docs"),
            priority=a.priority,
            by_hand=True,
            area=a.area,
            model=a.model,
            effort=a.effort,
            why=a.why,
            force=a.force,
        )
        for line in before:
            if line:
                print(line)
        print(i18n.t("cli.updated", id=f"{t['id']}:{c['n']}"))
        for line in tr.stage_lines:
            print(line)
    elif act == "move" and (a.to or a.n is not None):
        src = tr.car(a.ref)[0]
        t, c, lines = tr.car_relocate(a.ref, to=a.to, n=a.n, at=a.at, why=a.why)
        for line in lines:
            print(line)
        for x in [t] + ([src] if src is not t else []):  # the new track's table, then the old one's with its pointer
            print()
            print(tr.car_md(x["id"]), end="")
        state.commit("team: tracks car move {} → {}:{}".format(a.ref, t["id"], c["n"]))
        return 0
    elif act == "move":
        if a.at is None:
            raise ValueError(i18n.t("cli.car_move_how"))
        if a.why:
            raise ValueError(i18n.t("cli.car_move_why"))
        t, c = tr.car_move(a.ref, a.at)
        print(i18n.t("cli.car_moved", ref=f"{t['id']}:{c['n']}", at=t["cars"].index(c) + 1))
    elif act == "stack":
        t, c = tr.car(a.ref)
        _obj, msgs = tr.car_stack(a.ref, start=a.start, force=a.force, why=a.why)
        for m in tr.stack.notes + msgs:
            print(m)
    elif act in ("carry", "uncarry"):  # the locomotive (locomotive.py)
        if act == "carry":
            lines = tr.coupling.carry(a.ref, a.cars, at=a.at, by=a.by, force=a.force, why=a.why, dry_run=a.dry_run)
        else:
            lines = tr.coupling.uncarry(a.ref, a.car, a.why, by=a.by)
        for line in lines:
            print(line)
        if act == "carry" and a.dry_run:
            return 0
        t, c = tr.car(a.ref)
        print()
        for line in tr.coupling.lines(t, c) or [i18n.t("loco.show_none", ref="%s:%s" % (t["id"], c["n"]))]:  # noqa: UP031
            print(line)
        print()
        print(tr.car_md(t["id"]), end="")
        state.commit(
            "team: tracks car %s %s:%s %s" % (act, t["id"], c["n"], " ".join(a.cars) if act == "carry" else a.car)  # noqa: UP031
        )
        return 0
    print()
    print(tr.car_md(t["id"]), end="")
    state.commit("team: tracks car {} {}:{}".format(act, t["id"], c["n"]))
    return 0


def cmd_track(state, cfg, a):
    """One track: its cars."""
    from .tracks import Tracks

    tr = Tracks(state, cfg)
    if a.json:
        print(json.dumps(tr.track_json(tr.get(a.id)), ensure_ascii=False, indent=1))
    else:
        print(tr.car_md(a.id), end="")
    return 0


def cmd_trains(state, cfg, a):
    """The trains (trains.json): named runs of cars in three states, who goes when, the slot policy."""
    from .trains import Trains

    tr = Trains(state, cfg)
    act = a.action
    if not act:
        if a.json:
            print(json.dumps(tr.to_json(), ensure_ascii=False, indent=1))
        else:
            print(tr.md(include_done=a.all), end="")
        return 0
    if act == "next":
        if a.next_json or a.json:
            print(json.dumps(tr.to_json()["next"], ensure_ascii=False, indent=1))
        else:
            print("\n".join(tr.next_lines()))
            for tn, why in tr.next()["waiting"]:
                print(t("cli.train_waits", name=tn["name"], title=tn["title"], why="; ".join(why) or "—"))
        return 0
    lines = []
    if act == "add":
        tn = tr.add(
            a.name,
            a.title,
            cars=a.car or (),
            at=a.at,
            after=a.after or (),
            not_before=a.not_before,
            owner=a.owner_word,
            note=a.when,
            slots=a.slots,
            est_mtok=_est(cfg, a, allow_range=True),
            priority=a.priority,
        )
        print(t("cli.train_added", name=tn["name"], n=tr.data["trains"].index(tn) + 1, prio=pri.cell(tn)))
        name = tn["name"]
    elif act == "set":
        owner = None if a.owner_word is None else a.owner_word == "yes"
        tn = tr.set(
            a.name,
            new_name=a.new_name,
            title=a.title,
            after=a.after,
            no_after=a.no_after,
            not_before=a.not_before,
            owner=owner,
            note=a.when,
            slots=a.slots,
            est_mtok=_est(cfg, a, allow_range=True),
            clear_est=_clears(a),
            at=a.at,
            add_note=a.note,
            priority=a.priority,
        )
        print(t("cli.updated", id=tn["name"]))
        name = tn["name"]
    elif act == "state":
        lines = tr.set_state(a.name, a.to, why=a.why, force=a.force, word=a.word)
        name = a.name
    elif act == "done":
        lines = tr.done(a.name, why=a.why, force=a.force)
        name = a.name
    elif act == "drop":
        lines = tr.drop(a.name, a.why)
        name = a.name
    elif act == "car":
        if a.car_action == "add":
            tr.car_add(a.name, a.ref, at=a.at)
        elif a.car_action == "move":
            tr.car_move(a.name, a.ref, a.at)
        else:
            tr.car_drop(a.name, a.ref, why=a.why)
        print(f"{a.name}: {a.car_action} {a.ref}")
        name = a.name
        act = f"car {a.car_action} {a.ref}"
    for line in lines:
        print(line)
    print()
    print(tr.car_md(name), end="")
    state.commit(f"team: trains {act} {name}")
    return 0


def cmd_train(state, cfg, a):
    """One train: its cars in order."""
    from .trains import Trains

    tr = Trains(state, cfg)
    if a.json:
        print(json.dumps(tr.train_json(tr.get(a.name)), ensure_ascii=False, indent=1))
    else:
        print(tr.car_md(a.name), end="")
    return 0


def cmd_migrate(state, cfg, a):
    """The depot's data, brought to today's form once (migrate.py)."""
    from . import migrate

    pending = migrate.pending_schema(state)  # the spend's «planned»: only the schema steps are not on the disk yet
    with state.lock(database=False) if not a.dry_run else contextlib.nullcontext():  # it may make the database
        lines, n = migrate.run(state, cfg, dry_run=a.dry_run)
        if a.dry_run and not n:  # no schema step: the dry run's head for the spend below
            lines = [t("migrate.dry_run"), *lines]
        if n and not a.dry_run:
            state.commit("team: migrate the depot to schema %d" % migrate.SCHEMA)  # noqa: UP031
    if a.dry_run and migrate.files_to_move(state):  # the spend reads the files' data only once they are in the database
        print("\n".join(lines))
        return 0
    with state.lock() if not a.dry_run else contextlib.nullcontext():
        spend, wrote = migrate.step_spend(state, cfg, dry_run=a.dry_run, planned=a.dry_run and pending)
        if wrote:
            state.commit("team: migrate: the spend read on from the runs' transcripts")
    print("\n".join(lines + (["", *spend] if spend else [])))
    return 0


def cmd_web(state, cfg, a):
    """Ctrl+C stops it."""
    from . import webui

    try:
        srv = webui.Server(state, sets=a.set, port=a.port, verbose=a.verbose)
    except OSError as e:
        print(t("cli.web_port", name=webui.NAME, port=a.port, err=e), file=sys.stderr)
        return 1
    print(t("cli.web_url", name=webui.NAME, url=srv.url), flush=True)
    if srv.urls:
        print(t("cli.web_hosts", name=webui.NAME, urls=", ".join(srv.urls)), flush=True)
    if srv.dropped:
        bad = ", ".join(json.dumps(v, ensure_ascii=False) for v in srv.dropped)
        print(t("cli.web_bad_host", bad=bad), file=sys.stderr, flush=True)
    if srv.resumed:
        print(t("cli.web_resumed", name=webui.NAME, code=srv.code_line()), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        if not srv.restarting:
            srv.server_close()
    if srv.restarting:
        print(t("cli.web_restart", name=webui.NAME), flush=True)
        webui.reexec(srv)
    return 0


def cmd_principles(state, cfg, a):
    from .principles import SECTION_TITLE, Principles, QueueError, render_text

    p = Principles(state, cfg)
    act = a.action
    if not act:
        if a.json:
            print(json.dumps(p.to_json(open_only=not a.all), ensure_ascii=False, indent=1))
        else:
            print(p.md(open_only=not a.all, limit=a.limit), end="")
        return 0
    if act == "show":
        print(p.show(a.id), end="")
        return 0
    if act == "checks":
        if a.json:
            print(json.dumps({"v": 2, "checks": p.checks()}, ensure_ascii=False, indent=1))
        else:
            print(p.checks_md(), end="")
        return 0
    if act == "import":
        head, items = p.import_file(a.file, dry_run=a.dry_run)
        n = len(items)
        if a.dry_run:
            lines = len(render_text(head, items, banner=False).splitlines())
            print(t("cli.import_dry", n=n, file=a.file, lines=lines))
            for key, title in SECTION_TITLE.items():
                rows = [it for it in items if it["section"] == key]
                if rows:
                    print(
                        "- {}: {}".format(
                            title,
                            ", ".join(
                                "%d%s%s" % (it["n"], it["suffix"], " ③" if it["check"] else "")  # noqa: UP031
                                for it in rows
                            ),
                        )
                    )
            print(
                t(
                    "cli.principles_counts",
                    words=sum(len(it["words"]) for it in items),
                    subs=sum(len(it["subs"]) for it in items),
                    check=", ".join(f"pc-{it['n']:04d}{it['suffix']}" for it in items if it["check"])
                    or t("cli.none_word"),
                )
            )
            return 0
        path, changed = p.write()
        if changed is None:
            print(f"{path}: {_rendered(state, changed)}")
        print(t("cli.principles_imported", n=n, file=a.file))
        if changed is not None:
            print(t("cli.principles_read_only", path=path))
        print()
        print(p.md(), end="")
        state.commit("team: principles import (%d principles)" % n)  # noqa: UP031
        return 0
    if act == "render":
        if a.out == "-":
            print(p.render(), end="")
            return 0
        to_target = not a.out or os.path.abspath(os.path.expanduser(a.out)) == p.target()
        drift = p.drift() if to_target and not p.live_target() else None  # a copy writes no live file: no drift
        if drift and not a.overwrite:
            raise QueueError(t("cli.principles_drift_render", path=p.target(), drift=drift))
        path, changed = p.write(a.out)
        print("{}: {}".format(path, _rendered(state, changed, t("cli.rendered_from_depot"), t("cli.rendered_same"))))
        return 0
    if act == "head" and a.text is None:
        print("\n".join(p.head()).rstrip("\n") + "\n", end="")
        return 0
    drift = None if p.live_target() else p.drift()
    if drift and not a.overwrite:
        raise QueueError(t("cli.principles_drift_set", path=p.target(), drift=drift))
    if act == "head":
        p.set_head(a.text)
        print(t("cli.principles_head_replaced"))
        if p.target():
            path, changed = p.write()
            print(f"{path}: {_rendered(state, changed)}")
        print()
        print("\n".join(p.head()).rstrip("\n") + "\n", end="")
        state.commit("team: principles head")
        return 0
    check = {"yes": True, "no": False}.get(getattr(a, "check", None))
    if act == "add":
        e = p.add(
            a.section,
            title=a.title,
            text=a.text,
            words=a.words or (),
            subs=a.sub or (),
            date=a.date,
            links=a.link or (),
            check=bool(check),
            order=a.order,
        )
        print(t("cli.principle_added", id=e["id"], n=e["n"]))
    elif act == "set":
        e = p.set(
            a.id,
            words=a.words or (),
            subs=a.sub or (),
            sub_set=a.sub_set,
            sub_drop=a.sub_drop,
            section=a.section,
            title=a.title,
            text=a.text,
            date=a.date,
            order=a.order,
            gap=a.gap,
            check=check,
            links=a.link,
            notes=a.note,
        )
        print(t("cli.updated", id=e["id"]))
    elif act == "replace":
        e = p.replace(a.id, a.by, reason=a.reason)
        print(t("cli.principle_replaced", id=e["id"], by=a.by))
    else:  # drop
        e = p.drop(a.id, a.reason)
        print(t("cli.principle_dropped", id=e["id"]))
    if p.target():
        path, changed = p.write()
        print(f"{path}: {_rendered(state, changed)}")
    print()
    print(p.show(e["id"]), end="")
    state.commit("team: principles {} {}".format(act, e["id"]))
    return 0


def _rendered(state, changed, yes=None, no=None):
    if changed is None:
        return t("cli.rendered_not", root=state.root)
    return (yes or t("cli.rendered_again")) if changed else (no or t("cli.rendered_unchanged"))


def cmd_merge(state, cfg, a):
    from . import merge

    act = a.action
    if not act:
        if a.json:
            print(json.dumps(merge.to_json(state, all_=a.all), ensure_ascii=False, indent=1))
        else:
            print(merge.md(state, cfg, all_=a.all), end="")
        return 0
    if act == "run":
        if a.ensure:
            if a.dry_run or a.once:
                raise ValueError(t("cli.merge_ensure_alone"))
            rc, lines = merge.ensure(state, cfg, sets=a.set)
            for line in lines:
                print(line)
            return rc
        r = merge.Rider(state, cfg)
        if a.dry_run:
            for line in r.plan():
                print(line)
            return 0
        return r.run(once=a.once)
    if act == "prune-worktrees":
        for line in merge.prune_worktrees(state, cfg, dry_run=a.dry_run):
            print(line)
        return 0
    if act == "report":
        if a.json:
            print(json.dumps(merge.report_json(state, last=a.last), ensure_ascii=False, indent=1))
        else:
            print(merge.report(state, cfg, last=a.last), end="")
        return 0
    if act == "resolve":
        res = merge.Resolutions(state)
        if a.res_action in (None, "list"):
            items = res.items()
            for it in items:
                print(
                    t(
                        "cli.resolution_line",
                        added=it["added"][:16],
                        file=it["file"],
                        ours=it["ours"][:12],
                        theirs=it["theirs"][:12],
                        bytes=it["bytes"],
                        sha=it["key"][:25] + "…",
                        note=f"  ({it['note']})" if it.get("note") else "",
                    )
                )
            if not items:
                print(t("cli.resolutions_none"))
            return 0
        if a.res_action == "add":
            it, replaced = res.add(a.file, a.ours, a.theirs, a.src, note=a.note, replace=a.replace)
            print(
                t(
                    "cli.resolution_replaced" if replaced else "cli.resolution_added",
                    file=it["file"],
                    ours=it["ours"][:12],
                    theirs=it["theirs"][:12],
                    bytes=it["bytes"],
                    sha=it["sha256"][:12],
                )
            )
            state.commit("team: merge resolve add {} ({})".format(it["file"], it["key"][:25]))
            return 0
        it = res.drop(a.key)
        print(t("cli.resolution_dropped", file=it["file"], name=it["key"][:25], reason=a.reason))
        state.commit("team: merge resolve drop {} ({})".format(it["file"], a.reason[:60]))
        return 0
    if act == "add":
        e, lines = merge.add(state, cfg, a.pr, a.word, at=a.at, force=a.force, why=a.why)
    elif act == "move":
        e, lines = merge.move(state, cfg, a.ref, a.at)
    elif act == "handoff":
        e, lines = merge.handoff(state, cfg, a.ref, a.reason)
    elif act == "resume":
        e, lines = merge.resume(state, cfg, a.ref, a.reason)
    elif act == "drop":
        e, lines = merge.drop(state, cfg, a.ref, a.reason)
    else:  # rerun
        e, lines = merge.rerun(state, cfg, a.ref)
    for line in lines:
        print(line)
    print()
    print(merge.md(state, cfg), end="")
    state.commit("team: merge %s %s #%d" % (act, e["id"], e["pr"]))  # noqa: UP031
    return 0


def cmd_queues(state, cfg, a):
    from .queues import migrate, overview, overview_json

    if a.action == "migrate":
        lines, changed = migrate(state, cfg, dry_run=a.dry_run)
        print(t("cli.queues_migrate_dry" if a.dry_run else "cli.queues_migrate", n=changed))
        for line in lines:
            print("- " + line)
        if not a.dry_run and changed:
            state.commit("team: queues migrate (stack autostart, stages; %d)" % changed)  # noqa: UP031
        return 0
    if a.json:
        print(json.dumps(overview_json(state, cfg), ensure_ascii=False, indent=1))
    else:
        print(overview(state, cfg)[0], end="")
    return 0


def cmd_artifacts(state, cfg, a):
    from . import artifacts

    j = artifacts.files(state, cfg, a.car) if a.car is not None else artifacts.listing(state, cfg)
    if a.json:
        print(json.dumps(j, ensure_ascii=False, indent=1))
    else:
        print((artifacts.files_md(j) if a.car is not None else artifacts.listing_md(j)), end="")
    return 0


def cmd_rules(state, cfg, a):
    from . import rules

    j = rules.listing(state, cfg)
    if a.json:
        print(json.dumps(j, ensure_ascii=False, indent=1))
    else:
        print(rules.listing_md(j), end="")
    return 0


def _label_words(labels):
    """{a typed word: its key} over a label family's words in every language (a plain dict: its own words)."""
    if isinstance(labels, i18n.Labels):
        return {i18n.fold(w): k for k in labels for w in i18n.forms(f"{labels.prefix}.{k}")}
    return {i18n.fold(v): k for k, v in labels.items()}


def _train_state(text):
    from .trains import STATE_LABELS

    s = (text or "").strip().lower()
    s = _label_words(STATE_LABELS).get(i18n.fold(s), s)
    if s in ("design", "impl", "merge"):
        return s
    if s == "arrived":
        raise argparse.ArgumentTypeError(t("cli.train_state_arrived"))
    if s == "scrapped":
        raise argparse.ArgumentTypeError(t("cli.train_state_scrapped"))
    raise argparse.ArgumentTypeError(t("cli.train_state_bad", text=repr(text)))


def _unrecognized(argv, extra):
    msg = t("cli.unrecognized", args=" ".join(extra))
    try:
        i = argv.index(extra[0])
    except ValueError:
        return msg
    words, opt = None, None
    if i >= 1 and argv[i - 1].startswith("--") and "=" in argv[i - 1]:
        opt, _, val = argv[i - 1].partition("=")
        words = [val]
    elif i >= 2 and argv[i - 2].startswith("--") and "=" not in argv[i - 2] and not argv[i - 1].startswith("-"):
        opt, words = argv[i - 2], [argv[i - 1]]
    if not opt or extra[0].startswith("-"):
        return msg
    k = i
    while k < len(argv) and not argv[k].startswith("-"):
        k += 1
    words += argv[i:k]
    return t("cli.unrecognized_quote", msg=msg, value=" ".join(argv[i:k]), opt=opt, words=" ".join(words))


# A PR named by its URL: where it is open is in the words (stack.put_pr keeps it), never guessed.
RE_PR_URL = re.compile(r"^https://github\.com/([A-Za-z0-9][\w.-]*/[\w.-]+)/pull/(\d+)/?(?:[?#].*)?$")


def pr_arg(text):
    """`--pr N`, or the PR's URL (https://github.com/OWNER/NAME/pull/N) → (N, OWNER/NAME or None: a bare number, found
    where it is open as before, marks.pr_where). The one form of every `--pr` that sets a record's PR.
    """
    s = str(text).strip()
    m = RE_PR_URL.match(s)
    if m:
        return int(m.group(2)), m.group(1)
    try:
        return int(s), None
    except ValueError:
        raise argparse.ArgumentTypeError(t("cli.pr_arg", value=text)) from None


def _pr_n(pr):
    """pr_arg's number (None: no --pr)."""
    return pr[0] if pr else None


def _pr_repo(pr):
    """pr_arg's repo (None: no --pr, or a bare number)."""
    return pr[1] if pr else None


def _pr_or_none(text):
    """`--pr N` or its URL (pr_arg), or `--pr none`: no PR (the one it had is kept, `pr_was`)."""
    if str(text).strip().lower() == "none":
        return "none"
    try:
        return pr_arg(text)
    except argparse.ArgumentTypeError:
        raise argparse.ArgumentTypeError(t("cli.pr_or_none", value=text)) from None


def _force_args(q, key):
    """--force past the gates named by the message `key` (a whole line of the help), and its --why."""
    q.add_argument("--force", action="store_true", help=t(key))
    q.add_argument("--why", help=t("cli.arg.force.why"))


def _dod_args(q):
    q.add_argument("--heavy", help=t("cli.arg.dod.heavy"))
    q.add_argument("--scan", help=t("cli.arg.dod.scan"))
    q.add_argument("--shots", help=t("cli.arg.dod.shots"))


def _take_args(q):
    q.add_argument("id")
    q.add_argument("--n", help=t("cli.arg.take.n"))
    q.add_argument("--size", help=t("cli.arg.take.size"))
    q.add_argument("--title", help=t("cli.arg.take.title"))


def _effort_args(q, spent=False):
    q.add_argument("--size", help=t("cli.arg.effort.size"))
    q.add_argument("--est-pct", help=t("cli.arg.effort.est-pct"))
    q.add_argument("--est-mtok", help=t("cli.arg.effort.est-mtok"))
    if spent:
        q.add_argument("--spent-mtok", type=float, help=t("cli.arg.effort.spent-mtok"))
        q.add_argument("--transcript", metavar="FILE", help=t("cli.arg.effort.transcript"))


# The commands outside the data's migration: seed and init make the data, `web` answers 503 itself while it waits,
# `migrate` runs it, `config` prints the configuration, `backup` copies the state whatever its form.
MIGRATE_FREE = ("seed", "init", "web", "migrate", "config", "backup")


def _writes(a):
    """The command writes the depot's data: its `mutates` (main sets it per action), or `merge run` and `merge
    prune-worktrees`, which take the state's lock for each write themselves. A --dry-run never writes.
    """
    if getattr(a, "dry_run", False):
        return False
    return bool(a.mutates) or (a.cmd == "merge" and getattr(a, "action", None) in ("run", "prune-worktrees"))


# The options that name a text as a person types it: each made its key once, before the command runs (_typed_keys).
TYPED_TEXTS = ("brief", "input", "context")


def _typed_keys(state, a):
    """Each option that names a text (`--brief`, `--input`, `--context`) made its key by the one form a person types
    (storage.texts.typed_key: `depot:<place>` a place of the depot's own texts, any other word a path from the current
    folder), once, here: every command below takes keys and never reads one as a path again (kept_key).
    """
    from .storage.texts import typed_key

    for name in TYPED_TEXTS:
        v = getattr(a, name, None)
        if isinstance(v, str) and v:
            setattr(a, name, typed_key(state.root, v))
        elif isinstance(v, list):
            setattr(a, name, [typed_key(state.root, x) for x in v])


def _migrate_first(state, cfg, a):
    """The depot's data from before today's form are brought to it once (migrate.py): by the first command that writes,
    before it, or by `migrate` itself. A reading never writes: while a migration waits it says so and reads nothing,
    as the web view answers 503. → None, or the exit code of a reading that waits.
    """
    from . import migrate

    if a.cmd in MIGRATE_FREE or not migrate.pending(state):
        return None
    if not _writes(a):
        print(t("cli.migrate_pending", old=migrate.version_text(state), new=migrate.SCHEMA), file=sys.stderr)
        return 1
    if (cfg.get("migrate") or {}).get("auto") is False:
        print(t("cli.migrate_manual", old=migrate.version_text(state), new=migrate.SCHEMA), file=sys.stderr)
        return 1
    with state.lock(database=False):
        lines, n = migrate.run(state, cfg)
        if n:
            state.commit("team: migrate the depot to schema %d" % migrate.SCHEMA)  # noqa: UP031
    print("\n".join(lines), file=sys.stderr)
    return None


ID_OF = {
    "stack": "st-NNNN",
    "tstack": "tm-NNNN",
    "agents": "ag-NNNN",
    "agent": "ag-NNNN",
    "brainstorm": "bs-NNNN",
    "order": "ord-NNNN",
    "principles": "pc-NNNN",
    "principle": "pc-NNNN",
    "tracks": "tr-NNNN",
    "track": "tr-NNNN",
}
ARG_HELP = (  # the dests that get a help line of their own when they have none: the messages cli.argdef.<dest>
    "id",
    "ids",
    "ref",
    "track",
    "name",
    "pr",
    "file",
    "text",
    "character",
    "n",
    "outcome",
    "gender",
    "round",
    "point",
    "json",
    "all",
    "reason",
    "why",
    "note",
    "title",
    "brief",
    "branch",
    "status",
    "at",
    "depends",
    "autostart",
    "after",
    "no_after",
    "start",
    "when",
    "slots",
    "met",
    "owner",
    "kind",
    "input",
    "who",
    "answer",
    "by",
    "link",
    "date",
    "words",
    "result",
    "only",
    "spec",
    "dry_run",
    "ballot_dir",
    "review_dir",
    "to",
)


def _fill_help(ap, cmd=None):
    """Every argument of every command and subcommand gets a help (ARG_HELP), every subcommand its line; the test
    `tests/test_cli_docs.py` holds both.
    """
    for a in ap._actions:
        if isinstance(a, argparse._SubParsersAction):
            for name, sp in a.choices.items():
                _fill_help(sp, cmd or name)
        elif not isinstance(a, argparse._HelpAction) and not a.help and a.dest in ARG_HELP:
            a.help = t("cli.argdef." + a.dest, id=ID_OF.get(cmd) or t("cli.id_car" if cmd == "car" else "cli.id_its"))


def build_parser():
    ap = argparse.ArgumentParser(prog=i18n.command(), description=t("cli.description"), epilog=t("about.note"))
    ap.add_argument(
        "--state",
        default=os.environ.get("DEPOT2_STATE", config.DEFAULT_STATE),
        help=t("cli.arg.state"),
    )
    ap.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help=t("cli.arg.set"),
    )
    sub = ap.add_subparsers(dest="cmd")
    sub.required = True

    p = sub.add_parser("db", help=t("cli.cmd.db"))
    dsub = p.add_subparsers(dest="action", required=True)
    dsub.add_parser("status", help=t("cli.cmd.db.status"))
    q = dsub.add_parser("backup", help=t("cli.cmd.db.backup"))
    q.add_argument("target", help=t("cli.arg.db.backup.target"))
    dsub.add_parser("check", help=t("cli.cmd.db.check"))
    q = dsub.add_parser("export", help=t("cli.cmd.db.export"))
    q.add_argument("target", help=t("cli.arg.db.export.target"))
    p.set_defaults(fn=cmd_db, mutates=False)

    from .storage.search import LIMIT as SEARCH_LIMIT

    p = sub.add_parser("search", help=t("cli.cmd.search"))
    p.add_argument("query", nargs="?", help=t("cli.arg.search.query"))
    p.add_argument("--type", help=t("cli.arg.search.type"))
    p.add_argument("--stage", help=t("cli.arg.search.stage"))
    p.add_argument("--limit", type=int, default=SEARCH_LIMIT, help=t("cli.arg.search.limit"))
    p.add_argument("--offset", type=int, default=0, help=t("cli.arg.search.offset"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--vector", action="store_true", help=t("cli.arg.search.vector"))
    p.add_argument("--rebuild", action="store_true", help=t("cli.arg.search.rebuild"))
    p.add_argument("--embeddings", action="store_true", help=t("cli.arg.search.embeddings"))
    p.set_defaults(fn=cmd_search, mutates=False)

    from .storage.texts import BORN_KINDS
    from .storage.texts import KINDS as TEXT_KINDS

    p = sub.add_parser("texts", help=t("cli.cmd.texts"))
    xsub = p.add_subparsers(dest="action")
    q = xsub.add_parser("list", help=t("cli.cmd.texts.list"))
    q.add_argument("--kind", choices=TEXT_KINDS, help=t("cli.arg.texts.kind"))
    q.add_argument("--owner", help=t("cli.arg.texts.owner"))
    q.add_argument("--json", action="store_true", help=t("cli.arg.texts.json"))
    for name in ("show", "log"):
        q = xsub.add_parser(name, help=t(f"cli.cmd.texts.{name}"))
        q.add_argument("key", metavar="KEY|REF", help=t("cli.arg.texts.key"))
        if name == "show":
            q.add_argument("--version", type=int, metavar="N", help=t("cli.arg.texts.version"))
        q.add_argument("--json", action="store_true", help=t("cli.arg.texts.json"))
    q = xsub.add_parser("put", help=t("cli.cmd.texts.put"))
    q.add_argument("paths", nargs="+", metavar="PATH", help=t("cli.arg.texts.paths"))
    put_kinds = [k for k in TEXT_KINDS if k not in BORN_KINDS]  # never a kind born in the depot: only it writes those
    q.add_argument("--kind", choices=put_kinds, default="doc", help=t("cli.arg.texts.put_kind"))
    q.add_argument("--owner", help=t("cli.arg.texts.put_owner"))
    q.add_argument("--why", help=t("cli.arg.texts.why"))
    q.set_defaults(mutates=True)
    q = xsub.add_parser("sync", help=t("cli.cmd.texts.sync"))
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.texts.dry_run"))
    q.set_defaults(mutates=True)
    p.set_defaults(fn=cmd_texts, mutates=False)

    p = sub.add_parser("round", help=t("cli.cmd.round"))
    p.add_argument("--kind", choices=("ballot", "review", "discuss", "brainstorm"), help=t("cli.arg.round.kind"))
    p.add_argument("--brainstorm", metavar="BS_ID", help=t("cli.arg.round.brainstorm"))
    p.add_argument("--input", help=t("cli.arg.round.input"))
    p.add_argument("--context", action="append", help=t("cli.arg.round.context"))
    p.add_argument("--since", help=t("cli.arg.round.since"))
    p.add_argument("--pr", type=int, help=t("cli.arg.round.pr"))
    p.add_argument(
        "--only",
        metavar="CHARACTER",
        help=t("cli.arg.round.only"),
    )
    p.add_argument("--item", metavar="TM_ID", help=t("cli.arg.round.item"))
    p.add_argument(
        "--resume",
        metavar="ROUND_ID",
        help=t("cli.arg.round.resume"),
    )
    p.add_argument("--dry-run", action="store_true", help=t("cli.arg.round.dry-run"))
    p.set_defaults(fn=cmd_round, mutates=True)

    p = sub.add_parser("report", help=t("cli.cmd.report"))
    p.add_argument("--round", required=True, metavar="ROUND_ID", help=t("cli.arg.report.round"))
    p.set_defaults(fn=cmd_report, mutates=True)

    p = sub.add_parser("payout", help=t("cli.cmd.payout"))
    p.add_argument("character")
    p.add_argument("n", type=int)
    p.add_argument("--reason", required=True)
    p.add_argument("--round")
    p.add_argument("--point")
    p.add_argument("--settles", help=t("cli.arg.payout.settles"))
    p.set_defaults(fn=cmd_payout, mutates=True)

    p = sub.add_parser("fine", help=t("cli.cmd.fine"))
    p.add_argument("character", help=t("cli.arg.fine.character"))
    p.add_argument("n", type=int)
    p.add_argument("--reason", required=True)
    p.add_argument("--round")
    p.add_argument("--point")
    p.set_defaults(fn=cmd_fine, mutates=True)

    p = sub.add_parser(
        "refund",
        help=t("cli.cmd.refund"),
    )
    p.add_argument("character", help=t("cli.arg.fine.character"))
    p.add_argument("--round", required=True)
    p.add_argument("--point")
    p.add_argument("--reason", help=t("cli.arg.refund.reason"))
    p.add_argument(
        "--auto",
        action="store_true",
        help=t("cli.arg.refund.auto"),
    )
    p.set_defaults(fn=cmd_refund, mutates=True)

    p = sub.add_parser("forfeit", help=t("cli.cmd.forfeit"))
    p.add_argument("character", help=t("cli.arg.fine.character"))
    p.add_argument("--round", required=True)
    p.add_argument("--point")
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_forfeit, mutates=True)

    p = sub.add_parser("brainstorm", help=t("cli.cmd.brainstorm"))
    bsub = p.add_subparsers(dest="action")
    bsub.required = True
    q = bsub.add_parser("list", help=t("cli.cmd.brainstorm.list"))
    q.add_argument("--all", action="store_true")
    q.add_argument("--json", action="store_true", help=t("cli.help.queues_json"))
    q.set_defaults(fn=cmd_brainstorm, mutates=False)
    q = bsub.add_parser("cancel", help=t("cli.cmd.brainstorm.cancel"))
    q.add_argument("id")
    q.add_argument("--reason", required=True)
    q.set_defaults(fn=cmd_brainstorm, mutates=True)

    p = sub.add_parser("orders", help=t("cli.cmd.orders"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.orders.all"))
    p.add_argument("--json", action="store_true", help=t("cli.help.queues_json"))
    p.set_defaults(fn=cmd_orders, mutates=False)

    p = sub.add_parser("order", help=t("cli.cmd.order"))
    osub = p.add_subparsers(dest="action")
    osub.required = True
    q = osub.add_parser("done", help=t("cli.cmd.order.done"))
    q.add_argument("id")
    q.add_argument("--result", nargs="+", required=True, metavar="FILE")
    q.add_argument("--note")
    q.set_defaults(fn=cmd_order, mutates=True)
    q = osub.add_parser("settle", help=t("cli.cmd.order.settle"))
    q.add_argument("id")
    q.add_argument("outcome", choices=("moved", "burn", "refund"))
    q.add_argument("--reason", required=True)
    q.set_defaults(fn=cmd_order, mutates=True)

    p = sub.add_parser("stack", help=t("cli.cmd.stack"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    ssub = p.add_subparsers(dest="action")
    q = ssub.add_parser("add", help=t("cli.cmd.stack.add"))
    q.add_argument("--title", required=True)
    q.add_argument("--brief")
    q.add_argument("--branch")
    q.add_argument("--pr", type=pr_arg, metavar="N|URL", help=t("cli.help.pr_arg"))
    q.add_argument("--status")
    q.add_argument("--depends", action="append", metavar="ST_ID")
    q.add_argument("--at", type=int, help=t("cli.arg.stack.add.at"))
    q.add_argument(
        "--autostart",
        metavar="yes|no",
        help=t("cli.arg.stack.add.autostart"),
    )
    q.add_argument("--stage", help=t("cli.arg.stack.add.stage"))
    _effort_args(q)
    pri.add_arg(q)
    q = ssub.add_parser(
        "start",
        help=t("cli.cmd.stack.start"),
    )
    q.add_argument("id")
    q.add_argument("--branch")
    q.add_argument("--reason", help=t("cli.arg.stack.start.reason"))
    _force_args(q, "cli.force.stack_start")
    q = ssub.add_parser(
        "post",
        help=t("cli.cmd.stack.post"),
    )
    q.add_argument("id")
    q.add_argument("--reason")
    q.add_argument("--ci", help=t("cli.arg.stack.post.ci"))
    _dod_args(q)
    _force_args(q, "cli.force.stack_post")
    q = ssub.add_parser("set", help=t("cli.cmd.stack.set"))
    q.add_argument("id")
    for f in ("--status", "--branch", "--title", "--brief"):
        q.add_argument(f)
    q.add_argument("--pr", type=pr_arg, metavar="N|URL", help=t("cli.help.pr_arg"))
    q.add_argument("--ci", help=t("cli.arg.stack.set.ci"))
    _dod_args(q)
    q.add_argument("--autostart", metavar="yes|no")
    q.add_argument("--note", help=t("cli.arg.stack.set.note"))
    _effort_args(q, spent=True)  # --est-pct none / --est-mtok none clears the estimate
    pri.add_arg(q)  # a car's object: its car takes it too (one car)
    q = ssub.add_parser("move", help=t("cli.cmd.stack.move"))
    q.add_argument("id")
    q.add_argument("--at", type=int, required=True)
    q = ssub.add_parser(
        "take",
        help=t("cli.cmd.stack.take"),
    )
    _take_args(q)
    q.add_argument("--to", required=True, metavar="TRACK", help=t("cli.arg.stack.take.to"))
    q = ssub.add_parser("done", help=t("cli.cmd.stack.done"))
    q.add_argument("id")
    q.add_argument("--reason", required=True)
    q.add_argument(
        "--car",
        choices=("merged", "dropped", "back"),
        help=t("cli.arg.stack.done.car"),
    )
    q = ssub.add_parser(
        "park",
        help=t("cli.cmd.stack.park"),
    )
    q.add_argument("id")
    q.add_argument("--reason", required=True)
    q = ssub.add_parser("unlock", help=t("cli.cmd.stack.unlock"))
    q.add_argument("id")
    g = q.add_mutually_exclusive_group(required=True)
    g.add_argument("--met", action="store_true")
    g.add_argument("--owner", action="store_true")
    q.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_stack, mutates=False)

    p = sub.add_parser("ballots", help=t("cli.cmd.ballots"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.ballots.all"))
    bsub = p.add_subparsers(dest="action")
    q = bsub.add_parser("add", help=t("cli.cmd.ballots.add"))
    q.add_argument("--round", required=True)
    for name in ("point", "at"):
        q = bsub.add_parser(name, help=t("cli.cmd.ballots." + name))
        q.add_argument("round")
        q.add_argument("point")
    q = bsub.add_parser("move", help=t("cli.cmd.stack.move"))
    q.add_argument("round")
    q.add_argument("--at", type=int, required=True)
    q = bsub.add_parser("done", help=t("cli.cmd.ballots.done"))
    q.add_argument("round")
    q.add_argument("--reason")
    q = bsub.add_parser("drop", help=t("cli.cmd.ballots.drop"))
    q.add_argument("round")
    q.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_ballots, mutates=False)

    p = sub.add_parser("tstack", help=t("cli.cmd.tstack"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    tsub = p.add_subparsers(dest="action")
    from .tstack import KINDS as DEPOT2_KINDS

    q = tsub.add_parser("add", help=t("cli.cmd.tstack.add"))
    q.add_argument("--kind", required=True, choices=DEPOT2_KINDS)
    q.add_argument("--title")
    q.add_argument("--input", help=t("cli.arg.tstack.add.input"))
    q.add_argument("--who", default="all", help=t("cli.arg.tstack.add.who"))
    q.add_argument("--depends", action="append", metavar="TM_OR_ST_ID")
    q.add_argument("--at", type=int, help=t("cli.arg.stack.add.at"))
    q.add_argument("--status")
    _effort_args(q)
    pri.add_arg(q)
    q = tsub.add_parser("start", help=t("cli.cmd.tstack.start"))
    q.add_argument("id")
    q = tsub.add_parser("set", help=t("cli.cmd.tstack.set"))
    q.add_argument("id")
    for f in ("--status", "--title", "--input", "--who", "--round"):
        q.add_argument(f)
    q.add_argument("--kind", choices=DEPOT2_KINDS)
    q.add_argument("--cost", type=float, help=t("cli.arg.tstack.set.cost"))
    _effort_args(q, spent=True)
    pri.add_arg(q)
    q = tsub.add_parser("move", help=t("cli.cmd.tstack.move"))
    q.add_argument("id")
    q.add_argument("--at", type=int, required=True)
    q = tsub.add_parser("done", help=t("cli.cmd.tstack.done"))
    q.add_argument("id")
    q.add_argument("--reason", required=True)
    q = tsub.add_parser(
        "take",
        help=t("cli.cmd.tstack.take"),
    )
    _take_args(q)
    q.add_argument("--to", required=True, metavar="TRACK", help=t("cli.arg.stack.take.to"))
    p.set_defaults(fn=cmd_tstack, mutates=False)

    p = sub.add_parser("tracks", help=t("cli.cmd.tracks"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.tracks.all"))
    tsub = p.add_subparsers(dest="action")
    q = tsub.add_parser("add", help=t("cli.cmd.tracks.add"))
    q.add_argument("--title", required=True)
    q.add_argument("--est-pct", help=t("cli.arg.tracks.add.est-pct"))
    q.add_argument("--est-mtok", help=t("cli.arg.tracks.add.est-mtok"))
    q.add_argument("--at", type=int, help=t("cli.arg.tracks.add.at"))
    q.add_argument("--note")
    q = tsub.add_parser("set", help=t("cli.cmd.tracks.set"))
    q.add_argument("id")
    q.add_argument("--title")
    q.add_argument("--est-pct", help=t("cli.arg.tracks.set.est-pct"))
    q.add_argument("--est-mtok", help=t("cli.arg.tracks.set.est-mtok"))
    q.add_argument("--at", type=int, help=t("cli.arg.tracks.set.at"))
    q.add_argument("--note")
    q = tsub.add_parser(
        "close",
        help=t("cli.cmd.tracks.close"),
    )
    q.add_argument("id")
    q.add_argument("--why", help=t("cli.arg.tracks.close.why"))
    q.add_argument(
        "--archive",
        action="store_true",
        help=t("cli.arg.tracks.close.archive"),
    )
    q = tsub.add_parser("reopen", help=t("cli.cmd.tracks.reopen"))
    q.add_argument("id")
    q.add_argument("--why", help=t("cli.arg.tracks.reopen.why"))
    q = tsub.add_parser("import", help=t("cli.cmd.tracks.import"))
    q.add_argument("file")
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.tracks.import.dry-run"))
    q = tsub.add_parser("car", help=t("cli.cmd.tracks.car"))
    csub = q.add_subparsers(dest="car_action")
    csub.required = True
    c = csub.add_parser("add", help=t("cli.cmd.tracks.car.add"))
    c.add_argument("track")
    c.add_argument("--title", required=True)
    c.add_argument("--n", help=t("cli.arg.tracks.car.add.n"))
    c.add_argument(
        "--after",
        action="append",
        metavar="REF",
        help=t("cli.arg.tracks.car.add.after"),
    )
    _effort_args(c)
    c.add_argument("--spent-mtok", type=float, help=t("cli.arg.tracks.car.add.spent-mtok"))
    for f in ("--brief", "--branch"):
        c.add_argument(f)
    c.add_argument("--pr", type=pr_arg, metavar="N|URL", help=t("cli.help.pr_arg"))
    c.add_argument(
        "--status",
        choices=("waiting", "ready", "running", "pr", "merged", "dropped"),
        help=t("cli.arg.tracks.car.add.status"),
    )
    c.add_argument("--at", type=int)
    c.add_argument("--stage", help=t("cli.arg.tracks.car.add.stage"))
    c.add_argument("--note", help=t("cli.arg.tracks.car.add.note"))
    c.add_argument("--area", help=t("cli.help.car_area"))
    pri.add_arg(c)
    c = csub.add_parser("set", help=t("cli.cmd.tracks.car.set"))
    c.add_argument("ref")
    c.add_argument("--title")
    c.add_argument("--after", action="append", metavar="REF")
    c.add_argument("--no-after", action="store_true")
    _effort_args(c, spent=True)
    for f in ("--brief", "--branch"):
        c.add_argument(f)
    c.add_argument("--note", help=t("cli.arg.tracks.car.set.note"))
    c.add_argument("--note-replace", metavar="TEXT", help=t("cli.arg.tracks.car.set.note-replace"))
    c.add_argument("--pr", type=_pr_or_none, metavar="N|URL|none", help=t("cli.help.car_pr"))
    c.add_argument(
        "--status",
        choices=("waiting", "ready", "running", "pr", "merged", "dropped"),
        help=t("cli.arg.tracks.car.set.status"),
    )
    c.add_argument(
        "--st",
        metavar="ST_ID",
        help=t("cli.arg.tracks.car.set.st"),
    )
    c.add_argument("--docs", metavar="yes|no", help=t("cli.help.car_docs"))
    c.add_argument("--area", help=t("cli.help.car_area_set"))
    c.add_argument("--model", help=t("cli.help.car_model"))
    c.add_argument("--effort", help=t("cli.help.car_effort"))
    c.add_argument("--why", help=t("cli.help.car_model_why"))
    c.add_argument("--force", action="store_true", help=t("cli.help.car_branch_force"))
    pri.add_arg(c)  # its live stack object takes it too (one car)
    c = csub.add_parser(
        "move",
        help=t("cli.cmd.tracks.car.move"),
    )
    c.add_argument("ref")
    c.add_argument("--at", type=int, help=t("cli.arg.tracks.car.move.at"))
    c.add_argument(
        "--to",
        metavar="TRACK",
        help=t("cli.arg.tracks.car.move.to"),
    )
    c.add_argument(
        "--n",
        metavar="NEW",
        help=t("cli.arg.tracks.car.move.n"),
    )
    c.add_argument("--why", help=t("cli.arg.tracks.car.move.why"))
    c = csub.add_parser("stack", help=t("cli.help.car_stack"))
    c.add_argument("ref")
    c.add_argument("--start", action="store_true")
    _force_args(c, "cli.force.car_stack")
    c = csub.add_parser("carry", help=t("cli.help.car_carry"))
    c.add_argument("ref", metavar="LOCO", help=t("cli.arg.tracks.car.carry.ref"))
    c.add_argument("cars", nargs="+", metavar="REF", help=t("cli.arg.tracks.car.carry.cars"))
    c.add_argument("--at", type=int, metavar="N", help=t("cli.arg.tracks.car.carry.at"))
    c.add_argument("--dry-run", action="store_true", help=t("cli.arg.tracks.car.carry.dry-run"))
    c.add_argument("--by", help=t("cli.arg.tracks.car.carry.by"))
    _force_args(c, "cli.force.car_carry")
    c = csub.add_parser("uncarry", help=t("cli.help.car_uncarry"))
    c.add_argument("ref", metavar="LOCO", help=t("cli.arg.tracks.car.carry.ref"))
    c.add_argument("car", metavar="REF", help=t("cli.arg.tracks.car.uncarry.car"))
    c.add_argument("--why", required=True)
    c.add_argument("--by", help=t("cli.arg.tracks.car.uncarry.by"))
    c = csub.add_parser("check", help=t("cli.help.car_check"))
    c.add_argument("ref", help=t("cli.arg.tracks.car.check.ref"))
    c.add_argument("rest", nargs="*", metavar="N MARK", help=t("cli.help.check_rest"))
    c.add_argument("--line", help=t("cli.arg.tracks.car.check.line"))
    c.add_argument("--why", help=t("cli.arg.tracks.car.check.why"))
    c.add_argument("--from-pr", action="store_true", help=t("cli.arg.tracks.car.check.from-pr"))
    c.add_argument("--pr", type=int, help=t("cli.arg.tracks.car.check.pr"))
    c.add_argument("--agent", metavar="AG", help=t("cli.arg.tracks.car.check.agent"))
    c.add_argument("--file", metavar="FILE", help=t("cli.arg.tracks.car.check.file"))
    p.set_defaults(fn=cmd_tracks, mutates=False)

    p = sub.add_parser("track", help=t("cli.cmd.track"))
    p.add_argument("id")
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.set_defaults(fn=cmd_track, mutates=False)

    p = sub.add_parser("trains", help=t("cli.help.trains"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.trains.all"))
    tsub = p.add_subparsers(dest="action")
    q = tsub.add_parser("add", help=t("cli.help.trains_add"))
    q.add_argument("--name", required=True, help=t("cli.arg.trains.add.name"))
    q.add_argument("--title", required=True)
    q.add_argument("--car", action="append", metavar="REF", help=t("cli.arg.trains.add.car"))
    q.add_argument(
        "--after",
        action="append",
        metavar="REF",
        help=t("cli.arg.trains.add.after"),
    )
    q.add_argument("--not-before", metavar="ISO", help=t("cli.arg.trains.add.not-before"))
    q.add_argument("--owner-word", action="store_true", help=t("cli.help.owner_word"))
    q.add_argument("--when", metavar="TEXT", help=t("cli.arg.trains.add.when"))
    # --lines is the word the messages use (a stack slot is a line); --slots, the data key's, stays an alias
    q.add_argument("--lines", "--slots", dest="slots", metavar="LIMIT", help=t("cli.arg.trains.add.lines"))
    q.add_argument("--est-pct", help=t("cli.arg.trains.add.est-pct"))
    q.add_argument("--est-mtok", help=t("cli.arg.tracks.add.est-mtok"))
    q.add_argument("--at", type=int, help=t("cli.arg.stack.add.at"))
    pri.add_arg(q)
    q = tsub.add_parser("set", help=t("cli.cmd.trains.set"))
    q.add_argument("name")
    q.add_argument("--name", dest="new_name", metavar="NEW_NAME", help=t("cli.arg.trains.set.name"))
    q.add_argument("--title")
    q.add_argument(
        "--after",
        action="append",
        metavar="REF",
        help=t("cli.arg.trains.add.after"),
    )
    q.add_argument("--no-after", action="store_true", help=t("cli.arg.trains.set.no-after"))
    q.add_argument("--not-before", metavar="ISO", help=t("cli.arg.trains.set.not-before"))
    q.add_argument("--owner-word", nargs="?", const="yes", choices=("yes", "no"), help=t("cli.help.owner_word_set"))
    q.add_argument("--when", metavar="TEXT")
    q.add_argument("--lines", "--slots", dest="slots", metavar="LIMIT")
    q.add_argument("--est-pct", help=t("cli.arg.tracks.set.est-pct"))
    q.add_argument("--est-mtok", help=t("cli.arg.tracks.set.est-mtok"))
    q.add_argument("--at", type=int, help=t("cli.arg.trains.set.at"))
    q.add_argument("--note")
    pri.add_arg(q)
    q = tsub.add_parser(
        "state",
        help=t("cli.cmd.trains.state"),
    )
    q.add_argument("name")
    q.add_argument("to", metavar="STATE", type=_train_state, help=t("cli.arg.trains.state.to"))
    q.add_argument(
        "--word",
        help=t("cli.arg.trains.state.word"),
    )
    _force_args(q, "cli.force.trains_state")
    q = tsub.add_parser("done", help=t("cli.cmd.trains.done"))
    q.add_argument("name")
    _force_args(q, "cli.force.trains_done")
    q = tsub.add_parser("drop", help=t("cli.cmd.trains.drop"))
    q.add_argument("name")
    q.add_argument("--why", required=True)
    q = tsub.add_parser("next", help=t("cli.help.trains_next"))
    q.add_argument(
        "--json",
        dest="next_json",
        action="store_true",
        help=t("cli.arg.trains.next.json"),
    )
    q = tsub.add_parser("car", help=t("cli.cmd.trains.car"))
    csub = q.add_subparsers(dest="car_action")
    csub.required = True
    c = csub.add_parser("add", help=t("cli.cmd.trains.car.add"))
    c.add_argument("name")
    c.add_argument("ref")
    c.add_argument("--at", type=int)
    c = csub.add_parser("move", help=t("cli.cmd.trains.car.move"))
    c.add_argument("name")
    c.add_argument("ref")
    c.add_argument("--at", type=int, required=True)
    c = csub.add_parser("drop", help=t("cli.cmd.trains.car.drop"))
    c.add_argument("name")
    c.add_argument("ref")
    c.add_argument("--why")
    p.set_defaults(fn=cmd_trains, mutates=False)

    p = sub.add_parser("train", help=t("cli.cmd.train"))
    p.add_argument("name")
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.set_defaults(fn=cmd_train, mutates=False)

    p = sub.add_parser(
        "migrate",
        help=t("cli.cmd.migrate"),
    )
    p.add_argument("--dry-run", action="store_true", help=t("cli.arg.migrate.dry-run"))
    p.set_defaults(fn=cmd_migrate, mutates=False)  # it takes the lock itself: it may make the database

    p = sub.add_parser(
        "priority",
        help=t("cli.cmd.priority"),
    )
    p.add_argument("id", help=t("cli.arg.priority.id"))
    p.add_argument("n", nargs="?", help=t("cli.arg.priority.n"))
    p.set_defaults(fn=cmd_priority, mutates=True)

    p = sub.add_parser("car", help=t("cli.help.car"))
    csub = p.add_subparsers(dest="action")
    csub.required = True
    c = csub.add_parser("stage", help=t("cli.cmd.car.stage"))
    c.add_argument("id", help=t("cli.arg.car.stage.id"))
    c.add_argument(
        "stage",
        help=t("cli.arg.car.stage.stage"),
    )
    c.add_argument("--why", help=t("cli.arg.car.stage.why"))
    c.add_argument("--by", help=t("cli.help.stage_by"))
    c.add_argument(
        "--force",
        action="store_true",
        help=t("cli.arg.car.stage.force"),
    )
    c.set_defaults(fn=cmd_car, mutates=True)
    c = csub.add_parser("show", help=t("cli.cmd.car.show"))
    c.add_argument("id")
    c.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    c.set_defaults(fn=cmd_car, mutates=False)
    c = csub.add_parser("ask", help=t("cli.cmd.car.ask"))
    c.add_argument("id")
    c.add_argument("text", help=t("cli.arg.car.ask.text"))
    c.add_argument("--by", help=t("cli.arg.car.ask.by"))
    c.set_defaults(fn=cmd_car, mutates=True)
    c = csub.add_parser("answer", help=t("cli.cmd.car.answer"))
    c.add_argument("id")
    c.add_argument("n", type=int, help=t("cli.arg.car.answer.n"))
    c.add_argument("--answer", required=True)
    c.add_argument("--by", help=t("cli.help.answer_by"))
    c.set_defaults(fn=cmd_car, mutates=True)
    c = csub.add_parser("needs-project", help=t("cli.help.needs_project"))
    c.add_argument("id")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--why", help=t("cli.help.needs_why"))
    g.add_argument("--off", action="store_true", help=t("cli.arg.car.needs-project.off"))
    c.add_argument("--by")
    c.set_defaults(fn=cmd_car, mutates=True)

    p = sub.add_parser(
        "board",
        help=t("cli.cmd.board"),
    )
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.board.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.board.all"))
    p.add_argument("--view", choices=("all", "stack"), default="all", help=t("cli.help.board_view"))
    p.add_argument("--limit", type=int, default=15, help=t("cli.arg.board.limit"))
    p.set_defaults(fn=cmd_board, mutates=False)

    p = sub.add_parser("repair", help=t("cli.help.repair"))
    rsub = p.add_subparsers(dest="action")
    rsub.required = True
    c = rsub.add_parser(
        "add",
        help=t("cli.cmd.repair.add"),
    )
    c.add_argument(
        "--of",
        required=True,
        help=t("cli.arg.repair.add.of"),
    )
    c.add_argument("--bug", help=t("cli.arg.repair.add.bug"))
    c.add_argument("--title", help=t("cli.help.repair_title"))
    c.add_argument("--brief", help=t("cli.arg.repair.add.brief"))
    c.add_argument("--size", help=t("cli.arg.repair.add.size"))
    c.add_argument("--why", help=t("cli.arg.repair.add.why"))
    c.add_argument("--by", help=t("cli.help.repair_by"))
    c.add_argument(
        "--force",
        action="store_true",
        help=t("cli.arg.repair.add.force"),
    )
    c.set_defaults(fn=cmd_repair, mutates=True)
    c = rsub.add_parser(
        "link",
        help=t("cli.cmd.repair.link"),
    )
    c.add_argument("repair", help=t("cli.arg.repair.link.repair"))
    c.add_argument("--of", required=True, help=t("cli.arg.repair.link.of"))
    c.add_argument("--why", help=t("cli.arg.repair.link.why"))
    c.add_argument("--by", help=t("cli.arg.repair.link.by"))
    c.add_argument(
        "--force",
        action="store_true",
        help=t("cli.arg.repair.link.force"),
    )
    c.set_defaults(fn=cmd_repair, mutates=True)

    p = sub.add_parser("claims", help=t("cli.help.claims"))
    p.add_argument("--since", help=t("cli.arg.claims.since"))
    p.add_argument("--until", help=t("cli.arg.claims.until"))
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.board.md"))
    p.set_defaults(fn=cmd_claims, mutates=False)

    from .agents import ROLES as AGENT_ROLES

    p = sub.add_parser(
        "agents",
        aliases=["agent"],
        help=t("cli.cmd.agents"),
    )
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.agents.all"))
    asub = p.add_subparsers(dest="action")
    q = asub.add_parser("start", help=t("cli.help.agents_start"))
    q.add_argument("ref", help=t("cli.arg.agents.start.ref"))
    q.add_argument("--role", required=True, choices=AGENT_ROLES, help=t("cli.help.agents_role"))
    q.add_argument(
        "--usage",
        metavar="SHARE",
        help=t("cli.arg.agents.start.usage"),
    )
    q.add_argument("--by", help=t("cli.help.agents_by"))
    _force_args(q, "cli.force.agents_start")
    q = asub.add_parser(
        "attach",
        help=t("cli.cmd.agents.attach"),
    )
    q.add_argument("id", metavar="AG")
    q.add_argument("agent_id", metavar="AGENT_ID", help=t("cli.arg.agents.attach.agent_id"))
    q.add_argument("--transcript", metavar="PATH", help=t("cli.arg.agents.attach.transcript"))
    q = asub.add_parser("show", help=t("cli.cmd.agents.show"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--json", action="store_true")
    asub.add_parser("settle", help=t("cli.help.agents_settle"))
    q = asub.add_parser("stop", help=t("cli.cmd.agents.stop"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--why", required=True)
    q.add_argument("--by", help=t("cli.help.agents_stop_by"))
    usage_help = t("cli.arg.agents.usage")
    q = asub.add_parser("next", help=t("cli.help.agents_next"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--usage", metavar="SHARE", help=usage_help)
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    _force_args(q, "cli.force.agents_next")
    q = asub.add_parser("carry", help=t("cli.help.agents_carry"))
    q.add_argument("id", metavar="AG")
    q.add_argument("ref", help=t("cli.arg.agents.start.ref"))
    q.add_argument("--role", choices=AGENT_ROLES, help=t("cli.help.agents_carry_role"))
    q.add_argument("--at", type=int, metavar="N", help=t("cli.arg.agents.carry.at"))
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    _force_args(q, "cli.force.agents_carry")
    q = asub.add_parser("uncarry", help=t("cli.help.agents_uncarry"))
    q.add_argument("id", metavar="AG")
    q.add_argument("ref", help=t("cli.arg.agents.uncarry.ref"))
    q.add_argument("--why", required=True)
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    q = asub.add_parser("pause", help=t("cli.help.agents_pause"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--why", required=True)
    q.add_argument("--by", help=t("cli.help.agents_pause_by"))
    q = asub.add_parser("resume", help=t("cli.help.agents_resume"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--usage", metavar="SHARE", help=usage_help)
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    _force_args(q, "cli.force.agents_resume")
    q = asub.add_parser("hand", help=t("cli.help.agents_hand"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--to", metavar="AG2", help=t("cli.help.agents_hand_to"))
    q.add_argument("--next", dest="handed", action="store_true", help=t("cli.help.agents_hand_next"))
    q.add_argument("--usage", metavar="SHARE", help=usage_help)
    q.add_argument("--why", required=True, help=t("cli.help.agents_hand_why"))
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    q.add_argument(
        "--force",
        action="store_true",
        help=t("cli.arg.agents.hand.force"),
    )
    q = asub.add_parser("set", help=t("cli.help.agents_set"))
    q.add_argument("id", metavar="AG")
    q.add_argument("--usage", metavar="SHARE", required=True, help=t("cli.arg.agents.set.usage"))
    q.add_argument("--why", required=True, help=t("cli.help.agents_set_why"))
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    q = asub.add_parser("role", help=t("cli.help.agents_role_cmd"))
    q.add_argument("id", metavar="AG")
    q.add_argument("role", choices=AGENT_ROLES, help=t("cli.help.agents_role"))
    q.add_argument("--usage", metavar="SHARE", help=usage_help)
    q.add_argument("--by", help=t("cli.help.agents_give_by"))
    _force_args(q, "cli.force.agents_role")
    p.set_defaults(fn=cmd_agents, mutates=False)  # every action writes (main) but show; a reading writes nothing

    p = sub.add_parser(
        "web",
        help=t("cli.cmd.web"),
    )
    p.add_argument("--port", type=int, default=8765, help=t("cli.arg.web.port"))
    p.add_argument("--verbose", action="store_true", help=t("cli.arg.web.verbose"))
    p.set_defaults(fn=cmd_web, mutates=False)

    from .principles import SECTIONS as PC_SECTIONS

    p = sub.add_parser(
        "principles",
        aliases=["principle"],
        help=t("cli.cmd.principles"),
    )
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.principles.all"))
    p.add_argument("--limit", type=int, help=t("cli.arg.principles.limit"))
    psub = p.add_subparsers(dest="action")
    sections = t("cli.arg.principles.section", sections=", ".join(k for k, _ in PC_SECTIONS))
    for act in ("add", "set"):
        q = psub.add_parser(
            act,
            help=t("cli.cmd.principles." + act),
        )
        if act == "set":
            q.add_argument("id")
        q.add_argument("--section", required=act == "add", help=sections)
        q.add_argument("--title", help=t("cli.arg.principles.add_set.title"))
        q.add_argument("--text", help=t("cli.arg.principles.add_set.text"))
        q.add_argument(
            "--words",
            action="append",
            help=t("cli.arg.principles.add_set.words"),
        )
        q.add_argument("--sub", action="append", help=t("cli.arg.principles.add_set.sub"))
        q.add_argument("--date", help=t("cli.arg.principles.add_set.date"))
        q.add_argument("--order", type=float, help=t("cli.arg.principles.add_set.order"))
        q.add_argument("--check", choices=("yes", "no"), help=t("cli.arg.principles.add_set.check"))
        q.add_argument("--link", action="append", help=t("cli.arg.principles.add_set.link"))
        if act == "set":
            q.add_argument("--sub-set", nargs=2, metavar=("N", "TEXT"), help=t("cli.arg.principles.add_set.sub-set"))
            q.add_argument("--sub-drop", type=int, metavar="N", help=t("cli.arg.principles.add_set.sub-drop"))
            q.add_argument("--gap", type=int, help=t("cli.arg.principles.add_set.gap"))
            q.add_argument("--note", action="append")
        q.add_argument("--overwrite", action="store_true", help=t("cli.arg.principles.add_set.overwrite"))
    q = psub.add_parser("show", help=t("cli.cmd.principles.show"))
    q.add_argument("id")
    q = psub.add_parser("replace", help=t("cli.cmd.principles.replace"))
    q.add_argument("id")
    q.add_argument("--by", required=True, metavar="PC_ID", help=t("cli.arg.principles.replace.by"))
    q.add_argument("--reason")
    q.add_argument("--overwrite", action="store_true", help=t("cli.arg.principles.add_set.overwrite"))
    q = psub.add_parser("drop", help=t("cli.cmd.principles.drop"))
    q.add_argument("id")
    q.add_argument("--reason", required=True)
    q.add_argument("--overwrite", action="store_true", help=t("cli.arg.principles.add_set.overwrite"))
    q = psub.add_parser(
        "head",
        help=t("cli.cmd.principles.head"),
    )
    q.add_argument(
        "--text",
        help=t("cli.arg.principles.head.text"),
    )
    q.add_argument("--overwrite", action="store_true", help=t("cli.arg.principles.add_set.overwrite"))
    q = psub.add_parser("import", help=t("cli.cmd.principles.import"))
    q.add_argument("file")
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.principles.import.dry-run"))
    q = psub.add_parser("render", help=t("cli.cmd.principles.render"))
    q.add_argument("--out", metavar="PATH", help=t("cli.arg.principles.render.out"))
    q.add_argument("--overwrite", action="store_true", help=t("cli.arg.principles.add_set.overwrite"))
    q = psub.add_parser("checks", help=t("cli.help.principles_checks"))
    q.add_argument("--json", action="store_true")
    q.add_argument("--md", action="store_true", help=t("cli.arg.board.md"))
    p.set_defaults(fn=cmd_principles, mutates=False)

    p = sub.add_parser("merge", help=t("cli.cmd.merge"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.merge.all"))
    msub = p.add_subparsers(dest="action")
    q = msub.add_parser("add", help=t("cli.cmd.merge.add"))
    q.add_argument("pr", type=int)
    q.add_argument("--word", help=t("cli.help.merge_word"))
    q.add_argument(
        "--at",
        type=int,
        help=t("cli.arg.merge.add.at"),
    )
    _force_args(q, "cli.force.merge_add")
    q = msub.add_parser("move", help=t("cli.cmd.merge.move"))
    q.add_argument("ref", help=t("cli.arg.merge.move.ref"))
    q.add_argument("--at", type=int, required=True)
    q = msub.add_parser("handoff", help=t("cli.help.merge_handoff"))
    q.add_argument("ref", help=t("cli.arg.merge.move.ref"))
    q.add_argument("--reason", required=True)
    q = msub.add_parser(
        "run",
        help=t("cli.cmd.merge.run"),
    )
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.merge.run.dry-run"))
    q.add_argument("--once", action="store_true", help=t("cli.arg.merge.run.once"))
    q.add_argument(
        "--ensure",
        action="store_true",
        help=t("cli.arg.merge.run.ensure"),
    )
    q = msub.add_parser(
        "resume",
        help=t("cli.cmd.merge.resume"),
    )
    q.add_argument("ref", nargs="?", help=t("cli.arg.merge.resume.ref"))
    q.add_argument("--reason")
    q = msub.add_parser("drop", help=t("cli.cmd.merge.drop"))
    q.add_argument("ref", help=t("cli.arg.merge.move.ref"))
    q.add_argument("--reason", required=True)
    q = msub.add_parser("rerun", help=t("cli.help.merge_rerun"))
    q.add_argument("ref", help=t("cli.arg.merge.move.ref"))
    q = msub.add_parser(
        "prune-worktrees",
        help=t("cli.cmd.merge.prune-worktrees"),
    )
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.merge.prune-worktrees.dry-run"))
    q = msub.add_parser(
        "report",
        help=t("cli.cmd.merge.report"),
    )
    q.add_argument("--last", type=int, default=1, help=t("cli.arg.merge.report.last"))
    q.add_argument("--json", action="store_true")
    q = msub.add_parser("resolve", help=t("cli.cmd.merge.resolve"))
    rsub = q.add_subparsers(dest="res_action")
    r = rsub.add_parser("add", help=t("cli.cmd.merge.resolve.add"))
    r.add_argument("file", help=t("cli.arg.merge.resolve.add.file"))
    r.add_argument("--ours", required=True, help=t("cli.arg.merge.resolve.add.ours"))
    r.add_argument("--theirs", required=True, help=t("cli.arg.merge.resolve.add.theirs"))
    r.add_argument("--from", dest="src", required=True, help=t("cli.arg.merge.resolve.add.from"))
    r.add_argument("--note")
    r.add_argument("--replace", action="store_true", help=t("cli.arg.merge.resolve.add.replace"))
    r = rsub.add_parser("list", help=t("cli.cmd.merge.resolve.list"))
    r = rsub.add_parser("drop", help=t("cli.cmd.merge.resolve.drop"))
    r.add_argument("key", help=t("cli.arg.merge.resolve.drop.key"))
    r.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_merge, mutates=False)

    p = sub.add_parser(
        "queues",
        help=t("cli.cmd.queues"),
    )
    p.add_argument("--json", action="store_true")
    p.add_argument("--md", action="store_true", help=t("cli.arg.stack.md"))
    qsub = p.add_subparsers(dest="action")
    q = qsub.add_parser(
        "migrate",
        help=t("cli.cmd.queues.migrate"),
    )
    q.add_argument("--dry-run", action="store_true", help=t("cli.arg.queues.migrate.dry-run"))
    p.set_defaults(fn=cmd_queues, mutates=False)

    p = sub.add_parser(
        "artifacts",
        help=t("cli.cmd.artifacts"),
    )
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.artifacts.md"))
    p.add_argument(
        "--car",
        metavar="REF",
        help=t("cli.arg.artifacts.car"),
    )
    p.set_defaults(fn=cmd_artifacts, mutates=False)

    p = sub.add_parser(
        "rules",
        help=t("cli.cmd.rules"),
    )
    p.add_argument("--json", action="store_true", help=t("cli.arg.rules.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.artifacts.md"))
    p.set_defaults(fn=cmd_rules, mutates=False)

    p = sub.add_parser("gender", help=t("cli.cmd.gender"))
    p.add_argument("character")
    p.add_argument("gender", choices=("f", "m"))
    p.set_defaults(fn=cmd_gender, mutates=True)

    p = sub.add_parser("decide", help=t("cli.cmd.decide"))
    p.add_argument("character", help=t("cli.arg.fine.character"))
    p.add_argument("--text", required=True, help=t("cli.arg.decide.text"))
    p.add_argument("--round")
    p.add_argument("--point")
    p.set_defaults(fn=cmd_decide, mutates=True)

    p = sub.add_parser("decisions", help=t("cli.cmd.decisions"))
    p.add_argument("--json", action="store_true", help=t("cli.arg.car.show.json"))
    p.add_argument("--md", action="store_true", help=t("cli.arg.decisions.md"))
    p.add_argument(
        "--grep",
        metavar="TEXT",
        help=t("cli.arg.decisions.grep"),
    )
    p.add_argument("--limit", type=int, help=t("cli.arg.decisions.limit"))
    p.set_defaults(fn=cmd_decisions, mutates=False)

    from .exits import VERDICTS as EXIT_VERDICTS

    p = sub.add_parser("exits", help=t("cli.cmd.exits"))
    xsub = p.add_subparsers(dest="action", required=True)
    q = xsub.add_parser("log", help=t("cli.cmd.exits.log"))
    q.add_argument("--path", required=True, help=t("cli.arg.exits.path"))
    q.add_argument("--what", required=True, help=t("cli.arg.exits.what"))
    q.add_argument("--verdict", required=True, choices=EXIT_VERDICTS, help=t("cli.arg.exits.verdict"))
    q.add_argument("--by", help=t("cli.arg.exits.by"))
    q.set_defaults(mutates=True)
    q = xsub.add_parser("show", help=t("cli.cmd.exits.show"))
    q.add_argument("--since", metavar="DATE|Nd", help=t("cli.arg.exits.since"))
    q.add_argument("--path", help=t("cli.arg.exits.show_path"))
    q.add_argument("--limit", type=int, help=t("cli.arg.exits.limit"))
    q.add_argument("--json", action="store_true", help=t("cli.arg.texts.json"))
    q = xsub.add_parser("check", help=t("cli.cmd.exits.check"))
    q.add_argument("--json", action="store_true", help=t("cli.arg.texts.json"))
    p.set_defaults(fn=cmd_exits, mutates=False)

    p = sub.add_parser("reflect", help=t("cli.cmd.reflect"))
    p.add_argument("--only")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_reflect, mutates=True)

    p = sub.add_parser("backup", help=t("cli.cmd.backup"))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--status", action="store_true", help=t("cli.arg.backup.status"))
    g.add_argument("--push", action="store_true", help=t("cli.arg.backup.push"))
    g.add_argument("--drive", action="store_true", help=t("cli.arg.backup.drive"))
    d = p.add_mutually_exclusive_group()
    d.add_argument("--now", action="store_true", help=t("cli.arg.backup.now"))
    d.add_argument("--verify", action="store_true", help=t("cli.arg.backup.verify"))
    d.add_argument("--dry-run", action="store_true", help=t("cli.arg.backup.dry-run"))
    p.add_argument("--auto", action="store_true", help=argparse.SUPPRESS)  # a background run (--push or --drive)
    p.add_argument("--archive", help=t("cli.arg.backup.archive"))
    p.set_defaults(fn=cmd_backup, mutates=False)

    p = sub.add_parser("config", help=t("cli.cmd.config"))
    p.set_defaults(fn=cmd_config, mutates=False)

    p = sub.add_parser("ledger", help=t("cli.cmd.ledger"))
    p.add_argument("--all", action="store_true", help=t("cli.arg.ledger.all"))
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_ledger, mutates=False)

    p = sub.add_parser("show", help=t("cli.cmd.show"))
    p.add_argument("character")
    p.add_argument("--spec", action="store_true")
    p.set_defaults(fn=cmd_show, mutates=False)

    p = sub.add_parser("init", help=t("cli.cmd.init"))
    p.add_argument("--balance", type=int, default=5, help=t("cli.arg.init.balance"))
    p.set_defaults(fn=cmd_init, mutates=True)

    p = sub.add_parser("seed", help=t("cli.cmd.seed"))
    p.add_argument("--specs", metavar="SPEC_FILE", help=t("cli.arg.seed.specs"))
    p.add_argument("--ledger", metavar="SEED_JSON", help=t("cli.arg.seed.ledger"))
    p.add_argument("--portraits", action="store_true", help=t("cli.arg.seed.portraits"))
    p.add_argument("--only")
    p.add_argument("--ballot-dir", help=t("cli.arg.seed.ballot-dir"))
    p.add_argument("--review-dir", help=t("cli.arg.seed.review-dir"))
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_seed, mutates=True)

    _fill_help(ap)
    return ap


# The commands of the team (characters.py): a depot whose config has no `characters` answers them «no team configured».
TEAM_COMMANDS = (
    "round",
    "report",
    "payout",
    "fine",
    "refund",
    "forfeit",
    "brainstorm",
    "orders",
    "order",
    "tstack",
    "gender",
    "reflect",
    "ledger",
    "show",
    "seed",
)


def _depot_language(argv):
    """The parser's texts are made as it is built: the depot's language first, read from its config (--state, --set,
    $DEPOT2_CONFIG), so --help speaks it too. A config that does not load leaves $DEPOT2_LANG or en; the run then
    reports what is wrong with it.
    """
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--state", default=os.environ.get("DEPOT2_STATE", config.DEFAULT_STATE))
    pre.add_argument("--set", action="append", default=[])
    known, _ = pre.parse_known_args(argv)
    root = os.path.abspath(os.path.expanduser(known.state))
    with contextlib.suppress(Exception):
        i18n.configure()  # $DEPOT2_LANG or en, whatever an earlier run in this process chose
        config.load(root if os.path.isdir(root) else "/nonexistent", known.set, warn=None)


def said_after(write):
    """The one place every write command passes (main): `write()` runs with its stdout held, and what it said is
    printed once it is done — its transaction committed, the lock let go. A print error then (the reader gone: `| head
    -1` closed the pipe) never rolls the write back: the rest of the output goes nowhere. A write that fails (nothing
    written) still prints what it said before the error, as it always did.
    """
    held, out = io.StringIO(), sys.stdout
    try:
        with contextlib.redirect_stdout(held):
            return write()
    finally:
        print_held(held.getvalue(), out)


def print_held(text, out):
    """`text` on `out`, after the write; an error printing it is the reader's, never the write's: swallowed, and the
    stream pointed at /dev/null so that the exit's own flush says nothing either.
    """
    if not text:
        return
    try:
        out.write(text)
        out.flush()
    except OSError:  # BrokenPipeError, a full disk: the write is in already
        with contextlib.suppress(OSError, ValueError, AttributeError):  # a stream with no descriptor: nothing to point
            null = os.open(os.devnull, os.O_WRONLY)
            try:
                os.dup2(null, out.fileno())
            finally:
                os.close(null)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    _depot_language(argv)
    ap = build_parser()
    a, extra = ap.parse_known_args(argv)
    if extra:
        ap.error(_unrecognized(argv, extra))
    act = getattr(a, "action", None)
    if (
        a.cmd
        in ("stack", "ballots", "tstack", "tracks", "trains", "queues", "principles", "principle", "agents", "agent")
        and act not in (None, "show", "checks")
        and not (act == "next" and a.cmd not in ("agents", "agent"))
    ):
        a.mutates = True  # an action changes the file; printing it does not (`trains next` prints; `agents next` gives)
    if a.cmd == "merge" and (
        a.action in ("add", "move", "handoff", "resume", "drop", "rerun")
        or (a.action == "resolve" and getattr(a, "res_action", None) in ("add", "drop"))
    ):
        a.mutates = True  # `merge run` takes the state's lock for each write itself: it runs for hours
    state = State(a.state)
    state.by = a.cmd + (f" {act}" if isinstance(act, str) else "")  # what writes a text born in the depot
    if a.cmd not in ("seed", "init") and not os.path.isdir(state.root):
        print(t("cli.no_state", root=state.root), file=sys.stderr)
        return 1
    try:
        cfg = config.load(state.root, a.set) if os.path.isdir(state.root) else config.load("/nonexistent", a.set)
        state.configure_storage(cfg)
        if a.cmd in TEAM_COMMANDS:
            characters.require()
        waits = _migrate_first(state, cfg, a)
        if waits is not None:
            return waits
        _typed_keys(state, a)
        if a.mutates and not getattr(a, "dry_run", False):

            def write():
                with state.lock(database=False):
                    if a.cmd in ("init", "seed"):
                        state.repository.initialize()
                    with state.transaction():
                        return a.fn(state, cfg, a)

            return said_after(write)
        if a.cmd in (
            "board",
            "tracks",
            "trains",
            "stack",
            "car",
            "queues",
            "wishes",
            "think",
            "todo",
            "principles",
            "decisions",
            "ledger",
            "show",
            "texts",
            "exits",
        ):
            with state.snapshot():
                return a.fn(state, cfg, a)
        return a.fn(state, cfg, a)
    except (LedgerError, ValueError, LockBusy, sqlite3.Error, OSError) as e:
        print(t("cli.error", error=e), file=sys.stderr)
        return 1
    except FatalError as e:
        print(t("cli.fatal", error=e), file=sys.stderr)
        return 2
    finally:  # the state's backup: a local count or a stamp check, a detached run when due, one ⚠ line
        from .backup import after_command

        after_command(state, a)
