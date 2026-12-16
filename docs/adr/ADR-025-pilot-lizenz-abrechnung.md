# ADR-025: Lizenz und Abrechnung im ersten bezahlten Pilot

Version 0.2 (Entwurf Konzeptionsphase) · 16.12.2026 · Team Gateway AI — Software-Architekt · Bezug: Master-Spezifikation v0.2 §01 P08 und «Kommerzielle Hypothese», §05 Retention, §08 «Varianten», §10 «Release Gates»

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| Datum des Entscheids | offen (Vorschlag vom 16.12.2026) |
| Ticket | ARCH-01; Umsetzung COST-01, COST-02, DB-01, DB-03, UI-01, OPS-01, LEG-01, PILOT-01 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-004 (Hosting, Vertragspartei der Anbieter), ADR-007 (Anbieter-Schlüssel), ADR-008 (Variante B, Lizenz ohne Heartbeat), ADR-011 (Zähler und Limits), ADR-023 (AB-6) |

Die Spezifikation weist die Vertrags- und Preisgestaltung dem Auftraggeber zu (CON-010, D-01 und E-12 im [Anforderungskatalog Teil A](../requirements/anforderungskatalog-teil-a.md)). Solche Entscheide nimmt der Owner LeLu KLG an ([README](README.md), Regel 5). Dieses Dokument enthält deshalb eine **Empfehlung**, keinen Entscheid. Es nennt keine Preise und keine Beträge (siehe internes Dokument, nicht im Repo). Aussagen zu Verträgen, Rechnungen und Aufbewahrungsfristen sind technischer Sachstand, keine Rechtsberatung. Rechtliche Fragen sind juristisch zu prüfen, mit externer Prüfung in LEG-01.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Software-Architekt |
| Beteiligte Fachrollen | Privacy Engineer, Security Engineer, Datenbank-Architekt, DevOps/Platform Engineer |
| Annahme durch | Owner LeLu KLG |

## Kontext

