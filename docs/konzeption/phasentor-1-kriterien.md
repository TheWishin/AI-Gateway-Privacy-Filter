# Kriterienkatalog Phasentor 1 (Gate 1): Abschluss Konzeption und Start Demo-Schnitt D1

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 «ADRs (vor Build)», §11 Phase S0 und Gate, §12 «Erster Sprint: erwartete Lieferobjekte», §10 «Release Gates», §08 «Release Gate», §04 «Grenzen»; Team Charter §13 Demo-Schnitt D1

## 1. Zweck und Prüfmethode

Dieses Dokument ist die Entscheidungsgrundlage für den Owner LeLu KLG: Darf die Konzeptionsphase mit Gate 1 abgeschlossen und die Umsetzung des Demo-Schnitts D1 (Charter §13) begonnen werden? Es trennt Kriterien vor D1-Start, vor Pilot und vor Produktivbetrieb. Erstellt von der Rolle Qualitäts- und Freigabeverantwortlicher.

Regeln für den Erfüllungsstand:

1. **erfüllt**: Ein im Repository vorhandenes Dokument deckt das Kriterium im geforderten Reifegrad ab. Für Gate 1 genügt der Reifegrad «Entwurf», wo Master v0.2 §12 Entwürfe verlangt (Annahme).
2. **teilweise**: Ein vorhandenes Dokument deckt einen benannten Teil ab; die Lücke steht in der Bemerkung.
3. **offen**: Kein Dokument belegt das Kriterium. Vorarbeiten werden in der Bemerkung genannt, ändern den Stand aber nicht.
4. Belegpfade sind relativ zur Repository-Wurzel. Jeder Pfad wurde am 15.12.2026 gegen 00:45 MEZ auf Existenz geprüft (Dateiliste, Abschnittsüberschriften und gezielt gelesene Stellen). Ein vollständiges inhaltliches Fachreview jedes Belegdokuments hat nicht stattgefunden.
5. Was nur im privaten Arbeitsbereich liegt (Discovery, Preise, Verträge), gilt hier als nicht belegt. Es wird im öffentlichen Repository nicht referenziert.
6. Kriterien-IDs sind stabil: `G1-nn` vor D1-Start, `GP-nn` vor Pilot, `GB-nn` vor Produktivbetrieb.

## 2. Übersicht

| Stufe | Kriterien | erfüllt | teilweise | offen |
|---|---|---|---|---|
| Vor D1-Start (Abschnitt 3) | 29 | 12 | 9 | 8 |
| Vor Pilot (Abschnitt 4) | 20 | 0 | 0 | 20 |
| Vor Produktivbetrieb (Abschnitt 5) | 14 | 0 | 0 | 14 |

Kernbefunde:

- Kein einziger der acht von Master v0.2 §02 vor dem Build verlangten ADRs liegt als Datei vor. `docs/adr/` enthält nur `ADR-000-vorlage.md` und `README.md`; der Index führt ADR-001 bis ADR-008 mit Status «geplant».
- Architektur, Threat Model, Dateninventar, Sicherheitsinvarianten und OpenAPI-Entwurf liegen als Entwürfe vor.
- Die CI prüft nur Repository-Hygiene, Tests laufen noch keine. `main` hat keinen Branch-Schutz.
- Für den Gemini-Adapter (D1-Umfang) gibt es keine Spezifikation.
- Messungen sind offen: Erkennungsbenchmark, Latenz und Kapazität auf Referenzhardware, Modellwahl. Der Local-AI-Spike lief auf einem CPU-Container mit 144 synthetischen Texten; Qwen3 wurde nur in Rauchtests geprüft.

## 3. Kriterien vor D1-Start (Gate 1)

