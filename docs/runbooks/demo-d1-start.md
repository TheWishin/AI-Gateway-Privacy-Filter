# Startanleitung Demo D1 auf einem frischen MacBook

Status: für die Vorführung · Stand: 15.12.2026 · Für: Owner, Demo am Abend · Gilt für: macOS auf Apple Silicon, Terminal mit zsh, Safari, auch ohne Homebrew · Bezug: `scripts/demo.sh`, `scripts/provider_smoke.py`, `README.md`, `compose.yaml`, `apps/gateway/src/gateway/platform/config.py`, Drehbuch `docs/runbooks/demo-d1-drehbuch.md`

Die Demo verwendet nur erfundene Testdaten.

## 1. Voraussetzungen

| Was | Prüfen | Installieren |
|---|---|---|
| git | `git --version` | Ohne Homebrew: Command Line Tools von Apple (Schritt 1 unten). Mit Homebrew: `brew install git` |
| uv | `uv --version` | Ohne Homebrew: offizieller Installer (Schritt 2 unten). Mit Homebrew: `brew install uv` |
| Node 22 mit npm | `node --version` zeigt v22.12 oder neuer | Ohne Homebrew: Installationspaket von nodejs.org (Schritt 3 unten). Mit Homebrew: `brew install node@22` (dann den Hinweis von Homebrew zum PATH befolgen). Oder `nvm install 22` |
| Python 3.12 | nicht nötig | uv lädt Python 3.12 beim ersten Start selbst |
| openssl | `openssl version` | auf macOS vorhanden |

Ohne Homebrew:

1. git: im Programm Terminal `git --version` eingeben. Auf einem frischen Mac bietet macOS dann die Command Line Tools an. Die Installation bestätigen und abwarten.
2. uv: im Terminal den offiziellen Installer von docs.astral.sh/uv ausführen:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

3. Node 22: in Safari https://nodejs.org/dist/latest-v22.x/ öffnen, die Datei mit der Endung `.pkg` laden, öffnen und der Installation folgen.

Nach jeder Installation ein neues Terminal-Fenster öffnen, damit die neuen Programme im Pfad sind. Dann die Befehle aus der Spalte «Prüfen» ausführen. Node muss v22.12 oder neuer zeigen: Vite, mit dem `scripts/demo.sh` die Oberfläche baut, verlangt bei Node 22 mindestens 22.12 (`apps/web/package-lock.json`). CI baut mit Node 22.

Internet wird beim ersten Start gebraucht (Abhängigkeiten, Python). Danach läuft die Demo mit dem Demo-Anbieter ohne Netz.

## 2. Repository holen und starten

```bash
git clone <Adresse des Repositories> gateway-ai
cd gateway-ai
./scripts/demo.sh
```

`<Adresse des Repositories>` samt spitzen Klammern durch die Adresse ersetzen.

Was das Skript tut (so im Skript nachlesbar):

1. Es prüft, dass `uv`, `npm` und `openssl` vorhanden sind, sonst bricht es mit «Fehlt: ...» ab.
2. Es legt `var/` an (Rechte 700). Beim ersten Start erzeugt es `var/demo.env` mit `GATEWAY_ADMIN_PASSWORD` und `GATEWAY_KEY_PEPPER` und zeigt das neue Passwort einmal an. Beim nächsten Start wird die Datei wiederverwendet.
3. Es installiert Python-Abhängigkeiten (`uv sync --locked --no-dev`) und baut die Oberfläche (`npm ci`, `npm run build`).
4. Es startet das Gateway auf `http://127.0.0.1:8080` (Standard; Port änderbar mit `GATEWAY_PORT`, `GATEWAY_BIND_HOST` nimmt nur Loopback-Adressen wie `127.0.0.1`, `::1` oder `localhost`). Beenden mit Ctrl+C.

Das erste Starten dauert wegen der Installation einige Minuten. Das Passwort steht auch später in `var/demo.env` in der Zeile `GATEWAY_ADMIN_PASSWORD`. Diese Datei nie weitergeben, nie in Chats oder Tickets einfügen und nie ins Repository legen (`var/` ist nicht für Commits gedacht).

## 3. Anmelden und ausprobieren

1. Im Browser `http://127.0.0.1:8080` öffnen.
2. Mit dem Demo-Passwort aus `var/demo.env` anmelden (lokaler Demo-Zugang, kein Single Sign-on). Die Oberfläche öffnet «Ausprobieren», im Feld «Modell» steht «Demo-Anbieter».
3. Den Text aus Szenario `person-und-email` in `tests/fixtures/demo/scenarios.json` in «Ihre Nachricht» einfügen: «Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com).» und «Vorschau anzeigen» wählen. Die Vorschau zeigt die Entscheidung «Ersetzt» und `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]).`
4. «Senden» wählen. Der **Demo-Anbieter** antwortet ohne Netzwerk und nennt nur die Platzhalter, die er erhalten hat. Es wird nichts versendet.

Vor der Nutzung anderer lokaler Webdienste (andere Programme auf `127.0.0.1` oder `localhost`) im selben Browserprofil abmelden: Der Browser sendet das Sitzungs-Cookie an jeden Port derselben Adresse.

