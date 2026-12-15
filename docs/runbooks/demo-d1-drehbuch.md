# Demo D1: Drehbuch für die 10-Minuten-Vorführung

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Charter §13 (Demo-Schnitt D1); Master v0.2 §03, §06, §07; Szenarien in `tests/fixtures/demo/scenarios.json`

## 1. Zweck und Rahmen

1. Dieses Drehbuch führt durch eine Vorführung von zehn Minuten am Abend.
2. Es verwendet nur synthetische Daten aus `tests/fixtures/demo/scenarios.json`.
3. Die Szenario-IDs stehen in Klammern. Den Text kopieren Sie aus der Datei, nicht aus dem Gedächtnis.
4. Der Schlüsseltext aus Szenario `schluessel-sperre` besteht aus Teilen. Setzen Sie ihn aus `input_parts` selbst zusammen, bevor Sie ihn eingeben. Legen Sie ihn nie am Stück in eine Datei.

## 2. Vorbereitung (vor dem Termin, rund 10 Minuten)

| Nr. | Schritt | Erwartung |
|---|---|---|
| V1 | Im Repository-Wurzelverzeichnis `docker compose up` ausführen (alternativ das Startskript aus der Startanleitung). | Ein Prozess startet. Gateway und Weboberfläche laufen unter derselben Adresse. |
| V2 | `GET /health/ready` im Browser öffnen. | Antwort "ready". |
| V3 | Anmelden mit dem Demo-Administrator. Das Passwort steht in der Konfiguration, nicht in diesem Dokument. | Oberfläche zeigt die Bereiche Ausprobieren, Übersicht, Richtlinie, Anbieter, API-Schlüssel, Protokoll. |
| V4 | Unter Anbieter prüfen: Der Demo-Anbieter ist gewählt. | Demo-Anbieter aktiv, kein Netzwerk nötig. |
| V5 | Unter Richtlinie prüfen: Standardrichtlinie aktiv, Version notieren. | FINANCIAL steht auf REDACT. |
| V6 | Unter Protokoll prüfen: leer oder nur Einträge vom Probelauf. | Keine Inhalte sichtbar, nur Metadaten. |
| V7 | Ein Terminal mit grosser Schrift öffnen. Adresse des Gateways als Variable `GW_URL` setzen. | `curl "$GW_URL/health/ready"` antwortet. |
| V8 | Alle Szenario-Texte in einer Notizdatei bereitlegen. | Kopieren statt Tippen. |
| V9 | Rauchtest je echtem Anbieter (OpenAI, Anthropic) auf dem Vorführrechner: Schlüssel des Owners nur dort setzen, `GATEWAY_ALLOW_REAL_PROVIDERS=true`, einen kurzen synthetischen Text senden, Antwort und Protokolleintrag prüfen, danach wieder auf den Demo-Anbieter zurückstellen. Der Schlüssel steht nie in einer Datei oder im Protokoll. | Beide Anbieter antworten oder sind bewusst ausgeschaltet. Bei einem Fehler entfällt der optionale Schritt 8. |

## 3. Ablauf (7 Schritte, 10 Minuten, dazu der optionale Schritt 8)

### Schritt 1: Harmloser Text und Person mit E-Mail (rund 1,5 Minuten)

Szenarien: `harmloser-text`, `person-und-email`

**Was sagen:** "Das Gateway steht zwischen Ihnen und dem KI-Anbieter. Es prüft jeden Text, bevor er das Haus verlässt. Zuerst ein harmloser Text."

**Was zeigen:**
1. Bereich Ausprobieren. Text aus `harmloser-text` einfügen. Die Entscheidung zeigt ALLOW. Die Vorschau "Das geht an den Anbieter" ist identisch mit der Eingabe.
2. Text aus `person-und-email` einfügen. Die Vorschau zeigt die Ersetzungen.

**Erwartung:**
1. Erster Text: ALLOW, keine Treffer.
2. Zweiter Text: PSEUDONYMIZE. Vorschau: `Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]).`

### Schritt 2: Vorschau lesen, dann senden (rund 1,5 Minuten)

Szenario: `person-und-email` (bleibt im Feld)

**Was sagen:** "Die Vorschau zeigt, was der Anbieter bekommt. Name und Adresse verlassen das Haus nicht. Jetzt senden."

**Was zeigen:** Auf "Senden" klicken. Die Antwort erscheint unter der Vorschau.

**Erwartung:** Der Demo-Anbieter antwortet auf Deutsch und nennt die empfangenen Platzhalter, etwa `[PERSON_1]` und `[EMAIL_1]`. Die Oberfläche erklärt, dass Platzhalter in der Antwort nicht zurückübersetzt werden.

### Schritt 3: Antwort mit Platzhaltern einordnen (rund 1 Minute)

Szenarien: `gleiche-person-zweimal`, `platzhalter-kollision`

**Was sagen:** "Dieselbe Person bekommt immer denselben Platzhalter. Steht ein Platzhalter schon im Text, überspringen wir die Nummer."