1. **Frage:** Wie regeln Vertrag und Gateway im ersten bezahlten Pilot das Nutzungsrecht des Kunden und die Abrechnung? Nicht Gegenstand ist die Lizenz des eigenen Quellcodes (D-STK-14 in [tech-stack-und-lizenzen.md](../architecture/tech-stack-und-lizenzen.md)).
2. **Stufen:** Der [Release-Plan](../backlog/release-plan.md) führt D1, R0, R1, R2 und PILOT. PILOT Teil A bringt den Release Candidate (OPS-01), danach folgt G-RC. Teil B bringt Pentest, Verträge und den Pilot, danach folgt G-PILOT mit Freigabe durch den Owner. G-R0 ist am 16.12.2026 nicht erreicht; Abnahme 1 verlangt alle acht ADRs entschieden (Release-Plan 5.2). Rechtliche Prüfung und Verträge sind für PILOT offen (Release-Plan Abschnitt 6).
3. **Variante:** Empfohlenes Ziel für den ersten Pilot ist Variante A (`shared`), also eine LeLu-Instanz bei einem Schweizer Hoster ([ADR-004](ADR-004-hosting-provider-vertraege.md), Empfehlung Hosting Nr. 1; Release-Plan OP-05). `dedicated` ist für den ersten Pilot ausgeschlossen (X-05 in [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md)). Für Variante B empfiehlt [ADR-008](ADR-008-offline-deployment.md) OP 1 den Einsatz erst nach T15 und RG-11/RG-12. `shared` verlangt nach K-11 eine schriftliche Bestätigung der logischen Mandantentrennung im Pilotvertrag.
4. **Stand D1:** Es gibt keine Funktion für Lizenz, Aktivierung, Nutzerplätze oder Rechnung. Die Startprüfung `START_TELEMETRY_OFF` verbietet Lizenzendpunkte in allen Varianten (bereitstellungsvarianten.md 7.1). `usage_daily` zählt je Mandant (fester Demo-Mandant), Tag, Route und Entscheid die Anfragen sowie die Tokens ein und aus; Treffer je Kategorie stehen in der eigenen Tabelle `usage_categories_daily`. Gezählt werden auch blockierte Eingaben (ohne Tokens) und Fehler nach dem Versand (Tokens laut Anbieter). Es gibt keine Zählung je Person oder Schlüssel. `GET /api/v1/usage` liefert für einen Zeitraum bis 366 Tage Aggregate je Tag und Route mit `decision_counts` und `category_counts`, ohne Gruppierung nach Akteur, Team oder Schlüssel. Das Kostenfeld `estimated_cost_minor` erscheint nur mit konfiguriertem Kostenmodell; D1 setzt es nie.
5. **R1 und R2:** COST-01 (R1) bringt Rate- und Budgetlimits mit 429 und `Retry-After` und eine Nutzungsübersicht nur aggregiert, für einen Mandanten. COST-02 (R2) setzt die Quoten je Mandant atomar durch; UI-01 (R2) bringt den CSV-Export der Verwaltung. Nach [ADR-011](ADR-011-zaehler-und-limits.md) zählt der `CounterPort` Rate, Concurrency, Tagesbudget und Arbeitseinheiten je Mandant; `settle` bucht eine Reservation idempotent ab (Z-04). Das Budgetmodell (Einheit, Höhe der Reservation, Verbrauch abgelehnter Anfragen) legt das Team in COST-02 fest; ADR-011 OP 2 empfiehlt «Budget zählt nur Provideraufrufe». Wer die Limits setzt, ist offen (GAP-DATA-10). Das Zielmodell führt `estimated_cost_micros` mit `NOT NULL DEFAULT 0` und `requests_with_usage` ([Datenmodell](../architecture/datenmodell-und-mandantentrennung.md) 5.3, DAT-019, GAP-DATA-11) und hält 12 Monate als Startwert (DAT-041). Rechnungsdaten liegen ausserhalb des Systems (DAT-042; DI-103 im [Dateninventar](../security/dateninventar.md)).
6. **Anbieterverträge:** ADR-004 Teil 2 empfiehlt für den Pilot BYOK. Der Kunde schliesst den Vertrag mit dem Anbieter; Einstellungen wie das Ausgabenlimit liegen in seinem Konto und sind für LeLu nicht einsehbar (ADR-004 Teil 2, V3). Für BYOK gilt in [anbieter-schluesselverwaltung.md](../design/providers/anbieter-schluesselverwaltung.md) Abschnitt 2, Zeile «Abrechnungsbezug»: «Anbieter rechnet direkt mit dem Kunden ab. `usage_daily` dient nur Quoten und Transparenz.» Datenmodell 10.3 nennt `usage_daily` allgemein Berichts- und Abrechnungsgrundlage; Grundlage einer Weiterverrechnung ist es nur, wenn LeLu Vertragspartei ist. Das empfiehlt ADR-004 OP 4 erst nach LEG-01 und mit einem neuen ADR.
7. **Sperre:** Vorhanden sind auf `main`: Threat Model 12 und 14.2 G-11 verlangen `status=suspended` als Abschaltmechanismus, vor dem ersten echten Provideraufruf geübt (T-SEC-25); die [Freigabe-Checkliste](../konzeption/freigabe-checkliste.md) führt das als FC-SP-09. Der [Runbook-Index](../runbooks/README.md) plant RB-09 «Löschbegehren und Mandantenkündigung» (Auslöser Kündigung) und RB-11 «Missbrauch, Kostenanomalie und Sperrung eines Mandanten»; beide Dateien fehlen noch. [rb-01](../runbooks/rb-01-datenschutzvorfall.md) Schritt 2.3 und [rb-03](../runbooks/rb-03-klassifikator-ausfall.md) Schritt 4.6 setzen `status=suspended`, rb-03 nur mit Entscheid des Owners. AK-T14 und MK-T12 testen einen gesperrten Mandanten. Den Weg sehen Datenmodell 6.3 und 6.4 sowie MK-61 und MK-64 ([mandantenkontext-token-bis-datenbank.md](../design/platform/auth/mandantenkontext-token-bis-datenbank.md)) vor: `gw_provisioner` ändert den Status im `PlatformContext` und schreibt `platform_events`. Es fehlen: ein Ticket, das diesen Weg für Sperre und Wiederfreigabe baut, das Vertragsende ohne Kündigung als Auslöser in RB-09 und ein Aufbewahrungskonzept für Rechnungsdaten. Die kommerziellen Lücken führt GAP-069 ([gap-analyse.md](../requirements/gap-analyse.md)).
8. **ANNAHME A-25-1:** Der erste bezahlte Pilot ist der begrenzte Low-Risk-Pilot aus PILOT-01 auf einer Instanz der Variante A. **ANNAHME A-25-2:** Preise und Pakete bleiben unvalidierte Annahmen (A-06, CON-035). **Begriff Periode:** der im Vertrag festgelegte Abrechnungszeitraum der Gebühr; für den ersten Pilot empfiehlt Nr. 9 eine Periode je Pilotphase.

