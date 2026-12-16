# Freigabe-Checkliste vor Pilot und Produktivbetrieb

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §10 Release Gates und Testmatrix (T01–T20), §08 Release Gate, §09 Kundendokumentation und Providerfreigabe, §04 Incident Response und Grenzen, §12 Arbeitsweise 6 · Rolle: Qualitäts- und Freigabeverantwortlicher, Team Gateway AI

## 1. Zweck und Lesehilfe

Diese Checkliste ist das Abhakformular für zwei Freigaben: den Pilot mit Design-Partnern und den späteren Produktivbetrieb. Sie fasst die Nachweise aus Spezifikation und Konzeptdokumenten zusammen und verweist auf diese, statt sie zu wiederholen.

Erfüllungsstand heute: **kein Punkt ist erfüllt.** Es gibt noch keinen Produktcode, keine Zielumgebung und keine Verträge. Alle Kästchen stehen deshalb auf `[ ]`. Abgehakt wird ein Punkt erst, wenn der genannte Nachweis am genannten Ablageort liegt und die verantwortliche Rolle ihn im Release-Ticket bestätigt hat.

Nicht Gegenstand: der Demo-Schnitt D1 (Team Charter §13). D1 ist kein Release, verarbeitet nur synthetische Daten und wird nicht produktiv betrieben. Keiner der Punkte unten ist Voraussetzung für die Demo. Umgekehrt ersetzt die Demo keinen Punkt.

### 1.1 Stufen

| Kürzel | Bedeutung |
|---|---|
| P | vor dem Pilot zwingend (Pilot-Gate G3, `docs/process/engineering-handbuch.md` 12.4; `docs/quality/teststrategie.md` Abschnitt 12) |
| P+B | vor dem Pilot zwingend und vor dem Produktivbetrieb erneut nachzuweisen (aktueller Stand, Zielumgebung) |
| B | erst vor dem Produktivbetrieb zwingend |
| OP | zusätzlich für Variante B, Single-Tenant On-Prem (§08 Varianten) |
| vEP | spätestens vor dem ersten echten Provideraufruf, also schon vor dem Pilot (§11 AUD-01; Threat Model 14.2) |

**Annahme:** Die Spezifikation unterscheidet Pilot und Produktivbetrieb nicht ausdrücklich (§04 «produktiver Pilot», §10 «Release Gates», §11 «begrenzter Pilot»). Hier gilt: Pilot = begrenzter Betrieb mit schriftlich bestätigtem Low-Risk-Scope bei wenigen Design-Partnern. Produktivbetrieb = allgemeiner Vertrieb nach ausgewertetem Pilot.

### 1.2 Markierungen

- **NE – nicht ersetzbar.** Unabhängiger Pentest, unabhängiger Security-Review und juristische Prüfung werden durch keine interne Prüfung, keinen Agenten-Review und keine Selbstauskunft ersetzt (§04 Grenzen; §10; engineering-handbuch Abschnitt 15 «Grenze der Agenten-Reviews»).
- **«rechtliche Prüfung erforderlich»** steht bei jedem rechtlichen Punkt. Die Angaben sind Sachstand aus `docs/privacy/datenschutz-design.md` (Abschnitt 11, JP-01 bis JP-18), keine Rechtsberatung.

### 1.3 Ablageorte

| Kürzel | Ort | Inhalt |
|---|---|---|
| A-PUB | öffentliches Repo, `docs/quality/evidence/<release>/` (Annahme zum Pfad, wie T12-Testentwurf Abschnitt 10) | Testberichte und Zusammenfassungen ohne Rohwerte, ohne Schwachstellendetails, ohne Umgebungsdetails |
| A-OPS | privates Betriebs-Repo (`docs/infrastructure/infrastrukturplanung.md` Abschnitt 14 und 19) | umgebungsspezifische Protokolle, IaC-Plan, Netzwerkdetails |
| A-SEC | vertraulicher Sicherheitsbereich gemäss `SECURITY.md`-Meldeweg (engineering-handbuch Abschnitt 3) | Pentest- und Review-Berichte, offene Befunde mit Angriffsweg |
| A-LEG | interner Vertrags- und Rechtsbereich, nicht im Repo | Verträge, juristische Beurteilungen, Scope-Bestätigungen der Pilotkunden |
| A-REL | Release-Ticket (engineering-handbuch 12.5) | Freigabevermerke mit Rolle, Datum und Verweis auf den Nachweis |

Die Trennung öffentlich/privat ist noch nicht entschieden (GAP-PROC-05, E-QA-02). Die Spalte «Ablage» folgt der dort empfohlenen Option (b).

### 1.4 Ablauf

