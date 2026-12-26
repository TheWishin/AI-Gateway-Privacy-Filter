# Gateway AI 0.1.0-beta.1: Testanleitung

Gateway AI läuft lokal auf Ihrem Rechner und steht zwischen Ihren Anwendungen und einem KI-Anbieter. Es prüft jede Anfrage, die über Gateway AI läuft, bevor sie den Rechner verlässt: Erkannte Angaben wie Namen, E-Mail-Adressen oder IBAN werden nach Regeln durch Platzhalter ersetzt oder geschwärzt, bestimmte Inhalte sperren die Anfrage ganz. Die Erkennung kann Fehler machen und hat Grenzen (Abschnitt «Bekannte Grenzen»).

Diese Beta ist nur zum Ausprobieren gedacht:

- Verwenden Sie **nur erfundene Daten**, keine echten Personendaten, keine Kundendaten, keine echten Passwörter oder Schlüssel.
- Die Beta ist **nicht für den produktiven Einsatz** bestimmt.

Die Schritte dauern beim ersten Mal rund 15 Minuten.

## Was Sie brauchen

- einen Rechner mit macOS, Windows 10 oder 11 oder Linux
- einen aktuellen Browser (Firefox, Chrome, Edge oder Safari)
- beim ersten Start eine Internetverbindung und etwa 500 MB freien Speicher
- das Programm uv (Abschnitt 4). Node.js, Python und OpenSSL brauchen Sie nicht: uv lädt beim ersten Start ein eigenes Python und verwendet kein anderes Python, das auf dem Rechner installiert ist.

## 1. Herunterladen

Öffnen Sie die Release-Seite <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/releases/tag/v0.1.0-beta.1> und laden Sie herunter:

| Datei | Für |
|---|---|
| `gateway-ai-0.1.0-beta.1.zip` | macOS und Windows |
| `gateway-ai-0.1.0-beta.1.tar.gz` | Linux (geht auch auf macOS) |
| `SHA256SUMS` | Prüfsummen aller Dateien (Abschnitt 2) |

Die beiden Dateien mit der Endung `.cdx.json` sind Stücklisten der verwendeten Software (SBOM). Zum Testen brauchen Sie sie nicht.

## 2. Prüfsumme kontrollieren

Die Prüfsumme zeigt, dass die Datei vollständig und ohne Übertragungsfehler angekommen ist. Vor einem absichtlich veränderten Release schützt sie nicht, denn die Beta ist nicht signiert.

Öffnen Sie ein Terminal (macOS: Programme > Dienstprogramme > Terminal) oder unter Windows PowerShell. Wechseln Sie in den Download-Ordner, meist mit `cd ~/Downloads` (PowerShell: `cd ~\Downloads`), und geben Sie ein:

- macOS: `shasum -a 256 gateway-ai-0.1.0-beta.1.zip`
- Linux: `sha256sum gateway-ai-0.1.0-beta.1.tar.gz`
- Windows (PowerShell): `Get-FileHash gateway-ai-0.1.0-beta.1.zip -Algorithm SHA256`

Vergleichen Sie die angezeigte Zeichenfolge mit der Zeile für dieselbe Datei in `SHA256SUMS` (öffnen Sie die Datei mit einem Texteditor). PowerShell zeigt Grossbuchstaben, `SHA256SUMS` Kleinbuchstaben; das spielt keine Rolle. Unter Linux geht es auch ohne Vergleich von Hand: `sha256sum --check --ignore-missing SHA256SUMS` meldet für die heruntergeladene Datei «OK». Weicht die Zeichenfolge ab, verwenden Sie die Datei nicht und laden Sie sie neu herunter.

**Safari (macOS):** Safari entpackt die ZIP-Datei je nach Einstellung nach dem Laden selbst und legt das Archiv in den Papierkorb. Der Ordner `gateway-ai-0.1.0-beta.1` liegt dann schon in «Downloads». Für die Prüfsumme legen Sie die ZIP-Datei aus dem Papierkorb zurück (im Papierkorb Rechtsklick auf die Datei, «Zurücklegen»). Soll Safari Archive nicht mehr selbst entpacken, schalten Sie unter Safari > Einstellungen > Allgemein «„Sichere“ Dateien nach dem Laden öffnen» aus.

