"""The message catalogs (depot2/i18n.py): en and ru hold the same keys with the same fields, every key the code names
is in them, no Russian text is left outside the Russian catalog, and the language follows the config and $DEPOT2_LANG.
"""

import argparse
import ast
import contextlib
import glob
import importlib
import io
import json
import os
import pkgutil
import re
import string
import tempfile
import unittest

import helpers

import depot2
from depot2 import config, i18n

ROOT = os.path.dirname(helpers.HERE)
PKG = os.path.join(ROOT, "depot2")
CYRILLIC = re.compile("[Ѐ-ӿ]")
# t("key"), i18n.t("key"), rx("in.key"), is_word(x, "in.key"), matches(x, "key"), forms("key"), message("key")
RE_KEY = re.compile(
    r"""(?:\bt|\bi18n\.t|\brx|\bforms|\bmessage)\(\s*["']([a-z0-9_.\-]*[a-z0-9_\-])["']\s*[,)]|"""
    r"""(?:\bis_word|\bmatches)\([^()]*?,\s*["']([a-z0-9_.\-]*[a-z0-9_\-])["']\)"""
)
RE_WEB_KEY = re.compile(r"""\bT\(\s*["']([A-Za-z0-9_.\-]+)["']""")


def fields(template):
    return sorted({f for _, f, _, _ in string.Formatter().parse(template) if f})


def variants(m):
    return list(m.values()) if isinstance(m, dict) else [m]


class CatalogTest(unittest.TestCase):
    def test_both_catalogs_hold_the_same_keys(self):
        en, ru = i18n.catalog("en"), i18n.catalog("ru")
        self.assertEqual(sorted(set(en) - set(ru)), [], "in en.py, not in ru.py")
        self.assertEqual(sorted(set(ru) - set(en)), [], "in ru.py, not in en.py")

    def test_every_message_has_the_same_fields_in_both(self):
        en, ru = i18n.catalog("en"), i18n.catalog("ru")
        for key in en:
            if key.startswith(i18n.INPUT):
                continue  # regex fragments, never formatted
            self.assertIsInstance(en[key], str, f"{key}: the English message is one string (no gender)")
            want = fields(en[key])
            for form in variants(ru[key]):
                self.assertEqual(fields(form), want, f"{key}: ru fields differ from en")
            if isinstance(ru[key], dict):
                self.assertEqual(sorted(ru[key]), ["f", "m"], f"{key}: a gender pair is f and m")
            for form in variants(en[key]) + variants(ru[key]):
                form.format(**{f.split(".")[0].split("[")[0]: "x" for f in want})  # braces balanced, fields named

    def test_the_input_words_compile(self):
        for key in i18n.catalog("en"):
            if key.startswith(i18n.INPUT):
                re.compile(i18n.rx(key))

    def test_every_key_the_code_names_is_in_the_catalog(self):
        en = i18n.catalog("en")
        missing = []
        for path in glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True):
            if os.sep + "catalogs" + os.sep in path:
                continue
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for m in RE_KEY.finditer(text):
                key = m.group(1) or m.group(2)
                if key not in en:
                    missing.append(f"{os.path.relpath(path, ROOT)}: {key}")
        with open(os.path.join(PKG, "web", "index.html"), encoding="utf-8") as f:
            page = f.read()
        web = i18n.web_messages("en")
        missing += [f"depot2/web/index.html: web.{k}" for k in RE_WEB_KEY.findall(page) if k not in web]
        self.assertEqual(missing, [])

    def test_every_label_family_resolves_in_both(self):
        for mod in pkgutil.walk_packages(depot2.__path__, "depot2."):
            if mod.name.startswith("depot2.catalogs") or mod.name == "depot2.__main__":
                continue
            m = importlib.import_module(mod.name)
            for name, v in vars(m).items():
                if isinstance(v, i18n.Labels):
                    for k in v:
                        for lang in i18n.LANGS:
                            self.assertIn(f"{v.prefix}.{k}", i18n.catalog(lang), f"{mod.name}.{name}")

    def test_no_russian_outside_the_russian_catalog(self):
        """The code, its comments and the web page are English; Russian lives in depot2/catalogs/ru.py alone."""
        bad = []
        paths = [*glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True), os.path.join(PKG, "web", "index.html")]
        for path in sorted(paths):
            if os.path.abspath(path) == os.path.join(PKG, "catalogs", "ru.py"):
                continue
            with open(path, encoding="utf-8") as f:
                for n, line in enumerate(f, 1):
                    if CYRILLIC.search(line):
                        bad.append("%s:%d" % (os.path.relpath(path, ROOT), n))  # noqa: UP031
        self.assertEqual(bad, [], "%d lines with Russian outside ru.py" % len(bad))  # noqa: UP031


