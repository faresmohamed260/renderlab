#!/usr/bin/env bash
# P7 H3: base runtime for the Oracle servers. Idempotent. Run from the folder holding these files.
# Usage: sudo ROLE=api|prompt bash setup.sh
set -euo pipefail
ROLE="${ROLE:?ROLE=api or prompt}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export DEBIAN_FRONTEND=noninteractive

apt-get update -qq
apt-get install -y -qq python3.12-venv >/dev/null

id renderlab >/dev/null 2>&1 || useradd --system --home-dir /opt/renderlab --shell /usr/sbin/nologin renderlab
install -d -o renderlab -g renderlab -m 0755 /opt/renderlab /opt/renderlab/app
install -d -o root -g renderlab -m 0750 /etc/renderlab   # secrets go here in H4 (root-owned, 0640)

[ -x /opt/renderlab/venv/bin/python ] || sudo -u renderlab python3.12 -m venv /opt/renderlab/venv
install -o renderlab -g renderlab -m 0644 "$HERE/requirements-ci.txt" "$HERE/requirements-auth.txt" /opt/renderlab/
sudo -u renderlab /opt/renderlab/venv/bin/pip install -q --upgrade pip
sudo -u renderlab /opt/renderlab/venv/bin/pip install -q --no-cache-dir -r /opt/renderlab/requirements-auth.txt
sudo -u renderlab /opt/renderlab/venv/bin/pip check

install -o renderlab -g renderlab -m 0644 "$HERE/health.py" /opt/renderlab/app/health.py
if [ "$ROLE" = api ]; then
  printf 'RENDERLAB_ROLE=api\nBIND_HOST=127.0.0.1\nBIND_PORT=8000\n' >/etc/renderlab/health.env
else
  ip="$(ip -4 -o addr show ens3 | awk '{print $4}' | cut -d/ -f1)"
  printf 'RENDERLAB_ROLE=prompt\nBIND_HOST=%s\nBIND_PORT=8080\n' "$ip" >/etc/renderlab/health.env
fi
chown root:renderlab /etc/renderlab/health.env; chmod 0640 /etc/renderlab/health.env
install -m 0644 "$HERE/renderlab-health.service" /etc/systemd/system/renderlab-health.service
systemctl daemon-reload
systemctl enable --now renderlab-health.service
systemctl restart renderlab-health.service

if [ "$ROLE" = api ]; then
  if ! command -v caddy >/dev/null; then
    apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg >/dev/null
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' >/etc/apt/sources.list.d/caddy-stable.list
    chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -qq && apt-get install -y -qq caddy >/dev/null
  fi
  install -d -o caddy -g caddy /var/log/caddy
  install -m 0644 "$HERE/Caddyfile" /etc/caddy/Caddyfile
  caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
  chown -R caddy:caddy /var/log/caddy   # validate (as root) may create the log file
  systemctl enable caddy >/dev/null 2>&1
  systemctl reload caddy || systemctl restart caddy
fi
sleep 2
systemctl is-active renderlab-health
echo "setup done role=$ROLE"
