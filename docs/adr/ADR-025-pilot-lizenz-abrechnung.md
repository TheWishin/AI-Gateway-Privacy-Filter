# ADR-025: Lizenz und Abrechnung im ersten bezahlten Pilot

Version 0.1 (Entwurf Konzeptionsphase) · 16.12.2026 · Team Gateway AI — Software-Architekt · Bezug: Master-Spezifikation v0.2 §01 P08 und «Kommerzielle Hypothese», §05 Retention, §08 «Varianten», §10 «Release Gates»

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| Datum des Entscheids | offen (Vorschlag vom 16.12.2026) |
| Ticket | ARCH-01; Umsetzung COST-01, COST-02, DB-03, UI-01, OPS-01, LEG-01, PILOT-01 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-004 (Hosting, Vertragspartei der Anbieter), ADR-007 (Anbieter-Schlüssel), ADR-008 (Variante B, Lizenz ohne Heartbeat), ADR-011 (Zähler und Limits), ADR-023 (AB-6) |

Die Spezifikation weist die Vertrags- und Preisgestaltung dem Auftraggeber zu (CON-010, D-01 und E-12 im [Anforderungskatalog Teil A](../requirements/anforderungskatalog-teil-a.md)). Solche Entscheide nimmt der Owner LeLu KLG an ([README](README.md), Regel 5). Dieses Dokument enthält deshalb eine **Empfehlung**, keinen Entscheid. Es nennt keine Preise und keine Beträge; sie stehen nur in den privaten kaufmännischen Unterlagen (siehe internes Dokument, nicht im Repo). Aussagen zu Verträgen, Rechnungen und Aufbewahrungsfristen sind technischer Sachstand, keine Rechtsberatung. Eine Rechtsperson prüft sie in LEG-01.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Software-Architekt |
| Beteiligte Fachrollen | Privacy Engineer, Security Engineer, Datenbank-Architekt, DevOps/Platform Engineer |
| Annahme durch | Owner LeLu KLG |

## Kontext

