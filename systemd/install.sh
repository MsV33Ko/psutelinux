#!/usr/bin/env bash
# Install or update PsuteLinux. Run: sudo ./systemd/install.sh
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run with sudo" >&2; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/psutelinux

id psutelinux &>/dev/null || useradd --system --no-create-home --shell /usr/sbin/nologin psutelinux
install -d -m 755 "$APP" "$APP/modules"
install -m 644 "$SRC/main.py" "$SRC/requirements.txt" "$APP/"
install -m 644 "$SRC"/modules/*.py "$APP/modules/"
python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt"
chmod -R a+rX "$APP"
[[ -f /etc/psutelinux.env ]] || install -m 600 "$SRC/.env.example" /etc/psutelinux.env
install -m 644 "$SRC/systemd/psutelinux.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable psutelinux
systemctl restart psutelinux
echo "Done. Edit /etc/psutelinux.env, then: sudo systemctl restart psutelinux"
