# Demo D1: Drehbuch für die 10-Minuten-Vorführung

Status: für die Vorführung am 15.12.2026 · Stand: 15.12.2026 · Bezug: Charter §13 (Demo-Schnitt D1); Master v0.2 §03, §06, §07; `docs/backlog/release-d1-demo.md` Abschnitt 7; Szenarien in `tests/fixtures/demo/scenarios.json`; Startanleitung `docs/runbooks/demo-d1-start.md`; automatischer Durchlauf `tests/e2e/demo-flow.spec.ts`

## 1. Zweck und Rahmen

1. Dieses Drehbuch führt durch eine Vorführung von zehn Minuten am Abend.
2. Es verwendet nur synthetische Daten aus `tests/fixtures/demo/scenarios.json`. Die Szenario-IDs stehen in Klammern. Den Text kopieren Sie aus der Datei, nicht aus dem Gedächtnis.
3. Der Browsertest `tests/e2e/demo-flow.spec.ts` spielt die Schritte 1 bis 9 in derselben Reihenfolge durch und prüft die Erwartungen in diesem Dokument: Vorschauen, Entscheidungen, Antworten, Meldungen, Beschriftungen und Protokolleinträge. Nicht geprüft werden die Ansagen und Schritt 10. Fehlt im geprüften Stand der Regel-Scanner (D1-03), überspringt der Test alle Teile mit einer Prüfentscheidung (`test.fixme`, Offene Punkte 4). Er läuft mit `npm run e2e` in `apps/web` (V10, Startanleitung Abschnitt 7).
4. Der Schlüsseltext aus Szenario `schluessel-sperre` besteht aus Teilen (`input_parts`). Setzen Sie ihn zur Laufzeit zusammen (Befehl in Schritt 5). Legen Sie ihn nie am Stück in eine Datei.
5. Begriffe der Oberfläche stehen in «». Die Entscheidung zeigt die Oberfläche als Wort: «Unverändert» (ALLOW), «Ersetzt» (PSEUDONYMIZE), «Geschwärzt» (REDACT), «Gesperrt» (BLOCK).

## 2. Vorbereitung (vor dem Termin, rund 15 Minuten)