# t(key, gender=None, lang=None, **fields): a field of one of these names would never reach the message
T_OWN = ("key", "gender", "lang")
# argparse reads these in a help line: each language's line holds the same
ARGPARSE_RX = re.compile(r"%\(\w+\)s|%%")
LATIN_WORDS = re.compile(r"[A-Za-z]{3,}")  # a word; a format string alone (%s, {}: {}) holds none


def _english(node):
    """A text written in the code itself: a string, an f-string, a %-format or a .format() of one, with words."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return bool(LATIN_WORDS.search(node.value))
    if isinstance(node, ast.JoinedStr):
        return any(_english(v) for v in node.values)
    if isinstance(node, ast.BinOp):
        return _english(node.left)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return _english(node.func.value)
    return False


def _is_t(node):
    f = node.func if isinstance(node, ast.Call) else None
    return (isinstance(f, ast.Name) and f.id == "t") or (isinstance(f, ast.Attribute) and f.attr == "t")


class ThroughTheCatalogTest(unittest.TestCase):
    """The command line's help and messages and the config's checks come from the catalogs, English and Russian; no
    text of them is left in the code, and --help speaks the depot's language.
    """

    def _tree(self, name):
        with open(os.path.join(PKG, name), encoding="utf-8") as f:
            return ast.parse(f.read())

    def test_no_message_field_is_named_as_a_parameter_of_t(self):
        bad = [
            f"{lang}: {k}"
            for lang in i18n.LANGS
            for k, m in i18n.catalog(lang).items()
            if not k.startswith(i18n.INPUT)
            for v in variants(m)
            if set(fields(v)) & set(T_OWN)
        ]
        self.assertEqual(bad, [])

    def test_the_help_lines_hold_the_same_argparse_fields(self):
        en, ru = i18n.catalog("en"), i18n.catalog("ru")
        for k in en:
            if k.startswith("cli."):
                self.assertEqual(ARGPARSE_RX.findall(en[k]), ARGPARSE_RX.findall(ru[k]), k)

    def test_every_help_line_comes_from_the_catalog(self):
        bad = []
        for name in ("cli.py", "priority.py"):
            for node in ast.walk(self._tree(name)):
                if isinstance(node, ast.Call):
                    for kw in node.keywords:
                        v = kw.value
                        if kw.arg in ("help", "description", "epilog") and not (
                            _is_t(v)
                            or isinstance(v, ast.Name)
                            or (isinstance(v, ast.Attribute) and v.attr == "SUPPRESS")
                        ):
                            bad.append(f"{name}:{node.lineno}")
        self.assertEqual(bad, [])

    def test_no_message_of_the_command_line_or_the_config_is_written_in_the_code(self):
        bad = []
        for name in ("cli.py", "config.py"):
            for node in ast.walk(self._tree(name)):
                said = []
                if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
                    said = node.exc.args[:1]
                elif isinstance(node, ast.Call):
                    f = node.func
                    fn = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
                    if fn in ("print", "warn", "append", "ArgumentTypeError", "error"):
                        said = node.args[:1]
                bad += [f"{name}:{node.lineno}" for a in said if _english(a)]
        self.assertEqual(bad, [])

    def test_no_function_that_binds_a_local_t_calls_t(self):
        """A local `t` (a track) hides the catalog's t() in its whole function: there it is i18n.t()."""
        bad = []
        for path in glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True):
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                in_comp = {
                    id(x)
                    for n in ast.walk(fn)
                    if isinstance(n, (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp))
                    for g in n.generators
                    for x in ast.walk(g.target)
                }
                binds = any(
                    isinstance(n, ast.Name) and n.id == "t" and isinstance(n.ctx, ast.Store) and id(n) not in in_comp
                    for n in ast.walk(fn)
                )
                calls = [
                    n.lineno
                    for n in ast.walk(fn)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "t"
                ]
                if binds and calls:
                    bad.append(f"{os.path.relpath(path, ROOT)}:{fn.name}: {calls}")
        self.assertEqual(bad, [])

    def test_help_speaks_the_depots_language(self):
        from depot2 import cli

        env = os.environ.pop(i18n.ENV, None)
        try:
            for lang in i18n.LANGS:
                with tempfile.TemporaryDirectory() as d:
                    with open(os.path.join(d, "config.json"), "w", encoding="utf-8") as f:
                        json.dump({"language": lang}, f)
                    out = io.StringIO()
                    with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as e:
                        cli.main(["--state", d, "db", "--help"])
                    self.assertEqual(e.exception.code, 0)
                    self.assertIn(i18n.t("cli.cmd.db.status", lang=lang), out.getvalue(), lang)
                    self.assertIn(i18n.t("cli.cmd.db.check", lang=lang), out.getvalue(), lang)
        finally:
            if env is not None:
                os.environ[i18n.ENV] = env
            i18n.configure()

    def test_a_config_check_speaks_the_depots_language(self):
        env = os.environ.pop(i18n.ENV, None)
        try:
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "config.json"), "w", encoding="utf-8") as f:
                    json.dump({"language": "ru", "lock": {"price": 0}}, f)
                with self.assertRaises(ValueError) as e:
                    config.load(d)
                self.assertEqual(str(e.exception), i18n.t("config.at_least_one", name="lock.price", lang="ru"))
        finally:
            if env is not None:
                os.environ[i18n.ENV] = env
            i18n.configure()


