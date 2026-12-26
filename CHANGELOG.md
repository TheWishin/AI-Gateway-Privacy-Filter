# Änderungen

Alle nennenswerten Änderungen an Gateway AI. Versionen folgen [Semantic Versioning](https://semver.org/lang/de/); Python-Pakete schreiben dieselbe Version nach PEP 440 (`0.1.0-beta.1` wird `0.1.0b1`).

## Unveröffentlicht

## 0.1.0-beta.1 (2026-12-22)

Erste Beta zum Ausprobieren auf dem eigenen Rechner, nur mit erfundenen Daten und nicht für den produktiven Einsatz. Anleitung: [docs/beta/testanleitung.md](docs/beta/testanleitung.md), Release-Hinweise: [docs/beta/release-notes-0.1.0-beta.1.md](docs/beta/release-notes-0.1.0-beta.1.md).

### Behoben

- Die Konsole blieb leer, wenn ein Programm unter Windows den Dateityp `.js` anders eingetragen hatte. Gateway AI legt die Inhaltstypen der Konsole jetzt selbst fest.
- Windows: Ein Klick ins Fenster von Gateway AI (eine Markierung in der klassischen Konsole) hält Gateway AI nach dem Start nicht mehr an. Bis Esc pausiert nur die Ausgabe im Fenster; die Konsole im Browser funktioniert weiter. Dazu laufen die Meldungen über eine Warteschlange. Das hilft überall, wo die Ausgabe stockt, auch bei einer vollen Pipe unter Linux und macOS. Stockt sie sehr lange, hält die Warteschlange höchstens 10 000 Meldungen; weitere fallen weg, und danach meldet das die Zeile `console_lines_dropped`. Die Meldungen des Webservers (uvicorn) haben jetzt dasselbe Format wie die übrigen. Eine Python-Warnung erscheint während des Betriebs nur noch als Zeile `python_warning`, ohne ihren Text.
- Der Dialog, der einen neuen API-Schlüssel einmalig zeigt, schliesst erst nach Ihrer Bestätigung. Bisher schloss ihn der Browser, wenn Sie mehrmals hintereinander Esc drückten; danach erschienen auch weitere neue Schlüssel nicht mehr, bis die Seite neu geladen oder gewechselt wurde.
- Scheitert eine Anfrage im Gateway erst, nachdem der geprüfte Text übermittelt ist, sagt die Konsole das jetzt. Bisher stand in diesem seltenen Fall «Nicht gesendet». Fehlt in der Antwort des Gateways die Angabe, ob gesendet wurde, steht «möglicherweise bereits übermittelt». Bricht die Verbindung während des Sendens ab, behauptet die Konsole auch ohne Netzwerk nicht mehr, es sei nichts gesendet worden.
- Der Browser setzt das gespeicherte Passwort der Konsole nicht mehr von selbst in das Feld für den Anbieterschlüssel ein (in Chrome gemessen; Edge, Firefox und Safari sind nicht geprüft).
- Schliesst ein Client die Verbindung, bevor Gateway AI den Body der Anfrage ganz gelesen hat (zum Beispiel ein abgebrochener Login, auch während des Herunterfahrens), erscheint in der Ausgabe kein `ERROR gateway.errors unexpected_error` mehr, sondern nur die INFO-Zeile `client_disconnected` ohne weitere Angaben. Gateway AI schickt dem getrennten Client auch keine Antwort mehr. Alle anderen unerwarteten Fehler bleiben ERROR `unexpected_error` mit der Antwort 503.
- Liefert Anthropic einen Inhaltsblock, dessen Typ eine Liste oder ein Objekt ist, blockiert der Adapter die Antwort jetzt wie bei einem unbekannten Blocktyp, statt mit einem internen Fehler abzubrechen; Protokoll und Übersicht erfassen dabei die verrechneten Tokens.

### Sicherheit

- Ist auf dem Rechner die Variable `SSLKEYLOGFILE` gesetzt, schreibt Gateway AI die TLS-Sitzungsschlüssel der Verbindungen zu den Providern nicht mehr in diese Datei. Bisher übernahm Python die Variable trotz `trust_env=False`; wer die Datei lesen konnte, hätte mitgeschnittenen Verkehr samt API-Schlüssel entschlüsseln können.
- Gateway AI liefert für die Konsole nur noch die Dateien aus, die beim Start in ihrem Ordner liegen. Nach einem neuen `npm run build` braucht es deshalb einen Neustart.

«Behoben» und «Sicherheit» beschreiben Änderungen gegenüber früheren Ständen von `main`. Eine ältere veröffentlichte Version gibt es nicht.

### Hinzugefügt

- Beta-Paket für macOS, Windows und Linux als ZIP und tar.gz mit fertig gebauter Konsole, `SHA256SUMS` und Stücklisten (SBOM). Voraussetzung ist nur uv; Node.js, Python und OpenSSL sind nicht nötig.
- Start mit einem Skript: `sh starten.sh` (macOS, Linux) oder `starten.cmd` (Windows). Die Skripte installieren die gesperrten Abhängigkeiten mit `uv sync --frozen --no-dev` auf einem Python, das uv selbst lädt (nie auf einem installierten System-Python), und starten `gateway-start`.
- `gateway-start` erzeugt beim ersten Start Admin-Passwort und Pepper in `var/demo.env` (im selben Format wie `scripts/demo.sh`), zeigt das Passwort einmal, prüft vor dem Start, ob der Port frei ist, und schaltet Core-Dumps ab: unter Linux und macOS, bevor ein Geheimnis im Prozess liegt; unter Windows geht das nicht (Warnung beim Start). Mit `--openai` oder `--anthropic` fragt es im Terminal nach eigenem Schlüssel und Modell-ID, ohne sie zu speichern.
- Die Konsole zeigt die Produktversion im Dialog «Über Gateway AI».
- `scripts/build_release.py` baut das Paket reproduzierbar aus einem Git-Stand; `scripts/beta_smoke.py` prüft ein gebautes Paket von der Prüfsumme bis zum Neustart.
- Deutsche Testanleitung und Release-Hinweise. Im Paket liegen `LIESMICH.txt`, die Testanleitung als `TESTANLEITUNG.md` und eine kurze `README.md`.
- Das Paket enthält die Lizenztexte der Drittsoftware in der Konsole (`apps/web/dist/THIRD_PARTY_NOTICES.md`).

### Bekannte Grenzen

- Gateway AI prüft nur Anfragen, die über Gateway AI laufen. Die eigenen Apps und Webseiten der KI-Anbieter sind nicht abgedeckt.
- Läuft nur lokal auf `127.0.0.1`, ohne TLS, mit einem einzigen Zugang (Demo-Administrator).
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen. Pseudonymisierte Texte können weiterhin auf Personen schliessen lassen.
- Die Beta prüft ohne lokales Modell. Sie erkennt deshalb keine besonders schützenswerten Angaben, zum Beispiel zur Gesundheit, und keine Postadressen, auch wenn die Richtlinie diese Kategorien aufführt. Namen erkennt sie nur nach einer Anrede wie Frau oder Herr, nach Abkürzungen wie Dr. oder Prof., nach einer Schlussformel wie «Freundliche Grüsse,» oder wenn auf einen Vornamen aus einer kurzen eingebauten Liste ein Nachname folgt oder davor ein Gruss wie «Hallo» steht. Viele Namen übersieht sie, zum Beispiel in «Anna kommt morgen» oder «Direktorin Muster kommt morgen».
- Die Schnittstelle für eigene Programme nimmt nur einen Teil des OpenAI-Formats an: kein Streaming, keine `system`-Nachrichten, keine Felder wie `temperature` oder `tools`.
- Die Daten im Ordner `var` sind nicht verschlüsselt; keine automatischen Updates.

### Migration und Rollback

- Getrennt versionierte Teile in diesem Stand: Datenbankschema 2, Policy-Schema 2, API-Vertrag `0.1.0-d1`, Vorgaben für das lokale Modell mit Ausgabeschema 1 und Prompt `d1-1` (in der Beta nicht aktiv, ein Modell ist nicht festgelegt).
- Erste Version: keine Migration nötig und keine frühere Version, auf die sich zurückgehen lässt. Zurücksetzen: Gateway AI beenden und den Ordner `var` löschen; alle Daten sind dann gelöscht, und der nächste Start erzeugt ein neues Passwort.
