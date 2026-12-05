#!/usr/bin/env bash
# Runs each time VS Code connects: serves the two Simuground launch pages.
# Started now (not at codespace start) so VS Code sees ports 8000 and 8001 open
# and opens them in the browser. If they're already up, it leaves them alone.
HERE="$(cd "$(dirname "$0")" && pwd)"
LOG=/tmp/simuground-launchpad.log

if curl -sf -o /dev/null http://127.0.0.1:8000/healthz 2>/dev/null; then
  echo "▸ Simuground launch pages already running (ports 8000, 8001)."
  exit 0
fi

# Fully detached, so the server outlives this lifecycle hook.
if command -v setsid >/dev/null 2>&1; then
  setsid nohup python "$HERE/launchpad.py" </dev/null >"$LOG" 2>&1 &
else
  nohup python "$HERE/launchpad.py" </dev/null >"$LOG" 2>&1 &
fi
disown 2>/dev/null || true

for _ in $(seq 1 10); do
  sleep 1
  if curl -sf -o /dev/null http://127.0.0.1:8000/healthz 2>/dev/null; then
    echo "✓ Simuground launch pages are up: port 8000 (watch) and 8001 (your agent)."
    exit 0
  fi
done
echo "⚠ The launch pages did not start; see $LOG"
exit 0  # never fail the lifecycle hook
