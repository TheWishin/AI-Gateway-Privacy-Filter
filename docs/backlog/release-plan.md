# Release-Plan Gateway AI: D1, R0 bis R2 und PILOT

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 (P01–P11), §08 Release Gate, §10 Testmatrix und Release Gates, §11 Roadmap und Spec-Tickets; Charter §9 und §13 (Demo-Schnitt D1)

## 1. Zweck und Konventionen

Dieses Dokument legt fest, welches Release welches Ergebnis liefert, an welchem Gate es abgenommen wird und welche Tests aus Master v0.2 §10 es nachweist. Die Tickets von D1 sind in `docs/backlog/release-d1-demo.md` ausgearbeitet, alle übrigen Stories in `docs/backlog/backlog.md`. Hier stehen nur Zuordnung, Umfang und Abnahme.

1. Release-IDs: `D1`, `R0`, `R1`, `R2`, `PILOT`. In diesem Dokument meinen R1 und R2 immer Releases von Gateway AI, nicht die Ausbaustufen «R1.1 bis R3» aus Master §11 «Nach MVP» (siehe ÄV-04).
2. Epic-IDs nach den Spec-Tickets aus Master §11: API, PRIV, POL, ROUTE, AUD, IAM, DB, UI, OPS, SEC, COST, QA, LEG, PILOT. Ergänzt werden DISC und ARCH aus derselben Tabelle.
3. Gates: `G1` (Phasentor 1, Abschluss Konzeption, Charter §13), `G-D1`, `G-R0`, `G-R1`, `G-R2`, `G-RC` (Release Candidate, Master §08 Release Gate), `G-PILOT` (Master §10 Release Gates). G-RC und G-PILOT entsprechen den Gates RC und PILOT in `docs/quality/teststrategie.md`.
4. Testnachweis: «Teil» heisst, ein Ausschnitt des Tests aus §10 ist automatisiert grün. «Voll» heisst, die Abnahme aus §10 ist für den Umfang des Release erfüllt. Ein Test gilt erst am Gate G-PILOT als bestanden im Sinne von §10.
5. Jeder Umfangspunkt nennt einen Bezug (P01–P11, Master-§, Story ST-API-/ST-RULE- oder Charter §13). Punkte ohne Bezug gibt es nicht.
6. Alle Dauern sind Annahmen und keine Zusagen. Einziger fester Termin ist der vom Auftraggeber gesetzte Demo-Termin D1 am 15.12.2026 abends.

## 2. Release-Übersicht

| Release | Ziel in einem Satz | Master §11 Phase | Gate | Dauer (Annahme) |
|---|---|---|---|---|
| D1 | Lauffähige Demo mit synthetischen Daten, Ein-Prozess-Start, kein Produktivsystem | Querschnitt aus S1–S4 (Demo-Schnitt) | G-D1 Demo-Abnahme | Zieltermin 15.12.2026 |
| R0 | Fundament: Architekturentscheide, vollständige CI-Prüfungen, eingefrorener API-Vertrag, D1-Abkürzungen erfasst | S0 und S1 ohne OIDC/RLS | G-R0 (= Gate S0 plus Done SEC-01) | 2 Wochen |
| R1 | Datenschutz-Kern und Gateway-API für einen Mandanten, alle Egress-Gates aktiv | S2 und S3 | G-R1 (= Gates S2 und S3) | 4 Wochen |
| R2 | OIDC, Mandanten mit PostgreSQL-RLS, Rollen, weitere Anbieter, vollständige Verwaltung | Rest S1 und S4 | G-R2 (= Gates S1 und S4) | 4 Wochen |
| PILOT | Release Candidate auf Staging, unabhängige Prüfung, Verträge, begrenzter Low-Risk-Pilot | S5 und S6–7 | G-RC, danach G-PILOT | 2 Wochen plus 2–4 Wochen |

Summe nach D1 (Annahme): 14 bis 16 Wochen. Das liegt im Rahmen der Planungshypothese aus Master §11 (12–16 Wochen bis zum begrenzten Pilot, zwei Entwickler, punktuell Security/Privacy, Product Owner). Nicht eingerechnet: Feiertage Ende Dezember, Vorlaufzeiten für externen Pentest und rechtliche Prüfung, Ergebnis der Discovery.

## 3. Zeitachse

