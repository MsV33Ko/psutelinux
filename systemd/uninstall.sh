#!/usr/bin/env bash
# Remove PsuteLinux. --purge also deletes settings, data and the service user.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo" >&2; exit 1; }
[[ $# -eq 0 || ( $# -eq 1 && $1 == --purge ) ]] || { echo "Usage: $0 [--purge]" >&2; exit 1; }

if [[ -f /etc/systemd/system/psutelinux.service ]]; then
    systemctl disable --now psutelinux
    rm -f /etc/systemd/system/psutelinux.service
    systemctl daemon-reload
fi
rm -rf /opt/psutelinux

if [[ ${1:-} == --purge ]]; then
    rm -rf /etc/psutelinux.env /var/lib/psutelinux
    if id psutelinux &>/dev/null; then userdel psutelinux; fi
    echo "PsuteLinux removed completely."
else
    echo "PsuteLinux removed. Kept /etc/psutelinux.env and /var/lib/psutelinux"
fi