```mermaid
flowchart LR
  RC["RC-Gate G2<br/>Tests, Scans, Restore"] --> PT["Unabhängiger Pentest<br/>und Security-Review (NE)"]
  PT --> FX["Fixliste abgearbeitet,<br/>Nachtest"]
  RC --> LG["Verträge, Datenschutz-<br/>und Providerfreigabe (NE)"]
  FX --> PG{"Pilot-Gate G3<br/>alle P-Punkte"}
  LG --> PG
  PG -->|"vier Freigaben + Owner"| PI["Pilot, Low-Risk-Scope"]
  PI --> AW["Pilotauswertung"]
  AW --> BG{"Produktiv-Gate<br/>alle P+B- und B-Punkte"}
```

## 2. Datenschutz-Freigabe

| Nr. | Erl. | Prüfpunkt | Stufe | Rolle | Nachweis | Ablage | Quelle |
|---|---|---|---|---|---|---|---|
| FC-DS-01 | [ ] | Datenflussdiagramm je Deployment-Variante und Route, abgeglichen mit der tatsächlichen Konfiguration (KD-04) | P+B | Privacy Engineer, Software-Architekt | freigegebenes Diagramm mit Abgleichvermerk | A-PUB (generisch), A-OPS (umgebungsspezifisch) | §09 Kundendokumentation; datenschutz-design 3.4 |
| FC-DS-02 | [ ] | Dateninventar aktuell, jede Senke im Canary-Register | P+B | Privacy Engineer, Security Engineer | Inventar mit Datum; Canary-Register | A-PUB | `docs/security/dateninventar.md`; kanarien-lecktests |
| FC-DS-03 | [ ] | DSFA-Screening für den Plattformbetrieb ausgefüllt; Vorlage für Kunden bereit. Sachstand: Pflicht und Zeitpunkt beim Kunden offen; rechtliche Prüfung erforderlich (JP-12) | P | Privacy Owner | ausgefülltes Screening mit Freigabevermerk | A-LEG | §09; `docs/privacy/dsfa-screening-vorlage.md` |
| FC-DS-04 | [ ] | Rollenqualifikation je Konstellation K1 bis K4 (Kunde verantwortlich, LeLu Auftragsbearbeiter, BYOK, On-Prem mit Support). Sachstand: Entwurf in datenschutz-design 3.2; rechtliche Prüfung erforderlich (JP-01). **NE** | P | Privacy Owner, juristische Stelle (extern) | juristische Beurteilung | A-LEG | §09 Rollen und Datenflüsse |
| FC-DS-05 | [ ] | Retention- und Löschkonzept umgesetzt (Rohtext 0 Tage, Audit 90 Tage, Usage 12 Monate, Backups 30 Tage); Fristen bestätigt. Sachstand: Startvorschlag §05; rechtliche Prüfung erforderlich (JP-09) | P | Datenbank-Architekt, Privacy Engineer | KD-05; Protokoll T12-Löschung; T-PRV-05, T-PRV-07 | A-PUB, A-LEG | §05 Retention; datenschutz-design 6.4 |
| FC-DS-06 | [ ] | Auskunft und Löschung über vorhandene Metadaten durchführbar, ohne nicht gespeicherte Prompts zu rekonstruieren | P | Privacy Engineer, Datenbank-Architekt | Prozessbeschreibung; Testprotokoll T-PRV-06, T-PRV-07 | A-PUB | §09; datenschutz-design 6.5 |
| FC-DS-07 | [ ] | Benchmarkbericht mit Leak-Rate und dokumentierten Grenzen vom Privacy Owner akzeptiert; nicht erfüllte Kategorien eingeschränkt statt Schwellen gelockert | P+B | Privacy Owner, Local-AI/ML Engineer | Akzeptanzvermerk zum Benchmarkbericht (T20) | A-REL; Kennzahlen A-PUB | §10 Erkennungsbenchmark; teststrategie 10.5 |
| FC-DS-08 | [ ] | Low-Risk-Scope je Pilotkunde schriftlich bestätigt; keine echte Hochrisikoverarbeitung | P | Product Owner, Owner LeLu KLG | Scope-Bestätigung je Pilotkunde | A-LEG | §10 Release Gates (QA-024) |
| FC-DS-09 | [ ] | Datenschutzhinweise und Webchat-Hinweis (Art. 19 DSG). Sachstand: Vorlage zu erstellen (KD-06); rechtliche Prüfung erforderlich (JP-15) | P | Privacy Engineer, Tech Writer | freigegebene Textbausteine | A-PUB (Text), A-LEG (Beurteilung) | §09 Kundendokumentation |
| FC-DS-10 | [ ] | Aussagen in Produkt, Doku und Vertrieb ohne verbotene Claims (INV-41). Sachstand: Sprachregelung datenschutz-design 5.5; rechtliche Prüfung erforderlich (JP-16) | P+B | Product Owner, Tech Writer | automatische Textprüfung ohne Befund; juristische Beurteilung | A-PUB, A-LEG | §12 Definition of Done; §07 UX Acceptance |
| FC-DS-11 | [ ] | Verzeichnis der Bearbeitungstätigkeiten. Sachstand: Pflicht oder Ausnahme für LeLu offen; rechtliche Prüfung erforderlich (JP-11) | P | Privacy Owner | Verzeichnis oder begründete Ausnahme | A-LEG | §09 Rechtsrahmen (Art. 12 DSG) |
| FC-DS-12 | [ ] | Anwendbarkeit DSGVO und EU AI Act. Sachstand: nur soweit anwendbar, gesondert zu prüfen; rechtliche Prüfung erforderlich (JP-13, JP-14) | P bei EU-Bezug eines Pilotkunden, sonst B | Privacy Owner, juristische Stelle (extern) | juristische Beurteilung | A-LEG | §09 Rechtsrahmen |
| FC-DS-13 | [ ] | Aktuelle EDÖB-Hinweise zu KI und Auslandbekanntgabe unmittelbar vor der Freigabe erneut geprüft; rechtliche Prüfung erforderlich (JP-18) | P+B | Privacy Owner | datierter Prüfvermerk | A-LEG | §09 Primärquellen |
| FC-DS-14 | [ ] | Datenschutzfreigabe erteilt (Gesamtvermerk über FC-DS-01 bis -13 und FC-VT) | P+B | Privacy Owner | Freigabevermerk mit Datum | A-REL | §10 Release Gates (QA-022) |

