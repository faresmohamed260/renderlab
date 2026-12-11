#!/usr/bin/env bash
# P7 5b: public API on renderlab-api. Run from a folder holding api/ (code) and renderlab-api.service.
# Usage: sudo bash api_setup.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
rm -rf /opt/renderlab/api
install -d -o renderlab -g renderlab /opt/renderlab/api
cp -r "$HERE/api/." /opt/renderlab/api/
chown -R renderlab:renderlab /opt/renderlab/api
# The placeholder health service used port 8000; the API takes it over (Caddy already proxies there).
systemctl disable --now renderlab-health.service 2>/dev/null || true
install -m 0644 "$HERE/renderlab-api.service" /etc/systemd/system/renderlab-api.service
systemctl daemon-reload
systemctl enable renderlab-api.service >/dev/null 2>&1
systemctl restart renderlab-api.service
for i in $(seq 1 45); do curl -sf -m 2 http://127.0.0.1:8000/health >/dev/null && break; sleep 2; done
systemctl is-active renderlab-api
echo "api setup done"
