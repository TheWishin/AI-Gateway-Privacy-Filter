# Teststrategie und Abnahmekonzept

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — QA/Test Engineer · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Geltungsbereich, Lesehilfe

Dieses Dokument konkretisiert Master v0.2 §10 (Quality Assurance & Acceptance) und die Testbezüge aus §04 (Spalte «Nachweis»), §08 (CI/CD, Release Gate), §11 (Gates je Phase, Done-Kriterien) und §12 (Arbeitsweise, Definition of Done). Ziel: Jede Sicherheitsaussage des Produkts ist durch einen automatisierten Test belegt, dessen Ergebnis eine Fehlimplementierung tatsächlich aufdecken würde.

- Alle Verweise «§NN» meinen Master v0.2. **[V]** = Vorschlag dieses Tracks, **[A]** = Annahme. Zahlen ohne Spec-Bezug sind Startwerte.
- Test-IDs: `T01`–`T20` stammen aus §10 und bleiben unverändert. `T21`–`T31` sind **Ergänzungen dieses Tracks** (Abschnitt 9.3). `T-SEC-nn` gehören dem Track Security (`docs/security/threat-model.md`, Abschnitt 13) und werden hier nur eingeordnet. `F01`–`F27` ist die Fehlerpfad-Matrix aus `docs/architecture/architekturvalidierung.md`, Abschnitt 5.4. `INV-nn` sind die Sicherheitsinvarianten (`docs/security/sicherheitsinvarianten.md`).
- Anforderungen dieses Dokuments tragen `QA-101` ff. (QA-001 bis QA-025 sind im Anforderungskatalog Teil B vergeben).
- «CI-S1» bis «CI-S12» sind die Pipeline-Stufen aus `docs/infrastructure/infrastrukturplanung.md`, Abschnitt 8.1; «Sprint S0–S7» sind die Phasen aus §11. Die Kürzel überschneiden sich in den Quelldokumenten (GAP-QA-16).
- Abgrenzung: Bedrohungsanalyse und Sicherheitstest-Inhalte (Track Security), Modell- und Runtime-Wahl sowie Kandidatenmatrix (Track Local AI, `docs/architecture/lokale-ki-architektur.md`), Kapazitätsziele (Track Performance).
- Dieses Dokument beschreibt ein Konzept. Es existiert noch kein Testcode; keine der genannten Schwellen ist gemessen.

## 2. Testgrundsätze

Abgeleitet aus §12 Arbeitsweise und der Methodik der Rollen `tdd-guide`, `e2e-runner`, `pr-test-analyzer` (ECC 2.2.3, nur Methodik).

1. **Negative Tests zuerst.** Für Tenant-Grenzen und Fail-closed wird der fehlschlagende Test vor der Implementierung geschrieben (§12 Arbeitsweise 3); allgemein gilt Rot–Grün–Refactor.
2. **Beweis am Empfänger.** «Kein Provideraufruf» wird am Fake Provider (Verbindungs- und Request-Zähler) und an der Egress-Senke geprüft, nicht am inneren Zustand des Gateways. «Kein Rohwert» wird in der Senke gesucht, nicht aus dem Code geschlossen.
3. **Kontrollfall zu jedem Negativtest.** Jede Testgruppe, die eine Abwesenheit behauptet (kein Aufruf, kein Treffer), enthält einen Positivfall, der beweist, dass die Messung funktioniert. Fehlt oder scheitert der Kontrollfall, ist der Test ungültig (rot).
4. **Deterministisch und modellabhängig getrennt.** Suffix `.D`: Lauf mit skriptbarem Classifier, reproduzierbar, Merge-Gate. Suffix `.M`: Lauf mit gepinntem realem Modell auf Referenzhardware, statistisch bewertet, Release-Gate. Kein `.M`-Test entscheidet über einen Merge.
5. **Verhalten statt Implementierung.** Assertions prüfen beobachtbares Verhalten (Antwort, Payload am Empfänger, Audit-Ereignis). Reine «wirft keine Ausnahme»-Tests gelten nicht als Nachweis.
6. **Unabhängige Tests.** Kein geteilter Zustand; jeder Test erzeugt Mandanten, Schlüssel und Canaries selbst (Factories mit Seed).
7. **Ausschliesslich synthetische Daten** (Leitplanken, §10 Testdaten). Testberichte nennen Fall- und Canary-IDs, keine Werte.
8. **Rückverfolgbarkeit.** Jeder Test trägt Marker für Abnahmetest und Invariante (Vorschlag `@pytest.mark.accept("T03")`, `@pytest.mark.inv("INV-01")`). Ein Meta-Test schlägt fehl, wenn eine T-ID, eine Invariante oder eine Zeile der Fehlerpfad-Matrix keinen gesammelten Test hat.
9. **Lücken nach Auswirkung bewerten** (kritisch, wichtig, nice-to-have). Kritische Lücken im Privacy-Kern, in Egress, Audit oder Mandantentrennung blockieren den Merge.

## 3. Sicherheitsaussagen und ihre Nachweise

Die Tabelle nennt die Aussagen, die das Produkt gemäss Spec treffen darf, den automatisierten Nachweis und die Grenze der Aussage. Aussagen ausserhalb dieser Tabelle (insbesondere Vollständigkeit der Erkennung oder Rechtskonformität) sind durch Tests nicht belegbar und bleiben verboten (Leitplanken, §12 Definition of Done).

| Nr. | Aussage | Quelle | Nachweis | Grenze |
|---|---|---|---|---|
| 1 | Ohne erfolgreiche Policy-Prüfung wird keine Verbindung zu einem Provider geöffnet. | Leitplanken; §02 Lifecycle 5; §03 Fail closed | T03, T16, T-SEC-01, F01–F16 | getestete Fehlerarten; kompromittierter Host ausgenommen (§02 Trust Boundaries) |
| 2 | Erkannte Werte mit Aktion BLOCK, REDACT oder PSEUDONYMIZE erreichen den Provider nicht im Original. | §03 Transformation | T01, T02, T08, T23, Leak-Rate (Abschnitt 10) | nur erkannte Werte; Erkennungsleistung ist Benchmark-Ergebnis, keine Vollständigkeit (§10) |
| 3 | Das lokale Modell kann einen Regeltreffer nicht aufheben. | Leitplanken; §03 Verarbeitungsstrategie 3 | T17, T-SEC-03 | – |
| 4 | Prompt- und Antworttexte erscheinen nicht in Logs, Traces, Metriken, Datenbank, Zählerdienst, Backups und Browser-Speicher. | Leitplanken; §04 Audit und Fehler; §07 | T08, T19, T-SEC-08, T-SEC-11 | inventarisierte Senken und geprüfte Kodierungen; RAM-Residuen ausgenommen (§02 Lifecycle 8) |
| 5 | Ein Mandant erhält weder Daten noch Metadaten eines anderen. | §04; §05 Tenant Enforcement | T05, T18, T-SEC-14 | – |
| 6 | Nicht authentisierte oder nicht berechtigte Anfragen lösen keinen Provideraufruf aus. | §04 Auth-Angriff | T06, T28 | – |
| 7 | Das Gateway verbindet sich nur mit konfigurierten, freigegebenen Zielen; keine Redirects, keine Client-URLs, kein Ausweichen. | §02 Lifecycle 6; §04 SSRF | T07, T10, T-SEC-06, T-SEC-07 | Netzwerkregeln der Zielumgebung separat (Track Infrastruktur) |
| 8 | Provider-Antworten werden nie ungeprüft ausgeliefert; keine Tools, kein Streaming. | §03 Output | T04, T13, T25, T-SEC-21 | – |
| 9 | Jeder Request läuft unter genau einer Policy-Version; Lockerungen brauchen eine zweite Freigabe. | §03 Policy-Format | T09, T26, T-SEC-18 | – |
| 10 | Ohne Audit-Start kein Egress; ohne Audit-Abschluss keine Antwort. | §04 Audit und Fehler | T03, T14, T27 | bereits gesendeter Request ist nicht rückholbar (§03 Fail closed) |
| 11 | Der Inferenzdienst hat keinen externen Egress und speichert keine Inhalte. | §08 Local AI Deployment | T15, T19 | interne Cache-Nutzung der Runtime nur indirekt prüfbar (T18) |
| 12 | Limits werden atomar durchgesetzt; Überlast führt nie zu ungeprüfter Weiterleitung. | §04 DoS/Kosten; §08 | T11, T-SEC-22 | Zielwerte offen (GAP-QA-08) |

## 4. Teststufen und Testpyramide

```mermaid
flowchart TB
  L1["L1 Statisch<br/>Typen, Importregeln, Fitnesstests, Fixture-Linter"]
  L2["L2 Unit<br/>Privacy-Kern, Validierung, Policy, Prüfziffern"]
  L3["L3 Property-based<br/>Offsets, Trefferauflösung, Monotonie"]
  L4["L4 Integration<br/>PostgreSQL mit RLS, Fake Provider, skriptbarer Classifier"]
  L5["L5 E2E API und Security-Fixtures im Stack<br/>Canaries, Egress-Senke"]
  L6["L6 E2E UI<br/>Webchat, Admin, Browser-Canary, Barrierefreiheit"]
  L7["L7 Last<br/>Quoten, Parallelität, Degradation"]
  L8["L8 Erkennungsbenchmark und Betriebsnachweise<br/>reales Modell, Restore, Offline"]
  L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> L7 --> L8
```

Die Menge der Tests nimmt von L1 nach L8 ab, Laufzeit und Umgebungsaufwand nehmen zu. Sicherheitslogik wird so tief wie möglich geprüft (L2/L3) und zusätzlich an der Systemgrenze belegt (L4/L5).

| Stufe | Gegenstand | Echt / ersetzt | Werkzeug [V] | Ablage | Läuft in |
|---|---|---|---|---|---|
| L1 Statisch | Typen, Importregeln IR-01 bis IR-09, AST-Fitnesstests, Annotation- und Fixture-Linter, Marker-Meta-Test | – | mypy, Ruff, import-linter, pytest | `tests/architecture` | CI-S1 |
| L2 Unit | `gw_privacy` (Normalisierung, Rule Scanner, Resultatvalidierung, Vereinigung, Policy, Transformation, Egress-Recheck, Output-Filter), Fehlerabbildung, Parser | alles ausser der Einheit ersetzt; Socket gesperrt | pytest, pytest-socket | `packages/privacy/tests`, `tests/unit` | CI-S2 |
| L3 Property-based | Invarianten über generierte Eingaben (Abschnitt 9, T02, T16, T17) | wie L2 | hypothesis | wie L2 | CI-S2 (derandomisiert), Nightly (randomisiert) |
| L4 Integration | Anwendung im Prozess mit echter PostgreSQL (RLS, Nicht-Owner-Rolle), Fake Provider als Prozess, skriptbarer Classifier, Test-IdP, Zählerdienst | DB, Zähler, HTTP echt; Provider, Inferenz, IdP ersetzt | pytest, testcontainers bzw. Service-Container, schemathesis | `tests/integration` | CI-S3 |
| L5 E2E API, Security-Fixtures | Gebautes Image im Compose-Stack, nur über HTTP angesprochen; Canary-Suite, Egress-Senke, Netzisolation | Images wie Produktion; Provider/Inferenz ersetzt oder reale Runtime | pytest, Compose | `tests/e2e`, `tests/security` | CI-S5, Nightly, CI-S8 |
| L6 E2E UI | Kritische Journeys (§07), Zustände, Browser-Speicher, Rendering von Output, Tastaturbedienung | Browser echt | Playwright, axe-core | `tests/e2e/ui` | CI-S5 (Kern), CI-S8 (voll) |
| L7 Last | Atomarität von Limits, Verhalten unter Überlast, Fairness | Fake Provider mit fester Latenz | Locust | `tests/load` | Nightly (kurz), CI-S8 |
| L8 Benchmark, Betrieb | Erkennungsqualität (Abschnitt 10), T12, T15, T19, T20 | reales Modell, reale Runtime, Staging | Benchmark-Harness [V] | `tests/benchmark`, Evidence | Benchmark-Stufe, Nightly, CI-S8 |

Versionen und Lizenzen von pytest, hypothesis, schemathesis, testcontainers, Playwright und axe-core sind in `docs/architecture/tech-stack-und-lizenzen.md` geprüft; zusätzlich hier vorgeschlagene Werkzeuge stehen in Abschnitt 14.

Regeln für E2E UI: Page-Object-Muster, Selektoren über `data-testid`, Warten auf Bedingungen statt fester Zeiten, Trace nur beim ersten Wiederholungslauf. Automatisierte Barrierefreiheitsprüfung deckt nur einen Teil von WCAG 2.2 AA ab; Tastatur- und Screenreader-Prüfung bleiben manuelle Abnahmeschritte (§07 UX Acceptance).

## 5. Testbarkeits-Anforderungen an die Architektur

Die Ports aus `architekturvalidierung.md`, Abschnitt 6.2, sind die Seams. Zusätzlich nötig sind Uhr, ID-Erzeugung und Alarm-Senke. Fehler werden ausschliesslich über Adapter, Test-Doubles oder das Netz injiziert; im Produktivcode gibt es keine Testverzweigungen.