```mermaid
flowchart LR
  G1{"G1 Phasentor 1<br/>Konzeption abgeschlossen"} --> D1["D1 Demo<br/>Zieltermin 15.12.2026 abends"]
  D1 --> GD1{"G-D1<br/>Demo-Abnahme"}
  GD1 --> R0["R0 Fundament<br/>S0 + S1 ohne OIDC/RLS<br/>Annahme: 2 Wochen"]
  R0 --> GR0{"G-R0"}
  GR0 --> R1["R1 Datenschutz-Kern + API<br/>S2 + S3<br/>Annahme: 4 Wochen"]
  R1 --> GR1{"G-R1"}
  GR1 --> R2["R2 Mandanten, RLS, OIDC,<br/>weitere Anbieter, S1-Rest + S4<br/>Annahme: 4 Wochen"]
  R2 --> GR2{"G-R2"}
  GR2 --> RC["PILOT Teil A: Release Candidate<br/>S5, Annahme: 2 Wochen"]
  RC --> GRC{"G-RC<br/>Master §08"}
  GRC --> P["PILOT Teil B: Pentest, Fixes,<br/>Verträge, Pilot, S6-7<br/>Annahme: 2-4 Wochen"]
  P --> GP{"G-PILOT<br/>Master §10, Freigabe Owner"}
  LEG["LEG-01 rechtliche Prüfung,<br/>Providerprüfung, DSFA-Screening<br/>läuft parallel ab R0"] -.-> GP
  QA["QA-01 Pentest extern<br/>Termin offen"] -.-> GP
```

Regeln zur Zeitachse:

1. Ein Release beginnt erst nach bestandenem Gate des Vorgängers. Vorarbeiten im nächsten Release sind erlaubt, wenn sie das laufende Gate nicht gefährden.
2. LEG-01 und die Beauftragung des Pentests (QA-01) starten früh, weil ihr Ergebnis und ihre Dauer nicht vom Team abhängen.
3. Verzug verschiebt das Folge-Release. Gates werden nicht abgeschwächt, um Termine zu halten (Master §10: Nichterfüllung schränkt Kategorie oder Route ein, Schwellen werden nicht gelockert).

## 4. Änderungsvorschläge gegenüber Master §11

| Nr. | Abweichung | Begründung | Gegenmassnahme |
|---|---|---|---|
| ÄV-01 | OIDC, Mandanten und RLS (IAM-01, DB-01, Gate S1) wandern von S1 nach R2, also hinter den Datenschutz-Kern | Demo-Ziel des Auftraggebers (Charter §13) stellt den Datenschutz-Kern zuerst; Mehrmandantenbetrieb ist vor G-R2 nicht vorgesehen | `tenant_id` ab R0 in jedem mandantenbezogenen Datensatz (Master §05) mit einem Standardmandanten; Mandantenkontext nur serverseitig; kein zweiter Mandant vor G-R2; T05 bleibt Pilot-Gate |
| ÄV-02 | Weitere Anbieter (Azure OpenAI, AWS Bedrock, Vertex AI, Mistral, Schweizer/EU-Hoster) in R2, obwohl P11 sie als «Later» führt | Mehranbieter-Ziel des Inhabers (Charter §9) | Adapter dürfen gebaut werden; eine Route wird erst nach Providerprüfung gemäss Master §09 aktiviert (LEG-01), sonst bleibt sie deaktiviert |
| ÄV-03 | D1 enthält schmale Adapter für echte Anbieter, bevor AUD-01 abgeschlossen ist | Charter §13 verlangt die Adapter im Demo | Echte Anbieter in D1 standardmässig aus; Aktivierung nur nach Entscheid des Auftraggebers, mit dessen Schlüssel und nur mit synthetischen Daten (siehe OP-01) |
| ÄV-04 | Release-Namen R1/R2 kollidieren mit «R1.1, R1.2, R2, R3» in Master §11 «Nach MVP» | Gemeinsame IDs der Feinkonzept-Pakete sind festgelegt | Die Master-Stufen heissen hier «Master-Ausbau R1.1 … R3»; Umbenennung in Master v0.3 vorschlagen (OP-02) |
| ÄV-05 | D1 nutzt eine lokale Passwortanmeldung für den Demo-Administrator, Master §02 schliesst selbst entwickelte Passwortauthentisierung aus | Charter §13 legt das für D1 fest | Nur in D1 bis R1; in R2 durch OIDC ersetzt; in PILOT nicht zulässig |

## 5. Releases im Detail

### 5.1 D1 Demo (15.12.2026)

**Ziel:** Der Auftraggeber sieht am 15.12.2026 abends ein lauffähiges Demo-Produkt. Es verarbeitet nur synthetische Daten, wird nicht produktiv betrieben und zeigt seine Grenzen in der Oberfläche (Charter §13).