| Nr. | Schritt | Erwartung |
|---|---|---|
| V1 | Im Repository-Wurzelverzeichnis `./scripts/demo.sh` ausführen (Startanleitung Abschnitt 2). Docker Compose ist optional (Startanleitung Abschnitt 5). | Das Skript meldet «Gateway AI Demo läuft gleich auf http://127.0.0.1:8080». Gateway und Oberfläche laufen unter derselben Adresse. Das Terminal bleibt belegt. |
| V2 | In einem zweiten Terminal: `curl -s http://127.0.0.1:8080/health/ready` | Antwort `{"status":"ok"}`. |
| V3 | Im Browser `http://127.0.0.1:8080` öffnen. Noch nicht anmelden. Das Passwort steht in `var/demo.env` (Zeile `GATEWAY_ADMIN_PASSWORD`), nicht in diesem Dokument. | Seite «Anmelden bei Gateway AI» mit dem Hinweis «Lokaler Demo-Zugang. Kein Single Sign-on.» und der Demo-Infoleiste oben im Fenster. |
| V4 | Probelauf: anmelden, unter «Anbieter» prüfen. | «Demo-Anbieter» mit Status «Aktiv» und dem Hinweis «Simulation im Gateway. Es wird nichts versendet.» |
| V5 | Unter «Richtlinie» prüfen. | «Aktive Version: 1» (oder die Version nach dem Probelauf). «E-Mail-Adresse» steht auf «Ersetzen». |
| V6 | Unter «Protokoll» prüfen. | Leer («Noch keine Einträge») oder nur Einträge vom Probelauf. Keine Texte, nur Metadaten. |
| V7 | Abmelden. Terminal mit grosser Schrift öffnen und `export GW_URL=http://127.0.0.1:8080` setzen. | `curl -s "$GW_URL/health/live"` antwortet `{"status":"ok"}`. |
| V8 | Die Szenario-Texte in einer Notizdatei bereitlegen: `harmloser-text`, `person-und-email`, `iban-mit-person`, `gleiche-person-zweimal`, `platzhalter-kollision`, `ahv-nummer-sperre`, `person-und-ahv-gemischt`, dazu den Auslöser `Demo: Antwortprüfung`. | Kopieren statt Tippen. |
| V9 | Optional, nur mit dem Schlüssel des Owners: echter Anbieter nach Startanleitung Abschnitt 4. Variablen `GATEWAY_ALLOW_REAL_PROVIDERS=true`, `GATEWAY_OPENAI_API_KEY` (verdeckt mit `read -s`) und `GATEWAY_OPENAI_MODEL` setzen, Rauchtest `uv run --locked python scripts/provider_smoke.py --provider openai --confirm-real-call`, danach `./scripts/demo.sh` im selben Terminal. In der Oberfläche unter «Anbieter» «OpenAI aktivieren» anhaken, «Modell-ID» leer lassen, «Speichern». Für Anthropic gilt dasselbe mit `GATEWAY_ANTHROPIC_API_KEY`, `GATEWAY_ANTHROPIC_MODEL` und `--provider anthropic`. | Der Rauchtest meldet «Ergebnis: erfolgreich» (Startanleitung Abschnitt 4, Schritt 3). Unter «Ausprobieren» steht im Feld «Modell» zusätzlich «OpenAI». Bei einem Fehler entfällt Schritt 10. Der Schlüssel steht nie in einer Datei, im Protokoll oder auf dem Bildschirm. |
| V10 | Optional, rund 1 Minute: Browsertest auf dem Vorführrechner nach Startanleitung Abschnitt 7 (`npm run e2e` in `apps/web`). Er startet ein eigenes Gateway auf Port 8093 mit eigener Datenbank und stört das Demo-Gateway nicht. | «21 passed». Meldet der Lauf «9 skipped», fehlt im Stand der Regel-Scanner (D1-03): Dann sperrt jede Vorschau und jede Anfrage, die Schritte 1 bis 8 lassen sich nicht vorführen. Bei Rot: Ausgabe lesen, nicht improvisieren, Abschnitt 6. |

## 3. Ablauf (9 Schritte, 10 Minuten, dazu der optionale Schritt 10)

**Vor Schritt 1 ansagen:**

- [ ] Die Grenzen aus Abschnitt 5, Punkte 1 bis 8.
- [ ] **Mündlich, denn die Oberfläche zeigt es in D1 nicht: «Namen: einfache Heuristik. Lokales Modell nicht aktiv. Angaben zu Gesundheit und anderen besonders schützenswerten Themen werden nicht erkannt.»**

### Schritt 1: Anmelden und harmloser Text (rund 1 Minute)

Szenario: `harmloser-text`

**Was sagen:** «Das Gateway steht zwischen Ihnen und dem KI-Anbieter. Es prüft jeden Text, bevor er das Haus verlässt. Zuerst ein harmloser Text.»

**Was zeigen:**
1. Mit dem Passwort aus `var/demo.env` anmelden. Die Oberfläche öffnet «Ausprobieren».
2. Im Feld «Modell» steht «Demo-Anbieter». Darunter: «Anbieter: Demo-Anbieter. Die Antwort wird im Gateway simuliert, ohne Verbindung zu einem Anbieter.»
3. Text aus `harmloser-text` in «Ihre Nachricht» einfügen und «Vorschau anzeigen» wählen.

**Erwartung:**
1. Statuszeile: «Vorschau erstellt. Es wurde nichts gesendet.»
2. Unter «Das geht an den Anbieter»: Entscheidung «Unverändert», «Keine Angaben erkannt». Der Text ist identisch mit der Eingabe.
3. Hinweis: «Die lokale Prüfung hat keine Angaben erkannt, die ersetzt oder geschwärzt würden. Der Text ginge unverändert an den Anbieter.»