## 3. Entpacken

- **Windows:** Klicken Sie die ZIP-Datei vor dem Entpacken mit der rechten Maustaste an, wählen Sie «Eigenschaften» und setzen Sie unten das Häkchen bei «Zulassen», falls es angezeigt wird. Dann «OK». Danach Rechtsklick und «Alle extrahieren». Im entpackten Ordner liegt ein weiterer Ordner `gateway-ai-0.1.0-beta.1`; darin finden Sie `starten.cmd`. Starten Sie nichts direkt aus der ZIP-Datei: Der Explorer zeigt ihren Inhalt wie einen Ordner an, entpackt aber nur einzelne Dateien.
- **macOS:** Doppelklick auf die ZIP-Datei. Daneben entsteht der Ordner `gateway-ai-0.1.0-beta.1`. Hat Safari die Datei schon entpackt (Abschnitt 2), liegt der Ordner bereits in «Downloads»; entpacken Sie dann nicht noch einmal.
- **Linux:** `tar -xzf gateway-ai-0.1.0-beta.1.tar.gz`

Legen Sie den Ordner an einen Ort, an dem Sie schreiben dürfen, zum Beispiel in Ihren Benutzerordner. Gateway AI speichert seine Daten im Unterordner `var`.

## 4. uv installieren

uv lädt beim ersten Start ein eigenes Python und die nötigen Pakete. Anleitung des Herstellers: <https://docs.astral.sh/uv/getting-started/installation/>

- **macOS und Linux** (Terminal): `curl -LsSf https://astral.sh/uv/install.sh | sh`
  oder mit Homebrew: `brew install uv`
