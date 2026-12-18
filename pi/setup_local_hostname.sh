#!/usr/bin/env bash
set -euo pipefail

HOSTNAME_VALUE="${1:-ambilight}"

if [[ ! "$HOSTNAME_VALUE" =~ ^[a-zA-Z0-9-]+$ ]]; then
  echo "Hostname may contain only letters, numbers, and hyphens." >&2
  exit 1
fi

sudo hostnamectl set-hostname "$HOSTNAME_VALUE"
sudo sed -i.bak -E "s/^127\\.0\\.1\\.1.*/127.0.1.1 ${HOSTNAME_VALUE}/" /etc/hosts

if ! command -v avahi-daemon >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y avahi-daemon
fi

sudo systemctl enable --now avahi-daemon
echo "Local dashboard name enabled: http://${HOSTNAME_VALUE}.local:8080/calibrate.html"
