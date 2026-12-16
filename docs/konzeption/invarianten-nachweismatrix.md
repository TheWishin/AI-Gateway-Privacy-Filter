# Nachweismatrix Sicherheitsinvarianten INV-01 bis INV-42

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 «Verbindliche Leitplanken», §03 «Fail closed», §04, §10 «Testmatrix» und «Release Gates»; Katalog [sicherheitsinvarianten.md](../security/sicherheitsinvarianten.md) INV-01 bis INV-42; Team Charter §13 Demo-Schnitt D1

## 1. Zweck und Prüfregeln

Die Matrix ordnet jeder Sicherheitsinvariante eine Entwurfsmassnahme in einem vorhandenen Konzeptdokument und einen Test zu. Sie ist Nachweisgrundlage für den Freigabeentscheid (Phasentor 1 Kriterium G1-09, Freigabe-Checkliste FC-SP-03). Erstellt von der Rolle Qualitäts- und Freigabeverantwortlicher. Die Invarianten werden wörtlich aus dem Katalog übernommen und hier nicht neu formuliert; die Spalte «Kurztitel» ist nur Lesehilfe.

Regeln:

1. **Entwurfsmassnahme** zählt nur, wenn sie in einem Dokument unter `docs/design`, `docs/architecture`, `docs/adr`, `docs/ux` oder `docs/security/vertiefungen` mit Abschnitt benannt ist. Katalog und Threat Model sind die Quelle der Invariante und gelten nicht als ihr eigener Entwurfsnachweis.
2. **Test** zählt nur als T01 bis T20 (Master v0.2 §10, ausgestaltet in [teststrategie.md](../quality/teststrategie.md) Abschnitt 9.2) oder als Testfall in einem Dokument unter `docs/quality`. Die Ergänzungstests T21 bis T31 sind Vorschläge (Teststrategie 9.3, Entscheid E-QA-05 offen) und ergeben höchstens «teilweise». Tests T-SEC-nn stehen im Threat Model, nicht unter `docs/quality`; sie werden als Hinweis genannt, zählen aber nicht.
3. **Stand** je Spalte M (Massnahme) und T (Test): **B** belegt, **Tw** teilweise (benannter Teil fehlt), **L** Lücke (nichts Zuordenbares).
4. **D1-Geltung** (Charter §13, [release-d1-demo.md](../backlog/release-d1-demo.md) Abschnitte 8 und 9, [datenmodell-und-mandantentrennung.md](../architecture/datenmodell-und-mandantentrennung.md) Abschnitt 13.1): **gilt** = Aussage gilt im Demo vollständig; **eingeschränkt** = Aussage gilt für die im Demo vorhandenen Komponenten, ein benannter Teil fehlt mangels Komponente; **erst MVP** = Durchsetzung fehlt im Demo. Die Einstufung beschreibt den geplanten Demo-Stand und ist keine Lockerung der Invariante (Abschnitt 5).
5. Abweichungen und Ergänzungen stehen ausschliesslich als Änderungsvorschlag (ÄV-NM-nn) in Abschnitt 4.

Abkürzungen der Testdokumente: TS = [teststrategie.md](../quality/teststrategie.md), KAN = [kanarien-lecktests.md](../quality/suiten/kanarien-lecktests.md), MDB = [mandantentrennung-datenbank.md](../quality/suiten/mandantentrennung-datenbank.md), T01-D = [t01-kategorien-de-en-fr.md](../quality/testfaelle/t01-kategorien-de-en-fr.md), T11-D = [t11-last-quoten-limits.md](../quality/testfaelle/t11-last-quoten-limits.md), T12-D = [t12-restore-loeschung-rotation.md](../quality/testfaelle/t12-restore-loeschung-rotation.md).

## 2. Matrix

