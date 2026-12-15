# Startanleitung Demo D1 auf einem frischen MacBook

Status: für die Vorführung · Stand: 15.12.2026 · Für: Owner, Demo am Abend · Gilt für: macOS auf Apple Silicon · Bezug: `scripts/demo.sh`, `README.md`, `compose.yaml`, `apps/gateway/src/gateway/platform/config.py`, Drehbuch `docs/runbooks/demo-d1-drehbuch.md`

Die Demo verwendet nur erfundene Testdaten.

## 1. Voraussetzungen

| Was | Prüfen | Installieren |
|---|---|---|
| git | `git --version` | Beim ersten Aufruf bietet macOS die Command Line Tools an, oder `brew install git` |
| uv | `uv --version` | Offizieller Installer von docs.astral.sh/uv oder `brew install uv` |
| Node 22 mit npm | `node --version` zeigt v22 | `brew install node@22` (dann den Hinweis von Homebrew zum PATH befolgen) oder `nvm install 22` |
| openssl | `openssl version` | auf macOS vorhanden |

Terminal neu öffnen, damit die neuen Programme im Pfad sind. Internet wird beim ersten Start gebraucht (Abhängigkeiten). Danach läuft die Demo mit dem Demo-Anbieter ohne Netz.

## 2. Repository holen und starten

```bash
git clone <Adresse des Repositories> gateway-ai
cd gateway-ai
./scripts/demo.sh
```

Was das Skript tut (so im Skript nachlesbar):

1. Es prüft, dass `uv`, `npm` und `openssl` vorhanden sind, sonst bricht es mit «Fehlt: ...» ab.
2. Es legt `var/` an (Rechte 700). Beim ersten Start erzeugt es `var/demo.env` mit `GATEWAY_ADMIN_PASSWORD` und `GATEWAY_KEY_PEPPER` und zeigt das neue Passwort einmal an. Beim nächsten Start wird die Datei wiederverwendet.
3. Es installiert Python-Abhängigkeiten (`uv sync --locked --no-dev`) und baut die Oberfläche (`npm ci`, `npm run build`).
4. Es startet das Gateway auf `http://127.0.0.1:8080` (Standard; änderbar mit `GATEWAY_PORT` und `GATEWAY_BIND_HOST`). Beenden mit Ctrl+C.

Das erste Starten dauert wegen der Installation einige Minuten. Das Passwort steht auch später in `var/demo.env` in der Zeile `GATEWAY_ADMIN_PASSWORD`. Diese Datei nie weitergeben, nie in Chats oder Tickets einfügen und nie ins Repository legen (`var/` ist nicht für Commits gedacht).

## 3. Anmelden und ausprobieren

1. Im Browser `http://127.0.0.1:8080` öffnen.
2. Mit dem Demo-Passwort aus `var/demo.env` anmelden (lokaler Demo-Zugang, kein Single Sign-on). Die Oberfläche öffnet «Ausprobieren», im Feld «Modell» steht «Demo-Anbieter».
3. Den Text aus Szenario `person-und-email` in `tests/fixtures/demo/scenarios.json` in «Ihre Nachricht» einfügen: «Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com).» und «Vorschau anzeigen» wählen. Die Vorschau zeigt die Entscheidung «Ersetzt» und `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]).`
4. «Senden» wählen. Der **Demo-Anbieter** antwortet ohne Netzwerk und nennt nur die Platzhalter, die er erhalten hat. Es wird nichts versendet.

Als eigenes App-Fenster ohne Adressleiste (optional, für die Vorführung empfohlen):

- Safari (ab macOS Sonoma): `http://127.0.0.1:8080` öffnen, dann «Ablage > Zum Dock hinzufügen …». Die Konsole startet danach aus dem Dock als «Gateway AI». Das App-Fenster hat eigene Website-Daten, deshalb dort einmal neu anmelden.
- Chrome: im Menü unter «Streamen, speichern und teilen» den Eintrag «Gateway AI installieren» wählen. Heisst er anders, «Verknüpfung erstellen» mit «Als Fenster öffnen» nehmen. Edge: Menü «Apps» > «Diese Website als App installieren».
- Zurück zum Browser: das App-Fenster schliessen und die Adresse wieder im Browser öffnen. Entfernen wie jede andere App.

Die Oberfläche zeigt die Demo-Grenzen (Infoleiste «Demo» oben im Fenster). Die Erkennung ist nicht lückenlos, das gehört zur Ansage in der Vorführung. Den Ablauf der Vorführung mit allen erwarteten Ergebnissen beschreibt das Drehbuch `docs/runbooks/demo-d1-drehbuch.md`.

## 4. Echte Anbieter (optional)

