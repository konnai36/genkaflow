#!/usr/bin/env bash
set -euo pipefail
for attempt in {1..18}; do
  if curl --fail --silent --show-error http://127.0.0.1:${GENKA_PORT:-8085}/healthz >/dev/null; then exit 0; fi
  sleep 5
done
docker compose ps >&2
docker compose logs --tail=100 web db >&2
exit 1
