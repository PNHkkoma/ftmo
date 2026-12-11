#!/usr/bin/env sh
set -eu
test -f .env
if grep -q 'CHANGE_ME' .env; then
    echo "Refusing to deploy with placeholder secrets in .env."
    exit 1
fi
docker compose config --quiet
docker compose build api auto-trainer
docker compose up -d postgres redis api auto-trainer
docker compose ps
