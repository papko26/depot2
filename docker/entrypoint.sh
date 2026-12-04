#!/bin/bash
# The core server stays on loopback; nginx exposes only the read-only view.
set -eu

case "${1:-}" in
    demo)
        shift
        if [ ! -e "$DEPOT2_STATE" ]; then
            mkdir -p "$(dirname "$DEPOT2_STATE")"
            sh /app/examples/demo/make-demo.sh "$DEPOT2_STATE"
        fi
        ;;
    web)
        shift
        ;;
    *)
        exec python3 -m depot2 "$@"
        ;;
esac

if [ ! -d "$DEPOT2_STATE/.git" ]; then
    echo "No initialized depot at $DEPOT2_STATE. Run the container with 'init' first." >&2
    exit 1
fi

python3 /app/docker/render_nginx.py

python3 -m depot2 web --port 8766 "$@" &
web_pid=$!
proxy_pid=

cleanup() {
    trap - TERM INT
    kill -TERM "$web_pid" ${proxy_pid:+"$proxy_pid"} 2>/dev/null || true
    wait "$web_pid" ${proxy_pid:+"$proxy_pid"} 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' TERM INT

nginx -c /tmp/depot-nginx.conf -g 'daemon off;' &
proxy_pid=$!

# If either process stops, stop its partner and let Docker report the exit.
status=0
wait -n "$web_pid" "$proxy_pid" || status=$?
exit "$status"