«Vorschau anzeigen» geht höchstens zehnmal innerhalb einer Minute. Browser-Tab und App-Fenster zählen zusammen, «Senden» zählt nicht. Beim elften Mal erscheint «Zu viele Anfragen in kurzer Zeit.» mit der Wartezeit in Sekunden.

Als eigenes App-Fenster ohne Adressleiste (optional, für die Vorführung empfohlen):

- Safari (ab macOS Sonoma 14): `http://127.0.0.1:8080` öffnen, dann «Ablage > Zum Dock hinzufügen …». Die Konsole startet danach aus dem Dock als «Gateway AI». Das App-Fenster hat eigene Website-Daten, deshalb dort einmal neu anmelden.
- Chrome: im Menü unter «Streamen, speichern und teilen» den Eintrag «Gateway AI installieren» wählen. Heisst er anders, «Verknüpfung erstellen» mit «Als Fenster öffnen» nehmen. Edge: Menü «Apps» > «Diese Website als App installieren».
- Zurück zum Browser: das App-Fenster schliessen und die Adresse wieder im Browser öffnen. Entfernen wie jede andere App.
- Look umschalten: in einem Safari-Tab `http://127.0.0.1:8080/?look=windows` öffnen (Windows-Look). `?look=mac` wählt den Mac-Look, `?look=auto` wieder den Look nach Betriebssystem. Das geht nur im Safari-Tab, das App-Fenster hat keine Adressleiste. Safari merkt sich die Wahl für seine Tabs. Im App-Fenster gilt sie nicht, es hat eigene Website-Daten.

Die Oberfläche zeigt die Demo-Grenzen (Infoleiste «Demo» oben im Fenster). Die Erkennung ist nicht lückenlos, das gehört zur Ansage in der Vorführung. Den Ablauf der Vorführung mit allen erwarteten Ergebnissen beschreibt das Drehbuch `docs/runbooks/demo-d1-drehbuch.md`.

## 4. Echte Anbieter (optional)

Echte Anbieter sind standardmässig aus. Echte Schlüssel gehören in keine Datei, auch nicht in `var/demo.env`, und nie in Chats oder Tickets. Sie werden nur in der Shell dieses Macs gesetzt.

`scripts/demo.sh` endet mit `exec uv run ... gateway-demo`: Das Terminal ist danach vom laufenden Gateway belegt. Deshalb gilt diese Reihenfolge, alles im selben Terminal und im Repository-Verzeichnis:

1. Das Modell kommt aus der Konsole des Herstellers. Es gibt keinen Standardwert, das Gateway verlangt eine Angabe. Für die Demo ein Modell ohne Denkphase wählen (beim Hersteller oft «Reasoning» oder «Thinking» genannt): Bei Modellen mit Denkphase zählen die Denk-Tokens zum Limit von 2048 Tokens pro Antwort. Eine lange Antwort kann dann abbrechen oder ganz ausbleiben. Unter «Ausprobieren» steht bei einer gekürzten Antwort «Gekürzt: Die Antwort hat das Längenlimit erreicht.», fehlt die Antwort ganz, erscheint «Das Modell hat keine verwertbare Antwort geliefert.»
2. Zuerst die Variablen setzen (noch kein Gateway starten). Die Zeilen einzeln eingeben und jede mit Enter abschliessen. Nur die Zeilen des Anbieters eingeben, der vorgeführt wird. Für OpenAI:

```bash
export GATEWAY_ALLOW_REAL_PROVIDERS=true
read -s GATEWAY_OPENAI_API_KEY && export GATEWAY_OPENAI_API_KEY
export GATEWAY_OPENAI_MODEL="<Modell-ID aus der Konsole des Herstellers>"
```

Für Anthropic:

```bash
export GATEWAY_ALLOW_REAL_PROVIDERS=true
read -s GATEWAY_ANTHROPIC_API_KEY && export GATEWAY_ANTHROPIC_API_KEY
export GATEWAY_ANTHROPIC_MODEL="<Modell-ID aus der Konsole des Herstellers>"
```

Nach der Zeile mit `read -s` zeigt zsh keine Eingabeaufforderung und wartet. Jetzt den Schlüssel einfügen und Enter drücken. Es erscheint nichts, auch keine Sterne. So landet der Schlüssel weder in der Shell-Historie noch auf dem Bildschirm. Den Schlüssel nie an der normalen Eingabeaufforderung einfügen: Dort landet er in der Shell-Historie.

In der letzten Zeile `<Modell-ID aus der Konsole des Herstellers>` samt spitzen Klammern durch die Modell-ID ersetzen. Die Anführungszeichen bleiben. Mit einem ungültigen Wert startet das Gateway gar nicht, auch nicht für den Demo-Anbieter. Es meldet dann «Gateway AI startet nicht: GATEWAY_OPENAI_MODEL hat ein ungültiges Format.» (bei Anthropic `GATEWAY_ANTHROPIC_MODEL`). Abhilfe: `unset GATEWAY_OPENAI_MODEL` (bzw. `unset GATEWAY_ANTHROPIC_MODEL`) eingeben oder die Variable mit der richtigen ID neu setzen und den Rauchtest (Schritt 3) wiederholen, dann `./scripts/demo.sh` starten. Ohne Variable die Modell-ID in der Karte des Anbieters eintragen (Schritt 5).

