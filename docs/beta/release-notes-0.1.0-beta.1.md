# Gateway AI 0.1.0-beta.1

Erste Beta von Gateway AI zum Ausprobieren auf dem eigenen Rechner. Gateway AI prüft KI-Anfragen lokal, bevor sie an einen Anbieter gehen: Erkannte Angaben wie Namen, E-Mail-Adressen oder IBAN werden nach Regeln ersetzt oder geschwärzt, bestimmte Inhalte sperren die Anfrage. Ein eingebauter Demo-Anbieter antwortet ohne Verbindung zu einem KI-Anbieter.

**Die Beta ist zum Testen mit erfundenen Daten gedacht, nicht für den produktiven Einsatz.**

## Downloads

| Datei | Inhalt |
|---|---|
| `gateway-ai-0.1.0-beta.1.zip` | Paket für macOS und Windows |
| `gateway-ai-0.1.0-beta.1.tar.gz` | dasselbe Paket für Linux (geht auch auf macOS) |
| `SHA256SUMS` | SHA-256-Prüfsummen aller anderen Dateien dieses Releases |
| `gateway-ai-0.1.0-beta.1-python-runtime.cdx.json` | Stückliste (SBOM, CycloneDX) der Python-Pakete zur Laufzeit |
| `gateway-ai-0.1.0-beta.1-web.cdx.json` | Stückliste (SBOM, CycloneDX) der Konsole im Browser |

Das Paket enthält die fertig gebaute Konsole, die Startskripte `starten.sh` und `starten.cmd`, eine kurze `README.md`, `LIESMICH.txt` und die Anleitung `TESTANLEITUNG.md`. Sie brauchen nur das Programm [uv](https://docs.astral.sh/uv/getting-started/installation/); Node.js, Python und OpenSSL sind nicht nötig. uv lädt beim ersten Start ein eigenes Python und verwendet kein anderes Python, das auf dem Rechner installiert ist.

## Schnellstart

1. Paket herunterladen, Prüfsumme mit `SHA256SUMS` vergleichen und das ganze Archiv entpacken.
2. uv installieren.
3. Starten: macOS und Linux im Terminal im entpackten Ordner `sh starten.sh`, Windows Doppelklick auf `starten.cmd`. Der erste Start lädt Python und die nötigen Pakete aus dem Internet (etwa 1 bis 2 Minuten) und zeigt einmalig das Passwort.
4. Im Browser `http://127.0.0.1:8080/` öffnen und anmelden.

Ausführliche Anleitung mit Beispielen, Problemlösungen und dem eigenen KI-Anbieter (freiwillig): `TESTANLEITUNG.md` im Paket oder [docs/beta/testanleitung.md](https://github.com/TheWishin/AI-Gateway-Privacy-Filter/blob/v0.1.0-beta.1/docs/beta/testanleitung.md).

## Bekannte Grenzen

- Beta-Version: nur zum Testen mit erfundenen Daten, nicht für den produktiven Einsatz.
- Läuft nur lokal auf `127.0.0.1`, ohne TLS; von anderen Rechnern aus nicht erreichbar.
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen.
- Die Beta prüft ohne lokales Modell. Sie erkennt deshalb keine besonders schützenswerten Angaben, zum Beispiel zur Gesundheit, und keine Postadressen, auch wenn die Richtlinie diese Kategorien aufführt. Namen erkennt sie nur nach einer Anrede oder einem Titel (zum Beispiel Frau, Herr, Dr.), nach einer Schlussformel wie «Freundliche Grüsse,» oder mit einem Vornamen aus einer kurzen eingebauten Liste.
- Core-Dumps (Speicherabbilder nach einem Absturz) schaltet Gateway AI ab: unter Linux und macOS, bevor ein Geheimnis im Prozess liegt; unter Windows geht das nicht (Warnung beim Start).
- Ein einziger Zugang (Demo-Administrator), keine Benutzerverwaltung.
- Die Daten im Ordner `var` sind nicht verschlüsselt.
- Keine automatischen Updates.

## Rückmeldung

Formular «Beta-Rückmeldung» für Rückmeldungen und Fehlerberichte: <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/issues/new?template=beta-rueckmeldung.yml>. Bitte keine echten Daten, Passwörter oder Schlüssel hineinschreiben.

Sicherheitsprobleme bitte nicht im Formular melden, sondern wie in SECURITY.md beschrieben. Sie finden die Datei unter <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/blob/main/SECURITY.md>.

---

© 2026 LeLu KLG. Alle Rechte vorbehalten.
