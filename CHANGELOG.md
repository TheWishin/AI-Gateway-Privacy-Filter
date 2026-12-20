# Änderungen

Alle nennenswerten Änderungen an Gateway AI. Versionen folgen [Semantic Versioning](https://semver.org/lang/de/); Python-Pakete schreiben dieselbe Version nach PEP 440 (`0.1.0-beta.1` wird `0.1.0b1`).

## Unveröffentlicht

### Behoben

- Schliesst ein Client die Verbindung, bevor Gateway AI den Body der Anfrage ganz gelesen hat (zum Beispiel ein abgebrochener Login, auch während des Herunterfahrens), erscheint in der Ausgabe kein `ERROR gateway.errors unexpected_error` mehr, sondern nur die Zeile `client_disconnected` (INFO, nur mit Request-ID). Gateway AI schickt dem getrennten Client auch keine Antwort mehr. Alle anderen unerwarteten Fehler bleiben ERROR `unexpected_error` mit der Antwort 503.

## 0.1.0-beta.1 (2026-12-17)

Erste Beta zum Ausprobieren auf dem eigenen Rechner, nur mit erfundenen Daten und nicht für den produktiven Einsatz. Anleitung: [docs/beta/testanleitung.md](docs/beta/testanleitung.md), Release-Hinweise: [docs/beta/release-notes-0.1.0-beta.1.md](docs/beta/release-notes-0.1.0-beta.1.md).

### Hinzugefügt

- Beta-Paket für macOS, Windows und Linux als ZIP und tar.gz mit fertig gebauter Konsole, `SHA256SUMS` und Stücklisten (SBOM). Voraussetzung ist nur uv; Node.js, Python und OpenSSL sind nicht nötig.
- Start mit einem Skript: `sh starten.sh` (macOS, Linux) oder `starten.cmd` (Windows). Die Skripte installieren die gesperrten Abhängigkeiten mit `uv sync --frozen --no-dev` auf einem Python, das uv selbst lädt (nie auf einem installierten System-Python), und starten `gateway-start`.
- `gateway-start` erzeugt beim ersten Start Admin-Passwort und Pepper in `var/demo.env` (im selben Format wie `scripts/demo.sh`), zeigt das Passwort einmal, prüft vor dem Start, ob der Port frei ist, und schaltet Core-Dumps ab: unter Linux und macOS, bevor ein Geheimnis im Prozess liegt; unter Windows geht das nicht (Warnung beim Start). Mit `--openai` oder `--anthropic` fragt es im Terminal nach eigenem Schlüssel und Modell-ID, ohne sie zu speichern.
- Die Konsole zeigt die Produktversion im Dialog «Über Gateway AI».
- `scripts/build_release.py` baut das Paket reproduzierbar aus einem Git-Stand; `scripts/beta_smoke.py` prüft ein gebautes Paket von der Prüfsumme bis zum Neustart.
- Deutsche Testanleitung und Release-Hinweise. Im Paket liegen `LIESMICH.txt`, die Testanleitung als `TESTANLEITUNG.md` und eine kurze `README.md`.

### Bekannte Grenzen

- Läuft nur lokal auf `127.0.0.1`, ohne TLS, mit einem einzigen Zugang (Demo-Administrator).
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen.
- Die Beta prüft ohne lokales Modell. Sie erkennt deshalb keine besonders schützenswerten Angaben, zum Beispiel zur Gesundheit, und keine Postadressen, auch wenn die Richtlinie diese Kategorien aufführt. Namen erkennt sie nur nach einer Anrede oder einem Titel (zum Beispiel Frau, Herr, Dr.), nach einer Schlussformel wie «Freundliche Grüsse,» oder mit einem Vornamen aus einer kurzen eingebauten Liste.
- Die Daten im Ordner `var` sind nicht verschlüsselt; keine automatischen Updates.
