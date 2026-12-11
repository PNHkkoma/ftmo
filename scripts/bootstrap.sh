#!/usr/bin/env sh
set -eu
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env. Replace every CHANGE_ME value, then rerun this script."
    exit 1
fi
if grep -q 'CHANGE_ME' .env; then
    echo "Refusing to start with placeholder secrets in .env."
    exit 1
fi
docker compose up -d --build
curl --fail http://127.0.0.1:8000/health