### Schritt 2: E-Mail, Name und IBAN: Vorschau lesen, dann senden (rund 1,5 Minuten)

Szenarien: `person-und-email` und `iban-mit-person`, als eine Nachricht hintereinander (mit einem Leerzeichen dazwischen)

**Was sagen:** «Die Vorschau zeigt, was der Anbieter bekommt. Namen und E-Mail-Adresse werden ersetzt, die IBAN wird geschwärzt. Jetzt senden.»

**Was zeigen:**
1. Beide Texte in «Ihre Nachricht» einfügen und «Vorschau anzeigen» wählen.
2. «Senden» wählen. Die Antwort erscheint unter «Verlauf».
3. Die Seite neu laden (Cmd+R) und sagen: «Der Verlauf liegt nur im Arbeitsspeicher dieses Browser-Tabs. Nach dem Neuladen ist er weg.»

**Erwartung:**
1. Zeile «Entscheidung» mit «Geschwärzt». Zeile «Erkannt nach Kategorie»: «Finanzangaben 1», «Kontaktangaben 1», «Personennamen 2».
2. Vorschau «Das geht an den Anbieter»: `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]). Bitte überweisen Sie das Honorar an Herr [PERSON_2], IBAN [REDACTED].`
3. Unter dem Text: «Ersetzt durch einen nummerierten Platzhalter: 3» und «Geschwärzt mit [REDACTED]: 1».
4. Nach «Senden»: Statuszeile «Antwort erhalten.» Die Antwort trägt die Beschriftung «Modell demo» mit Uhrzeit und lautet: `Demo-Anbieter (Simulation im Gateway, keine echte KI): Ich habe Ihre Nachricht erhalten. Darin standen nur diese Platzhalter: [PERSON_1], [EMAIL_1], [PERSON_2], [REDACTED]. Die Originalwerte habe ich nie gesehen.`
5. Unter «Prüfung dieser Anfrage» steht bei «Ihre Anfrage» «Geschwärzt» und bei «Antwort des Modells» «Unverändert». Hinweis: «Die Antwort enthält Platzhalter. Die Originalwerte werden nicht wieder eingesetzt.» Unter «Platzhalter erklären» steht «Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.»
6. Nach dem Neuladen: weiterhin angemeldet, Seite «Ausprobieren», unter «Verlauf» «Noch keine Nachricht». Der Browsertest prüft an dieser Stelle, dass kein eingegebener Wert im Browser-Speicher liegt.

**Warum neu laden:** Bei jedem «Senden» geht der ganze Verlauf mit und wird mitgeprüft. Ohne Neuladen nennt die Sperrmeldung in Schritt 4 auch die Kategorien aus Schritt 2.

### Schritt 3 (streichbar): Platzhalter einordnen (rund 0,5 Minuten)

Szenarien: `gleiche-person-zweimal`, `platzhalter-kollision`

**Was sagen:** «Dieselbe Person bekommt in einer Anfrage denselben Platzhalter. Steht ein Platzhalter schon im Text, vergibt das Gateway diese Nummer nicht noch einmal.»

**Was zeigen:** Beide Texte nacheinander einfügen und jeweils «Vorschau anzeigen» wählen.

**Erwartung:**
1. Entscheidung «Ersetzt», «Personennamen 2»: `Herr [PERSON_1] ruft morgen an. Danach schreibt Herr [PERSON_1] eine Notiz.`
2. Entscheidung «Ersetzt», «Personennamen 1»: `Frau [PERSON_1] hat geschrieben. Bitte antworte an Herr [PERSON_2].`

### Schritt 4: Sperre bei AHV-Nummer (rund 1 Minute)

Szenarien: `ahv-nummer-sperre`, danach `person-und-ahv-gemischt`