1. **Frage:** Wie regeln Vertrag und Gateway im ersten bezahlten Pilot das Nutzungsrecht des Kunden und die Abrechnung? Nicht Gegenstand ist die Lizenz des eigenen Quellcodes (D-STK-14 in [tech-stack-und-lizenzen.md](../architecture/tech-stack-und-lizenzen.md)).
2. **Stufen:** Der [Release-Plan](../backlog/release-plan.md) führt D1, R0, R1, R2 und PILOT. PILOT Teil A bringt den Release Candidate (OPS-01), danach folgt G-RC. Teil B bringt Pentest, Verträge und den Pilot, danach folgt G-PILOT mit Freigabe durch den Owner. LEG-01 läuft ab R0 parallel. G-R0 ist am 16.12.2026 nicht erreicht (Release-Plan 5.2). Rechtliche Prüfung und Verträge sind für PILOT offen (Release-Plan Abschnitt 6).
3. **Variante:** Ziel für den ersten Pilot ist Variante A (`shared`), also eine LeLu-Instanz bei einem Schweizer Hoster ([ADR-004](ADR-004-hosting-provider-vertraege.md), Empfehlung Hosting Nr. 1; Release-Plan OP-05). `dedicated` ist für den ersten Pilot ausgeschlossen (X-05 in [bereitstellungsvarianten.md](../design/platform/ops/bereitstellungsvarianten.md)). Variante B ([ADR-008](ADR-008-offline-deployment.md)) kommt erst nach T15 und RG-11/RG-12 (ADR-008 OP 1). `shared` verlangt nach K-11 eine schriftliche Bestätigung der logischen Mandantentrennung im Pilotvertrag.
4. **Stand D1:** Es gibt keine Funktion für Lizenz, Aktivierung, Nutzerplätze oder Rechnung. Die Startprüfung `START_TELEMETRY_OFF` verbietet Lizenzendpunkte in allen Varianten (bereitstellungsvarianten.md 7.1). D1 zählt in `usage_daily` je Mandant (fester Demo-Mandant), Tag, Route und Entscheid die Anfragen sowie die Tokens ein und aus, dazu Treffer je Kategorie. Gezählt werden auch blockierte Eingaben (ohne Tokens) und Fehler nach dem Versand (Tokens laut Anbieter). Kosten zählt D1 nicht. Es gibt keine Zählung je Person oder Schlüssel. `GET /api/v1/usage` liefert die Werte nur aggregiert; Kostenfelder erscheinen nur mit konfiguriertem Kostenmodell, D1 setzt sie nie.
5. **R1 und R2:** COST-01 (R1) bringt Rate- und Budgetlimits mit 429 und `Retry-After` und eine Nutzungsübersicht nur aggregiert, für einen Mandanten. COST-02 (R2) setzt die Quoten je Mandant atomar durch. Nach [ADR-011](ADR-011-zaehler-und-limits.md) zählt der `CounterPort` Rate, Concurrency, Tagesbudget und Arbeitseinheiten je Mandant in der Datenbank; die Abrechnung einer Reservation ist idempotent (Z-04). Einheit und Höhe des Budgets sind offen (ADR-011 OP 2, GAP-RA-13). Im Zielmodell ist `usage_daily` Berichts- und Abrechnungsgrundlage ([Datenmodell](../architecture/datenmodell-und-mandantentrennung.md) 10.3), mit 12 Monaten Aufbewahrung als Startwert (DAT-041). Rechnungsdaten liegen ausserhalb des Systems (DAT-042; DI-103 im [Dateninventar](../security/dateninventar.md)).
6. **Anbieterverträge:** ADR-004 Teil 2 empfiehlt für den Pilot BYOK. Der Kunde schliesst den Vertrag mit dem Anbieter, und der Anbieter rechnet direkt mit ihm ab ([anbieter-schluesselverwaltung.md](../design/providers/anbieter-schluesselverwaltung.md) Abschnitt 2). LeLu als Vertragspartei folgt erst nach LEG-01 und mit einem neuen ADR (ADR-004 OP 4).
7. **Lücken:** Kein Ticket deckt einen Nutzungsbericht je Mandant für die Rechnung, die Sperre eines Mandanten bei Vertragsende oder die Aufbewahrung von Rechnungsdaten. Es gibt nur das Runbook «Tenant sperren» in OPS-01 und den Status `suspended` im Zielmodell (Datenmodell 5.3). Die kommerziellen Lücken führt GAP-069 ([gap-analyse.md](../requirements/gap-analyse.md)); Details stehen im internen Dokument.
8. **ANNAHME A-25-1:** Der erste bezahlte Pilot ist der begrenzte Low-Risk-Pilot aus PILOT-01 auf einer Instanz der Variante A. **ANNAHME A-25-2:** Preise und Pakete bleiben unvalidierte Annahmen (A-06, CON-035).

## Entscheidungstreiber

1. Sicherheitsinvarianten: kein neuer Egress, kein Rückkanal, keine Inhalte in Zählern und Berichten (ADR-011 ZD-02, `START_TELEMETRY_OFF`).
2. Datenschutz: nur Aggregate je Mandant, keine Auswertung je Person (CON-028), kein neuer Empfänger ohne Prüfung.
3. Verfügbarkeit: kein neuer Grund für eine Sperre des Dienstes ausser Sicherheit und Vertragsende.
4. Aufwand bis G-PILOT: möglichst nur, was geplante Tickets ohnehin bauen.
5. Öffentliches Repository: keine Preise, Beträge oder Kundennamen (README Regel 6).
6. Umkehrbarkeit: nutzungsabhängige Anteile oder LeLu als Vertragspartei bleiben später ohne Umbau möglich.

## Optionen

### Option A: Vertrag, Pauschale, BYOK und Nutzungsbericht