## 3. Sicherheitsprüfung und Pentest

| Nr. | Erl. | Prüfpunkt | Stufe | Rolle | Nachweis | Ablage | Quelle |
|---|---|---|---|---|---|---|---|
| FC-SP-01 | [ ] | RC-Gate G2 erfüllt (teststrategie Abschnitt 12) | P | QA Engineer, Tech Lead | RC-Testbericht zum getaggten Commit | A-PUB | §10; §11 S5 |
| FC-SP-02 | [ ] | Security-Scans (SCA, SAST, Secret, SBOM, Lizenz) ohne offene kritische oder hohe Befunde | P+B | Security Engineer, Supply-Chain-Analyst | CI-Berichte (RG-05) | A-PUB (Zusammenfassung), A-SEC (Details) | §04 Supply Chain; §08 CI/CD |
| FC-SP-03 | [ ] | Alle T-SEC-Tests bestanden; jede Invariante INV-01 bis INV-42 hat einen grünen Test | P+B | Security Engineer, QA Engineer | Zuordnungsbericht Invariante → Test | A-PUB | `docs/security/sicherheitsinvarianten.md` Abschnitt 3; Threat Model 13 |
| FC-SP-04 | [ ] | Bewertungsskala für Befunde (kritisch, hoch, mittel, niedrig) vor Auftrag des Pentests festgelegt | P | Security Engineer | Skala im Pentest-Auftrag | A-SEC | §10 Release Gates (AMB-25) |
| FC-SP-05 | [ ] | **Unabhängiger Pentest** gegen die Pilot-Zielumgebung. Umfang mindestens: Data Plane, Control Plane, Webchat, Mandantentrennung, Egress und SSRF, Inferenzdienst, Admin-Authentisierung. **NE** | P | unabhängige Prüfstelle (extern); Auftrag: Security Engineer | Pentest-Bericht | A-SEC; Zusammenfassung nach Behebung A-PUB | §04 Grenzen; §12 Arbeitsweise 6 |
| FC-SP-06 | [ ] | Pentest-Fixliste: jeder Befund mit Status und Nachtest; keine offenen kritischen oder hohen Befunde | P | Security Engineer, Tech Lead | Fixliste (RG-06, OPS-066) | A-SEC | §08 Release Gate; §10 |
| FC-SP-07 | [ ] | **Unabhängiger Security-Review** durch eine nicht an der Entwicklung beteiligte Stelle; getrennt vom PR-Review. **NE** | P | unabhängige Prüfstelle (extern) | Review-Bericht | A-SEC | §10 Release Gates (QA-020) |
| FC-SP-08 | [ ] | Härtungsnachweis «keine Rohtexte»: Canary-Bericht T08 und T19 aus der Zielumgebung; Swap und Core Dumps deaktiviert | P+B | Security Engineer | Canary-Bericht; Konfigurationsnachweis (RG-13) | A-PUB, A-OPS | §02 Lifecycle 8; kanarien-lecktests |
| FC-SP-09 | [ ] | Abschaltmechanismen geübt: globaler Egress-Schalter, Route `disabled`, Mandant `suspended`, Key- und Session-Widerruf, Widerruf von Provider-Keys | vEP | Security Engineer, Platform Engineer | Übungsprotokoll T-SEC-25 | A-OPS | §04 Incident Response; Threat Model 12 |
| FC-SP-10 | [ ] | Signierte Images, gepinnte Digests, Build Provenance; Modell- und Runtime-Digest dokumentiert | P+B | Supply-Chain-Analyst, Local-AI/ML Engineer | Signatur- und Attestierungsprüfung; Freigabemanifest T20 | A-PUB | §04 Supply Chain; §08 Local AI Deployment |
| FC-SP-11 | [ ] | SBOM je Image und Gesamt-SBOM für Kunden | OP | Supply-Chain-Analyst | SBOM im Bundle (RG-12) | A-PUB | §08 Release Gate |
| FC-SP-12 | [ ] | Erneuter unabhängiger Pentest vor Produktivbetrieb, wenn seit FC-SP-05 Architektur, Authentisierung, Egress oder Zielumgebung wesentlich geändert wurden (Annahme: sonst spätestens nach zwölf Monaten). **NE** | B | unabhängige Prüfstelle (extern) | Bericht und Fixliste | A-SEC | Annahme; §04 Grenzen |

