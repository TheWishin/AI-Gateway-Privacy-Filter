# Änderungen

Alle nennenswerten Änderungen an Gateway AI. Versionen folgen [Semantic Versioning](https://semver.org/lang/de/); Python-Pakete schreiben dieselbe Version nach PEP 440 (`0.1.0-beta.1` wird `0.1.0b1`).

## 0.1.0-beta.1 (2026-12-17)

Erste Beta zum Ausprobieren auf dem eigenen Rechner, nur mit erfundenen Daten und nicht für den produktiven Einsatz. Anleitung: [docs/beta/testanleitung.md](docs/beta/testanleitung.md), Release-Hinweise: [docs/beta/release-notes-0.1.0-beta.1.md](docs/beta/release-notes-0.1.0-beta.1.md).

### Neu

- Beta-Paket für macOS, Windows und Linux als ZIP und tar.gz mit fertig gebauter Konsole, `SHA256SUMS` und Stücklisten (SBOM). Voraussetzung ist nur uv; Node.js, Python und OpenSSL sind nicht nötig.
- Start mit einem Skript: `sh starten.sh` (macOS, Linux) oder `starten.cmd` (Windows). Die Skripte installieren die gesperrten Abhängigkeiten mit `uv sync --frozen --no-dev` und starten `gateway-start`.
- `gateway-start` erzeugt beim ersten Start Admin-Passwort und Pepper in `var/demo.env` (im selben Format wie `scripts/demo.sh`), zeigt das Passwort einmal, prüft vor dem Start, ob der Port frei ist, und schaltet Core-Dumps ab, bevor ein Geheimnis im Prozess liegt. Mit `--openai` oder `--anthropic` fragt es im Terminal nach eigenem Schlüssel und Modell-ID, ohne sie zu speichern.
- Die Konsole zeigt die Produktversion im Dialog «Über Gateway AI».
- `scripts/build_release.py` baut das Paket reproduzierbar aus einem Git-Stand; `scripts/beta_smoke.py` prüft ein gebautes Paket von der Prüfsumme bis zum Neustart.
- Deutsche Testanleitung, Release-Hinweise und `LIESMICH.txt` im Paket.

### Bekannte Grenzen

- Läuft nur lokal auf `127.0.0.1`, ohne TLS, mit einem einzigen Zugang (Demo-Administrator).
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen.
- Die Daten im Ordner `var` sind nicht verschlüsselt; keine automatischen Updates.