Das Nutzungsrecht steht im Vertrag; je Kunde gibt es einen Mandanten. Die Software prüft keine Lizenz. Den Zugang steuert der Betreiber über den Status des Mandanten. Der Kunde trägt die Anbieterkosten über eigenen Vertrag und eigenen Schlüssel. LeLu verrechnet eine feste Gebühr je Periode von Hand, ausserhalb des Gateways. Das Gateway liefert einen Nutzungsbericht je Mandant und Periode aus den vorhandenen Zählern.

### Option B: Lizenzschlüssel und Aktivierung in der Software

Jede Instanz oder jeder Mandant braucht einen signierten Lizenzschlüssel mit Laufzeit und Umfang. Ohne gültigen Schlüssel sperrt das Gateway. In Variante A betreibt LeLu die Instanz selbst; der Schlüssel schützt dort nichts, was der Mandantenstatus nicht schon leistet.

### Option C: Weiterverkauf von Tokens mit integrierter Abrechnung

LeLu schliesst die Anbieterverträge (ADR-004 Option 2) und verrechnet Tokens weiter. Das Gateway führt Preise je Route, erstellt Rechnungen und wickelt Zahlungen über einen Zahlungsdienstleister ab.

### Option D: Abrechnung je Person

Der Preis richtet sich nach der Zahl der Nutzerinnen und Nutzer. Das Gateway zählt aktive Personen je Mandant und Periode.

## Trade-offs

| Kriterium | A: Vertrag, Pauschale, BYOK | B: Lizenzschlüssel | C: Weiterverkauf | D: je Person |
|---|---|---|---|---|
| Sicherheit und Invarianten | keine neue Komponente im Anfragepfad | Prüfung beim Start oder je Anfrage; neuer Signaturschlüssel | neue Datenklasse Zahlungsdaten; neuer Dienst mit Egress | Zählung braucht Personenbezug je Anfrage |
| Datenschutz | nur Aggregate je Mandant (DI-54) | neutral | Rechnungs- und Zahlungsdaten im System; Zahlungsdienstleister als weiterer Empfänger | widerspricht der Aggregation ohne Akteur (DI-54) und CON-028 |
| Aufwand und Komplexität | klein: Bericht aus `usage_daily`, Statuswechsel des Mandanten | mittel: Format, Signatur, Verlängerung, Fehlerpfade | hoch: Preislogik, Rechnung, Zahlung, Mahnung | mittel; vor R2 ohne OIDC nicht zählbar |
| Betrieb (SaaS und On-Prem) | SaaS: Statuswechsel durch den Betreiber; On-Prem unverändert nach ADR-008 OP 3 | eine abgelaufene oder beschädigte Lizenz sperrt den Betrieb (ADR-008 OP 3) | Weitergabe von Unterauftragsänderungen der Anbieter (ADR-004 Teil 2) | Zählung muss in allen Varianten gleich laufen |
| Umkehrbarkeit | hoch: B, C oder D später ergänzbar | mittel | gering: Verträge und Haftung binden | mittel |
| Vertrag und rechtliche Prüfung | Vertrag mit dem Kunden; Anbieterverträge beim Kunden | wie A, dazu Regeln für Sperren bei Fehlern | LeLu trägt das Vertragsrisiko gegenüber dem Anbieter; LEG-01 vor jedem Einsatz | wie A, dazu Datenschutzprüfung |

Kernaussage: A deckt den ersten Pilot mit dem, was R1 und R2 ohnehin bauen. B bringt in Variante A keinen zusätzlichen Schutz, aber einen neuen Ausfallgrund. C ist erst nach LEG-01 und mit einem neuen ADR zu ADR-004 Teil 2 zulässig. D braucht eine Zählung je Person, die das Datenmodell bewusst vermeidet.

## Entscheid

### Empfehlung (Entscheid des Inhabers ausstehend)