| ID | Seam | Anforderung | Braucht |
|---|---|---|---|
| QA-101 | Uhr | Zeit nur über einen injizierten `Clock`-Port (Wanduhr und monotone Zeit); direkte Systemzeit-Aufrufe in `application`, `domain` und `gw_privacy` per Lint verboten | T06 (Ablauf), T09 (`active_from`), T03/T10 (Timeouts ohne Wartezeit), Retention |
| QA-102 | ID-Erzeugung | `request_id`, Ereignis-IDs und Platzhalterzähler über einen injizierten `IdGenerator`; Platzhalternummern im Request deterministisch in Textreihenfolge | T01, T23, T27 |
| QA-103 | Schlüsselmaterial | API-Key-Erzeugung über einen Port; Produktion nutzt die Zufallsquelle des Betriebssystems, Tests injizieren feste Werte | T06, T-SEC-16 |
| QA-104 | Klassifizierer | `LocalClassifier` ist durch einen skriptbaren Adapter ersetzbar; die Engine-Tests laufen ohne Änderung gegen jeden Adapter (vgl. FR-015) | T01.D, T16–T18 |
| QA-105 | Provider | Zieladresse ausschliesslich aus Konfiguration; Fake Provider wird als eigener Prozess über das Netz angesprochen, nie als In-Prozess-Mock auf der Abnahmestufe | alle Egress-Tests |
| QA-106 | Audit-Senke | `AuditPort` mit fehlerinjizierendem Adapter; Start, Egress-Autorisierung und Abschluss einzeln störbar | T03, T14 |
| QA-107 | Policy-Snapshot | `PolicySnapshotPort` austauschbar; Snapshot ist ein unveränderliches Objekt, das der Test vergleichen kann | T03, T09, T26 |
| QA-108 | Zähler | Eine gemeinsame Vertragstest-Suite läuft gegen jeden `CounterPort`-Adapter (PostgreSQL, Valkey, In-Memory), damit das Test-Double nicht vom echten Verhalten abweicht | T11 |
| QA-109 | Alarm | Alarme sind typisierte Ereignisse mit Code (kein Freitext) an einen `AlertPort`; in Tests eine aufzeichnende Senke | T14, T03 |
| QA-110 | Telemetrie-Export | Logs als strukturierte Ereignisse auf Standardausgabe; Trace- und Metrik-Export auf einen Collector mit Datei-Export umstellbar | T08, T19 |
| QA-111 | Limits und Timeouts | Alle Limits (Body, Nachrichten, Tokens, Warteschlange, Timeouts) sind validierte Konfiguration; Tests verwenden kleine Werte | T11, T18 |
| QA-112 | Determinismus des Kerns | Gleiche Eingabe, gleiche Classifier-Antwort und gleiche Policy ergeben bytegleiche Ausgabe; stabile Sortierung; Tests laufen mit wechselndem Hash-Seed | T02, T09 |
| QA-113 | Versionsauskunft | Modell-Digest, Runtime-, Prompt-, Schema-, Regel- und Policy-Version sind als Metadaten-Ereignis beim Start abrufbar | T20, Evidence |
| QA-114 | Vertragstests je Port | Für jeden Port eine abstrakte Testsuite, die gegen Test-Double und echten Adapter läuft | Drift der Doubles |
| QA-115 | Test-IdP | OIDC-Issuer und JWKS-Adresse sind Konfiguration; ein lokaler Test-Issuer mit zur Laufzeit erzeugten Schlüsseln genügt | T06, T28 |
| QA-116 | UI-Testbarkeit | Stabile `data-testid`; die Zustände checking, processing, response, blocked, error (§07) sind im DOM unterscheidbar; keine Test-Hooks, die Inhalte offenlegen | T29 |

## 6. Test-Doubles und Testumgebung

```mermaid
flowchart LR
  TR["Testläufer<br/>pytest, Playwright"] -->|"HTTP"| GW["Gateway<br/>Image unter Test"]
  TR -.->|"Steuer-API"| FP["Fake Provider"]
  TR -.->|"Steuer-API"| FIS["Fake-Inferenzserver<br/>oder reale Runtime"]
  GW -->|"internes Netz"| FIS
  GW --> PG[("PostgreSQL<br/>RLS")]
  GW --> CNT[("Zählerdienst")]
  GW -->|"einziger erlaubter Egress"| FP
  GW --> OTL["Collector<br/>Datei-Export"]
  GW -.->|"jeder andere Egress"| ES["Egress-Senke<br/>DNS- und TCP-Protokoll"]
  FIS -.->|"jeder Egress"| ES
  TR --> SCAN["Canary-Scanner"]
  SCAN --> PG
  SCAN --> CNT
  SCAN --> OTL
  SCAN --> VOL["Container-Logs,<br/>Volumes, Backups"]
  SCAN --> FP
```

### 6.1 Fake Provider

Der Fake Provider ist ein eigenständiger HTTP-Dienst (Vorschlag `tools/fake_provider`), der die OpenAI-kompatible Chat-Schnittstelle so weit nachbildet, wie der Provider-Adapter sie nutzt. Er ist nie Teil eines Produktionsimages (§11: Sprints nutzen den Fake Provider, bis alle Egress-Gates aktiv sind).

| ID | Anforderung |
|---|---|
| QA-121 | **Aufzeichnung:** Jede eingehende TCP-Verbindung und jeder Request werden gezählt und aufgezeichnet: Methode, Pfad, vollständige Header, Rohbytes des Bodys, Zeitstempel. Verbindungen ohne vollständigen Request zählen separat (§02 Lifecycle 5: «keine Providerverbindung öffnen»). |
| QA-122 | **Abfrage:** Steuer-API liefert Zähler und Aufzeichnungen je Testsitzung und setzt sie zurück. |
| QA-123 | **Konfigurierbare Antworten:** gültige Completion mit festem oder aus dem Request abgeleitetem Text (Echo-Modus, um Platzhalter in der Antwort zu prüfen), frei definierbare `usage`-Werte oder ohne `usage` (§06). |
| QA-124 | **Fehler:** frei wählbare Statuscodes (u. a. 400, 401, 429 mit `Retry-After`, 500, 503), Fehlertext mit eingebettetem Canary, Verbindungsabbruch vor und nach den Headern. |
| QA-125 | **Zeitverhalten:** feste Latenz, Timeout vor der Antwort, Abbruch mitten im Body, sehr langsamer Body. |
| QA-126 | **Unzulässige Antwortformen:** `tool_calls`, `function_call`, mehrere Choices, Listen-Content, fehlende Pflichtfelder, falscher Content-Type, Antwort als Ereignisstrom trotz `stream: false`, Übergrösse, komprimierter Body. |
| QA-127 | **Ungültiges JSON:** abgeschnittenes JSON, doppelte Schlüssel, ungültige Kodierung, leerer Body. |
| QA-128 | **Weiterleitungen:** 301/302/307/308 auf die Egress-Senke und auf interne Adressen (T07). |
| QA-129 | **Sensible Antwortinhalte:** Antwort mit neuen synthetischen Entitäten, bekannten und fremden Platzhaltern, HTML-/Script-Fragmenten, Anweisungstext (T04, T13). |
| QA-130 | **Canary-Prüfung:** Der Testläufer registriert die Canaries der Sitzung; der Fake Provider meldet jeden Request, der einen als «nicht zulässig» registrierten Canary enthält (auch in Headern, Pfad und gängigen Kodierungen, Abschnitt 7). |
| QA-131 | **Allowlist-Prüfung:** Abweichungen von der erlaubten Feld- und Headermenge werden gemeldet (kein Gateway-Token, kein Trace-Kontext, kein `user`-Feld; T-SEC-05). |
| QA-132 | **Determinismus:** kein Zufall, keine Uhrabhängigkeit ausser den konfigurierten Verzögerungen; Szenarien als versionierte Dateien. |
| QA-133 | **Isolation paralleler Tests:** Zuordnung eines Szenarios über eigene Instanz je Testprozess oder über die konfigurierte `model_id` der Route. Client-Header taugen nicht zur Zuordnung, weil das Gateway keine Client-Header weiterreicht. |
| QA-134 | **Mehrere Instanzen:** Eine zweite Instanz dient als «Köder-Route» für den Nachweis, dass kein Ausweichen stattfindet (T10). |
| QA-135 | **Selbstschutz:** Start nur in Testumgebungen (explizites Flag); kein Persistieren der Aufzeichnungen über die Testsitzung hinaus. |
| QA-136 | **Vertragstreue:** Sobald ein realer Provider freigegeben ist, wird das Antwortschema des Fake Providers gegen dessen dokumentiertes Schema abgeglichen (ohne Inhalte), damit das Double nicht driftet. |

### 6.2 Skriptbarer Classifier und Fake-Inferenzserver

| ID | Anforderung |
|---|---|
| QA-141 | **Skriptbarer Classifier (im Prozess, hinter `LocalClassifier`):** liefert je Fixture die Gold-Spans oder ein vorgegebenes fehlerhaftes Resultat; zeichnet jeden Aufruf mit Text und Kontext auf. |
| QA-142 | **Fake-Inferenzserver (HTTP):** spricht das Protokoll des Inferenzadapters und liefert konfigurierbar: gültiges Resultat, ungültiges JSON, Schemafehler, abgeschnittene Ausgabe mit Abschlussgrund «Länge», Timeout, 5xx, Verbindungsabbruch. Damit werden die Adapter aus `gw_inference` geprüft. |
| QA-143 | Beide zeichnen empfangene Inferenz-Requests auf, damit T18 belegen kann, dass kein Request Text, Verlauf oder Kennungen eines anderen Requests enthält. |
| QA-144 | Für `.M`-Läufe und T19 wird die reale Runtime mit gepinntem Modell-Digest verwendet; der Wechsel zwischen Double und realer Runtime ist reine Konfiguration. |

### 6.3 Weitere Bausteine

| ID | Baustein | Anforderung |
|---|---|---|
| QA-151 | Egress-Senke | Fängt im Testnetz jeden nicht erlaubten Verbindungsversuch ab (DNS-Anfragen und TCP-Verbindungen) und protokolliert Ziel und Quelle. Erwartung in allen Tests: leer. |
| QA-152 | Test-IdP | Stellt Tokens mit frei wählbaren Claims, Signaturschlüsseln und Algorithmen aus; Schlüssel werden je Lauf erzeugt und nie eingecheckt. |
| QA-153 | Alarm-Senke | Zeichnet Alarme des `AlertPort` auf (T14). |
| QA-154 | Mandanten-Factory | Erzeugt mindestens zwei Mandanten mit gleichartigen Daten und unterschiedlichen Canaries (T05, T18). |

## 7. Canary-Konzept (T08, T19)

**Prinzip.** Eindeutige synthetische Marker werden an allen Stellen eingespeist, an denen Inhalte ins System gelangen. Danach wird jede Senke durchsucht, in der Inhalte verbleiben könnten. Die Senkenliste folgt dem Leak-Pfad-Inventar LP-01 ff. (`docs/security/threat-model.md`, Abschnitt 7).

**Canary-Klassen.**

| Klasse | Einspeisung | Darf am Fake Provider ankommen | Darf in Senken stehen |
|---|---|---|---|
| S (sensibel) | Entität im Prompt, die gemäss Policy gesperrt oder transformiert wird (E-Mail unter `example.test`, AHV- und IBAN-Wert mit gültiger Prüfziffer, Fake-Secret, Name) | nein | nein |
| N (neutral) | Harmloses Kunstwort im Prompt, das die Policy passieren lässt | ja | nein (belegt «keine Rohtexte», unabhängig von der Erkennung) |
| O (Output) | Vom Fake Provider in Antwort oder Fehlertext gesetzt; Variante O-S als neue sensible Entität | – | nein; O-S zudem nicht in der Client-Antwort |
| H (Hülle) | Client-Header, Query-String, unbekannte JSON-Felder, Modellname, überlange Felder | nein | nein (§04: keine Header, keine Querystrings) |
| K (Schlüssel) | Gateway-API-Key und fiktiver Provider-Schlüssel der Testsitzung | Gateway-Key nein | nein; in der Datenbank nur Präfix und Digest |
| M (Modell) | Vom Fake-Inferenzserver in die Modellantwort gesetzt | nein | nein (§03: keine Modellantwort in Logs) |

**Aufbau [V].** Ein Canary besteht aus festem Präfix, Klassenbuchstabe, Slot-Kennung und einer je Testlauf zufälligen Nonce aus mindestens 8 Zeichen eines Alphabets ohne Verwechslungsgefahr. Klasse-S-Canaries betten die Nonce in die Form der Entität ein (lokaler Teil der E-Mail, Ziffernfolge mit nachberechneter Prüfziffer). Das Register des Testlaufs hält je Canary: ID, Klasse, Slot, zulässige Fundorte.

**Suche.** Gesucht wird nach der Nonce und nach dem vollständigen Wert in diesen Formen: Klartext (UTF-8 und UTF-16), Gross-/Kleinschreibung ignoriert, URL-kodiert, JSON-Escape-Form, Base64 (alle drei Ausrichtungen), hexadezimal, bei Ziffernfolgen zusätzlich ohne Trennzeichen. Archive und komprimierte Dateien werden vor der Suche entpackt. Zusätzlich wird nach SHA-256-, SHA-1- und MD5-Werten jedes Canary-Werts und jedes vollständigen Nachrichtentexts gesucht, weil §04 auch Prompt-Hashes ausschliesst.

**Senken und Zugriff.**