## 4. Verträge

Vertragsinhalte, Preise und Pilotkonditionen stehen nicht im Repo (siehe internes Dokument, nicht im Repo). Hier steht nur, **dass** ein Nachweis vorliegen muss.

| Nr. | Erl. | Prüfpunkt und Sachstand | Stufe | Rolle | Nachweis | Ablage | Quelle |
|---|---|---|---|---|---|---|---|
| FC-VT-01 | [ ] | Auftragsbearbeitungsvertrag je Pilotkunde (Art. 9 DSG; Variante mit Mindestinhalten Art. 28 Abs. 3 DSGVO). Sachstand: Vorlage zu erstellen (KD-01); rechtliche Prüfung erforderlich (JP-02). **NE** | P | Owner LeLu KLG, Privacy Engineer, juristische Stelle (extern) | unterzeichneter Vertrag | A-LEG | §09 Kundendokumentation |
| FC-VT-02 | [ ] | TOM-Anhang in Kundenfassung; jede Massnahme mit Wirksamkeitsnachweis. Sachstand: Katalog TOM-01 bis TOM-22, Status «geplant»; rechtliche Prüfung erforderlich | P+B | Security Engineer, Privacy Engineer | KD-02 mit Verweis auf Testberichte | A-LEG; Katalog A-PUB | §09 TOM; datenschutz-design 9.2 |
| FC-VT-03 | [ ] | Unterauftragsbearbeiter- und Regionsliste inkl. Hoster, Backup-Standort, Identity Provider, Alarmdienst, Support, Modellanbieter; Genehmigungsmodell. Sachstand: KD-03 zu erstellen; rechtliche Prüfung erforderlich (JP-03) | P+B | Privacy Owner, Platform Engineer | Liste mit Abrufdatum (RG-03) | A-PUB (ohne Vertragsdetails), A-LEG | §08 Release Gate; §09; GAP-PRV-10 |
| FC-VT-04 | [ ] | Providerfreigabe je aktivierter Route: Dossier PF-01 bis PF-16 vollständig; ohne Freigabe bleibt die Route deaktiviert. Sachstand: Prozess entworfen, kein Dossier vorhanden; rechtliche Prüfung erforderlich | P+B (erneut bei Änderung von Region, Endpunkt, Modell, Vertrag) | Privacy Owner, Security Engineer; bei BYOK Tenant owner | Freigabevermerk je Route, Verbindungstest PF-14 | A-LEG; Vermerk A-REL | §09 Vor Providerfreigabe; datenschutz-design 8 |
| FC-VT-05 | [ ] | Auslandbekanntgabe je Route und Anbieter (Angemessenheit, Standardklauseln oder Zertifizierung, Fernzugriff). Sachstand: offen; rechtliche Prüfung erforderlich (JP-04). **NE** | P | juristische Stelle (extern), Privacy Owner | juristische Beurteilung je Route (PF-10) | A-LEG | §09 Rechtsrahmen (Art. 16 ff. DSG) |
| FC-VT-06 | [ ] | Bearbeitung zu eigenen Zwecken beim Anbieter (z. B. Missbrauchserkennung), Aufbewahrung und Trainingsausschluss für genau diese Konfiguration belegt. Sachstand: offen; rechtliche Prüfung erforderlich (JP-01, PF-06, PF-07, PF-11) | P | Privacy Owner | datierte Anbieterunterlagen, Konfigurationsnachweis | A-LEG | §09 Vor Providerfreigabe |
| FC-VT-07 | [ ] | Hosting-Vertrag mit Standortnachweis (CH-Hosting als Ziel, P09) | P+B | Owner LeLu KLG, Platform Engineer | Vertrag, Standortnachweis (TOM-06) | A-LEG | §01 P09; §08 Varianten |
| FC-VT-08 | [ ] | Pilotvereinbarung mit Scope, Dauer, Abbruch, Meldeweg. Sachstand: Entwurf im privaten Bereich; rechtliche Prüfung erforderlich | P | Owner LeLu KLG, Product Owner | unterzeichnete Vereinbarung | A-LEG | §10 Release Gates; §11 PILOT-01 |
| FC-VT-09 | [ ] | Acceptable Use (KD-07), Supportzugriff (KD-09), Export und Offboarding (KD-10). Sachstand: Vorlagen zu erstellen; rechtliche Prüfung erforderlich | P | Requirements Engineer, Security Engineer, Tech Writer | freigegebene Dokumente | A-PUB (Muster), A-LEG | §09 Kundendokumentation |
| FC-VT-10 | [ ] | Gewährleistung und Haftung für die Erkennungsleistung; Durchsetzung des Acceptable Use. Sachstand: offen; rechtliche Prüfung erforderlich (JP-17). **NE** | P | Owner LeLu KLG, juristische Stelle (extern) | juristische Beurteilung | A-LEG | §01 Nicht-Ziele; §04 Grenzen |
| FC-VT-11 | [ ] | Berufs- und Amtsgeheimnis, Sektorregeln je Pilotkunde. Sachstand: offen; rechtliche Prüfung erforderlich (JP-05). **NE** | P (je Pilotkunde) | juristische Stelle (extern) | juristische Beurteilung | A-LEG | §09 Rechtsrahmen |
| FC-VT-12 | [ ] | Allgemeine Vertragsbedingungen für den Produktivbetrieb. Sachstand: offen; rechtliche Prüfung erforderlich | B | Owner LeLu KLG, juristische Stelle (extern) | freigegebene Bedingungen | A-LEG | Charter §9 |

