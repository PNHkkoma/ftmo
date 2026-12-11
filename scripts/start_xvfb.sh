#!/usr/bin/env bash
set -euo pipefail
umask 077
export DISPLAY=:99
export XAUTHORITY=/home/ftmodeploy/.vnc/Xauthority
mkdir -p /home/ftmodeploy/.vnc
touch "$XAUTHORITY"
xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(mcookie)"
exec /usr/bin/Xvfb "$DISPLAY" -screen 0 1280x1024x24 -nolisten tcp -auth "$XAUTHORITY"