3. Dann im selben Terminal den Rauchtest ausführen, bevor die Oberfläche benutzt wird. Für Anthropic `--provider anthropic` statt `--provider openai`:

```bash
uv run --locked python scripts/provider_smoke.py --provider openai --confirm-real-call
```

Der Test sendet einen einzigen synthetischen Prompt. Er gibt weder Schlüssel noch Text aus, nur Ergebnis, Abschlussgrund, Token-Verbrauch, Antwortlänge und ob die Antwort «OK» lautet. Der Aufruf kostet Geld beim Hersteller. Ob `GATEWAY_ALLOW_REAL_PROVIDERS=true` gesetzt ist, prüft der Test nicht.

- Erfolg (Exit-Code 0): «Ergebnis: erfolgreich» und «Antwort gleich OK: ja». «Antwort gleich OK: nein» ist kein Fehler: Das Modell hat geantwortet, nur nicht wörtlich «OK». Steht dabei «Abschlussgrund: length», hat die Antwort das Limit erreicht. Dann ein Modell ohne Denkphase wählen (Schritt 1).
- Abgebrochen (Exit-Code 2): «Abgebrochen: …». Die Meldung nennt, was fehlt oder ungültig ist, meist der Schlüssel oder das Modell. Es wurde nichts gesendet. Schritt 2 wiederholen.
- Fehlgeschlagen (Exit-Code 1): «Ergebnis: fehlgeschlagen» und «Grundcode: …». Bei einem Fehlerstatus des Anbieters folgt «HTTP-Status des Anbieters: …».

| Grundcode | Bedeutung | Abhilfe |
|---|---|---|
| `credential_unavailable` | Der Schlüssel hat ein falsches Format, zum Beispiel ein Leerzeichen oder weniger als 8 Zeichen. Es wurde nichts gesendet. | Schlüssel neu kopieren, die Zeile mit `read -s` wiederholen |
| `upstream_auth_failed` (HTTP 401 oder 403) | Der Anbieter lehnt den Schlüssel ab | Schlüssel in der Konsole des Herstellers prüfen und neu setzen |
| `upstream_rejected` (anderer HTTP-Status 4xx) | Der Anbieter lehnt die Anfrage ab. 404 heisst meist: Modellname falsch. Bei Anthropic auch: kein Guthaben, Problem mit der Zahlung oder Ausgabenlimit erreicht (400 oder 402) | Modell-ID exakt aus der Konsole kopieren. Guthaben, Zahlung und Limits in der Konsole prüfen |
| `upstream_rate_limited` (HTTP 429) | Zu viele Anfragen. Bei OpenAI auch: kein Guthaben mehr | Warten, Guthaben in der Konsole prüfen |
| `upstream_unavailable` (HTTP 5xx) | Störung beim Anbieter | Später erneut versuchen |
| `connect_failed`, `dns_failed`, `tls_failed`, `connect_timeout` | Keine direkte Verbindung zum Anbieter, zum Beispiel wegen eines Firmen-Proxys. Es wurde nichts gesendet. | Anderes Netz verwenden oder die Demo mit dem Demo-Anbieter zeigen (Hinweis unten) |
| `response_schema` | Keine verwertbare Antwort, zum Beispiel eine leere | Erneut versuchen. Bleibt es dabei, ein Modell ohne Denkphase wählen |
| anderer Grundcode | Fehler bei Verbindung oder Antwort | Erneut versuchen. Bleibt der Fehler, die Demo mit dem Demo-Anbieter zeigen |

4. Erst nach erfolgreichem Rauchtest im selben Terminal das Gateway starten:

```bash
./scripts/demo.sh
```

Das Terminal bleibt nun belegt. Wer ein zweites Terminal braucht, muss dort die Variablen aus Schritt 2 erneut setzen, sie gelten nur für das Terminal, in dem sie gesetzt wurden.

5. In der Oberfläche «Anbieter» öffnen. Unter «Echte Anbieter» hat jeder Anbieter eine eigene Karte mit eigenem «Speichern». Die Karte des gewählten Anbieters zeigt «Deaktiviert» und «Schlüssel hinterlegt». Nach einem früheren Start zeigt sie den damals gespeicherten Stand, zum Beispiel schon «Aktiv». Das Gateway hat den Schlüssel aus der Umgebung übernommen, das Feld «Anbieterschlüssel für …» bleibt leer. In dieser Karte «OpenAI aktivieren» bzw. «Anthropic aktivieren» anhaken, «Modell-ID» leer lassen (dann gilt `GATEWAY_OPENAI_MODEL` bzw. `GATEWAY_ANTHROPIC_MODEL`) und «Speichern» in derselben Karte wählen, auch wenn die Karte schon «Aktiv» zeigt. Die Karte zeigt danach «Aktiv». Ohne eigene Variablen zeigt die Karte des anderen Anbieters «Nicht freigeschaltet» oder ihren gespeicherten Stand. Das ist kein Fehler.

Steht in «Modell-ID» schon eine ID von einem früheren Start, gilt diese und nicht die Variable, die der Rauchtest geprüft hat. Das Feld leeren und «Speichern» wählen, wenn die Variable gelten soll.

