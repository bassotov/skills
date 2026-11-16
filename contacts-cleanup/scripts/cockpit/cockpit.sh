#!/bin/bash
# Manage the cockpit server as a background daemon.
#   cockpit.sh start [workspace]   start (idempotent) and open the browser
#   cockpit.sh stop  [workspace]
#   cockpit.sh status|url [workspace]
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
W="${2:-$HOME/ContactsCleanup}"
W="${W/#\~/$HOME}"
INFO="$W/.cockpit.json"
mkdir -p "$W"

running() {
  [ -f "$INFO" ] || return 1
  local pid; pid=$(python3 -c "import json;print(json.load(open('$INFO'))['pid'])" 2>/dev/null) || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  # a recycled pid (after a reboot) must not look like a live cockpit: the server has to answer too
  curl -fsS --max-time 2 "$(url)api/health" >/dev/null 2>&1
}
url() { python3 -c "import json;print(json.load(open('$INFO'))['url'])"; }

case "${1:-status}" in
  start)
    if ! running; then
      nohup python3 "$HERE/server.py" --workspace "$W" > "$W/.cockpit.log" 2>&1 &
      for _ in $(seq 1 40); do running && break; sleep 0.25; done
    fi
    running || { echo "failed to start — see $W/.cockpit.log"; exit 1; }
    echo "$(url)"
    [ "${NO_OPEN:-}" = "1" ] || open "$(url)"
    ;;
  stop)
    if running; then kill "$(python3 -c "import json;print(json.load(open('$INFO'))['pid'])")"; echo stopped; else echo "not running"; fi
    ;;
  url) running && url || { echo "not running"; exit 1; } ;;
  status) running && echo "running at $(url)" || echo "not running" ;;
  *) echo "usage: cockpit.sh start|stop|status|url [workspace]"; exit 1 ;;
esac