**E1 Lizenz in Variante A.** Optionen: (a) Lizenz nur im Vertrag, je Kunde ein Mandant, keine Lizenzschlüssel und keine Aktivierung in der Software; (b) Lizenzschlüssel nach Option B. Empfehlung: (a). Den Zugang steuert der Betreiber über den Status des Mandanten. Bei Vertragsende setzt er `suspended`; der Schlüssel-Lookup liefert dann `usable = false` (Datenmodell 7). Für Variante B gilt ADR-008 OP 3: im MVP rein vertraglich, eine offline signierte Lizenzdatei später prüfen. Dieser ADR entscheidet OP 3 nicht ein zweites Mal. Die Lizenzdatei wird erst geprüft, wenn Variante B angeboten wird.

**E2 Anbieterkosten.** Optionen: (a) BYOK nach ADR-004, Empfehlung Provider-Verträge Nr. 1; (b) Weiterverkauf durch LeLu nach Option C. Empfehlung: (a). LeLu verkauft im Pilot keine Tokens weiter. Folgen: Im Pilot gibt es nur Kundenschlüssel. Sie liegen im Secret Store aus ROUTE-01, verschlüsselt nach ADR-007 E4, nie im Klartext in Datenbank, Log oder Antwort. Rotation und Widerruf beim Anbieter macht der Kunde. Die Quoten aus COST-01 und COST-02 schützen das Budget des Kunden. Für die Abrechnung braucht das Gateway keine Preise; die Kostenschätzung (`estimated_cost_minor`) bleibt im Pilot leer. Wird eine Antwort nach dem Versand gesperrt, sind die Anbieterkosten trotzdem angefallen ([inhaber-zusammenfassung-infrastruktur.md](../konzeption/inhaber-zusammenfassung-infrastruktur.md) Abschnitt 6, Nr. 8).

**E3 Abrechnungsgrundlage.** Optionen: (a) feste Gebühr je Periode nach Vertrag, Rechnung von Hand ausserhalb des Gateways; (b) nutzungsabhängige Rechnung ab Pilotstart; (c) Rechnung aus dem Gateway. Empfehlung: (a). Beträge stehen nur in den privaten kaufmännischen Unterlagen, nie im Repository (CON-035). Nutzungsabhängige Anteile erst nach Messdaten aus dem Pilot. Das Gateway liefert je Mandant und Periode einen Nutzungsbericht aus `usage_daily`: Anfragen, blockierte Anfragen sowie Tokens ein und aus je Route. Der Bericht enthält keinen Text, keine Prompt-Inhalte, keine Treffer je Kategorie und keine Zahlen je Person, Team oder Schlüssel. Zahlen je Person gibt es nur, wenn der Owner das nach einer Datenschutzprüfung entscheidet. Den Bericht erzeugt der Tenant owner oder Auditor des Kunden über die Control Plane; LeLu erhält ihn nach Vertrag. Die Rolle `gw_provisioner` hat kein Recht auf `usage_daily` (Datenmodell 6.4), und vor PILOT gibt es keinen Supportzugriff auf Mandantendaten (Release-Plan OP-07).

**E4 Zahlungsabwicklung.** Optionen: (a) keine Zahlungsabwicklung im Gateway; (b) Zahlungsdienstleister im Gateway. Empfehlung: (a). Keine Kartendaten, kein Zahlungsdienstleister, keine Rechnungsadressen im System. Zahlungsdaten wären eine neue Datenklasse mit neuem Empfänger und neuem Egress, ohne Nutzen für eine Pauschale.

**E5 Quoten als vertraglicher Schutz.** Optionen: (a) Quoten je Mandant aus COST-01 und COST-02, Werte im Vertrag, gesetzt vom Betreiber, dazu ein Ausgabenlimit im Konto des Kunden beim Anbieter (Threat Model 14.2, G-10); (b) nur das Ausgabenlimit beim Anbieter. Empfehlung: (a). Vorschlag für COST-02 (ADR-011 OP 2): Das Budget zählt im Pilot Tokens und Anfragen, keine Geldbeträge. Eine Ablehnung wegen Quote erzeugt keinen Provideraufruf (ADR-011 Z-01).

Abgelehnt oder zurückgestellt:

