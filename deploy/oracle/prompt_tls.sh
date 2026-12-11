#!/usr/bin/env bash
# P7 5c: private HTTPS in front of the prompt writer on renderlab-prompt (port 8080 stays the only open port).
# Usage (from a folder holding Caddyfile.prompt and renderlab-prep.service): sudo bash prompt_tls.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
if ! command -v caddy >/dev/null; then
  apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg >/dev/null
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' >/etc/apt/sources.list.d/caddy-stable.list
  chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq && apt-get install -y -qq caddy >/dev/null
fi
# Prompt writer moves to localhost:8081; Caddy takes 10.0.0.208:8080 with TLS.
install -m 0644 "$HERE/renderlab-prep.service" /etc/systemd/system/renderlab-prep.service
rm -f /etc/renderlab/prep-bind.env
systemctl daemon-reload
systemctl restart renderlab-prep
install -m 0644 "$HERE/Caddyfile.prompt" /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
systemctl enable caddy >/dev/null 2>&1
systemctl restart caddy
for i in $(seq 1 30); do
  [ -f /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt ] && ss -ltn | grep -q '10.0.0.208:8080 ' && break; sleep 2
done
systemctl is-active renderlab-prep caddy
openssl x509 -in /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt -noout -subject -enddate -fingerprint -sha256
echo "prompt tls done"
