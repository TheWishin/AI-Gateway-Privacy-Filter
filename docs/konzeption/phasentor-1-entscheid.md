# Entscheid Phasentor 1 (Gate 1): Start der Umsetzung Demo-Schnitt D1

Status: vom Owner LeLu KLG am 15.12.2026 bestätigt («Go mit Auflagen») · Datum: 15.12.2026 · Rolle: Technical Product Owner und Chefarchitekt · Bezug: `docs/konzeption/phasentor-1-kriterien.md` (Kriterienkatalog), `docs/backlog/release-d1-demo.md` (Tickets D1-01 bis D1-13), Master v0.2 §02, §11, §12, Team Charter §13

## 1. Entscheid

**Go mit Auflagen** für den Start der Umsetzung des Demo-Schnitts D1.

Der Entscheid wurde am 15.12.2026 von der Rolle Technical Product Owner und Chefarchitekt im Auftrag des Owners festgehalten. Der Owner LeLu KLG hat ihn am 15.12.2026 bestätigt, zusammen mit AEV-1 bis AEV-3 und den Abweichungen in ADR-023. Damit ist die Umsetzung von D1 freigegeben.

Dieser Entscheid ist **keine Freigabe für einen Pilot und keine Freigabe für den Produktivbetrieb**. Alle Kriterien GP-01 bis GP-20 (vor Pilot) und GB-01 bis GB-14 (vor Produktivbetrieb) des Kriterienkatalogs sind offen. Pentest (GP-09) und rechtliche Prüfung (GP-11) bleiben offen und sind durch keinen internen Review, keinen automatischen Scan und keine KI-gestützte Prüfung ersetzbar.

D1 ist eine Demo: nur synthetische Daten, keine Bereitstellung ausserhalb lokaler Umgebungen, Grenzen der Erkennung sichtbar in der Oberfläche.

## 2. Begründung

1. Die Grundlagen für sichere Umsetzungsentscheide liegen als Entwurf vor: Architektur, Request Lifecycle, Threat Model, Sicherheitsinvarianten, Dateninventar, Datenschutz-Design, Log-Regeln und Lizenzliste (G1-06 bis G1-13).
2. Die offenen Lücken betreffen Entscheide und Planung, die sich vor den jeweiligen Pull Requests schliessen lassen.
3. Fehlende Messungen (Erkennungsbenchmark, Latenz, Kapazität, Modellwahl) betreffen D1 nicht, weil D1 keine Erkennungsqualität zusagt und seine Grenzen sichtbar macht (Charter §13).
4. Ein No-Go bis zum Vorliegen aller acht ADRs würde D1 verzögern, ohne das Risiko zu senken: D1 nutzt weder Identitätsprovider noch PostgreSQL noch ein Hosting.

## 3. Angenommene Änderungsvorschläge (vom Owner bestätigt)

Die Änderungsvorschläge aus Abschnitt 6 des Kriterienkatalogs werden für den Start von D1 angenommen. Die Kurzform lautet hier AEV-1 bis AEV-3; im Kriterienkatalog heissen sie ÄV-1 bis ÄV-3. Der Owner hat sie am 15.12.2026 bestätigt.

| Nr. | Vorschlag | Wirkung dieses Entscheids |
|---|---|---|
| AEV-1 | Gate S0 aus Master §11 aufteilen: Gate 1 gibt nur die Architektur für D1 frei; die Freigabe des Pilot-Scopes wandert nach GP-14 | Discovery und Pilot-Scope bleiben offen. Gate 1 sagt nichts über einen Pilot aus. |
| AEV-2 | ADRs staffeln: vor D1-Start ADR-001, ADR-003 Stufe 1, ADR-007 (D1-Teil), Abweichungs-ADR D1 und Frontend-ADR; ADR-002, -004, -005, -006, -008 vor Pilot | Die fünf D1-ADRs liegen als Entwurf vor (Auflage A-1). Die übrigen fünf bleiben Kriterien vor Pilot (GP-01 bis GP-04). |
| AEV-3 | Echte Anbieter im Demo standardmässig aus; Einschalten nur unter Bedingungen | Umgesetzt durch Auflage A-3 und die Einstellung `GATEWAY_ALLOW_REAL_PROVIDERS`. |