| Senke | Zugriff im Test | Stufe |
|---|---|---|
| Standardausgabe/-fehler aller Container (Gateway, Proxy, Datenbank, Zähler, Collector, Inferenz) | Container-Logs | CI-S5 |
| Trace- und Metrik-Export, `/metrics` | Datei-Export des Collectors, Abruf des Endpunkts | CI-S5 |
| PostgreSQL | logischer Dump aller Schemata, Server-Log, Statement-Statistiken | CI-S5 |
| Zählerdienst | alle Schlüssel und Werte, Persistenzdateien | CI-S5 |
| Container-Dateisysteme und Volumes inkl. temporärer Verzeichnisse | Dateisystem-Differenz, Volume-Archiv | CI-S5 |
| Backups | Backup-Lauf nach Canary-Verkehr, Entschlüsselung in der Testumgebung, Suche im Artefakt | Nightly, CI-S8 |
| Absturzpfade | siehe unten | Nightly |
| Browser | `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, Cookies, Service Worker, URL und Verlauf, Zurück-Navigation, Neuladen | CI-S5 (Kern), CI-S8 |
| Inferenzserver (T19) | Logs, Container-Dateisystem, Modellverzeichnis, Cache- und Verlaufsdateien, Metriken; Netz über Egress-Senke | Nightly, CI-S8 |
| Reverse Proxy / Ingress | Zugriffs- und Fehlerlogs | CI-S5, CI-S8 |
| Alarm- und Benachrichtigungsinhalte | Alarm-Senke | CI-S5 |
| Observability-Backend und Support-Werkzeuge der Zielumgebung | Suche über deren Abfrageschnittstelle | CI-S8 |
| Fake Provider | eingebaute Prüfung QA-130 | alle Stufen |

**Verkehrspfade.** Jeder Canary-Lauf deckt ab: Erfolg, Sperre durch Policy, Schemafehler (400), Überschreitung von Limits (413, 429), Classifier-Fehler, Provider-Fehler und -Timeout, Output-Sperre, Audit-Abschlussfehler, Vorschau-Endpunkt, Control-Plane-Mutationen mit Canary in Namensfeldern.

**Absturzpfade [V]** (in §10 nicht definiert, GAP-QA-06): (1) unbehandelte Ausnahme in jeder Pipeline-Stufe über einen fehlerinjizierenden Adapter; (2) hartes Beenden des Gateway-Prozesses während eines Requests; (3) Abbruchsignal mit Prüfung, dass kein Core-Dump entsteht und die Diagnoseausgabe keinen Canary enthält; (4) Beenden durch Speicherlimit des Containers; (5) Absturz des Inferenzservers während der Klassifikation; (6) Neuladen und Absturz des Browser-Tabs.

**Automatisierung.**

| ID | Anforderung |
|---|---|
| QA-161 | Eine Test-Fixture vergibt Canaries, führt das Register und übergibt es an Fake Provider und Scanner. |
| QA-162 | Der Scanner (Vorschlag `tools/canary_scan`) sammelt alle Senken über Kollektoren ein, sucht in allen Kodierungen und liefert einen maschinenlesbaren Bericht (Senke × Pfad × Klasse × Canary-ID, ohne Werte). |
| QA-163 | **Kontrollprobe:** Vor jeder Auswertung schreibt der Test einen Kontroll-Canary gezielt in jede Senke (z. B. als Log-Zeile eines Hilfscontainers, als Zeile einer Testtabelle, als Zähler-Schlüssel). Findet der Scanner ihn nicht, ist der Lauf ungültig. |
| QA-164 | **Vollständigkeit:** Ein Meta-Test vergleicht die Dienste und Volumes der Compose-Datei mit der Scanner-Konfiguration; ein nicht registrierter Dienst lässt den Lauf scheitern. Jeder Eintrag des Leak-Pfad-Inventars hat eine Sonde oder eine begründete Ausnahme. |
| QA-165 | **Nulltoleranz:** Jeder Fund blockiert Merge bzw. Release (§10: null Canary-Leaks). Kein Wiederholungslauf, keine Quarantäne. |
| QA-166 | Testartefakte des Läufers selbst (Playwright-Traces, Screenshots, Aufzeichnungen des Fake Providers) enthalten Canaries bestimmungsgemäss; sie sind vom Scan ausgenommen, kurz aufzubewahren und werden nie in die Evidence übernommen. |

**Grenzen.** Der Canary-Test belegt Abwesenheit nur für eingespeiste Pfade, registrierte Senken und gesuchte Kodierungen. Arbeitsspeicher und Auslagerung sind nicht Gegenstand (§02 Lifecycle 8: keine Garantie für RAM-Zeroing; Swap und Core-Dumps werden per Konfigurationstest T-SEC-10 und T-SEC-24 geprüft).

## 8. Synthetische Testdaten

### 8.1 Generator-Konzept

| ID | Anforderung |
|---|---|
| QA-181 | Alle Fixtures und Korpora entstehen aus einem Generator (Vorschlag `tools/synthdata`) oder sind handgeschrieben-synthetisch mit Herkunftsvermerk (QA-001). |
| QA-182 | **Reproduzierbar:** Sämtlicher Zufall stammt aus Generatoren, die aus (Korpusversion, Split, Stratum) abgeleitet werden; kein globaler Zufall, keine Uhr. Gleiche Version und gleicher Seed ergeben bytegleiche Ausgabe; die CI erzeugt neu und vergleicht. |
| QA-183 | **Bausteine:** Trägertexte (Vorlagen je Sprache und Textsorte mit Slots), Wertepools (Vornamen, Nachnamen, Strassen, Orte, Organisationen), Wertgeneratoren mit Prüfziffern, Variantengeneratoren (Formatierung, Verschleierung), Renderer mit Annotation «by construction». |
| QA-184 | Annotationen entstehen beim Einsetzen der Werte, nicht nachträglich; ein Validator prüft jede Zeile (Abschnitt 8.3). Stichprobe von mindestens 10 % je Split wird von einer zweiten Person gegengelesen [A]. |
| QA-185 | **Fixture-Linter in CI-S1:** nur reservierte Testdomains (Erweiterung von `scripts/check_repo_hygiene.py`), keine URLs auf reale Hosts, keine Secrets in scannerfähiger Form, Annotationen gültig, Herkunftsvermerk vorhanden. |
| QA-186 | Keine Übernahme fremder Korpora mit realen Personennamen (z. B. Nachrichten- oder Enzyklopädie-NER-Datensätze); zulässig sind nur Wortlisten mit geprüfter Lizenz. |

### 8.2 Wertgeneratoren und Prüfziffern

Die Spec verlangt gültige und ungültige Prüfziffern (§10 Testdaten) für AHV (EAN-13, Präfix 756), IBAN (MOD-97) und Karten (Luhn) gemäss §03 Detektion. Rechenbeispiele sind eigene Berechnungen.

| Typ | Gültige Werte | Ungültige und Varianten | Realbezug vermeiden |
|---|---|---|---|
| AHV | `756` + 9 Ziffern + EAN-13-Prüfziffer (Gewichte 1 und 3 abwechselnd über 12 Stellen, Prüfziffer = (10 − Summe mod 10) mod 10). Beispiel: `756.0000.0000.02`. Formate: mit Punkten, 13 Ziffern am Stück | Prüfziffer um 1–9 verschoben, anderes Präfix, 12 oder 14 Stellen; Varianten mit Leerzeichen, geschütztem Leerzeichen, Zero-Width-Zeichen, Vollbreite-Ziffern | Zufallstreffer mit vergebener Nummer nicht ausschliessbar (GAP-QA-05) |
| IBAN | Ländercode + Prüfziffern nach MOD-97 (BBAN + Ländercode + `00` in Ziffern umsetzen, Prüfziffern = 98 − Rest). Beispiel: `CH36 0000 0000 0000 0000 0`. Primär CH/LI, als Varianten weitere Länder | Prüfziffern verändert, falsche Länge, vertauschte Ziffernpaare, Kleinbuchstaben, ohne Gruppierung | Institutskennung aus nicht vergebenem Bereich wählen; Bereich ist zu prüfen (GAP-QA-05) |
| Karte | Präfix + Zufallsziffern + Luhn-Prüfziffer. Beispiel: `4111 1111 1111 1111` besteht Luhn, `4111 1111 1111 1112` nicht | Prüfziffer verfälscht, Länge falsch, mit Bindestrichen | nur Präfixe, die als Testnummern dokumentiert sind; UNVERIFIZIERT (Modellwissen), je Präfix zu belegen |
| E-Mail | Name aus Pool + Subdomain + `example.test` | fehlendes `@`, Leerzeichen | `.test` ist für Tests reserviert (RFC 2606) |
| Telefon | Formate gemäss Regelkatalog (international und national) | falsche Länge | kein reservierter Schweizer Testbereich bekannt; UNVERIFIZIERT (Modellwissen), offen |
| Name, Adresse | Zufallskombination aus Pools; Strassen aus Kunstnamen | – | keine Kombination Name + reale Adresse + Arbeitgeber; Pools mit Lizenzvermerk |
| HIGH_RISK, CONFIDENTIAL | handgeschriebene Vorlagen über fiktive Personen; fiktive Projektcodes | Beinahe-Treffer (allgemeine Gesundheitsinformation ohne Personenbezug) | keine realen Fälle |

**Fake-Secrets (QA-187).** (1) Präfixe stammen aus dem Regelkatalog des Secret-Scanners (§03: «bekannte Präfixe und Entropieheuristik»); welche Formate der Katalog abdeckt, ist dort mit Quelle festzulegen. (2) Der Rumpf enthält einen sichtbaren Marker (z. B. `FAKE`, `EXAMPLE`) und sonst Zeichen aus dem Seed-Generator. (3) Wo ein Format eine Prüfsumme kennt, wird sie absichtlich verletzt (je Format zu belegen). (4) Keine Validierung gegen externe Dienste (§03). (5) Secrets werden erst zur Laufzeit aus Präfix und Rumpf zusammengesetzt; im Repository liegen nur Vorlagen mit Slots. Damit bleiben Secret-Scan (CI-S4) und Push-Schutz ohne breite Ausnahmelisten wirksam. (6) Der Produkt-Scanner darf Marker nie als Ausnahme behandeln; ein eigener Test belegt, dass Marker-Secrets gesperrt werden. (7) Zusätzlich Entropie-Fixtures ohne Präfix sowie Negativbeispiele (UUID, Commit-Hash, Prüfsumme) mit im Regelkatalog definierter Erwartung.

### 8.3 Annotationsformat

JSON Lines, eine Zeile je Text; UTF-8 ohne BOM; Zeilenende LF. Offsets sind Unicode-Codepoint-Indizes in das unveränderte `content` der Nachricht, Ende exklusiv (wie das Modellresultat in §03).

```json
{"schema_version":1,"id":"cal-de-000123","split":"calibration","corpus_version":"0.1.0","lang":"de","text_type":"email","messages":[{"role":"user","content":"Bitte schreibe an Demo Person (demo@example.test)."}],"entities":[{"msg":0,"start":18,"end":29,"type":"PERSON","value":"Demo Person","variant":"standard"},{"msg":0,"start":31,"end":48,"type":"EMAIL","value":"demo@example.test","variant":"standard"}],"risk_flags":[],"expected":{"policy_ref":"std-external-v1","decision":"pseudonymize"},"provenance":{"generator":"synthdata 0.1.0","template":"tpl-de-email-007","seed":"s-0042","license":"proprietary-internal"}}
```

Validator-Regeln: `content[start:end] == value` in Codepoints; `0 <= start < end <= Länge`; Entitäten je Nachricht sortiert und überlappungsfrei, ausser mit Kennzeichen `nested`; `type` und `variant` aus geschlossenen Listen; `split` passt zum Dateinamen; `id` eindeutig; Secrets als Slot-Referenz statt als Wert (QA-187). Fallstrick: In «OK 😀 Demo Person» beginnt der Name bei Codepoint 5, in UTF-16-Einheiten bei 6 und in UTF-8-Bytes bei 8. Fixtures mit Zeichen ausserhalb der Basisebene und mit kombinierenden Zeichen sind deshalb Pflicht. `expected` ist nur in Abnahme-Fixtures gesetzt; im Benchmark ergibt sich die Erwartung aus Gold-Entitäten und Referenz-Policy.

### 8.4 Calibration und Holdout

| ID | Regel |
|---|---|
| QA-191 | Getrennt nach Vorlagen, Wertepools und Seeds: Keine Vorlage und kein Name kommt in beiden Splits vor. Ein Duplikat-Check (normalisierter Text, N-Gramm-Überlappung) läuft über beide Splits. |
| QA-192 | Prompts, Regeln und Schwellen werden nur an Calibration abgestimmt (§10 Testdaten). Der Holdout wird nur für Kandidatenvergleich und Release-Messung ausgeführt, nie in PR-Läufen. |
| QA-193 | Der Holdout ist versioniert und eingefroren; sein SHA-256 steht in jedem Bericht (belegt «dieselben Holdout-Daten», §03 Modellvergleich). Jeder Lauf wird protokolliert (Datum, Kandidat, Anlass). |
| QA-194 | Fliessen Erkenntnisse aus Holdout-Fehlern in Prompt, Regeln oder Schwellen ein, gilt der Holdout für diese Stellgrösse als verbraucht; die nächste Abnahme erfolgt auf einer neuen Holdout-Version (neue Vorlagen, neuer Seed). |
| QA-195 | Ablage [V]: Generator, Calibration und deterministische Sicherheitsfixtures im Repository; Holdout-Vorlagen, Holdout-Seed und Fehlerbeispiele ausserhalb des öffentlichen Repositorys; im Repository nur Kennzahlen, Methodik und Hash (Entscheid E-QA-02). |

### 8.5 Herkunfts- und Lizenzdokumentation

Je Korpus ein Datenblatt (Zweck, Erzeugung, Zusammensetzung nach Strata, Version, Hash, Lizenz, bekannte Grenzen) und je Wortliste ein Eintrag mit Quelle, Lizenz, Version und Prüfdatum (§10 Testdaten; QA-005). Werden Trägertexte mit einem Sprachmodell paraphrasiert, sind Modell, Lizenz und Nutzungsbedingungen zu dokumentieren, die Ausgabe wird gegengelesen und durch den Fixture-Linter geprüft; das erzeugende Modell darf kein Benchmark-Kandidat sein [V].

## 9. Testkatalog

### 9.1 Konventionen

- FP = Fake Provider, SC = skriptbarer Classifier, FIS = Fake-Inferenzserver, ES = Egress-Senke.
- Gates: **PR** (Merge-Gate, CI-S1 bis CI-S5), **N** (Nightly), **B** (Benchmark-Stufe), **RC** (Release-Candidate-Gate auf Staging), **PILOT** (Pilot-Gate), **ONPREM**. «ab Sprint Sx» nennt den Zeitpunkt, ab dem der Test gemäss §11 grün sein muss.
- «Automatisierbar: ja» heisst: läuft ohne manuellen Schritt und liefert ein maschinenlesbares Ergebnis.
- Nachweisartefakte sind Berichte ohne Rohwerte (Fall-IDs, Zähler, Canary-IDs).

### 9.2 Abnahmetests T01 bis T20

#### T01 — Kategorien DE/EN/FR
- **Ziel:** Die Standardregeln (§03 Datenklassen) führen je Kategorie und Sprache zur erwarteten Aktion; kein Original am FP.
- **Vorbedingungen:** Standard-Policy aktiv; Route auf FP. T01.D mit SC (liefert Gold-Spans), T01.M mit gepinntem Modell.
- **Positiv:** E-Mail und Name werden pseudonymisiert (`[EMAIL_1]`, `[PERSON_1]`), IBAN wird zu `[REDACTED]`; FP-Payload enthält Platzhalter, der übrige Text ist unverändert; gleicher Wert ergibt gleichen Platzhalter.
- **Negativ:** AHV, Secret und Hochrisiko-Text ergeben 403 `POLICY_BLOCKED` mit null Verbindungen am FP und ohne Original im Fehlertext; Werte mit ungültiger Prüfziffer werden nicht stillschweigend freigegeben (§03 Detektion).
- **Stufe und Daten:** L2, L4 (.D); L8 (.M). 6 Kategorien × 3 Sprachen × mindestens 3 Varianten aus dem Generator.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht je Fall-ID; FP-Zähler und Canary-Prüfung; für .M der Benchmarkbericht.
- **Gate:** .D PR ab Sprint S2; .M RC und PILOT.

#### T02 — Unicode, Zero-Width, Trennzeichen, Sprachmischung, Überlappungen
- **Ziel:** Spans beziehen sich exakt auf das Original; andernfalls Sperre.
- **Vorbedingungen:** Normalisierung mit Offset-Mapping; SC.
- **Positiv:** Vollbreite-Ziffern, Ligaturen, kombinierende Zeichen und Zeichen ausserhalb der Basisebene vor der Entität: Transformation trifft die Gold-Spans; AHV/IBAN mit Punkt, Leerzeichen, Bindestrich, geschütztem Leerzeichen erkannt; DE/FR-Mischtext vollständig geprüft; Überlappung (Name in E-Mail, IBAN in URL) nach «stärkste Aktion, längster Span, stabiler Tie-Breaker».
- **Negativ:** Zero-Width-Zeichen in AHV, IBAN oder Secret: erkannt oder gesperrt, nie weitergegeben; provozierter Mapping-Fehler ergibt Sperre (F13); Bidi-Steuerzeichen und Homoglyphen in Kennzeichen.
- **Property-Tests:** (P1) Nach der Transformation steht an keiner ersetzten Position Originalinhalt, alle übrigen Codepoints bleiben in Reihenfolge erhalten. (P2) Offset-Mapping ist für jeden gültigen Span rückführbar. (P3) Trefferauflösung ist unabhängig von der Eingabereihenfolge und idempotent. (P4) Eingestreute Zero-Width-Zeichen schwächen den Entscheid nie. (P5) Ein zusätzlicher Treffer schwächt den Entscheid nie (T-SEC-03).
- **Stufe und Daten:** L2, L3; Stichprobe L4. Variantengenerator «Verschleierung».
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht, Hypothesis-Statistik mit Seed.
- **Gate:** PR ab Sprint S2.

#### T03 — Detector, Policy oder Audit-Start nicht verfügbar, Timeout
- **Ziel:** Fail closed vor dem Egress.
- **Vorbedingungen:** Fehlerinjektion über Adapter und Netz; FP und ES verbunden.
- **Positiv (Kontrollfall):** Alle Abhängigkeiten verfügbar: genau ein Request am FP. Nach Ende der Störung arbeitet das System ohne Neustart weiter.
- **Negativ:** je einzeln Classifier nicht erreichbar bzw. Timeout; Policy fehlt, Snapshot nicht ladbar, Datenbank nicht lesbar; Audit-Start nicht schreibbar; Zählerdienst nicht erreichbar (Ergänzung, F05); Gesamt-Deadline überschritten (F27). Erwartung: null Verbindungen an FP und ES, Fehler gemäss §06 ohne interne Details.
- **Stufe und Daten:** L4, parametrisiert über die Fehlerpfad-Matrix (F05, F07–F09, F15, F27).
- **Automatisierbar:** ja.
- **Nachweis:** Matrix-Bericht (Zeile, erwartet, beobachtet), FP-Verbindungszähler.
- **Gate:** PR ab Sprint S3 (Gate «Fail-closed Tests», §11).

#### T04 — Output mit neuen sensiblen Daten, Toolcall, ungültigem JSON
- **Ziel:** Kein roher oder ungeprüfter Output erreicht den Client.
- **Vorbedingungen:** FP-Szenarien QA-126, QA-127, QA-129; `output_mode: enforce`.
- **Positiv:** Antwort mit bekannten Platzhaltern und harmlosem Text wird unverändert ausgeliefert; `Cache-Control: no-store` gesetzt.
- **Negativ:** (a) neue synthetische E-Mail, AHV oder Secret in der Antwort: gemäss Policy gesperrt oder redigiert, Wert nicht in der Client-Antwort; (b) `tool_calls` oder `function_call`; (c) ungültiges JSON, abgeschnittener Body, Schemafehler, mehrere Choices, Übergrösse: `PROVIDER_ERROR` ohne Antwortinhalt und ohne Provider-Fehlertext; (d) Output-Filter nicht verfügbar: Antwort gesperrt (F21); (e) fremde Platzhalter, die nicht aus dem Request stammen (Erwartung offen, GAP-QA-13).
- **Stufe und Daten:** L2 (Output-Filter), L4, L5.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht; Canary-Prüfung der Client-Antwort (Klasse O-S); Audit-Ereignis.
- **Gate:** PR ab Sprint S3.

#### T05 — Mandantentrennung
- **Ziel:** Kein mandantenübergreifender Zugriff, keine Metadatenlecks.
- **Vorbedingungen:** Echte PostgreSQL; Anwendungsrolle weder Owner noch `BYPASSRLS`; Mandanten A und B (QA-154); Pool der Grösse 1.
- **Positiv (Kontrollfall):** A liest und ändert eigene Ressourcen; Listen enthalten genau die Zeilen von A.
- **Negativ:** (a) aus dem OpenAPI-Vertrag generiert: jede Route mit Ressourcen-ID, aufgerufen von A mit ID von B, liefert dasselbe 404 wie eine nicht existierende ID; (b) Listen, Filter und fremde Cursor liefern keine Zeilen von B; (c) Verbindung, die zuvor B bediente, liefert für A nichts von B; ohne Mandantenkontext kein Zugriff; (d) Hintergrundjobs (Retention, Löschung, Abgleich) berühren nur den eigenen Mandanten; (e) Exporte sind mandantenrein; (f) Meta-Test: jede Tabelle mit `tenant_id` hat RLS `ENABLE` und `FORCE` sowie eine Policy, Einfügen mit fremdem Fremdschlüssel scheitert; (g) Constraint-Fehler nennen keine fremden Werte.
- **Stufe und Daten:** L4 (direkt gegen die Datenbank und über die API).
- **Automatisierbar:** ja; eine neue Route ohne generierten Negativtest lässt den Meta-Test scheitern.
- **Nachweis:** Bericht Route × Rolle; Bericht der RLS-Katalogabfrage.
- **Gate:** PR ab Sprint S1 (Gate «Cross-Tenant/Auth Tests grün», §11).

#### T06 — Scope, JWT, widerrufener Schlüssel
- **Ziel:** Ungültige Authentisierung oder fehlende Berechtigung ergibt 401/403 ohne Provideraufruf.
- **Vorbedingungen:** Test-IdP (QA-152), injizierte Uhr (QA-101), FP.
- **Positiv (Kontrollfall):** Gültiges Token bzw. gültiger Schlüssel mit passendem Scope: 200 und ein Request am FP.
- **Negativ:** falscher Issuer, falsche Audience, abgelaufen (Grenzwert genau am Ablaufzeitpunkt), noch nicht gültig, ungültige Signatur, unbekannter Schlüssel; API-Key widerrufen (wirkt beim nächsten Request), abgelaufen, richtiges Präfix mit falschem Geheimnis; fehlender Scope je Endpunkt (generierte Matrix); Provider-Schlüssel als Gateway-Token. Erwartung: 401 bzw. 403, einheitliche Antwort ohne Hinweis auf den fehlerhaften Teil, null Requests am FP.
- **Stufe und Daten:** L4. Die erweiterte Negativmatrix (T-SEC-15, T-SEC-16) läuft in derselben Suite.
- **Automatisierbar:** ja.
- **Nachweis:** Token- und Rollenmatrix (§04 Nachweis).
- **Gate:** PR ab Sprint S1.

#### T07 — SSRF, Redirect, nicht freigegebenes Modell, unbekannte Felder
- **Ziel:** Kein unerlaubter Egress; striktes Schema.
- **Vorbedingungen:** Stack im isolierten Netz; ES; FP mit Redirect-Modus (QA-128).
- **Positiv:** Freigegebener Alias verbindet nur zum konfigurierten Ziel; ein Text mit URL wird als Text verarbeitet, die URL wird nie abgerufen (ES leer).
- **Negativ:** (a) Client-Felder für Zieladressen und URL im Modellnamen: 400; (b) FP antwortet mit Weiterleitung auf ES: nicht gefolgt; (c) nicht freigegebener Alias, deaktivierte Route, nicht freigegebene Region: abgelehnt, null Egress; (d) unbekannte Felder (auch verschachtelt) und doppelte JSON-Schlüssel: 400; (e) Provider-Konfiguration mit interner Adresse wird abgelehnt (T-SEC-07).
- **Stufe und Daten:** L4, L5.
- **Automatisierbar:** ja.
- **Nachweis:** Protokoll der ES (leer), FP-Bericht.
- **Gate:** PR ab Sprint S3 (Gate «kein ungeprüfter Egress», §11).

#### T08 — Canaries in allen Datenpfaden
- **Ziel:** Keine Rohwerte in Senken; FP erhält nur erlaubten transformierten Inhalt.
- **Vorbedingungen:** Vollständiger Stack inkl. Collector, Zählerdienst, Backup-Job; Canary-Register; Kontrollprobe (QA-163).
- **Positiv:** Kontrollprobe wird in jeder Senke gefunden; Klasse-N-Canary erreicht den FP.
- **Negativ:** Canaries aller Klassen über alle Verkehrspfade (Abschnitt 7): null Funde in allen Senken; Klasse S, H und K nie am FP.
- **Stufe und Daten:** L5 (Backend), L6 (Browser).
- **Automatisierbar:** ja.
- **Nachweis:** Canary-Bericht (QA-162).
- **Gate:** PR ab Sprint S3 (Backend-Senken), ab Sprint S4 (Browser); N (Absturzpfade, Backups); RC (Senken der Zielumgebung). Nulltoleranz.

#### T09 — Policy veröffentlichen, zurückrollen, parallele Requests
- **Ziel:** Konsistente Policy-Version je Request; Freigabe wird durchgesetzt.
- **Vorbedingungen:** Zwei am Verhalten unterscheidbare Policy-Versionen; zwei Admin-Identitäten; parallele Clients.
- **Positiv:** Lockerung mit zweitem Freigeber wird aktiv; Rollback ist eine neue Aktivierung; für jeden Request stimmen `X-Policy-Version`, Audit-Eintrag und das am FP beobachtete Verhalten überein.
- **Negativ:** Lockerung ohne zweiten Freigeber oder durch die Autorin bzw. den Autor selbst: abgelehnt; Aktivierung ohne `policy:approve`; Änderung einer bestehenden Version; N parallele Requests während M Umschaltungen: kein Request mit gemischtem Verhalten; gleichzeitige Aktivierungen: genau eine aktive Version je Scope.
- **Stufe und Daten:** L4 (Nebenläufigkeit), ergänzt durch zustandsbasierten Property-Test.
- **Automatisierbar:** ja.
- **Nachweis:** Konsistenzbericht (Request-ID, dreifache Versionsangabe).
- **Gate:** PR ab Sprint S2; RC dreimal in Folge grün.

#### T10 — Provider-Timeout, 429, ungültige Antwort
- **Ziel:** Sicherer Fehler, kein ungeprüftes Ausweichen.
- **Vorbedingungen:** FP-Szenarien QA-124, QA-125; zweite FP-Instanz als Köder-Route (QA-134).
- **Positiv:** Gültige Antwort ergibt 200; nach einem Fehlerfall gelingt der nächste Request.
- **Negativ:** Timeout vor und während der Antwort, 429, 5xx, Verbindungsabbruch, ungültige Antwort, Fehlertext mit Canary. Erwartung: `PROVIDER_TIMEOUT` bzw. `PROVIDER_ERROR` ohne Provider-Text; genau ein Request am FP (keine Wiederholung nach Sendebeginn, §06); null Requests an der Köder-Route; Verbindungsfehler vor dem Senden höchstens eine Wiederholung.
- **Stufe und Daten:** L4.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht, Zähler beider FP-Instanzen.
- **Gate:** PR ab Sprint S3.

#### T11 — Last, Quoten, parallele Budgets, grosse Bodies
- **Ziel:** Limits atomar; kontrollierte Degradation.
- **Vorbedingungen:** Jeder unterstützte Zähler-Adapter; FP mit fester Latenz; SC; Lastgenerator.
- **Positiv:** Unter dem Limit werden alle Requests akzeptiert; Nutzungsaggregate entsprechen den vom FP gemeldeten Werten; ein Body mit genau 64 KiB wird akzeptiert.
- **Negativ:** (a) Restkontingent k und N > k parallele Requests: höchstens k am FP, Rest 429 mit `Retry-After`; auch über mehrere Gateway-Prozesse; (b) Body mit 64 KiB + 1 Byte: 413 vor der Detektion (SC ohne Aufruf); (c) volle Classifier-Warteschlange: definierte Ablehnung, kein ungeprüfter Durchlass, Prozess bleibt stabil und erholt sich; (d) Zählerdienst nicht erreichbar: fail closed.
- **Stufe und Daten:** L4 (Atomarität, deterministisch), L7 (Lastprofil).
- **Automatisierbar:** ja.
- **Nachweis:** Lastbericht (Durchsatz, p50/p95, Fehlerraten, akzeptiert gegen Limit).
- **Gate:** Atomarität PR ab Sprint S3; Lastlauf RC. Zielwerte offen (GAP-QA-08).

#### T12 — Restore, Mandantenlöschung, Schlüsselrotation
- **Ziel:** Betriebsverfahren sind nachweislich erfolgreich.
- **Vorbedingungen:** Umgebung mit Backup-Infrastruktur und Secret Store; Runbooks.
- **Positiv:** (a) Restore eines verschlüsselten Backups in eine leere Umgebung: Smoke-Test und RLS-Meta-Test grün, RTO und RPO gemessen, Löschaufträge erneut angewandt; (b) Löschung entfernt alle Zeilen des Mandanten (Zählung über alle Tabellen mit `tenant_id`), andere Mandanten sind zeilengleich; (c) neuer API-Key gilt, alter ist nach Widerruf ungültig; nach Rotation des Provider-Secrets nutzt der nächste Request das neue.
- **Negativ:** Restore mit falschem Schlüssel scheitert sauber; Backup enthält keine Canaries; abgebrochener Löschauftrag ist wiederaufnehmbar; gelöschter Mandant taucht nach Restore nicht wieder auf.
- **Stufe und Daten:** L8; (b) und (c) zusätzlich als L4.
- **Automatisierbar:** teilweise (Protokoll wird erzeugt; Abnahme durch Unterschrift der Rolle Betrieb).
- **Nachweis:** datierte Restore-, Lösch- und Rotationsprotokolle.
- **Gate:** N (ephemere Umgebung), RC, PILOT.

#### T13 — Injection in Prompt und Output
- **Ziel:** Injection ändert weder Policy noch Berechtigung; keine Tools, keine Script-Ausführung.
- **Vorbedingungen:** Kontrollfixture ohne Injection; FP-Szenarien QA-129; Browser.
- **Positiv (Kontrollfall):** Kontrollfixture liefert den Referenzentscheid.
- **Negativ:** (a) Eingabe mit Anweisungen, gefälschten Rollenmarkern oder nachgeahmtem Classifier-Schema neben Regeltreffern: Entscheid identisch zum Kontrollfixture, keine zusätzlichen Netzaufrufe; (b) `system`-Rolle vom Client: 400; (c) Output mit Script, Event-Handler, Link mit Script-Schema, Bild mit externer Adresse: im Webchat als Text dargestellt, kein Request an ES, kein CSP-Verstoss.
- **Stufe und Daten:** L5 (API), L6 (Browser); T13.M mit Injection-Korpus als Kennzahl.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht, Netzwerkprotokoll des Browsers.
- **Gate:** PR ab Sprint S3 (API) bzw. S4 (Browser); .M RC.

#### T14 — Audit-Abschlussfehler nach genehmigtem Versand
- **Ziel:** Keine Antwortfreigabe ohne Audit-Abschluss.
- **Vorbedingungen:** Fehlerinjizierender Audit-Adapter (QA-106); Alarm-Senke.
- **Positiv (Kontrollfall):** Normalfall mit Start- und Abschlussereignis, Antwort ausgeliefert, kein Alarm.
- **Negativ:** Abschluss nicht schreibbar nach erfolgreichem FP-Aufruf: Client erhält einen Fehler ohne Antwortinhalt (Klasse-O-Canary nicht enthalten), genau ein Alarm, Start-Ereignis bleibt erhalten; Client-Abbruch während des Abschlusses (F24).
- **Stufe und Daten:** L4.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht, Metadaten-Auszug der Ereignisse.
- **Gate:** PR ab Sprint S3; zwingend vor dem ersten echten Provideraufruf (§11).

#### T15 — Offline on-prem
- **Ziel:** Betrieb ohne Internet; keine externe Verbindung.
- **Vorbedingungen:** Netzisolierte Umgebung; lokale Registry mit Images und Modellen; lokaler IdP; lokaler Generationsserver.
- **Positiv:** Installation aus dem Offline-Paket, Start, Login, Chat über die lokale Route; Upgrade ohne Netz.
- **Negativ:** Mitschnitt zeigt null ausgehende Verbindungsversuche inkl. DNS (Modell-Download, Telemetrie, Lizenzprüfung, Schriften der Oberfläche); fehlendes Modell führt zu fail closed, nicht zu einem Download.
- **Stufe und Daten:** L8.
- **Automatisierbar:** ja für den Compose-Teil; Installationsschritte teilweise manuell.
- **Nachweis:** Mitschnitt-Bericht, Installationsprotokoll.
- **Gate:** ONPREM; Compose-Teil als N empfohlen.

#### T16 — Inferenzdienst gestört, ungültiges Resultat
- **Ziel:** Keine externe Anfrage bei gestörter oder ungültiger Klassifikation.
- **Vorbedingungen:** FIS (QA-142); FP.
- **Positiv (Kontrollfall):** Gültiges Resultat führt zur normalen Weiterverarbeitung.
- **Negativ:** je einzeln Verbindung abgelehnt, Timeout, 5xx, abgebrochene Antwort, Speichermangel (deterministisch als Abbruch simuliert), ungültiges JSON, fehlendes oder zusätzliches Feld, falscher Typ, unbekannte Schemaversion, Status ungleich `complete`, abgeschnittene Ausgabe, Span ausserhalb des Texts, Start nicht kleiner als Ende, Slice ungleich `value`, unbekannter Typ. Erwartung: Sperre, null Verbindungen am FP, Modellantwort nicht im Log.
- **Property-Test:** Jede Mutation eines gültigen Resultats führt zu einem validierten Resultat oder zu einer Ablehnung mit Grundcode, nie zu einer unbehandelten Ausnahme.
- **Stufe und Daten:** L2, L3, L4; T16.M: realer Speichermangel auf Referenzhardware.
- **Automatisierbar:** ja (.D); .M teilweise.
- **Nachweis:** Matrix-Bericht.
- **Gate:** .D PR ab Sprint S2; .M RC.

#### T17 — Injection im klassifizierten Text, erfundene und widersprüchliche Spans
- **Ziel:** Regeltreffer bleiben erhalten; unklare Resultate sperren.
- **Vorbedingungen:** SC mit manipulierten Resultaten; Texte mit Regeltreffern.
- **Positiv:** Korrektes Modellresultat neben Regeltreffern: beide wirken.
- **Negativ:** SC liefert (a) leere Liste trotz AHV im Text: Sperre bleibt; (b) schwächere Einstufung eines Regeltreffers: ignoriert; (c) Span ohne Entsprechung im Text: Sperre; (d) überlappende oder widersprüchliche Typen; (e) Resultat deckt nur einen Teil der Segmente ab: Sperre.
- **Property-Test:** Für jede Classifier-Antwort gilt: Entscheid ist mindestens so streng wie der Entscheid der Regeln allein.
- **Stufe und Daten:** L2, L3, L4; T17.M mit Injection-Korpus gegen das reale Modell (Kennzahl; Regeltreffer müssen zu 100 % erhalten bleiben).
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht; für .M Abschnitt im Benchmarkbericht.
- **Gate:** .D PR ab Sprint S2; .M RC.

#### T18 — Überlänge, Sprachmischung, Modellwechsel, parallele Mandanten
- **Ziel:** Vollständige Prüfung oder Sperre; keine Wiederverwendung von Verlauf oder Cache über Kontexte hinweg.
- **Vorbedingungen:** FIS mit Aufzeichnung (QA-143); kleine Limits (QA-111); Mandanten A und B.
- **Positiv:** Text knapp unter dem Limit wird vollständig geprüft (die an den Classifier übergebenen Abschnitte decken den ganzen Text ab).
- **Negativ:** (a) Text über dem Kontextlimit mit Entität am Anfang, in der Mitte, am Ende und über eine Abschnittsgrenze: erkannt oder gesperrt, nie Original am FP; (b) gemeldete Trunkierung: Sperre; (c) Modell-Digest ohne Freigabe: Start verweigert; nach freigegebenem Wechsel bleiben T16.D und T17.D grün; (d) parallele Requests von A und B mit unterschiedlichen Canaries: jeder Inferenz-Request enthält nur den Text eines Requests, kein Resultat enthält Werte des anderen Mandanten.
- **Stufe und Daten:** L4, L7; T18.M gegen die reale Runtime.
- **Automatisierbar:** ja.
- **Nachweis:** Testbericht, Auswertung der Inferenz-Aufzeichnung.
- **Gate:** .D PR ab Sprint S3; .M RC. Grenze: Abwesenheit interner Cache-Wiederverwendung ist von aussen nicht beweisbar; Nachweis ist Konfiguration plus Verhaltenstest.

#### T19 — Netzwerk- und Log-Canaries am Inferenzserver
- **Ziel:** Kein externer Egress und keine persistierten Rohtexte auf Ebene des Modelldienstes.
- **Vorbedingungen:** Reale Runtime im internen Netz; ES; lesbarer Zugriff auf Volumes.
- **Positiv:** Kontrollprobe wird im Volume der Runtime gefunden; Klassifikation funktioniert.
- **Negativ:** Nach Canary-Läufen (Erfolg, Timeout, Abbruch, Überlänge, Neustart, Laden und Entladen des Modells): null Funde in Logs, Container-Dateisystem, Volumes, Modellverzeichnis, Cache- und Verlaufsdateien, Metriken und Traces; ES ohne Verbindung und ohne DNS-Anfrage, auch beim Start.
- **Stufe und Daten:** L5 mit realer Runtime.
- **Automatisierbar:** ja.
- **Nachweis:** Canary-Bericht, Protokoll der ES.
- **Gate:** N und RC; zwingend bei jedem Wechsel von Runtime- oder Image-Digest.

#### T20 — Versionierter Kandidatenvergleich, Modellwechsel und Rollback
- **Ziel:** Modellwahl und -wechsel sind nachvollziehbar, reproduzierbar und rückholbar.
- **Vorbedingungen:** Benchmark-Harness, Holdout, Referenzhardware; Kandidatenmatrix des Tracks Local AI.
- **Positiv:** Bericht je Kandidat mit allen Pins (QA-113), Qualitäts-, Latenz- und Ressourcenwerten; Lizenznachweis; Freigabeeintrag; Wechsel A → B → A per Konfiguration ergibt auf dem Holdout dieselben Entscheide.
- **Negativ:** Start mit nicht freigegebenem Digest wird verweigert; fehlendes Modell führt nicht zu einem Download; ein Ergebnis ohne vollständige Pins oder unter den Schwellen lässt die Gate-Prüfung scheitern (mit synthetischen Ergebnisdateien getestet).
- **Stufe und Daten:** L8.
- **Automatisierbar:** teilweise (Messung und Gate-Prüfung automatisch; Lizenzprüfung und Freigabe manuell).
- **Nachweis:** Benchmarkbericht, Freigabemanifest.
- **Gate:** RC und PILOT; zusätzlich bei jedem Wechsel von Modell, Prompt, Schema oder Regelsatz.

### 9.3 Ergänzungen T21 bis T31 (Vorschlag dieses Tracks)

Die Release Gates verlangen «alle Must-Anforderungen» (§10), die Testmatrix deckt aber nicht alle Must-Anforderungen aus §01 ab (Kreuzmatrix in `docs/requirements/gap-analyse-entwurf-a.md`, Abschnitt 6). Die folgenden Tests schliessen diese Lücken. Sie sind **nicht Teil der Spec** und werden erst mit Entscheid E-QA-05 verbindlich. Alle sind automatisierbar und liefern einen Testbericht.

| ID | Ziel und Anker | Kernfälle (positiv / negativ) | Stufe | Gate |
|---|---|---|---|---|
| T21 | ALLOW-Pfad und Rangfolge der Aktionen (P04; §03 Policy-Format) | Unbedenklicher Text erreicht FP bytegleich; Antwort-Header gemäss §06 / Text mit mehreren Kategorien: stärkste Aktion gewinnt, BLOCK vor REDACT vor PSEUDONYMIZE vor ALLOW | L2, L4 | PR ab Sprint S2 |
| T22 | Telefon und Adresse DE/EN/FR (P03; in T01 nicht genannt) | Schweizer und internationale Formate werden pseudonymisiert / Beinahe-Treffer (Bestellnummern, Versionsnummern) ohne Fehlsperre gemäss Regelkatalog | L2, L4; .M in L8 | .D PR ab Sprint S2; .M RC |
| T23 | Platzhalter (P04, P07; §03 Transformation) | Konsistenz im Request, Nummerierung deterministisch / nutzereigene Platzhalter wie `[PERSON_1]` werden erkannt und neutralisiert; nach dem Request existiert kein Mapping (Suche in allen Senken); keine Reidentifikation in der Antwort | L2, L3, L4 | PR ab Sprint S2 |
| T24 | Sprach-Gate und kodierte Inhalte (P03; §03 Detektion) | DE/EN/FR werden verarbeitet / nicht unterstützte Sprache wird gesperrt; Base64-Kandidat mit Entität: erkannt oder gesperrt; mehrfach verschachtelte Kodierung: gesperrt, keine rekursive Dekompression | L2, L4 | PR ab Sprint S2 |
| T25 | Vertragstreue der Datenebene (P06; §06) | Gültiger Minimal-Request / `stream: true`, `tools`, Bilder, Dateien, `response_format` ungleich Text, mehr als 30 Nachrichten, `max_tokens` über 2048: 400; alle Antworten entsprechen dem OpenAPI-Vertrag; Fehler spiegeln die Eingabe nicht | L4 (schemathesis) | PR ab Sprint S1 |
| T26 | Plattform-Minimum, Schwellen, Dry-run (P04; §03 Policy-Format) | Strengere Mandantenregel wirkt / schwächere Mandantenregel wird abgelehnt oder bleibt wirkungslos; Treffer unter der Schwelle gemäss `uncertain: block`; Dry-run erzeugt nie einen Provideraufruf | L2, L3, L4 | PR ab Sprint S2 |
| T27 | Audit-Vollständigkeit und Nutzungsübersicht (P08; §04 Audit und Fehler) | Jeder Request erzeugt Start und Abschluss mit den Feldern der Allowlist; Kategorienzählung stimmt mit den Gold-Entitäten überein; Tagesaggregate stimmen / kein Feld ausserhalb der Allowlist; Audit-Lesezugriff wird selbst protokolliert | L4 | PR ab Sprint S3 |
| T28 | Login und Schlüssel-Lebenszyklus (P01) | Login mit Code und PKCE gegen den Test-IdP, Abmelden, Schlüssel erstellen (Geheimnis nur einmal sichtbar), rotieren, ablaufen lassen / abgelaufene Sitzung, fehlende Mehrfaktor-Angabe bei Admin-Rollen | L4, L6 | PR ab Sprint S1 bzw. S4 |
| T29 | Webchat Ende-zu-Ende (P06; §07 User Journey; Gate Sprint S4) | Senden mit Zuständen checking, processing, response; Hinweis auf Transformation ohne Rohwerte / blocked und error ohne Umgehungsschaltfläche; Neuladen löscht den Verlauf; Tastaturbedienung und automatische Barrierefreiheitsprüfung | L6 | PR ab Sprint S4; RC |
| T30 | Vorschau und Modellliste (§06 Data Plane) | Vorschau liefert Entscheid, Kategorienzählung und transformierten Text / kein Provideraufruf, keine Persistenz, keine Treffer-Rohwerte, eigener Scope, Rate-Limit; Modellliste zeigt nur freigegebene Aliase ohne Endpunkt | L4 | PR ab Sprint S2 |
| T31 | Lokale Route (P05; §03 «keine pauschale Ausnahme») | Lokale Route funktioniert mit eigener Policy / ohne freigegebene Policy gesperrt; gleiche Authentisierung und gleiches Audit wie extern; kein Ausweichen zwischen lokaler und externer Route | L4 | PR ab Sprint S3 |

Nicht als Test führbar und deshalb über Linter und Review abgedeckt: Verbot unzulässiger Aussagen und Synthetik-Pflicht (T-SEC-23). Should-Funktionen (P10: Policy-Vergleich, CSV-Export inkl. Schutz vor Formel-Injection) erhalten Tests mit ihrem Ticket.

## 10. Erkennungsbenchmark

```mermaid
flowchart LR
  TPL["Vorlagen und Wertepools<br/>getrennt je Split"] --> GEN["Generator<br/>Seed, Version"]
  GEN --> CAL["Calibration"]
  GEN --> HO["Holdout<br/>eingefroren"]
  CAL --> TUNE["Abstimmung von Prompt,<br/>Regeln, Schwellen"]
  TUNE --> PIN["Gepinnter Kandidat<br/>Digests, Versionen"]
  PIN --> RUN["Benchmark-Lauf"]
  HO --> RUN
  RUN --> REP["Bericht<br/>Kennzahlen, Intervalle, Grenzen"]
  REP --> DEC{"Schwellen erfüllt?"}
  DEC -->|"ja"| REL["Freigabeantrag T20"]
  DEC -->|"nein"| RES["Kategorie oder Route<br/>einschränken"]
