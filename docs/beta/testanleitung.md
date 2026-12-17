# Gateway AI 0.1.0-beta.1: Testanleitung

Gateway AI läuft lokal auf Ihrem Rechner und steht zwischen Ihren Anwendungen und einem KI-Anbieter. Es prüft jede Anfrage, bevor sie den Rechner verlässt: Erkannte Angaben wie Namen, E-Mail-Adressen oder IBAN werden nach Regeln durch Platzhalter ersetzt oder geschwärzt, bestimmte Inhalte sperren die Anfrage ganz. Die Erkennung kann Fehler machen.

Diese Beta ist nur zum Ausprobieren gedacht:

- Verwenden Sie **nur erfundene Daten**, keine echten Personendaten, keine Kundendaten, keine echten Passwörter oder Schlüssel.
- Die Beta ist **nicht für den produktiven Einsatz** bestimmt.

Die Schritte dauern beim ersten Mal rund 15 Minuten.

## Was Sie brauchen

- einen Rechner mit macOS, Windows 10 oder 11 oder Linux
- einen aktuellen Browser (Firefox, Chrome, Edge oder Safari)
- beim ersten Start eine Internetverbindung und etwa 500 MB freien Speicher
- das Programm uv (Abschnitt 4). Node.js, Python und OpenSSL brauchen Sie nicht: uv lädt die passende Python-Version selbst.

## 1. Herunterladen

Öffnen Sie die Release-Seite <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/releases/tag/v0.1.0-beta.1> und laden Sie herunter:

| Datei | Für |
|---|---|
| `gateway-ai-0.1.0-beta.1.zip` | macOS und Windows |
| `gateway-ai-0.1.0-beta.1.tar.gz` | Linux (geht auch auf macOS) |
| `SHA256SUMS` | Prüfsummen aller Dateien (Abschnitt 2) |

Die beiden Dateien mit der Endung `.cdx.json` sind Stücklisten der verwendeten Software (SBOM). Zum Testen brauchen Sie sie nicht.

## 2. Prüfsumme kontrollieren

Die Prüfsumme zeigt, dass die Datei vollständig und unverändert angekommen ist. Öffnen Sie dazu ein Terminal (macOS: Programme > Dienstprogramme > Terminal) oder unter Windows PowerShell, wechseln Sie in den Download-Ordner und geben Sie ein:

- macOS und Linux: `shasum -a 256 gateway-ai-0.1.0-beta.1.zip`
- Windows (PowerShell): `Get-FileHash gateway-ai-0.1.0-beta.1.zip -Algorithm SHA256`

Vergleichen Sie die angezeigte Zeichenfolge mit der Zeile für dieselbe Datei in `SHA256SUMS` (öffnen Sie die Datei mit einem Texteditor). PowerShell zeigt Grossbuchstaben, `SHA256SUMS` Kleinbuchstaben; das spielt keine Rolle. Weicht die Zeichenfolge ab, verwenden Sie die Datei nicht und laden Sie sie neu herunter.

## 3. Entpacken

- **Windows:** Klicken Sie die ZIP-Datei vor dem Entpacken mit der rechten Maustaste an, wählen Sie «Eigenschaften» und setzen Sie unten das Häkchen bei «Zulassen», falls es angezeigt wird. Dann «OK». Danach Rechtsklick und «Alle extrahieren». Im entpackten Ordner liegt ein weiterer Ordner `gateway-ai-0.1.0-beta.1`; darin finden Sie `starten.cmd`. Starten Sie nichts direkt aus der ZIP-Datei: Der Explorer zeigt ihren Inhalt wie einen Ordner an, entpackt aber nur einzelne Dateien.
- **macOS:** Doppelklick auf die ZIP-Datei. Daneben entsteht der Ordner `gateway-ai-0.1.0-beta.1`.
- **Linux:** `tar -xzf gateway-ai-0.1.0-beta.1.tar.gz`

Legen Sie den Ordner an einen Ort, an dem Sie schreiben dürfen, zum Beispiel in Ihren Benutzerordner. Gateway AI speichert seine Daten im Unterordner `var`.

## 4. uv installieren

uv installiert beim ersten Start die nötigen Pakete. Anleitung des Herstellers: <https://docs.astral.sh/uv/getting-started/installation/>

- **macOS und Linux** (Terminal): `curl -LsSf https://astral.sh/uv/install.sh | sh`
  oder mit Homebrew: `brew install uv`
