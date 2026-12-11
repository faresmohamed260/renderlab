#!/usr/bin/env bash
# P7 5a: prompt writer on renderlab-prompt. Run from a folder holding prep/ (code), registry/ and the unit file.
# Usage: sudo bash prep_setup.sh   (packages: sudo PACKAGES_ONLY=1 bash prep_setup.sh)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# Same pins as the Modal preparation image (workflow-registry/models/fibo-2/model.json).
sudo -u renderlab /opt/renderlab/venv/bin/pip install -q --no-cache-dir "bria-vgl==0.10.2" "litellm==1.112.0" "openai==3.62.2" "Pillow==13.0.0"
sudo -u renderlab /opt/renderlab/venv/bin/pip check
[ "${PACKAGES_ONLY:-0}" = 1 ] && { echo "packages done"; exit 0; }

rm -rf /opt/renderlab/prep /opt/renderlab/registry
install -d -o renderlab -g renderlab /opt/renderlab/prep /opt/renderlab/registry
cp -r "$HERE/prep/." /opt/renderlab/prep/
cp -r "$HERE/registry/." /opt/renderlab/registry/
find /opt/renderlab/prep /opt/renderlab/registry -name '__pycache__' -prune -exec rm -rf {} +
chown -R renderlab:renderlab /opt/renderlab/prep /opt/renderlab/registry

ip="$(ip -4 -o addr show ens3 | awk '{print $4}' | cut -d/ -f1)"
printf 'BIND_HOST=%s\n' "$ip" >/etc/renderlab/prep-bind.env
chown root:renderlab /etc/renderlab/prep-bind.env; chmod 0640 /etc/renderlab/prep-bind.env

# The placeholder health service used port 8080; the prompt writer takes it over.
systemctl disable --now renderlab-health.service 2>/dev/null || true
install -m 0644 "$HERE/renderlab-prep.service" /etc/systemd/system/renderlab-prep.service
systemctl daemon-reload
systemctl enable renderlab-prep.service >/dev/null 2>&1
systemctl restart renderlab-prep.service
for i in $(seq 1 60); do systemctl is-active -q renderlab-prep && ss -ltn | grep -q ":8080 " && break; sleep 2; done
systemctl is-active renderlab-prep
echo "prep setup done"