Zeigt die Karte des gewählten Anbieters «Nicht freigeschaltet», fehlte beim Start `GATEWAY_ALLOW_REAL_PROVIDERS=true`. Mit angehaktem «… aktivieren» meldet «Speichern» dann «Das Feld ist leer. Fügen Sie den Schlüssel ein.» Den Schlüssel trotzdem nicht in der Oberfläche eintragen. Stattdessen das Gateway mit Ctrl+C beenden, `export GATEWAY_ALLOW_REAL_PROVIDERS=true` eingeben und `./scripts/demo.sh` neu starten. Bleibt es bei «Nicht freigeschaltet», fehlt der Schlüssel in diesem Terminal: Gateway wieder mit Ctrl+C beenden und die Schritte 2 bis 4 wiederholen.

Die Karte zeigt «Nicht freigeschaltet» nur, solange zu diesem Anbieter nichts in `var/` gespeichert ist, zum Beispiel bei einem neuen `var/`. Sonst zeigt sie den gespeicherten Stand, auch wenn beim Start etwas fehlte. Fehlt unter «Ausprobieren» im Feld «Modell» «OpenAI» bzw. «Anthropic», obwohl die Karte «Aktiv» zeigt: Beim Start fehlte `GATEWAY_ALLOW_REAL_PROVIDERS=true` oder der Schlüssel (die Karte zeigt dann «Kein Schlüssel hinterlegt»), oder es gibt keine Modell-ID. «Speichern» meldet im ersten Fall «Nicht gesendet: Echte Anbieter sind nicht freigeschaltet.», ohne Schlüssel «Das Feld ist leer. Fügen Sie den Schlüssel ein.» Den Schlüssel auch dann nicht in der Oberfläche eintragen, sondern das Gateway mit Ctrl+C beenden und die Schritte 2 bis 4 wiederholen.

6. Unter «Ausprobieren» im Feld «Modell» «OpenAI» bzw. «Anthropic» wählen und nur synthetische Daten verwenden. Nach der Vorführung das Terminal schliessen.

Das Modell lässt sich ohne Neustart wechseln: In der Karte des Anbieters die ID in «Modell-ID» eintragen und «Speichern» wählen. Sie gilt ab der nächsten Anfrage. Ein Eintrag in «Modell-ID» geht der Variable vor. Wird das Feld leer gespeichert, gilt wieder die Variable.

Hinweis: Das Gateway nutzt bewusst keine Proxy-Einstellungen der Umgebung. Hinter einem Firmen-Proxy schlagen Rauchtest und Anbieteraufrufe deshalb fehl; die Demo dann mit dem Demo-Anbieter zeigen.

## 5. Variante mit Docker Compose (optional)

Voraussetzung: Docker Desktop läuft.

```bash
set -a; . var/demo.env; set +a   # nach dem ersten Lauf von scripts/demo.sh; sonst Werte selbst setzen
docker compose up --build
```

Das Compose-File veröffentlicht den Port nur auf `127.0.0.1:8080`, hält echte Anbieter standardmässig aus und bricht ohne `GATEWAY_ADMIN_PASSWORD` oder `GATEWAY_KEY_PEPPER` mit einer Meldung ab. Daten liegen im Volume `gateway-data`. Beide Container laufen ohne Core Dumps (`ulimits core: 0`), ohne Swap (`memswap_limit` gleich `mem_limit`) und mit Prozessgrenze; die Werte und ihre Begründung stehen als Kommentar in `compose.yaml`. Das Gateway schaltet Core Dumps zusätzlich beim Start selbst ab, auch mit `scripts/demo.sh` ohne Container (Abschnitt 6, Zeile «Core Dumps lassen sich nicht abschalten»).

Mit lokalem Klassifizierer (für die Demo nicht nötig): `GATEWAY_CLASSIFIER=ollama`, `GATEWAY_OLLAMA_MODEL` und `GATEWAY_OLLAMA_DIGEST` setzen, dann `docker compose --profile ollama up`. Der Container `ollama` hängt nur am internen Netz `classifier` (`10.213.89.0/28`, ohne Weg nach aussen) und lädt deshalb kein Modell herunter. Das Modell vorher einmal in das Volume `gateway-ai-ollama-models` laden (fester Name, unabhängig vom Projektordner; ein früheres Volume `<projektordner>_ollama-models` wird nicht mehr verwendet), mit einem kurzlebigen Container am normalen Netz:

```bash
docker run -d --rm --name gw-ollama-pull -e OLLAMA_NO_CLOUD=1 -e OLLAMA_MODELS=/models \
  -v gateway-ai-ollama-models:/models ollama/ollama:0.40.22
docker exec gw-ollama-pull ollama pull "$GATEWAY_OLLAMA_MODEL"
docker exec gw-ollama-pull ollama list   # Spalte ID = die ersten 12 Zeichen des Digests
docker stop gw-ollama-pull
```

`ollama list` zeigt vom Digest nur die ersten 12 Zeichen: mit dem Anfang von `GATEWAY_OLLAMA_DIGEST` vergleichen. Den vollen Digest prüft das Gateway selbst (siehe unten). Weil das Volume zuerst ausserhalb von Compose entsteht, kann Compose beim nächsten Start warnen, das Volume bestehe schon; das ist erwartet.