**Was sagen:** «Eine AHV-Nummer geht nie an einen Anbieter. Das ist eine Mindestregel der Plattform. Die Richtlinie kann sie nicht abschwächen.»

**Was zeigen:**
1. Text aus `ahv-nummer-sperre` einfügen und direkt «Senden» wählen.
2. «Vorschau anzeigen» wählen: Auch die Vorschau sagt, dass der Text gesperrt würde.
3. Text aus `person-und-ahv-gemischt` einfügen und «Senden» wählen. Ein einziger Treffer sperrt die ganze Anfrage.

**Erwartung:**
1. Unter dem Eingabebereich erscheint die Fehlerleiste «Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.» mit «Die lokale Prüfung hat erkannt: Behördliche Identifikatoren: 1. Es wurde nichts an das Modell übermittelt.» Screenreader sagen «Anfrage gesperrt. Es wurde nichts an das Modell übermittelt.» an.
2. Die Meldung nennt die Nummer nicht. Es gibt keine Schaltfläche zum Umgehen. Der Verlauf bleibt leer («Noch keine Nachricht»), der Text bleibt im Eingabefeld.
3. Vorschau: Entscheidung «Gesperrt» und «Dieser Text würde nicht gesendet, weil die Richtlinie diese Art von Inhalt sperrt. Erkannt: Behördliche Identifikatoren: 1.» Kein Text unter «Das geht an den Anbieter». «Senden» ist inaktiv.
4. Gemischter Text: wieder «Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.» mit «Behördliche Identifikatoren: 1», keine Antwort.

### Schritt 5: API-Schlüssel erstellen, mit curl nutzen, widerrufen (rund 2 Minuten)

Szenarien: `person-und-email`, `schluessel-sperre`

**Was sagen:** «Anwendungen sprechen nicht mit der Oberfläche, sondern mit der API. Dafür erstellen wir einen Gateway-Schlüssel. Er wird genau einmal angezeigt.»

**Was zeigen:**
1. «API-Schlüssel» öffnen, oben rechts «Schlüssel erstellen» wählen. Im Dialog «Schlüssel erstellt» den Schlüssel mit «Schlüssel kopieren» kopieren. Im Terminal `read -s GW_KEY && export GW_KEY` eingeben und den Schlüssel einfügen (die Eingabe bleibt unsichtbar).
2. Im Dialog «Ich habe den Schlüssel an einem sicheren Ort abgelegt.» anhaken und «Schliessen» wählen.
3. Modelle abfragen: `curl -s "$GW_URL/v1/models" -H "Authorization: Bearer $GW_KEY"`
4. Anfrage mit dem Text aus `person-und-email`:
   `curl -s -i "$GW_URL/v1/chat/completions" -H "Authorization: Bearer $GW_KEY" -H "Content-Type: application/json" -d '{"model":"demo","messages":[{"role":"user","content":"Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com)."}]}'`
5. Anfrage mit dem zusammengesetzten Text aus `schluessel-sperre`:
   `python3 -c 'import json; s = {x["id"]: x for x in json.load(open("tests/fixtures/demo/scenarios.json"))}; print(json.dumps({"model": "demo", "messages": [{"role": "user", "content": "".join(s["schluessel-sperre"]["input_parts"])}]}))' | curl -s "$GW_URL/v1/chat/completions" -H "Authorization: Bearer $GW_KEY" -H "Content-Type: application/json" -d @-`
6. In der Liste beim Schlüssel «Widerrufen» wählen, im Dialog «Endgültig widerrufen». Danach die Anfrage aus Punkt 4 wiederholen.