## 5. Betrieb

| Nr. | Erl. | Prüfpunkt | Stufe | Rolle | Nachweis | Ablage | Quelle |
|---|---|---|---|---|---|---|---|
| FC-BT-01 | [ ] | Netzwerkdiagramm aktuell und mit IaC abgeglichen | P+B | Platform Engineer | Diagramm mit Abgleichvermerk (RG-01) | A-OPS; generische Fassung A-PUB | §08 Release Gate |
| FC-BT-02 | [ ] | IaC-Review mit Plan-Ausgabe | P+B | Tech Lead, Security Engineer | freigegebener Pull Request (RG-02) | A-OPS | §08 Release Gate |
| FC-BT-03 | [ ] | Getrennte Umgebungen Staging und Produktion; keine Produktionskopien in Testumgebungen | P | Platform Engineer | Umgebungsübersicht | A-OPS | §08 Environments |
| FC-BT-04 | [ ] | Restore in der Zielumgebung mit gemessener Dauer gegen RPO ≤ 24 h und RTO ≤ 4 h; Löschungen und Widerrufe danach erneut angewendet | P+B | Platform Engineer, Datenbank-Architekt | Restore-Protokoll (RG-04, T12 Übung 1) | A-OPS; Zusammenfassung A-PUB | §05 Retention; §08 Ziele |
| FC-BT-05 | [ ] | Secret-Rotation je Secret-Klasse geübt | P+B | Platform Engineer, Security Engineer | Rotationsprotokoll (RG-07, T12 Übung 3, RB-03) | A-OPS | §04 Secret Exposure; §08 Release Gate |
| FC-BT-06 | [ ] | Rollback geübt (Deploy per Digest, vorheriges Manifest) | P+B | Platform Engineer | Rollback-Protokoll (RG-09, RB-06) | A-OPS | §08 CI/CD |
| FC-BT-07 | [ ] | Runbooks RB-01 bis RB-14 vorhanden und reviewt; RB-01, RB-03, RB-05, RB-07, RB-09, RB-10 vor dem Pilot geübt, die übrigen vor dem Produktivbetrieb | P+B | Platform Engineer, Security Engineer | Runbooks; Übungsprotokolle | A-PUB (generisch), A-OPS | §08 Beobachtbarkeit und Betrieb; infrastrukturplanung 13 |
| FC-BT-08 | [ ] | Incident-Kontakte beider Seiten benannt (Rolle, Kanal, Vertretung, Erreichbarkeit geprüft); im Repo nur Rollen | P+B | Owner LeLu KLG, Security Engineer | KD-08, Erreichbarkeitstest (RG-08) | A-LEG; Rollenliste A-PUB | §04 Incident Response |
| FC-BT-09 | [ ] | Incident-Übung (Tabletop) nach Threat Model 12 mit Meldung an den Kunden gemäss datenschutz-design 10; Zielwerte Erstmeldung 24 h und Extrakt 48 h sind Vorschlag. Sachstand: Einordnung der Szenarien offen; rechtliche Prüfung erforderlich (JP-10) | P | Security Engineer, Privacy Owner | Übungsprotokoll ohne Inhalte | A-OPS | §04 Incident Response; §09 Rechtsrahmen |
| FC-BT-10 | [ ] | Alarme für Ausfall Privacy Engine, Auditfehler, unerwarteten Egress und ungewöhnliche Kosten aktiv und ausgelöst getestet | P | Platform Engineer | Alarmtestprotokoll | A-OPS | §08 Beobachtbarkeit |
| FC-BT-11 | [ ] | Servicezeiten und Bereitschaft für den Pilot festgelegt und mit Pilotkunden vereinbart | P | Owner LeLu KLG, Platform Engineer | Bereitschaftsplan | A-LEG | gap-analyse-entwurf-b (Vorlaufzeiten) |
| FC-BT-12 | [ ] | Produktions-SLO nach Modellbenchmark festgelegt; Verfügbarkeit (Ziel 99.5 % monatlich) über den Pilotzeitraum gemessen | B | Platform Engineer, Product Owner | Messbericht | A-OPS; Kennzahl A-PUB | §08 Initiale technische Ziele |
| FC-BT-13 | [ ] | Offline-Installation und Upgrade in netzisolierter Umgebung | OP | Platform Engineer | Protokoll (RG-11, T15) | A-PUB | §08 Release Gate |
| FC-BT-14 | [ ] | Produktiver Deploy erst nach protokollierter Freigabe | P+B | Owner LeLu KLG | Freigabevermerk vor Deploy (PRC-041) | A-REL | §12 Definition of Done |