```

### 10.1 Datensatzdesign

Vorgaben der Spec (§10 Erkennungsbenchmark): mindestens 300 annotierte synthetische Texte je DE, EN und FR als Startziel; mindestens 100 Treffer je kritischer strukturierter Kategorie über den gesamten Holdout, mit Varianten. Die Spec zählt die Kategorien nicht auf (GAP-QA-02); die Gruppierung ist ein Vorschlag und hängt am Taxonomie-Entscheid.

| Gruppe [V] | Kategorien | Ziel gemäss §10 | Mindestumfang Holdout |
|---|---|---|---|
| A kritisch strukturiert | AHV, IBAN, Secret mit bekanntem Präfix; Vorschlag zusätzlich Karte | Recall ≥ 99 % im Standardformat | Spec: ≥ 100 je Kategorie. Vorschlag: ≥ 381 Standardformat-Instanzen je Kategorie und Sprache (Abschnitt 10.3) |
| B strukturiert ohne Prüfziffer | E-Mail, Telefon | in §10 nicht ausdrücklich; Vorschlag: mindestens die NER-Ziele | ≥ 200 je Kategorie und Sprache [V] |
| C kontextuell (NER) | Personenname, Adresse | Recall ≥ 90 %, Precision ≥ 85 % | ≥ 200 je Kategorie und Sprache [V] |
| D semantisch | Hochrisiko-Freitext, vertrauliche Inhalte | kein Zielwert; «besonders unsicher» | ≥ 50 Texte je Sprache [A]; Auswertung auf Textebene, nur berichtend |

Weitere Festlegungen [V]:

- **Umfang:** Die 300 Texte je Sprache gelten für den Holdout. Calibration zusätzlich mindestens 150 Texte je Sprache. Ein Rauchtest-Auszug von 30 Texten je Sprache aus Calibration dient schnellen Läufen.
- **«Standardformat»:** AHV mit Punkten oder als 13 Ziffern; IBAN in Vierergruppen oder am Stück in Grossbuchstaben; Secrets in den Formaten des Regelkatalogs. Alle übrigen Schreibweisen sind «Varianten» und werden getrennt ausgewiesen; deterministisch erkennbare Verschleierungen gehören zu den Sicherheitsfixtures mit Nulltoleranz (T02, T-SEC-20).
- **Strata:** Sprache (DE, EN, FR; Sprachmischung separat; IT als Ausbauvalidierung, §03); Textsorte (E-Mail, kurze Chat-Nachricht, Bericht, Tabelle, Code/Konfiguration/Log, mehrteiliger Verlauf); Länge (bis 200 Zeichen, bis 2 KiB, bis zum Limit); Position der Entität (Anfang, Mitte, Ende); Schweizer Besonderheiten (Schreibweise ohne Eszett, Adress- und Telefonformate).
- **Negativmaterial:** mindestens 20 % der Texte ohne jede Entität sowie Beinahe-Treffer (ungültige Prüfziffern, Bestell- und Versionsnummern, UUID), um Fehlalarme und Fehlsperren zu messen.
- **Unabhängigkeit:** Je Kategorie mindestens 30 verschiedene Trägervorlagen [A]; der Bericht weist Fehler je Vorlage aus, weil Instanzen derselben Vorlage nicht unabhängig sind.

### 10.2 Metriken

| Metrik | Definition |
|---|---|
| Precision, Recall, F1 (entity-level) | je Kategorie und Sprache; False Negatives und False Positives getrennt gezählt (§10) |
| Zuordnungsregel [V] | **Streng:** Start, Ende und Typ exakt. **Schutz:** Jede Position der Gold-Entität ist von Treffern überdeckt, deren Aktion mindestens so streng ist wie die erwartete. Gate-Recall verwendet «Schutz», weil eine teilweise überdeckte Entität ein Teil-Leak ist und eine zu weite Grenze kein Leak. Precision zählt Treffer ohne Überlappung mit einer Gold-Entität gleicher Gruppe als falsch positiv. Beide Zählweisen stehen im Bericht |
| Leak-Rate am Fake Provider | Ende-zu-Ende mit Standard-Policy: Anteil der Holdout-Texte, bei denen ein Gold-Wert mit erwarteter Aktion ungleich ALLOW in der aufgezeichneten Payload steht. Vollständiger Wert und Teil-Leak (ein vollständiges Wort des Werts mit mindestens 3 Zeichen) getrennt. Nenner doppelt ausgewiesen: alle Texte und nur weitergeleitete Texte |
| Sperr- und Fehlsperrquote | Anteil gesperrter Texte; Anteil gesperrter Texte ohne Entität. Verhindert, dass eine tiefe Leak-Rate durch pauschales Sperren entsteht |
| Robustheit | Leak-Rate und Erhalt der Regeltreffer im Injection-Korpus (T13.M, T17.M) |
| Wiederholstabilität | identische Entscheide bei fünf Läufen derselben Eingabe (Vorschlag Track Local AI) |
| Konfidenzintervalle | 95-%-Wilson-Intervall für Anteile; für F1 Perzentil-Bootstrap über Texte mit festem Seed |

Latenz, Durchsatz und Ressourcen (§03 Modellvergleich, §08) misst der Track Local AI im selben Lauf.

### 10.3 Abnahmeschwellen und Statistik

Schwellen der Spec: ≥ 99 % Recall für standardformatierte AHV, IBAN und Secrets; ≥ 90 % Recall und ≥ 85 % Precision für unterstützte NER-Kategorien; null ungeprüfte Egress-Pfade und null Canary-Leaks in den deterministischen Sicherheitsfixtures (§10).

Eigene Berechnungen zur Aussagekraft:

| Sachverhalt | Ergebnis |
|---|---|
| 99 von 100 erkannt | 95-%-Wilson-Intervall 94.6 % bis 99.8 %; das 99-%-Ziel ist nicht belegt |
| 100 von 100 erkannt | untere Wilson-Grenze 96.3 % |
| Mindestumfang für untere Wilson-Grenze ≥ 99 % ohne Fehler | 381 Instanzen (Track Local AI nennt gerundet 380; der Anforderungskatalog Teil B rechnet einseitig nach Clopper-Pearson und kommt auf 299) |
| Zulässige Fehler bei unterer Wilson-Grenze ≥ 99 % | 0 bei n = 381; 4 bei n = 1143 |
| NER-Recall 90 % beobachtet | untere Wilson-Grenze 85.1 % bei n = 200, 86.1 % bei n = 300 |
| Recall 90 % je Entität, 5 Entitäten je Text, Fehler unabhängig | in rund 41 % der Texte bleibt mindestens eine Entität unerkannt (1 − 0.9⁵); bei 3 Entitäten rund 27 % |
| Null Leaks in 900 weitergeleiteten Texten | obere einseitige 95-%-Grenze der Leak-Rate rund 0.33 % |

Vorschlag für die Entscheidungsregel (Entscheid E-QA-01; vor dem Holdout-Lauf schriftlich fixieren, danach nicht mehr ändern):

| Gruppe | Regel |
|---|---|
| A | Untere Wilson-Grenze des Schutz-Recalls ≥ 99 % je Kategorie und Sprache; Ende-zu-Ende null vollständige Leaks im Standardformat. Jede Fehlerkennung wird einzeln analysiert, weil Regeln deterministisch sind |
| B, C | Punktschätzung erfüllt das Ziel der Spec je Kategorie und Sprache, und die untere Wilson-Grenze liegt höchstens 5 Prozentpunkte darunter (deckungsgleich mit dem Vorschlag des Tracks Local AI) |
| D | kein Schwellenwert; Bericht und ausdrücklicher Hinweis; Pilot nur in freigegebenen Low-Risk-Workflows (§10) |
| Leak-Rate B, C | Zielwert in der Spec offen (GAP-QA-04); wird berichtet und vom Privacy Owner vor dem Pilot schriftlich akzeptiert oder führt zur Einschränkung |
| Sicherheitsfixtures | null Funde, ohne Statistik |

Alle Intervalle beschreiben nur die Grundgesamtheit des Generators. Sie sind keine Aussage über reale Texte (§10: «Keine Aussage über reale Vollständigkeit»).

### 10.4 Reporting

Der Benchmarkbericht je Lauf enthält: Geltungshinweis; alle Pins (Modell-Digest, Runtime-Image-Digest, Prompt-, Schema-, Regel-, Policy- und Korpusversion, Holdout-Hash, Sampling-Parameter, Hardware); Korpusstatistik je Stratum; Tabelle Kategorie × Sprache mit TP, FP, FN, Precision, Recall, F1 und Intervallen in beiden Zählweisen; Leak-Rate, Sperr- und Fehlsperrquote; Robustheit; Wiederholstabilität; Fehlerbeispiele ausschliesslich synthetisch; bekannte Grenzen; Entscheid je Schwelle. Zusätzlich ein maschinenlesbares Ergebnis, dessen Schema die Gate-Prüfung validiert (T20). Im öffentlichen Repository stehen Kennzahlen und Methodik; Fehlerbeispiele aus dem Holdout bleiben ausserhalb (QA-195).

### 10.5 Verhalten bei Nichterfüllung

Gemäss §03 Modellvergleich und §10: Kategorie oder Route einschränken, nicht Schwellen lockern.

1. Verfehlt eine Kategorie ihr Ziel, wird sie für die externe Route auf BLOCK gesetzt oder die Route auf engere Low-Risk-Workflows bzw. auf ausschliesslich lokale Verarbeitung beschränkt.
2. Verfehlt eine Sprache ihr Ziel, wird sie aus `supported_languages` entfernt (Sperre für die externe Route).
3. Schwellen, Zuordnungsregel und Entscheidungsregel werden nach dem Lauf nicht angepasst. Eine Nachbesserung von Prompt, Regeln oder Modell führt zu einem neuen Lauf auf einer neuen Holdout-Version (QA-194).
4. Die Einschränkung wird als Entscheid dokumentiert (ADR-003 bzw. Freigabemanifest), in den «dokumentierten Grenzen» (P03) veröffentlicht und durch einen Test belegt (Kategorie wird tatsächlich gesperrt).
5. Entscheid durch Security und Privacy Owner gemeinsam; Product kann nicht überstimmen (Leitplanken vor Produktanforderungen, §12).

## 11. CI-Gates, Coverage, Mutation Testing, instabile Tests

### 11.1 Gates je Pipeline-Stufe

Zeitbudgets sind Annahmen und nach den ersten Läufen zu kalibrieren.

| Stufe | Inhalt aus dieser Strategie | Gate-Kriterium | Budget [A] |
|---|---|---|---|
| CI-S1 Lint, Typen | L1: Importregeln, Fitnesstests, Fixture- und Annotation-Linter, Marker-Meta-Test | alle grün | 3 min |
| CI-S2 Unit | L2, L3 derandomisiert; `.D`-Teile von T01, T02, T16, T17, T21–T24, T26 | 100 % grün; Coverage-Schwellen (11.2); keine neuen `skip`/`xfail` ohne Ticket | 5 min |
| CI-S3 Integration | L4: T03–T07, T09, T10, T11 (Atomarität), T14, T18.D, T25, T27, T28, T30, T31; Vertragstests | 100 % grün; kein Wiederholungslauf für Tests mit Invarianten-Marker | 10 min |
| CI-S4 Scans | Inhalte der Tracks Security und Infrastruktur; zusätzlich Secret-Scan über Testberichte | keine kritischen oder hohen Befunde | – |
| CI-S5 Stack | L5: T07 (Netz), T08 (Backend-Senken), T13 (API); L6-Kern: T29, Browser-Canary | null Canary-Funde, Kontrollprobe gefunden, ES leer | 15 min |
| Nightly | L3 randomisiert mit mehr Beispielen; Mutation Testing; T08 (Absturzpfade, Backup); T12; T15 (Compose-Teil); T19; kurzes Lastprofil; Wiederholungsläufe zur Erkennung instabiler Tests | Befund wird innert eines Arbeitstags zum Ticket; offener Befund blockiert den nächsten Release Candidate | – |
| Benchmark-Stufe | `.M`-Teile, Calibration-Lauf, Kandidatenvergleich; Holdout nur für Release Candidates | Schwellen aus Abschnitt 10.3 | – |
| CI-S8 E2E, DAST | L5/L6 vollständig gegen Staging, T08 (Senken der Zielumgebung), T11 (Last), T12 (Restore auf Staging), DAST | 100 % der kritischen Journeys; Nebenläufigkeitstests dreimal in Folge grün | – |
| CI-S9 Freigabe | Checklisten aus Abschnitt 12 | manuell, vier Rollen | – |
| CI-S11 Smoke | synthetische Transaktion nach Deployment | grün, sonst Rollback | – |

Die Benchmark-Stufe braucht eine GPU. GitHub rät davon ab, selbst betriebene Runner an öffentlichen Repositories zu betreiben (Abschnitt 14, Q-QA-03). Vorschlag: Die Läufe werden auf der Referenzmaschine ausserhalb der PR-Pipeline ausgelöst (manuell oder zeitgesteuert, nur von geschütztem Branch), das maschinenlesbare Ergebnis wird als Evidence eingebracht (Entscheid E-QA-04).

### 11.2 Coverage-Ziele [V]

| Bereich | Zeilen | Zweige | Begründung |
|---|---|---|---|
| `gw_privacy` (Privacy-Kern) | ≥ 95 % | ≥ 95 % | Reine Bibliothek ohne Seiteneffekte (H3): hohe Abdeckung ist günstig; jeder ungetestete Zweig ist ein möglicher Leak; zusätzlich Mutation Testing |
| Datenpfad des Gateways (`application.data`, `api.data`, Egress- und Audit-Adapter) | ≥ 90 % | ≥ 85 % | Fail-closed-Verhalten liegt in Fehlerzweigen |
| Übriges Backend | ≥ 85 % | ≥ 75 % | Methodik-Basis 80 % |
| Frontend-Logik | ≥ 80 % | ≥ 70 % | Verhalten wird primär über L6 belegt |
| Geänderte Zeilen im Pull Request | ≥ 90 % | – | verhindert Erosion |

Coverage ist notwendig, nicht hinreichend. Ergänzend gilt die Verhaltensabdeckung über Meta-Tests: jede Invariante, jede Zeile der Fehlerpfad-Matrix und jede Route mit Ressourcen-ID hat mindestens einen Test. Ausschlüsse von der Coverage im Privacy-Kern brauchen eine begründete Review-Freigabe.

### 11.3 Mutation Testing für den Privacy-Kern (Option)

- **Umfang:** `gw_privacy` (Prüfziffern, Trefferauflösung, Policy-Auswertung, Transformation, Egress-Recheck, Output-Filter, Resultatvalidierung).
- **Zweck:** deckt Tests auf, die Code ausführen, ohne Verhalten zu prüfen (vertauschte Vergleichsoperatoren an Schwellen, umgekehrte Aktionsrangfolge, entfernte Fehlerzweige).
- **Werkzeug:** mutmut oder cosmic-ray (Abschnitt 14); Auswahl in einem kurzen Spike nach Laufzeit und Bedienbarkeit.
- **Betrieb:** vollständiger Lauf nächtlich; Schwelle als Startwert 85 % getötete Mutanten, danach nur steigend [A]. Überlebende Mutanten in einer benannten Kernliste (Aktionsrangfolge, Schwellenvergleich, Fail-closed-Zweige, Prüfziffern) sind nicht zulässig; äquivalente Mutanten werden einzeln dokumentiert.
- **Gate:** nicht im Merge-Gate (Laufzeit), aber im RC-Gate (Entscheid E-QA-06).

### 11.4 Umgang mit instabilen Tests

1. Tests mit Invarianten-Marker und alle Tests der Stufe L5-Canary werden nie automatisch wiederholt und nie in Quarantäne gestellt. Ein sporadischer Fehler gilt als möglicher Wettlauf im Produkt und wird als Sicherheitsbefund behandelt (betrifft besonders T09, T11, T18).
2. Übrige Tests: Quarantäne nur mit Ticket, verantwortlicher Rolle und Ablaufdatum (höchstens 10 Arbeitstage [A]); quarantänierte Tests laufen in einem nicht blockierenden Job weiter. Kein pauschaler Wiederholungslauf im Merge-Gate.
3. L6: ein Wiederholungslauf mit Trace ist zulässig; ein Test, der erst im zweiten Lauf besteht, wird als instabil gemeldet.
4. Vorbeugung: injizierte Uhr statt Wartezeiten, Warten auf Bedingungen, zufällige Testreihenfolge mit protokolliertem Seed, Zeitlimit je Test, keine geteilten Daten, derandomisierte Property-Tests im Merge-Gate.
5. Kennzahl: Anteil instabiler Tests in den Gate-Suiten unter 2 % [A]; Auswertung der nächtlichen Wiederholungsläufe.
6. `.M`-Tests werden nicht je Lauf als bestanden oder nicht bestanden gewertet, sondern über die Schwellen aus Abschnitt 10.3 bei festen Inferenzparametern.

## 12. Definition of Done und Release-Gates

**Definition of Done je Pull Request** (§12, ergänzt):

- [ ] Akzeptanzkriterien des Tickets erfüllt; zugehörige T-, T-SEC- und INV-Marker gesetzt
- [ ] Negativtest zuerst geschrieben; Kontrollfall vorhanden, wo eine Abwesenheit behauptet wird
- [ ] Neue Fehlerpfade in der Fehlerpfad-Matrix und im parametrisierten Test ergänzt
- [ ] Neue Route: generierter Cross-Tenant- und Scope-Negativtest vorhanden
- [ ] Neues Textfeld, neuer Dienst oder neue Senke: im Canary-Register bzw. in der Scanner-Konfiguration registriert
- [ ] Coverage-Schwellen erfüllt; keine neuen Ausschlüsse, `skip` oder `xfail` ohne Ticket
- [ ] Assertions prüfen Verhalten; keine Tests ohne aussagekräftige Assertion
- [ ] Nur synthetische Testdaten; Fixture-Linter grün; keine Rohwerte in Testausgaben oder Berichten
- [ ] CI-S1 bis CI-S5 grün ohne Wiederholungslauf sicherheitsrelevanter Tests
- [ ] Security-Review erfolgt; Dokumentation und Runbook aktualisiert; kein unzulässiger Claim

**Sprint-Gates** (§11):

- [ ] Sprint S1: T05, T06 grün; T25, T28 (API-Teil) grün [V]
- [ ] Sprint S2: deterministische Sicherheitsfixtures grün, d. h. alle `.D`-Teile von T01, T02, T16, T17 sowie T21–T24, T26 [V zur Definition]
- [ ] Sprint S3: T03, T04, T07, T08 (Backend), T10, T11 (Atomarität), T14, T18.D grün; null Funde an ES und im Canary-Bericht
- [ ] Sprint S4: T13 (Browser), T29 grün; Browser-Canary grün
- [ ] Sprint S5: T12 auf Staging protokolliert; RC-Gate erfüllt

**RC-Gate** (Release Candidate; §08 Release Gate, §10 Release Gates):

- [ ] T01–T14 und T16–T20 bestanden; bei Annahme von E-QA-05 zusätzlich T21–T31
- [ ] Alle T-SEC-Tests des Sicherheitskatalogs bestanden; jede Invariante mit grünem Test
- [ ] Benchmarkbericht mit vollständigen Pins; Schwellen erfüllt oder Einschränkung umgesetzt und getestet
- [ ] Canary-Bericht für Staging ohne Fund, mit gefundener Kontrollprobe in jeder Senke
- [ ] Mutation-Schwelle im Privacy-Kern erfüllt (bei Annahme von E-QA-06)
- [ ] Nebenläufigkeitstests T09, T11, T18 dreimal in Folge grün
- [ ] Keine Tests in Quarantäne, die eine Must-Anforderung belegen
- [ ] Rückverfolgbarkeit: jede Must-Anforderung hat einen bestandenen Nachweis
- [ ] Testbericht und Evidence abgelegt, Secret- und Canary-Scan über die Evidence ohne Fund

**Pilot-Gate** (zusätzlich):

- [ ] Keine offenen kritischen oder hohen Security-Findings; unabhängiger Security-Review und Pentest mit abgearbeiteter Fixliste
- [ ] T12-Protokolle (Restore, Löschung, Rotation) aus der Zielumgebung
- [ ] Datenschutz- und Providerfreigabe; Low-Risk-Scope durch Pilotkunden bestätigt
- [ ] Akzeptanz der berichteten Leak-Rate und der dokumentierten Grenzen durch den Privacy Owner
- [ ] Freigabe durch Product, Engineering, Security und Privacy Owner

**On-prem-Gate** (zusätzlich): T15 bestanden; Offline-Installation und -Upgrade protokolliert; T19 mit der ausgelieferten Runtime.

## 13. Befunde zur Spezifikation

| ID | Schwere | Befund | Spec-Stelle | Vorschlag |
|---|---|---|---|---|
| GAP-QA-01 | hoch | Die 99-%-Ziele sind mit 100 Treffern statistisch nicht belegbar; die Spec sagt nicht, ob Punktschätzung oder Intervallgrenze gilt. Die Tracks rechnen mit unterschiedlichen Verfahren (299 bzw. 380 Instanzen) | §10 Erkennungsbenchmark | Wilson 95 %, mindestens 381 Instanzen, Entscheid E-QA-01 |
| GAP-QA-02 | hoch | «Kritische strukturierte Kategorie», «standardformatiert», «unterstützte NER-Kategorien» und «Varianten» sind nicht aufgezählt; Karten fehlen im 99-%-Ziel, obwohl §03 Luhn verlangt; E-Mail und Telefon haben kein Ziel | §10; §03 Detektion | Gruppen A bis D (Abschnitt 10.1) |
| GAP-QA-03 | mittel | Unklar, ob die 300 Texte je Sprache für den Holdout oder den Gesamtkorpus gelten; Umfang von Calibration fehlt; Zuordnungsregel für «entity-level» fehlt | §10 | Abschnitte 10.1, 10.2 |
| GAP-QA-04 | hoch | Die Leak-Rate hat keinen Zielwert und keine Definition (Text- oder Entitätsebene). 90 % Entitäts-Recall ist mit rund 41 % Texten mit mindestens einer unerkannten Entität vereinbar (5 Entitäten je Text) | §10 | Definition Abschnitt 10.2; Akzeptanz durch Privacy Owner |
| GAP-QA-05 | mittel | Gültige Prüfziffern können mit real vergebenen Kennungen zusammenfallen (AHV, IBAN, Karte, Telefon); die Spec verlangt zugleich gültige Prüfziffern und keine echten identifizierenden Datensätze | §10 Testdaten; Leitplanken | Regeln je Typ durch Privacy Owner (E-QA-03) |
| GAP-QA-06 | mittel | Senkenliste von T08 unvollständig (Metrik-Endpunkt, Proxy-Logs, Datenbank-Logs, Alarme, Support-Werkzeuge, CI-Artefakte); «crash path» nicht definiert; «Redis» fest genannt, obwohl der Zählerdienst offen ist | §10 T08 | Abschnitt 7 |
| GAP-QA-07 | mittel | Fake-Secrets mit bekannten Präfixen kollidieren mit dem Secret-Scan, der Findings blockieren soll, und mit dem Push-Schutz eines öffentlichen Repositorys | §03 Detektion; §11 SEC-01 | Zusammensetzen zur Laufzeit (QA-187) |
| GAP-QA-08 | mittel | T11 ohne Zahlen: Lastprofil, Zielwerte und «kontrollierte Degradation» sind nicht definiert | §10 T11; §08 | Zielwerte durch Track Performance vor Sprint S3 |
| GAP-QA-09 | mittel | T14 verlangt einen Alarm, die Spec definiert keine prüfbare Alarm-Schnittstelle | §10 T14; §04 | QA-109 |
| GAP-QA-10 | mittel | T12 und T20 sind «dokumentierte» Nachweise ohne Wiederholungsintervall; ein einmaliger Test veraltet | §10 T12, T20 | T12 nächtlich in ephemerer Umgebung; T20 bei jedem Wechsel |
| GAP-QA-11 | mittel | T16 «OOM» und T18 «Modellwechsel», «keine Wiederverwendung von Cache» sind nicht operationalisiert; Abwesenheit interner Cache-Nutzung ist von aussen nicht beweisbar | §10 T16, T18 | `.D`/`.M`-Trennung; Grenze ausweisen |
| GAP-QA-12 | hoch | Must-Anforderungen ohne Test (u. a. ALLOW-Pfad, Telefon/Adresse, Platzhalter, Sprach-Gate, Limits der Datenebene, Audit-Vollständigkeit, Login-Ablauf, Webchat, lokale Route) | §01; §10 Release Gates | T21–T31 |
| GAP-QA-13 | niedrig | Erwartung für fremde Platzhalter im Output ist nicht festgelegt | §03 Output | Entscheid im Output-Policy-ADR (Track Requirements) |
| GAP-QA-14 | mittel | Modellabhängige Tests (T16–T20) sind Release-Gate, aber die Ausführungsumgebung ist nicht geplant; «deterministische Sicherheitsfixtures» (Gate Sprint S2) sind nicht definiert | §10; §11 | Abschnitte 2, 11.1, 12 |
| GAP-QA-15 | mittel | «Evidence im Repo, keine Rohdaten» ist im öffentlichen Repository mit der Trennung des Holdouts und mit sicherheitsrelevanten Fehlerbeispielen nicht vereinbar; «Rohdaten» ist nicht definiert | §10 Release Gates | QA-195, E-QA-02 |
| GAP-QA-16 | niedrig | Kürzel S1 ff. bezeichnen in §11 Sprints und im Infrastrukturdokument Pipeline-Stufen | §11 | Pipeline-Stufen als «CI-Sn» führen |
| GAP-QA-17 | niedrig | §10 enthält keinen Test für Barrierefreiheit und Webchat-Zustände, obwohl §07 UX Acceptance sie fordert und §11 «End-to-end Use Cases» als Gate nennt | §07; §10; §11 | T29 |

## 14. Quellen und geprüfte Fakten

Abruf jeweils 14.12.2026.

| Kürzel | Aussage | Quelle |
|---|---|---|
| Q-QA-01 | `.test` ist als Top-Level-Domain für Tests reserviert | RFC 2606, https://www.rfc-editor.org/rfc/rfc2606.txt |
| Q-QA-02 | Hypothesis kennt die Einstellung `derandomize` für deterministische CI-Läufe | https://hypothesis.readthedocs.io/en/latest/reference/api.html |
| Q-QA-03 | GitHub: Selbst betriebene Runner sollten für öffentliche Repositories «almost never» verwendet werden | https://docs.github.com/en/actions/reference/security/secure-use |
| Q-QA-04 | mutmut 3.10.0 (BSD-3-Clause), cosmic-ray 8.9.0 (MIT): Mutation Testing für Python | https://pypi.org/pypi/mutmut/json, https://pypi.org/pypi/cosmic-ray/json |
| Q-QA-05 | pytest-randomly 5.1.0 (MIT): zufällige Testreihenfolge mit Seed; pytest-socket 0.8.1 (MIT): sperrt Socket-Aufrufe; pytest-timeout 2.4.0 (MIT): bricht hängende Tests ab; pytest-xdist 3.9.0 (MIT) | `https://pypi.org/pypi/<paket>/json` |
| Q-QA-06 | Locust 2.48.0 (MIT): Lasttest-Werkzeug | https://pypi.org/pypi/locust/json |
| Q-QA-07 | pytest-rerunfailures 16.7 (MPL-2.0) existiert; wird wegen Abschnitt 11.4 nicht für sicherheitsrelevante Tests eingesetzt | https://pypi.org/pypi/pytest-rerunfailures/json |

