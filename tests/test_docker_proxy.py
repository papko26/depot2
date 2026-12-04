"""Validate proxy Host configuration without requiring Docker or a network."""

import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "docker" / "render_nginx.py"
spec = importlib.util.spec_from_file_location("depot_docker_proxy", SCRIPT)
proxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy)


class HostConfigTest(unittest.TestCase):
    def test_local_access_is_always_present(self):
        template = SCRIPT.with_name("nginx.conf").read_text(encoding="utf-8")
        config = proxy.render(template)
        self.assertIn("server_name localhost 127.0.0.1 ;", config)
        self.assertIn("return 403;", config)
        self.assertNotIn(proxy.MARKER, config)

    def test_configured_addresses_are_explicit_and_unique(self):
        self.assertEqual(
            proxy.extra_hosts("192.168.10.10 TERM term depot.local localhost 127.0.0.1"),
            ["192.168.10.10", "term", "depot.local"],
        )
        config = proxy.render("server_name localhost " + proxy.MARKER + ";", "term 192.168.10.10")
        self.assertEqual(config, "server_name localhost term 192.168.10.10;")

    def test_invalid_hosts_cannot_inject_config_or_open_wildcards(self):
        for host in (
            "*",
            "*.example.com",
            "term:8765",
            "http://term",
            "term;",
            "{",
            "}",
            "bad/name",
            "bad_name",
            "-term",
            "term-",
            "a..b",
            "a" * 64 + ".local",
        ):
            with self.subTest(host=host), self.assertRaises(ValueError):
                proxy.extra_hosts(host)

    def test_missing_or_duplicate_template_marker_fails(self):
        for template in ("server_name localhost;", proxy.MARKER + " " + proxy.MARKER):
            with self.assertRaises(ValueError):
                proxy.render(template)
