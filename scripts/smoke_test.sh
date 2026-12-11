#!/usr/bin/env sh
set -eu
curl --fail http://127.0.0.1:8000/health
docker compose ps --status running