class LanguageTest(unittest.TestCase):
    def setUp(self):
        self.env = os.environ.get(i18n.ENV)

    def tearDown(self):
        if self.env is None:
            os.environ.pop(i18n.ENV, None)
        else:
            os.environ[i18n.ENV] = self.env
        i18n.configure()

    def test_english_is_the_default(self):
        os.environ.pop(i18n.ENV, None)
        self.assertEqual(config.DEFAULTS["language"], "en")
        self.assertEqual(i18n.configure(), "en")
        self.assertEqual(i18n.t("team.agree", gender="f"), "agrees")

    def test_the_config_key_and_the_env(self):
        os.environ.pop(i18n.ENV, None)
        self.assertEqual(i18n.configure("ru"), "ru")
        self.assertEqual(i18n.t("team.agree", gender="f"), "согласна")
        with self.assertRaises(ValueError):
            i18n.configure("fr")
        os.environ[i18n.ENV] = "en"
        self.assertEqual(i18n.configure("ru"), "en")  # the env beats the config
        os.environ[i18n.ENV] = "xx"
        with self.assertRaises(ValueError):
            i18n.configure("en")

    def test_a_bad_language_in_the_config_is_refused(self):
        cfg = config.load("/nonexistent")
        cfg["language"] = "fr"
        with self.assertRaises(ValueError):
            config.check(cfg)

    def test_gender_matters_only_to_russian(self):
        self.assertEqual(i18n.t("team.agree", gender="m", lang="ru"), "согласен")
        self.assertEqual(i18n.t("team.agree", gender="f", lang="ru"), "согласна")
        self.assertEqual(i18n.t("team.agree", gender="m", lang="en"), i18n.t("team.agree", gender="f", lang="en"))

    def test_words_are_read_in_every_language(self):
        self.assertTrue(
            i18n.is_word("Род: мужской", "in.spec_gender") or re.search(i18n.rx("in.spec_gender"), "Род: мужской")
        )
        self.assertTrue(re.search(i18n.rx("in.spec_gender"), "Grammatical gender: f"))