## 4. Auflagen A-1 bis A-8 mit Stand

Stand per 15.12.2026. «Entwurf in diesem Pull Request» bedeutet: Das Dokument liegt als Entwurf im Pull Request zu Gate 1 vor und ist noch nicht auf `main` gemergt.

| Nr. | Auflage | Kriterien | Stand | Nachweis oder nächster Schritt |
|---|---|---|---|---|
| A-1 | ADRs als Entwurf: ADR-001, ADR-003 (Stufe 1), ADR-007, ADR-010 (Frontend), ADR-023 (Abweichungen D1) | G1-01 bis G1-05 | erfüllt (in diesem Pull Request) | Die Dateien liegen unter `docs/adr/`. ADR-023 und ADR-010 sind vom Owner am 15.12.2026 bestätigt (Status «Angenommen»); die übrigen sind vom Team angenommen, die Freigabe durch Chefarchitekt/PO steht aus. |
| A-2 | CI erweitern (Lint, Typprüfung, Unit- und API-Tests) und als Pflicht-Check setzen; Branch-Schutz | G1-27 | teilweise | CI-Erweiterung im Ticket D1-01. Branch-Schutz auf `main` durch den Owner: offen. |
| A-3 | Echte Anbieter standardmässig aus; Demo-Anbieter ist Standard; nur synthetische Daten | G1-20, AEV-3 | durchgehend, umgesetzt in D1-07 | Einstellung `GATEWAY_ALLOW_REAL_PROVIDERS`, Standardwert «aus». Einschalten nur mit Schlüssel (in der Vorführung der des Owners, OW-5), synthetischen Daten und grünen Tests für Audit-Start und Audit-Ende, Egress-Allowlist und Schlüssel ohne Logausgabe. |
| A-4 | Gemini-Spezifikation vor dem Adapter | G1-19 | erfüllt | Faktenblatt liegt vor: `docs/providers/google-gemini/api-faktenblatt.md`. Der Adapter wird nur mit Tests gegen aufgezeichnete synthetische Antworten umgesetzt (D1-07). Ohne diese Tests entfällt Gemini aus D1 (Streichreihenfolge, Ticketdokument Abschnitt 11). |
| A-5 | Stories für Control Plane, Anmeldung, Oberfläche, Audit, Anbieter, Demo-Anbieter; fehlende Erkennungsklassen ergänzen | G1-16, G1-24 | ticketgebunden | Abdeckung durch D1-03 (IP-Adressen, Vertraulichkeitsmarker, eigene Begriffe), D1-06 (Namensheuristik), D1-07, D1-10, D1-11, D1-12. Stories vor dem jeweiligen Pull Request. |
| A-6 | OpenAPI-Entwurf durch zweite Rolle reviewen; Login-Routen ergänzen | G1-14, G1-21 | ticketgebunden | Login-Routen und Review in D1-02, vor dem ersten API-Pull-Request. Festlegung der Routen: Abschnitt 5, Nr. 4. |
| A-7 | Oberfläche zeigt «Demo» und «Erkennung nicht lückenlos»; keine verbotenen Aussagen; keine Bereitstellung ausserhalb lokaler Umgebungen | Charter §13, §12 | ticketgebunden | D1-11 und D1-12 (Demo-Grenzen, Abschnitt 7 des Ticketdokuments); Prüfung in D1-13 und bei der Demo-Abnahme. |
| A-8 | Entscheid zu Gate 1 mit Datum und Rolle festhalten; GP- und GB-Kriterien in die Freigabe-Checkliste übernehmen | G1-29 | erfüllt mit diesem Dokument, Übernahme in die Freigabe-Checkliste offen | Datum und Rolle: Abschnitt 1. Die Übernahme von GP und GB in QA-01, LEG-01 und OPS-01 erfolgt über die Backlog-Anpassungen aus Abschnitt 9 des Kriterienkatalogs. |

## 5. Entscheide zu den offenen Punkten aus dem Ticketdokument