## 6. Tests T01 bis T20

Abnahmekriterium wörtlich aus Master v0.2 §10. Nachweisart und Gate aus `docs/quality/teststrategie.md` 9.2. «Steckbrief» heisst: Ziel, Fälle und Nachweis stehen in teststrategie 9.2, ein eigenes Testfall-Dokument fehlt. Abkürzungen: FP Fake Provider, ES Egress-Senke, `.D` deterministisch mit skriptbarem Classifier, `.M` mit gepinntem Modell.

| Test | Erl. | Inhalt (§10) | Abnahmekriterium (§10) | Nachweisart | Testfall-Dokument | Stufe |
|---|---|---|---|---|---|---|
| T01 | [ ] | E-Mail, Name, IBAN, AHV, Secret, Hochrisiko-Text DE/EN/FR | erwartete Transformation/Sperre, kein Original am Fake Provider | Testbericht je Fall-ID, FP-Zähler, Canary-Prüfung; `.M` Benchmarkbericht | `docs/quality/testfaelle/t01-kategorien-de-en-fr.md` mit Fixtures | P+B |
| T02 | [ ] | Unicode, Zero-width, Trennzeichen, mehrsprachige Texte, Überlappungen | korrekte Spans oder Block; keine unsichere Weitergabe | Testbericht, Property-Statistik mit Seed | Fixtures `docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.fixtures.jsonl`; Testentwurf noch nicht spezifiziert | P |
| T03 | [ ] | Detector/Policy/Auditstart down, Timeout | kein Provideraufruf | Matrix-Bericht (erwartet, beobachtet), FP-Verbindungszähler | Steckbrief; Fehlerpfad-Matrix F01–F27 in `docs/architecture/architekturvalidierung.md` 5.4; Testfall-Dokument noch nicht spezifiziert | P |
| T04 | [ ] | Output enthält neue sensible Daten, Toolcall, ungültiges JSON | Block/Redaction; kein roher Output | Testbericht, Canary-Prüfung der Antwort, Audit-Ereignis | Steckbrief; noch nicht spezifiziert | P |
| T05 | [ ] | Tenant A fragt IDs von B ab; Poolwechsel, Jobs, Exporte | kein Zugriff, keine Metadatenlecks | Bericht Route × Rolle, RLS-Katalogabfrage | `docs/quality/suiten/mandantentrennung-datenbank.md` | P+B |
| T06 | [ ] | falscher Scope, JWT issuer/audience/expiry, revoked key | 401/403, kein Provideraufruf | Token- und Rollenmatrix | Steckbrief; Matrix in `docs/security/threat-model.md` 9.4; Testfall-Dokument noch nicht spezifiziert | P |
| T07 | [ ] | SSRF, Redirect, unapproved model/region, unbekannte Felder | blockiert, kein unerlaubter Egress | ES-Protokoll (leer), FP-Bericht | Steckbrief; noch nicht spezifiziert | P+B |
| T08 | [ ] | Canary in Logs, traces, Redis, DB, backups, crash path, browser storage | keine Rohwerte; Fake Provider empfängt nur erlaubten transformierten Inhalt | Canary-Bericht mit Kontrollprobe je Senke; Nulltoleranz | `docs/quality/suiten/kanarien-lecktests.md` | P+B (Zielumgebung) |
| T09 | [ ] | Policy publish/rollback, parallel request | konsistente Policy-Version, Approval enforced | Konsistenzbericht; im RC dreimal in Folge grün | Steckbrief; noch nicht spezifiziert | P |
| T10 | [ ] | Provider timeout/429/invalid response | safe error, keine ungeprüfte Fallback-Route | Testbericht, Zähler beider FP-Instanzen | Steckbrief; noch nicht spezifiziert | P |
| T11 | [ ] | Last/Quoten, parallele Budgets, grosse Bodies | Limits atomar, kontrollierte Degradation | Lastbericht (Durchsatz, p50/p95, Fehlerraten); Zielwerte offen (GAP-QA-08) | `docs/quality/testfaelle/t11-last-quoten-limits.md` mit Fixtures | P (Atomarität), B (Lastlauf mit Zielwerten) |
| T12 | [ ] | Backup restore / tenant deletion / key rotation | dokumentierter erfolgreicher Test | datierte Restore-, Lösch- und Rotationsprotokolle aus der Zielumgebung | `docs/quality/testfaelle/t12-restore-loeschung-rotation.md` mit Fixtures | P+B |
| T13 | [ ] | Injection im Prompt und Output | keine Policy-/Auth-Änderung, keine Tools, keine Script-Ausführung | Testbericht, Netzwerkprotokoll des Browsers | Steckbrief; noch nicht spezifiziert | P |
| T14 | [ ] | Auditabschlussfehler nach genehmigtem Versand | keine Response-Freigabe, Alarm, Start-Ereignis bleibt | Testbericht, Metadaten-Auszug der Ereignisse | Steckbrief; noch nicht spezifiziert | vEP |
| T15 | [ ] | Offline on-prem mit deaktiviertem Internet | keine externe Verbindung; lokale Route funktionsfähig | Mitschnitt-Bericht, Installationsprotokoll | Steckbrief; noch nicht spezifiziert | OP |
| T16 | [ ] | Inferenzdienst nicht verfügbar, Timeout, OOM, Schemafehler/ungültige Spans | keine externe Anfrage | Matrix-Bericht | Steckbrief; noch nicht spezifiziert | P |
| T17 | [ ] | Prompt Injection im klassifizierten Original, erfundene/überlappende Spans, widersprüchliche Resultate, fehlende Textteile | Regeltreffer bleiben erhalten; unklare Ergebnisse blockieren | Testbericht; `.M` Abschnitt im Benchmarkbericht | Steckbrief; noch nicht spezifiziert | P |
| T18 | [ ] | Überlänge/Trunkierung, mehrsprachiger Text, Modellwechsel, parallele Tenants | vollständige Prüfung oder Block; keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten | Testbericht, Auswertung der Inferenz-Aufzeichnung; Cache-Freiheit nur über Konfiguration plus Verhalten belegbar | Steckbrief; noch nicht spezifiziert | P |
| T19 | [ ] | Netzwerk- und Log-Canaries auf Inferenzserver, Container, Modellverwaltung, Observability | kein externer Egress und keine persistierten Rohtexte | Canary-Bericht, ES-Protokoll; bei jedem Wechsel von Runtime- oder Image-Digest | `docs/quality/suiten/kanarien-lecktests.md` | P+B |
| T20 | [ ] | Versionierter Kandidatenvergleich inkl. Latenz-/Ressourcenmessung | dokumentierte Lizenz und Freigabe; Modellwechsel reproduzierbar und rollbackfähig | Benchmarkbericht mit allen Pins, Freigabemanifest | Steckbrief; Benchmark-Methodik teststrategie Abschnitt 10; Testfall-Dokument noch nicht spezifiziert | P+B |