- Integrierte Abrechnung mit Zahlungsdienstleister: zurückgestellt; neue Datenklasse und neuer Empfänger, ohne Nutzen für eine Pauschale.
- Lizenzschlüssel in Variante A: abgelehnt; neuer Ausfallgrund ohne Schutzgewinn. Eine Prüfung über einen Lizenzendpunkt schliesst `START_TELEMETRY_OFF` ohnehin aus.
- LeLu als Vertragspartei der Anbieter mit Weiterverkauf von Tokens: zurückgestellt bis nach LEG-01 und einem neuen ADR, der ADR-004 Teil 2 ersetzt.
- Abrechnung je Person: abgelehnt für den Pilot; widerspricht DI-54 und CON-028, und vor R2 gibt es keine Anmeldung über OIDC.

### Umsetzung entlang des Release-Plans

| Stufe | Beitrag | Tickets | Gate |
|---|---|---|---|
| R1 | Rate- und Budgetlimits für einen Mandanten, 429 mit `Retry-After`, Nutzungsübersicht nur aggregiert; Kundenschlüssel im Secret Store | COST-01, ST-API-14, ROUTE-01 | G-R1 |
| R2 | Quoten je Mandant; Mandanten mit RLS und OIDC; Löschauftrag für das Offboarding; CSV-Export in der Verwaltung; neu: Bericht je Periode und Sperre bei Vertragsende | COST-02, DB-01, IAM-01, DB-03, UI-01 | G-R2 |
| PILOT Teil A | Runbook «Tenant sperren» auf Staging; Alarm bei ungewöhnlichen Kosten, gemessen an Tokens | OPS-01, OPS-03 | G-RC |
| PILOT Teil B | Pilotvertrag mit Pauschale, Quoten, Pflichten bei BYOK und Bestätigung nach K-11; rechtliche Prüfung; Bericht am Ende jeder Periode | LEG-01, PILOT-01 | G-PILOT mit Freigabe durch den Owner |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Quoten je Mandant | T11 grün: Budget atomar je Mandant, 429 mit `Retry-After`, kein Provideraufruf nach Ablehnung | QA/Test Engineer | COST-01, COST-02 | offen |
| Nutzungsbericht | Summen je Periode stimmen mit `usage_daily` überein; Canary-Suche im Bericht ohne Treffer (T08); kein Feld zu Person, Team oder Schlüssel; kein Zugriff auf Zahlen anderer Mandanten (T05) | Datenbank-Architekt, Privacy Engineer | neu (Epic COST) | offen |
| Sperre bei Vertragsende | Status `suspended`: API-Schlüssel ergeben 401, Sitzungen enden, Daten bleiben bis zum Löschauftrag; Wiederfreigabe ohne Datenverlust; Eintrag in `platform_events` | Security Engineer | neu (Epic DB), OPS-01 | offen |
| Kein Lizenz- und Zahlungspfad | `START_TELEMETRY_OFF` grün; Egress-Allowlist ohne Lizenz- oder Zahlungsdienst | Security Engineer | OPS-01 | offen |
| Vertrag und Aufbewahrung | Pilotvertrag und Frist für abrechnungsrelevante Daten von einer Rechtsperson geprüft | Privacy Engineer | LEG-01 | offen |

Neubeurteilung, wenn: Messdaten aus dem Pilot einen nutzungsabhängigen Anteil nahelegen; LEG-01 LeLu als Vertragspartei freigibt; Variante B angeboten wird (ADR-008 OP 3); ein Kunde eine Abrechnung je Person verlangt.

## Konsequenzen

**Positiv:** Keine neue Komponente im Anfragepfad, kein neuer Egress, keine neue Datenklasse. Der Pilot braucht wenig Arbeit über die geplanten Tickets hinaus. Kunde und LeLu sehen dieselben Zahlen. Beträge bleiben ausserhalb von Repository und Software.

**Negativ und Restrisiken:**

