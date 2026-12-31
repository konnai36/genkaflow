#!/usr/bin/env bash
set -euo pipefail
cd /srv/genkaflow
published=$(docker compose port web 8000)
port=${published##*:}
if [[ ! "$port" =~ ^[0-9]+$ ]]; then
  echo "Could not resolve web container's published host port: $published" >&2
  exit 1
fi
url="http://127.0.0.1:$port/healthz"
for attempt in {1..18}; do
  if curl --fail --silent --show-error "$url" >/dev/null; then exit 0; fi
  sleep 5
done
docker compose ps >&2
docker compose logs --tail=100 web db >&2
exit 1