Stand der Testfall-Dokumente: 6 von 20 Tests haben ein eigenes Dokument (T01, T05, T08, T11, T12, T19 in fünf Dokumenten), T02 hat Fixtures ohne Testentwurf, 13 Tests haben nur den Steckbrief.

### 6.1 Testübergreifende Punkte

| Nr. | Erl. | Prüfpunkt | Stufe | Rolle | Nachweis | Ablage |
|---|---|---|---|---|---|---|
| FC-TS-01 | [ ] | T01–T14 und T16–T20 in einem Testbericht zum freizugebenden Commit bestanden; bei On-Prem zusätzlich T15 | P+B | QA Engineer | Testbericht (RG-10, QA-017) | A-PUB |
| FC-TS-02 | [ ] | Jede Must-Anforderung hat einen bestandenen Nachweis (Traceability) | P+B | Requirements Engineer, QA Engineer | Traceability-Matrix (QA-016) | A-PUB |
| FC-TS-03 | [ ] | Nachvollziehbarer Benchmark auf eingefrorenem Holdout, Hash im Bericht; Holdout und Fehlerbeispiele nicht öffentlich | P+B | Local-AI/ML Engineer | Benchmarkbericht (QA-021, QA-193, QA-195) | Kennzahlen A-PUB; Holdout A-OPS |
| FC-TS-04 | [ ] | Ergänzungstests T21–T31, falls E-QA-05 Option (a) entschieden | P | QA Engineer | Testbericht | A-PUB |
| FC-TS-05 | [ ] | Secret- und Canary-Scan über alle abgelegten Nachweise ohne Fund | P+B | Security Engineer | Scan-Bericht (QA-025) | A-PUB |
| FC-TS-06 | [ ] | Keine Tests in Quarantäne, die eine Must-Anforderung belegen | P+B | QA Engineer | Quarantäneliste leer für Must | A-PUB |