## Entscheidungstreiber

1. Sicherheitsinvarianten: kein neuer Egress, kein Rückkanal, keine Inhalte in Zählern (ADR-011 ZD-02, `START_TELEMETRY_OFF`).
2. Datenschutz: nur Aggregate je Mandant, keine Rangliste je Person (CON-028, Must), kein neuer Empfänger ohne Prüfung.
3. Verfügbarkeit: kein neuer Grund für eine Sperre des Dienstes ausser Sicherheit und Vertragsende.
4. Aufwand bis G-PILOT: möglichst nur, was geplante Tickets ohnehin bauen.
5. Öffentliches Repository: keine Preise, Beträge oder Kundennamen (README Regel 6).
6. Umkehrbarkeit: nutzungsabhängige Anteile oder LeLu als Vertragspartei bleiben später ohne Umbau möglich.

## Optionen

### Option A: Vertrag, Pauschale und BYOK

Das Nutzungsrecht steht im Vertrag; je Kunde gibt es einen Mandanten. Die Software prüft keine Lizenz. Den Zugang steuert der Betreiber über den Status des Mandanten. Der Kunde trägt die Anbieterkosten über eigenen Vertrag und eigenen Schlüssel. LeLu verrechnet eine feste Gebühr je Periode von Hand, ausserhalb des Gateways. Seine Nutzung sieht der Kunde in der vorhandenen Nutzungsübersicht; sie dient Quoten und Transparenz, nicht der Rechnung.

### Option B: Lizenzschlüssel und Aktivierung in der Software

Jede Instanz oder jeder Mandant braucht einen signierten Lizenzschlüssel mit Laufzeit und Umfang. Ohne gültigen Schlüssel sperrt das Gateway. In Variante A betreibt LeLu die Instanz selbst; der Schlüssel schützt dort nichts, was der Mandantenstatus nicht schon leistet.

### Option C: Weiterverkauf von Tokens mit integrierter Abrechnung

LeLu schliesst die Anbieterverträge (ADR-004 Option 2) und verrechnet Tokens weiter. Das Gateway führt Preise je Route, erstellt Rechnungen und wickelt Zahlungen über einen Zahlungsdienstleister ab.

### Option D: Abrechnung je Person

Der Preis richtet sich nach der Zahl der Nutzerinnen und Nutzer. Das Gateway zählt aktive Personen je Mandant und Periode.

## Trade-offs

| Kriterium | A: Vertrag, Pauschale, BYOK | B: Lizenzschlüssel | C: Weiterverkauf | D: je Person |
|---|---|---|---|---|
| Sicherheit und Invarianten | keine neue Komponente im Anfragepfad | Prüfung beim Start oder je Anfrage; neuer Signaturschlüssel | neue Datenklasse Zahlungsdaten; neuer Dienst mit Egress | Zählung braucht Personenbezug |
| Datenschutz | nur Aggregate je Mandant beim Kunden (DI-54, DI-56) | neutral | Rechnungs- und Zahlungsdaten im System; Zahlungsdienstleister als weiterer Empfänger | `usage_daily` enthält keinen Akteur (DI-54, Datenmodell 9); eine Zählung bräuchte `actor_ref` aus dem Audit |
| Aufwand und Komplexität | klein: vorhandene Übersicht und Export; neu nur ein Plattformweg für die Sperre | mittel: Format, Signatur, Verlängerung, Fehlerpfade | hoch: Preislogik, Rechnung, Zahlung, Mahnung | mittel; vor R2 ohne OIDC nicht zählbar |
| Betrieb (SaaS und On-Prem) | SaaS: Statuswechsel durch den Betreiber; On-Prem nach ADR-008 OP 3 | eine abgelaufene oder beschädigte Lizenz sperrt den Betrieb (ADR-008 OP 3) | Weitergabe von Unterauftragsänderungen der Anbieter (ADR-004 Teil 2) | Zählung muss in allen Varianten gleich laufen |
| Umkehrbarkeit | hoch: B, C oder D später ergänzbar | mittel | gering: Verträge und Haftung binden | mittel |
| Vertrag und rechtliche Prüfung | Vertrag mit dem Kunden; Anbieterverträge beim Kunden | wie A, dazu Regeln für Sperren bei Fehlern | LeLu trägt das Vertragsrisiko gegenüber dem Anbieter; LEG-01 vor jedem Einsatz | wie A, dazu Datenschutz- und juristische Prüfung |