**Erwartung:**
1. Der Dialog zeigt «Nur jetzt sichtbar.» und die Kurzkennung (Form `gwk_` und acht Zeichen). Ohne Häkchen schliesst «Schliessen» nicht («Bestätigen Sie zuerst, ...»). Danach zeigt die Liste nur noch die Kurzkennung mit Status «Aktiv», nie den ganzen Schlüssel.
2. Die Modellliste enthält `"id":"demo"`.
3. Erste Anfrage: HTTP 200, Header `x-privacy-decision: pseudonymize`, Antworttext `Demo-Anbieter (Simulation im Gateway, keine echte KI): Ich habe Ihre Nachricht erhalten. Darin standen nur diese Platzhalter: [PERSON_1], [EMAIL_1]. Die Originalwerte habe ich nie gesehen.` Name und E-Mail-Adresse stehen nirgends in der Antwort.
4. Zweite Anfrage: HTTP 403, Fehlercode `POLICY_BLOCKED`, Fehlerhülle mit `request_id`, ohne den Schlüsseltext.
5. Nach dem Widerruf: Meldung «Schlüssel widerrufen. Anfragen mit diesem Schlüssel werden ab sofort abgelehnt.», Status «Widerrufen». Die wiederholte Anfrage ergibt HTTP 401 mit Fehlercode `UNAUTHENTICATED`.

### Schritt 6: Antwortprüfung (rund 1 Minute)

Auslöser des Demo-Anbieters: `Demo: Antwortprüfung` (dokumentiert in `apps/gateway/src/gateway/adapters/providers/demo.py`)

**Was sagen:** «Auch die Antwort des Anbieters wird geprüft. Für die Vorführung schickt der Demo-Anbieter auf ein Stichwort eine erfundene IBAN und einen Platzhalter zurück, den das Gateway nie vergeben hat.»

**Was zeigen:** «Ausprobieren» öffnen, `Demo: Antwortprüfung` als Nachricht eingeben und «Senden» wählen.

**Erwartung:** Statuszeile «Antwort erhalten.» Antwort: `Demo-Anbieter (Simulation im Gateway, keine echte KI): Ich habe Ihre Nachricht erhalten. Sie enthielt keine Platzhalter. Zur Vorführung der Antwortprüfung enthält diese Antwort die erfundene IBAN [REDACTED] und den erfundenen Platzhalter [UNBEKANNT].` Die IBAN des Anbieters und der Platzhalter `[PERSON_99]` erscheinen nicht. Unter «Prüfung dieser Anfrage» steht bei «Ihre Anfrage» «Unverändert» und bei «Antwort des Modells» «Geschwärzt» mit «Finanzangaben 1».

### Schritt 7: Richtlinie ändern und Wirkung zeigen (rund 1,5 Minuten)

Szenario: `person-und-email`

**Was sagen:** «Die Richtlinie bestimmt, was mit einer Art von Angabe geschieht. Wir schwärzen ab jetzt E-Mail-Adressen, statt sie zu ersetzen. Jede Änderung ist eine neue Version.»

**Was zeigen:**
1. «Richtlinie» öffnen. Bei «Aktion für E-Mail-Adresse» von «Ersetzen» auf «Schwärzen» stellen. In der Spalte «Änderung» steht «Verschärft».
2. Oben rechts «Als neue Version speichern» wählen, dann in der Meldung «Version aktivieren» und im Dialog «Version 2 aktivieren?» nochmals «Version aktivieren».
3. «Ausprobieren» öffnen, Text aus `person-und-email` einfügen, «Vorschau anzeigen».
4. Zum Schluss «Richtlinie» öffnen und unter «Versionen» bei «Version 1» «Erneut aktivieren» wählen, im Dialog «Version aktivieren».

**Erwartung:**
1. Nach dem Speichern: «Version 2 ist gespeichert. Aktiv wird sie erst, wenn Sie sie aktivieren.»
2. Nach dem Aktivieren: «Version 2 ist aktiv. Sie gilt ab der nächsten Anfrage.» und «Aktive Version: 2».
3. Vorschau: Entscheidung «Geschwärzt», «Kontaktangaben 1», «Personennamen 1»: `Bitte schreibe an Frau [PERSON_1] ([REDACTED]).`
4. Nach der Rücknahme: «Version 1 ist aktiv. Sie gilt ab der nächsten Anfrage.», «Aktive Version: 1», «E-Mail-Adresse» wieder auf «Ersetzen».