Nur dieser kurzlebige Ladecontainer schreibt in das Volume (er läuft wie das Image als root). Der Dienst `ollama` in Compose liest das Modell aus demselben Pfad (`OLLAMA_MODELS=/models`), bindet das Volume aber nur lesend ein (`:ro`). Er läuft als Benutzer `10001` mit schreibgeschütztem Dateisystem (beschreibbar nur `/tmp` im Arbeitsspeicher, dort auch `HOME`), ohne Capabilities, ohne Core Dumps und ohne Swap, mit dem D1-Profil aus ADR-003 (`OLLAMA_NUM_PARALLEL=1`, `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_MAX_QUEUE=4`). Die Speichergrenze von 12 GiB deckt das Demo-Modell auf CPU (rund 3.4 GiB) und den Prompt-Cache des Runners (bis 8 GiB); ein grösseres Modell braucht einen höheren Wert für `mem_limit` und `memswap_limit` (beide gleich). Docker Desktop muss der virtuellen Maschine genug Arbeitsspeicher geben, sonst beendet der Kernel den Runner und das Gateway antwortet mit 503 `PRIVACY_UNAVAILABLE`. Ein Volume aus einer früheren Fassung dieser Anleitung (geladen mit `-v gateway-ai-ollama-models:/root/.ollama`) hat einen anderen Aufbau: einmal `docker compose --profile ollama down` und `docker volume rm gateway-ai-ollama-models`, dann das Modell mit den Befehlen oben neu laden. Solange der beendete Container `ollama` existiert, verweigert Docker das Löschen des Volumes («volume is in use»). Mit einem leeren oder alten Volume startet der Dienst `ollama` nicht, sondern beendet sich sofort (Abschnitt 6, Zeile «mkdir /models/blobs»).

Das Gateway löst `ollama` statisch auf (`extra_hosts`) und verbindet nur zu Loopback oder zu Adressen in `GATEWAY_OLLAMA_ALLOWED_CIDRS` (Standard `10.213.89.0/28`). Läuft der Container nicht, fragt das Gateway keinen anderen Rechner: Anfragen enden mit 503 `PRIVACY_UNAVAILABLE`. Beim Start und in `/health/ready` prüft das Gateway Modell und Digest (ohne Text); `/health/ready` meldet 503, bis die Prüfung gelingt, und fragt den Klassifizierer höchstens alle 10 Sekunden. Die Kanarienprüfung von `/health/ready` (Abschnitt 6) läuft mit `ollama` nur durch die Regelprüfung, ohne Modellaufruf: Durch das Modell bräuchte ein Durchlauf bis zu acht Aufrufe (Prüfung und Egress-Recheck je Text, dazu der Recheck des Texts mit der E-Mail-Adresse vor der Ersetzung). Ob das Modell gültig klassifiziert, zeigt deshalb erst eine Anfrage; scheitert die Klassifikation, endet sie mit 503 `PRIVACY_UNAVAILABLE` (fail closed).

Mit `ollama` gilt je Anfrage ein Zeitbudget für alle Aufrufe des Klassifizierers (Eingabe, Egress-Recheck und Antwort): `GATEWAY_CLASSIFIER_DEADLINE_S`, Standard 10 Sekunden (Startwert aus ADR-003), erlaubt 1 bis 120. Es zählt nur die Zeit in den Aufrufen, Wartezeit eingeschlossen, nicht die Antwortzeit des Anbieters. Jeder Aufruf bekommt höchstens die verbleibende Zeit, auch wenn `GATEWAY_OLLAMA_TIMEOUT_S` grösser ist. Ist das Budget aufgebraucht, endet die Anfrage mit 503 `PRIVACY_UNAVAILABLE`. Nach einem unvollständigen Ergebnis oder wenn die Sperre schon feststeht, fragt das Gateway den Klassifizierer für die übrigen Nachrichten nicht mehr; die Anfrage bleibt gesperrt. Nach einem unvollständigen Ergebnis kann deshalb 503 `PRIVACY_UNAVAILABLE` statt 403 `POLICY_BLOCKED` kommen, wenn nur das Modell in einer späteren Nachricht einen Befund mit BLOCK gefunden hätte (`lokale-ki-architektur.md` Abschnitt 9). Höchstens `GATEWAY_OLLAMA_MAX_PARALLEL` Aufrufe laufen gleichzeitig (Standard 1, gleich `OLLAMA_NUM_PARALLEL` des Dienstes `ollama`, erlaubt 1 bis 8), ebenso viele warten; jede weitere Anfrage erhält sofort 503 `PRIVACY_UNAVAILABLE`, statt in eine Warteschlange ohne Grenze zu gehen. Auf CPU dauert schon ein kurzer Satz 8 bis 12 Sekunden je Aufruf (ADR-003), und eine Nachricht braucht drei Aufrufe: dort eine kurze Anfrage einmal messen und `GATEWAY_CLASSIFIER_DEADLINE_S` höher setzen. Beide Variablen wirken nur mit `ollama`; `compose.yaml` reicht sie an das Gateway weiter.

Im Container bindet das Gateway an `0.0.0.0`. Es startet nur, weil `compose.yaml` zusätzlich `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true` setzt, und meldet das beim Start als Warnung im Log. Der Port muss deshalb immer mit dem Präfix `127.0.0.1:` veröffentlicht sein: die Zeile `ports` nie zu `"8080:8080"` ändern, sonst gehen Passwort, Schlüssel und Texte unverschlüsselt ins Netz. Ohne Compose gilt dasselbe:

