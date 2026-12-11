#!/usr/bin/env bash
# Run as root on the dedicated Ubuntu 22.04 bot host. Does not reboot or upgrade the OS.
set -euo pipefail
. /etc/os-release
if [[ "$ID" != ubuntu || "$VERSION_ID" != 22.04 || "$(uname -m)" != x86_64 ]]; then
    echo 'This reviewed installer supports Ubuntu 22.04 amd64 only.' >&2
    exit 1
fi
dpkg --add-architecture i386
install -m 0755 -d /etc/apt/keyrings
curl --fail --silent --show-error --location https://dl.winehq.org/wine-builds/winehq.key \
    --output /etc/apt/keyrings/ftmo-winehq.asc
install -m 0644 /opt/ftmo-setup/ftmo-winehq.sources /etc/apt/sources.list.d/ftmo-winehq.sources
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install --install-recommends -y \
    winehq-staging openbox xterm xauth x11-utils xdotool scrot dbus-x11 fonts-liberation
wine --version
echo WINE_INSTALL_COMPLETE