| Ticket | Inhalt | Epic | Bezug |
|---|---|---|---|
| D1-01 | Repo-Skelett, uv-Lockfile, CI-Gate (Ruff, mypy, pytest), Start mit einem Befehl | SEC, OPS | Charter §13 Laufzeit/Qualität; Master §12 |
| D1-02 | Contracts: OpenAPI-3.1-Ausschnitt, Pydantic-Modelle, kanonisches Anfrage-/Antwortmodell, Fehlervertrag | API | §06; Charter §9; ST-API-01, ST-API-03 |
| D1-03 | Normalizer mit Offset-Mapping, Regel-Scanner | PRIV | P03; §03 Detektion; ST-RULE-01 bis -09, -11, -13 bis -15 |
| D1-04 | Policy Engine: Datenklassen, BLOCK > REDACT > PSEUDONYMIZE > ALLOW, versionierte Richtlinie, Fail closed | POL | P04; §03 |
| D1-05 | Transformer, Platzhalter je Anfrage, `[REDACTED]`, Egress-Recheck, Antwortprüfung | PRIV | P07; §03 Transformation/Output |
| D1-06 | Detector-Port, optionaler Ollama-Klassifizierer, gekennzeichnete Namensheuristik | PRIV | P03; §03 Detector-Port |
| D1-07 | Provider-Port, Demo-Anbieter ohne Netzwerk (Standard), Adapter OpenAI, Anthropic, Google Gemini | ROUTE | P05; Charter §9, §13 |
| D1-08 | Data Plane: Chat-Completions, Modelle, Privacy-Vorschau mit Grenzen und Headern | API | P06; §06; ST-API-04, -06 bis -10, -16, -17 |
| D1-09 | SQLite: Richtlinienversionen, Protokoll nur Metadaten, API-Schlüssel (Präfix, HMAC, Pepper), Anbieter, Nutzung | DB, AUD, COST | P08; §04 Auth und Schlüssel; Charter §13 Speicher |
| D1-10 | Demo-Administrator (Session-Cookie, CSRF), Control-Plane-Endpunkte, Health | IAM | Charter §13 Anmeldung/Control Plane; §06 Control Plane |
| D1-11 | Oberfläche «Ausprobieren»: Eingabe, Vorschau «Das geht an den Anbieter», Entscheidung, Antwort | UI | §07 User Journey; Charter §12, §13 |
| D1-12 | Oberfläche Verwaltung: Übersicht, Richtlinie, Anbieter, API-Schlüssel, Protokoll, Anmeldung | UI | §07 Admin Screens; Charter §13 |
| D1-13 | End-to-End- und Kanarientests, Demo-Drehbuch, Startanleitung | QA | §10 T08; Charter §13 Qualität |

**Nicht enthalten:** OIDC/SSO, MFA, mehrere Mandanten, PostgreSQL/RLS, Rollenmodell mit Vier-Augen-Prinzip, Supportzugriff, Streaming, Tools, Bilder, Dateien, Azure/Bedrock/Vertex/Mistral, Routing nach Rechtsraum, persistentes Mapping und Reidentifikation, trainierte NER-Modelle und Kalibrierung, Goldset-Messung mit Freigabeschwelle, Lasttest, Pentest, Backups, Retention-Jobs, englische Oberfläche, Self-Service-Onboarding, jedes produktive Deployment (Charter §13).

**Abnahmekriterien:**

1. Frischer Klon startet mit einem Befehl; das Demo-Drehbuch aus D1-13 läuft vollständig mit dem Demo-Anbieter ohne Netzwerk.
2. Alle D1-Tickets sind per Pull Request mit Review gemergt; CI auf `main` ist grün.
3. Synthetischer Text mit Name und E-Mail wird pseudonymisiert (`[PERSON_1]`, `[EMAIL_1]`); IBAN wird zu `[REDACTED]`; AHV-Nummer oder Schlüsselformat führt zu BLOCK, und der Demo-Anbieter verzeichnet keinen Aufruf.
4. Ollama zugeschaltet, aber nicht erreichbar, oder Richtlinie nicht ladbar: Anfrage wird gesperrt, kein Anbieteraufruf (Teil von T03, T16).
5. Ein synthetischer Kanarienwert erscheint weder in SQLite noch in Logs noch in Fehlerantworten (Teil von T08).
6. `stream: true`, `tools`, unbekannte Felder und nicht freigegebene Modell-Aliase werden mit 400 bzw. 403 abgelehnt (Teil von T07).
7. Gespeichert sind nur Präfix und HMAC-Digest der API-Schlüssel; ein widerrufener Schlüssel ergibt 401 (Teil von T06).
8. Jede Seite zeigt die Hinweise «Demo» und «Erkennung nicht lückenlos»; Verwaltungsseiten erfordern Anmeldung; schreibende Aufrufe ohne CSRF-Token werden abgewiesen.
9. Echte Anbieter sind in der Standardkonfiguration deaktiviert (ÄV-03).

**Gate G-D1:** Demo-Abnahme durch den Auftraggeber anhand des Drehbuchs. G-D1 ist kein Release Gate im Sinne von Master §08 oder §10 und gibt keinen Betrieb mit echten Daten frei.

### 5.2 R0 Fundament

**Ziel:** Die Demo-Codebasis wird zur tragfähigen Grundlage. Offene Architekturentscheide sind getroffen, die Lieferkette wird in der CI geprüft, der API-Vertrag ist eingefroren.

