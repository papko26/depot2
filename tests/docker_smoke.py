"""Opt-in container integration check: python3 tests/docker_smoke.py depot2:local.

Requires a prebuilt image and access to Docker. Uses its own container and volume;
never touches the Compose depot or calls GitHub/executors.
"""

import http.client
import json
import subprocess
import sys
import time
import uuid


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def request(port, path, method="GET", host=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        headers = {"Host": host} if host else {}
        conn.request(method, path, headers=headers)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def wait_ready(name):
    # Cold demo seeding performs durable writes; allow slow Docker volumes.
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        state = json.loads(docker("inspect", name))[0]["State"]
        if not state["Running"]:
            raise AssertionError("Container exited:\n" + docker("logs", name))
        if state.get("Health", {}).get("Status") == "healthy":
            return
        time.sleep(1)
    raise AssertionError("Container did not become healthy:\n" + docker("logs", name))


def main(image):
    name = "depot2-smoke-" + uuid.uuid4().hex[:12]
    volume = name + "-data"
    docker("volume", "create", volume)
    try:
        docker(
            "run",
            "--detach",
            "--name",
            name,
            "--publish",
            "127.0.0.1::8765",
            "--env",
            "DEPOT2_LANG=ru",
            "--env",
            "DEPOT2_WEB_HOSTS=depot.test 192.0.2.10",
            "--volume",
            volume + ":/data",
            image,
        )
        wait_ready(name)
        port = int(docker("port", name, "8765/tcp").rsplit(":", 1)[1])
        print("Container healthy; checking the UI and APIs", flush=True)
        assert docker("exec", name, "id", "-u") == "10001"
        storage = json.loads(docker("exec", name, "python3", "-m", "depot2", "db", "status"))
        assert storage["backend"] == "sqlite" and not storage["embeddings"]["enabled"]
        assert json.loads(docker("exec", name, "python3", "-m", "depot2", "db", "check")) == {"integrity": "ok"}
        docker(
            "exec",
            name,
            "python3",
            "-c",
            "import sqlite3; from pathlib import Path; "
            "db = sqlite3.connect('file:/data/depot/depot.sqlite3?mode=ro', uri=True); "
            "assert db.execute('PRAGMA user_version').fetchone()[0] == 2; "
            "assert not db.execute(\"SELECT 1 FROM sqlite_master WHERE name='documents'\").fetchall(); "
            "assert db.execute('SELECT count(*) FROM tracks').fetchone()[0] == 2; "
            "assert db.execute('SELECT count(*) FROM cars').fetchone()[0] == 5; "
            "assert db.execute('SELECT count(*) FROM trains WHERE state IS NOT NULL').fetchone()[0] == 2; "
            "assert not list(Path('/data/depot').rglob('*.jsonl')); "
            "assert [p.name for p in Path('/data/depot').rglob('*.json')] == ['config.json']",
        )

        code, body = request(port, "/")
        assert code == 200 and b'<html lang="ru">' in body
        for path in (
            "/api/meta",
            "/api/board",
            "/api/stack",
            "/api/merge",
            "/api/agents",
            "/api/principles",
            "/api/decisions",
            "/api/car/tr-0001:0",
        ):
            code, body = request(port, path)
            assert code == 200, (path, code, body)
            json.loads(body)
        code, body = request(port, "/api/trains")
        assert code == 200
        assert {t["name"] for t in json.loads(body)["trains"]} == {"search-v1", "accounts"}
        code, body = request(port, "/api/search?q=ranking&type=car")
        assert code == 200 and json.loads(body)["results"][0]["ref"] == "tr-0001:0"
        assert request(port, "/api/search?q=ranking&limit=0")[0] == 400
        assert request(port, "/api/tracks", "POST")[0] == 405
        assert request(port, "/api/tracks", host=f"depot.test:{port:d}")[0] == 200
        assert request(port, "/api/tracks", host=f"192.0.2.10:{port:d}")[0] == 200
        assert request(port, "/api/tracks", host="evil.example")[0] == 403

        docker("exec", name, "python3", "-m", "depot2", "tracks", "add", "--title", "Docker persistence")
        before = docker("exec", name, "git", "-C", "/data/depot", "rev-parse", "HEAD")
        print("Checking persistent state after restart", flush=True)
        docker("restart", "--time", "5", name)
        wait_ready(name)
        # Docker may allocate a different ephemeral published port on restart.
        port = int(docker("port", name, "8765/tcp").rsplit(":", 1)[1])
        assert docker("exec", name, "git", "-C", "/data/depot", "rev-parse", "HEAD") == before
        code, body = request(port, "/api/tracks")
        assert code == 200
        assert [t["title"] for t in json.loads(body)["tracks"]] == ["Search", "Accounts", "Docker persistence"]
        code, body = request(port, "/api/search?q=Docker")
        assert code == 200 and json.loads(body)["results"][0]["ref"] == "tr-0003"
        snapshot = json.loads(docker("exec", name, "python3", "-m", "depot2", "db", "backup", "/tmp/snapshot.sqlite3"))
        assert snapshot["integrity"] == "ok"

        docker("stop", "--time", "5", name)
        state = json.loads(docker("inspect", name))[0]["State"]
        assert not state["Running"] and state["ExitCode"] == 0, state
        print("OK: non-root startup, Russian UI, APIs, FTS5, SQLite persistence/backup and clean shutdown")
    except Exception:
        subprocess.run(["docker", "logs", name], check=False)
        raise
    finally:
        subprocess.run(["docker", "rm", "--force", name], stdout=subprocess.DEVNULL, check=False)
        subprocess.run(["docker", "volume", "rm", volume], stdout=subprocess.DEVNULL, check=False)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "depot2:local")
