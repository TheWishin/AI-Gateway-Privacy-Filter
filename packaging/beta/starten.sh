#!/bin/sh
# Gateway AI starten (macOS und Linux): sh starten.sh [--port N] [--openai] [--anthropic]
# Installiert beim ersten Start die Pakete mit uv und startet dann Gateway AI.
# Laeuft mit jedem POSIX-sh (dash, bash im sh-Modus von macOS).
set -eu

cd "$(dirname "$0")"

if [ ! -f pyproject.toml ] || [ ! -f uv.lock ]; then
  cat >&2 <<'MELDUNG'
Gateway AI ist nicht vollständig entpackt. Entpacken Sie zuerst das ganze Archiv und
starten Sie dann starten.sh im entpackten Ordner.
MELDUNG
  exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
  cat >&2 <<'MELDUNG'
Gateway AI braucht das Programm uv. Es ist auf diesem Rechner nicht installiert
(oder das Terminal-Fenster wurde vor der Installation geöffnet).

Installieren Sie uv im Terminal mit:
  curl -LsSf https://astral.sh/uv/install.sh | sh
oder mit Homebrew:
  brew install uv

Anleitung: https://docs.astral.sh/uv/getting-started/installation/
Öffnen Sie danach ein neues Terminal-Fenster und starten Sie erneut: sh starten.sh
MELDUNG
  exit 1
fi

# uv installiert in den Ordner .venv hier; ein anderer Ort aus der Umgebung gilt nicht.
unset UV_PROJECT_ENVIRONMENT VIRTUAL_ENV

if [ ! -x .venv/bin/gateway-start ]; then
  echo "Erster Start: uv lädt die nötigen Pakete aus dem Internet. Das dauert etwa 1 bis 2 Minuten."
fi
if ! uv sync --frozen --no-dev; then
  cat >&2 <<'MELDUNG'

Die Pakete liessen sich nicht installieren. Prüfen Sie die Internetverbindung und
starten Sie erneut. Hilft das nicht, aktualisieren Sie uv mit: uv self update
MELDUNG
  exit 1
fi

exec .venv/bin/gateway-start "$@"