# the English word «slot» as prose: never a {field}, a config key (stack.slots, default_slots), a flag (--slots) or code
SLOT_WORD = re.compile(r"(?<![{._\w`-])slots?(?![\w}_`])", re.IGNORECASE)


def _parsers(p):
    """The parser and every subparser under it, each once."""
    yield p
    for a in p._actions:
        if isinstance(a, argparse._SubParsersAction):
            seen = set()
            for sp in a.choices.values():
                if id(sp) not in seen:
                    seen.add(id(sp))
                    yield from _parsers(sp)


class LinesWordsTest(unittest.TestCase):
    """The stack's slots are lines («пути») in every message, help and text, not only in the web view, and the stage
    queued is «в очереди» in Russian («на путях» would say «on the lines»); the data keep `slots` and `queued`.
    """

    def setUp(self):
        self.env = os.environ.get(i18n.ENV)

    def tearDown(self):
        if self.env is None:
            os.environ.pop(i18n.ENV, None)
        else:
            os.environ[i18n.ENV] = self.env
        i18n.configure()

    def test_no_catalog_string_says_slot(self):
        for lang in i18n.LANGS:
            bad = [
                k
                for k, m in i18n.catalog(lang).items()
                if not k.startswith(i18n.INPUT)
                for v in variants(m)
                if "слот" in v.lower() or SLOT_WORD.search(v)
            ]
            self.assertEqual(bad, [], lang)

    def test_no_cli_help_says_slot(self):
        from depot2 import cli

        for lang in i18n.LANGS:
            os.environ[i18n.ENV] = lang
            i18n.configure()
            helps = [p.format_help() for p in _parsers(cli.build_parser())]
            self.assertGreater(len(helps), 100)
            bad = [h.split("\n", 1)[0] for h in helps if "слот" in h.lower() or SLOT_WORD.search(h)]
            self.assertEqual(bad, [], lang)
            # the old flag still works beside the new word
            ap = cli.build_parser()
            for flag in ("--lines", "--slots"):
                a = ap.parse_args(["trains", "add", "--name", "x", "--title", "x", flag, "max 2"])
                self.assertEqual(a.slots, "max 2")
                a = ap.parse_args(["trains", "set", "x", flag, "all-free"])
                self.assertEqual(a.slots, "all-free")

    def test_the_stage_queued_reads_in_the_queue(self):
        from depot2.modules.railway.cars import labels as stage_labels

        self.assertEqual(i18n.t("stage.queued", lang="ru"), "в очереди")
        self.assertEqual(i18n.t("stage.queued", lang="en"), "queued")
        for key in ("tracks.stage_legend", "stack.stage_legend"):
            self.assertIn("→ приёмка → в очереди → в пути →", i18n.t(key, lang="ru"))
        self.assertTrue(i18n.t("cli.help.agents_role", lang="ru").endswith("mergefix — приёмка, в очереди"))
        self.assertIn("**В очереди — мердж-очередь", i18n.t("merge.stack_heading", n=1, lang="ru"))
        # no Russian message names the stage by its old name any more; the old name typed is still read
        self.assertEqual(
            [
                k
                for k, m in i18n.catalog("ru").items()
                if not k.startswith(i18n.INPUT)
                for v in variants(m)
                if any(w in v.lower() for w in ("→ на путях", "на путях →", "«на путях»", "приёмка, на путях"))
            ],
            [],
        )
        for typed in ("в очереди", "В очереди", "на путях", "На  путях", "queued"):
            self.assertEqual(stage_labels.parse_stage(typed), "queued", typed)


if __name__ == "__main__":
    unittest.main()
