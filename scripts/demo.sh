#!/usr/bin/env bash
# Start the Gateway AI demo (D1) with one command on macOS or Linux.
# Needs: uv (https://docs.astral.sh/uv/) and Node.js 22 with npm. Uses only synthetic data.
set -euo pipefail
cd "$(dirname "$0")/.."

need() { command -v "$1" >/dev/null 2>&1 || { echo "Fehlt: $1. $2" >&2; exit 1; }; }
need uv "Installation: https://docs.astral.sh/uv/getting-started/installation/"
need npm "Bitte Node.js 22 installieren."
need openssl "Bitte OpenSSL installieren."

mkdir -p var
chmod 700 var
ENV_FILE="var/demo.env"
if [ ! -f "$ENV_FILE" ]; then
  umask 077
  password="$(openssl rand -base64 24 | tr -dc 'A-Za-z0-9' | cut -c1-20)"
  pepper="$(openssl rand -base64 64 | tr -dc 'A-Za-z0-9' | cut -c1-48)"
  printf 'GATEWAY_ADMIN_PASSWORD=%s\nGATEWAY_KEY_PEPPER=%s\n' "$password" "$pepper" > "$ENV_FILE"
  echo "Neues Demo-Passwort: $password"
  echo "(gespeichert in $ENV_FILE, nur auf diesem Rechner)"
fi
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

echo "Abhängigkeiten installieren ..."
uv sync --locked --no-dev --quiet
(cd apps/web && npm ci --ignore-scripts --no-audit --no-fund --silent && npm run build --silent)

export GATEWAY_WEB_DIST="$PWD/apps/web/dist"
export GATEWAY_BIND_HOST="${GATEWAY_BIND_HOST:-127.0.0.1}"
export GATEWAY_PORT="${GATEWAY_PORT:-8080}"
echo
echo "Gateway AI Demo läuft gleich auf http://${GATEWAY_BIND_HOST}:${GATEWAY_PORT}"
echo "Anmeldung: Passwort aus $ENV_FILE (Zeile GATEWAY_ADMIN_PASSWORD)."
echo "Nur erfundene Testdaten verwenden. Beenden mit Ctrl+C."
exec uv run --locked --no-dev gateway-demo