### Schritt 8: Protokoll und Übersicht ohne Inhalte (rund 1 Minute)

**Was sagen:** «Das Protokoll zeigt, dass etwas geschah, nicht was drinstand. Es enthält keine Texte.»

**Was zeigen:** «Protokoll» öffnen und die Einträge der letzten Schritte durchgehen. Dann «Übersicht» öffnen.

**Erwartung:**
1. Hinweis: «Das Protokoll enthält nur Metadaten. Texte aus Anfragen und Antworten und erkannte Angaben werden nicht gespeichert. Sie erscheinen deshalb hier nicht.»
2. Spalten «Zeit», «Entscheidung», «Modellroute», «Richtlinienversion», «Referenz (Request-ID)» und «Status». Je gesendeter Anfrage zwei Einträge mit derselben Referenz: zuerst «Gestartet», dann «Abgeschlossen» oder «Gesperrt». Bei einer Sperre steht die Entscheidung «Gesperrt» im Eintrag «Gestartet», der Eintrag «Gesperrt» zeigt «–». Es kommen «Gesperrt», «Geschwärzt» und «Ersetzt» vor. Modellroute `demo`, Richtlinienversion «Version 1». Vorschauen erzeugen keinen Eintrag.
3. Keine Namen, keine E-Mail-Adressen, keine Nummern, keine Antworttexte.
4. Übersicht: «Die Übersicht zeigt nur zusammengefasste Werte. Sie enthält keine Texte aus Anfragen oder Antworten und keine Angaben zu einzelnen Personen.»

### Schritt 9: Abmelden (rund 0,5 Minuten)

**Was zeigen:** Unten in der Seitenleiste «Abmelden» wählen.

**Erwartung:** Seite «Anmelden bei Gateway AI» mit «Sie sind abgemeldet. Der Verlauf ist gelöscht.» Auch mit «Zurück» im Browser erscheint kein früherer Text. Der Browsertest prüft hier zusätzlich localStorage, sessionStorage, IndexedDB, Cache Storage und Cookies: kein eingegebener Wert, kein Passwort, kein Gateway-Schlüssel.

### Schritt 10 (optional): Echter Anbieter mit dem Schlüssel des Owners (rund 1 Minute)

Nur zeigen, wenn V9 gelungen ist und die Zeit reicht. Dieser Schritt wird bei Verzug als Erstes gestrichen. Der Browsertest deckt ihn nicht ab.

1. Anmelden, unter «Ausprobieren» im Feld «Modell» «OpenAI» wählen. Hinweis darunter: «Anbieter: OpenAI. Der geprüfte Text wird an diesen Anbieter übermittelt. Nur mit synthetischen Daten verwenden.»
2. Text aus `person-und-email` einfügen, «Vorschau anzeigen», dann «Senden». Die Vorschau ist dieselbe wie mit dem Demo-Anbieter.
3. Sagen: Zum Anbieter geht nur der bereinigte Text. Die Antwort formuliert der Anbieter selbst, sie lässt sich nicht vorhersagen. Danach wieder «Demo-Anbieter» wählen.

## 4. Zeitplan

| Schritt | Minuten | Summe |
|---|---|---|
| Grenzen ansagen | 0,5 | 0,5 |
| 1 | 1 | 1,5 |
| 2 | 1,5 | 3 |
| 3 | 0,5 | 3,5 |
| 4 | 1 | 4,5 |
| 5 | 2 | 6,5 |
| 6 | 1 | 7,5 |
| 7 | 1,5 | 9 |
| 8 | 0,5 | 9,5 |
| 9 | 0,5 | 10 |

