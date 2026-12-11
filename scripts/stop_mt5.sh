#!/usr/bin/env bash
# Graceful terminal shutdown, then release only this dedicated Wine prefix.
set -euo pipefail
test "$(id -un)" = ftmodeploy
test "${WINEPREFIX:-}" = /home/ftmodeploy/.mt5
wineboot --end-session --shutdown
for attempt in $(seq 1 20); do
    if ! pgrep -u "$(id -u)" -x terminal64.exe >/dev/null; then
        # Wine device helpers can ignore SIGTERM after the terminal has exited.
        # WINEPREFIX scopes wineserver to FTMO, not another application's Wine.
        exec wineserver -k
    fi
    sleep 1
done
echo 'MT5 did not exit cleanly; systemd timeout policy remains in control.' >&2
exit 1