### 3.1 Architekturentscheide

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| G1-01 | ADR-001 Modularer Monolith als Entwurf (D1: ein Prozess, API und Weboberfläche) | §02 ADRs, §12 Erster Sprint, Charter §13 Laufzeit | offen | – | Index `docs/adr/README.md`: Status «geplant». Optionen vorbereitet in `docs/architecture/architekturvalidierung.md` §11 |
| G1-02 | ADR-003 Stufe 1 als Entwurf: Detector-Port, Inferenzadapter, Entscheidungskriterien; Modellwahl erst nach Benchmark | §02 ADRs, §03 Detector-Port, Charter §13 Erkennung | offen | – | Empfehlung liegt vor in `docs/architecture/lokale-ki-architektur.md` §15, ADR-Datei fehlt |
| G1-03 | ADR-007 Schlüsselmanagement als Entwurf, mindestens D1-Teil: Gateway-API-Schlüssel mit Präfix, HMAC und Pepper; Ablage der Anbieterschlüssel des Kunden | §02 ADRs, §04 Auth und Schlüssel, Charter §13 Anmeldung | offen | – | Anforderungen im Threat Model §9, ADR-Datei fehlt |
| G1-04 | Dokumentierte Abweichungen von D1 gegenüber der Spezifikation: SQLite statt PostgreSQL mit RLS, lokaler Demo-Administrator mit Passwort statt OIDC, ein Mandant | §12 Einleitung (Widersprüche als ADR/Issue), §02 Stack (keine selbst entwickelte Passwortauthentisierung), Charter §3 Nr. 8 | offen | – | Als Annahme erwähnt in `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (A6) und `docs/quality/suiten/mandantentrennung-datenbank.md` (OP-8); ein ADR oder Issue fehlt |
| G1-05 | Frontend-Entscheid Vite-SPA mit Session im Gateway gegenüber Next.js | §02 Stack, Charter §5 H5, Charter §13 Laufzeit | offen | – | Bewertung in `docs/ux/ux-konzept.md` §6.1; ADR-Kandidat 009 in `docs/architecture/architekturvalidierung.md` §11 ohne Datei |

### 3.2 Architektur, Sicherheit, Datenschutz

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| G1-06 | Zielarchitektur mit C4-Kontext-, Container- und Komponentensicht | §12 Erster Sprint (C4-Containerdiagramm) | erfüllt | `docs/architecture/architekturvalidierung.md` | Abschnitt 4.1 bis 4.3, Mermaid |
| G1-07 | Request Lifecycle mit Fehlerpfaden und fail closed | §02 Request Lifecycle, §03 Fail closed | erfüllt | `docs/architecture/architekturvalidierung.md` | Abschnitt 5, Fehlerpfad-Matrix 5.4 |
| G1-08 | Threat Model als Entwurf | §11 S0, §12 Erster Sprint, §04 | erfüllt | `docs/security/threat-model.md` | Interner Entwurf, nicht extern geprüft |
| G1-09 | Sicherheitsinvarianten als Review-Checkliste für Pull Requests | Charter §13 Qualität, §04 | erfüllt | `docs/security/sicherheitsinvarianten.md` | PR-Checkliste Abschnitt 4 |
| G1-10 | Dateninventar | §12 Erster Sprint | erfüllt | `docs/security/dateninventar.md` | Liegt unter `security/`, nicht unter `privacy/` |
| G1-11 | Datenflüsse und Datenschutz-Design | §11 S0 (Datenflüsse), §09 | erfüllt | `docs/privacy/datenschutz-design.md` | Abschnitt 3; technischer Entwurf, keine Rechtsprüfung |
| G1-12 | Log-Regeln und Audit-Ereignisse nur mit Metadaten | §04 Audit und Fehler, Charter §13 Speicher | erfüllt | `docs/design/observability/log-regeln-und-schwaerzungsfilter.md`, `docs/design/observability/audit-ereignisse.md` | Demo-Annahmen im Log-Dokument, Abschnitt zum Demo-Schnitt |
| G1-13 | Liste der Bibliotheken und Modelle mit Lizenz, Version, Sicherheitsstatus und Update-Strategie | §12 Erster Sprint | erfüllt | `docs/architecture/tech-stack-und-lizenzen.md` | Erstfassung; Lizenz des Repositorys selbst ist nicht entschieden |

### 3.3 Verträge und Fachentwürfe für den D1-Umfang

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| G1-14 | OpenAPI-3.1-Entwurf mit den D1-Endpunkten, vor Implementierung reviewt | §06 Einleitung, §12 Erster Sprint, Charter §13 Data/Control Plane | teilweise | `packages/contracts/openapi/gateway-v1.yaml`, `docs/architecture/api-vertrag.md` | Validiert (Abschnitt 2 des Vertragsdokuments). Offen: Review durch eine zweite Rolle; Routen für die Anmeldung fehlen (GAP-API-03 laut `docs/ux/ux-konzept.md` §3.1) |
| G1-15 | Vertragsnotiz Chat-Completions und Fehlerkatalog | §06 Data Plane, Fehlervertrag | erfüllt | `docs/design/api/chat-completions.md`, `docs/design/api/fehlerkatalog.md` | – |
| G1-16 | Erkennungsregeln für alle D1-Klassen spezifiziert | Charter §13 Erkennung, §03 Detektion | teilweise | `docs/backlog/stories/epic-02-erkennung-regeln.md` | AHV, IBAN, Luhn, E-Mail, Telefon, Secrets, Normalisierung vorhanden. Es fehlen IP-Adressen, Vertraulichkeitsmarker, eigene Begriffe der Richtlinie und die gekennzeichnete Namensheuristik |
| G1-17 | Entscheidungslogik BLOCK > REDACT > PSEUDONYMIZE > ALLOW mit Standardwerten | §03 Datenklassen, Policy-Format | teilweise | `spikes/policy/policy-evaluation/evaluate.py`, `spikes/policy/policy-schema/validate_policy.py` | Nur Prototypen, kein Konzeptdokument unter `docs/` |
| G1-18 | Ausgabeschema und Validierung des lokalen Klassifizierers (optional in D1) | §03 Lokaler KI-Classifier | erfüllt | `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md` | Prototyp `spikes/classifier-design/output-schema-validation/validate_output.py` |
| G1-19 | Kanonisches Modell, Adapter-Port und Adapter-Spezifikationen für OpenAI, Anthropic und Google Gemini | Charter §9 Mehranbieter, Charter §13 Anbieter | teilweise | `docs/design/providers/kanonisches-anfrage-und-antwortmodell.md`, `docs/design/providers/port-provider-adapter-und-fehlerklassen.md`, `docs/providers/openai/adapter-spezifikation.md`, `docs/providers/anthropic/adapter-spezifikation.md` | Spezifikation für Gemini fehlt |
| G1-20 | Demo-Anbieter ohne Netzwerk als Standard und Fake Provider für Tests | §11 (Fake Provider bis Egress-Gates aktiv), Charter §13 Anbieter | teilweise | `docs/quality/teststrategie.md` | Fake Provider als Test-Double in Abschnitt 6; der für Nutzer sichtbare Demo-Anbieter ist nicht beschrieben |
| G1-21 | Oberfläche für alle D1-Bereiche: Ausprobieren mit Vorschau, Übersicht, Richtlinie, Anbieter, API-Schlüssel, Protokoll, Anmeldung | Charter §13 Oberfläche, §07 | teilweise | `docs/ux/ux-konzept.md`, `docs/ux/screens/user/datenschutz-vorschau.md`, `docs/ux/screens/user/chat-ansicht.md`, `docs/ux/screens/admin/anbieter-und-modellrouten.md` | Wireframes für Richtlinie, Protokoll, API-Schlüssel in UX-Konzept §5. Anmeldung ist nur für OIDC entworfen; der lokale Demo-Login fehlt |
| G1-22 | Designsystem und Texte nach Hausstil | Charter §12 | erfüllt | `docs/ux/designsystem/tokens-und-kontrastnachweis.md`, `docs/ux/texte/schreibregeln.md` | – |

### 3.4 Planung, Prozess, Qualität

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| G1-23 | Anforderungskatalog und Gap-Analyse; Widersprüche dokumentiert | §12 Arbeitsweise 1, Charter §3 Nr. 8 | erfüllt | `docs/requirements/anforderungskatalog-teil-a.md`, `docs/requirements/anforderungskatalog-teil-b.md`, `docs/requirements/gap-analyse-entwurf-a.md`, `docs/requirements/gap-analyse-entwurf-b.md` | Viele Gaps sind dokumentiert, aber noch nicht entschieden |
| G1-24 | Priorisiertes D1-Backlog mit Akzeptanzkriterien, Abhängigkeiten und Grobschätzung für alle D1-Bereiche | §12 Erster Sprint, §11 Backlog | teilweise | `docs/backlog/stories/epic-01-gateway-api.md`, `docs/backlog/stories/epic-02-erkennung-regeln.md`, `docs/requirements/anforderungskatalog-teil-b.md` | Zwei Epics mit Grössenangaben; Abhängigkeitsgraph der Spec-Tickets in Teil B §10.1. Es fehlen Stories für Control Plane, Anmeldung, Oberfläche, Audit, Anbieter und Demo-Anbieter |
| G1-25 | Teststrategie mit Unit-, API- und End-to-End-Ebene, erste Testentwürfe | §10, Charter §13 Qualität | teilweise | `docs/quality/teststrategie.md`, `docs/quality/testfaelle/t01-kategorien-de-en-fr.md`, `docs/quality/suiten/kanarien-lecktests.md` | Es fehlen End-to-End-Szenarien zugeschnitten auf D1 und eine Testauswahl für SQLite ohne RLS |
| G1-26 | Engineering-Prozess: Branching, Pull Requests, Reviews, Definition of Done | Charter §5 H8, Charter §13, §12 Arbeitsweise 4 | erfüllt | `docs/process/engineering-handbuch.md` | – |
| G1-27 | CI als Merge-Gate mit Lint, Typprüfung und Tests; Branch-Schutz auf `main` | §08 CI/CD, Charter §13 Qualität | teilweise | `.github/workflows/ci.yml`, `docs/process/engineering-handbuch.md` | Nur Job «repo hygiene». Branch-Schutz laut Handbuch §16 nicht eingerichtet |
| G1-28 | Synthetische Daten technisch geprüft | Leitplanken, Charter §11 | erfüllt | `scripts/check_repo_hygiene.py` | Läuft in der CI |
| G1-29 | Owner-Entscheide für D1 gefällt: Abschnitt 6 dieses Dokuments, Echtanbieter im Demo, Lizenz des Repositorys | Master «Entscheidungen des Auftraggebers», Charter §13 | offen | – | Vorlagen in Abschnitt 8; Lizenzfrage OP-API-12 in `docs/architecture/api-vertrag.md` |

## 4. Kriterien vor Pilot

Kein Kriterium dieses Abschnitts ist erfüllt. Pentest (GP-09) und rechtliche Prüfung (GP-11) sind **offen und nicht ersetzbar**: weder Konzeptdokumente noch interne Reviews, automatische Scans oder KI-gestützte Prüfungen treten an ihre Stelle (Master v0.2 §04 Grenzen, §09, §12 Arbeitsweise 6; Charter §9).

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| GP-01 | ADR-002 Identitätsprovider angenommen | §02 ADRs, §01 P01 | offen | – | Entscheid des Owners nötig |
| GP-02 | ADR-004 Hosting und Provider-Verträge angenommen | §02 ADRs, §08 Varianten | offen | – | Entscheid des Owners nötig |
| GP-03 | ADR-005 RLS und DB-Rollen sowie ADR-006 Auditintegrität angenommen | §02 ADRs, §05 | offen | – | Vorarbeit `docs/architecture/datenmodell-und-mandantentrennung.md` |
| GP-04 | ADR-008 Offline-Deployment (nur bei On-Prem-Pilot) | §02 ADRs, §08 | offen | – | Vorarbeit `docs/design/platform/ops/bereitstellungsvarianten.md` |
| GP-05 | ADR-003 Stufe 2: Modellwahl nach Benchmark, reproduzierbar und rollbackfähig (T20) | §03 Modellvergleich, §10 T20 | offen | – | Spike nur auf CPU; Rauchtests unter `spikes/local-ai/results/smoke/` sind keine Modellwahl |
| GP-06 | Erkennungsbenchmark: mindestens 300 annotierte Texte je DE/EN/FR, Zielwerte erreicht oder Kategorie/Route eingeschränkt | §10 Erkennungsbenchmark | offen | – | Plan in `docs/quality/teststrategie.md` §10; Spike-Datensatz hat 144 Texte |
| GP-07 | Latenz und Kapazität auf Referenzhardware gemessen (p95 bei 2 KiB, 10 parallele Anfragen) | §08 Initiale technische Ziele | offen | – | Planwerte in `docs/requirements/nfr/nfr-latenzbudget.md`; keine Messung auf GPU |
| GP-08 | Tests T01 bis T14 und T16 bis T20 bestanden (T15 bei On-Prem) | §10 Release Gates | offen | – | Testentwürfe für T01, T02, T11, T12 vorhanden, kein Testlauf |
| GP-09 | Unabhängiger Pentest mit Fixliste, keine offenen kritischen oder hohen Befunde | §04 Grenzen, §11 S6–7, §12 Arbeitsweise 6 | offen | – | **nicht ersetzbar** |
| GP-10 | Unabhängiger Security-Review | §10 Release Gates | offen | – | Interne Reviews zählen nicht als unabhängig |
| GP-11 | Rechtliche Prüfung: DSG, Auslandbekanntgabe, Auftragsbearbeitung, Berufsgeheimnisse | §09, LEG-01 | offen | – | **nicht ersetzbar**; Prüfliste in `docs/privacy/datenschutz-design.md` §11 |
| GP-12 | DSFA-Screening durchgeführt und freigegeben | §09 Kundendokumentation, LEG-01 | offen | – | Vorlage `docs/privacy/dsfa-screening-vorlage.md`, nicht ausgefüllt |
| GP-13 | Providerfreigabe je Route: Vertrag, Region, Retention, Training | §09 Vor Providerfreigabe | offen | – | Prozess in `docs/privacy/datenschutz-design.md` §8 |
| GP-14 | Discovery abgeschlossen, Pilot-Scope schriftlich bestätigt, nur Low-Risk-Workflows | §01 Discovery, §11 Gate S0, §10 Release Gates | offen | – | Siehe Änderungsvorschlag ÄV-1 |
| GP-15 | Incident-Verantwortliche und Kontaktkanal benannt, Runbooks vorhanden | §04 Incident Response, §08 Betrieb | offen | – | Technischer Ablauf in `docs/security/threat-model.md` §12; `docs/runbooks/` existiert nicht |
| GP-16 | Recovery-Übung mit Protokoll | §12 Arbeitsweise 6 | offen | – | Testentwurf `docs/quality/testfaelle/t12-restore-loeschung-rotation.md` |
| GP-17 | Kundendokumente: Auftragsbearbeitungsvertrag, TOM-Anhang, Unterauftragsbearbeiterliste | §09 Kundendokumentation | offen | – | TOM-Katalog als Entwurf in `docs/privacy/datenschutz-design.md` §9 |
| GP-18 | MVP-Zielstack umgesetzt: OIDC, PostgreSQL mit RLS, Mandantentrennung, Cross-Tenant-Tests grün (T05, T06) | §11 S1, §05, Charter §13 «Nicht im Demo» | offen | – | D1 deckt das bewusst nicht ab |
| GP-19 | Voraussetzungen vor erstem echten Provideraufruf im Pilot (G-01 bis G-14) erfüllt | §11 (AUD-01), Threat Model §14.2 | offen | – | Liste in `docs/security/threat-model.md` §14.2 |
| GP-20 | Freigaben durch Product, Engineering, Security und Privacy Owner | §10 Release Gates | offen | – | Rollen noch nicht besetzt |

## 5. Kriterien vor Produktivbetrieb

| ID | Kriterium | Quelle | Stand | Beleg | Bemerkung |
|---|---|---|---|---|---|
| GB-01 | Netzwerkdiagramm entspricht dem bereitgestellten Stand | §08 Release Gate | offen | – | Planung in `docs/infrastructure/infrastrukturplanung.md` ist kein Ist-Stand |
| GB-02 | IaC-Review mit Protokoll | §08 Release Gate | offen | – | – |
| GB-03 | Region- und Unterauftragsbearbeiterliste freigegeben | §08 Release Gate, §09 | offen | – | – |
| GB-04 | Restore-Protokoll mit gemessenem RPO und RTO | §08 Release Gate, §08 Ziele | offen | – | Ziele in `docs/requirements/nfr/nfr-verfuegbarkeit-und-wiederherstellung.md` |
| GB-05 | Security-Scan (SCA, SAST, DAST, Secret-Scan) ohne offene kritische oder hohe Befunde | §08 Release Gate, §08 CI/CD | offen | – | – |
| GB-06 | Pentest-Fixliste abgeschlossen, Nachtest je Befund | §08 Release Gate | offen | – | baut auf GP-09 auf, nicht ersetzbar |
| GB-07 | Secret-Rotation nachgewiesen | §08 Release Gate | offen | – | – |
| GB-08 | Rollback nachgewiesen | §08 Release Gate | offen | – | – |
| GB-09 | Testnachweise und Evidence im Repository, ohne Rohdaten | §10 Release Gates | offen | – | – |
| GB-10 | On-Prem: Offline-Installation und Upgrade (T15), SBOM für Kunden | §08 Release Gate | offen | – | nur Variante B |
| GB-11 | Supply Chain: signierte Images, SBOM, Provenance, gepinnte Abhängigkeiten in der CI | §04 Supply Chain, §08 CI/CD | offen | – | Konzept in `docs/architecture/tech-stack-und-lizenzen.md` §8 |
| GB-12 | Alarme für Ausfall Privacy Engine, Audit, unerwarteten Egress, ungewöhnliche Kosten | §08 Beobachtbarkeit | offen | – | – |
| GB-13 | Pilotabnahme dokumentiert (PILOT-01) | §11 Backlog | offen | – | – |
| GB-14 | Explizite Freigabe des produktiven Deploys durch den Owner | §12 Definition of Done, §11 S6–7 | offen | – | Charter §9: kein produktiver Betrieb ohne Freigabe |

## 6. Änderungsvorschläge zur Spezifikation

| Nr. | Vorschlag | Begründung | Wirkung bei Ablehnung |
|---|---|---|---|
| ÄV-1 | Gate S0 aus §11 aufteilen: Gate 1 gibt nur die Architektur für D1 frei; die Freigabe des Pilot-Scopes wandert nach GP-14 | Discovery ist nicht erfolgt; ein Pilot-Scope liesse sich heute nicht belegen | Gate 1 ist No-Go, bis Discovery und Pilot-Scope vorliegen |
| ÄV-2 | ADRs staffeln: vor D1-Start ADR-001, ADR-003 Stufe 1, ADR-007 (D1-Teil), Abweichungs-ADR D1 und Frontend-ADR; ADR-002, -004, -005, -006, -008 vor Pilot | §02 verlangt alle acht vor dem Build. D1 nutzt aber weder IdP noch PostgreSQL noch ein Hosting. ADR-002 und ADR-004 brauchen Entscheide des Owners | Gate 1 ist No-Go, bis alle acht ADRs als Entwurf vorliegen |
| ÄV-3 | Echte Anbieter im Demo bleiben standardmässig aus. Einschalten nur mit Kundenschlüssel, synthetischen Daten und grünen Tests für Audit-Start und -Abschluss, Egress-Allowlist und Schlüssel ohne Logausgabe | Charter §13 erlaubt echte Anbieter. §11 verlangt AUD-01 vor dem ersten echten Provideraufruf. Threat Model §14.2 nennt 14 Voraussetzungen. Der Widerspruch wird hier offengelegt und nicht stillschweigend aufgelöst | D1 läuft nur mit Demo-Anbieter |

## 7. Empfehlung an den Owner

**Empfehlung: Go mit Auflagen** für den Start der Umsetzung von D1, vorausgesetzt ÄV-1 bis ÄV-3 werden angenommen. Für Pilot und Produktivbetrieb ist dieses Dokument **keine** Freigabe: dort sind alle Kriterien offen.

Begründung: Die Grundlagen für sichere Umsetzungsentscheide liegen vor (G1-06 bis G1-13). Die Lücken betreffen Entscheide und Planung, die sich vor den jeweiligen Pull Requests schliessen lassen. Fehlende Messungen betreffen D1 nicht, weil D1 keine Erkennungsqualität zusagt und seine Grenzen sichtbar macht (Charter §13).

Auflagen (jede Auflage ist erfüllt, wenn der Nachweis im Repository liegt):

| Nr. | Auflage | Kriterien | Spätestens |
|---|---|---|---|
| A-1 | ADR-001, ADR-003 Stufe 1, ADR-007 (D1-Teil), Abweichungs-ADR D1 und Frontend-ADR als Entwurf per Pull Request; ADR-Nummern ab 009 vergibt der Integrator | G1-01 bis G1-05 | vor Merge des ersten fachlichen Pull Requests; das Gerüst des Repositorys darf parallel entstehen |
| A-2 | CI um Lint, Typprüfung, Unit- und API-Tests erweitern und als Pflicht-Check setzen; Branch-Schutz auf `main` durch den Owner | G1-27 | vor Merge des ersten fachlichen Pull Requests |
| A-3 | Echte Anbieter gemäss ÄV-3 standardmässig aus; Demo-Anbieter ist Standard; nur synthetische Daten | G1-20, ÄV-3 | durchgehend |
| A-4 | Spezifikation Gemini-Adapter vor dessen Umsetzung; fehlt sie, wird Gemini aus D1 gestrichen | G1-19 | vor dem Pull Request des Gemini-Adapters |
| A-5 | Stories mit Akzeptanzkriterien für Control Plane, Anmeldung, Oberfläche, Audit, Anbieter und Demo-Anbieter; fehlende Erkennungsklassen (IP, Marker, eigene Begriffe, Namensheuristik) ergänzen | G1-16, G1-24 | vor dem jeweiligen Pull Request |
| A-6 | OpenAPI-Entwurf durch eine zweite Rolle reviewen; Routen für den lokalen Demo-Login ergänzen | G1-14, G1-21 | vor dem ersten API-Pull-Request |
| A-7 | Oberfläche zeigt «Demo» und «Erkennung nicht lückenlos»; keine verbotenen Werbeaussagen; keine Bereitstellung ausserhalb lokaler Umgebungen | Charter §13, §12 DoD | Demo-Abnahme |
| A-8 | Entscheid zu Gate 1 mit Datum und Rolle festhalten; GP- und GB-Kriterien in die Freigabe-Checkliste übernehmen | G1-29 | mit dem Entscheid |

No-Go gilt, wenn der Owner ÄV-1 oder ÄV-2 ablehnt (siehe Spalte «Wirkung bei Ablehnung»).

## 8. Offene Punkte

| Nr. | Entscheid des Owners | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Gate 1 | (a) Go mit Auflagen A-1 bis A-8; (b) No-Go bis alle acht ADRs vorliegen; (c) Go ohne Auflagen | (a); (c) widerspricht §02 und §12 |
| OP-2 | Staffelung der ADRs (ÄV-2) | (a) annehmen; (b) alle acht vor D1 | (a) |
| OP-3 | Echte Anbieter im Demo (ÄV-3) | (a) aus, freischaltbar unter Bedingungen; (b) nur Demo-Anbieter; (c) frei nutzbar | (a) |
| OP-4 | Lizenz des öffentlichen Repositorys (OP-API-12) | Optionen im internen Entscheid | vor dem ersten Release-Tag entscheiden |
| OP-5 | Wer nimmt ADRs an | siehe `docs/adr/README.md`, Offene Punkte Nr. 1 | Chefarchitekt/PO, Owner für die ihm zugewiesenen Entscheide |
| OP-6 | Gemini im Demo | (a) mit Spezifikation nach A-4; (b) erst nach D1 | (a), sofern die Spezifikation rechtzeitig vorliegt |

Annahmen dieses Dokuments: Reifegrad «Entwurf» genügt für Gate 1 (Abschnitt 1, Regel 1); D1 ist kein Pilot und verarbeitet keine echten Daten (Charter §13).

## 9. Auswirkungen auf das Backlog

- ARCH-01 aufteilen: Tickets `type:adr` für die fünf ADRs aus A-1 vor D1, die übrigen fünf ADRs vor Pilot.
- SEC-01 erweitern: CI-Jobs und Branch-Schutz (A-2).
- ROUTE-01: Ticket Gemini-Adapter-Spezifikation (A-4); Ticket Demo-Anbieter als für Nutzer sichtbarer Standard (G1-20).
- Neue Stories für die D1-Bereiche aus A-5; Erweiterung Epic 02 um IP, Marker, eigene Begriffe, Namensheuristik.
- API-01: Review des OpenAPI-Entwurfs und Login-Routen (A-6).
- QA-01, LEG-01, OPS-01: GP- und GB-Kriterien als Abnahmepunkte übernehmen; Pentest und rechtliche Prüfung als eigene Tickets mit externer Vergabe.
