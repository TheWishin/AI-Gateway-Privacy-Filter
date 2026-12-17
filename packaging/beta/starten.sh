#!/bin/sh
# Gateway AI starten (macOS und Linux): sh starten.sh [--port N] [--openai] [--anthropic]
# Installiert beim ersten Start die Pakete mit uv und startet dann Gateway AI.
# Laeuft mit jedem POSIX-sh (dash, bash im sh-Modus von macOS).
set -eu

case "$(uname -s 2>/dev/null || true)" in
  MINGW*|MSYS*|CYGWIN*)
    echo "Unter Windows starten Sie Gateway AI mit starten.cmd (Doppelklick auf starten.cmd)." >&2
    echo "Drücken Sie Enter, um dieses Fenster zu schliessen." >&2
    read -r _ || true
    exit 1 ;;
esac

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

# uv installiert in den Ordner .venv hier; ein anderer Ort oder fremde Python-Pfade aus der Umgebung gelten nicht.
unset UV_PROJECT_ENVIRONMENT VIRTUAL_ENV PYTHONPATH PYTHONHOME
# Eigene uv-Einstellungen, mit denen uv sync hier abbricht (sie widersprechen den Vorgaben unten oder
# --frozen), gelten nicht.
unset UV_MANAGED_PYTHON UV_NO_MANAGED_PYTHON UV_LOCKED UV_NO_SOURCES
# uv nimmt nur ein eigenes Python ab 3.12.4, nie ein installiertes System-Python (Python 3.12.0 bis
# 3.12.3 scheitert unter Windows an Pfaden mit Umlauten). Eine eigene Vorgabe in UV_PYTHON gilt hier nicht.
export UV_PYTHON_PREFERENCE=only-managed
export UV_PYTHON='>=3.12.4,<3.13'

if [ ! -x .venv/bin/gateway-start ]; then
  echo "Erster Start: uv lädt Python und die nötigen Pakete aus dem Internet. Das dauert etwa 1 bis 2 Minuten."
fi
if ! uv sync --frozen --no-dev; then
  cat >&2 <<'MELDUNG'

Die Pakete liessen sich nicht installieren. Prüfen Sie die Internetverbindung und
starten Sie erneut. Hilft das nicht, aktualisieren Sie uv mit: uv self update
(bei einer Installation mit Homebrew: brew upgrade uv)
MELDUNG
  exit 1
fi

exec .venv/bin/gateway-start "$@"
