#!/usr/bin/env sh
# Triển khai Gold Academy trên server (chạy trong thư mục dự án, ví dụ /opt/ftmo).
set -eu
mkdir -p data/market
docker compose config --quiet
docker compose build api
docker compose up -d --remove-orphans api
sleep 5
docker compose ps
curl -fsS "http://127.0.0.1:${ACADEMY_PORT:-8000}/health"
echo
