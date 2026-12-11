#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /opt/ftmo
mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
backup_dir="/opt/ftmo/backups/$stamp"
mkdir -m 0700 "$backup_dir"
docker compose exec -T postgres pg_dump -U ftmo ftmo | gzip > "$backup_dir/database.sql.gz"
gzip -t "$backup_dir/database.sql.gz"
tar -czf "$backup_dir/runtime.tar.gz" .env docker-compose.yml config models data/news mt5 scripts backend
mt5_root=/home/ftmodeploy/.mt5/drive_c/MT5
if test -d "$mt5_root/MQL5/Profiles/Charts/FTMO-DEMO"; then
    tar -czf "$backup_dir/mt5-private-settings.tar.gz" -C "$mt5_root" \
        Config Bases/gvariables.dat MQL5/Profiles/Charts/FTMO-DEMO MQL5/Presets/ftmo-demo.set
fi
mt5_common=/home/ftmodeploy/.mt5/drive_c/users/ftmodeploy/AppData/Roaming/MetaQuotes/Terminal/Common/Files
if test -d "$mt5_common"; then
    find "$mt5_common" -maxdepth 1 -type f \
        \( -name 'ftmo_attempts_*.txt' -o -name 'ftmo_reports_*.jsonl' -o -name 'ftmo_closes_*.txt' \
           -o -name 'ftmo_requests_*.txt' -o -name 'ftmo_pending_entries_*.jsonl' \) \
        -printf '%f\0' | tar -czf "$backup_dir/mt5-execution-state.tar.gz" -C "$mt5_common" --null -T -
fi
find "$backup_dir" -maxdepth 1 -type f -name '*.gz' -exec gzip -t {} +
find "$backup_dir" -maxdepth 1 -type f -name '*.gz' -exec sha256sum {} + > "$backup_dir/SHA256SUMS"
echo "BACKUP_OK $backup_dir (local copy only; no off-host disaster recovery)"
