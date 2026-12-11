#!/usr/bin/env bash
# Temporary container, no production .env / DB connection. Tests use in-memory SQLite.
set -euo pipefail
cd /opt/ftmo
docker run --rm --name ftmo-linux-tests --cpus=2 --memory=4g \
    -v /opt/ftmo:/workspace:ro -w /tmp \
    -e PYTHONPATH=/workspace/backend:/workspace ftmo-api /bin/sh -c \
    'pip install --quiet "pytest>=8,<9" "httpx>=0.27,<1" "ruff>=0.9,<1" && python -m pytest -q /workspace/backend/tests -p no:cacheprovider && python -m ruff check --no-cache --config /workspace/backend/pyproject.toml /workspace/backend /workspace/backtest /workspace/scripts'