- Die Rechnung von Hand ist fehleranfällig; sie ist mit dem Bericht abzugleichen.
- Eine Pauschale bildet hohe Nutzung nicht ab; Schutz bieten nur die Quoten (E5).
- Bei BYOK sieht LeLu die Kosten beim Anbieter nicht. Tokens stammen aus den Angaben des Anbieters; fehlt `usage`, gilt die Reservation als Verbrauch (ADR-011 Z-04).
- Wiederholungen durch den Client können doppelte Anbieterkosten auslösen (ST-API-15); bei BYOK trägt sie der Kunde.
- Bei sehr kleinen Mandanten sind Aggregate personenbeziehbar (DI-54).
- Die Lizenz ist technisch nicht durchgesetzt; Durchsetzung bleibt Sache von Vertrag und Mandantenstatus.

**Folgearbeiten:** Bericht je Mandant und Periode; Wechsel `active` und `suspended` über einen Plattformweg; Übergabe abrechnungsrelevanter Aggregate vor dem Löschen (Datenmodell 11, Schritt 2); Vertragsbausteine im privaten Bereich; Hinweise zu Quoten und Wiederholungen in der Entwicklerdokumentation.

**Auswirkungen auf Sicherheit und Datenschutz:** Keine neuen Datenflüsse nach aussen. Neu ist ein Export aggregierter Zahlen je Mandant; er folgt DI-56 (kein Zwischenspeicher, `admin_event` je Export, ohne `actor_ref`). Die Sperre nutzt den vorhandenen Lookup mit `usable = false`. Zahlungsdaten kommen nicht ins System.

## Quellen

Interne Grundlagen auf `main` am 16.12.2026; dieser ADR stützt sich auf keine externe Quelle.

1. `docs/backlog/release-plan.md` Abschnitte 2, 5.2 bis 5.5 und 6, OP-05, OP-07.
2. `docs/backlog/backlog.json`: COST-01, COST-02, ROUTE-01, IAM-01, DB-01, DB-03, UI-01, OPS-01, OPS-03, LEG-01, PILOT-01, ST-API-14, ST-API-15.
3. `docs/adr/ADR-004-hosting-provider-vertraege.md` (Teil 2, Empfehlungen, OP 4), `docs/adr/ADR-007-schluesselmanagement.md`, `docs/adr/ADR-008-offline-deployment.md` (OP 1, OP 3), `docs/adr/ADR-011-zaehler-und-limits.md` (Z-01, Z-04, ZD-02, OP 2), `docs/adr/ADR-023-abweichungen-demo-d1.md` (AB-6).
4. `docs/design/platform/ops/bereitstellungsvarianten.md` Abschnitte 2, 6 (K-11, X-05) und 7.1.
5. `docs/design/providers/anbieter-schluesselverwaltung.md` Abschnitt 2.
6. `docs/architecture/datenmodell-und-mandantentrennung.md` Abschnitte 5.3, 6.4, 7, 10.3 und 11; `docs/architecture/tech-stack-und-lizenzen.md` (D-STK-14).
7. `docs/security/dateninventar.md` (DI-54, DI-56, DI-103); `docs/security/threat-model.md` 14.2 (G-10).
8. `docs/requirements/anforderungskatalog-teil-a.md` (CON-010, CON-028, CON-035, DAT-041, DAT-042, A-06, D-01, E-12, GAP-RA-13); `docs/requirements/gap-analyse.md` (GAP-069); `docs/konzeption/inhaber-zusammenfassung-infrastruktur.md` Abschnitt 6.
9. Code D1: `apps/gateway/src/gateway/adapters/persistence/sqlite/_schema.py` (`usage_daily`), `apps/gateway/src/gateway/application/data/chat.py` (Zählung auch bei Block und Fehler), `packages/contracts/openapi/gateway-d1.yaml` (`GET /api/v1/usage`).

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | E1 Lizenz in Variante A | (a) nur Vertrag, Zugang über den Mandantenstatus; (b) Lizenzschlüssel | (a); Variante B nach ADR-008 OP 3 |
| 2 | E2 Anbieterkosten | (a) BYOK; (b) Weiterverkauf durch LeLu | (a), wie ADR-004 OP 4 |
| 3 | E3 Abrechnungsgrundlage | (a) Pauschale je Periode, Rechnung von Hand; (b) nutzungsabhängig ab Start; (c) Rechnung aus dem Gateway | (a), mit Nutzungsbericht aus dem Gateway |
| 4 | E4 Zahlungsabwicklung | (a) keine im Gateway; (b) Zahlungsdienstleister | (a) |
| 5 | E5 Quoten | (a) Quoten je Mandant nach Vertrag und Ausgabenlimit beim Anbieter; (b) nur Ausgabenlimit beim Anbieter | (a); Budget in Tokens und Anfragen |
| 6 | Preismodell und Höhe der Pauschale | im privaten kaufmännischen Dokument | Entscheid des Owners, nicht im Repository |
| 7 | Vertragsvorlagen (Pilotvertrag, Nutzungsbedingungen, Auftragsbearbeitung) | eigene Vorlagen mit externer Prüfung | Prüfung durch eine Rechtsperson in LEG-01 vor G-PILOT |
| 8 | Rechnungsrhythmus | (a) einmal je Pilotphase; (b) monatlich | (a) für den ersten Pilot; (b) bei Verlängerung |
| 9 | Nutzungsabhängiger Anteil | (a) nie; (b) nach dem Pilot mit Messdaten prüfen | (b), als neuer ADR, der E3 ersetzt (README Regel 4) |
| 10 | Aufbewahrung abrechnungsrelevanter Daten | (a) Rechnungsdaten nur in der Buchhaltung ausserhalb des Gateways; (b) im Gateway | (a); Frist nach gesetzlichen Pflichten, von einer Rechtsperson zu prüfen (DAT-042, DI-103) |
| 11 | Wer erzeugt den Nutzungsbericht | (a) Tenant owner oder Auditor des Kunden; (b) Plattformjob mit eigener Rolle | (a) im Pilot; (b) nur mit eigenem Entscheid und Datenschutzprüfung |
| 12 | Bezug zu ADR-004 und ADR-008 | gemeinsam oder getrennt entscheiden | gemeinsam mit ADR-004 OP 4 und ADR-008 OP 1 und OP 3; dieser ADR spätestens bis G-R1, damit R2 Bericht und Sperre einplanen kann |

