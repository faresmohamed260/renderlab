#!/usr/bin/env bash
# P7 H2: host hardening for the Oracle Always Free servers. Idempotent.
# Usage: sudo ROLE=api|prompt API_PRIVATE_IP=10.0.0.244 bash harden.sh
set -euo pipefail
ROLE="${ROLE:?ROLE=api or prompt}"
API_PRIVATE_IP="${API_PRIVATE_IP:-10.0.0.244}"

# SSH: key only, no root, no X11, few tries. First value wins, so 00- beats cloud-init.
cat >/etc/ssh/sshd_config.d/00-renderlab.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
X11Forwarding no
AllowAgentForwarding no
MaxAuthTries 3
LoginGraceTime 30
AllowUsers ubuntu
EOF
sshd -t
systemctl reload ssh

# rpcbind (NFS helper) is not needed; stop it listening on :111.
systemctl disable --now rpcbind.service rpcbind.socket 2>/dev/null || true
systemctl mask rpcbind.service rpcbind.socket >/dev/null 2>&1 || true

# Host firewall (Oracle image: iptables + netfilter-persistent, final REJECT rule).
allow() { iptables -C INPUT "$@" -j ACCEPT 2>/dev/null || iptables -I INPUT "$(iptables -S INPUT | grep -n -- '-j REJECT' | head -1 | cut -d: -f1 | awk '{print $1-1}')" "$@" -j ACCEPT; }
if [ "$ROLE" = api ]; then
  allow -p tcp -m state --state NEW -m tcp --dport 443
else
  allow -s "$API_PRIVATE_IP/32" -p tcp -m state --state NEW -m tcp --dport 8080
fi
netfilter-persistent save >/dev/null

# Security updates daily (already on in the image; enforce).
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

# Cap logs so a 45 GB disk never fills.
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nSystemMaxUse=200M\n' >/etc/systemd/journald.conf.d/renderlab.conf
systemctl restart systemd-journald
echo "hardened role=$ROLE"