- **Windows** (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
  oder: `winget install --id=astral-sh.uv -e`

Öffnen Sie danach ein **neues** Terminal- oder PowerShell-Fenster. Mit `uv --version` sehen Sie, ob uv bereit ist.

## 5. Starten

- **macOS:** Terminal öffnen, `cd ` eingeben (mit Leerzeichen), den Ordner `gateway-ai-0.1.0-beta.1` aus dem Finder ins Terminal-Fenster ziehen und Enter drücken. Dann: `sh starten.sh`
- **Linux:** im Terminal in den Ordner wechseln, dann: `sh starten.sh`
- **Windows:** Doppelklick auf `starten.cmd`. Erscheint «Der Computer wurde durch Windows geschützt», wählen Sie «Weitere Informationen» und dann «Trotzdem ausführen».

Beim ersten Start lädt uv die Pakete aus dem Internet; das dauert etwa 1 bis 2 Minuten. Danach zeigt das Fenster:

- einmalig ein **neues Passwort** für die Anmeldung,
- die Adresse der Konsole: `http://127.0.0.1:8080/`.

Lassen Sie das Fenster offen, solange Sie testen. Ist Port 8080 schon belegt, nennt das Fenster einen anderen Port. Starten Sie dann zum Beispiel mit `sh starten.sh --port 8090` (Windows: im Ordner in die Adresszeile des Explorers `cmd` eingeben, Enter, dann `starten.cmd --port 8090`) und öffnen Sie `http://127.0.0.1:8090/`.

## 6. Anmelden

Öffnen Sie `http://127.0.0.1:8080/` im Browser und melden Sie sich mit dem Passwort an. Sie finden es jederzeit in der Datei `var/demo.env` im Ordner von Gateway AI, Zeile `GATEWAY_ADMIN_PASSWORD`. Geben Sie das Passwort nicht weiter. Gateway AI ist nur auf diesem Rechner erreichbar.

## 7. Was Sie ausprobieren können

Alle Beispiele verwenden erfundene Daten. Kopieren Sie den Text in «Ausprobieren» ins Feld «Ihre Nachricht». Im Feld «Modell» steht «Demo-Anbieter»: Er antwortet im Gateway selbst, ohne Verbindung zu einem KI-Anbieter.

1. **Harmloser Text.** `Fasse bitte die Vorteile von flexiblen Arbeitszeiten in drei Stichpunkten zusammen.` und «Vorschau anzeigen»: Entscheidung «Unverändert».
2. **Name und E-Mail-Adresse.** `Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com).` und «Vorschau anzeigen»: Entscheidung «Ersetzt». Unter «Das geht an den Anbieter» steht `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]).` Mit «Senden» antwortet der Demo-Anbieter und nennt nur die Platzhalter, die er erhalten hat.
3. **IBAN.** `Bitte überweisen Sie das Honorar an Herr Hans Muster, IBAN CH93 0076 2011 6238 5295 7.` und «Vorschau anzeigen»: Entscheidung «Geschwärzt», die IBAN wird zu `[REDACTED]`.
4. **Sperre.** `Die AHV-Nummer der neuen Mitarbeiterin lautet 756.1234.5678.97.` und «Senden»: «Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.» Es geht nichts an den Anbieter.
5. **Prüfung der Antwort.** `Demo: Antwortprüfung` und «Senden»: Der Demo-Anbieter schickt absichtlich eine erfundene IBAN zurück. Gateway AI schwärzt sie auch in der Antwort.
6. **Richtlinie ändern.** Unter «Richtlinie» bei «Aktion für E-Mail-Adresse» «Schwärzen» wählen, «Als neue Version speichern» und dann «Version aktivieren». Wiederholen Sie Beispiel 2: Die E-Mail-Adresse wird jetzt geschwärzt. Unter «Versionen» können Sie Version 1 wieder aktivieren.
7. **Protokoll und Übersicht.** «Protokoll» zeigt, dass Anfragen stattfanden und wie entschieden wurde, aber keine Texte. «Übersicht» zeigt nur zusammengefasste Werte.
8. **Abmelden.** Unten in der Seitenleiste «Abmelden» wählen. Der Verlauf ist danach gelöscht.

Für Entwicklerinnen und Entwickler (freiwillig): Unter «API-Schlüssel» erstellen Sie mit «Schlüssel erstellen» einen Gateway-Schlüssel. Er ist nur einmal sichtbar. Damit erreichen Sie die Schnittstelle im Format von OpenAI, zum Beispiel auf macOS oder Linux:

```sh
read -s GW_KEY && export GW_KEY   # Schlüssel einfügen, die Eingabe bleibt unsichtbar
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H "Authorization: Bearer $GW_KEY" -H "Content-Type: application/json" \
  -d '{"model":"demo","messages":[{"role":"user","content":"Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com)."}]}'
```

Widerrufen Sie den Schlüssel nach dem Test unter «API-Schlüssel» mit «Widerrufen».

## 8. Eigener KI-Anbieter (freiwillig)

Ohne weitere Angaben sendet Gateway AI keine Anfrage an einen KI-Anbieter. Wenn Sie einen eigenen Schlüssel von OpenAI oder Anthropic haben, können Sie die Beta damit ausprobieren:

1. Gateway AI beenden (Abschnitt 9) und mit `sh starten.sh --openai` oder `sh starten.sh --anthropic` neu starten (Windows: `starten.cmd --openai` oder `starten.cmd --anthropic` in einem Fenster, das Sie wie in Abschnitt 5 mit `cmd` geöffnet haben).
2. Gateway AI fragt nach dem Schlüssel (die Eingabe bleibt unsichtbar) und nach der Modell-ID. Die Modell-ID finden Sie in der Konsole oder Dokumentation des Anbieters.
3. In der Konsole unter «Anbieter», Bereich «Echte Anbieter», «OpenAI aktivieren» oder «Anthropic aktivieren» anhaken und «Speichern» wählen.
4. Unter «Ausprobieren» im Feld «Modell» den Anbieter wählen.

Der Schlüssel gilt nur für diesen Start und wird nicht gespeichert. Auch mit eigenem Anbieter gilt: **nur erfundene Daten**. Die geprüften Anfragen gehen an den Anbieter, die Kosten richten sich nach Ihrem eigenen Vertrag mit ihm.

## 9. Beenden

Drücken Sie im Fenster von Gateway AI `Ctrl+C`. Das Fenster meldet «Gateway AI ist beendet.» Unter Windows fragt das Fenster danach eventuell «Batchvorgang abbrechen (J/N)?»; antworten Sie mit `J`.

## 10. Neu beginnen

Beenden Sie Gateway AI und löschen Sie den Ordner `var` im Ordner von Gateway AI. Beim nächsten Start erzeugt Gateway AI ein neues Passwort. Alle bisherigen Daten (API-Schlüssel, Richtlinien, Protokoll) sind dann gelöscht.

## Probleme und Lösungen

| Meldung oder Problem | Lösung |
|---|---|
| «Gateway AI braucht das Programm uv» | uv installieren (Abschnitt 4) und ein neues Fenster öffnen |
| «Port 8080 ist belegt oder gesperrt» | mit einem anderen Port starten, zum Beispiel `--port 8090` (Abschnitt 5) |
| «Die Pakete liessen sich nicht installieren» | Internetverbindung prüfen und neu starten; hilft das nicht, `uv self update` |
| «Gateway AI ist nicht vollständig entpackt» | das ganze Archiv entpacken (Abschnitt 3) und `starten.sh` oder `starten.cmd` im entpackten Ordner starten |
| Windows: Das Fenster schliesst sich sofort | im Ordner in die Adresszeile des Explorers `cmd` eingeben, Enter, dann `starten.cmd` eingeben; die Meldung bleibt sichtbar |
| Windows: «Der Computer wurde durch Windows geschützt» | «Weitere Informationen», dann «Trotzdem ausführen» (Abschnitt 5) |
| Der Browser erreicht die Konsole nicht | Läuft das Fenster von Gateway AI noch? Stimmt der Port? Die Adresse beginnt mit `http://`, nicht `https://` |
| Passwort vergessen | Es steht in `var/demo.env`, Zeile `GATEWAY_ADMIN_PASSWORD` |
| Meldung zu `var/demo.env`, zum Beispiel «ist nicht lesbar» | Datei korrigieren oder neu beginnen (Abschnitt 10) |
| «Hinweis: Die Konsole fehlt» | Der Ordner `apps/web/dist` fehlt; das Archiv neu herunterladen und ganz entpacken |

## Bekannte Grenzen

- Beta-Version: nur zum Testen mit erfundenen Daten, nicht für den produktiven Einsatz.
- Gateway AI läuft nur lokal auf `127.0.0.1` und ist von anderen Rechnern aus nicht erreichbar. Die Verbindung zwischen Browser und Gateway ist nicht verschlüsselt (`http`, kein TLS).
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen. Pseudonymisierte Texte können weiterhin auf Personen schliessen lassen.
- Es gibt einen einzigen Zugang (Demo-Administrator mit Passwort), keine Benutzerverwaltung.
- Die Daten im Ordner `var` sind nicht verschlüsselt. Löschen Sie den Ordner nach dem Test, wenn Sie die Beta nicht mehr brauchen.
- Updates gibt es nicht automatisch. Eine neue Beta-Version kommt als neues Archiv.

## Rückmeldung

Wir freuen uns über Rückmeldungen, Fehlerberichte und Vorschläge über das Formular (dafür brauchen Sie ein kostenloses GitHub-Konto): <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/issues/new?template=beta-rueckmeldung.yml>

Schreiben Sie dort keine echten Daten, kein Passwort und keinen Schlüssel hinein, auch nicht in Bildschirmfotos.

---

Beta-Version, nicht für den produktiven Einsatz. © 2026 LeLu KLG. Alle Rechte vorbehalten.