**Was zeigen:**
1. Text aus `gleiche-person-zweimal` einfügen und die Vorschau lesen.
2. Text aus `platzhalter-kollision` einfügen und die Vorschau lesen.

**Erwartung:**
1. `Herr [PERSON_1] ruft morgen an. Danach schreibt Herr [PERSON_1] eine Notiz.`
2. `Frau [PERSON_1] hat geschrieben. Bitte antworte an Herr [PERSON_2].`

### Schritt 4: Sperre bei AHV-Nummer (rund 1,5 Minuten)

Szenarien: `ahv-nummer-sperre`, danach `person-und-ahv-gemischt`

**Was sagen:** "Eine AHV-Nummer geht nie an einen Anbieter. Das ist ein Minimum der Plattform. Die Richtlinie kann es nicht abschwächen."

**Was zeigen:**
1. Text aus `ahv-nummer-sperre` einfügen und senden.
2. Text aus `person-und-ahv-gemischt` einfügen und senden. Zeigen, dass ein einziger Treffer die ganze Anfrage sperrt.

**Erwartung:** Entscheidung BLOCK. Meldung "POLICY_BLOCKED" (HTTP 403) mit Erklärung, was passiert ist und was die Person tun kann. Kein Anbieteraufruf. Die Meldung enthält die Nummer nicht.

### Schritt 5: API-Schlüssel erstellen und mit curl nutzen (rund 1,5 Minuten)

Szenarien: `person-und-email`, `schluessel-sperre`

**Was sagen:** "Anwendungen sprechen nicht mit der Oberfläche, sondern mit der API. Dafür erstellen wir einen Gateway-Schlüssel. Er wird einmal angezeigt."

**Was zeigen:**
1. Bereich API-Schlüssel. Neuen Schlüssel erstellen. Den Wert einmal kopieren und im Terminal als `GW_KEY` setzen.
2. Modellname aus `curl -s "$GW_URL/v1/models" -H "Authorization: Bearer $GW_KEY"` übernehmen.
3. Anfrage mit dem Text aus `person-und-email`:
   `curl -s "$GW_URL/v1/chat/completions" -H "Authorization: Bearer $GW_KEY" -H "Content-Type: application/json" -d '{"model":"<demo-modell>","messages":[{"role":"user","content":"<Text aus person-und-email>"}]}'`
4. Dieselbe Anfrage mit dem zusammengesetzten Text aus `schluessel-sperre`.

**Erwartung:**
1. Der Schlüssel erscheint nur einmal. Danach zeigt die Liste nur das Präfix.
2. Erste Anfrage: Antwort des Demo-Anbieters mit Platzhaltern.
3. Zweite Anfrage: HTTP 403, Fehlercode `POLICY_BLOCKED`, Fehlerhülle mit `request_id`.

### Schritt 6: Richtlinie ändern und Wirkung zeigen (rund 1,5 Minuten)

Szenario: `iban-mit-person`

**Was sagen:** "Die Richtlinie bestimmt, was mit einer Datenklasse geschieht. Zuerst der Ist-Zustand, dann die Änderung."

**Was zeigen:**
1. Bereich Ausprobieren. Text aus `iban-mit-person` einfügen. Die Vorschau zeigt `[REDACTED]` und `[PERSON_1]`.
2. Bereich Richtlinie. FINANCIAL von REDACT auf BLOCK stellen, speichern, aktivieren. Die neue Version erscheint.
3. Zurück zu Ausprobieren. Denselben Text senden.
4. Zum Schluss FINANCIAL wieder auf REDACT stellen und aktivieren.

**Erwartung:**
1. Vor der Änderung: REDACT, Vorschau `Bitte überweisen Sie das Honorar an Herr [PERSON_1], IBAN [REDACTED].`
2. Nach der Änderung: BLOCK, 403 `POLICY_BLOCKED`. Die Versionsnummer ist um eins gestiegen.
3. Nach der Rücknahme: wieder REDACT.

### Schritt 7: Protokoll ohne Inhalte (rund 1 Minute)

**Was sagen:** "Das Protokoll zeigt, dass etwas geschah, nicht was drinstand. Es enthält keine Texte."

**Was zeigen:** Bereich Protokoll. Die Einträge der letzten Schritte durchgehen. Dann Übersicht öffnen und die Zahlen nach Entscheidung zeigen.

**Erwartung:** Je Anfrage ein Eintrag mit Zeit, Entscheidung, Datenklassen mit Anzahl, Richtlinienversion und Anbieter. Keine Namen, keine E-Mail-Adressen, keine Nummern, keine Antworttexte. Die gesperrten Anfragen stehen mit BLOCK im Protokoll.

### Schritt 8 (optional): Echter Anbieter mit dem Schlüssel des Owners (rund 1 Minute)

Nur zeigen, wenn der Rauchtest V9 gelungen ist und die Zeit reicht. Dieser Schritt wird bei Verzug als Erstes gestrichen.