Kernaussage: A deckt den ersten Pilot mit dem, was R1 und R2 ohnehin bauen, ausser einem Plattformweg für Sperre und Wiederfreigabe. B bringt in Variante A keinen zusätzlichen Schutz, aber einen neuen Ausfallgrund. C setzt LeLu als Vertragspartei voraus; ADR-004 OP 4 empfiehlt das erst nach LEG-01 und mit einem neuen ADR. D braucht eine Zählung je Person, die das Datenmodell bewusst vermeidet.

## Entscheid

### Empfehlung (Entscheid des Inhabers ausstehend)

**E1 Lizenz in Variante A.** Optionen: (a) Lizenz nur im Vertrag, je Kunde ein Mandant, keine Lizenzschlüssel und keine Aktivierung in der Software; (b) Lizenzschlüssel nach Option B. Empfehlung: (a). Den Zugang steuert der Betreiber über den Status des Mandanten. Bei Vertragsende setzt er `suspended`; der Schlüssel-Lookup liefert dann `usable = false` (Datenmodell 7). Für Variante B empfiehlt ADR-008 OP 3 im MVP eine rein vertragliche Lizenz ohne technische Prüfung; dieser ADR entscheidet OP 3 nicht ein zweites Mal.

**E2 Anbieterkosten.** Optionen: (a) BYOK nach ADR-004, Empfehlung Provider-Verträge Nr. 1; (b) Weiterverkauf durch LeLu nach Option C. Empfehlung: (a). LeLu verkauft im Pilot keine Tokens weiter. Folgen: Im Pilot gibt es nur Kundenschlüssel. Sie liegen im Secret Store aus ROUTE-01, verschlüsselt nach ADR-007 E4, nie im Klartext in Datenbank, Log oder Antwort. Rotation und Widerruf beim Anbieter macht der Kunde. Für die Abrechnung braucht das Gateway keine Preise: ohne Kostenmodell fehlt `estimated_cost_minor` in der D1-API, und `estimated_cost_micros` bleibt im Zielmodell 0. Wird eine Antwort nach dem Versand gesperrt, sind die Anbieterkosten trotzdem angefallen ([inhaber-zusammenfassung-infrastruktur.md](../konzeption/inhaber-zusammenfassung-infrastruktur.md) Abschnitt 6, Nr. 8).

**E3 Abrechnungsgrundlage.** Optionen: (a) feste Gebühr je Periode nach Vertrag, Rechnung von Hand ausserhalb des Gateways; (b) nutzungsabhängige Rechnung ab Pilotstart; (c) Rechnung aus dem Gateway. Empfehlung: (a). Das Gebührenmodell steht in diesem ADR; Höhe und Pakete stehen nur im internen Dokument (CON-035, GAP-069). Unter (a) und BYOK sind Nutzungszahlen keine Rechnungsgrundlage. (b) widerspräche bei BYOK anbieter-schluesselverwaltung.md Abschnitt 2 und bräuchte dort eine Änderung. Der Kunde sieht seine Nutzung über `GET /api/v1/usage` (COST-01) und exportiert sie über den CSV-Export aus UI-01 (DI-56: Rolle Auditor; der Tenant owner liest nach DI-54). Ein eigener Bericht ist nicht nötig. Zahlen je Person sind ausgeschlossen (CON-028); das zu ändern bräuchte eine Änderung der Anforderung und eine juristische Prüfung. Eine Weitergabe von Nutzungszahlen an LeLu ist nicht Teil der Empfehlung (Nr. 11). `gw_provisioner` hat kein Recht auf `usage_daily`; `gw_maintenance` liest es nur für Jobs wie Retention und Abgleich (Datenmodell 6.3, 6.4), und Release-Plan OP-07 empfiehlt Supportzugriff erst nach PILOT, also auch während des Pilots keinen Supportzugriff auf Mandantendaten.