Die folgenden Festlegungen beantworten die Abschnitte «Offene Punkte» 1 bis 5 in `docs/backlog/release-d1-demo.md`. Sie sind für D1 verbindlich (vom Owner am 15.12.2026 bestätigt).

### 5.1 Anbieterschlüssel (Offener Punkt 1, Annahme A2)

Anbieterschlüssel werden per Umgebungsvariable oder per Eingabe in der Oberfläche übergeben und liegen **nur im Prozessspeicher**. Sie werden nie in SQLite, in Logs, Fehlern oder Antworten gespeichert. In der Oberfläche sind sie write-only und werden nie wieder angezeigt. Die verschlüsselte Ablage in SQLite (Option C) entfällt, bis ein Secret Store vorliegt. Die Abweichung von INV-28 ist im Abweichungs-ADR (ADR-023) als Grenze von D1 dokumentiert.

### 5.2 IP-Adressen (Offener Punkt 2, Annahme A3)

Entität `IP_ADDRESS` gehört zur Datenklasse CONTACT mit Standardaktion PSEUDONYMIZE (Platzhalter `[IP_1]` usw.). Diese Festlegung gilt vor dem Freeze von D1-02 und ist im Richtlinienschema (`schema_version` 2) zu führen.

### 5.3 Plattform-Minimum (Offener Punkt 3)

Das Plattform-Minimum für D1 ist nicht abschwächbar und umfasst die Klassen **SECRET, CH_ID und HIGH_RISK**: Sie sind immer BLOCK. Das gilt beim Speichern einer Richtlinie und bei der Auswertung. HIGH_RISK (Gesundheit) wird nur erkannt, wenn ein lokales Modell zugeschaltet ist; die Oberfläche sagt das an. Dieser Entscheid ersetzt die Annahme in D1-04 (nur SECRET und CH_ID).

### 5.4 Anmelderouten (Offener Punkt 4, GAP-API-03)

- `POST /api/v1/auth/login` meldet den lokalen Demo-Administrator an und setzt das Session-Cookie.
- `POST /api/v1/auth/logout` beendet die Session.
- Das CSRF-Token wird in der Antwort von `POST /api/v1/auth/login` und in `GET /api/v1/me` geliefert. Die Oberfläche sendet es als Header `X-CSRF-Token` bei jeder Mutation und jeder rohtexttragenden Session-Anfrage.

Die Routen werden in D1-02 als Vorschlag im D1-Ausschnitt des OpenAPI-Vertrags geführt und vor dem ersten API-Pull-Request durch eine zweite Rolle reviewt (A-6).

### 5.5 Echter Anbieter in der Vorführung (Offener Punkt 5)

Der Standard ist der Demo-Anbieter ohne Netzwerk. Der Owner hat am 15.12.2026 entschieden, in der Vorführung zusätzlich OpenAI und Anthropic als echte Anbieter zu zeigen (OW-5). Bedingungen: eigener Schlüssel des Owners, gesetzt nur auf dem Vorführrechner, ausschliesslich synthetische Daten und die Bedingungen aus A-3. Google Gemini ist zurückgestellt und wird als Erstes gestrichen. Ein Live-Test mit echtem Schlüssel findet nicht in der Entwicklungsumgebung statt; die Adapter werden gegen aufgezeichnete synthetische Antworten getestet, der erste echte Aufruf erfolgt per Smoke-Test auf dem Vorführrechner.

### 5.6 Semantik von UNKNOWN

UNKNOWN entsteht nur, wenn das lokale Modell einen Risikohinweis meldet, der keiner Datenklasse zugeordnet werden kann. UNKNOWN führt in D1 immer zu BLOCK. Ohne lokales Modell entsteht UNKNOWN nicht. Die Freigabe von Anwendungsfällen mit UNKNOWN ist nicht Teil von D1 (Release R1).

### 5.7 Übrige Festlegungen für D1 (zur Klarstellung)

