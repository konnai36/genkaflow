#!/usr/bin/env bash
set -euo pipefail
cd /srv/genkaflow
backup_dir=${GENKA_BACKUP_DIR:-/srv/genkaflow-backups}
umask 077
mkdir -p "$backup_dir"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
tmp="$backup_dir/.genka-$stamp.dump.tmp"
docker compose exec -T db pg_dump -U genka -d genka -Fc > "$tmp"
docker compose exec -T db pg_restore -l < "$tmp" >/dev/null
mv "$tmp" "$backup_dir/genka-$stamp.dump"
find "$backup_dir" -type f -name 'genka-*.dump' -mtime +30 -delete