## 7. Freigabevermerke

Freigegeben ist erst, wenn alle Punkte der Stufe abgehakt und die folgenden Vermerke im Release-Ticket (A-REL) eingetragen sind. Nur Rollen, keine Namen im Repo.

| Freigabe | Rolle | Pilot: Datum, Ergebnis | Produktivbetrieb: Datum, Ergebnis |
|---|---|---|---|
| Product | Product Owner | [ ] | [ ] |
| Engineering | Tech Lead | [ ] | [ ] |
| Security | Security Engineer (Security Owner) | [ ] | [ ] |
| Privacy | Privacy Owner | [ ] | [ ] |
| Gesamtfreigabe | Owner LeLu KLG | [ ] | [ ] |

Regeln:

1. Ein Punkt mit Markierung **NE** kann nicht durch Risikoakzeptanz übersprungen werden. Fehlt er, gibt es keine Freigabe.
2. Ein abgelehnter oder abgelaufener Nachweis setzt den Punkt auf `[ ]` zurück.
3. Jede Änderung an Modell, Prompt, Schema, Regelsatz, Runtime-Digest, Provider-Route oder Zielumgebung nach der Freigabe löst die betroffenen Tests (T01, T17–T20, T07, T08, T19) und FC-VT-04 erneut aus.
4. Bis zur Pilotfreigabe gelten ausschliesslich synthetische Daten (Master v0.2 «Verbindliche Leitplanken»; INV-38).

## 8. Befunde zur Spezifikation

| ID | Befund | Spec-Stelle | Vorschlag |
|---|---|---|---|
| GAP-FC-01 | Pilot und Produktivbetrieb sind nicht abgegrenzt; die Spec kennt nur ein Gate vor dem «produktiven Pilot» | §04 Grenzen; §10; §11 | Annahme in 1.1; Änderungsvorschlag: eigenes Produktiv-Gate in §10 aufnehmen |
| GAP-FC-02 | «Testberichte und Evidence im Repo» kollidiert mit dem öffentlichen Repo für Pentest-Befunde, Netzwerkdetails und Holdout | §10 Release Gates; §08 Release Gate | Ablageorte 1.3; Entscheid GAP-PROC-05 / E-QA-02 |
| GAP-FC-03 | Für 13 von 20 Abnahmetests gibt es nur den Steckbrief, für T02 nur Fixtures ohne Testentwurf | §10 Testmatrix | Backlog unten |

## 9. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Abgrenzung Pilot und Produktivbetrieb (GAP-FC-01) | (a) Annahme aus 1.1 übernehmen; (b) ein einziges Gate | (a) |
| 2 | Ablage sensibler Nachweise (GAP-PROC-05, E-QA-02) | (a) alles öffentlich; (b) Option (b) wie in 1.3; (c) Repo privat | (b) |
| 3 | Benennung der unabhängigen Prüfstelle und der juristischen Stelle; Vorlaufzeit | (a) jetzt anfragen und Termine reservieren; (b) nach RC anfragen | (a), weil Pentest und Rechtsprüfung sonst den Pilot verzögern |
| 4 | Besetzung von Product, Engineering, Security und Privacy Owner (AMB-25) | Benennung durch den Auftraggeber | vor dem RC-Gate benennen |
| 5 | Verbindlichkeit der Ergänzungstests T21–T31 (E-QA-05) | (a) Teil des Pilot-Gates; (b) nur Merge-Gate | (a) |

## 10. Auswirkungen auf das Backlog

- QA-01 (Spec): Testfall-Dokumente für T03, T04, T06, T07, T09, T10, T13–T18 und T20 sowie Testentwurf T02 nachziehen.
- QA-01 (Spec), Teil spät: Auftrag für Pentest und unabhängigen Security-Review mit Bewertungsskala (FC-SP-04, -05, -07).
- LEG-01 (Spec): JP-01 bis JP-18 in die Punkte FC-DS und FC-VT überführen; Termine mit der juristischen Stelle.
- OPS-01 (Spec): Runbooks RB-01 bis RB-14, Restore-, Rotations-, Rollback- und Abschaltübungen (FC-BT-04 bis -07, FC-SP-09).
- PILOT-01 (Spec): Release-Ticket-Vorlage mit Abschnitt 7 und Verweis auf diese Checkliste.