| Thema | Festlegung |
|---|---|
| Standardaktionen | SECRET, HIGH_RISK, CH_ID, CONFIDENTIAL: BLOCK. FINANCIAL: REDACT (Ersatz `[REDACTED]`). CONTACT, PERSON: PSEUDONYMIZE. Ohne Treffer: ALLOW. |
| Rangfolge | BLOCK vor REDACT vor PSEUDONYMIZE vor ALLOW. Ein einziger BLOCK-Treffer sperrt die ganze Anfrage (403 `POLICY_BLOCKED`, kein Anbieteraufruf). |
| Platzhalter | Gelten pro Anfrage, werden in der Antwort nicht zurückübersetzt. Nummerierung je Typ nach erstem Auftreten; im Eingabetext vorhandene Platzhalternummern werden übersprungen. |
| Namenserkennung ohne lokales Modell | Gekennzeichnete Heuristik: Name nach Anrede oder Titel, oder Vorname aus einer kleinen eingebauten Liste gefolgt von einem grossgeschriebenen Wort. Die Oberfläche kennzeichnet sie sichtbar. |
| Demo-Anbieter | Antwortet ohne Netzwerk deterministisch auf Deutsch und nennt die empfangenen Platzhalter. |

## 6. Prozesshinweis

1. Der Owner hat am 15.12.2026 entschieden: Ticket-Pull-Requests werden nach grüner CI und Review direkt nach `main` gemergt (OW-4).
2. Der Integrationsbranch `release/d1-demo` entfällt damit. Jeder Ticket-Pull-Request zielt auf `main`.
3. Jeder Pull Request erhält ein Review durch eine zweite Rolle; Tickets mit Rohtextpfad (D1-03 bis D1-08, D1-11) zusätzlich ein Security-Review. Die CI muss grün sein.
4. Die Review-Checkliste Sicherheitsinvarianten (Ticketdokument Abschnitt 8) wird in jedem Pull Request abgehakt.
5. Die Streichreihenfolge bei Verzug weicht wegen OW-5 vom Ticketdokument (Abschnitt 11) ab, weil der Anthropic-Adapter zum Demo-Umfang gehört: zuerst Gemini-Adapter, dann die Ansichten Protokoll und Nutzung in der Oberfläche, dann Ollama-Adapter. Fail closed, Recheck, Antwortprüfung, Kanarien-Pflichtfälle und Demo-Grenzen sind nicht streichbar.

## 7. Owner-Entscheide

| Nr. | Entscheid des Owners | Bezug | Empfehlung |
|---|---|---|---|
| OW-1 | Lizenz des öffentlichen Repositorys | OP-4 im Kriterienkatalog, OP-API-12 | vor dem ersten Release-Tag entscheiden |
| OW-2 | Bestätigung Gate 1 («Go mit Auflagen») samt AEV-1 bis AEV-3 | OP-1 bis OP-3 | **entschieden 15.12.2026:** bestätigt |
| OW-3 | Branch-Schutz auf `main` (Pflicht-Checks, Review-Pflicht) | A-2, G1-27 | vor dem Merge des ersten fachlichen Pull Requests einrichten |
| OW-4 | Merge nach `main` | Abschnitt 6 | **entschieden 15.12.2026:** Merge nach grüner CI und Review |
| OW-5 | Echtanbieter in der Demo | A-3, Abschnitt 5.5 | **entschieden 15.12.2026:** OpenAI und Anthropic mit Schlüssel des Owners, nur synthetische Daten |

## 8. Grenzen dieses Entscheids

- Der Entscheid beruht auf Entwürfen; ein vollständiges inhaltliches Fachreview der Belegdokumente hat nicht stattgefunden (Kriterienkatalog, Abschnitt 1).
- Der Entscheid sagt nichts über Erkennungsqualität, Latenz oder Kapazität. D1 macht dazu keine Zusage.
- Die Erkennung ist nicht lückenlos. Das gilt für alle Datenklassen und ist in der Oberfläche und in der Vorführung anzusagen.
- Für Pilot und Produktivbetrieb sind die Kriterien GP-01 bis GP-20 und GB-01 bis GB-14 massgebend; sie werden mit A-8 in die Freigabe-Checkliste übernommen.
