#!/usr/bin/env bash
# Only ftmodeploy runs Wine. Installer is the official MetaQuotes download.
set -euo pipefail
test "$(id -un)" = ftmodeploy
export DISPLAY=:99
export XAUTHORITY=/home/ftmodeploy/.vnc/Xauthority
export WINEPREFIX=/home/ftmodeploy/.mt5
export WINEDEBUG=-all
umask 077
winecfg -v=win11
wine /home/ftmodeploy/install/mt5setup.exe /auto '/path:C:\MT5'
echo MT5_INSTALLER_EXITED