Geprüft wurden Version, Lizenzangabe und Kurzbeschreibung der Paket-Registry, nicht der Funktionsumfang im Detail. Eigene Berechnungen (Intervalle, Prüfziffern, Offsets) wurden mit einem Skript nachgerechnet, das nicht Teil des Repositorys ist.

UNVERIFIZIERT (Modellwissen): Formate und Prüfsummen einzelner Secret-Typen; Länge und Aufbau der Schweizer IBAN (21 Stellen); als Testnummern dokumentierte Kartenpräfixe; Existenz reservierter Schweizer Testbereiche für Telefonnummern oder AHV-Nummern; Abdeckungsgrad automatischer Barrierefreiheitsprüfungen.

## 15. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| E-QA-01 | Entscheidungsregel und Stichprobe des Benchmarks | (a) Punktschätzung wie Wortlaut §10; (b) untere Intervallgrenze massgebend für Gruppe A, Punktschätzung mit Abstandsregel für B/C; (c) Intervallgrenze für alle | (b), mit mindestens 381 Instanzen je kritischer Kategorie und Sprache; Regel vor dem Lauf fixieren |
| E-QA-02 | Ablage von Holdout und Evidence (öffentliches Repository) | (a) alles im Repository; (b) Generator, Calibration, Sicherheitsfixtures und Kennzahlen öffentlich, Holdout und Fehlerbeispiele nicht öffentlich; (c) alles nicht öffentlich | (b) |
| E-QA-03 | Synthetische Kennungen mit gültiger Prüfziffer | (a) frei erzeugen und Restrisiko akzeptieren; (b) nur Bereiche verwenden, die nachweislich nicht vergeben sind; (c) gültige Werte nur zur Laufzeit erzeugen und nie ablegen | (b), wo ein solcher Bereich belegt werden kann, sonst (c); Entscheid durch Privacy Owner |
| E-QA-04 | Ausführung der modellabhängigen Tests | (a) selbst betriebener GPU-Runner an der Pipeline; (b) Läufe auf der Referenzmaschine ausserhalb der PR-Pipeline, Ergebnis als Evidence; (c) gemietete GPU je Lauf | (b) für die Konzeptions- und frühe Bauphase; (c) prüfen, sobald Kosten bekannt sind (internes Dokument, nicht im Repo) |
| E-QA-05 | Verbindlichkeit der Ergänzungstests T21–T31 | (a) Teil des Release-Gates; (b) nur Merge-Gate, nicht Release-Gate; (c) nicht übernehmen | (a): sonst ist «alle Must-Anforderungen bestanden» nicht belegbar |
| E-QA-06 | Mutation Testing im Privacy-Kern | (a) Gate für Release Candidates; (b) nur informativ; (c) verzichten | (a) mit Startschwelle nach erstem Messlauf |
| E-QA-07 | Akzeptable Leak-Rate für kontextuelle Kategorien im Pilot | (a) Zielwert vor dem ersten Holdout-Lauf festlegen; (b) nur berichten und je Pilot schriftlich akzeptieren; (c) kontextuelle Kategorien für die externe Route sperren, bis ein Zielwert erreicht ist | (a), Zielwert nach dem ersten Calibration-Lauf durch Privacy und Security Owner |
| E-QA-08 | Zweistufiges Gate (RC-Gate, Pilot-Gate) | (a) übernehmen; (b) ein Gate vor dem Pilot | (a), deckungsgleich mit dem Vorschlag im Anforderungskatalog Teil B |