Echte Anbieter sind standardmässig aus. Echte Schlüssel gehören in keine Datei, auch nicht in `var/demo.env`, und nie in Chats oder Tickets. Sie werden nur in der Shell dieses Macs gesetzt.

`scripts/demo.sh` endet mit `exec uv run ... gateway-demo`: Das Terminal ist danach vom laufenden Gateway belegt. Deshalb gilt diese Reihenfolge, alles im selben Terminal und im Repository-Verzeichnis:

1. Das Modell kommt aus der Konsole des Herstellers. Es gibt keinen Standardwert, das Gateway verlangt eine Angabe.
2. Zuerst die Variablen setzen (noch kein Gateway starten). Für OpenAI:

```bash
export GATEWAY_ALLOW_REAL_PROVIDERS=true
read -s GATEWAY_OPENAI_API_KEY && export GATEWAY_OPENAI_API_KEY
export GATEWAY_OPENAI_MODEL="<Modell-ID aus der Konsole des Herstellers>"
```

Für Anthropic stattdessen `GATEWAY_ANTHROPIC_API_KEY` und `GATEWAY_ANTHROPIC_MODEL`. `read -s` fragt den Schlüssel verdeckt ab, er landet nicht in der Shell-Historie und nicht im Bildschirm.

3. Dann im selben Terminal den Rauchtest ausführen, bevor die Oberfläche benutzt wird:

```bash
uv run --locked python scripts/provider_smoke.py --provider openai --confirm-real-call
```

Der Test sendet einen einzigen synthetischen Prompt und gibt nur Ergebnis, Abschlussgrund, Token-Verbrauch und die Angabe aus, ob die Antwort «OK» ist. Er gibt weder Schlüssel noch Text aus. Der Aufruf kostet Geld beim Hersteller.

4. Erst nach erfolgreichem Rauchtest im selben Terminal das Gateway starten:

```bash
./scripts/demo.sh
```

Das Terminal bleibt nun belegt. Wer ein zweites Terminal braucht, muss dort die Variablen aus Schritt 2 erneut setzen, sie gelten nur für das Terminal, in dem sie gesetzt wurden.

5. In der Oberfläche unter «Anbieter» erscheint der Anbieter mit «Schlüssel hinterlegt» und dem Status «Deaktiviert». Das Gateway hat den Schlüssel aus der Umgebung übernommen; er muss nicht eingetippt werden. «OpenAI aktivieren» (bzw. «Anthropic aktivieren») anhaken, das Feld «Modell-ID» leer lassen (dann gilt `GATEWAY_OPENAI_MODEL`) und «Speichern» wählen.

6. Unter «Ausprobieren» das Modell «OpenAI» wählen und nur synthetische Daten verwenden. Nach der Vorführung das Terminal schliessen.

Hinweis: Das Gateway nutzt bewusst keine Proxy-Einstellungen der Umgebung. Hinter einem Firmen-Proxy schlagen Rauchtest und Anbieteraufrufe deshalb fehl; die Demo dann mit dem Demo-Anbieter zeigen.

## 5. Variante mit Docker Compose (optional)

Voraussetzung: Docker Desktop läuft.

```bash
set -a; . var/demo.env; set +a   # nach dem ersten Lauf von scripts/demo.sh; sonst Werte selbst setzen
docker compose up --build
```

Das Compose-File veröffentlicht den Port nur auf `127.0.0.1:8080`, hält echte Anbieter standardmässig aus und bricht ohne `GATEWAY_ADMIN_PASSWORD` oder `GATEWAY_KEY_PEPPER` mit einer Meldung ab. Daten liegen im Volume `gateway-data`. Mit lokalem Klassifizierer: `docker compose --profile ollama up` (dauert länger, lädt ein Modell; für die Demo nicht nötig).

## 6. Fehlerbehebung