**E4 Zahlungsabwicklung.** Optionen: (a) keine Zahlungsabwicklung im Gateway; (b) Zahlungsdienstleister im Gateway. Empfehlung: (a). Keine Kartendaten, kein Zahlungsdienstleister, keine Rechnungsadressen im System. Zahlungsdaten wären eine neue Datenklasse mit neuem Empfänger und neuem Egress, ohne Nutzen für eine Pauschale.

**E5 Quoten und Ausgabenlimit.** Keine Wahl: Threat Model 14.2 G-10 verlangt vor dem ersten echten Provideraufruf atomare Budget- und Rate-Limits im Gateway und zusätzlich ein Ausgabenlimit beim Anbieter; ADR-023 AB-6 bindet echte Anbieter an G-01 bis G-14. Ein Ausgabenlimit allein ist deshalb keine Option. Bei BYOK liegt das Ausgabenlimit im Konto des Kunden (ADR-004 Teil 2, V3); der Pilotvertrag braucht eine Bestätigung des Kunden, dass es gesetzt ist. Eine Ablehnung wegen Quote erzeugt keinen Provideraufruf (ADR-011 Z-01). Offen und hier nicht entschieden: wer die Quotenwerte setzt (Nr. 5) und die Budgeteinheit (Nr. 6).

Abgelehnt oder zurückgestellt:

- Integrierte Abrechnung mit Zahlungsdienstleister: zurückgestellt; neue Datenklasse und neuer Empfänger, ohne Nutzen für eine Pauschale.
- Lizenzschlüssel in Variante A: abgelehnt; neuer Ausfallgrund ohne Schutzgewinn. Eine Prüfung über einen Lizenzendpunkt schliesst `START_TELEMETRY_OFF` ohnehin aus.
- LeLu als Vertragspartei der Anbieter mit Weiterverkauf von Tokens: zurückgestellt; ADR-004 OP 4 empfiehlt das erst nach LEG-01 und mit einem neuen ADR, der ADR-004 Teil 2 ersetzt.
- Abrechnung je Person: abgelehnt. CON-028 verbietet Ranglisten je Person; DI-54 und Datenmodell 9 halten den Akteur aus `usage_daily`. Eine Zahl aktiver Personen bräuchte `actor_ref` aus dem Audit sowie eine Datenschutz- und juristische Prüfung; vor R2 gibt es zudem keine Anmeldung über OIDC.

### Umsetzung entlang des Release-Plans

| Stufe | Beitrag | Tickets | Gate |
|---|---|---|---|
| R1 | Rate- und Budgetlimits für einen Mandanten, 429 mit `Retry-After`, Nutzungsübersicht nur aggregiert; Kundenschlüssel im Secret Store | COST-01, ST-API-14, ROUTE-01 | G-R1 |
| R2 | Quoten je Mandant; Mandanten mit RLS und OIDC; Löschauftrag für das Offboarding; CSV-Export in der Verwaltung; neu: Plattformweg für Sperre und Wiederfreigabe | COST-02, DB-01, IAM-01, DB-03, UI-01 | G-R2 |
| PILOT Teil A | RB-09 mit Vertragsende als Auslöser, RB-11 und Abschaltübung T-SEC-25 auf Staging; Alarm bei ungewöhnlichen Kosten, gemessen an Tokens | OPS-01, OPS-03 | G-RC |
| PILOT Teil B | Pilotvertrag mit Pauschale, Quoten, Bestätigung des Ausgabenlimits, Pflichten bei BYOK und Bestätigung nach K-11; juristische Prüfung | LEG-01, PILOT-01 | G-PILOT mit Freigabe durch den Owner |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Quoten je Mandant | T11 grün: Budget atomar je Mandant, 429 mit `Retry-After`, kein Provideraufruf nach Ablehnung | QA/Test Engineer | COST-01, COST-02 | offen |
| Ausgabenlimit beim Anbieter | Bestätigung des Kunden im Pilotvertrag vor dem ersten echten Provideraufruf (G-10) | Security Engineer | LEG-01, PILOT-01 | offen |
| Nutzungszahlen nur beim Kunden | Übersicht und Export ohne Feld zu Person, Team oder Schlüssel; Canary-Suche ohne Treffer (T08); kein Zugriff auf Zahlen anderer Mandanten (T05) | Privacy Engineer | COST-01, UI-01 | offen |
| Sperre bei Vertragsende | Status `suspended`: 401 `principal_inactive` (AK-T14), nächste Anfrage abgewiesen (MK-T12), Daten bleiben bis zum Löschauftrag; Wiederfreigabe ohne Datenverlust; Eintrag in `platform_events`; T-SEC-25 geübt | Security Engineer | neu (Epic DB), OPS-01 | offen |
| Kein Lizenz- und Zahlungspfad | `START_TELEMETRY_OFF` grün; Egress-Allowlist ohne Lizenz- oder Zahlungsdienst | Security Engineer | OPS-01 | offen |
| Vertrag und Aufbewahrung | Pilotvertrag und Frist für Rechnungsdaten juristisch geprüft, mit externer Prüfung | Owner LeLu KLG als Vertragspartei; Zuarbeit Privacy Engineer | LEG-01 | offen |

