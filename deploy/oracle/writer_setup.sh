#!/usr/bin/env bash
# P7 5c: job writer on renderlab-api. Run from a folder holding py/, registry/, creative/, the unit file.
# Usage: sudo bash writer_setup.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NODE=v22.12.0   # same as the Modal image (node:22.12.0-bookworm-slim)

if [ "$(/opt/renderlab/node/bin/node --version 2>/dev/null || true)" != "$NODE" ]; then
  tmp="$(mktemp -d)"; cd "$tmp"
  curl -fsSLO "https://nodejs.org/dist/$NODE/node-$NODE-linux-x64.tar.xz"
  curl -fsSLO "https://nodejs.org/dist/$NODE/SHASUMS256.txt"
  grep " node-$NODE-linux-x64.tar.xz\$" SHASUMS256.txt | sha256sum -c -
  rm -rf /opt/renderlab/node; mkdir -p /opt/renderlab/node
  tar -xJf "node-$NODE-linux-x64.tar.xz" -C /opt/renderlab/node --strip-components=1
  cd /; rm -rf "$tmp"
fi
/opt/renderlab/node/bin/node --version

# Same pins as the Modal writer image.
sudo -u renderlab /opt/renderlab/venv/bin/pip install -q --no-cache-dir "Pillow==13.0.0" "aiohttp==3.14.5" \
  "jsonschema==4.26.0" "psycopg[binary]==3.3.9" "certifi==2026.11.20" httpx
sudo -u renderlab /opt/renderlab/venv/bin/pip check

rm -rf /opt/renderlab/writer
install -d -o renderlab -g renderlab /opt/renderlab/writer
cp -r "$HERE/py" "$HERE/registry" /opt/renderlab/writer/
# Some modules find app definitions at <module dir>/../apps/creative (on Modal: /apps/creative).
install -d /opt/renderlab/writer/apps
cp -r "$HERE/creative" /opt/renderlab/writer/apps/creative
chown -R renderlab:renderlab /opt/renderlab/writer
cd /opt/renderlab/writer/registry
sudo -u renderlab env PATH=/opt/renderlab/node/bin:/usr/bin:/bin HOME=/opt/renderlab npm ci --omit=dev --no-audit --no-fund --loglevel=error

install -d -o renderlab -g renderlab -m 0750 /var/lib/renderlab /var/lib/renderlab/history /var/lib/renderlab/calls
install -d -m 0755 /history /registry /apps /apps/creative   # empty mount points (systemd bind mounts)

install -m 0644 "$HERE/renderlab-writer.service" /etc/systemd/system/renderlab-writer.service
systemctl daemon-reload
systemctl enable renderlab-writer.service >/dev/null 2>&1
systemctl restart renderlab-writer.service
for i in $(seq 1 45); do [ -S /run/renderlab-writer/writer.sock ] && break; sleep 2; done
systemctl is-active renderlab-writer
echo "writer setup done"
