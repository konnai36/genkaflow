#!/usr/bin/env bash
set -euo pipefail
cd /srv/genkaflow
exec 9>/run/lock/genkaflow-deploy.lock
flock -n 9 || exit 0
git fetch origin main
target=$(git rev-parse origin/main)
current=$(git rev-parse HEAD)
[[ "$target" == "$current" ]] && exit 0

# The repository is public. Query checks for the exact commit so no OMV token is needed.
# A queued check is deferred to the next timer tick. A failed check is never deployed.
if CI_TARGET_SHA="$target" python3 - <<'PY'
import json
import os
import sys
import time
import urllib.error
import urllib.request

sha = os.environ["CI_TARGET_SHA"]
url = f"https://api.github.com/repos/konnai36/genkaflow/commits/{sha}/check-runs"
for attempt in range(12):
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "GenkaFlow-OMV-deploy",
    })
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            checks = json.load(response).get("check_runs", [])
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"Could not verify CI for {sha}: {error}", file=sys.stderr)
        sys.exit(1)
    ci = [check for check in checks if check.get("name") == "test"]
    if ci and all(check.get("status") == "completed" for check in ci):
        if all(check.get("conclusion") == "success" for check in ci):
            sys.exit(0)
        print(f"CI did not succeed for {sha}.", file=sys.stderr)
        sys.exit(1)
    time.sleep(10)
print(f"CI is still pending for {sha}; deployment deferred.", file=sys.stderr)
sys.exit(2)
PY
then
  :
else
  ci_status=$?
  if [[ "$ci_status" -eq 2 ]]; then exit 0; fi
  exit "$ci_status"
fi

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