| Umfang | Epic/Ticket | Bezug |
|---|---|---|
| ADR-001 bis ADR-008 entschieden, mit Alternativen, Owner und Validierung; ADR-002 (IdP) und ADR-005 (RLS) als Voraussetzung für R2 | ARCH-01 | §02 ADRs; §12 Arbeitsweise 1 |
| Threat Model und Datenflüsse aktualisiert auf den Stand nach D1 | ARCH-01 | §04; §11 S0 |
| Discovery durchgeführt; im Repo nur neutrale Pilotkriterien, Ergebnisse im internen Bereich | DISC-01 | §01 Discovery; Charter §4 |
| Secret-Scan, SCA, SBOM, Lizenzscan, SAST als Merge-Gate | SEC-01 | §04 Supply Chain; §08 CI/CD |
| OpenAPI-3.1-Vertrag reviewt und eingefroren, Fehlervertrag entschieden | API-01 | §06; ST-API-01, ST-API-03 |
| Fake Provider als Testbasis für alle Integrationstests | API-01 | §08 Environments; ST-API-02 |
| Migrationen mit `tenant_id` in allen mandantenbezogenen Tabellen, ein Standardmandant | DB | §05; ÄV-01 |
| Lokale Umgebung mit Docker Compose, Fake Provider, synthetischen Fixtures | OPS | §08 Environments |
| Register der D1-Abkürzungen (Demo-Passwortanmeldung, SQLite, Namensheuristik) mit Ziel-Release | ARCH-01 | Charter §13; ÄV-05 |
| Ergebnis Local-AI-Spike als Grundlage für ADR-003, Struktur des Holdout-Korpus | PRIV-01, QA-01 | §03 Modellvergleich; §10 Erkennungsbenchmark; §12 Erster Sprint |

**Nicht enthalten:** OIDC, RLS, zweiter Mandant (R2); neue Fachfunktionen; Modellbenchmark (R1).

**Abnahmekriterien:**

1. Alle acht ADRs haben den Status «entschieden» und nennen Owner und Validierung.
2. Ein bewusst eingebautes Test-Finding (Fake-Secret, Lizenzverstoss) blockiert den Merge.
3. Der OpenAPI-Vertrag ist reviewt; Vertragstests gegen den Fake Provider sind grün.
4. Alle D1-Tests bleiben grün (Regression).
5. Jede D1-Abkürzung hat einen Eintrag mit Ziel-Release.

**Gate G-R0:** Gate S0 «Pilot-Scope und Architektur freigegeben» plus Done-Kriterium SEC-01 «Pipeline blockiert Findings». Das Gate S1 «Cross-Tenant/Auth Tests grün» folgt in G-R2 (ÄV-01).

**Stand 16.12.2026.** Nur geprüfte Aussagen; massgebend sind die genannten Pull Requests und Dokumente. Ticket-IDs nach `docs/backlog/backlog.json`.

