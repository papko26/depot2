"""Render an explicit Host allowlist for the container's read-only proxy."""

import os
import re
from pathlib import Path


HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*")
MARKER = "__DEPOT2_WEB_HOSTS__"


def extra_hosts(value):
    """Accept IPv4 addresses and DNS names, never nginx syntax or wildcard hosts."""
    names = []
    for word in value.split():
        name = word.lower()
        if len(name) > 253 or not HOST.fullmatch(name):
            raise ValueError("DEPOT2_WEB_HOSTS expects IPv4 addresses or DNS names without ports: %r" % word)
        if name not in ("localhost", "127.0.0.1") and name not in names:
            names.append(name)
    return names


def render(template, hosts=""):
    if template.count(MARKER) != 1:
        raise ValueError("The nginx template must contain one Host allowlist marker.")
    return template.replace(MARKER, " ".join(extra_hosts(hosts)))


def main():
    template = Path(__file__).with_name("nginx.conf").read_text(encoding="utf-8")
    config = render(template, os.environ.get("DEPOT2_WEB_HOSTS", ""))
    Path("/tmp/depot-nginx.conf").write_text(config, encoding="utf-8")


if __name__ == "__main__":
    main()