```bash
docker build -t gateway-ai-demo:d1 .
docker run --rm -p 127.0.0.1:8080:8080 --env-file var/demo.env \
  --ulimit core=0 --memory 1g --memory-swap 1g \
  -e GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true -e GATEWAY_COOKIE_SECURE=false gateway-ai-demo:d1
```

## 6. Fehlerbehebung

`curl -s http://127.0.0.1:8080/health/ready` meldet `{"status":"ok"}` nur, wenn Datenbank, Anbieterverzeichnis und Prüfung bereit sind. Dazu schickt das Gateway feste, erfundene Kanarientexte durch dieselbe Datenschutzprüfung wie eine Anfrage, mit der Standardrichtlinie: Eine E-Mail-Adresse muss durch `[EMAIL_1]` ersetzt werden, ein Text mit E-Mail-Adresse und AHV-Nummer muss erkannt und gesperrt werden, ein harmloser Satz muss unverändert durchgehen, und der Egress-Recheck muss den Text mit der E-Mail-Adresse sperren, wenn die Adresse nicht ersetzt ist. Sonst meldet `/health/ready` 503 `{"status":"unavailable"}`; so fällt zum Beispiel eine Prüfung auf, die jede Anfrage sperrt. Die Kanarie prüft damit Regelprüfung, Entscheid, Ersetzung und Egress-Recheck, beim Recheck auch, dass er nicht alles durchlässt. Vom Detektor prüft sie nur, dass er nicht ausfällt und im harmlosen Satz nichts meldet, nicht, was er selbst findet: Beide Werte erkennt schon die Regelprüfung, ein Detektor ohne Befunde fällt hier deshalb nicht auf. Das Ergebnis gilt 10 Sekunden. Die Kanarientexte erreichen keinen Anbieter, kein Protokoll, keine Nutzungszahlen und kein Log; das Log enthält nur `component_ready` oder `component_not_ready` mit der Komponente `privacy_check`.