Neubeurteilung, wenn: Messdaten aus dem Pilot einen nutzungsabhängigen Anteil nahelegen; LEG-01 LeLu als Vertragspartei freigibt; Variante B angeboten wird (ADR-008 OP 3); ein Vertrag Nutzungszahlen für LeLu verlangt.

## Konsequenzen

**Positiv:** Keine neue Komponente im Anfragepfad, kein neuer Egress, keine neue Datenklasse. Neu ist nur ein Plattformweg für Sperre und Wiederfreigabe. Nutzungszahlen bleiben beim Kunden. Beträge bleiben ausserhalb von Repository und Software.

**Negativ und Restrisiken:**

- Eine Pauschale bildet hohe Nutzung nicht ab; Schutz bieten nur Quoten und Ausgabenlimit (E5; RISK-SEC-09, RISK-SEC-18).
- Bei BYOK sieht LeLu weder die Kosten noch das Ausgabenlimit beim Anbieter; der Vertrag stützt sich auf die Bestätigung des Kunden.
- Fehlt `usage` in der Antwort, bucht `settle` die Reservation als Verbrauch (ADR-011 Z-04). `usage_daily` zählt die Anfrage dagegen ohne Tokens (D1 mit null Tokens, Zielmodell über `requests_with_usage`). Budgetzähler und Nutzungsübersicht können deshalb abweichen.
- Scheitert der Abschluss nach dem Versand oder wird die Antwort gesperrt, sind Anbieterkosten angefallen (RISK-ARCH-04, RISK-SCL-13). Wiederholungen durch den Client können doppelte Kosten auslösen (ST-API-15). Bei BYOK fallen beide Kosten im Konto des Kunden an; ob der Pilotvertrag dazu etwas regelt, ist juristisch zu prüfen (LEG-01).
- Bei sehr kleinen Mandanten sind Aggregate personenbeziehbar (DI-54).
- FR-052 (Should) verlangt Produktmetriken aus Metadaten, darunter Kosten je Anfrage. Ohne Kostenmodell ist diese Kennzahl bei BYOK nicht berechenbar; ob LeLu mandantenübergreifende Kennzahlen erhält, gehört zu Nr. 11.
- Die Lizenz ist technisch nicht durchgesetzt; Durchsetzung bleibt Sache von Vertrag und Mandantenstatus.
- Der Plattformweg für die Sperre erweitert R2; eine Schätzung fehlt noch.

**Folgearbeiten:** Plattformweg für Sperre und Wiederfreigabe; Vertragsende ohne Kündigung als Auslöser in RB-09; Aufbewahrungskonzept für Rechnungsdaten ausserhalb des Gateways; Vertragsbausteine im internen Bereich; Hinweise zu Quoten, Ausgabenlimit und Wiederholungen in der Entwicklerdokumentation.

**Auswirkungen auf Sicherheit und Datenschutz:** Die Empfehlung schafft keinen neuen Empfänger: Übersicht und Export bleiben beim Kunden (DI-56: `admin_event` je Export; «nicht zwischenspeichern» und «ohne `actor_ref` als Standard» sind dort Vorschläge). Eine Weitergabe von Nutzungszahlen an LeLu wäre ein neuer Empfänger mit neuem Zweck und ist offen (Nr. 11). Die Sperre nutzt den vorhandenen Lookup mit `usable = false`. Zahlungsdaten kommen nicht ins System.

## Quellen

Interne Grundlagen auf `main` am 16.12.2026; dieser ADR stützt sich auf keine externe Quelle.

