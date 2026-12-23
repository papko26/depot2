import hashlib
import http.client
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import helpers
from helpers import HERE
from test_board import ALL, GateBase

from depot2 import board as board_mod
from depot2 import characters, gates, i18n, rules, textsrc, webui
from depot2 import principles as principles_mod
from depot2.storage.texts import Texts, settings

NOW = "2015-11-12T12:00:00+02:00"
CYRILLIC = re.compile("[\u0400-\u04ff]")


def page_messages(html):
    """The page's messages, as the served page carries them in its #messages block."""
    m = re.search(r'<script type="application/json" id="messages">(.*?)</script>', html, re.DOTALL)
    return json.loads(m.group(1))


class Served:
    """A server on port 0 in a thread; get() returns (status, headers, body)."""

    def __init__(self, state, sets, **kw) -> None:
        kw.setdefault("follow_code", False)  # a server in a thread never re-executes the test run (ReexecTest does)
        self.srv = webui.Server(state, sets=sets, port=0, **kw)
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def request(self, method, path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        try:
            c.putrequest(method, path, skip_host=True)
            c.putheader("Host", host or "127.0.0.1:%d" % self.port)  # noqa: UP031
            c.endheaders()
            r = c.getresponse()
            return r.status, dict(r.getheaders()), r.read()
        finally:
            c.close()

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def json(self, path):
        code, _, body = self.get(path)
        return code, json.loads(body.decode("utf-8"))

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Peer:
    """A request as `Server.authorize` sees it, from any address: the one gate, asked without a socket."""

    def __init__(self, addr, host) -> None:
        self.client_address, self.headers, self.sent = (addr, 50000), {"Host": host}, []

    def send_json(self, code, data, allow=False):
        self.sent.append(code)


def tree_hash(root):
    out = {}
    for d, _, files in os.walk(root):
        for n in files:
            p = os.path.join(d, n)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = hashlib.sha256(f.read()).hexdigest()
    return out


class WebBase(GateBase):
    def setUp(self):
        super().setUp()
        self.scratch = tempfile.mkdtemp(prefix="team-web-scratch-")
        for d in ("briefs", "design", "notes", "drafts"):
            os.makedirs(os.path.join(self.scratch, d))
        self.web_brief = os.path.join(self.scratch, "briefs", "search.md")
        with open(self.web_brief, "w", encoding="utf-8") as f:
            f.write("# Поиск\n\n- **жирный** и `код`\n\n<script>alert(1)</script>\n")
        with open(os.path.join(self.scratch, "design", "sketch.md"), "w", encoding="utf-8") as f:
            f.write("# Эскиз\n")
        self.secret = os.path.join(self.scratch, "notes", "secret.md")
        with open(self.secret, "w") as f:
            f.write("the note outside the read dirs\n")
        os.symlink(self.secret, os.path.join(self.scratch, "briefs", "out.md"))
        self.team("stack", "add", "--title", "Поиск", "--brief", self.web_brief, "--size", "M")
        self.team("stack", "add", "--title", "Мысль")
        self.team("stack", "add", "--title", "Наружу", "--brief", os.path.join(self.scratch, "briefs", "out.md"))
        self.team("tracks", "add", "--title", "Поезд")
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон 0", "--brief", self.web_brief)
        self.team("tracks", "car", "add", "tr-0001", "--title", "вагон 1", "--after", "0")
        self.team(
            "trains", "add", "--name", "search", "--title", "Поиск-поезд", "--car", "tr-0001:0", "--car", "tr-0001:1"
        )
        self.team("tracks", "add", "--title", "хотелки")  # a wish is a bogie on a track of its own
        self.team("tracks", "car", "add", "tr-0002", "--title", "Хочу поиск", "--note", "поиск бы")
        self.team("stack", "start", "st-0001")
        self.sets = [
            "orders.results_dir=" + self.t.cfg["orders"]["results_dir"],
            "brainstorm.topics_dir=" + self.t.cfg["brainstorm"]["topics_dir"],
            *ALL[1::2],
        ]
        self.dirs = (os.path.join(self.scratch, "briefs"), os.path.join(self.scratch, "design"))
        self.web = Served(self.t.state, self.sets, read_dirs=self.dirs, doc_base=self.scratch, docs_base=self.scratch)
        # the briefs, documents and rules the view serves are texts of the database: `texts sync` brings them
        sync = [x for kv in self.sets for x in ("--set", kv)]
        self.team(*sync, "--set", "web.docs.dirs=" + json.dumps(list(self.dirs)), "texts", "sync")

    def tearDown(self):
        self.web.close()
        shutil.rmtree(self.scratch, ignore_errors=True)
        super().tearDown()


class WebTest(WebBase):
    def test_the_page(self):
        code, h, body = self.web.get("/")
        self.assertEqual(code, 200)
        self.assertTrue(h["Content-Type"].startswith("text/html"))
        html = body.decode("utf-8")
        self.assertIn("<title>depot2</title>", html)
        self.assertIn('data-tab="principles"', html)
        self.assertIn('id="view-principles"', html)
        for tab in ("tracks", "trains", "board", "merge", "agents", "principles", "queues", "rules"):
            self.assertIn('data-tab="%s"' % tab, html)  # noqa: UP031
            self.assertIn('id="view-%s"' % tab, html)  # noqa: UP031
        self.assertIn(
            'data-tab="board" aria-selected="false" data-t="tab.board">Board</button>\n    <button type="button" role="tab" '
            'data-tab="merge" aria-selected="false" data-t="tab.merge">Merge queue</button>\n    <button type="button" '
            'role="tab" data-tab="agents" aria-selected="false" data-t="tab.agents">Lines</button>',
            html,
        )
        for part in (
            '"/api/agents?all=1"',
            "function renderAgents()",
            "function renderBoard()",
            "function renderTrains()",
        ):
            self.assertIn(part, html)
        self.assertIn('data-tab="principles" aria-selected="false" data-t="tab.principles">', html)
        self.assertIn('data-tab="queues" aria-selected="false" data-t="tab.queues">', html)
        msgs = page_messages(html)  # the static texts filled from the catalog at load
        self.assertEqual(
            (
                msgs["tab.board"],
                msgs["tab.merge"],
                msgs["tab.agents"],
                msgs["tab.principles"],
                msgs["tab.queues"],
                msgs["tab.rules"],
            ),
            ("Доска", "Мердж-очередь", "Пути", "Решения и принципы", "Очереди", "Правила"),
        )
        self.assertIn(
            'data-tab="queues" aria-selected="false" data-t="tab.queues">Queues</button>\n    <button type="button" '
            'role="tab" data-tab="rules" aria-selected="false" data-t="tab.rules">Rules</button>',
            html,
        )
        for part in (
            'get("/api/artifacts")',
            'get("/api/rules")',
            '"/api/artifacts/" + enc(name)',
            "function renderRules()",
            "hlHtml(md(f.text))",
        ):
            self.assertIn(part, html)
        for part in ('id="pc-list"', 'id="dec-list"', '"/api/decisions"', '"/api/queue/"', 'data-side="dec"'):
            self.assertIn(part, html)
        self.assertNotIn('id="dec-q"', html)
        for part in (
            '<div class="find" role="search">',
            '<input type="search" id="q"',
            '<select id="sort"',
            "function hit(fields)",
            "function arrange(rows, sort)",
            '"q=" + enc(ui.q)',
            '"sort=" + enc(ui.sort)',
            '"<mark>"',
            'e.key === "/"',
            '["own", T("sort.own")]',
            '["match", T("sort.match")]',
            '["prio", T("sort.prio")]',
            '["new", T("sort.new")]',
            '["old", T("sort.old")]',
            '["stage", T("sort.stage")]',
            '["group", T("sort.group")]',
        ):
            self.assertIn(part, html)
        self.assertEqual(
            [msgs["sort." + k] for k in ("own", "match", "prio", "new", "old", "stage", "group")],
            [
                "обычный порядок",
                "по совпадению",
                "по приоритету",
                "сначала новые",
                "сначала старые",
                "по этапу",
                "по треку и поезду",
            ],
        )
        self.assertNotRegex(html, r"fetch\([^)]*method")  # nothing but GET
        self.assertIn('id="code"', html)  # the code that serves the page, in its header
        self.assertIn('"/api/tracks"', html)
        self.assertNotRegex(html, r"https?://(?!github\.com/)[a-z]")  # nothing from outside: no CDN, no font
        self.assertEqual((msgs["copy.name"], msgs["copy.done"]), ("копировать {name}", "скопировано"))
        for part in (
            '<symbol id="cp-i"',
            "function cp(name)",
            '<use href="#cp-i">',
            "'\" aria-label=\"' + label + '\" title=\"' + label",
            "navigator.clipboard.writeText",
            'execCommand("copy")',
            'T("copy.done")',
            '<div id="cp-tip" class="cp-tip" role="status" aria-live="polite">',
        ):
            self.assertIn(part, html)
        self.assertNotRegex(
            html, r"""\sstyle\s*=\s*["'\\]"""
        )  # the CSP: no style attribute in the markup nor in what the script writes
        click = html[html.index('document.addEventListener("click"') :]
        self.assertLess(
            click.index('e.target.closest("#panel [data-ref]")'), click.index('e.target.closest("#panel")) return;')
        )
        csp = h["Content-Security-Policy"]
        self.assertIn("default-src 'none'", csp)
        self.assertIn("script-src 'sha256-", csp)
        self.assertEqual(h["Cache-Control"], "no-store")

    def test_the_page_takes_its_texts_from_the_catalog(self):
        """The served page: <html lang> and the #messages block in the run's language (the catalogs' `web.` keys), no
        Russian outside that block, and the CSP hashes the one script that runs, not the data block.
        """
        _code, h, body = self.web.get("/")
        html = body.decode("utf-8")
        self.assertIn('<html lang="ru">', html)
        self.assertEqual(page_messages(html), i18n.web_messages("ru"))
        block = html[html.index('<script type="application/json" id="messages">') :]
        block = block[: block.index("</script>")]
        self.assertNotIn("<code>", block)  # every < of a message is \u003c in the block
        self.assertIn("\\u003ccode>depot2 decide\\u003c/code>", block)
        self.assertIn("<code>depot2 decide</code>", page_messages(html)["dec.note"])
        self.assertIsNone(CYRILLIC.search(html.replace(block, "")))
        main = html[html.index("<script>") + len("<script>") :]
        main = main[: main.index("</script>")]
        want = "'sha256-{}'".format(webui.base64.b64encode(hashlib.sha256(main.encode("utf-8")).digest()).decode())
        script_src = h["Content-Security-Policy"].split("script-src ")[1].split(";")[0]
        self.assertEqual(script_src, want)
        with open(webui.PAGE, encoding="utf-8") as f:
            en = webui.page_html(f.read(), "en")
        self.assertIn('<html lang="en">', en)
        self.assertEqual(page_messages(en)["tab.board"], "Board")
        self.assertIsNone(CYRILLIC.search(en))
        self.assertEqual(webui.csp_for(en), webui.csp_for(html))  # the messages change no hash

    def test_a_depot_without_a_team(self):
        """No `characters` in the config: every view still answers; the team's queues are empty, the who-list is `all`."""
        web = Served(
            self.t.state,
            [*self.sets, "characters=null"],
            read_dirs=self.dirs,
            doc_base=self.scratch,
            docs_base=self.scratch,
        )
        try:
            for p in [
                "/",
                "/api/meta",
                "/api/board",
                "/api/board?all=1",
                "/api/trains",
                "/api/tracks",
                "/api/stack",
                "/api/merge",
                "/api/merge/report",
                "/api/car/st-0001",
                "/api/car/tr-0001%3A1",
                "/api/principles",
                "/api/decisions",
                "/api/agents?all=1",
            ] + [f"/api/queue/{n}{a}" for n, _, _ in webui.QUEUES for a in ("", "?all=1")]:
                code, _, body = web.get(p)
                self.assertEqual(code, 200, (p, body[:300]))
            self.assertEqual(characters.IDS, [])
            _, m = web.json("/api/meta")
            q = {x["name"]: x for x in m["queues"]}
            for name in ("tstack", "orders", "brainstorms"):
                self.assertEqual(q[name]["labels"]["who"], {"all": "все"}, name)
            _, ts = web.json("/api/queue/tstack")
            self.assertEqual((ts["in_slots"], ts["queue"]), ([], []))
        finally:
            web.close()
            characters.configure(helpers.TEAM)

    def test_every_api_answer_is_its_json_command(self):
        pairs = [
            ("/api/board", ["board", "--json"]),
            ("/api/board?view=stack", ["board", "--view", "stack", "--json"]),
            ("/api/board?all=1", ["board", "--all", "--json"]),
            ("/api/trains", ["trains", "--json"]),
            ("/api/train/search", ["train", "search", "--json"]),
            ("/api/tracks", ["tracks", "--json"]),
            ("/api/track/tr-0001", ["track", "tr-0001", "--json"]),
            ("/api/stack", ["stack", "--json"]),
            ("/api/merge", ["merge", "--json"]),
            ("/api/principles", ["principles", "--json"]),
            ("/api/principles?all=1", ["principles", "--all", "--json"]),
            ("/api/queues", ["queues", "--json"]),
        ]
        for ref in ("st-0001", "st-0002", "tr-0001:0", "tr-0001:1", "tr-0002:0"):
            pairs.append(("/api/car/" + ref.replace(":", "%3A"), ["car", "show", ref, "--json"]))
        self.team(
            "principles",
            "add",
            "--section",
            "основа",
            "--title",
            "Проба",
            "--text",
            "тело",
            "--check",
            "yes",
            "--sub",
            "**Третья проверка.** рамка",
            "--sub",
            "пункт",
        )
        self.team("principles", "add", "--section", "работа", "--title", "Снятый", "--words", "так")
        self.team("principles", "drop", "pc-0002", "--reason", "проба")
        with (
            mock.patch.object(board_mod, "now_iso", lambda: NOW),
            mock.patch.object(principles_mod, "now_iso", lambda: NOW),
        ):
            for path, argv in pairs:
                code, got = self.web.json(path)
                self.assertEqual(code, 200, (path, got))
                rc, out, err = self.team(*argv)
                self.assertEqual(rc, 0, err)
                self.assertEqual(got, json.loads(out), path)
        _, tr = self.web.json("/api/trains")
        t = tr["trains"][0]
        self.assertEqual(
            (t["name"], t["state_ru"], t["start_ru"]), ("search", "дизайн", "сразу")
        )  # as `trains --md` says
        self.assertEqual(sorted(t["effort"]), ["expected", "spent", "text", "unpriced"])
        self.assertEqual(sorted(tr["effort"]), ["done", "live", "note"])
        self.assertEqual(
            [(c["ref"], c["track"], c["status_ru"]) for c in t["cars"]],
            [("tr-0001:0", "tr-0001", "готов"), ("tr-0001:1", "tr-0001", "ждёт: 0 (ждёт)")],
        )
        self.assertEqual(sorted(t["cars"][0]["effort"]), ["expected", "spent", "text"])
        _, tk = self.web.json("/api/tracks")
        self.assertEqual(
            [(c["ref"], c["train"]) for c in tk["tracks"][0]["cars"]],
            [("tr-0001:0", "search"), ("tr-0001:1", "search")],
        )
        _, car = self.web.json("/api/car/st-0001")
        self.assertEqual(car["records"]["object"]["id"], "st-0001")
        self.assertIsNone(car["records"]["car"])

    def fill_queues(self):
        """One of every queue, open and closed: ballots, the team stack, orders, brainstorms, decisions."""
        from depot2.extras import Brainstorms, Orders
        from depot2.stack import Ballots

        for argv in (
            ("tstack", "add", "--kind", "discuss", "--title", "Обсудить поиск"),
            ("decide", "all", "--text", "Первое: вагон tr-0001:0 и #301"),
            ("decide", "all", "--text", "Второе: поиск по dec-000001"),
        ):
            rc, _, err = self.team(*argv)
            self.assertEqual(rc, 0, (argv, err))
        bq = Ballots(self.t.state)
        bq.add({"id": "2015-11-19-discuss", "kind": "discuss", "finished": NOW}, ["Q1", "Q2"], "Тема")
        bq.add({"id": "2015-11-18-ballot", "kind": "ballot", "finished": NOW}, ["B1"], "Старая")
        bq.close("2015-11-18-ballot", "answered")
        Orders(self.t.state).add(
            "ord-0001", "queued", character="builder", round="r1", command="node tools/catalog/import.mjs"
        )
        Orders(self.t.state).add("ord-0002", "settled", character="painter", round="r1", command="node tools/x.mjs")
        Brainstorms(self.t.state).add("bs-0001", "approved", initiator="counter", round="r1", topic="Тема")

    def test_the_decisions_and_the_queues_are_their_json_commands(self):
        self.fill_queues()
        pairs = [
            ("/api/decisions", ["decisions", "--json"]),
            (
                "/api/decisions?q=%D0%9F%D0%9E%D0%98%D0%A1%D0%9A&limit=1",
                ["decisions", "--grep", "ПОИСК", "--limit", "1", "--json"],
            ),
            ("/api/decisions?limit=0", ["decisions", "--limit", "0", "--json"]),
            ("/api/queue/tstack", ["tstack", "--json"]),
        ]
        for name, argv in (("ballots", ["ballots"]), ("orders", ["orders"]), ("brainstorms", ["brainstorm", "list"])):
            pairs += [
                ("/api/queue/" + name, [*argv, "--json"]),
                (f"/api/queue/{name}?all=1", [*argv, "--all", "--json"]),
            ]
        for path, argv in pairs:
            code, got = self.web.json(path)
            self.assertEqual(code, 200, (path, got))
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
            self.assertEqual(got, json.loads(out), path)
        _, d = self.web.json("/api/decisions")
        self.assertEqual([r["id"] for r in d["decisions"]], ["dec-000002", "dec-000001"])  # newest first
        self.assertEqual(
            (d["decisions"][1]["links"]["cars"], d["decisions"][1]["links"]["prs"]), (["tr-0001:0"], [301])
        )
        _, d = self.web.json("/api/decisions?q=%D0%BF%D0%BE%D0%B8%D1%81%D0%BA")
        self.assertEqual(
            ([r["id"] for r in d["decisions"]], d["found"], d["total"], d["grep"]), (["dec-000002"], 1, 2, "поиск")
        )
        for gone in ("todo", "think", "wishes"):  # the queues of before are tracks now
            self.assertEqual(self.web.json("/api/queue/" + gone)[0], 404, gone)
        self.assertEqual([e["round"] for e in self.web.json("/api/queue/ballots")[1]], ["2015-11-19-discuss"])
        self.assertEqual([e["id"] for e in self.web.json("/api/queue/orders")[1]], ["ord-0001"])
        self.assertEqual(self.web.json("/api/queue/tstack")[1]["queue"][0]["title"], "Обсудить поиск")
        _, m = self.web.json("/api/meta")
        self.assertEqual([q["name"] for q in m["queues"]], [n for n, _, _ in webui.QUEUES])
        self.assertEqual([q["name"] for q in m["queues"]], ["ballots", "tstack", "orders", "brainstorms"])
        q = {x["name"]: x for x in m["queues"]}
        self.assertEqual(
            (q["ballots"]["title"], q["ballots"]["command"], q["ballots"]["open"]),
            ("Бюллетени", "depot2 ballots", ["waiting", "presenting"]),
        )
        self.assertEqual(
            (q["brainstorms"]["command"], q["orders"]["open"], q["tstack"]["open"]),
            ("depot2 brainstorm list", ["queued", "done"], []),
        )
        self.assertEqual(
            (q["ballots"]["status_ru"]["presenting"], q["tstack"]["labels"]["who"]["all"], m["priority"]["max"]),
            ("показываю", "все", 10),
        )
        for name in q:  # every queue's open statuses have their names
            self.assertTrue(set(q[name]["open"]) <= set(q[name]["status_ru"]), name)

    def test_returns_and_claims_show_with_their_labels(self):
        """Car 3's fields: in the API as `car show --json` and `board --json` have them; the page labels them."""
        html = self.web.get("/")[2].decode("utf-8")
        for label in (
            "Брак и рекламации",
            "Брак: возвратов в сборку",
            "Рекламации (дефект на проде)",
            "Чинит рекламации",
            "брак: возврат в сборку",
            "виновник не найден",
            '"returns", "claims", "claim_links", "kind"',
        ):
            self.assertIn(label, html)
        self.team("stack", "set", "st-0001", "--pr", "301")
        self.assertEqual(self.team("stack", "post", "st-0001", "--force", "--why", "тест")[0], 0)
        self.assertEqual(self.team("stack", "start", "st-0001", "--reason", "доработать")[0], 0)
        rc, _out, err = self.team("repair", "add", "--of", "st-0002", "--force", "--why", "на проде дефект")
        self.assertEqual(rc, 0, err)
        _, car = self.web.json("/api/car/st-0001")
        self.assertEqual((car["returns"], car["claims"]), (1, 0))
        self.assertTrue([r for r in car["stages"] if r.get("return")])
        _, car = self.web.json("/api/car/st-0002")
        self.assertEqual((car["claims"], car["claim_links"][0]["repair"]), (1, "st-0004"))
        _, rep = self.web.json("/api/car/st-0004")
        self.assertEqual((rep["repair"], rep["records"]["object"]["kind"]), ({"of": "st-0002", "bug": None}, "repair"))
        _, b = self.web.json("/api/board")
        items = {i["ref"]: i for c in b["columns"] for i in c["items"]}
        self.assertEqual(
            (items["st-0001"]["returns"], items["st-0002"]["claims"], items["st-0004"]["repair"]["of"]),
            (1, 1, "st-0002"),
        )

    def test_a_moved_car_by_its_old_ref(self):
        html = self.web.get("/")[2].decode("utf-8")
        for label in (
            "перенесены отсюда: ",
            "старый номер: вагон перенесён, теперь ",
            '[T("panel.moved"), ',
            '"moved_from", "priority"]',
        ):
            self.assertIn(label, html)
        rc, _out, err = self.team("tracks", "car", "move", "tr-0001:1", "--n", "5", "--why", "номер")
        self.assertEqual(rc, 0, err)
        _, t = self.web.json("/api/track/tr-0001")
        p = t["moved_out"][0]
        self.assertEqual((p["n"], p["to"], p["now"], p["why"]), ("1", "tr-0001:5", "tr-0001:5", "номер"))
        _, car = self.web.json("/api/car/tr-0001:1")
        self.assertEqual((car["ref"], car["car"]), ("tr-0001:1", "tr-0001:5"))
        self.assertEqual(car["records"]["car"]["moved_from"][0]["from"], "tr-0001:1")
        _, trains = self.web.json("/api/trains")
        self.assertEqual(next(tn["cars"] for tn in trains["trains"] if tn["name"] == "search")[1]["ref"], "tr-0001:5")

    def test_a_closed_track_is_out_of_the_list_unless_asked_for(self):
        html = self.web.get("/")[2].decode("utf-8")
        for part in (
            "closed = kept.filter((v) => v.x.closed && (ui.all || find.on))",
            'data-key="__tracksClosed"',
            'T("tracks.closed_group", { n: closed.length })',
            'T("track.closed")',
            'T("top.all_tracks")',
            "live = kept.filter((v) => !v.x.done && !v.x.closed)",
        ):
            self.assertIn(part, html)
        msgs = page_messages(html)
        self.assertEqual((msgs["tracks.closed_group"], msgs["track.closed"]), ("Закрытые треки ({n})", "закрыт"))
        self.assertEqual(self.team("tracks", "car", "set", "tr-0002:0", "--status", "dropped")[0], 0)
        rc, _out, err = self.team("tracks", "close", "tr-0002", "--why", "тест")
        self.assertEqual(rc, 0, err)
        _, tj = self.web.json("/api/tracks")
        self.assertEqual(
            [(x["id"], (x["closed"] or {}).get("why")) for x in tj["tracks"]], [("tr-0001", None), ("tr-0002", "тест")]
        )
        _, one = self.web.json("/api/track/tr-0002")
        self.assertRegex(one["status_ru"], r"^закрыт \d{4}-\d{2}-\d{2}: тест$")

    def test_the_agents_are_their_json_command_and_never_booked_here(self):
        fx = os.path.join(HERE, "transcripts", "-work-depot", "sess-0001", "subagents")
        live, done = (os.path.join(self.scratch, n + ".jsonl") for n in ("live", "done"))
        shutil.copy(os.path.join(fx, "agent-b1e2d3c4f5a6b7c80.jsonl"), live)
        shutil.copy(os.path.join(fx, "agent-a0f1c2d3e4b5a6978.jsonl"), done)
        for ref, aid, path in (("tr-0001:0", "b1e2d3c4f5a6b7c80", live), ("tr-0001:1", "a0f1c2d3e4b5a6978", done)):
            rc, out, err = self.team(
                "agents", "start", ref, "--role", "sketch", "--usage", "0.5", "--force", "--why", "проба"
            )
            self.assertEqual(rc, 0, err)
            rc, _, err = self.team("agents", "attach", out.splitlines()[0], aid, "--transcript", path)
            self.assertEqual(rc, 0, err)
        shutil.copy(
            os.path.join(fx, "agent-a0f1c2d3e4b5a6978.meta.json"), done[: -len(".jsonl")] + ".meta.json"
        )  # done now
        before = tree_hash(self.t.dir)
        code, got = self.web.json("/api/agents?all=1")
        self.assertEqual(code, 200, got)
        self.assertEqual(
            [(a["id"], a["state"], a["live"]) for a in got["agents"]],
            [("ag-0001", "silent", True), ("ag-0002", "finished", False)],
        )
        self.assertEqual(got["agents"][1]["spent_mtok"], 0.1525)
        self.assertNotIn("booked", got["agents"][1])
        self.assertEqual(
            [(a["id"], a["unsettled"]) for a in self.web.json("/api/agents")[1]["agents"]],
            [("ag-0001", False), ("ag-0002", True)],
        )  # over, not settled: shown until it is
        self.assertEqual(tree_hash(self.t.dir), before)  # nothing booked, nothing written
        self.team("agents")  # a reading books nothing either
        self.assertEqual(tree_hash(self.t.dir), before)
        self.team("agents", "settle")  # the tool books it
        from depot2 import agents as agents_mod
        from depot2 import agentstables

        with (
            mock.patch.object(agents_mod, "now_iso", lambda: NOW),
            mock.patch.object(agentstables, "now_iso", lambda: NOW),
        ):
            for path, argv in (
                ("/api/agents", ["agents", "--json"]),
                ("/api/agents?all=1", ["agents", "--all", "--json"]),
            ):
                code, got = self.web.json(path)
                rc, out, err = self.team(*argv)
                self.assertEqual(rc, 0, err)
                self.assertEqual(got, json.loads(out), path)
        self.assertEqual(got["agents"][1]["booked"]["mtok"], 0.1525)
        # a spend and a context go out with their texts (the page writes them as they come, effort.fmt and ctx_text)
        from depot2 import effort

        a = got["agents"][1]
        self.assertEqual(
            (a["spent_text"], a["booked_text"], a["unbooked_text"], a["by_car_text"]),
            (
                effort.fmt(0.1525, self.t.cfg),
                effort.fmt(0.1525, self.t.cfg),
                "0%UW (0 MTok)",  # all booked
                {"tr-0001:1": effort.fmt(0.1525, self.t.cfg)},
            ),
        )
        self.assertEqual(
            (a["ctx_text"], a["ctx_max_text"]), (agents_mod.ctx_text(a["ctx"]), agents_mod.ctx_text(a["ctx_max"]))
        )

    def test_a_car_from_a_queue_of_before_and_where_the_entry_went(self):
        from test_queues import at_schema, entry, old_queue

        html = self.web.get("/")[2].decode("utf-8")
        for label in (
            '[T("panel.from"), ',
            '"Пришёл из"',
            "esc(j.status_ru || j.status)",
            "esc(p.e.status_ru || p.e.status)",
        ):
            self.assertIn(label, html)
        self.assertNotIn("taken_to", html)
        old_queue(self.t.state, "wishes", [entry("wl-0001", "waiting", title="из очереди в трек", area="tools")])
        at_schema(self.t.state, 5)
        self.assertEqual(self.web.json("/api/tracks")[0], 503)  # the view waits for the migration, writes nothing
        self.assertEqual(self.team("tracks")[0], 1)  # so does a reading
        rc, _out, err = self.team("agents", "settle")  # a command that writes migrates first
        self.assertEqual(rc, 0, err)
        self.assertIn("схема 5 → 6", err)
        _, car = self.web.json("/api/car/tr-0003%3A1")
        self.assertEqual(
            [(x["ref"], x["kind_ru"], x["title"], x["status_ru"]) for x in car["from"]],
            [("wl-0001", "хотелка", "из очереди в трек", "перенесён в tr-0003:1")],
        )
        self.assertEqual((car["kind"], car["status"], car["status_ru"]), ("car", "waiting", "ждёт"))
        code, j = self.web.json("/api/car/wl-0001")  # an id of the queues of before is no car
        self.assertEqual(code, 404)
        self.assertIn("вагон — это st-NNNN или tr-NNNN:N", j["error"])
        _, meta = self.web.json("/api/meta")
        self.assertEqual(
            next(q for q in meta["queues"] if q["name"] == "ballots")["labels"]["kind"]["discuss"],
            "обсуждение с командой",
        )

    def fill_merge(self):
        """A merge queue of every kind (made up): two merged ones (the second with the plugin's lines), one riding (merged,
        its deploy on the way), one stopped at CI, one waiting; one dropped before its merge, one dropped after it.
        """
        from depot2 import merge

        q = merge.MergeQueue(self.t.state)

        def put(n, status, **kw):
            e = dict(
                {
                    "id": q.new_id(),
                    "pr": n,
                    "title": "PR %d" % n,  # noqa: UP031
                    "branch": "feat-%d" % n,  # noqa: UP031
                    "worktree": "/nowhere",
                    "st": None,
                    "car": None,
                    "status": status,
                    "word": "%d — merge it" % n,  # noqa: UP031
                    "added": NOW,
                    "step": None,
                    "log": ["2015-11-12T11:00:00 added"],
                },
                **kw,
            )
            q.data["entries"].append(e)
            return e

        put(
            401,
            "merged",
            merged={"sha": "a" * 40, "ts": "2015-11-12T10:00:00+02:00"},
            deploy={"run": 7, "conclusion": "success", "deploy_job": "success", "site": "200"},
            smoke={"ok": True, "summary": "checks 3/3 ok"},
        )
        put(
            402,
            "merged",
            merged={"sha": "b" * 40, "ts": "2015-11-12T11:00:00+02:00"},
            smoke={"ok": None, "summary": "off"},
            usage={"lines": ["release notes: 3 lines", "  index size  12.4 MB  "], "plugins": [], "ts": NOW},
        )
        put(403, "dropped", dropped={"reason": "not needed", "ts": NOW})
        put(
            404,
            "riding",
            step="deploy",
            step_since=NOW,
            head="c" * 40,
            car="tr-0001:0",
            merged={"sha": "d" * 40, "ts": NOW},
        )
        put(405, "stopped", stop={"step": "ci", "ts": NOW, "reason": "CI failed: test_dates"}, st="st-0002")
        put(406, "waiting", word="406: «yes», as said")
        put(
            407,
            "dropped",
            merged={"sha": "e" * 40, "ts": NOW},
            dropped={"reason": "its deploy rides with the next", "ts": NOW},
        )  # merged, then dropped
        q.save("test", "mq-0001")

    def test_the_merge_queue_tab_is_its_json_commands(self):
        """The tab's data: `merge --json` (the open entries in their order, the runner, the last merge) and `merge report
        --json --last N` (the last merges with the project's after_merge lines, as written); its words in /api/meta.
        """
        self.fill_merge()
        for path, argv in (
            ("/api/merge", ["merge", "--json"]),
            ("/api/merge/report", ["merge", "report", "--json"]),
            ("/api/merge/report?last=10", ["merge", "report", "--last", "10", "--json"]),
            ("/api/merge/report?last=2", ["merge", "report", "--last", "2", "--json"]),
        ):
            code, got = self.web.json(path)
            self.assertEqual(code, 200, (path, got))
            rc, out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
            self.assertEqual(got, json.loads(out), path)
        _, j = self.web.json("/api/merge")
        self.assertEqual(
            [(e["pr"], e["status"], e["status_ru"]) for e in j["entries"]],
            [(404, "riding", "едет"), (405, "stopped", "остановлен"), (406, "waiting", "ждёт")],
        )
        self.assertEqual((j["runner_pid"], j["runner_idle"]), (None, {"open": 3, "stopped": 405}))
        self.assertEqual((j["last_merged"]["pr"], j["last_merged"]["ts"]), (404, NOW))  # the newest merge, its time
        self.assertEqual(j["entries"][2]["word"], "406: «yes», as said")  # verbatim
        _, rep = self.web.json("/api/merge/report?last=10")
        self.assertEqual(
            [e["pr"] for e in rep], [401, 402, 404]
        )  # merged, in the queue's order (404 rides on: its deploy)
        # (407, merged and then dropped, is not among them, as in `merge report`)
        self.assertEqual(
            rep[1]["usage"]["lines"], ["release notes: 3 lines", "  index size  12.4 MB  "]
        )  # as the hook wrote them
        self.assertEqual([e["pr"] for e in self.web.json("/api/merge/report")[1]], [404])  # one, as the command
        rc, md, err = self.team("merge", "report", "--last", "10")  # the Markdown report: the same merges
        self.assertEqual(rc, 0, err)
        self.assertEqual(re.findall(r"^#(\d+) PR \d+ — смерджен", md, re.MULTILINE), ["401", "402", "404"])
        self.assertNotIn("#407", md)
        _, m = self.web.json("/api/meta")
        mm = m["merge"]
        self.assertEqual(mm["steps"], ["sync", "ci", "merge", "deploy", "smoke", "usage"])
        self.assertEqual(
            (mm["step_ru"]["ci"], mm["status_ru"]["stopped"], mm["smoke_ru"]["skipped"]),
            ("CI на голове и пробе", "остановлен", "пропущен"),
        )
        self.assertTrue(mm["means"].startswith("PR по слову владельца"))
        html = self.web.get("/")[2].decode("utf-8")
        for part in (
            'id="view-merge"',
            '"/api/merge/report?last=" + MERGES_SHOWN',
            "const MERGES_SHOWN = 10;",
            "function renderMerge()",
            'T("mq.todo", { pr: esc(e.pr) })',
            'if (j.runner_pid) return T("mq.runner_rides");',
            'lines.map((x) => "<li>" + hl(x)',
            'data-go="merge" data-mq="',
            "if (d.mq) { showEntry(d.mq); return; }",
            ".mcard[data-ref]",
            "if (it.merge && !mqRef.has(it.merge)) mqRef.set(it.merge, it.ref);",
            "(x.h || esc(x.t))",
        ):
            self.assertIn(part, html)
        self.assertNotIn("runner_pid +", html)  # the runner's pid is never shown, only whether it rides
        msgs = page_messages(html)
        self.assertIn("<code>depot2 merge resume {pr}</code>", msgs["mq.todo"])
        self.assertIn("<code>depot2 merge drop {pr} --reason …</code>", msgs["mq.todo"])
        self.assertNotIn("{pid}", msgs["mq.runner_rides"] + msgs["mq.runner_idle"] + msgs["mq.runner_empty"])
        self.assertEqual(msgs["tab.merge"], "Мердж-очередь")

    def test_not_found_and_only_get(self):
        for path in (
            "/api/car/st-0999",
            "/api/car/tr-0001:9",
            "/api/car/zz",
            "/api/car/..%2F..%2Fetc",
            "/api/train/tr-0009",
            "/api/train/x",
            "/api/train/Search",
            "/api/track/tr-0009",
            "/api/track/search",
            "/api/nope",
            "/nope",
            "/api/board?view=zz",
            "/api/queue/nope",
            "/api/queue/..%2Fstack",
            "/api/queue/stack",
            "/api/queue",
            "/api/queue/trains",
            "/api/decisions?limit=x",
            "/api/decisions?limit=-1",
            "/api/merge/report?last=0",
            "/api/merge/report?last=x",
            "/api/merge/report?last=-2",
            "/api/merge/nope",
            "/api/merge/report/1",
        ):
            code, j = self.web.json(path)
            self.assertEqual(code, 404, path)
            self.assertIn("error", j)
        for m in ("POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
            code, h, _ = self.web.request(m, "/api/board")
            self.assertEqual(code, 405, m)
            if m != "HEAD":
                self.assertEqual(h.get("Allow"), "GET")

    def test_the_brief_and_the_paths(self):
        code, j = self.web.json("/api/brief/st-0001")
        self.assertEqual(code, 200, j)
        self.assertEqual((j["path"], j["cut"]), (self.web_brief, False))
        self.assertEqual(j["version"], 1)  # from the database: its version, when and by whom
        self.assertTrue(j["at"] and j["by"])
        self.assertIn("<script>alert(1)</script>", j["text"])  # as text: the page escapes it
        self.assertEqual(self.web.json("/api/brief/tr-0001%3A0")[0], 200)
        self.assertEqual(self.web.json("/api/brief/st-0002")[0], 404)  # no brief
        code, j = self.web.json("/api/brief/st-0003")  # its brief is a link out of the read dirs
        self.assertEqual(code, 404)
        self.assertNotIn("the note outside", json.dumps(j))
        self.assertEqual(
            self.web.json("/api/doc?path=design/sketch.md"),
            (200, {"path": "design/sketch.md", "text": "# Эскиз\n", "cut": False}),
        )
        refused = [
            "../briefs/search.md",
            "briefs/../notes/secret.md",
            "notes/secret.md",
            "drafts/x.md",
            self.secret,
            "%2F" + self.secret.lstrip("/"),
            "~/x.md",
            "briefs/out.md",
            "briefs",
            "briefs/search.txt",
            "briefs//search.md",
            "briefs/./search.md",
            "briefs%5Csearch.md",
            "",
            "briefs/search.md%00",
        ]
        for rel in refused:
            code, j = self.web.json("/api/doc?path=" + rel)
            self.assertEqual(code, 404, rel)
            self.assertNotIn("the note outside", json.dumps(j))
        self.assertEqual(self.web.json("/api/doc?path=briefs/search.md")[0], 200)

    def test_a_doc_without_its_text_says_why_and_waits_for_the_migration(self):
        """/api/doc reads the database alone; with no text there it says why by the one rule (file_text, asked only
        then): no file (no promise of `texts sync`), a file no sync brought yet (the command), a file that is no text (it
        stays a file). A database of storage schema 4 (each version its own body) waits for migrate: 503, as every
        reading, never an error of a table it lacks.
        """
        design = os.path.join(self.scratch, "design")
        with open(os.path.join(design, "new.md"), "w", encoding="utf-8") as f:
            f.write("# Новое\n")
        with open(os.path.join(design, "pic.md"), "wb") as f:
            f.write(b"\xff\xfe\0")
        for name, said in (("gone.md", "нет такого файла"), ("new.md", "texts sync"), ("pic.md", "остаётся файлом")):
            code, j = self.web.json("/api/doc?path=design/" + name)
            self.assertEqual(code, 404, name)
            self.assertIn(said, j["error"], name)
            if name != "new.md":
                self.assertNotIn("texts sync", j["error"], name)
        import contextlib
        import sqlite3

        with contextlib.closing(sqlite3.connect(self.t.state.database_path)) as db, db:
            db.executescript(
                "DROP VIEW search_rows; DROP TABLE text_chunks; DROP TABLE text_versions; DROP TABLE text_bodies; "
                "CREATE TABLE text_versions (text_id INTEGER NOT NULL, version INTEGER NOT NULL, sha256 TEXT NOT NULL, "
                "bytes INTEGER NOT NULL, at TEXT NOT NULL, by TEXT NOT NULL, why TEXT, body TEXT NOT NULL, "
                "PRIMARY KEY(text_id, version)); PRAGMA user_version=4;"
            )
        for path in ("/api/doc?path=design/sketch.md", "/api/doc?path=design/gone.md", "/api/tracks"):
            code, j = self.web.json(path)
            self.assertEqual(code, 503, path)
            self.assertTrue(j["migrate"] and j["retry"], path)
        self.assertEqual(self.web.json("/api/meta")[0], 200)

    def sync(self):
        sets = [x for kv in self.sets for x in ("--set", kv)]
        return self.team(*sets, "--set", "web.docs.dirs=" + json.dumps(list(self.dirs)), "texts", "sync")

    def test_the_web_and_the_sync_take_the_same_documents(self):
        """One rule of what below web.docs.dirs is a document (textsrc.document): `texts sync` brings exactly what
        /api/doc serves. Behind a link to a folder inside the dirs: both (a link back up its own way is a loop: neither);
        a dot-folder, node_modules, a dot-name, a link out of the dirs: neither, and no promise of `texts sync`.
        """
        design = os.path.join(self.scratch, "design")
        for rel in ("sub/c.md", ".hidden/a.md", "node_modules/b.md", ".d.md"):
            os.makedirs(os.path.dirname(os.path.join(design, rel)), exist_ok=True)
            with open(os.path.join(design, rel), "w", encoding="utf-8") as f:
                f.write("# %s\n" % rel)  # noqa: UP031
        os.symlink(os.path.join(design, "sub"), os.path.join(design, "linked"))
        os.symlink(design, os.path.join(design, "loop"))
        os.symlink(os.path.join(self.scratch, "notes"), os.path.join(design, "out"))
        self.sync()
        keys = {h["key"] for h in Texts(self.t.state.repository).listing("doc")}
        for rel, doc in (
            ("sub/c.md", True),
            ("linked/c.md", True),
            (".hidden/a.md", False),
            ("node_modules/b.md", False),
            (".d.md", False),
            ("loop/sub/c.md", False),
            ("out/secret.md", False),
        ):
            code, j = self.web.json("/api/doc?path=design/" + rel)
            self.assertEqual((code, os.path.join(design, rel) in keys), (200 if doc else 404, doc), rel)
            self.assertNotIn("texts sync", json.dumps(j, ensure_ascii=False), rel)
        self.assertEqual(self.web.json("/api/doc?path=design/linked/c.md")[1]["text"], "# sub/c.md\n")

    def test_a_path_with_no_text_says_why_in_the_same_words_everywhere(self):
        """A brief, a rule, a document and the table of defects whose text the database does not hold say why in one
        set of words (textsrc.not_imported): no file; a file that is no text; a file no sync brought yet.
        """
        design = os.path.join(self.scratch, "design")
        names = {"gone.md": None, "pic.md": b"\xff\xfe\0", "new.md": b"# new\n"}
        refs = {}
        for name in names:  # the records name them before there is a file: nothing is brought
            path = os.path.join(design, name)
            self.team("stack", "add", "--title", name, "--brief", path)
            refs[name] = self.stk().objects()[-1]["id"]
        for name, data in names.items():
            if data is not None:
                with open(os.path.join(design, name), "wb") as f:
                    f.write(data)
        cfg = self.web.srv.cfg()
        for name in names:
            path = os.path.join(design, name)
            words = textsrc.not_imported(path, settings(cfg)[0])
            said = {
                "doc": self.web.json("/api/doc?path=design/" + name)[1]["error"],
                "brief": self.web.json("/api/brief/" + refs[name])[1]["error"],
                "gate": gates.dor_unmet(self.stk(), None, obj={"id": "x", "brief": path})[0],
                "rule": rules.listing(self.t.state, dict(cfg, rules={"files": [path]}), self.dirs, self.scratch)[
                    "files"
                ][0]["why"],
            }
            self.assertEqual(said, dict.fromkeys(said, words), name)
            self.assertEqual("texts sync" in words, name == "new.md", name)
            if name != "new.md":  # `repair add` meets the table first: a file that is a text is taken
                rc, _, err = self.team("--set", "repair.bugs=" + path, "repair", "add", "--of", "t1_q1")
                self.assertEqual(rc, 1)
                self.assertIn(i18n.t("claims.no_bugs", why=words), err)

    def test_loopback_only(self):
        self.assertEqual(self.web.srv.server_address[0], "127.0.0.1")
        for host in ("0.0.0.0", "", "192.168.1.10", "::"):
            with self.assertRaises(ValueError):
                webui.Server(self.t.state, port=0, host=host)
        code, _, body = self.web.get("/api/board", host="evil.example:%d" % self.web.port)  # DNS rebinding  # noqa: UP031
        self.assertEqual(code, 403)
        self.assertNotIn(b"columns", body)
        self.assertEqual(self.web.get("/api/meta", host="localhost:%d" % self.web.port)[0], 200)  # noqa: UP031
        ip = outside_ip()
        if ip:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(2)
            try:
                with self.assertRaises(OSError):
                    s.connect((ip, self.web.port))
            finally:
                s.close()

    def test_nothing_written_nothing_run(self):
        self.fill_queues()
        self.fill_merge()
        before = tree_hash(self.t.dir)
        runs = []

        def no_popen(*a, **kw):
            runs.append(a)
            raise AssertionError(f"a handler ran a command: {a!r}")

        paths = [
            "/",
            "/api/meta",
            "/api/board",
            "/api/board?all=1",
            "/api/board?view=stack",
            "/api/trains",
            "/api/train/search",
            "/api/tracks",
            "/api/track/tr-0001",
            "/api/stack",
            "/api/merge",
            "/api/merge/report",
            "/api/merge/report?last=5",
            "/api/car/st-0001",
            "/api/car/tr-0001%3A1",
            "/api/car/tr-0002%3A0",
            "/api/brief/st-0001",
            "/api/doc?path=design/sketch.md",
            "/api/decisions",
            "/api/decisions?q=x&limit=1",
            "/api/agents",
            "/api/agents?all=1",
            "/api/queues",
        ] + ["/api/queue/%s%s" % (n, a) for n, _, _ in webui.QUEUES for a in ("", "?all=1")]  # noqa: UP031
        with mock.patch.object(subprocess, "Popen", no_popen), mock.patch.object(os, "system", no_popen):
            for p in paths:
                self.assertEqual(self.web.get(p)[0], 200, p)
        self.assertEqual(runs, [])
        self.assertEqual(tree_hash(self.t.dir), before)

    def files_and_rules(self, art):
        """A server and the CLI's --set args with the cars' files at `art` and three rules: a brief, a design note (both
        inside web.docs.dirs) and the private note (outside).
        """
        rules = [self.web_brief, self.secret, os.path.join(self.scratch, "design", "sketch.md")]
        sets = ["artifacts.dir=" + art, "rules.files=" + json.dumps(rules)]
        web = Served(self.t.state, self.sets + sets, read_dirs=self.dirs, doc_base=self.scratch, docs_base=self.scratch)
        self.addCleanup(web.close)
        cli = []
        for x in [*sets, "web.docs.dirs=" + json.dumps(list(self.dirs))]:
            cli += ["--set", x]
        return web, cli

    def test_the_cars_files_and_the_rules_are_their_json_commands(self):
        art = tempfile.mkdtemp(prefix="team-web-art-")
        self.addCleanup(shutil.rmtree, art, True)
        os.makedirs(os.path.join(art, "tr-0001-0", "shots"))
        with open(os.path.join(art, "tr-0001-0", "shots", "a.png"), "wb") as f:
            f.write(b"x" * 10)
        os.makedirs(os.path.join(art, "spike"))
        os.utime(os.path.join(art, "spike"), (1447322400, 1447322400))  # an empty folder, by its own date: the older
        os.makedirs(os.path.join(art, ".hidden"))
        os.symlink(os.path.dirname(self.secret), os.path.join(art, "link-out"))
        web, cli = self.files_and_rules(art)
        for path, argv in (
            ("/api/artifacts", ["artifacts", "--json"]),
            ("/api/queues", ["queues", "--json"]),
            ("/api/artifacts/tr-0001-0", ["artifacts", "--car", "tr-0001-0", "--json"]),
            ("/api/artifacts/spike", ["artifacts", "--car", "spike", "--json"]),
            ("/api/rules", ["rules", "--json"]),
        ):
            code, got = web.json(path)
            self.assertEqual(code, 200, (path, got))
            rc, out, err = self.team(*(cli + argv))
            self.assertEqual(rc, 0, err)
            self.assertEqual(got, json.loads(out), path)
        _, a = web.json("/api/artifacts")
        self.assertEqual(
            [(f["folder"], f["ref"], f["files"]) for f in a["folders"]],
            [("tr-0001-0", "tr-0001:0", 1), ("spike", None, 0)],
        )
        self.assertEqual(sorted(web.json("/api/queues")[1][-1]["head"]), ["spike", "tr-0001-0"])
        _, r = web.json("/api/rules")
        self.assertEqual(
            [(f["title"], f["shown"], f["why"]) for f in r["files"]],
            [("Поиск", True, None), ("secret.md", False, "не документ web.docs.dirs"), ("Эскиз", True, None)],
        )
        self.assertIn("<script>alert(1)</script>", r["files"][0]["text"])  # as text: the page escapes it
        for path in (
            "/api/artifacts/..%2F..",
            "/api/artifacts/..",
            "/api/artifacts/link-out",
            "/api/artifacts/.hidden",
            "/api/artifacts/tr-0001%3A0",
            "/api/artifacts/nope",
            "/api/artifacts/tr-0001-0%2Fshots",
            "/api/artifacts/" + art.lstrip("/"),
            "/api/artifacts/%00",
            "/api/rules/0",
        ):
            code, _, body = web.get(path)
            self.assertEqual(code, 404, path)
            self.assertNotIn(b"the note outside", body)  # its text: macOS temp paths hold /private
        for path in ("/api/artifacts", "/api/rules", "/api/queues"):
            self.assertNotIn(b"the note outside", web.get(path)[2])

    def test_the_cars_files_and_the_rules_write_nothing(self):
        top = tempfile.mkdtemp(prefix="team-web-art-")
        self.addCleanup(shutil.rmtree, top, True)
        art = os.path.join(top, "not-yet")
        web, _ = self.files_and_rules(art)
        before, docs = tree_hash(self.t.dir), tree_hash(self.scratch)

        def no_popen(*a, **kw):
            raise AssertionError("a handler ran a command: %r" % (a,))  # noqa: UP031

        with mock.patch.object(subprocess, "Popen", no_popen), mock.patch.object(os, "system", no_popen):
            for p in ("/", "/api/queues", "/api/artifacts", "/api/rules", "/api/meta", "/api/agents?all=1"):
                self.assertEqual(web.get(p)[0], 200, p)
            self.assertEqual(web.get("/api/artifacts/tr-0001-0")[0], 404)
        _, a = web.json("/api/artifacts")
        self.assertEqual((a["on"], a["exists"], a["folders"]), (True, False, []))
        self.assertEqual(os.listdir(top), [])  # the web view never makes the folder
        self.assertEqual((tree_hash(self.t.dir), tree_hash(self.scratch)), (before, docs))

    def test_sql_read_failure_returns_retry_and_the_server_recovers(self):
        with (
            mock.patch.object(self.t.state.repository, "read", side_effect=ValueError("temporary database failure")),
            mock.patch.object(webui, "RETRY_S", 0.01),
        ):
            code, result = self.web.json("/api/board")
        self.assertEqual(code, 503)
        self.assertTrue(result["retry"])
        self.assertEqual(self.web.json("/api/board")[0], 200)

    def test_meta(self):
        code, j = self.web.json("/api/meta")
        self.assertEqual(code, 200)
        self.assertEqual(
            (j["name"], j["repo"], j["route"][0], j["route"][-1]),
            ("depot2", "example-org/example-project", "bogie", "arrived"),
        )
        self.assertEqual(len(j["stages"]), 11)
        self.assertEqual(j["route"][3:7], ["build", "docs", "check", "acceptance"])
        self.assertEqual(j["moves"]["docs"], ["acceptance", "check", "queued", "build", "scrapped"])
        c = j["code"]  # the code that serves it: the page's header shows it
        self.assertEqual(sorted(c), ["broken", "commit", "date", "dirty", "pid", "stamp", "started"])
        self.assertEqual((c["stamp"], c["pid"], c["broken"]), (webui.code_stamp(), os.getpid(), None))
        self.assertTrue(c["commit"] is None or len(c["commit"]) >= 7)

    def test_unsupported_sqlite_schema_is_refused_without_rewriting_data(self):
        with self.t.state.repository.connection() as db:
            db.execute("PRAGMA user_version=1")
        code, result = self.web.json("/api/board")
        self.assertEqual(code, 503)
        self.assertIn("схема базы depot2 1 не поддерживается", result["error"])
        import sqlite3

        with sqlite3.connect(self.t.state.database_path) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)

    def test_a_depot_waiting_for_its_migration_is_answered_503_and_never_written(self):
        """The view never writes: a depot from before the tracks and the trains (schema 1) waits for its first command
        that writes.
        """
        from helpers import write_state as write_json

        from depot2.migrate import SCHEMA

        old = {"next": 2, "trains": [{"id": "tr-0001", "title": "Поезд", "status": "running", "cars": []}]}
        write_json(self.t.state.path("trains.json"), old)
        before = tree_hash(self.t.dir)
        for path in (
            "/api/board",
            "/api/tracks",
            "/api/trains",
            "/api/stack",
            "/api/car/st-0001",
            "/api/decisions",
            "/api/queue/ballots",
            "/api/queues",
        ):
            code, j = self.web.json(path)
            self.assertEqual(code, 503, path)
            self.assertTrue(j["migrate"] and j["retry"], path)
            self.assertIn("данные депо ждут миграции (схема 1 → %d)" % SCHEMA, j["error"])  # noqa: UP031
        self.assertEqual(self.web.json("/api/meta")[0], 200)  # the page's constants: so it can say so
        self.assertEqual(tree_hash(self.t.dir), before)


class WebLocomotiveTest(WebBase):
    """The locomotive in the web view (tr-0001:0 pulls tr-0001:1 here): its card stands out at the head of its coupling
    with all the depot knows of it, the cars it pulls hang under it, a pulled car rides it; the agents' runs show their
    cars, context and spend. The data are /api's, the same as the `--json` commands; the page draws them.
    """

    def setUp(self):
        super().setUp()
        rc, _out, err = self.team("tracks", "car", "carry", "tr-0001:0", "tr-0001:1", "--force", "--why", "проба")
        self.assertEqual(rc, 0, err)
        self.html = self.web.get("/")[2].decode("utf-8")

    def script(self):
        return self.html[self.html.index("<script>") + len("<script>") : self.html.index("</script>\n</body>")]

    def test_the_data_the_card_draws(self):
        _, tr = self.web.json("/api/trains")
        cars = {c["ref"]: c for c in tr["trains"][0]["cars"]}
        lo = cars["tr-0001:0"]["locomotive"]
        self.assertEqual((lo["pulls"], lo["capacity"], lo["run"]), (1, 4, None))
        self.assertEqual([(x["ref"], x["mark"], x["sign"]) for x in lo["cars"]], [("tr-0001:1", "waits", "○")])
        self.assertEqual((cars["tr-0001:1"]["rides"], cars["tr-0001:1"]["locomotive"]), ("tr-0001:0", None))
        _, car = self.web.json("/api/car/tr-0001%3A1")
        self.assertEqual(car["rides"], "tr-0001:0")
        _, meta = self.web.json("/api/meta")  # no rate for the page: it formats no spend of its own (the views' texts)
        self.assertNotIn("usage", meta)

    def test_the_card_its_coupling_and_the_runs(self):
        js, html = self.script(), self.html
        # its look: a plate with its icon, its own frame and ground by the theme's tokens, in both themes
        self.assertEqual(html.count("--loco: #"), 2)
        for part in (
            '<symbol id="loco-i"',
            ".plate {",
            ".car.loco {",
            ".car.pulled {",
            ".trk .engine {",
            ".engine {",
            ".wagon.pulled {",
            ".tok.lo {",
            "meter.ctx {",
            "meter.ctx::-webkit-meter-suboptimum-value",
        ):
            self.assertIn(part, html)
        # one rule for every view: the card carries the model and effort, «pulls k/N», the run's context and spend, its cars
        for part in (
            "function locoHead(lo, run, withRun)",
            'T("loco.pulls", { k: esc(lo.pulls)',
            "ctxMeter(run)",
            'T("loco.spend", { spent: esc(run.spent_text), id: agentLink(run.id) })',
            "function couplingList(lo, run, skip)",
            "(run && run.by_car_text)",
            "esc(by[x.ref])",
            "function hang(rows, refOf)",
            "function ridesText(ref)",
        ):
            self.assertIn(part, js)
        # where it is drawn: the trains (a consist on its rail), the tracks, the board's scheme, the lines, the panels
        for part in (
            "const top = hang(rows, (r) => r.x.ref);",
            "carRow(p.x, other, p.h, { lead: r.x, fin: finStage(r.x.stage) })",
            "return { c, rows, top: hang(rows, (r) => r.x.ref) };",
            "r.under.map((p) => tk(p.x, { mark: markOf(p.x.ref) }))",
            '(opt.lo ? LOCO_I : "")',
            "yard([consist(car, { bare: true })])",
            "passConsist(j.car || j.ref)",
            "ridesText(j.car)",
            "couplingList(j.locomotive, locoRun(j.car || j.ref, j.locomotive), null)",
        ):
            self.assertIn(part, js)
        # the agents: the cars of a run (✓ ▶ ○ as agentstables.queue_text), its context against the ceiling, booked or not
        # yet, its files and rules; and the old «booked» word that said so of a spend with turns not booked is gone
        for part in (
            "function queueItems(a)",
            'a.hands && i === ws.length - 1 ? "hands" : "done"',
            "last.get(w.car) === i ? by[w.car]",
            "by = a.by_car_text || {}",
            'mark: "waits"',
            "function ctxShort(a)",
            "a.ctx_ceiling",
            "esc(a.unbooked_text)",
            'a.unbooked_turns ? T("agent.spent_part"',
            "booked: esc(a.booked_text), left: esc(a.unbooked_text)",
            "esc(a.ctx_text)",
            "esc(a.ctx_max_text)",
            "esc(a.ctx_ceiling_text)",
            "ctxCar(j.spend)",
            "esc(tx[k])",
            'T("agent.files_k")',
            'T("agent.rules_k")',
            "queueItems(a).some((x) => x.car === ref)",
        ):
            self.assertIn(part, js)
        self.assertNotIn('T("agent.booked")', js)
        msgs = page_messages(html)
        self.assertEqual(
            (msgs["loco.name"], msgs["loco.pulls"], msgs["loco.rides_run"], msgs["agent.ctx_full"]),
            (
                "локомотив",
                "тянет {k}/{n}",
                "едет за {lead} у {id}",
                "сейчас {now}, пик {max}, потолок {cap} (agents.ctx_max)",
            ),
        )
        self.assertEqual(
            [msgs["loco.mark." + k] for k in ("done", "hands", "waits")], ["сдан", "в руках прогона", "ждёт"]
        )

    def test_a_run_not_settled_has_its_own_badge_in_both_themes(self):
        js, html = self.script(), self.html
        # its colours are the theme's tokens, light and dark; the badge stands beside its state, in its row and its card
        self.assertEqual(html.count("--unsettled: #"), 2)
        self.assertEqual(html.count("--unsettled-bg: #"), 2)
        self.assertIn(
            ".badge.unsettled { color: var(--unsettled); background: var(--unsettled-bg); font-weight: 600; }", html
        )
        self.assertIn(
            'const unsettledBadge = (a) => a.unsettled ? \' <span class="badge unsettled" title="\' + '
            'esc(a.state_text) + \'">\' + T("agent.unsettled") + "</span>" : "";',
            js,
        )
        self.assertIn('"</b> " + agentState(a) + unsettledBadge(a) + " · "', js)  # its row
        self.assertIn('h += "<p>" + agentState(a) + unsettledBadge(a) + (a.state_text', js)  # its card
        msgs = page_messages(html)
        self.assertEqual(msgs["agent.unsettled"], "не сведён")
        self.assertIn("(не сведён — ещё не записаны: depot2 agents settle)", msgs["agents.legend"])

    def test_the_page_formats_no_spend_and_shows_the_pause_and_the_hand(self):
        js, html = self.script(), self.html
        # one place writes a spend and a context: the depot (effort.fmt, agents.ctx_text); the page's twins are gone
        for gone in (
            "function numText",
            "function mtokText",
            "mtokText(",
            "const ctxK",
            "ctxK(",
            "meta.usage",
            'T("ctx.k"',
        ):
            self.assertNotIn(gone, js)
        # a paused run has its own colour, by the theme's tokens in both themes, and says why on its card
        self.assertEqual(html.count("--pause: #"), 2)
        self.assertIn(".ast.st-paused { color: var(--pause); }", html)
        self.assertIn("const PAUSE_WHY = 60;", js)  # a named knob: how much of the why a card shows
        self.assertIn(
            'a.state === "paused" && a.paused ? T("agent.paused", { why: hl(clipText(a.paused.why, PAUSE_WHY)) })', js
        )
        # a locomotive's rest handed to another run: «taken over from» / «handed over to» on the card and in the panel
        for part in (
            "function handLine(a, toSaid)",
            'T("agent.hand_from", { id: agentLink(a.hand_from.agent) })',
            'T("agent.hand_to", { id: agentLink(a.stopped.hand_to) })',
            'handLine(a) + "</div>"',
            "handLine(a, !a.live) + queueLine(a)",
            'T("agent.paused_k"), a.paused ?',
            'T("agent.hand_from_k"), a.hand_from ?',
            'T("agent.hand_to_k"), a.stopped && a.stopped.hand_to ?',
        ):
            self.assertIn(part, js)
        msgs = page_messages(html)
        self.assertEqual(
            [msgs["agent." + k] for k in ("paused", "paused_k", "hand_from", "hand_from_k", "hand_to", "hand_to_k")],
            ["пауза ({why})", "Пауза", "принят у {id}", "Принят у", "передан {id}", "Передан"],
        )
        self.assertNotIn("ctx.k", msgs)


class WebFrameTest(WebBase):
    """The frame every tab shares: warm paper and its dark twin, fonts named and never loaded, the line of stations with
    the alerts under it, id chips (a click opens, the copy icon on hover) and stage chips (a colour and a shape), the help
    behind (i), an empty thing in one line, the arrived folded; the agents' tab is «Пути» (Lines), the slots are lines.
    """

    def setUp(self):
        super().setUp()
        self.html = self.web.get("/")[2].decode("utf-8")
        self.msgs = page_messages(self.html)
        self.css = self.html[self.html.index("<style>") : self.html.index("</style>")]
        self.js = self.html[self.html.index("<script>") + len("<script>") : self.html.index("</script>\n</body>")]

    def test_the_tab_is_called_lines_and_the_slots_are_lines(self):
        en = webui.page_html(open(webui.PAGE, encoding="utf-8").read(), "en")  # noqa: SIM115
        self.assertEqual(
            (self.msgs["tab.agents"], self.msgs["aria.agents"], self.msgs["slot.title_h"]), ("Пути", "пути", "Пути")
        )
        self.assertEqual(
            (page_messages(en)["tab.agents"], page_messages(en)["slot.title_h"], page_messages(en)["agents.out"]),
            ("Lines", "Lines", "Sidings — live outside the lines"),
        )
        # the web view's words only: no «слот» in its Russian, no «slot» in its English but the fields' names
        self.assertEqual([k for k, v in self.msgs.items() if "слот" in v.lower()], [])
        self.assertEqual(
            [k for k, v in page_messages(en).items() if "slot" in re.sub(r"\{[a-z_]+\}", "", v).lower()], []
        )
        # the build column's limit is the slots' (stack.slots): the depot names it «пути» too, its key stays as it is
        _, b = self.web.json("/api/board")
        lim = next(c["limit"] for c in b["columns"] if c["stage"] == "build")
        self.assertEqual((lim["key"], lim["what"]), ("stack.slots", "пути"))
        # the line of stations: the stage queued is «в очереди» (not «на путях»: the lines are the slots now)
        _, m = self.web.json("/api/meta")
        self.assertEqual([x["ru"] for x in m["stages"] if x["stage"] == "queued"], ["в очереди"])
        self.assertIn('const limitWhat = (l) => (l.key === "stack.slots" ? T("limit.paths") : l.what);', self.js)
        self.assertEqual(self.msgs["limit.paths"], "пути")
        self.assertIn("esc(limitWhat(l))", self.js)

    def test_the_theme_and_the_fonts(self):
        # warm paper, its dark twin by the system's theme; the stages' and the locomotive's colours kept in both
        light, dark = self.css.split("@media (prefers-color-scheme: dark)", 1)
        self.assertIn("--bg: #f3f0e8; --card: #fffdf8;", light)
        self.assertIn("--bg: #151412; --card: #1f1d1a;", dark.split("}\n}", 1)[0])
        for token in ("--st-build: #", "--loco: #", "--ink2: #", "--rail: #", "--shadow: "):
            self.assertEqual(self.css.count(token), 2, token)
        # fonts named, nothing loaded
        self.assertIn("--font-ui: Inter, system-ui,", self.css)
        self.assertIn('--mono: "JetBrains Mono", "DejaVu Sans Mono", ui-monospace', self.css)
        self.assertNotIn("@font-face", self.html)
        self.assertNotRegex(self.css, r"url\(")
        self.assertNotIn("FreeSans", self.html)

    def test_the_line_of_stations_and_the_alerts_on_every_tab(self):
        main = self.html[self.html.index("<main>") : self.html.index('<section id="view-tracks"')]
        self.assertIn('<section id="line" class="line"', main)  # above every tab's view
        self.assertIn('<section id="alerts" class="alerts"', main)
        for part in (
            "function renderLine()",
            "function renderAlerts()",
            'paint($("#line"), lv)',
            'paint($("#alerts"), al)',
            '$("#alerts").hidden = !al;',
            'data-go="board" data-stage="',
            'station("arrived", ru("arrived"), null, null)',
            "part(a) >= CTX_HIGH && part(a) < 1",
            'T("alert.ctx_over", { ids: ids(over) })',
            'T("alert.takes"',
            "const ALERT_TAKES = 3;",
            'T("alert.unsettled"',
            'T("alert.merge_last"',
            'for (const a of (data.board.exits && data.board.exits.alarms) || []) out.push(al("bad", esc(a.line)));',
            "function goTo(go)",
        ):
            self.assertIn(part, self.js)
        self.assertEqual(
            (self.msgs["alert.ctx_over"], self.msgs["alert.takes"], self.msgs["line.folded"]),
            ("выше потолка контекста: {ids}", "свободный путь возьмёт {refs}", "свёрнуто"),
        )
        # the page writes no number of its own: the counts are the board's, the limit's are the depot's
        self.assertIn("cols.map((c) => station(c.stage, c.ru, c.count, c.limit))", self.js)

    def test_ids_are_chips_and_stages_have_a_shape(self):
        for part in (
            "function named(name, kind)",
            '\'<span class="id"\' + act + \'><span class="idt">\' + hl(s) + "</span>" + cp(s) + "</span>"',
            "RE_OPENS.test(s) ? ' data-ref=\"' + esc(s) + '\"' + opens",
            '\' data-go="trains" data-train="\'',
            "const agentLink = (id) => named(id);",
            '.id[data-ref]";',
            "const stg = (stage, text) => '<span class=\"stg s-' + esc(stage) + '\">'",
        ):
            self.assertIn(part, self.js)
        # the copy icon shows on hover (a finger: in the panel's header), a click on the chip opens what it names
        for part in (
            ".id > .cp {",
            "opacity: 0; pointer-events: none; }",
            ".id:hover > .cp, .id:focus-within > .cp { opacity: 1;",
            "@media (hover: none) {",
            ".panel-head .id > .cp { display: inline-flex;",
        ):
            self.assertIn(part, self.css)
        # one shape per stage, each its own
        shapes = re.findall(r"\.s-([a-z]+) \{ --c: var\(--st-\1\); --shape: ([^;]+);", self.css)
        self.assertEqual(
            [k for k, _ in shapes],
            [
                "bogie",
                "sketch",
                "project",
                "build",
                "docs",
                "check",
                "acceptance",
                "queued",
                "rolling",
                "arrived",
                "scrapped",
            ],
        )
        self.assertEqual(
            len({v for k, v in shapes if k != "bogie"}), 10
        )  # the bogie: a ring, the build's circle hollowed
        self.assertIn("--dot: radial-gradient(", next(x for x in self.css.split("\n") if x.startswith(".s-bogie")))
        self.assertNotIn("stage-badge", self.html)

    def test_help_is_behind_the_i(self):
        # no help text in a row or under a heading: `.means` and the «Что это» column are gone, (i) holds them
        self.assertNotIn('means"', self.js.replace('"means"', ""))
        self.assertNotIn('class="means"', self.html)
        self.assertNotIn("col_means", self.html)
        self.assertNotIn("q.col_means", self.msgs)
        self.assertIn('<symbol id="info-i"', self.html)
        for part in (
            'help("col:" + c.stage, esc(c.means))',
            'help("ov:" + r.key, inline(r.means || "") + cmds(CMD + " " + r.command))',
            'help("q:" + def.name, cmds(def.command))',
            'help("mq:queue", inline(mqMeta().means || ""))',
            'help("mq:done", cmds(CMD + " merge report --last " + MERGES_SHOWN))',
            'help("rules", cmds(CMD + " rules"))',
            'cmds(CMD + " artifacts"))',
            'help("tracks", T("tracks.hint"))',
            'help("agents", info)',
            'T("agents.legend", { silent:',
            'help("queues", ui.all ? T("q.hint") : T("q.hint_closed"))',
            "aria-expanded=\"' + open + '\"",
            'if (e.key === "Escape" && ui.help) { ui.help = null; render(); return; }',
            'if (ui.help && !e.target.closest(".pop")) { ui.help = null; render(); }',
            '"data-help"]',
        ):
            self.assertIn(part, self.js)
        # a command named in the view's lines is in its help, not beside the line's text
        self.assertNotIn("<code>depot2 artifacts</code>", self.js)
        self.assertNotIn("<code>depot2 rules</code>", self.js)
        self.assertNotIn("<code>' + esc(def.command)", self.js)
        self.assertEqual(self.msgs["help.commands"], "Команды: {cmds}")

    def test_an_empty_thing_is_one_line(self):
        # an empty queue: its name in the one line «Пусто: …», never a column of its own; the board's empty stages and the
        # free lines the same way
        for part in (
            'if (!open.length && !closed.length) { if (!ovKeys.has(def.name)) empties.push("<b>" + esc(def.title) + "</b>"); continue; }',
            "emptyLine(empties)",
            "emptyLine(cols.filter((x) => !x.rows.length).map((x) => stg(x.c.stage, x.c.ru)))",
            'const shown = cols.filter((x) => x.rows.length && (x.c.stage !== "bogie" || bogieOpen));',
            '\'<div class="trk free"><div class="no"><span>\' + T("lines.free_k")',
            "sl.cells.filter((c) => c.ref).map(lineRow)",
            "const full = rows.filter((r) => r.n !== 0), empty = rows.filter((r) => r.n === 0);",
            'T("q.board_empty", { list: names.join(" · ") })',
            'T(find.on ? "empty.not_found" : "empty.line", { list: names.join(" · ") })',
        ):
            self.assertIn(part, self.js)
        for gone in (
            'class="qcol empty',
            '" empty")',
            'class="slot free"',
            'T("slot.free")',
            "function slotCard(",
            'T("slot.free_line"',
        ):
            self.assertNotIn(gone, self.js)
        self.assertEqual(
            (self.msgs["empty.line"], self.msgs["q.board_empty"], self.msgs["lines.free"]),
            ("Пусто: {list}", "пусто: {list}", "свободны"),
        )
        # the team's queues here are empty: the API gives them so, the page puts them in its line
        for name in ("ballots", "orders", "brainstorms"):
            code, q = self.web.json("/api/queue/" + name)
            self.assertEqual((code, q), (200, []), name)

    def test_the_arrived_are_folded(self):
        for part in (
            "const foldLine = (key, arrived, scrapped, open) =>",
            'T("car.fin_show", { arrived, scrapped })',
            'const tog = arrived + scrapped && !ui.all && !done ? foldLine(key, arrived, scrapped, open) : "";',
            'foldLine("agf:" + g.key, g.arrived, g.scrapped, finOpen)',
            'data-more="artidle"',
        ):
            self.assertIn(part, self.js)
        self.assertEqual(self.msgs["car.fin_show"], "прибыли {arrived} · списаны {scrapped} · показать")
        self.assertNotIn("fin-toggle", self.html)


class WebConsistTest(WebBase):
    """The trains and the board in the direction «Lines»: a train at work is drawn as its consists on a rail —
    a locomotive's dark card at the head of the cars it pulls, coupled; a car at work alone on the rail; the cars that
    wait as tokens — by one component a line's row reuses; the board is a scheme, the trains by the stages. Every number
    and word on them is the depot's (a train's `lines` and `counts`, the runs' texts); the markup has no style.
    """

    def setUp(self):
        super().setUp()
        rc, _out, err = self.team("tracks", "car", "carry", "tr-0001:0", "tr-0001:1", "--force", "--why", "проба")
        self.assertEqual(rc, 0, err)
        self.html = self.web.get("/")[2].decode("utf-8")
        self.msgs = page_messages(self.html)
        self.css = self.html[self.html.index("<style>") : self.html.index("</style>")]
        self.js = self.html[self.html.index("<script>") + len("<script>") : self.html.index("</script>\n</body>")]

    def part(self, start, end):
        return self.js[self.js.index(start) : self.js.index(end)]

    def test_a_train_gives_the_lines_it_holds_and_its_counts(self):
        def train():
            return next(t for t in self.web.json("/api/trains")[1]["trains"] if t["name"] == "search")

        t = train()
        self.assertEqual(
            (t["lines"], t["counts"]), ({"busy": [], "text": "пути 0/1"}, {"live": 2, "arrived": 0, "scrapped": 0})
        )
        self.assertEqual(
            json.loads(self.team("trains", "--json")[1])["trains"][0]["lines"], t["lines"]
        )  # the --json command's
        for argv in (
            ("trains", "state", "search", "impl", "--force", "--why", "проба"),
            ("tracks", "car", "stack", "tr-0001:0", "--start", "--force", "--why", "проба"),
        ):
            rc, _out, err = self.team(*argv)
            self.assertEqual(rc, 0, err)
        self.assertEqual(
            train()["lines"], {"busy": ["tr-0001:0"], "text": "пути 1/1"}
        )  # the locomotive holds the one line
        self.assertEqual(
            (i18n.catalog("en")["trains.lines_used"], i18n.catalog("en")["trains.lines_all_free"]),
            ("lines {busy}/{n}", "lines {busy} · all free"),
        )

    def test_the_consist_is_one_component(self):
        cons = self.part("// --- the consist: a locomotive", "// --- the trains: a train at work")
        for part in (
            "function ctxRing(a)",
            "function engineCard(c, opt)",
            "function wagonCard(ref, mark, opt)",
            "function consist(c, opt)",
            "const yard = (parts) =>",
            "function token(c, opt)",
            # the locomotive's card: its plate, the model and effort, «pulls k/N», its run's context, spend and line
            "'<div class=\"engine s-'",
            'T("loco.name")',
            'T("loco.pulls", { k: esc(lo.pulls)',
            "ctxRing(run)",
            "esc(run.ctx_text)",
            "esc(run.ctx_ceiling_text)",
            "esc(run.spent_text)",
            'T("slot.in_slot", { age: age(cell.in_slot) })',
            '(opt.bare ? "" :',  # a line's row names its agent itself
            # its cars coupled behind it in its coupling's order; the consists on one rail
            "c.locomotive.cars.map((x) => '<i class=\"hitch\"></i>' + wagonCard(x.ref, x.mark,",
            '\'<div class="yard"><div class="rail">\' + parts.join(\'<i class="gap"></i>\')',
            # the ring draws the share by an SVG attribute, its colour by the bar's thresholds
            'pathLength="100" stroke-dasharray="',
            'part >= CTX_HIGH ? "bad" : part >= CTX_LOW ? "warn" : "ok"',
            # a token: dark a locomotive, dashed a car one pulls (its sign), filled a car on a line
            '(opt.lo ? " lo" : "") + (mark ? " pl" : "") + (cell ? " on" : "")',
        ):
            self.assertIn(part, cons)
        self.assertNotRegex(cons, r"toFixed|toLocaleString|/ 1e|\* 1000")  # no number of its own: the depot's texts
        for part in (
            ".engine {",
            "border-radius: 34px 12px 10px 10px; background: var(--loco); color: var(--loco-ink);",
            ".rail::after {",
            ".hitch {",
            ".wagon {",
            ".tok.lo {",
            ".tok.pl {",
            ".tok.on {",
            "svg.ring circle.rv {",
            ".engine::after, .wagon::after {",
        ):
            self.assertIn(part, self.css)
        self.assertEqual(self.css.count("--loco: #"), 2)  # its colour in both themes
        for sel in (".engine[data-ref]", ".wagon[data-ref]", ".tok[data-ref]"):  # a click and Enter open them
            self.assertIn(sel, self.js[self.js.index("const CARDS = ") :][:400])
        self.assertEqual((self.msgs["engine.ctx"], self.msgs["loco.name"]), ("<b>{now}</b> / {cap}", "локомотив"))
        self.assertIn("кольцо", self.msgs["ring.title"])

    def test_the_trains_tab_draws_its_trains_as_consists(self):
        tr = self.part("// --- the trains: a train at work", "function costNote()") + self.part(
            "function renderTrains()", "// --- the board:"
        )
        for part in (
            "function consistCard(v, p)",
            "function trainRow(v, p)",
            "function trainParts(t, cars)",
            "yard(p.work.map((c) => consist(c, opt)))",
            "token(c, Object.assign({ mark: markOf(c.ref) }, opt))",
            'T("train.waits")',
            'foldLine("tf:" + key, n.arrived, n.scrapped, finOpen)',
            "const TOKENS_SHOWN = 16;",
            # the depot's numbers and texts: the lines it holds, its cost, its counts
            "esc(t.lines.text)",
            "esc(t.effort.text)",
            'T("train.counts_short", t.counts || {})',
            'T("train.counts", t.counts || {})',
            # at work: a locomotive, a car on a line or past the build; the rest one row each, unfolded by a click
            "(c.locomotive || busy.has(c.ref) || WORK.includes(c.stage))",
            'T("trains.at_work")',
            'T("trains.idle")',
            '<div class="shunt">\' + idle.map((v) => trainRow(v, parts.get(v)))',
            'help("t:" + t.name, trainInfo(t))',
        ):
            self.assertIn(part, tr)
        for gone in (
            "function trainCard(",
            "function costChip(",
            'T("trains.slots"',
            'T("trains.post"',
            'T("trains.picks"',
        ):
            self.assertNotIn(
                gone, self.js
            )  # the lines, the post-stack and the picks are on the line of stations and the alerts
        self.assertEqual(
            (self.msgs["trains.at_work"], self.msgs["train.waits"], self.msgs["train.counts_short"]),
            ("Составы в работе", "ждут:", "живых {live} · прибыли {arrived}"),
        )

    def test_the_board_is_a_scheme_of_trains_and_stages(self):
        board = self.part("// --- the board: a scheme", "const NEXT_ORDER")
        for part in (
            '<table class="scheme">',
            '<th scope="col" class="hh s-\' + esc(c.stage) + \'" data-stage="\'',
            'help("col:" + c.stage, esc(c.means))',
            'const ROW_STATES = ["merge", "impl", "design"];',
            "const CELL_SHOWN = 24;",
            "return { c, rows, top: hang(rows, (r) => r.x.ref) };",
            'top.filter((r) => (r.x.train || "") === name)',
            'data-more="board:bogie"',
            'bogieOpen = ui.all || find.on || !!ui.more["board:bogie"]',
            "'<span class=\"grp\">' + tk(r.x, { lo: true })",
            "'<td data-st=\"' + esc(c.ru) + '\">'",
            'T("board.legend")',
            'named(name, "train")',
            'T("car.no_train")',
        ):
            self.assertIn(part, board)
        for gone in ("function boardCard(", "function renderBusy(", "BOARD_SHOWN", ".bcard", ".bchip", 'class="col '):
            self.assertNotIn(gone, self.html)
        # a station goes to its column (the bogies' unfolds them); a phone: a block per train, a cell under its stage's name
        for part in (
            '[".scheme [data-stage]", "data-stage", d.stage]',
            'const bogie = d.stage === "bogie" && !ui.more["board:bogie"];',
        ):
            self.assertIn(part, self.js)
        for part in (
            "table.scheme {",
            ".scheme td::before { content: attr(data-st);",
            ".scheme td:empty { display: none; }",
        ):
            self.assertIn(part, self.css)
        self.assertEqual(
            (self.msgs["board.scheme"], self.msgs["board.bogie_show"]),
            ("Схема: поезда × этапы", "тележки {n} свёрнуты · показать"),  # noqa: RUF001
        )
        _, b = self.web.json(
            "/api/board"
        )  # what a cell holds: the cards of its stage and train, as the board gives them
        cards = {it["ref"]: it for c in b["columns"] for it in c["items"]}
        self.assertEqual((cards["tr-0001:0"]["train"], cards["tr-0001:1"]["train"]), ("search", "search"))

    def test_no_style_in_the_new_markup(self):
        new = self.part("// --- the consist: a locomotive", "function costNote()") + self.part(
            "// --- the board: a scheme", "const NEXT_ORDER"
        )
        self.assertNotRegex(new, r"""\sstyle\s*=""")  # the CSP: widths and shares by classes and SVG attributes
        self.assertNotIn('setAttribute("style"', new)


class WebLinesTest(WebBase):
    """The lines, the passport and the queues' board in the direction «Lines»: a busy line is a row — its number, its
    agent with the ring of its context, its consist (the trains' component, bare) or its car; the free lines one row; the
    live agents off the lines the sidings; the car's passport centred over the page (its stations, consist, gate and
    facts); the queues as a board, the empty ones in one line; the cars' files by train. Every number is the depot's
    (the ring's share, the queues' counts); the markup has no style.
    """

    def setUp(self):
        super().setUp()
        self.html = self.web.get("/")[2].decode("utf-8")
        self.msgs = page_messages(self.html)
        self.css = self.html[self.html.index("<style>") : self.html.index("</style>")]
        self.js = self.html[self.html.index("<script>") + len("<script>") : self.html.index("</script>\n</body>")]

    def part(self, start, end):
        return self.js[self.js.index(start) : self.js.index(end)]

    def test_the_depot_gives_the_rings_share_and_the_queues_count(self):
        from depot2 import agents as agents_mod

        self.assertEqual(
            (agents_mod.ctx_part_text(175000, 350000), agents_mod.ctx_part_text(420000, 350000)), ("50%", "120%")
        )
        self.assertEqual((agents_mod.ctx_part_text(None, 350000), agents_mod.ctx_part_text(1000, None)), (None, None))
        fx = os.path.join(HERE, "transcripts", "-work-depot", "sess-0001", "subagents")
        live = os.path.join(self.scratch, "live.jsonl")
        shutil.copy(os.path.join(fx, "agent-b1e2d3c4f5a6b7c80.jsonl"), live)
        rc, out, err = self.team(
            "agents", "start", "tr-0001:0", "--role", "sketch", "--usage", "0.5", "--force", "--why", "проба"
        )
        self.assertEqual(rc, 0, err)
        rc, _, err = self.team("agents", "attach", out.splitlines()[0], "b1e2d3c4f5a6b7c80", "--transcript", live)
        self.assertEqual(rc, 0, err)
        code, got = self.web.json("/api/agents")
        self.assertEqual(code, 200, got)
        a, cap = got["agents"][0], got["ctx_max"]
        self.assertEqual(got["ctx_max_text"], agents_mod.ctx_text(cap))
        self.assertEqual(a["ctx_part_text"], agents_mod.ctx_part_text(a["ctx"], cap))
        self.assertEqual(
            json.loads(self.team("agents", "--json")[1])["ctx_max_text"], got["ctx_max_text"]
        )  # the --json command's
        # the queues' rows: `n`, the main number (0: an empty queue, named in the board's empty line)
        code, rows = self.web.json("/api/queues")
        n = {r["key"]: r["n"] for r in rows}
        self.assertEqual(
            (n["stack"], n["merge"], n["ballots"], n["agents"]), (3, 0, 0, 1)
        )  # the stack: 1 on a line, 2 waiting
        self.assertEqual(rows, json.loads(self.team("queues", "--json")[1]))

    def test_the_lines_tab(self):
        lines = self.part("// --- the lines (the stack's slots)", "function agentRow(a, extra, h)") + self.part(
            "function renderAgents()", "// --- the merge queue"
        )
        for part in (
            "function lineRow(c)",
            "function freeRow(sl)",
            "function sideRow(a, h)",
            "function who(a, ref)",
            "function soloCar(c)",
            # a busy line: its number and time, its agent (ring, chip, state and role, context and spend), its consist or car
            'T("lines.k")',
            "esc(c.n)",
            "esc(age(c.in_slot))",
            'who(a, c.kind === "car" ? c.ref : null) + carBody(c)',
            "esc(a.ctx_part_text)",
            "ctxRing(a)",
            "esc(a.ctx_text)",
            "esc(a.spent_text)",
            "agentState(a)",
            "unsettledBadge(a)",
            "car && car.locomotive ? yard([consist(car, { bare: true })]) : soloCar(c)",
            # the free lines: one row, the cars that take them as chips, the others by their count
            "const ns = sl.cells.filter((c) => !c.ref)",
            'T("lines.free")',
            'T("slot.all_taken", { max: sl.max })',
            'T("lines.n_show", { n: es.length })',
            # the sidings: the live agents off the lines; the runs that ended folded in one line
            'T("agents.out")',
            "outRows.map((r) => sideRow(r.x, r.h))",
            'data-more="ag-ended"',
            'T("lines.recent_show"',
            'agentList("ag-ended", T("agents.recent"), ended, endedRows)',
            # the ring's ceiling: the depot's text
            'T("lines.ring_note", { cap: esc(j.ctx_max_text) })',
        ):
            self.assertIn(part, lines)
        self.assertNotRegex(
            lines, r"toFixed|toLocaleString|/ 1e|\* 1000|ctx / "
        )  # the share is the depot's (ctx_part_text)
        self.assertIn(
            '(opt.bare ? "" : ctx)', self.js
        )  # a line's row shows its agent's ring, the engine none of its own
        for sel in (".who[data-ref]", ".solo[data-ref]"):  # a click and Enter open them
            self.assertIn(sel, self.js[self.js.index("const CARDS = ") :][:400])
        for part in (".trk {", ".trk.free {", ".side {", ".ringw b {", ".who {", ".solo {"):
            self.assertIn(part, self.css)
        en = page_messages(webui.page_html(open(webui.PAGE, encoding="utf-8").read(), "en"))  # noqa: SIM115
        self.assertEqual(
            (self.msgs["lines.k"], self.msgs["lines.free_k"], self.msgs["agents.out"]),
            ("путь", "пути", "Запасные пути — живые вне путей"),
        )
        self.assertEqual(
            (en["lines.k"], en["lines.free_k"], en["agents.out"]), ("line", "lines", "Sidings — live outside the lines")
        )
        # the old cards are gone
        for gone in ("function slotCard(", "function renderSlots(", "function agentBlock(", 'class="slot-row'):
            self.assertNotIn(gone, self.js)

    def test_the_passport(self):
        pas = self.part("// --- the car's passport", "function ctxCar(sp)")
        for part in (
            "function passRoute(j, it)",
            "function passConsist(ref)",
            "function checkList(list)",
            "function gateRows(g)",
            # its stations: passed, the one it is on (since when), a skipped optional, the ones ahead
            'i === cur ? " cur" : past ? (skip ? " skip" : " done") : " z"',
            'T("pass.since", { at: clock(since) })',
            # its consist, its gate a line for each thing not met, its facts
            'head ? yard([consist(head)]) : ""',
            "g.unmet.map((u) => ({ w: true, t: u }))",
            "waits(tc, it, true)",
            'T("pass.gate_h", { gate: esc(g.name), stage: esc(ru(g.to)) })',
            '<div class="cols2"><section class="ticket">',
            '\'<section class="ticket"><h4>\' + T("pass.facts_h")',
        ):
            self.assertIn(part, pas)
        self.assertIn('\' <span class="muted pk">· \' + T("pass.name")', self.js)  # its header says what it is
        # centred over the dimmed page (a phone: the whole screen); a click beside it, Esc or ✕ closes it
        for part in (
            ".panel { position: fixed; top: 32px; left: 50%;",
            "transform: translateX(-50%);",
            ".dim { position: fixed; inset: 0;",
            ".panel { top: 0; left: 0; width: 100%;",
            ".cols2 {",
            ".ticket {",
            "ul.ck {",
        ):
            self.assertIn(part, self.css)
        self.assertIn('<div id="dim" class="dim" hidden></div>', self.html)
        self.assertIn('$("#dim").addEventListener("click", closePanel);', self.js)
        self.assertNotIn("margin-right: var(--panel-w)", self.css)
        self.assertEqual(
            (self.msgs["pass.name"], self.msgs["pass.gate_h"], self.msgs["pass.facts_h"]),
            ("паспорт вагона", "Ворота {gate} → {stage}", "Сведения"),
        )

    def test_the_queues_board_and_the_files_by_train(self):
        q = self.part("// the queues' board:", "function renderPrinciples()")
        for part in (
            '<div class="dep hd">',
            "r.n !== 0",
            'T("q.board_empty", { list: names.join(" · ") })',
            'help("ov:" + r.key, inline(r.means || "") + cmds(CMD + " " + r.command))',
        ):
            self.assertIn(part, q)
        art = self.part("function artRow(f, h)", "// the project's rules for its builders")
        for part in (
            "function artGroups(rows)",
            "function artGroup(g)",
            'const key = c && c.train ? "t:" + c.train : m ? "k:" + m[1] : "-";',
            'named(g.train, "train")',
            'named(g.track, "track")',
            'T("art.group_n", { live: g.live.length, arrived: g.arrived })',
            "isOpen(k, g.live.length > 0)",
            'data-more="artidle"',
            "data-ax=\"' + esc(f.folder)",
            'T("art.files_size", { n: (f.cut ? "≥" : "") + f.files, size: f.size })',
        ):
            self.assertIn(part, art)
        self.assertIn('const ax = e.target.closest("[data-ax]");', self.js)
        for part in (".board2 {", ".dep {", ".empt {", ".fg {", ".fr {"):
            self.assertIn(part, self.css)
        self.assertEqual(
            (self.msgs["q.overview_h"], self.msgs["art.by_train"]),
            ("Табло очередей", "по поездам · прибывшие свёрнуты"),
        )
        # the board's data: the team's empty queues, and the merge queue with nothing open, go to its empty line
        _, rows = self.web.json("/api/queues")
        self.assertEqual(
            [r["key"] for r in rows if r["n"] == 0], ["merge", "tstack", "agents", "ballots", "decisions", "principles"]
        )

    def test_no_style_anywhere(self):
        # the CSP lets no style attribute in: none in the markup, none in a string the script builds
        self.assertNotRegex(self.html, r"""\sstyle\s*=\s*["'\\]""")
        self.assertNotIn('setAttribute("style"', self.js)


class WebLangTest(WebBase):
    """The viewer's language: a small «RU · EN» switch in the top line; the page and its API answer in the language
    asked (?lang=), the run's when none; the texts people wrote into the depot stay as written; the choice lives in the
    viewer's browser and writes nothing to the depot.
    """

    def test_the_page_and_its_api_in_the_language_asked(self):
        from depot2.modules.railway.cars import labels as stage_labels
        from depot2.modules.railway.cars import lifecycle as stage_lifecycle

        for lang in i18n.LANGS:
            html = self.web.get("/?lang=" + lang)[2].decode("utf-8")
            self.assertIn('<html lang="%s">' % lang, html)  # noqa: UP031
            self.assertEqual(page_messages(html), i18n.web_messages(lang))
            code, m = self.web.json("/api/meta?lang=" + lang)
            self.assertEqual(code, 200, m)
            with i18n.using(lang):
                want = [stage_labels.stage_name(s) for s in stage_lifecycle.STAGES]
            self.assertEqual([x["ru"] for x in m["stages"]], want)
        self.assertEqual(
            [x["ru"] for x in self.web.json("/api/meta?lang=en")[1]["stages"] if x["stage"] == "build"], ["build"]
        )
        # none asked, or not a language: the run's (Russian here); the run's language itself is untouched
        for q in ("", "?lang=xx", "?lang="):
            self.assertIn('<html lang="ru">', self.web.get("/" + q)[2].decode("utf-8"))
            self.assertEqual(
                [x["ru"] for x in self.web.json("/api/meta" + q)[1]["stages"] if x["stage"] == "build"], ["сборка"]
            )
        self.assertEqual(i18n.language(), "ru")
        # the data people wrote stay as written: a car's title is the same in both
        en, ru = self.web.json("/api/tracks?lang=en")[1], self.web.json("/api/tracks?lang=ru")[1]
        self.assertEqual(
            [c["title"] for t in en["tracks"] for c in t["cars"]], [c["title"] for t in ru["tracks"] for c in t["cars"]]
        )
        self.assertIn("вагон 0", [c["title"] for t in en["tracks"] for c in t["cars"]])
        # the CSP hashes the same blocks whatever the language
        self.assertEqual(
            self.web.get("/?lang=en")[1]["Content-Security-Policy"],
            self.web.get("/?lang=ru")[1]["Content-Security-Policy"],
        )

    def test_a_threads_language_is_its_own(self):
        seen = {}

        def other():
            with i18n.using("en"):
                seen["in"] = i18n.language()
            seen["after"] = i18n.language()

        th = threading.Thread(target=other)
        with i18n.using("ru"):
            th.start()
            th.join()
            seen["here"] = i18n.language()
        self.assertEqual((seen["in"], seen["here"]), ("en", "ru"))
        with i18n.using(None):  # none: the run's, as without it
            self.assertEqual(i18n.language(), i18n.language())

    def test_the_switch_is_in_the_top_line_and_the_choice_writes_nothing(self):
        html = self.web.get("/")[2].decode("utf-8")
        top = html[html.index('<header class="top">') : html.index("</header>")]
        fresh = top[top.index('<span class="fresh">') :]
        self.assertIn('<span class="lang" role="group"', fresh)  # beside the time and «view only»
        self.assertEqual(re.findall(r'data-lang="([a-z]+)"', top), sorted(i18n.LANGS, reverse=True))  # RU · EN
        js = html[html.index("<script>") + len("<script>") : html.index("</script>\n</body>")]
        for part in (
            'const LANGS = ["ru", "en"], LANG_KEY = "depot2.lang";',
            "try { const l = localStorage.getItem(LANG_KEY); return LANGS.includes(l) ? l : null; } catch (e) { return null; }",
            "try { localStorage.setItem(LANG_KEY, l); } catch (e) {",
            'if (LANG_Q) path += (path.includes("?") ? "&" : "?") + "lang=" + LANG_Q;',
            'const lb = e.target.closest(".lang [data-lang]");',
        ):
            self.assertIn(part, js)
        self.assertEqual(
            sorted(
                LANGS for LANGS in re.search(r"const LANGS = \[([^\]]*)\]", js).group(1).replace('"', "").split(", ")
            ),
            sorted(i18n.LANGS),
        )
        self.assertEqual(
            (page_messages(html)["top.lang"], page_messages(html)["lang.en"]), ("язык веб-вида", "английский")
        )
        before = tree_hash(self.t.dir)
        for path in (
            "/?lang=en",
            "/api/meta?lang=en",
            "/api/board?lang=en",
            "/api/agents?lang=en",
            "/api/queues?lang=en",
            "/api/trains?lang=ru",
            "/api/car/tr-0001:0?lang=en",
        ):
            self.assertEqual(self.web.get(path)[0], 200, path)
        self.assertEqual(tree_hash(self.t.dir), before)  # nothing written
        self.assertEqual(i18n.language(), "ru")  # the run's language as it was


class ReexecTest(unittest.TestCase):
    WAIT_S = 30  # the most a step waits for the server: a loaded machine is slow, never wrong

    def test_a_code_change_re_executes_the_server_on_its_socket(self):
        WAIT_S = self.WAIT_S
        tmp = tempfile.mkdtemp(prefix="team-web-reexec-")
        try:
            code = os.path.join(tmp, "code")
            os.makedirs(code)
            src = os.path.dirname(HERE)
            shutil.copytree(
                os.path.join(src, "depot2"), os.path.join(code, "depot2"), ignore=shutil.ignore_patterns("__pycache__")
            )
            state = os.path.join(tmp, "state")
            os.makedirs(state)
            env = dict(os.environ, DEPOT2_BACKUP="off", DEPOT2_FSYNC="0")
            env.pop(webui.FD_ENV, None)
            p = subprocess.Popen(
                [sys.executable, os.path.join(code, "depot2", "__main__.py"), "--state", state, "web", "--port", "0"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                universal_newlines=True,
            )
            try:
                port = int(p.stdout.readline().split("127.0.0.1:")[1].split("/")[0])

                def get(path):
                    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
                    try:
                        c.request("GET", path, headers={"Host": "127.0.0.1:%d" % port})  # noqa: UP031
                        r = c.getresponse()
                        return r.status, dict(r.getheaders()), r.read()
                    finally:
                        c.close()

                def until(what, done, cut=False):
                    """GET /api/meta again until done(status, headers, body), at most WAIT_S: the server looks at its
                    code once a CODE_CHECK_S, whenever a request finds that long past — no sleep guesses when. cut: a
                    connection the re-exec cuts is one more try.
                    """
                    end = time.monotonic() + WAIT_S
                    while True:
                        try:
                            got = get("/api/meta")
                        except (ConnectionError, OSError):
                            if not cut:
                                raise
                            got = None
                        if got is not None and done(*got):
                            return got
                        self.assertLess(time.monotonic(), end, what)
                        time.sleep(0.05)

                code0, _, body = get("/api/meta")
                self.assertEqual(code0, 200)
                meta0 = json.loads(body)["code"]
                self.assertIsNone(meta0["commit"])  # a copy outside git: its stamp only
                # new code on disk: a file of it changes (as a pull of main does)
                with open(os.path.join(code, "depot2", "webui.py"), "a") as f:
                    f.write("\n# a change\n")
                # the old process answers as before until it looks, then sends the browser back — the 307 written
                # before it re-executes (a cut connection here fails the test)
                st, h, _ = until("the old process's 307", lambda st, h, b: st != 200)
                self.assertEqual((st, h["Location"]), (307, "/api/meta"))
                st, _, body = until("the new code's answer", lambda st, h, b: st == 200, cut=True)
                meta1 = json.loads(body)["code"]
                self.assertEqual(meta1["pid"], meta0["pid"])  # the same process, exec'd
                self.assertNotEqual(meta1["stamp"], meta0["stamp"])
                self.assertEqual(meta1["stamp"], webui.code_stamp(code))
                self.assertEqual(get("/api/tracks")[0], 200)  # an API of the new code, on the same port
                # code that does not compile is not run: the old one keeps serving and says why
                with open(os.path.join(code, "depot2", "webui.py"), "a") as f:
                    f.write("\ndef broken(:\n")
                st, _, body = until(
                    "the broken code named", lambda st, h, b: st != 200 or json.loads(b)["code"]["broken"]
                )
                self.assertEqual(st, 200)
                meta2 = json.loads(body)["code"]
                self.assertEqual(meta2["stamp"], meta1["stamp"])
                self.assertIn("depot2/webui.py", meta2["broken"])
            finally:
                p.terminate()
                out, _err = p.communicate(timeout=10)
            self.assertIn("код изменился — перезапускаюсь", out)
            self.assertIn("перезапущен на новом коде (код вне git", out)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class CodeFilesTest(unittest.TestCase):
    """What follow_code watches: the code's files as they are on disk, an edit not committed too — every .py of the
    package at any depth (the catalogs: the strings /api/meta and the page carry) and every file of depot2/web/.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="team-web-code-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        shutil.copytree(
            os.path.join(os.path.dirname(HERE), "depot2"),
            os.path.join(self.tmp, "depot2"),
            ignore=shutil.ignore_patterns("__pycache__"),
        )

    def change(self, rel):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a") as f:
            f.write("\n# a change\n")

    def test_every_py_of_the_package_and_the_page_count_and_nothing_else(self):
        files = {os.path.relpath(f, self.tmp) for f in webui.code_files(self.tmp)}
        for rel in (
            "depot2/webui.py",
            "depot2/catalogs/en.py",
            "depot2/catalogs/ru.py",
            "depot2/executors/cli_agent.py",
            "depot2/web/index.html",
        ):
            self.assertIn(rel, files)
        s0 = webui.code_stamp(self.tmp)
        for rel in (
            "depot2/__pycache__/webui.cpython-38.pyc",
            "depot2/catalogs/__pycache__/en.cpython-38.pyc",
            "depot2/NOTES.txt",
        ):
            self.change(rel)
            self.assertEqual(webui.code_stamp(self.tmp), s0, rel)
        for rel in ("depot2/catalogs/en.py", "depot2/web/index.html", "depot2/catalogs/fr.py", "depot2/webui.py"):
            self.change(rel)
            s1 = webui.code_stamp(self.tmp)
            self.assertNotEqual(s1, s0, rel)
            s0 = s1

    def test_a_server_that_follows_its_code_sees_a_catalog_edit(self):
        t = helpers.TempState()
        self.addCleanup(t.close)
        srv = webui.Server(t.state, port=0, code_root=self.tmp, follow_code=True)
        self.addCleanup(srv.server_close)
        srv._checked = 0
        self.assertFalse(srv.code_changed())
        self.change("depot2/catalogs/en.py")
        srv._checked = 0
        self.assertTrue(srv.code_changed())
        self.assertIsNone(srv.broken)


class WebHostsTest(WebBase):
    """The config's `web.hosts`: more names of this computer for the Host check, each with the server's port. The
    peer check and the socket stay as they were: loopback only.
    """

    def served(self, *sets):
        w = Served(
            self.t.state, self.sets + list(sets), read_dirs=self.dirs, doc_base=self.scratch, docs_base=self.scratch
        )
        self.addCleanup(w.close)
        return w

    def test_an_empty_list_is_as_before(self):
        self.assertEqual(self.t.cfg["web"], {"hosts": []})  # the default
        for w in (self.web, self.served("web.hosts=[]")):
            p = w.port
            self.assertEqual((w.srv.names, w.srv.dropped, w.srv.urls), ([], [], []))
            self.assertEqual(w.srv.hosts, {"127.0.0.1:%d" % p, "localhost:%d" % p, "[::1]:%d" % p})  # noqa: UP031
            for host, code in (
                ("127.0.0.1:%d" % p, 200),  # noqa: UP031
                ("localhost:%d" % p, 200),  # noqa: UP031
                ("mybox.local:%d" % p, 403),  # noqa: UP031
                ("mybox.local", 403),
                ("evil.example:%d" % p, 403),  # noqa: UP031
            ):
                self.assertEqual(w.get("/api/meta", host=host)[0], code, host)

    def test_a_listed_name_with_the_servers_port(self):
        w = self.served('web.hosts=["mybox.local", "Depot.Example"]')
        p = w.port
        self.assertEqual(w.srv.urls, ["http://mybox.local:%d/" % p, "http://depot.example:%d/" % p])  # noqa: UP031
        self.assertEqual(w.get("/", host="mybox.local:%d" % p)[0], 200)  # noqa: UP031
        for host in (
            "mybox.local:%d" % p,  # noqa: UP031
            "MYBOX.Local:%d" % p,  # noqa: UP031
            "depot.example:%d" % p,  # noqa: UP031
            "127.0.0.1:%d" % p,  # noqa: UP031
            "localhost:%d" % p,  # noqa: UP031
        ):
            code, j = w.get("/api/meta", host=host)[0::2]
            self.assertEqual((code, json.loads(j.decode("utf-8"))["name"]), (200, "depot2"), host)
        for host in (
            "mybox.local:%d" % (p + 1),  # noqa: UP031
            "mybox.local:80",
            "mybox.local",
            "mybox.local:%d:1" % p,  # noqa: UP031
            "other.local:%d" % p,  # noqa: UP031
            "evil.example:%d" % p,  # noqa: UP031
            "xmybox.local:%d" % p,  # noqa: UP031
            "mybox.local.evil.example:%d" % p,  # noqa: UP031
            "mybox.local.:%d" % p,  # noqa: UP031
        ):
            code, _, body = w.get("/api/board", host=host)
            self.assertEqual(code, 403, host)
            self.assertNotIn(b"columns", body)
        self.assertEqual(w.srv.server_address[0], "127.0.0.1")  # a name never moves the socket

    def test_a_peer_from_outside_is_refused_whatever_the_name(self):
        hosts = 'web.hosts=["mybox.local"]'
        w = self.served(hosts)
        p = w.port
        names = ("mybox.local:%d" % p, "127.0.0.1:%d" % p, "localhost:%d" % p)  # noqa: UP031
        for addr in ("192.168.1.10", "10.0.0.5", "8.8.8.8", "0.0.0.0", "2001:db8::1", "::ffff:192.168.1.10"):
            for host in names:
                peer = Peer(addr, host)
                self.assertFalse(w.srv.authorize(peer), (addr, host))
                self.assertEqual(peer.sent, [403], (addr, host))
        for addr in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            for host in names:
                peer = Peer(addr, host)
                self.assertTrue(w.srv.authorize(peer), (addr, host))
                self.assertEqual(peer.sent, [])
            self.assertFalse(w.srv.authorize(Peer(addr, "other.local:%d" % p)), addr)  # noqa: UP031
        for host in ("0.0.0.0", "mybox.local", "192.168.1.10", "::"):  # and no name is an address to listen on
            with self.assertRaises(ValueError):
                webui.Server(self.t.state, sets=[*self.sets, hosts], port=0, host=host)
        ip = outside_ip()
        if ip:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(2)
            try:
                with self.assertRaises(OSError):
                    s.connect((ip, p))
            finally:
                s.close()

    def test_what_is_not_a_host_name_is_dropped(self):
        bad = [
            "",
            " ",
            "mybox local",
            " mybox.local",
            "mybox.local ",
            "mybox.local\n",
            "mybox.local:8765",
            "http://mybox.local",
            "mybox.local/",
            "a/b",
            "a\\b",
            "*",
            "*.local",
            "[::1]",
            "::1",
            "mybox..local",
            ".local",
            "mybox.local.",
            "-mybox.local",
            "mybox-.local",
            "my_box.local",
            "депо.local",
            "mybox.lo\u212aal",
            "a" * 64 + ".local",
            ".".join(["a" * 60] * 5),
            8765,
            None,
            True,
            ["mybox.local"],
            {"a": 1},
        ]
        self.assertEqual(webui.extra_hosts(bad), ([], bad))
        good = ["Mybox.LOCAL", "mybox.local", "localhost", "127.0.0.1", "a-b.c1.example", "a" * 63 + ".local"]
        self.assertEqual(webui.extra_hosts(good), (["mybox.local", "a-b.c1.example", "a" * 63 + ".local"], []))
        for value, want in (
            (None, ([], [])),
            ([], ([], [])),
            ("mybox.local", (["mybox.local"], [])),
            (5, ([], [5])),
            ({"mybox.local": 1}, ([], [{"mybox.local": 1}])),
        ):
            self.assertEqual(webui.extra_hosts(value), want, value)
        w = self.served('web.hosts=["mybox.local:8765", "bad name", "ok.local", "*"]')
        p = w.port
        self.assertEqual((w.srv.names, w.srv.dropped), (["ok.local"], ["mybox.local:8765", "bad name", "*"]))
        self.assertEqual(w.get("/api/meta", host="ok.local:%d" % p)[0], 200)  # noqa: UP031
        for host in (
            "mybox.local:%d" % p,  # noqa: UP031
            "mybox.local:8765",
            "mybox.local:8765:%d" % p,  # noqa: UP031
            "bad name:%d" % p,  # noqa: UP031
            "*:%d" % p,  # noqa: UP031
        ):
            self.assertEqual(w.get("/api/meta", host=host)[0], 403, host)
        self.assertEqual(self.served("web=mybox.local").srv.names, [])  # not an object: no names, no crash

    def test_the_names_are_read_from_the_config_at_the_start(self):
        path = os.path.join(self.t.dir, "config.json")
        self.assertFalse(os.path.exists(path))
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"web": {"hosts": ["mybox.local"]}}, f)
        w = self.served()
        self.assertEqual(w.get("/api/meta", host="mybox.local:%d" % w.port)[0], 200)  # noqa: UP031
        self.assertEqual(self.web.get("/api/meta", host="mybox.local:%d" % self.web.port)[0], 403)  # started before  # noqa: UP031
        os.remove(path)
        self.assertEqual(w.get("/api/meta", host="mybox.local:%d" % w.port)[0], 200)  # until it is restarted  # noqa: UP031
        again = self.served()
        self.assertEqual(again.get("/api/meta", host="mybox.local:%d" % again.port)[0], 403)  # noqa: UP031


class WebCliTest(unittest.TestCase):
    def test_cli_web_prints_the_address_and_serves(self):
        d = tempfile.mkdtemp(prefix="team-web-cli-")
        try:
            env = dict(os.environ, DEPOT2_BACKUP="off", DEPOT2_FSYNC="0")
            p = subprocess.Popen(
                [
                    sys.executable,
                    os.path.join(os.path.dirname(HERE), "depot2", "__main__.py"),
                    "--state",
                    d,
                    "web",
                    "--port",
                    "0",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                universal_newlines=True,
            )
            try:
                line = p.stdout.readline()
                self.assertRegex(line, r"^depot2: http://127\.0\.0\.1:\d+/ — только показ")
                port = int(line.split("127.0.0.1:")[1].split("/")[0])
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                c.request("GET", "/api/meta")
                r = c.getresponse()
                self.assertEqual((r.status, json.loads(r.read())["name"]), (200, "depot2"))
                c.close()
            finally:
                p.terminate()
                out, err = p.communicate(timeout=10)
            self.assertNotIn("web.hosts", out + err)  # no extra names: the one line, as before
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_the_web_command_prints_the_extra_names(self):
        d = tempfile.mkdtemp(prefix="team-web-cli-")
        try:
            env = dict(os.environ, DEPOT2_BACKUP="off", DEPOT2_FSYNC="0")
            p = subprocess.Popen(
                [
                    sys.executable,
                    os.path.join(os.path.dirname(HERE), "depot2", "__main__.py"),
                    "--state",
                    d,
                    "--set",
                    'web.hosts=["Mybox.local", "bad name"]',
                    "web",
                    "--port",
                    "0",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                universal_newlines=True,
            )
            try:
                first, second = p.stdout.readline(), p.stdout.readline()
                self.assertRegex(first, r"^depot2: http://127\.0\.0\.1:\d+/ — только показ")
                port = int(first.split("127.0.0.1:")[1].split("/")[0])
                self.assertEqual(
                    second,
                    "depot2: и по именам из web.hosts (этот же компьютер): "  # noqa: UP031
                    "http://mybox.local:%d/\n" % port,
                )
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
                c.putrequest("GET", "/api/meta", skip_host=True)
                c.putheader("Host", "mybox.local:%d" % port)  # noqa: UP031
                c.endheaders()
                r = c.getresponse()  # answered: the start's lines are all printed by now
                self.assertEqual((r.status, json.loads(r.read())["name"]), (200, "depot2"))
                c.close()
            finally:
                p.terminate()
                _, err = p.communicate(timeout=10)
            self.assertIn('warning: web.hosts: не имя хоста, пропущено: "bad name"', err)
        finally:
            shutil.rmtree(d, ignore_errors=True)


def outside_ip():
    """This machine's address on a network (not loopback), or None."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    return None if ip.startswith("127.") or ip == "0.0.0.0" else ip


def webui_state(root):
    from depot2.store import State

    return State(root)


if __name__ == "__main__":
    unittest.main()