| Meldung oder Symptom | Bedeutung | Abhilfe |
|---|---|---|
| Port 8080 belegt («address already in use») | Ein anderes Programm oder ein alter Lauf nutzt den Port | Altes Terminal beenden oder `GATEWAY_PORT=8090 ./scripts/demo.sh`, dann die Adresse mit neuem Port öffnen |
| «Fehlt: uv/npm/openssl» | Voraussetzung nicht installiert oder Pfad fehlt | Abschnitt 1, Terminal neu öffnen |
| `GATEWAY_ADMIN_PASSWORD fehlt` | Variable nicht gesetzt (z. B. bei Start ohne Skript) | Über `./scripts/demo.sh` starten, es liest `var/demo.env` |
| `GATEWAY_ADMIN_PASSWORD ist zu kurz` | Weniger als 12 Zeichen | Passwort in `var/demo.env` verlängern oder `var/` löschen (Abschnitt 8) |
| `GATEWAY_KEY_PEPPER fehlt oder ist zu kurz` | Pepper kürzer als 32 Zeichen oder leer | `var/demo.env` prüfen oder `var/` löschen |
| `GATEWAY_KEY_PEPPER darf nicht gleich dem Admin-Passwort sein` | Beide Werte identisch | Werte trennen |
| `GATEWAY_*_MODEL hat ein ungültiges Format` | Modell-ID mit unzulässigen Zeichen | ID aus der Konsole exakt kopieren |
| Node-Version falsch, `npm ci` schlägt fehl | Nicht Node 22 | `node --version` prüfen, Node 22 aktivieren |
| 503 `PRIVACY_UNAVAILABLE` | Die Datenschutzprüfung ist nicht verfügbar (z. B. Klassifizierer nicht erreichbar). Das Gateway gibt dann bewusst nichts weiter (fail closed). | Mit `GATEWAY_CLASSIFIER=heuristic` (Standard) starten; bei `ollama` prüfen, ob der Dienst läuft; dann erneut senden |
| `REAL_PROVIDERS_DISABLED` | Echter Anbieter gewählt, aber `GATEWAY_ALLOW_REAL_PROVIDERS` nicht `true` | Abschnitt 4, neu starten |
| Provider 401 | Schlüssel falsch, abgelaufen oder für anderes Konto | Schlüssel in der Konsole des Herstellers prüfen, neu setzen, neu starten. Erscheint im Gateway als `PROVIDER_ERROR`, in der Oberfläche als «Das Modell hat keine verwertbare Antwort geliefert.» |
| Provider 429 | Kontingent oder Rate-Limit beim Hersteller erreicht | Warten, Kontingent prüfen. Keine automatische Wiederholung. Erscheint als `PROVIDER_ERROR` mit Grund `PROVIDER_RATE_LIMITED`, in der Oberfläche als «Der Anbieter nimmt zurzeit keine weiteren Anfragen an.» |
| 429 `RATE_LIMITED`, «Zu viele Anfragen in kurzer Zeit.» | Limit des Gateways, zum Beispiel mehr als zehn Vorschauen pro Minute | Die Zeit aus dem Header `Retry-After` bzw. aus der Meldung abwarten |
| 403 `POLICY_BLOCKED` | Richtlinie hat die Anfrage gesperrt (gewollt, z. B. bei AHV-Nummer) | Kein Fehler, Teil der Vorführung |
| Anmeldung schlägt fehl | Falsches Passwort | Zeile `GATEWAY_ADMIN_PASSWORD` in `var/demo.env` prüfen |

## 7. Browsertest (optional)

Der Browsertest spielt das Drehbuch automatisch durch. Er startet ein eigenes Gateway auf `127.0.0.1:8093` mit einer eigenen Datenbank in einem temporären Verzeichnis und erzeugt Passwort und Pepper für jeden Lauf neu. `var/demo.env` und die Demo-Datenbank bleiben unberührt.

```bash
cd apps/web
npx playwright install chromium   # einmalig, lädt den Testbrowser (Internet nötig)
npm run build
npm run e2e
```

Erwartet ist «21 passed». Meldet der Lauf «9 skipped», fehlt im Stand der Regel-Scanner (D1-03): Der Test erkennt das selbst und überspringt die Schritte mit einer Prüfentscheidung. Dann sperrt auch das Demo-Gateway jede Vorschau und jede Anfrage (Drehbuch, Offene Punkte 4). Ist Port 8093 belegt, mit `GW_E2E_PORT=8094 npm run e2e` starten.

## 8. Beenden und zurücksetzen

- Beenden: Ctrl+C im Terminal. Mit Docker: `docker compose down`.
- Alles zurücksetzen (Datenbank, Passwort, Pepper): Gateway beenden, dann `rm -rf var/`. Beim nächsten Start erzeugt das Skript neue Werte.
- Docker-Daten löschen: `docker compose down -v`.
- Schlüssel der Anbieter: Terminal schliessen. Bei Verdacht auf Weitergabe den Schlüssel in der Konsole des Herstellers widerrufen.

## 9. Vor der Vorführung kurz prüfen

1. Gateway läuft, Anmeldung klappt.
2. Der Text aus `person-und-email` zeigt in der Vorschau `[PERSON_1]` und `[EMAIL_1]`.
3. Der Text aus `ahv-nummer-sperre` wird gesperrt («Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.»).
4. Bildschirm zeigt kein Passwort und keine Schlüssel.
5. Ansage: Die Erkennung ist nicht lückenlos. Die Apps der Hersteller laufen am Gateway vorbei (siehe `docs/konzeption/desktop-apps-durchsetzung.md`).
