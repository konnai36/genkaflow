#!/usr/bin/env bash
set -euo pipefail
install_dir=/srv/genkaflow
backup_dir=/srv/genkaflow-backups
if [[ $EUID -ne 0 ]]; then echo "Run with sudo." >&2; exit 1; fi
command -v docker >/dev/null
docker compose version >/dev/null
if [[ ! -d "$install_dir/.git" ]]; then
  git clone https://github.com/konnai36/genkaflow.git "$install_dir"
fi
install -d -m 0700 "$backup_dir"
if [[ ! -f "$install_dir/.env" ]]; then
  port=8085
  if docker ps --format '{{.Ports}}' | grep -Eq "(^|[.:])$port->"; then echo "Port $port is already published." >&2; exit 1; fi
  if ss -H -ltn 'sport = :8085' | grep -q .; then echo "TCP port 8085 is occupied." >&2; exit 1; fi
  umask 077
  printf 'GENKA_USER=admin\nGENKA_PASSWORD=\nPOSTGRES_PASSWORD=%s\nGENKA_BIND=127.0.0.1\nGENKA_PORT=8085\n' "$(openssl rand -hex 24)" > "$install_dir/.env"
fi
install -m 0755 "$install_dir/scripts/deploy-omv.sh" /usr/local/sbin/genkaflow-deploy
cat > /etc/systemd/system/genkaflow-deploy.service <<'UNIT'
[Unit]
Description=Pull and deploy GenkaFlow main
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/genkaflow-deploy
UNIT
cat > /etc/systemd/system/genkaflow-deploy.timer <<'UNIT'
[Unit]
Description=Check GenkaFlow releases
[Timer]
OnBootSec=2min
OnUnitActiveSec=2min
RandomizedDelaySec=20
Unit=genkaflow-deploy.service
[Install]
WantedBy=timers.target
UNIT
cd "$install_dir"
docker compose up -d --build
systemctl daemon-reload
systemctl enable --now genkaflow-deploy.timer
"$install_dir/scripts/healthcheck.sh"
