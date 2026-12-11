#!/usr/bin/env bash
# Restore only into an isolated, temporary PostgreSQL instance. Never production.
set -euo pipefail
backup_file=$(realpath -- "${1:?Pass the exact database.sql.gz backup path}")
case "$backup_file" in
    /opt/ftmo/backups/*/database.sql.gz) ;;
    *) echo 'Backup must be /opt/ftmo/backups/<stamp>/database.sql.gz' >&2; exit 1 ;;
esac
test -s "$backup_file"
gzip -t "$backup_file"
restore_container=$(docker run --detach --rm --network none --cpus=1 --memory=1g \
    --tmpfs /var/lib/postgresql/data:rw,size=512m \
    -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16-alpine)
trap 'docker stop "$restore_container" >/dev/null' EXIT
ready=false
for attempt in $(seq 1 30); do
    if docker exec "$restore_container" pg_isready -U postgres >/dev/null 2>&1; then
        ready=true
        break
    fi
    sleep 1
done
test "$ready" = true
docker exec "$restore_container" psql -U postgres -v ON_ERROR_STOP=1 \
    -c 'CREATE ROLE ftmo LOGIN' -c 'CREATE DATABASE ftmo OWNER ftmo' >/dev/null
gzip -dc "$backup_file" | docker exec -i "$restore_container" \
    psql -U ftmo -d ftmo -v ON_ERROR_STOP=1 >/dev/null
tables=$(docker exec "$restore_container" psql -U ftmo -d ftmo -Atc \
    "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")
test "$tables" -gt 0
echo "RESTORE_CHECK_OK public_tables=$tables (isolated temporary database; production unchanged)"