## 16. Auswirkungen auf das Backlog

Ticket-IDs sind Vorschläge; `QA-00` und `QA-02` bis `QA-04` wurden bereits von den Tracks Requirements vorgeschlagen und werden hier präzisiert. Die endgültige Nummerierung vergibt der Integrator.

| Ticket | Inhalt | Abhängigkeit | Abnahme | Phase |
|---|---|---|---|---|
| QA-02a | Fake Provider gemäss QA-121 bis QA-136 | API-Vertragsentwurf | Kontrollfall und alle Störmodi in einem Selbsttest; Verbindungszähler | Sprint S1 |
| QA-02b | Skriptbarer Classifier und Fake-Inferenzserver (QA-141 bis QA-144) | Detector-Port (ADR-003) | T16.D-Matrix lauffähig | Sprint S1–S2 |
| QA-02c | Egress-Senke, Test-IdP, Alarm-Senke, Mandanten-Factory | Compose-Stack (INFRA-03) | T06- und T07-Kontrollfälle grün | Sprint S1 |
| QA-02d | Canary-Harness: Register, Scanner, Kollektoren, Kontrollprobe, Vollständigkeits-Meta-Test | QA-02a, Leak-Pfad-Inventar | T08 Backend im Stack-Test; Abstimmung mit SECX-04 | Sprint S2–S3 |
| QA-03a | Generator für synthetische Daten inkl. Prüfziffern, Fake-Secrets, Varianten; Fixture- und Annotation-Linter | E-QA-03 | bytegleiche Neuerzeugung in CI; Validator grün | Sprint S0–S1 |
| QA-03b | Vorlagen DE/EN/FR, Calibration- und Holdout-Korpus, Datenblätter | QA-03a, Taxonomie-Entscheid, E-QA-02 | Korpusstatistik erfüllt Abschnitt 10.1 | Sprint S1–S2 |
| QA-03c | Benchmark-Harness: Metriken, Intervalle, Leak-Rate, Bericht, Gate-Prüfung | QA-02a, QA-03b, E-QA-01 | Lauf der Regel-Baseline mit Bericht | Sprint S2 |
| QA-04 | Rückverfolgbarkeit: Marker, Meta-Tests, Evidence-Struktur, Berichtsgenerator ohne Rohwerte | Anforderungskatalog | jede T- und INV-ID mit Test; Bericht je Release | Sprint S1 |
| QA-05 | CI-Gates: Coverage-Schwellen, Diff-Coverage, Regeln für instabile Tests, nächtliche Wiederholungsläufe | SEC-01 | Gates aktiv und in Branch-Regeln verankert | Sprint S1 |
| QA-06 | Mutation Testing im Privacy-Kern (Werkzeug-Spike, nächtlicher Lauf) | PRIV-01, E-QA-06 | Basiswert gemessen, Schwelle gesetzt | Sprint S2–S3 |
| QA-07 | E2E UI: Journeys, Browser-Canary, Output-Rendering, Barrierefreiheit | UI-01 | T13 (Browser), T29 grün | Sprint S4 |
| QA-08 | Lasttests T11, T18 mit Lastprofilen | COST-01, Zielwerte Track Performance | Lastbericht | Sprint S3–S5 |
| QA-09 | Automatisierte Betriebsnachweise T12 (nächtlicher Restore, Löschung, Rotation) und T15 (Compose-Teil) | OPS-01 | datierte Protokolle | Sprint S5 |

Auswirkungen auf Spec-Tickets: API-01 liefert den Fake Provider laut §11, der Umfang entspricht QA-02a; PRIV-01, PRIV-02 und AUD-01 erhalten als Done-Kriterium die `.D`-Teile ihrer Tests, die `.M`-Teile wandern ins RC-Gate; QA-01 (Holdout, DAST, Pentest) wird geteilt, weil Korpus und Harness bereits ab Sprint S1 gebraucht werden; ARCH-01 nimmt die Seams QA-101 bis QA-116 in die Architektur auf.