| Meldung oder Symptom | Bedeutung | Abhilfe |
|---|---|---|
| Port 8080 belegt («address already in use») | Ein anderes Programm oder ein alter Lauf nutzt den Port | Altes Terminal beenden oder `GATEWAY_PORT=8090 ./scripts/demo.sh`, dann die Adresse mit neuem Port öffnen |
| «Fehlt: uv/npm/openssl» | Voraussetzung nicht installiert oder Pfad fehlt | Abschnitt 1, Terminal neu öffnen |
| `GATEWAY_ADMIN_PASSWORD fehlt` | Variable nicht gesetzt (z. B. bei Start ohne Skript) | Über `./scripts/demo.sh` starten, es liest `var/demo.env` |
| `GATEWAY_ADMIN_PASSWORD ist zu kurz` | Weniger als 12 Zeichen | Passwort in `var/demo.env` verlängern oder `var/` löschen (Abschnitt 8) |
| `GATEWAY_ADMIN_PASSWORD ist länger als 256 Zeichen.` | Mehr als 256 Zeichen. Die Anmeldung nimmt höchstens 256 Zeichen an, mit einem längeren Passwort wäre keine Anmeldung möglich. | Passwort in `var/demo.env` kürzen oder `var/` löschen (Abschnitt 8) |
| `GATEWAY_KEY_PEPPER fehlt oder ist zu kurz` | Pepper kürzer als 32 Zeichen oder leer | `var/demo.env` prüfen oder `var/` löschen |
| `GATEWAY_KEY_PEPPER darf nicht gleich dem Admin-Passwort sein` | Beide Werte identisch | Werte trennen |
| Start bricht mit `StoreError: STORE_SCHEMA_MISMATCH` ab | Die Demo-Datenbank in `var/` stammt von einem neueren Stand des Gateways (Schema-Version 2, eingeführt mit dem Protokoll der Anmeldungen). Die Erweiterung auf Version 2 geht nur in eine Richtung, ein älterer Stand startet mit dieser Datenbank bewusst nicht (fail closed). | Den neueren Stand verwenden. Für den älteren Stand das Gateway beenden und die Demo-Datenbank löschen (Abschnitt 8): `rm -rf var/`, das erzeugt auch Passwort und Pepper neu; mit Docker `docker compose down -v`. Protokoll, Richtlinien und Schlüssel der Demo gehen dabei verloren. |
| `Gateway AI startet nicht: GATEWAY_OPENAI_MODEL hat ein ungültiges Format.` (oder `GATEWAY_ANTHROPIC_MODEL`) | Modell-ID mit unzulässigen Zeichen, zum Beispiel der Platzhalter mit spitzen Klammern. Das ganze Gateway startet nicht. | `unset GATEWAY_OPENAI_MODEL` (bzw. `GATEWAY_ANTHROPIC_MODEL`) oder die Variable mit der exakt kopierten ID neu setzen und den Rauchtest wiederholen (Abschnitt 4, Schritte 2 und 3), dann `./scripts/demo.sh` starten |
| Bau der Oberfläche schlägt fehl (`npm ci` oder `npm run build`) | Node älter als 22.12 | `node --version` prüfen, Node 22 ab 22.12 installieren (Abschnitt 1), neues Terminal-Fenster öffnen |
| 503 `PRIVACY_UNAVAILABLE` | Die Datenschutzprüfung ist nicht verfügbar (z. B. Klassifizierer nicht erreichbar, antwortet nicht innert `GATEWAY_OLLAMA_TIMEOUT_S` oder von einer nicht erlaubten Adresse, Zeitbudget `GATEWAY_CLASSIFIER_DEADLINE_S` der Anfrage aufgebraucht oder Klassifizierer ausgelastet). Das Gateway gibt dann bewusst nichts weiter (fail closed). Auch nach dem Anbieteraufruf möglich (`details.stage` `output`, `provider_dispatched` `true`): Das Gateway ruft den Anbieter auch dann auf, wenn vom Zeitbudget für die Antwortprüfung zu wenig übrig ist; unter Last (mehrere Anfragen am Klassifizierer) wird die Antwort dann an der Antwortprüfung mit 503 zurückgehalten. Das hat keine Folgen für den Datenschutz, kostet aber Anbieteraufrufe; die Tokens werden gezählt. Den Grund trägt der Logeintrag `input_check_unavailable` oder `output_check_unavailable` als Feld: `reason` mit einem Code wie `BUDGET_EXHAUSTED`, `CLASSIFIER_BUSY`, `SKIPPED` oder `TIMEOUT` (nur mit `ollama`), `block_reason` mit `DETECTION_INCOMPLETE` oder `EGRESS_RECHECK`; nie Text. Die Konsole von `gateway-demo` zeigt davon nur Zeit, Stufe, Logger und Ereignisname, die Felder nicht (wie bei `provider_failed`, RB-02 Abschnitt 3.1). Im Terminal ist also nur zu sehen, dass die Prüfung nicht verfügbar war, nicht warum. | Mit `GATEWAY_CLASSIFIER=heuristic` (Standard) starten; bei `ollama` prüfen, ob der Dienst läuft (`docker compose --profile ollama ps`) und `curl -s http://127.0.0.1:8080/health/ready` `{"status":"ok"}` meldet; auf CPU `GATEWAY_CLASSIFIER_DEADLINE_S` erhöhen (Abschnitt 5); dann erneut senden |
| `GATEWAY_OLLAMA_ALLOWED_CIDRS muss interne Netze in CIDR-Form enthalten …` | Öffentliches, link-lokales oder zu weites Netz, oder Netz mit gesetzten Host-Bits (z. B. `10.0.0.5/24`) | Variable entfernen (Standard gilt) oder interne Netze wie `10.213.89.0/28` durch Kommas getrennt angeben |
| `REAL_PROVIDERS_DISABLED`: «Speichern» in der Karte meldet «Nicht gesendet: Echte Anbieter sind nicht freigeschaltet.», oder die Karte des Anbieters zeigt «Nicht freigeschaltet» | `GATEWAY_ALLOW_REAL_PROVIDERS` war beim Start nicht `true`. Der Rauchtest prüft das nicht. | Gateway mit Ctrl+C beenden, `export GATEWAY_ALLOW_REAL_PROVIDERS=true`, `./scripts/demo.sh` neu starten. Bleibt «Nicht freigeschaltet»: Abschnitt 4, Schritte 2 bis 4 |
| «OpenAI» oder «Anthropic» fehlt im Feld «Modell», Karte zeigt «Aktiv» | Die Karte zeigt den gespeicherten Stand aus `var/`. Beim Start fehlte `GATEWAY_ALLOW_REAL_PROVIDERS=true` oder der Schlüssel, oder es gibt keine Modell-ID. | Gateway mit Ctrl+C beenden, Abschnitt 4, Schritte 2 bis 4 |
| Provider 401 | Schlüssel falsch, abgelaufen oder für anderes Konto | Schlüssel in der Konsole des Herstellers prüfen, neu setzen, neu starten. Erscheint im Gateway als `PROVIDER_ERROR`, in der Oberfläche als «Das Modell hat keine verwertbare Antwort geliefert.» Eine am Limit leere Antwort zeigt bei beiden Anbietern dieselbe Meldung, siehe Zeile «Antwort gekürzt …». |
| Provider 429 | Kontingent oder Rate-Limit beim Hersteller erreicht | Warten, Kontingent prüfen. Keine automatische Wiederholung. Erscheint als `PROVIDER_ERROR` mit Grund `PROVIDER_RATE_LIMITED`, in der Oberfläche als «Der Anbieter nimmt zurzeit keine weiteren Anfragen an.» |
| 429 `RATE_LIMITED`, «Zu viele Anfragen in kurzer Zeit.» | Limit des Gateways, zum Beispiel mehr als zehn Vorschauen pro Minute. «Senden» zählt nicht. | Die Zeit aus dem Header `Retry-After` bzw. aus der Meldung abwarten |
| Antwort gekürzt («Gekürzt: Die Antwort hat das Längenlimit erreicht.») oder statt der Antwort «Das Modell hat keine verwertbare Antwort geliefert.», auch wenn der Rauchtest erfolgreich war. | Modell mit Denkphase: Die Denk-Tokens zählen zum Limit von 2048 Tokens pro Antwort | In der Karte des Anbieters ein Modell ohne Denkphase in «Modell-ID» eintragen, «Speichern», erneut senden (kein Neustart nötig) |
| Der Browser bietet für die Konsole keine Übersetzung an | Gewollt: Die Konsole sperrt die Seitenübersetzung des Browsers, weil ein Übersetzungsdienst den eingegebenen Originaltext an den Browserhersteller senden könnte (Threat Model LP-11) | Kein Fehler. Die Oberfläche gibt es im Demo nur auf Deutsch |
| 403 `POLICY_BLOCKED` | Richtlinie hat die Anfrage gesperrt (gewollt, z. B. bei AHV-Nummer) | Kein Fehler, Teil der Vorführung |
| Anmeldung schlägt fehl | Falsches Passwort | Zeile `GATEWAY_ADMIN_PASSWORD` in `var/demo.env` prüfen |
| `Gateway AI startet nicht: GATEWAY_BIND_HOST muss 127.0.0.1, ::1 oder localhost sein.` | `GATEWAY_BIND_HOST` nennt eine Adresse ausserhalb des Rechners, zum Beispiel `0.0.0.0`. Das Demo läuft nur lokal und ohne TLS. | `unset GATEWAY_BIND_HOST`, dann `./scripts/demo.sh`. Im Container nur mit Port-Präfix `127.0.0.1:` und `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true` (Abschnitt 5) |
| Statt der Oberfläche erscheint nur ein Fehlertext mit `INVALID_REQUEST` (400), auch bei `/health/live` | Aufruf über einen anderen Namen als `127.0.0.1`, `localhost` oder `[::1]`, zum Beispiel über den Rechnernamen oder eine Netzwerkadresse. Das Gateway antwortet nur unter diesen Namen. | `http://127.0.0.1:8080` öffnen. Einen weiteren lokalen Namen nur über `GATEWAY_ALLOWED_HOSTS` freigeben (durch Kommas getrennt, ohne Port) |
| `GATEWAY_ALLOWED_HOSTS enthält einen ungültigen Eintrag.` | Eintrag mit Port, Schema, Pfad oder Platzhalter (`*`) | Nur Hostnamen oder IP-Adressen eintragen, zum Beispiel `gateway.localhost` |
| `Gateway AI startet nicht: Core Dumps lassen sich nicht abschalten (…, Startprüfung START_SWAP_COREDUMP).`, im Log `core_dumps_not_disabled` | Das Gateway setzt beim Start die Grenze für Core Dumps auf 0 und macht sich unter Linux zusätzlich nicht dumpbar (INV-20). Das braucht keine Rechte und gelingt auf macOS, Linux und im Container. Scheitert es, startet das Gateway bewusst nicht, weil ein Absturz sonst Rohtext und Schlüssel auf die Platte schreiben könnte (fail closed). Ursache ist eine ungewöhnliche Umgebung, zum Beispiel ein Seccomp-Profil, das `prctl` verbietet. | Über `./scripts/demo.sh` oder Compose aus diesem Repository starten, ohne eigenes Seccomp-Profil. Auf Windows ohne WSL gibt es diese Grenze nicht: dort erscheint nur die Warnung `core_dumps_not_limited`, und Speicherabbilder hängen von der Windows-Fehlerberichterstattung ab |
| `Error: mkdir /models/blobs: read-only file system` in `docker compose logs ollama`, oder der Container `ollama` beendet sich gleich nach dem Start (Exit-Code 1); das Gateway antwortet mit 503 `PRIVACY_UNAVAILABLE` | Im Volume `gateway-ai-ollama-models` liegt noch kein Modell, oder das Volume stammt aus einer früheren Fassung dieser Anleitung (geladen mit `-v gateway-ai-ollama-models:/root/.ollama`). Der Dienst bindet das Volume nur lesend ein, kann den Modellordner deshalb nicht anlegen und startet bewusst nicht (fail closed). | Bei einem alten Volume zuerst `docker compose --profile ollama down` (sonst hält der beendete Container das Volume fest) und `docker volume rm gateway-ai-ollama-models`. Dann das Modell mit den Befehlen aus Abschnitt 5 laden und `docker compose --profile ollama up` erneut starten |

## 7. Browsertest (optional)

Der Browsertest spielt das Drehbuch automatisch durch. Er startet ein eigenes Gateway auf `127.0.0.1:8093` mit einer eigenen Datenbank in einem temporären Verzeichnis und erzeugt Passwort und Pepper für jeden Lauf neu. `var/demo.env` und die Demo-Datenbank bleiben unberührt.

```bash
cd apps/web
npx playwright install chromium   # einmalig, lädt den Testbrowser (Internet nötig)
npm run build
npm run e2e
```

Läuft noch ein Gateway, das diese Konsole ausliefert, starten Sie es nach `npm run build` neu: Es liefert nur die Dateien aus, die beim Start in ihrem Ordner lagen.

Erwartet ist «24 passed». Meldet der Lauf «10 skipped», fehlt im Stand der Regel-Scanner (D1-03): Der Test erkennt das selbst und überspringt die Schritte mit einer Prüfentscheidung. Dann sperrt auch das Demo-Gateway jede Vorschau und jede Anfrage (Drehbuch, Offene Punkte 4). Ist Port 8093 belegt, mit `GW_E2E_PORT=8094 npm run e2e` starten.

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
