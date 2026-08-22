#!/usr/bin/env bash
# Install ARPOO as a Linux systemd service. Run from a checked-out ARPOO repository.
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this installer as root: sudo ./services/linux/install.sh" >&2
  exit 1
fi

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
install -d -m 0755 /opt/arpoo /etc/arpoo /var/log/arpoo
cp -a "${repo_root}/src" "${repo_root}/docs" /opt/arpoo/
install -m 0644 "${repo_root}/services/linux/arpoo.service" /etc/systemd/system/arpoo.service

if [[ ! -f /etc/arpoo/config.json ]]; then
  install -m 0640 "${repo_root}/config/arpoo.linux.json" /etc/arpoo/config.json
  echo "Created /etc/arpoo/config.json in observe mode. Review it before enabling manage mode."
else
  echo "Preserved existing /etc/arpoo/config.json."
fi

python3 -m compileall -q /opt/arpoo/src
systemctl daemon-reload
systemctl enable --now arpoo.service
systemctl --no-pager --full status arpoo.service