Fehlt die Zeit, entfällt zuerst Schritt 10, dann Schritt 3. Auf beiden baut kein anderer Schritt auf.

## 5. Grenzen, die wir ansagen

Sagen Sie diese Punkte vor Schritt 1 und noch einmal am Schluss (`docs/backlog/release-d1-demo.md` Abschnitt 7). Die zitierten Sätze der Punkte 1, 2 und 4 bis 6 stehen so in der Oberfläche, den Satz aus Punkt 3 zeigt sie in D1 noch nicht.

1. Infoleiste oben in jeder Ansicht: «Demo» und «Dies ist eine Demo, kein Produktivsystem. Verwenden Sie nur erfundene Testdaten. Die Erkennung ist nicht lückenlos.»
2. Ausprobieren, Vorschau: «Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.» (unter «Platzhalter erklären»).
3. Ausprobieren, Erkennung: «Namen: einfache Heuristik. Lokales Modell nicht aktiv. Angaben zu Gesundheit und anderen besonders schützenswerten Themen werden nicht erkannt.» Die Heuristik findet einen Namen nur nach einer Anrede oder einem Titel («Frau», «Herr», «Dr.») oder nach einem Vornamen aus einer kurzen Liste. Diesen Satz zeigt die Oberfläche in D1 noch nicht (Offene Punkte), deshalb mündlich ansagen.
4. Anbieter: Demo-Anbieter «Simulation im Gateway. Es wird nichts versendet.» Echte Anbieter: «Nur mit synthetischen Daten verwenden.»
5. Richtlinie: «Änderungen gelten ab der nächsten Anfrage. Eine zweite Freigabe gibt es im Demo nicht.»
6. Anmeldung: «Lokaler Demo-Zugang. Kein Single Sign-on.» Es gibt einen Administrator. Rollen, Anmeldung über ein Firmenkonto und mehrere Mandanten kommen später.
7. Postadressen werden nicht erkannt, eine Sprachprüfung gibt es nicht. Das ist nur mit synthetischen Daten vertretbar.
8. Der Weg läuft über die API der Anbieter. Die eigenen Apps der Anbieter laufen nicht über das Gateway.

## 6. Wenn etwas schiefgeht