1. `docs/backlog/release-plan.md` Abschnitte 2, 5.2 bis 5.5 und 6, OP-05, OP-07.
2. `docs/backlog/backlog.json`: COST-01, COST-02, ROUTE-01, IAM-01, DB-01, DB-03, UI-01, OPS-01, OPS-03, LEG-01, PILOT-01, ST-API-14, ST-API-15.
3. `docs/adr/ADR-004-hosting-provider-vertraege.md` (Teil 2 mit V3, OP 4, OP 7), `docs/adr/ADR-007-schluesselmanagement.md`, `docs/adr/ADR-008-offline-deployment.md` (OP 1, OP 3), `docs/adr/ADR-011-zaehler-und-limits.md` (Z-01, Z-04, ZD-02, OP 2), `docs/adr/ADR-023-abweichungen-demo-d1.md` (AB-6).
4. `docs/design/platform/ops/bereitstellungsvarianten.md` Abschnitte 2, 6 (K-11, X-05) und 7.1; `docs/design/providers/anbieter-schluesselverwaltung.md` Abschnitt 2.
5. `docs/architecture/datenmodell-und-mandantentrennung.md` Abschnitte 5.3, 6.3, 6.4, 7, 9, 10.3, 11 und 14 (DAT-019, GAP-DATA-10, GAP-DATA-11); `docs/architecture/tech-stack-und-lizenzen.md` (D-STK-14).
6. `docs/security/dateninventar.md` (DI-54, DI-56, DI-103); `docs/security/threat-model.md` Abschnitt 12, 14.2 (G-10, G-11, T-SEC-25), RISK-SEC-09, RISK-SEC-18; `docs/architecture/architekturvalidierung.md` (RISK-ARCH-04); `docs/architecture/skalierbarkeit-und-kapazitaet.md` (RISK-SCL-13).
7. `docs/konzeption/freigabe-checkliste.md` (FC-SP-09); `docs/runbooks/README.md` (RB-09, RB-11), `rb-01-datenschutzvorfall.md` Schritt 2.3, `rb-03-klassifikator-ausfall.md` Schritt 4.6; `docs/design/platform/auth/api-schluessel-format-und-speicherung.md` (AK-T14), `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (MK-61, MK-64, MK-T12).
8. `docs/requirements/anforderungskatalog-teil-a.md` (CON-010, CON-028, CON-035, DAT-041, DAT-042, A-06, D-01, E-12, FR-046, FR-052, GAP-RA-13); `docs/requirements/gap-analyse.md` (GAP-069); `docs/konzeption/inhaber-zusammenfassung-infrastruktur.md` Abschnitt 6.
9. Code D1: `apps/gateway/src/gateway/adapters/persistence/sqlite/_schema.py` (`usage_daily`, `usage_categories_daily`), `apps/gateway/src/gateway/application/data/chat.py` (Zählung auch bei Block und Fehler), `packages/contracts/openapi/gateway-d1.yaml` (`GET /api/v1/usage`).

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | E1 Lizenz in Variante A | (a) nur Vertrag, Zugang über den Mandantenstatus; (b) Lizenzschlüssel | (a); Variante B nach ADR-008 OP 3 |
| 2 | E2 Anbieterkosten | (a) BYOK; (b) Weiterverkauf durch LeLu | (a), wie die Empfehlung zu ADR-004 OP 4 |
| 3 | E3 Abrechnungsgrundlage | (a) Pauschale je Periode, Rechnung von Hand; (b) nutzungsabhängig ab Start; (c) Rechnung aus dem Gateway | (a); Nutzungszahlen nur für Quoten und Transparenz |
| 4 | E4 Zahlungsabwicklung | (a) keine im Gateway; (b) Zahlungsdienstleister | (a) |
| 5 | Wer setzt die Quotenwerte (GAP-DATA-10) | (a) Betreiber als Plattformfeld des Mandanten, ausserhalb der Mandantenkonfiguration, weil `gw_provisioner` darauf keinen Zugriff hat (Datenmodell 6.3); (b) Tenant owner in der Mandantenkonfiguration, Werte im Vertrag; (c) Obergrenze nach (a), Werte darunter nach (b) | (c); Festlegung durch den Datenbank-Architekten mit GAP-DATA-10 in DB-01 und COST-02 |
| 6 | Budgeteinheit | (a) Tokens der Provideraufrufe; (b) Zahl der Provideraufrufe; (c) Tokens und Anfragen einschliesslich blockierter | Festlegung durch das Team in COST-02 nach ADR-011 OP 2; dessen Empfehlung «Budget zählt nur Provideraufrufe» schliesst (c) aus |
| 7 | Höhe der Pauschale und Pakete | (a) eine Pauschale für alle Pilotkunden; (b) Pakete nach Quotenhöhe | Entscheid des Owners; siehe internes Dokument, nicht im Repo |
| 8 | Vertragsvorlagen (Pilotvertrag, Nutzungsbedingungen, Auftragsbearbeitung) | (a) eigene Vorlagen mit externer juristischer Prüfung; (b) Vorlagen extern erstellen lassen | (a); juristische Prüfung in LEG-01 vor G-PILOT |
| 9 | Rechnungsrhythmus | (a) einmal je Pilotphase; (b) monatlich | (a) für den ersten Pilot; (b) bei Verlängerung |
| 10 | Nutzungsabhängiger Anteil | (a) nie; (b) nach dem Pilot mit Messdaten prüfen | (b), als neuer ADR, der E3 ersetzt (README Regel 4); bei BYOK mit Änderung von anbieter-schluesselverwaltung.md Abschnitt 2 |
| 11 | Nutzungszahlen an LeLu | (a) keine Weitergabe; (b) Weitergabe nach Vertrag | (a) im Pilot; (b) nur mit festgelegtem Zweck, Granularität und Aufbewahrung sowie Datenschutz- und juristischer Prüfung in LEG-01 |
| 12 | Aufbewahrung abrechnungsrelevanter Daten | (a) Rechnungsdaten nur in der Buchhaltung ausserhalb des Gateways; (b) im Gateway | (a); Frist nach gesetzlichen Pflichten, juristisch zu prüfen (DAT-042, DI-103) |
| 13 | Zeitpunkt des Entscheids | (a) gesamter ADR bis G-R0; (b) E2 mit ADR-004 OP 4 bis G-R0, der Rest bis G-R1 | (b): G-R0 verlangt ADR-001 bis ADR-008 entschieden (Release-Plan 5.2), ADR-004 OP 7 nennt OP 4 als nötig für G-R0; ADR-008 OP 1 und OP 3 fallen mit ADR-008 unter G-R0. Dieser ADR verzögert sie nicht. Der Rest bis G-R1, damit R2 die Sperre einplanen kann |

## Auswirkungen auf das Backlog

Tickets mit «neu» stehen nicht in `backlog.json`; sie sind Vorschläge, die Nummer vergibt der Integrator.

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ARCH-01 | Entscheid des Owners zu den offenen Punkten eintragen, Index nachführen | dieser ADR | Status «Angenommen» mit Datum |
| COST-02 | Budgeteinheit nach ADR-011 OP 2 festlegen; Quotenwerte je Mandant nach Entscheid zu Nr. 5 | Nr. 5 und 6, GAP-DATA-10 | T11 grün |
| UI-01 | CSV-Export umfasst die Nutzungsübersicht (DI-56, FR-046), Rolle Auditor; Felder wie `GET /api/v1/usage`, ohne Person, Team oder Schlüssel | COST-01 | Validierung «Nutzungszahlen nur beim Kunden» erfüllt |
| neu, Epic DB (R2) | Mandant sperren und wieder freigeben (`active` und `suspended`) über einen Plattformweg mit `gw_provisioner`; Eintrag in `platform_events`; baut auf Datenmodell 6.3 und 6.4, MK-61, MK-64, G-11, AK-T14 und MK-T12 auf. Erweitert den Umfang von R2; Schätzung fehlt noch | DB-01, IAM-01 | Validierung «Sperre bei Vertragsende» erfüllt |
| OPS-01 | RB-09 um Vertragsende ohne Kündigung als Auslöser ergänzen; RB-11 mit dem Plattformweg; Abschaltübung T-SEC-25 (FC-SP-09) | Sperre (neu, DB) | Runbooks geprüft, Übungsprotokoll T-SEC-25 |
| LEG-01 | Pilotvertrag, Nutzungsbedingungen, Bestätigung des Ausgabenlimits und Aufbewahrung von Rechnungsdaten juristisch prüfen (Inhalte nur im internen Bereich) | E1 bis E5 | externe Prüfung abgeschlossen |