| Umfang R0 | Stand | Nachweis |
|---|---|---|
| ADR-001 bis ADR-008 entschieden (ARCH-01) | teilweise | ADR-001, ADR-005, ADR-006 «Angenommen (Team), vorbehaltlich Freigabe am Phasentor»; ADR-003 angenommen für Stufe 1, Modellwahl nach Benchmark; ADR-007 angenommen ausser E3. ADR-002, ADR-004 und ADR-008 «Vorgeschlagen - Entscheid des Inhabers ausstehend»; ADR-004 ist mit PR #36 als Vorschlag dazugekommen ([ADR-Index](../adr/README.md)) |
| Threat Model und Datenflüsse auf Stand nach D1 (ARCH-01) | teilweise | Threat Model 9.3, 10, LP-11 und LT-06 mit PR #37 bis #39 nachgeführt, dazu Abschnitt 18 (interne Sicherheitsprüfung vom 16.12.2026). Offen: RISK-SEC-19 nach Schritt 3 im Nachtrag zu ADR-017 (PR #33); die Datenflüsse sind nicht geprüft |
| Discovery (DISC-01) | nicht nachgewiesen | keine Pilotkriterien aus einer Discovery; Discovery Summary offen (PRC-048 im Anforderungskatalog Teil B); Ergebnisse gehören in den internen Bereich |
| Lieferkettenprüfungen als Merge-Gate (SEC-01) | teilweise | PR #32 gemergt (16.12.2026), vier Gate-Jobs im Workflow `ci`; Nachbesserungen an den Gate-Prüfungen (SEC-01b) in PR #46. Abnahme 2 («Test-Finding blockiert den Merge») bleibt offen, solange die Jobs nicht Pflicht-Checks im Branch-Schutz von `main` sind: `main` ist nicht geschützt, Rulesets gibt es keine ([Lieferketten-Gate](../infrastructure/lieferketten-gate.md), Abschnitt 10, Punkt 1); einschalten kann das nur der Owner |
| OpenAPI-Vertrag reviewt und eingefroren, Fehlervertrag (API-01) | offen | `packages/contracts/openapi/gateway-v1.yaml` (Entwurf) und `gateway-d1.yaml` liegen vor; Review und Einfrieren sind nicht nachgewiesen |
| Fake Provider als Testbasis (API-01) | teilweise | `tools/fake_provider`, Adaptertests in `tests/integration/providers/`; ob alle Integrationstests ihn nutzen, ist nicht geprüft |
| Migrationen mit `tenant_id`, Standardmandant (DB-02) | teilweise | D1 führt `tenant_id` mit dem festen Wert `t_demo` und legt das Schema beim Start an (ADR-023 AB-1); Migrationen gibt es nicht |
| Lokale Umgebung mit Docker Compose (OPS-02) | teilweise | `compose.yaml` startet das Gateway und optional den Klassifizierer, aber keinen Fake Provider |
| Register der D1-Abkürzungen mit Ziel-Release (ARCH-02) | teilweise | ADR-023 AB-1 bis AB-12 mit Ziel-Release, abgeglichen am 16.12.2026; Ablöseticket aus `backlog.json` bei allen ausser AB-11 und den Kandidatengrenzen von AB-12 (für die Authentisierung des Klassifizierers und für die Kandidatengrenzen der Regelstufe gibt es dort kein Ticket; die Frist der Regelstufe deckt ST-RULE-15). Nicht im Register stehen die engere Platzhalterregel (Nachtrag zu ADR-017, PR #33) und der fehlende Egress-Proxy in D1 (ADR-001 W-03) |
| Local-AI-Spike, Struktur des Holdout-Korpus (PRIV-04) | teilweise | Messumgebung und Rauchtests in `spikes/local-ai/SETUP.md` (nicht die Ziel-Hardware); Holdout-Struktur im Entwurf `docs/research/modelle/evaluationsplan-modellvergleich.md` |

G-R0 ist damit nicht erreicht: Abnahme 1 verlangt alle acht ADRs entschieden, und ohne Branch-Schutz blockiert kein Check den Merge (Abnahme 2).

### 5.3 R1 Datenschutz-Kern und Gateway-API (Ausbau nach D1)

**Ziel:** Datenschutz-Kern und Data Plane erfüllen für einen Mandanten die Abnahmen aus §10; kein ungeprüfter Egress; Audit vor dem ersten echten Provideraufruf.

| Umfang | Epic/Ticket | Bezug |
|---|---|---|
| Regelteil vollständig inkl. Entropieheuristik und begrenzter Base64-Prüfung, Recall-Nachweis Regelteil | PRIV-01 | P03; ST-RULE-01 bis -16 |
| Klassifikator über Detector-Port, Modell-, Runtime-, Schema- und Prompt-Version gepinnt; DE/EN/FR; unbekannte Sprache sperrt | PRIV-01 | P03; §03 Detector-Port, Detektion |
| Modellbenchmark 4B/8B gegen Regel-Baseline mit Holdout-Korpus, dokumentierte Modellwahl | PRIV-01, QA-01 | §03 Modellvergleich; §10 Erkennungsbenchmark; T20 |
| Policy-Compiler, unveränderliche Versionen, Plattform-Minimum, Rollback als neue Aktivierung | POL-01 | P04; §03 Policy-Format |
| Transformation, Kollision mit nutzereigenen Platzhaltern, Egress-Recheck | PRIV-02 | §03 Transformation |
| Output-Filter, keine Reidentifikation | PRIV-03 | P07; §03 Output |
| Modell-Allowlist, OpenAI-kompatibler externer Adapter und lokaler OpenAI-kompatibler Inferenzserver, Secret Store, feste Endpunkte | ROUTE-01 | P05; §02 Lifecycle 6; §04 SSRF |
| Audit-Start und -Abschluss, Schreibrolle ohne UPDATE/DELETE, Retention-Startwert | AUD-01 | P08; §04 Audit; §05 Retention |
| Quoten und Nutzungsübersicht | COST-01 | P08; §04 DoS/Kosten |
| Data-Plane-Stories vollständig (ohne OIDC-Anteil von ST-API-05) | API | P06; ST-API-04 bis -18 |

**Nicht enthalten:** OIDC, RLS, mehrere Mandanten, Vier-Augen-Freigabe, weitere Anbieter (R2); Staging, Backups (PILOT).

**Abnahmekriterien:**

1. Deterministische Sicherheitsfixtures (Regeln, Fail closed, Kanarien) sind grün.
2. Für jede Fehlerklasse aus T03, T10, T14 und T16 wird kein Provideraufruf bzw. keine Antwortfreigabe nachgewiesen.
3. Der Fake Provider empfängt in allen Kanarientests nur erlaubten transformierten Inhalt.
4. Der Modellbenchmark ist mit Messwerten, Konfidenzintervallen und Grenzen dokumentiert. Verfehlte Startziele aus §10 führen zur Einschränkung von Kategorie oder Route, nicht zu tieferen Schwellen.
5. Echte Anbieter werden erst nach grünem T14 aktiviert (Master §11: AUD-01 vor erstem echten Provideraufruf).

**Gate G-R1:** Gate S2 «deterministische Securityfixtures grün» und Gate S3 «kein ungeprüfter Egress, Fail-closed Tests».

### 5.4 R2 Mandanten, PostgreSQL mit RLS, OIDC, weitere Anbieter

**Ziel:** Mehrere Mandanten mit serverseitiger Trennung, Anmeldung über einen Identity Provider, Rollen gemäss §04 und weitere Anbieter ohne stillen Wechsel von Anbieter oder Rechtsraum.

| Umfang | Epic/Ticket | Bezug |
|---|---|---|
| OIDC Code + PKCE, serverseitige Session, MFA für Admins über den IdP; Ablösung der Demo-Anmeldung | IAM-01 | P01; §04 Auth; ADR-002; ÄV-05 |
| Servicekonten mit Scopes, Rotation, Widerruf | IAM-01 | P01; §06 Control Plane |
| Mandanten- und Teamzuordnung aus vertrauenswürdiger Identität | IAM-01, DB-01 | P02; ST-API-05 |
| PostgreSQL mit RLS (`ENABLE`, `FORCE`), getrennte DB-Rollen, Kontext je Transaktion | DB-01 | §05 Tenant Enforcement; ADR-005 |
| Rollenmodell, Vier-Augen-Freigabe für Lockerungen | POL-01, IAM-01 | §03 Policy; §04 Rollen und Rechte |
| Adapter Azure OpenAI, AWS Bedrock, Vertex AI, Mistral, Schweizer/EU-Hoster; Region je Route dokumentiert | ROUTE-02 | Charter §9; P11; §05 `provider_configs`; ÄV-02 |
| Webchat gemäss User Journey, Verwaltung mit Rollen, Policy-Vergleich, Audit-Filter, CSV-Export mit Schutz vor Formel-Injection | UI-01 | P06; P10; §07 |
| Englische Oberfläche | UI-01 | §07 Navigation |
| Löschauftrag für Mandanten-Offboarding | DB-01 | §05 Retention; T12 |
| Zähler für Quoten über mehrere Mandanten | COST-01 | P08; §02 Stack |

**Nicht enthalten:** Staging, IaC, Backup/Restore, Pentest, Verträge (PILOT); Supportzugriff (OP-07); Master-Ausbau R1.1 bis R3.

**Abnahmekriterien:**

1. Negative Cross-Tenant-Tests für jede Route sind grün, inkl. Poolwechsel, Jobs und Exporte (T05).
2. Token-, Scope- und Rollenmatrix ist grün (T06).
3. Policy-Aktivierung mit Lockerung ohne zweiten Freigeber wird abgewiesen (T09).
4. Neue Anbieter erfüllen T07 und T10; jede neue Route ist bis zur Providerprüfung deaktiviert.
5. Die End-to-End-Use-Cases aus §07 laufen über die Oberfläche.

**Gate G-R2:** Gate S1 «Cross-Tenant/Auth Tests grün» und Gate S4 «End-to-end Use Cases».

### 5.5 PILOT (Release Candidate und begrenzter Pilot)

**Ziel:** Begrenzter Pilot mit freigegebenen Low-Risk-Workflows nach unabhängiger Prüfung und Freigabe durch den Owner. Keine Hochrisikodaten (§10, §11 S6–7).

| Umfang | Epic/Ticket | Bezug |
|---|---|---|
| Teil A: Staging, IaC-Review, Netzwerkdiagramm, Backup/Restore (RPO ≤ 24 h, RTO ≤ 4 h als Ziel), Rollback | OPS-01 | P09; §08 Baseline, CI/CD, Release Gate |
| Teil A: Beobachtbarkeit nur mit Metadaten, Alarme, Runbooks | OPS-01 | §08 Beobachtbarkeit |
| Teil A: Hosting mit Schweizer Rechenzentrum als Ziel (Variante A) | OPS-01 | P09; §08 Varianten |
| Teil B: DAST, unabhängiger Pentest, Fixliste, Behebung | QA-01 | §04 Grenzen; §10 Release Gates |
| Teil B: Verträge, Auftragsbearbeitung, TOM, Unterauftragsbearbeiter, Providerprüfung, DSFA-Screening, rechtliche Prüfung | LEG-01 | §09; Charter §4, §9 |
| Teil B: Incident-Verantwortliche und Kontaktkanal benannt | OPS-01, LEG-01 | §04 Incident Response |
| Teil B: Low-Risk-Pilot, Feedback, Abnahmebericht | PILOT-01 | §11; §12 Arbeitsweise 6 |
| Nur bei On-Prem (Variante B): Offline-Installation, Upgrade-Test, SBOM für Kunden | OPS-01 | §08 Release Gate; T15 |

**Nicht enthalten:** Dateien/OCR, reversible Mappings, SAML/SCIM, MCP/Agentenkontrolle (P11, Master-Ausbau); besonders schützenswerte Daten; abgefangene Endkunden-Apps der Anbieter (Charter §9).

**Abnahmekriterien:**

1. Alle Must-Anforderungen P01–P09 sind umgesetzt (Tabelle 7).
2. T01–T14 und T16–T20 bestanden, T15 nur bei On-Prem.
3. Keine offenen kritischen oder hohen Security-Findings ohne Behebung; unabhängiger Security-Review liegt vor.
4. Benchmark nachvollziehbar dokumentiert; Datenschutz- und Providerfreigabe liegt vor.
5. Review durch Product, Engineering, Security und Privacy Owner; Pilotteilnehmende bestätigen den Scope.
6. Testberichte und Nachweise im Repo, ohne Rohdaten.

**Gates:** G-RC prüft die Liste aus Master §08 Release Gate (Tabelle 8). G-PILOT prüft Master §10 Release Gates und verlangt die Freigabe durch den Owner (Gate S6–7).

## 6. Gegenüberstellung D1 und PILOT

| Bereich | D1 | PILOT | Status für PILOT |
|---|---|---|---|
| Daten | nur synthetisch | Low-Risk-Workflows, keine Hochrisikodaten | offen (Freigabe Owner) |
| Betrieb | lokal, ein Prozess, kein Deployment | Staging und Pilotumgebung, Schweizer Hosting als Ziel | offen (Hosting-Entscheid) |
| Anmeldung | Demo-Administrator mit Passwort | OIDC, MFA für Admins | nicht in D1, R2 |
| Mandanten | einer, ohne RLS | mehrere, PostgreSQL mit RLS | nicht in D1, R2 |
| Erkennung | Regeln, optional Ollama, Namensheuristik | Regeln plus gewähltes lokales Modell DE/EN/FR | Teil in D1, R1 |
| Benchmark | keiner | Holdout-Messung gemäss §10 | offen (Ergebnis nicht vorhersagbar) |
| Entscheidung, Transformation, Output | enthalten (Startwerte §03) | enthalten, kalibrierte Schwellen | Teil in D1, R1 |
| Anbieter | Demo-Anbieter; OpenAI, Anthropic, Gemini standardmässig aus | nur geprüfte und freigegebene Routen | offen (Providerprüfung) |
| Audit | Metadaten in SQLite | Start/Abschluss, Schreibrolle, Retention | Teil in D1, R1 |
| Policy-Freigabe | Versionierung | Vier-Augen-Prinzip | nicht in D1, R2 |
| Backup/Restore, Runbooks | nicht enthalten | Restore-Protokoll, Runbooks | nicht in D1, PILOT Teil A |
| Pentest | nicht enthalten | unabhängiger Pentest mit Fixliste | **offen** |
| Rechtliche Prüfung, Verträge, DSFA-Screening | nicht enthalten | erforderlich vor Pilot | **offen** |
| Incident-Kontakte | nicht enthalten | benannt | offen |

Pentest und rechtliche Prüfung kann das Team nicht ersetzen (Charter §9). Bis zu ihrem Abschluss ist PILOT nicht freigegeben.

## 7. Anforderungen P01–P11 je Release

| Anforderung | Teil in | Vollständig in |
|---|---|---|
| P01 OIDC, API-Keys, Scopes, Rotation, Widerruf | D1 (Keys, Widerruf) | R2 |
| P02 Mandant aus vertrauenswürdiger Identität | R0 (`tenant_id`) | R2 |
| P03 hybride Erkennung DE/EN/FR | D1 | R1 |
| P04 Aktionen, Priorität, Policy-Version | D1 | R1 |
| P05 externer und lokaler OpenAI-kompatibler Adapter | D1 | R1 |
| P06 Text-API und Webchat ohne Tools/Streaming | D1 | R2 (Webchat gemäss §07) |
| P07 Ergebnisfilter, keine Reidentifikation | D1 | R1 |
| P08 Audit, Nutzung, Limits, Policy-Historie | D1 | R2 (mehrere Mandanten) |
| P09 CH-Hosting, optional Single-Tenant ohne Telemetrie | – | PILOT |
| P10 Dry-run, Policy-Vergleich, CSV-Export | D1 (Vorschau) | R2 |
| P11 Later | R2 (nur weitere Provider, ÄV-02) | nicht geplant |

## 8. Nachweise für G-RC und G-PILOT

| Nachweis | Quelle | Erstellt in | Stand heute |
|---|---|---|---|
| Security Scan, SBOM | §08 | R0 laufend, Bericht zu G-RC | offen |
| Secret-Rotation | §08, T12 | R2, Übung zu G-RC | offen |
| Netzwerkdiagramm, IaC-Review, Rollback | §08 | PILOT Teil A | offen |
| Restore-Protokoll | §08, T12 | PILOT Teil A | offen |
| Region- und Unterauftragsbearbeiterliste | §08, §09 | LEG-01 | offen |
| Pentest-Fixliste | §08, §10 | QA-01 | offen |
| Incident-Kontakte | §08, §04 | PILOT Teil B | offen |
| Benchmark | §10 | R1, Wiederholung bei Modellwechsel | offen |
| Datenschutz- und Providerfreigabe | §10, §09 | LEG-01 | offen |
| Testnachweis T01–T20 | §10 | je Release, gesammelt zu G-PILOT | offen |

## 9. Testnachweis T01–T20 je Release

| Test | Erster Teilnachweis | Voll ab | Anmerkung |
|---|---|---|---|
| T01 Kategorien DE/EN/FR | D1 (Regeln) | R1 | Namen in D1 nur Heuristik |
| T02 Unicode, Spans, Überlappungen | D1 | R1 | ST-RULE-01 bis -03, -14 |
| T03 Detector/Policy/Auditstart down | D1 | R1 | |
| T04 Output mit neuen Daten, Toolcall | D1 | R1 | |
| T05 Cross-Tenant | – | R2 | ÄV-01 |
| T06 Scope, JWT, widerrufener Key | D1 (Key) | R2 | JWT erst mit OIDC |
| T07 SSRF, nicht freigegebenes Modell, Felder | D1 | R1, R2 für neue Anbieter | |
| T08 Kanarien in allen Speichern | D1 (SQLite, Logs, Fehler) | R2 | PostgreSQL, Zähler, Backups später |
| T09 Policy publish/rollback, Approval | D1 (Version) | R2 | Approval mit Rollen |
| T10 Provider-Timeout, 429, ungültig | D1 (Demo-Anbieter) | R1 | |
| T11 Last, Quoten | D1 (Grössenlimits) | R2 | |
| T12 Restore, Löschung, Rotation | R2 | PILOT Teil A | |
| T13 Injection | D1 | R1 | |
| T14 Auditabschlussfehler | R1 | R1 | Bedingung für echte Anbieter |
| T15 Offline On-Prem | – | PILOT (nur Variante B) | |
| T16 Inferenzdienst-Ausfall | D1 | R1 | |
| T17 Injection und falsche Spans im Klassifikator | D1 | R1 | |
| T18 Überlänge, Modellwechsel, parallele Mandanten | D1 (Überlänge) | R2 | |
| T19 Canaries am Inferenzserver | R1 | R1 | |
| T20 Kandidatenvergleich, Rollback | R0 (Spike) | R1 | |

## 10. Auswirkungen auf das Backlog

1. `backlog.md` und `backlog.json` verwenden die Release-Zuordnung aus Abschnitt 5; ein Ticket ohne Release ist ein Fehler.
2. Neues Ticket ROUTE-02 (weitere Anbieter) in R2; ROUTE-01 bleibt in R1.
3. PRIV-01 wird in Regelteil (D1/R1) und Klassifikatorteil (D1-06/R1) geteilt, wie in Epic 02 vorgeschlagen.
4. R0 enthält ein Ticket für das Register der D1-Abkürzungen; jede Abkürzung bekommt ein Ablöseticket.
5. LEG-01 und die Beauftragung von QA-01 werden ab R0 als laufende Tickets geführt, nicht erst in PILOT.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Echter Anbieteraufruf in der Demo D1 (ÄV-03) | a) nur Demo-Anbieter; b) zusätzlich ein echter Aufruf mit Schlüssel des Auftraggebers und synthetischem Text | a als Standard; b nur auf ausdrücklichen Entscheid des Auftraggebers |
| OP-02 | Kollision der Release-Namen mit Master §11 «Nach MVP» (ÄV-04) | a) Präfix «Master-Ausbau» wie hier; b) Umbenennung in Master v0.3 | b, bis dahin a |
| OP-03 | Identity Provider (ADR-002) muss vor Start R2 feststehen | Entscheid des Auftraggebers (Master «Entscheidungen») | Entscheid bis G-R0 |
| OP-04 | Hosting-Anbieter Schweiz für Staging und Pilot | Entscheid des Auftraggebers | Entscheid bis G-R2, damit PILOT Teil A starten kann |
| OP-05 | Pilot als SaaS (Variante A) oder On-Prem (Variante B) | A, B oder beide | A für den ersten Pilot; B erhöht den Umfang um T15 und Offline-Tests |
| OP-06 | Termin und Anbieter für Pentest, Termin der rechtlichen Prüfung | extern, Dauer nicht durch das Team steuerbar | Anfrage ab R0 starten; Zeitachse nach Rückmeldung anpassen |
| OP-07 | Supportzugriff (§04) ist keinem Release zugeordnet | R2 oder nach PILOT | nach PILOT; bis dahin kein Supportzugriff auf Mandantendaten |
| OP-08 | Dauern aller Releases sind Annahmen auf Basis der Teamannahme aus §11 | Neuschätzung nach G-D1 | gemeinsame Schätzung nach G-D1 mit tatsächlicher Teamgrösse |