| Problem | Ursache (wahrscheinlich) | Massnahme |
|---|---|---|
| `./scripts/demo.sh` bricht ab | Port 8080 belegt, Voraussetzung fehlt | Meldung lesen. `GATEWAY_PORT=8090 ./scripts/demo.sh` und `GW_URL` anpassen, oder Startanleitung Abschnitt 6. Vorbereitung 15 Minuten vor dem Termin abschliessen. |
| Anmeldung schlägt fehl | Falsches Passwort | Zeile `GATEWAY_ADMIN_PASSWORD` in `var/demo.env` prüfen. Nicht raten: nach zehn Versuchen pro Minute sperrt das Gateway kurz. |
| Vorschau zeigt «Zu viele Anfragen in kurzer Zeit.» | Mehr als zehn Vorschauen pro Minute | Die Zeit aus der Meldung abwarten. Weniger Vorschauen, öfter direkt «Senden». |
| Vorschau oder Antwort zeigt «Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar.», Statuszeile «Die Anfrage wurde nicht abgeschlossen. Die Meldung nennt den nächsten Schritt.» | Prüfung nicht verfügbar (503 `PRIVACY_UNAVAILABLE`, fail closed), zum Beispiel weil der Regel-Scanner (D1-03) im Stand fehlt | `curl -s "$GW_URL/health/ready"` prüfen, Gateway neu starten. Das Gateway gibt dann bewusst nichts weiter. |
| Anfrage zeigt «Nicht gesendet: Der Text enthält Zeichen, die sich nicht prüfen lassen.», die Vorschau sperrt ohne Kategorie | Im Text stecken unsichtbare Zeichen, die Text verbergen können (Tag-Zeichen ausserhalb von Flaggen, mehrere Variantenselektoren hintereinander oder verstreut ohne Emoji davor), meist aus einem kopierten Text (403 `POLICY_BLOCKED` mit `NOT_ANALYZABLE`, kein Ausfall) | Text neu eintippen statt einfügen. Ein Neustart des Gateways ändert nichts. |
| Antwort kommt nicht | Echter Anbieter gewählt, aber nicht erreichbar | Im Feld «Modell» «Demo-Anbieter» wählen. |
| Eine Entscheidung weicht vom Drehbuch ab | Richtlinie aus Schritt 7 nicht zurückgesetzt | «Richtlinie» öffnen, Version 1 wieder aktivieren. |
| Ein Name wird nicht erkannt | Heuristik greift nur nach Anrede oder bei eingebauten Vornamen | Gehört zu den Grenzen. Offen sagen und den Text mit Anrede zeigen. |
| Sperrmeldung nennt mehr Kategorien als erwartet | Der Verlauf aus früheren Schritten wird bei «Senden» mitgeprüft | Oben rechts «Verlauf leeren» wählen und im Dialog bestätigen oder die Seite neu laden, dann wiederholen. |
| curl liefert 401 | Schlüssel falsch kopiert oder widerrufen | Neuen Schlüssel erstellen, `GW_KEY` neu setzen. |
| curl liefert 403 bei einem erlaubten Text | Richtlinie sperrt die Art von Angabe | Aktive Version und Aktion unter «Richtlinie» prüfen. |
| Gar nichts läuft mehr | Gesamtausfall | Die erwarteten Ergebnisse aus diesem Drehbuch und den Szenarienkatalog zeigen und sagen, dass die Demo heute nicht live läuft. Nichts erfinden. |

Zeigt die Demo einmal echte Personendaten, brechen Sie ab. Folgen Sie dem Runbook `rb-01-datenschutzvorfall.md`.

## Offene Punkte

1. Die Oberfläche zeigt den Erkennungshinweis aus Abschnitt 7 des Backlogs («Namen: einfache Heuristik. Lokales Modell nicht aktiv. ...») in D1 noch nicht an; der Text steht in `apps/web/src/texts/de.ts` bereit (D1-11). Bis dahin wird er mündlich angesagt (Abschnitt 5, Punkt 3).
2. Der Hinweis «Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.» steht nur im aufklappbaren Teil «Platzhalter erklären»; sichtbar ist «Die Antwort enthält Platzhalter. Die Originalwerte werden nicht wieder eingesetzt.» (D1-11).
3. Schritt 10 (echter Anbieter) ist nicht automatisch geprüft; er hängt vom Schlüssel des Owners ab und wird nur im Rauchtest V9 geprüft.
4. Solange der Regel-Scanner (D1-03) nicht in `main` ist, endet jede Vorschau und jede Anfrage mit «Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar.» (fail closed). Der Browsertest erkennt das selbst, mit derselben Probe wie `tests/integration/data_plane/test_real_core.py`, und markiert dann die neun Teile mit einer Prüfentscheidung als `test.fixme`: Schritte 1 bis 4, den API-Aufruf in Schritt 5, Schritt 6, die Vorschau in Schritt 7 und die Tabelle in Schritt 8. Nach dem Merge laufen sie ohne Codeänderung mit. Gegen den Zweig `feat/d1-03-normalizer-rule-scanner` (Stand fe018b8, enthält `main` da041c8) liefen alle 21 Tests dreimal hintereinander grün; die Erwartungen in diesem Drehbuch sind damit bestätigt. Nach dem Merge in `main` den Test noch einmal laufen lassen (V10). Ohne Scanner laufen Anmeldung, Anbieter, Schlüssel erstellen und widerrufen, Richtlinie, Protokoll, Abmeldung und die Speicherprüfung CL-07, auf «Ausprobieren» mit allen eingegebenen Werten (fail closed).