1. Unter Anbieter OpenAI oder Anthropic wählen. Die Oberfläche zeigt den Hinweis «Nur mit synthetischen Daten verwenden.»
2. Einen kurzen synthetischen Text aus dem Szenarienkatalog senden. Vorschau und Antwort wie in Schritt 2 zeigen.
3. Sagen: Zum Anbieter geht nur der bereinigte Text. Danach wieder den Demo-Anbieter wählen.

## 4. Zeitplan

| Schritt | Minuten | Summe |
|---|---|---|
| 1 | 1,5 | 1,5 |
| 2 | 1,5 | 3 |
| 3 | 1 | 4 |
| 4 | 1,5 | 5,5 |
| 5 | 1,5 | 7 |
| 6 | 1,5 | 8,5 |
| 7 | 1 | 9,5 |
| Puffer und Fragen | 0,5 | 10 |

Fehlt die Zeit, entfällt Schritt 3. Er ist der einzige Schritt, auf dem kein anderer aufbaut.

## 5. Grenzen, die wir ansagen

Sagen Sie diese Punkte vor Schritt 1 und noch einmal am Schluss.

1. Das ist eine Demo, kein Produktivsystem.
2. Wir verarbeiten nur synthetische Daten. Geben Sie keine echten Daten ein.
3. Die Erkennung ist nicht lückenlos. Das Gateway findet bekannte Muster. Es findet nicht jeden Namen, jede Nummer, jedes Geheimnis.
4. Ohne lokales Modell erkennt eine Heuristik Namen. Sie greift nur nach einer Anrede oder einem Titel und bei wenigen eingebauten Vornamen. Namen ohne diese Anhaltspunkte bleiben unerkannt. Die Oberfläche kennzeichnet das.
5. Platzhalter werden in der Antwort nicht zurückübersetzt.
6. Es gibt einen Administrator. Rollen, Anmeldung über ein Firmenkonto und mehrere Mandanten kommen später.
7. Es gibt keine zweite Freigabe. Eine Richtlinienänderung gilt sofort, ohne Vier-Augen-Prinzip.
8. Der Weg läuft über die API der Anbieter. Die Chat-Apps der Anbieter lassen sich nicht durch das Gateway leiten.

## 6. Wenn etwas schiefgeht

| Problem | Ursache (wahrscheinlich) | Massnahme |
|---|---|---|
| Start mit `docker compose up` bricht ab | Port belegt oder Image fehlt | Meldung lesen. Anderen Port setzen oder Startskript nutzen. Vorbereitung 10 Minuten vor dem Termin abschliessen. |
| Anmeldung schlägt fehl | Falsches Passwort aus der Konfiguration | Konfiguration prüfen. Dienst neu starten. Nicht raten. |
| Vorschau bleibt leer oder zeigt einen Fehler | Gateway nicht bereit | `GET /health/ready` prüfen. Seite neu laden. |
| Antwort kommt nicht | Falscher Anbieter gewählt | Unter Anbieter den Demo-Anbieter wählen. Echte Anbieter nur mit dem Schlüssel des Owners, `GATEWAY_ALLOW_REAL_PROVIDERS` und synthetischen Daten. |
| Eine Entscheidung weicht vom Drehbuch ab | Richtlinie von Schritt 6 nicht zurückgesetzt | Richtlinie prüfen. FINANCIAL auf REDACT stellen. |
| Ein Name wird nicht erkannt | Heuristik greift nur nach Anrede oder bei eingebauten Vornamen | Das gehört zu den Grenzen. Sagen Sie es offen und zeigen Sie den Text mit Anrede. |
| curl liefert 401 | Schlüssel falsch kopiert oder widerrufen | Neuen Schlüssel erstellen, `GW_KEY` neu setzen. |
| curl liefert 403 bei einem erlaubten Text | Richtlinie blockiert die Klasse | Richtlinienversion und Klassenaktion prüfen. |
| Gar nichts läuft mehr | Gesamtausfall | Wechseln Sie zu den Vorschauen im Szenarienkatalog. Zeigen Sie den Szenarienkatalog und sagen Sie, dass die Demo heute nicht live läuft. Erfinden Sie nichts. |

Zeigt die Demo einmal echte Personendaten, brechen Sie ab. Folgen Sie dem Runbook `rb-01-datenschutzvorfall.md`.

## Offene Punkte

4. Voraussetzung: `tests/fixtures/demo/scenarios.json` ist noch nicht im Repository. Sie wird mit D1-13 geliefert. Beim Einchecken sind die Prüfziffern der IBAN (MOD 97) und der AHV-Nummer (EAN-13) der Szenarien zu verifizieren; die erwarteten Vorschauen sind dann gegen die Datei abzugleichen. Bis dahin sind Szenario-IDs und Vorschauen in diesem Drehbuch nicht belegt.
1. Endgültige Texte der Oberfläche (Knopfnamen, Fehlermeldungen) stehen erst nach D1-11 und D1-12 fest. Das Drehbuch ist dann anzugleichen.
2. Das Startskript ist in D1-13 zu benennen. Bis dahin gilt `docker compose up`.
3. Das Demo-Modell für den curl-Aufruf steht erst fest, wenn `GET /v1/models` implementiert ist.