### A. Egress und fail closed

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-01 | Kein Egress ohne Policy-Prüfung | [anfrage-lebenszyklus-und-fehlerpfade.md](../architecture/anfrage-lebenszyklus-und-fehlerpfade.md) §4; [kanonisches-anfrage-und-antwortmodell.md](../design/providers/kanonisches-anfrage-und-antwortmodell.md) §1 (`ApprovedEgressPayload` nur aus Recheck) | T03, T16 (TS 9.2) | B | B | gilt | D1 nicht streichbar (release-d1-demo §11) |
| INV-02 | Fail closed in jeder Stufe | [anfrage-lebenszyklus-und-fehlerpfade.md](../architecture/anfrage-lebenszyklus-und-fehlerpfade.md) §3 (Fehlerpfad-Tabelle); [ausgabeschema-und-validierung.md](../design/pipeline/classifier/ausgabeschema-und-validierung.md) §5 | T03, T10, T16 (TS 9.2); T11-D §6.8 G-01, G-02, G-05 | B | B | gilt | – |
| INV-03 | Modell hebt Regeltreffer nicht auf | [auswertungssemantik.md](../design/pipeline/policy/auswertungssemantik.md) §5 | T17 (TS 9.2) | B | B | gilt | gilt auch für die Namensheuristik ohne Modell (release-d1-demo §8 Nr. 4) |
| INV-04 | Strikte Validierung Klassifizierer | [ausgabeschema-und-validierung.md](../design/pipeline/classifier/ausgabeschema-und-validierung.md) §2, §4 | T16, T17 (TS 9.2) | B | B | eingeschränkt | nur bei zugeschaltetem Klassifizierer (Ollama); ohne Modell kein Resultat zu validieren |
| INV-05 | Alle Textfelder, keine Kürzung | [chat-completions.md](../design/api/chat-completions.md) §3; [ausgabeschema-und-validierung.md](../design/pipeline/classifier/ausgabeschema-und-validierung.md) §6; [kanonisches-anfrage-und-antwortmodell.md](../design/providers/kanonisches-anfrage-und-antwortmodell.md) §4 INV-CAN-07 | T18 (TS 9.2) | B | B | eingeschränkt | Feldabdeckung gilt; Trunkierungsregel nur mit Klassifizierer; T18 nicht in D1 |
| INV-06 | Recheck, neu aufgebaute Payload | [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-01, P-02, P-08; [kanonisches-anfrage-und-antwortmodell.md](../design/providers/kanonisches-anfrage-und-antwortmodell.md) §4, §6 | T01, T07 (TS 9.2); T01-D §3.2 | B | B | gilt | Prüfinhalt des Recheck ohne eigenes Feinkonzept, siehe ÄV-NM-02 |
| INV-07 | Feste, freigegebene Egress-Ziele | [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-05, P-06, P-13; [routing-und-ausweichregeln.md](../design/providers/routing-und-ausweichregeln.md) §3; [compose-aufbau.md](../design/platform/ops/compose-aufbau.md) §3 | T07 (TS 9.2) | B | B | eingeschränkt | Anwendungsseite gilt; netzseitige Allowlist fehlt im Ein-Prozess-Aufbau (KAN §12 Regel 6) |
| INV-08 | Kein Fallback, kein unsicherer Retry | [routing-und-ausweichregeln.md](../design/providers/routing-und-ausweichregeln.md) §3, §6 Regel AR-01; [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-09, §5.1; [fehlerkatalog.md](../design/api/fehlerkatalog.md) §5 | T10 (TS 9.2); T11-D §6.6 A-06, §6.8 G-07 | B | B | gilt | Konflikt: ÄV-R1 im Routing-Dokument würde Ausweichrouten zulassen, siehe ÄV-NM-10 |
| INV-09 | Lokale Inferenz isoliert, gepinnt | [lokale-ki-architektur.md](../architecture/lokale-ki-architektur.md) §12; [compose-aufbau.md](../design/platform/ops/compose-aufbau.md) §3, §4; [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md) §7.1 (`START_DETECTOR_LOCAL`, `START_MODEL_DIGEST`) | T15, T18, T19 (TS 9.2) | B | B | eingeschränkt | Klassifizierer optional; T15, T18, T19 nicht in D1; Prüfung manuell vor der Vorführung (KAN §12, SK-16 bis SK-18) |
| INV-10 | Antworten gepuffert und geprüft | [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-03, P-11, P-12, §6; [kanonisches-anfrage-und-antwortmodell.md](../design/providers/kanonisches-anfrage-und-antwortmodell.md) §3, §5 | T04, T10, T13 (TS 9.2) | B | B | gilt | – |
| INV-11 | Keine Auflösung von URLs, Dateien | [chat-completions.md](../design/api/chat-completions.md) §3 (URLs bleiben Text); [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-05 | T07 (TS 9.2) | B | B | gilt | – |
| INV-12 | Kein Bypass über Vorschau, Dry-run, Verbindungstest | [anfrage-lebenszyklus-und-fehlerpfade.md](../architecture/anfrage-lebenszyklus-und-fehlerpfade.md) §6; [api-vertrag.md](../architecture/api-vertrag.md) §6.8; [anbieter-und-modellrouten.md](../ux/screens/admin/anbieter-und-modellrouten.md) §6.1 (fester Testtext) | T26, T30 (TS 9.3, Vorschlag) | B | Tw | gilt | kein Test aus T01–T20; Verbindungstest-Konstante ohne Testfall (nur T-SEC-05) |

### B. Keine Rohtexte ausserhalb des flüchtigen Speichers

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-13 | Keine Persistenz von Rohtext | [datenmodell-und-mandantentrennung.md](../architecture/datenmodell-und-mandantentrennung.md) §13.3 Nr. 5; [audit-ereignisse.md](../design/observability/audit-ereignisse.md) §3 | T08 (TS 9.2); KAN §5, §12; T12-D R8, N12 | B | B | gilt | – |
| INV-14 | Beobachtbarkeit nur Allowlist | [log-regeln-und-schwaerzungsfilter.md](../design/observability/log-regeln-und-schwaerzungsfilter.md) §4, §6, §7 | T08, T19 (TS 9.2); KAN SK-01, SK-02 | B | B | gilt | im Demo Linie 1 und Filterinstanz A (Log-Regeln §11); fehlende Senken als «nicht vorhanden» berichtet |
| INV-15 | Fehlervertrag | [fehlerkatalog.md](../design/api/fehlerkatalog.md) §2, §4; [log-regeln-und-schwaerzungsfilter.md](../design/observability/log-regeln-und-schwaerzungsfilter.md) §6.3 | T10 (TS 9.2); T01-D TC-T01-05; T11-D B-08, N-04 | B | B | gilt | – |
| INV-16 | Keine Debug-Modi in Produktion | [log-regeln-und-schwaerzungsfilter.md](../design/observability/log-regeln-und-schwaerzungsfilter.md) §6.1 LR-02, LR-03; [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md) §7.1 | – (nur T-SEC-10; KAN §10 L-06 nennt es als Lücke) | B | L | eingeschränkt | D1 wird nicht produktiv betrieben; Start-Selbsttest für Produktionsprofile greift nicht, siehe ÄV-NM-04 |
| INV-17 | Browser nur Arbeitsspeicher | [ux-konzept.md](../ux/ux-konzept.md) §6.4, §7.3; [komponente-text-vergleich.md](../ux/designsystem/komponente-text-vergleich.md) §2 (D5) | T08 (TS 9.2); KAN SK-13, CL-07 | B | B | gilt | – |
| INV-18 | Ausgabe als Text, nie ausgeführt | [ux-konzept.md](../ux/ux-konzept.md) §7.1, §7.3, §10 (RISK-UX-08); [komponente-text-vergleich.md](../ux/designsystem/komponente-text-vergleich.md) §2 | T13 (TS 9.2) | B | Tw | gilt | CSV-Formelneutralisierung ohne Testfall (TS 9.3 verweist auf Ticket); CSV-Export nicht in D1 |
| INV-19 | Keine externe Telemetrie | [ux-konzept.md](../ux/ux-konzept.md) §7.2, §7.3 (`connect-src 'self'`); [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md) §7.1 `START_TELEMETRY_OFF`; [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-15 | T15, T19 (TS 9.2) | B | B | gilt | beide Tests nicht in D1: im Demo ohne Test, siehe ÄV-NM-12 |
| INV-20 | Kein Swap, keine Core Dumps | [compose-aufbau.md](../design/platform/ops/compose-aufbau.md) §6; [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md) §7.1 `START_SWAP_COREDUMP` | – (nur T-SEC-10, T-SEC-24; KAN §10 L-06) | B | L | eingeschränkt | Stand 16.12.2026 (secrets-ci-ops-01, -05): Gateway-Prozess bei jedem Start (Startskript, Compose, CI) mit `RLIMIT_CORE` 0/0, unter Linux zusätzlich `PR_SET_DUMPABLE` 0, sonst kein Start (`START_SWAP_COREDUMP`); macOS nur `RLIMIT_CORE`; Windows ohne `resource` nur Warnung. Compose: `ulimits core: 0`, `memswap_limit` gleich `mem_limit` und `pids_limit` für `gateway` und `ollama`. Nicht durchgesetzt: Swap und `core_pattern` des Hosts (Track infra), Swap beim Startskript ohne Container; `ollama` nur über das Limit (fremdes Programm, ohne `PR_SET_DUMPABLE`). T-SEC-10-Anteil automatisiert (`tests/unit/gateway/test_process_hardening.py`, `tests/unit/test_compose_hardening.py`), zählt nach Regel 2 nicht; ÄV-NM-04 bleibt offen |

### C. Identität, Mandantentrennung, Autorisierung

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-21 | Tenant, Actor aus verifizierter Identität | [mandantenkontext-token-bis-datenbank.md](../design/platform/auth/mandantenkontext-token-bis-datenbank.md) §3.1, §4, §5; [ADR-002-identitaetsprovider.md](../adr/ADR-002-identitaetsprovider.md) Entscheid | T05 (TS 9.2); MDB | B | B | eingeschränkt | ein Demo-Mandant aus Serverkonfiguration, nie aus Request (Datenmodell §13.1); OIDC und T05 nicht in D1 |
| INV-22 | Tenant-Kontext je Transaktion, RLS | [mandantenkontext-token-bis-datenbank.md](../design/platform/auth/mandantenkontext-token-bis-datenbank.md) §7; [ADR-005-rls-db-rollen.md](../adr/ADR-005-rls-db-rollen.md) Entscheid; [datenmodell-und-mandantentrennung.md](../architecture/datenmodell-und-mandantentrennung.md) §6 | T05 (TS 9.2); MDB §4 DBI-CAT, §6 DBI-POOL; T12-D R5, N6 | B | B | erst MVP | SQLite ohne RLS; Ersatz Repository-Filter (Datenmodell §13.3 Nr. 4), siehe ÄV-NM-11 |
| INV-23 | Jede Route mit Auth und Scope | [api-vertrag.md](../architecture/api-vertrag.md) §4.1, §5 | T06 (TS 9.2) | B | Tw | eingeschränkt | Meta-Test «neue Route standardmässig verweigert» nur T-SEC-13; D1 ohne Rollenmodell |
| INV-24 | Kein Existenz-Orakel | [fehlerkatalog.md](../design/api/fehlerkatalog.md) §5; [mandantenkontext-token-bis-datenbank.md](../design/platform/auth/mandantenkontext-token-bis-datenbank.md) §7 | T05 (TS 9.2); MDB §5 DBI-MX, §8 DBI-META; T12-D D3 bis D5 | B | B | eingeschränkt | ein Mandant: einheitliches 404 für unbekannte IDs gilt, fremder Mandant existiert nicht; T05 nicht in D1 |
| INV-25 | Autorisierung unabhängig vom LLM | [ADR-001-modularer-monolith.md](../adr/ADR-001-modularer-monolith.md) Entscheid (Modulgrenzen); [01-klassifikator-injektion.md](../security/vertiefungen/01-klassifikator-injektion.md) §3 | T13 (TS 9.2) | B | B | gilt | – |
| INV-26 | OIDC, Session, CSRF | [ADR-002-identitaetsprovider.md](../adr/ADR-002-identitaetsprovider.md) Entscheid (OIDC-Anforderungskatalog); [ux-konzept.md](../ux/ux-konzept.md) §7.4 | T06 (TS 9.2); T28 (TS 9.3, Vorschlag) | B | Tw | eingeschränkt | D1 ohne OIDC; Session-Cookie und CSRF gelten; CSRF- und Cookie-Fälle ohne Testfall in `docs/quality` (nur T-SEC-15) |
| INV-27 | API-Keys: Entropie, Digest, Widerruf | [api-schluessel-format-und-speicherung.md](../design/platform/auth/api-schluessel-format-und-speicherung.md) §2, §3, §4 | T06, T12 (TS 9.2); T12-D §8.1 K1 bis K5 | B | B | gilt | Pepper im Demo aus Konfiguration (kein Secret Store) |
| INV-28 | Provider-Secrets, kein Passthrough | [port-provider-adapter-und-fehlerklassen.md](../design/providers/port-provider-adapter-und-fehlerklassen.md) §4 P-07, P-08; [anbieter-und-modellrouten.md](../ux/screens/admin/anbieter-und-modellrouten.md) §5.3 | T08, T12 (TS 9.2); T12-D §8.2 P1 bis P4 | B | B | eingeschränkt | kein Secret Store; Schlüssel aus Umgebung oder Prozessspeicher (release-d1-demo A2); Passthrough-Verbot gilt voll |
| INV-29 | Secrets über API nur schreibbar | [anbieter-und-modellrouten.md](../ux/screens/admin/anbieter-und-modellrouten.md) §2; [schema-identitaet-und-mandanten.md](../design/platform/data/schema-identitaet-und-mandanten.md) §7; [api-schluessel-format-und-speicherung.md](../design/platform/auth/api-schluessel-format-und-speicherung.md) §5 | T12 (TS 9.2); T12-D K1, P1 | B | B | gilt | T12 nicht in D1: im Demo ohne Test, siehe ÄV-NM-12 |

### D. Policy- und Audit-Integrität

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-30 | Unveränderliche Policy-Versionen | [policy-schema.md](../design/pipeline/policy/policy-schema.md) §5 R8, R9; [auswertungssemantik.md](../design/pipeline/policy/auswertungssemantik.md) §2; [datenmodell-und-mandantentrennung.md](../architecture/datenmodell-und-mandantentrennung.md) §10.2 | T09 (TS 9.2) | B | B | gilt | im Demo per Trigger gegen UPDATE/DELETE (Datenmodell §13.1) |
| INV-31 | Plattform-Minimum nicht unterschreitbar | [auswertungssemantik.md](../design/pipeline/policy/auswertungssemantik.md) §3 R4; [policy-schema.md](../design/pipeline/policy/policy-schema.md) §5 R6 | T26 (TS 9.3, Vorschlag) | B | Tw | gilt | kein Test aus T01–T20 (nur T-SEC-03) |
| INV-32 | Lockerung braucht zweite Identität | – (nur Threat Model 9.5 als Quelle; Teilregel für Ausweichrouten in [routing-und-ausweichregeln.md](../design/providers/routing-und-ausweichregeln.md) §6 AR-04) | T09 (TS 9.2) | L | B | erst MVP | Charter §13 nimmt Vier-Augen aus D1 aus; Konflikt mit Katalog Regel 2, siehe ÄV-NM-01, ÄV-NM-11 |
| INV-33 | Audit-Start vor Egress, Ende vor Antwort | [audit-ereignisse.md](../design/observability/audit-ereignisse.md) §6, §7; [anfrage-lebenszyklus-und-fehlerpfade.md](../architecture/anfrage-lebenszyklus-und-fehlerpfade.md) §5; [ADR-006-auditintegritaet.md](../adr/ADR-006-auditintegritaet.md) Entscheid | T03, T14 (TS 9.2) | B | B | gilt | Demo: `egress_authorized` vor Versand, `completed` am Ende (Datenmodell §13.1) |
| INV-34 | Audit append-only, Allowlist, selbst protokolliert | [audit-ereignisse.md](../design/observability/audit-ereignisse.md) §3; [ADR-006-auditintegritaet.md](../adr/ADR-006-auditintegritaet.md) Entscheid; [datenmodell-und-mandantentrennung.md](../architecture/datenmodell-und-mandantentrennung.md) §8.2 | T08 (TS 9.2); T12-D R5, N6; T27 (TS 9.3, Vorschlag) | B | Tw | eingeschränkt | Protokollierung von Lesezugriffen nur in T27 (Vorschlag); Demo: Trigger statt DB-Rollen |
| INV-35 | Jede Control-Plane-Mutation auditiert | [api-vertrag.md](../architecture/api-vertrag.md) §5 (Audit-Ereignis je Endpunkt); [anbieter-und-modellrouten.md](../ux/screens/admin/anbieter-und-modellrouten.md) §6.1 Nr. 6 | T12 (TS 9.2); T12-D K6, P1 | B | Tw | gilt | Testfälle (T12-D) nur für Schlüssel- und Secret-Mutationen. Code-Tests mit Fehlerinjektion für alle Änderungspfade: `tests/integration/store/test_admin_change_atomicity.py` (SQLite), `tests/integration/control_plane/test_admin_changes.py` (Routenliste, Fakes); als Testfall unter `docs/quality` noch nicht beschrieben (ÄV-NM-06) |

### E. Eingabe und Ressourcen

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-36 | Harte Limits, atomare Quoten | [chat-completions.md](../design/api/chat-completions.md) §6; [api-vertrag.md](../architecture/api-vertrag.md) §4.4; [fehlerkatalog.md](../design/api/fehlerkatalog.md) §4.6, §4.7 | T11 (TS 9.2); T11-D §6 | B | B | eingeschränkt | Demo nur Bodygrösse und Nachrichtenzahl; Quoten, Budgets, atomare Zähler nicht in D1 (release-d1-demo §9) |
| INV-37 | Striktes Eingabeschema | [chat-completions.md](../design/api/chat-completions.md) §3; [api-vertrag.md](../architecture/api-vertrag.md) §6.3; [fehlerkatalog.md](../design/api/fehlerkatalog.md) §4.1 | T07 (TS 9.2) | B | B | gilt | – |

### F. Lieferkette, Betrieb, Aussagen

| INV | Kurztitel | Entwurfsmassnahme | Test | M | T | D1 | Hinweis |
|---|---|---|---|---|---|---|---|
| INV-38 | Nur synthetische Daten | [ci-pipeline-stufen-und-pflichtpruefungen.md](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) §3 S1 (Repo-Hygiene), S4b | T01-D TC-T01-11 | B | Tw | gilt | Testfall prüft nur die T01-Fixture; repoweite Prüfung ohne Testfall (nur T-SEC-23) |
| INV-39 | Gepinnte, verifizierte Artefakte | [ci-pipeline-stufen-und-pflichtpruefungen.md](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) §3 S1, S4d, S4e, S4f, S6; [compose-aufbau.md](../design/platform/ops/compose-aufbau.md) §6 | T20 (TS 9.2) | B | Tw | eingeschränkt | T20 deckt nur Modellartefakte; Lockfile, Image-Digest, Signatur ohne Testfall; S6 entfällt in D1 (CI-Dokument A-01) |
| INV-40 | Gehärtete Laufzeit | [compose-aufbau.md](../design/platform/ops/compose-aufbau.md) §3, §6; [ci-pipeline-stufen-und-pflichtpruefungen.md](../design/platform/supply-chain/ci-pipeline-stufen-und-pflichtpruefungen.md) §3 S4f | – (nur T-SEC-24) | B | L | eingeschränkt | Ein-Prozess-Demo ohne DB- und Detector-Dienst; Härtung nur beim Start über Compose |
| INV-41 | Keine unzulässigen Aussagen | [schreibregeln.md](../ux/texte/schreibregeln.md) §3.1 | – (TS 9.3: «nicht als Test führbar», nur T-SEC-23) | Tw | L | gilt | Phrasenliste vorhanden, automatische Prüfung (Claim-Linter) nicht spezifiziert |
| INV-42 | Platzhalter request-lokal, nicht umkehrbar | [komponente-text-vergleich.md](../ux/designsystem/komponente-text-vergleich.md) §2.1; [anfrage-lebenszyklus-und-fehlerpfade.md](../architecture/anfrage-lebenszyklus-und-fehlerpfade.md) §3 FP-19 | T01, T04 (TS 9.2); T01-D TC-T01-07; T23 (TS 9.3, Vorschlag) | Tw | Tw | gilt | kein Feinkonzept Transformation (`docs/design/pipeline/core/` leer); Neutralisierung fremder Platzhalter nur in T23 |

## 3. Auswertung

| Grösse | M (Entwurfsmassnahme) | T (Test) |
|---|---|---|
| belegt | 39 | 28 |
| teilweise | 2 (INV-41, INV-42) | 10 (INV-12, INV-18, INV-23, INV-26, INV-31, INV-34, INV-35, INV-38, INV-39, INV-42) |
| Lücke | 1 (INV-32) | 4 (INV-16, INV-20, INV-40, INV-41) |

| D1-Geltung | Anzahl | Invarianten |
|---|---|---|
| gilt | 25 | INV-01, -02, -03, -06, -08, -10, -11, -12, -13, -14, -15, -17, -18, -19, -25, -27, -29, -30, -31, -33, -35, -37, -38, -41, -42 |
| eingeschränkt | 15 | INV-04, -05, -07, -09, -16, -20, -21, -23, -24, -26, -28, -34, -36, -39, -40 |
| erst MVP | 2 | INV-22, INV-32 |

**Ergebnis:** 15 der 42 Invarianten haben mindestens eine Lücke (M oder T). Die Matrix ist damit für den Freigabeentscheid vor Pilot nicht lückenlos. Für Gate 1 (Start D1) genügt nach Katalog Entscheid I-03 (b) die Zuordnung; die Tests entstehen mit dem jeweiligen Ticket.

## 4. Lückenliste mit Änderungsvorschlägen

| Nr. | Invarianten | Lücke | Änderungsvorschlag | Rolle |
|---|---|---|---|---|
| ÄV-NM-01 | INV-32 | M: L | Feinkonzept «Lockerungsvergleich und Freigabe» unter `docs/design/pipeline/policy/`: Funktion `is_loosening(alt, neu)`, nicht vergleichbare Änderung gilt als Lockerung, Bindung an Digest, Scope und Vergleichsbasis, Ausschluss von Servicekonten, Geltung für Routen und Provider-Konfigurationen; Entscheid E-03 (Threat Model) vorher treffen. Testfalldokument zu T09 unter `docs/quality/testfaelle/`. | Security Engineer, Software-Architekt |
| ÄV-NM-02 | INV-42, INV-06 | M: Tw, T: Tw | Feinkonzept «Transformation und Egress-Recheck» unter `docs/design/pipeline/core/`: Lebensdauer der Zuordnung im Request-Objekt, Nummerierung, Erkennen und Neutralisieren nutzereigener Platzhalter, Prüfinhalt des Recheck, Menge vergebener Platzhalter für den Output-Filter. T23 per E-QA-05 verbindlich machen. | Privacy Engineer |
| ÄV-NM-03 | INV-41 | M: Tw, T: L | Claim-Linter in Stufe S1 spezifizieren: Phrasenliste aus Schreibregeln §3.1 (DE und EN), Geltungsbereich UI-Texte, Doku, Website-Texte, Ausnahme nur für ausdrücklich als Verbot zitierte Phrasen. Testfalldokument mit je einem positiven und negativen Beispiel unter `docs/quality/testfaelle/`. | Tech Writer, QA Engineer |
| ÄV-NM-04 | INV-16, INV-20, INV-40 | T: L | Testfalldokument «Konfigurations- und Härtungsprüfung» unter `docs/quality/testfaelle/`, Inhalt aus T-SEC-10 und T-SEC-24: Start bricht ab bei `DEBUG` in `prod`, `RLIMIT_CORE` ungleich 0, dumpable-Prozess, Swap aktiv; Compose-Konformität (non-root, `cap_drop`, kein Docker-Socket, keine öffentlichen Ports für DB und Detector). Für D1 das Vorführprofil wie `prod` prüfen. | QA Engineer, DevOps |
| ÄV-NM-05 | INV-12, INV-31, INV-34 | T: Tw | T26, T27, T30 per Entscheid E-QA-05 verbindlich machen; in T30 den Fall «Verbindungstest sendet genau die eingebaute Konstante» ergänzen. | QA Engineer |
| ÄV-NM-06 | INV-23, INV-35 | T: Tw | Routen-Meta-Test (Inhalt T-SEC-13) als Testfall unter `docs/quality`: jede registrierte Route hat Scope, jede mutierende Route erzeugt ein Admin-Ereignis; Fehlerinjektion am Audit-Port belegt, dass die Mutation ohne Ereignis nicht stattfindet. | QA Engineer |
| ÄV-NM-07 | INV-26 | T: Tw | CSRF- und Cookie-Testfälle (Inhalt T-SEC-15, T28 ohne OIDC-Teil) unter `docs/quality`; in D1 relevant, weil die Oberfläche Session und CSRF nutzt. | QA Engineer |
| ÄV-NM-08 | INV-18 | T: Tw | Testfall CSV-Formelneutralisierung mit dem Ticket CSV-Export (nach D1). | QA Engineer |
| ÄV-NM-09 | INV-38, INV-39 | T: Tw | Testfalldokument «Repo-Hygiene und Lieferkette» (Inhalt T-SEC-23 ohne Claim-Teil): Fixture-Linter repoweit, Lockfile mit Hashes, gepinnte Actions, Image-Digest, Signaturprüfung. | QA Engineer, Supply-Chain-Analyst |
| ÄV-NM-10 | INV-08 | Konflikt | ÄV-R1 in `routing-und-ausweichregeln.md` §6 widerspricht der Aussage «kein automatischer Wechsel auf andere Route». Übernahme nur per ADR mit Review Security Engineer und Freigabe Owner (Katalog Regel 3, Abschnitt 5). Bis dahin gilt AR-01 ohne Ausnahme; diese Matrix wertet nur AR-01 als Massnahme. | Security Engineer, Owner |
| ÄV-NM-11 | INV-21, INV-22, INV-26, INV-28, INV-32 | D1-Abweichung | ADR «Geltung der Sicherheitsinvarianten im Demo-Schnitt D1» nach Katalog Abschnitt 5 (Review Security Engineer, Freigabe Owner) für SQLite ohne RLS, fehlendes OIDC und fehlenden Secret Store. Für INV-32 im Demo Lockerungen gegenüber der Standardrichtlinie sperren (nur Verschärfungen speicherbar), statt sie ohne zweite Identität zuzulassen (Katalog Regel 2: Funktion sperren). | Security Engineer, Owner |
| ÄV-NM-12 | INV-19, INV-29 | D1 ohne Test | In die D1-E2E-Tests aufnehmen: CSP-Header und Netzziele der Oberfläche (analog KAN CL-07); Antworten von Anbieter- und Schlüsselverwaltung ohne Secret (Variante von T12-D K1, P1 ohne Backup). | QA Engineer |

## 5. Grenzen der Matrix

1. Zuordnung belegt das Vorhandensein einer Massnahme im Entwurf, nicht ihre Wirksamkeit. Wirksamkeit belegen erst grüne Tests im Code (Katalog Regel 4, Freigabe-Checkliste FC-SP-03).
2. Die D1-Einstufung folgt Charter §13. «eingeschränkt» und «erst MVP» setzen keine Invariante ausser Kraft; im Demo gelten nur synthetische Daten (INV-38).
3. Mehrere Quelldokumente werden in dieser Nacht parallel überarbeitet. Abschnittsnummern sind Stand der Erstellung; Prüfbefehl in Abschnitt 6 vor dem Freigabeentscheid erneut ausführen.

## 6. Prüfung

Befehl (Python-Standardbibliothek, im Repository-Wurzelverzeichnis):

```
python3 -I -c 'import re,os,collections
p="docs/konzeption/invarianten-nachweismatrix.md"; t=open(p,encoding="utf-8").read()
rows=[l for l in t.splitlines() if re.match(r"^\| INV-\d\d \|",l)]
c=collections.Counter(re.match(r"^\| (INV-\d\d)",l).group(1) for l in rows)
src=set(re.findall(r"^#### (INV-\d\d)",open("docs/security/sicherheitsinvarianten.md",encoding="utf-8").read(),re.M))
links=set(re.findall(r"\]\((\.\./[^)#]+)\)",t)); miss=[x for x in links if not os.path.exists(os.path.join("docs/konzeption",x))]
print("Zeilen",len(rows),"| IDs",len(c),"| doppelt",[k for k,v in c.items() if v>1],"| fehlend",sorted(src-set(c)),"| Links",len(links),"| tote Links",miss)'
```

Ergebnis am 15.12.2026: siehe Abschnitt 6.1.

### 6.1 Ergebnis

`Zeilen 42 | IDs 42 | doppelt [] | fehlend [] | Links 37 | tote Links []`

Zusätzlich ausgezählt (gleiches Verfahren über die Spalten M, T, D1): M 39 B, 2 Tw, 1 L; T 28 B, 10 Tw, 4 L; D1 25 gilt, 15 eingeschränkt, 2 erst MVP. Stimmt mit Abschnitt 3 überein.

## 7. Auswirkungen auf das Backlog

| Ticket (Vorschlag) | Inhalt | Bezug |
|---|---|---|
| SECX-15 (vorhanden) | CI-Schritt «jede Invariante hat einen Test» liest diese Matrix bzw. die Testmarker | Katalog Abschnitt 7 |
| neu: SECX-21 | Feinkonzepte aus ÄV-NM-01 und ÄV-NM-02 | POL-01, PRIV-02 |
| neu: QA-NM-01 | Testfalldokumente aus ÄV-NM-03 bis ÄV-NM-09 | QA-01 |
| D1 | ÄV-NM-11 vor Merge der Richtlinienverwaltung; ÄV-NM-07 und ÄV-NM-12 in die D1-Testliste | release-d1-demo |

## Offene Punkte

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Zählen T-SEC-Tests als Nachweis? | (a) nein, erst nach Übernahme unter `docs/quality` (so in dieser Matrix); (b) ja, Threat Model Abschnitt 13 gilt als Testdokument | (a): ein Testkatalog, eine Rückverfolgung |
| OP-2 | Lockerungen im Demo (INV-32) | (a) sperren; (b) zulassen, per ADR als Demo-Abweichung freigegeben; (c) zulassen ohne ADR (wie release-d1-demo §7) | (a), sonst (b); (c) verletzt Katalog Regel 2 |
| OP-3 | Ausweichrouten (ÄV-R1, INV-08) | (a) ablehnen; (b) per ADR mit Katalogänderung zulassen | Entscheid Owner nach Security-Review; bis dahin (a) |
| OP-4 | Verbindlichkeit T21 bis T31 (E-QA-05) | siehe Teststrategie Abschnitt 15 | (a), schliesst Teillücken bei INV-12, INV-31, INV-34, INV-42 |
