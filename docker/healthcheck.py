"""Check the public proxy and a state-reading endpoint, not just its TCP socket."""

import json
import urllib.request


def main():
    # Ignore proxy environment variables: this request stays in the container.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open("http://127.0.0.1:8765/api/trains", timeout=3) as response:
        data = json.load(response)
    if not isinstance(data.get("trains"), list):
        raise SystemExit("The trains API did not return a depot.")


if __name__ == "__main__":
    main()