- **Windows** (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
  oder: `winget install --id=astral-sh.uv -e`

Öffnen Sie danach ein **neues** Terminal- oder PowerShell-Fenster. Mit `uv --version` sehen Sie, ob uv bereit ist.

## 5. Starten

- **macOS:** Terminal öffnen, `cd ` eingeben (mit Leerzeichen), den Ordner `gateway-ai-0.1.0-beta.1` aus dem Finder ins Terminal-Fenster ziehen und Enter drücken. Dann: `sh starten.sh`
- **Linux:** im Terminal in den Ordner wechseln, dann: `sh starten.sh`
- **Windows:** Doppelklick auf `starten.cmd`. Sind Dateiendungen ausgeblendet, heisst die Datei «starten» mit dem Typ «Windows-Befehlsskript». Erscheint «Der Computer wurde durch Windows geschützt», wählen Sie «Weitere Informationen» und dann «Trotzdem ausführen». Tun Sie das nur, wenn die Datei von der Release-Seite (Abschnitt 1) stammt und die Prüfsumme (Abschnitt 2) stimmt.

Beim ersten Start meldet das Fenster «Erster Start: uv lädt Python und die nötigen Pakete aus dem Internet.» Das dauert etwa 1 bis 2 Minuten; dabei zeigt uv einige Zeilen auf Englisch. uv verwendet dafür immer ein eigenes Python, auch wenn auf dem Rechner schon Python installiert ist. Danach zeigt das Fenster:

- einmalig ein **neues Passwort** für die Anmeldung,
- die Adresse der Konsole: `http://127.0.0.1:8080/`.

Unter Windows steht vor dem Passwort zusätzlich eine Warnung zu Speicherabbildern (Abschnitt «Bekannte Grenzen»). Das Passwort kopieren Sie unter Windows so: mit der Maus markieren und Enter drücken (oder mit der rechten Maustaste klicken). Damit endet auch die Markierung. Unter Windows 10 genügt ein Klick ins Fenster, und es zeigt keine neuen Meldungen mehr, bis Sie Esc drücken; der Fenstertitel beginnt dann mit «Auswählen» (auf englischem Windows «Select»). Die Konsole im Browser funktioniert dabei weiter, die Meldungen erscheinen nach Esc. Nur während des Starts hält ein Klick ins Fenster den Start an, bis Sie Esc drücken.

Lassen Sie das Fenster offen, solange Sie testen. Ist Port 8080 schon belegt, nennt das Fenster einen freien Port; findet es keinen, bittet es um einen Port zwischen 1024 und 65535. Starten Sie dann mit diesem Port, zum Beispiel mit `sh starten.sh --port 8090` (Windows: im Ordner in die Adresszeile des Explorers `cmd` eingeben, Enter, dann `starten.cmd --port 8090`), und öffnen Sie `http://127.0.0.1:8090/`.

## 6. Anmelden

Öffnen Sie `http://127.0.0.1:8080/` im Browser und melden Sie sich mit dem Passwort an. Sie finden es jederzeit in der Datei `var/demo.env` im Ordner von Gateway AI, Zeile `GATEWAY_ADMIN_PASSWORD`. Geben Sie das Passwort nicht weiter. Gateway AI ist nur auf diesem Rechner erreichbar.

## 7. Was Sie ausprobieren können

Alle Beispiele verwenden erfundene Daten. Kopieren Sie den Text in «Ausprobieren» ins Feld «Ihre Nachricht». Im Feld «Modell» steht «Demo-Anbieter»: Er antwortet im Gateway selbst, ohne Verbindung zu einem KI-Anbieter.

1. **Harmloser Text.** `Fasse bitte die Vorteile von flexiblen Arbeitszeiten in drei Stichpunkten zusammen.` und «Vorschau anzeigen»: Entscheidung «Unverändert».
2. **Name und E-Mail-Adresse.** `Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com).` und «Vorschau anzeigen»: Entscheidung «Ersetzt». Unter «Das geht an den Anbieter» steht `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]).` Mit «Senden» antwortet der Demo-Anbieter und nennt nur die Platzhalter, die er erhalten hat.
3. **IBAN.** `Bitte überweisen Sie das Honorar an Herrn Hans Muster, IBAN CH93 0076 2011 6238 5295 7.` und «Vorschau anzeigen»: Entscheidung «Geschwärzt», die IBAN wird zu `[REDACTED]`.
4. **Sperre.** `Die AHV-Nummer der neuen Mitarbeiterin lautet 756.1234.5678.97.` und «Senden»: «Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.» Es geht nichts an den Anbieter. Haben Sie vorher schon Nachrichten gesendet, zählt die Meldung auch die Angaben daraus: Gateway AI prüft bei jedem «Senden» den ganzen Verlauf. Mit «Verlauf leeren» beginnen Sie neu.
5. **Prüfung der Antwort.** `Demo: Antwortprüfung` und «Senden»: Der Demo-Anbieter schickt absichtlich eine erfundene IBAN zurück. Gateway AI schwärzt sie auch in der Antwort.
6. **Richtlinie ändern.** Unter «Richtlinie» in der Zeile «E-Mail-Adresse», Spalte «Neue Version», «Schwärzen» wählen und «Als neue Version speichern». Danach ans Ende der Seite scrollen, dort «Version aktivieren» wählen und im Dialog «Version 2 aktivieren?» mit «Version aktivieren» bestätigen. Wiederholen Sie Beispiel 2: Die E-Mail-Adresse wird jetzt geschwärzt. Unter «Versionen» können Sie Version 1 mit «Erneut aktivieren» wieder aktivieren. Der Verlauf unter «Ausprobieren» ist nach dem Wechsel zur «Richtlinie» leer: Die Konsole behält ihn nur, solange Sie dort bleiben. Ein Wechsel in einen anderen Bereich, Neuladen oder Abmelden löscht ihn.
7. **Protokoll und Übersicht.** «Protokoll» zeigt, dass Anfragen stattfanden und wie entschieden wurde, aber keine Texte. «Übersicht» zeigt nur zusammengefasste Werte.
8. **Abmelden.** Unten in der Seitenleiste «Abmelden» wählen. Der Verlauf ist danach gelöscht.

Für Entwicklerinnen und Entwickler (freiwillig): Unter «API-Schlüssel» erstellen Sie mit «Schlüssel erstellen» einen Gateway-Schlüssel. Er ist nur einmal sichtbar. Damit erreichen Sie die Schnittstelle, die einen Teil des Formats von OpenAI annimmt, zum Beispiel auf macOS oder Linux. Geben Sie zuerst diese Zeile ein und drücken Sie Enter. Fügen Sie dann den Gateway-Schlüssel ein und drücken Sie nochmals Enter; die Eingabe bleibt unsichtbar:

```sh
read -rs GW_KEY
```

Senden Sie danach die Anfrage. Haben Sie Gateway AI mit einem anderen Port gestartet (Abschnitt 5), ersetzen Sie vorher `8080` in der Adresse durch diesen Port. Die letzte Zeile löscht den Schlüssel wieder aus der Shell:

```sh
printf 'Authorization: Bearer %s\n' "$GW_KEY" | curl -s -H @- http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"demo","messages":[{"role":"user","content":"Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com)."}]}'
unset GW_KEY
```

So steht der Schlüssel weder in der Befehlszeile noch in der Umgebung anderer Programme. Widerrufen Sie den Schlüssel nach dem Test unter «API-Schlüssel» mit «Widerrufen».

Die Schnittstelle nimmt nur die Rollen `user` und `assistant`, einfachen Text und höchstens 30 Nachrichten an. Streaming, `system`-Nachrichten und Felder wie `temperature` oder `tools` lehnt sie mit `INVALID_REQUEST` ab; Programme, die das senden, funktionieren mit dieser Beta noch nicht. Im Feld `model` steht `demo` oder, mit eigenem Anbieter (Abschnitt 8), `openai` oder `anthropic`.

## 8. Eigener KI-Anbieter (freiwillig)

Ohne weitere Angaben sendet Gateway AI keine Anfrage an einen KI-Anbieter. Wenn Sie einen eigenen Schlüssel von OpenAI oder Anthropic haben, können Sie die Beta damit ausprobieren:

1. Gateway AI beenden (Abschnitt 9) und mit `sh starten.sh --openai` oder `sh starten.sh --anthropic` neu starten (Windows: `starten.cmd --openai` oder `starten.cmd --anthropic` in einem Fenster, das Sie wie in Abschnitt 5 mit `cmd` geöffnet haben). Geben Sie den Schlüssel nie beim Start mit ein: `--openai` und `--anthropic` fragen verdeckt danach.
2. Gateway AI fragt nach dem Schlüssel (die Eingabe bleibt unsichtbar) und nach der Modell-ID. Die Modell-ID finden Sie in der Konsole oder Dokumentation des Anbieters.
3. In der Konsole unter «Anbieter», Bereich «Echte Anbieter», «OpenAI aktivieren» oder «Anthropic aktivieren» anhaken. Das Feld «Anbieterschlüssel» bleibt leer, denn der Schlüssel ist seit dem Start hinterlegt. Steht dort schon etwas, hat es der Browser eingesetzt: Löschen Sie es. Öffnet der Browser beim Klick in das Feld eine Liste mit gespeicherten Passwörtern, schliessen Sie sie mit Esc. Dann «Speichern» wählen.
4. Unter «Ausprobieren» im Feld «Modell» den Anbieter wählen.

Der Schlüssel gilt nur für diesen Start und wird nicht gespeichert. Legen Sie für den Test am besten einen eigenen Schlüssel an und löschen Sie ihn danach beim Anbieter. Auch mit eigenem Anbieter gilt: **nur erfundene Daten**. Die geprüften Anfragen gehen an den Anbieter, die Kosten richten sich nach Ihrem eigenen Vertrag mit ihm. Nach einem Start ohne `--openai` oder `--anthropic` sendet Gateway AI nichts an diesen Anbieter, auch wenn er unter «Anbieter» noch als «Aktiv» erscheint. Ausnahme: Haben Sie `GATEWAY_ALLOW_REAL_PROVIDERS` und den Schlüssel selbst als Umgebungsvariablen gesetzt, bleibt der Anbieter wählbar.

## 9. Beenden

Drücken Sie im Fenster von Gateway AI `Ctrl+C`. Das Fenster meldet «Gateway AI ist beendet.» Unter Windows fragt das Fenster danach eventuell «Batchvorgang abbrechen (J/N)?»; antworten Sie mit `J`. Auf englischem Windows heisst die Frage «Terminate batch job (Y/N)?»; antworten Sie dann mit `Y`. Geht es nach `Ctrl+C` nicht weiter und beginnt der Fenstertitel mit «Auswählen» (englisch «Select»), ist eine Markierung aktiv: Esc drücken und, falls nötig, nochmals `Ctrl+C`.

## 10. Neu beginnen

Beenden Sie Gateway AI und löschen Sie den Ordner `var` im Ordner von Gateway AI. Beim nächsten Start erzeugt Gateway AI ein neues Passwort. Alle bisherigen Daten (API-Schlüssel, Richtlinien, Protokoll) sind dann gelöscht.

## Probleme und Lösungen

Die Meldungen von starten.cmd schreiben Umlaute als ae, oe und ue (zum Beispiel «vollstaendig»).

| Meldung oder Problem | Lösung |
|---|---|
| «Gateway AI braucht das Programm uv» | uv installieren (Abschnitt 4) und ein neues Fenster öffnen |
| «Port 8080 ist belegt oder gesperrt» | mit dem Port starten, den das Fenster nennt, zum Beispiel `--port 8090` (Abschnitt 5). Nennt es keinen, eine Zahl zwischen 1024 und 65535 wählen |
| «Die Pakete liessen sich nicht installieren» | Internetverbindung prüfen und neu starten. Hilft das nicht, uv aktualisieren: `uv self update`, bei einer Installation mit Homebrew `brew upgrade uv`, mit winget `winget upgrade --id=astral-sh.uv -e` |
| Eine englische Meldung «No interpreter found for Python >=3.12.4, <3.13 in managed installations» über der Meldung «Die Pakete liessen sich nicht installieren», mit dem Hinweis, Python-Downloads seien auf `manual` oder `never` gesetzt | uv lädt Python hier nicht selbst. Einmal `uv python install ">=3.12.4,<3.13"` ausführen (genau so, mit den Anführungszeichen) und neu starten. Die englische Warnung «… is not on your PATH» dabei ist harmlos. Bei `never` lehnt uv auch das ab: die Einstellung `python-downloads` in der Datei `uv.toml` oder die Umgebungsvariable `UV_PYTHON_DOWNLOADS` auf `manual` ändern und den Befehl wiederholen, oder die IT fragen |
| Eine englische Warnung, die mit «warning: `build_system.requires = ["uv-build>=0.11,<0.12"]` does not contain the current uv version» beginnt | Neuere uv-Versionen zeigen sie beim ersten Start einmal an. Sie ist harmlos, der Start geht weiter |
| «Gateway AI ist nicht vollständig entpackt» | das ganze Archiv entpacken (Abschnitt 3) und `starten.sh` oder `starten.cmd` im entpackten Ordner starten |
| «Gateway AI startet nicht: ungültige Angabe (…)» | die Angaben nach `starten.sh` oder `starten.cmd` prüfen. Erlaubt sind `--port` mit einer Zahl von 1 bis 65535, `--openai`, `--anthropic`, `--version` und `--help`. Einen Schlüssel nie beim Start mitgeben (Abschnitt 8) |
| Windows: «Gateway AI kann den eigenen Ordner nicht oeffnen» | das Archiv auf ein lokales Laufwerk entpacken, zum Beispiel in den Ordner Downloads |
| Windows: «Unter Windows starten Sie Gateway AI mit starten.cmd» | Geöffnet hat sich `starten.sh`, zum Beispiel in der Git Bash. Enter drücken und `starten.cmd` doppelklicken (Abschnitt 5) |
| Windows: Das Fenster schliesst sich sofort | im Ordner in die Adresszeile des Explorers `cmd` eingeben, Enter, dann `starten.cmd` eingeben; die Meldung bleibt sichtbar |
| Windows: «Der Computer wurde durch Windows geschützt» | «Weitere Informationen», dann «Trotzdem ausführen» (Abschnitt 5) |
| Windows: Im Fenster von Gateway AI erscheinen keine neuen Meldungen, oder der Start geht nicht weiter | Beginnt der Fenstertitel mit «Auswählen» (englisch «Select»), ist eine Markierung aktiv: ins Fenster klicken und Esc drücken. Nach dem Start funktioniert die Konsole im Browser in der Zwischenzeit weiter, während des Starts erst nach Esc (Abschnitt 5) |
| Der Browser erreicht die Konsole nicht | Läuft das Fenster von Gateway AI noch? Stimmt der Port? Die Adresse beginnt mit `http://`, nicht `https://`. Windows: Beginnt der Fenstertitel mit «Auswählen» (englisch «Select»), ins Fenster klicken und Esc drücken |
| Passwort vergessen | Es steht in `var/demo.env`, Zeile `GATEWAY_ADMIN_PASSWORD` |
| «Das Feld ist leer. Fügen Sie den Schlüssel ein.» oder «Nicht gesendet: Echte Anbieter sind nicht freigeschaltet.» unter «Anbieter» | Gateway AI beenden und mit `--openai` oder `--anthropic` neu starten (Abschnitt 8). Das Fenster fragt dann nach dem Schlüssel; in der Konsole müssen Sie ihn nicht eintragen |
| Meldung zu `var/demo.env`, zum Beispiel «ist nicht lesbar» | Datei korrigieren oder neu beginnen (Abschnitt 10) |
| Eigener KI-Anbieter: «Das Modell hat keine verwertbare Antwort geliefert.» oder «Gekürzt: Die Antwort hat das Längenlimit erreicht.» | Schlüssel und Modell-ID prüfen. Stimmen beide, ist wahrscheinlich das Limit von 2048 Tokens pro Antwort erreicht; bei Modellen mit Denkphase zählen die Denk-Tokens mit. Unter «Anbieter» im Feld «Modell-ID» ein Modell ohne Denkphase eintragen und «Speichern» wählen. Dieser Eintrag gilt auch nach einem Neustart und hat Vorrang vor der Modell-ID, nach der das Fenster beim Start fragt |
| Eigener KI-Anbieter: «Der Anbieter nimmt zurzeit keine weiteren Anfragen an.» | Der Anbieter hat ein Limit gemeldet. Kurz warten und erneut senden; bleibt die Meldung, Limits und Guthaben im Konto beim Anbieter prüfen |
| Eigener KI-Anbieter: «Das Modell hat nicht rechtzeitig geantwortet.» | Gateway AI wartet höchstens 30 Sekunden. Eine kürzere Antwort verlangen oder ein schnelleres Modell wählen |
| Eigener KI-Anbieter: «Das Modell hat keine verwertbare Antwort geliefert.» oder «Das Modell hat nicht rechtzeitig geantwortet.», und unter «Protokoll» steht «nicht übermittelt» | Gateway AI erreicht den Anbieter wahrscheinlich nicht: Internetverbindung prüfen. Hinter einem Firmen-Proxy mit dem Demo-Anbieter testen oder, wenn die Regeln Ihrer Firma es erlauben, in einem Netz ohne Proxy: Gateway AI verwendet keine Proxy-Einstellungen des Rechners |
| «Zu viele Anfragen in kurzer Zeit.» | Pro Minute sind höchstens zehn Vorschauen möglich. Die Sekunden abwarten, die in der Meldung stehen |
| «Hinweis: Die Konsole fehlt» | Der Ordner `apps/web/dist` fehlt; das Archiv neu herunterladen und ganz entpacken |
| «Eine Angabe überschreitet ein Limit.» unter «Ausprobieren» | Ein Gespräch fasst höchstens 15 Fragen mit ihren Antworten, zusammen rund 60'000 Zeichen. «Verlauf leeren» wählen und neu beginnen. Erscheint die Meldung schon bei der ersten Nachricht oder bei «Vorschau anzeigen», ist der Text selbst zu lang: Text kürzen |

## Bekannte Grenzen

- Beta-Version: nur zum Testen mit erfundenen Daten, nicht für den produktiven Einsatz.
- Gateway AI prüft nur Anfragen, die über Gateway AI laufen. Die eigenen Apps und Webseiten der KI-Anbieter sind nicht abgedeckt.
- Gateway AI läuft nur lokal auf `127.0.0.1` und ist von anderen Rechnern aus nicht erreichbar. Die Verbindung zwischen Browser und Gateway ist nicht verschlüsselt (`http`, kein TLS).
- Die Schnittstelle für eigene Programme nimmt nur einen Teil des OpenAI-Formats an: kein Streaming, keine `system`-Nachrichten, keine Felder wie `temperature` oder `tools`.
- Die Erkennung kann Angaben übersehen oder Harmloses als Angabe einstufen. Pseudonymisierte Texte können weiterhin auf Personen schliessen lassen.
- Die Beta prüft ohne lokales Modell. Sie erkennt deshalb keine besonders schützenswerten Angaben, zum Beispiel zur Gesundheit, und keine Postadressen, auch wenn die Richtlinie diese Kategorien aufführt («Besonders schützenswerte Angabe», «Postadresse»). Namen erkennt sie nur nach einer Anrede wie Frau oder Herr, nach Abkürzungen wie Dr. oder Prof., nach einer Schlussformel wie «Freundliche Grüsse,» oder wenn auf einen Vornamen aus einer kurzen eingebauten Liste ein Nachname folgt oder davor ein Gruss wie «Hallo» steht. Viele Namen übersieht sie, zum Beispiel in «Anna kommt morgen» oder «Direktorin Muster kommt morgen».
- Core-Dumps (Speicherabbilder nach einem Absturz) schaltet Gateway AI unter Linux und macOS ab, bevor ein Geheimnis im Prozess liegt. Unter Windows geht das nicht: Das Fenster zeigt beim Start die Warnung «core_dumps_not_limited: Dieses System kennt kein RLIMIT_CORE. …». Ob ein Absturz dann ein Speicherabbild mit Rohtext und Schlüsseln schreibt, bestimmt die Windows-Fehlerberichterstattung.
- Es gibt einen einzigen Zugang (Demo-Administrator mit Passwort), keine Benutzerverwaltung.
- Übersetzer, Schreibhilfen und KI-Assistenten im Browser können Texte in der Konsole mitlesen und an ihre Anbieter senden, bevor Gateway AI sie prüft. Schalten Sie solche Erweiterungen für den Test aus.
- Die Daten im Ordner `var` sind nicht verschlüsselt. Löschen Sie den Ordner nach dem Test, wenn Sie die Beta nicht mehr brauchen.
- Updates gibt es nicht automatisch. Eine neue Beta-Version kommt als neues Archiv.
- Automatisch geprüft ist das Paket auf macOS 15, Windows Server 2025 und Ubuntu 24.04 (x86_64). Andere Systeme, auch Windows 10 und 11, sind noch nicht geprüft.

## Rückmeldung

Wir freuen uns über Rückmeldungen, Fehlerberichte und Vorschläge über das Formular (dafür brauchen Sie ein kostenloses GitHub-Konto): <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/issues/new?template=beta-rueckmeldung.yml>

Schreiben Sie dort keine echten Daten, kein Passwort und keinen Schlüssel hinein, auch nicht in Bildschirmfotos. Ersetzen Sie in kopierten Ausgaben Ihren Benutzernamen in Pfaden durch NAME.

Sicherheitsprobleme bitte nicht im Formular melden, sondern wie in SECURITY.md beschrieben. Sie finden die Datei unter <https://github.com/TheWishin/AI-Gateway-Privacy-Filter/blob/main/SECURITY.md>.

---

Beta-Version, nicht für den produktiven Einsatz. © 2026 LeLu KLG. Alle Rechte vorbehalten. Sie dürfen diese Beta herunterladen und auf Ihren eigenen Rechnern mit erfundenen Daten testen. Weitere Rechte, zum Beispiel zur Weitergabe oder zum produktiven Einsatz, erteilt sie nicht.
