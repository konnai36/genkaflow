#!/usr/bin/env bash
set -euo pipefail
cd /srv/genkaflow
exec 9>/run/lock/genkaflow-deploy.lock
flock -n 9 || exit 0
git fetch origin main
target=$(git rev-parse origin/main)
current=$(git rev-parse HEAD)
[[ "$target" == "$current" ]] && exit 0
./scripts/backup.sh
git checkout --detach "$target"
if docker compose up -d --build --remove-orphans && ./scripts/healthcheck.sh; then
  exit 0
fi
echo "Deployment failed for $target. Restoring previous application revision $current." >&2
git checkout --detach "$current"
docker compose up -d --build --remove-orphans
./scripts/healthcheck.sh
exit 1