## Auswirkungen auf das Backlog

Tickets mit «neu» stehen nicht in `backlog.json`; sie sind Vorschläge, die Nummer vergibt der Integrator.

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ARCH-01 | Entscheid des Owners zu den offenen Punkten eintragen, Index nachführen | dieser ADR | Status «Angenommen» mit Datum |
| COST-02 | Budget in Tokens und Anfragen je Mandant (ADR-011 OP 2); Werte je Mandant durch den Betreiber setzbar | E5 | T11 grün |
| neu, Epic COST (R2) | Nutzungsbericht je Mandant und Periode als CSV oder JSON aus `usage_daily` (DI-56): Anfragen, blockierte Anfragen, Tokens je Route; ohne Kategorien, Personen, Teams und Schlüssel | COST-02, DB-01, UI-01 | Validierung «Nutzungsbericht» erfüllt |
| neu, Epic DB (R2) | Mandant sperren und wieder freigeben (`active` und `suspended`) über einen Plattformweg mit `gw_provisioner`; Eintrag in `platform_events` | DB-01, IAM-01 | Validierung «Sperre bei Vertragsende» erfüllt |
| DB-03 | Vor dem Löschen abrechnungsrelevante Aggregate an die Buchhaltung übergeben (Datenmodell 11, Schritt 2) | Bericht (neu, COST) | Übergabe im Löschnachweis vermerkt |
| OPS-01 | Runbook «Tenant sperren» mit Vertragsende als Auslöser auf Staging durchspielen | Sperre (neu, DB) | Runbook geprüft |
| LEG-01 | Pilotvertrag, Nutzungsbedingungen und Aufbewahrung von Rechnungsdaten prüfen (Inhalte nur im internen Bereich) | E1 bis E5 | externe Prüfung abgeschlossen |
