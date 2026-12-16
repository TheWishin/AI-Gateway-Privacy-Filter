# ADR-011: Zähler und Limits: Valkey oder Redis gegenüber Datenbank hinter `CounterPort`, On-Premises-Variante

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P08, P09; §02 Stack-Vorschlag und Request Lifecycle; §03 Fail closed; §04 DoS/Kosten, Audit und Fehler; §06 Fehlervertrag; §08 Varianten A und B, Baseline, Initiale technische Ziele; §10 T08, T11, T14, T15; Charter H6, §13 (Demo D1); GAP-ARCH-09; INV-02, INV-13, INV-21, INV-36; DAT-049, OPS-059; `architekturvalidierung.md` 7.6, 7.7, 8 (H6), 11 (dort ADR-012); `skalierbarkeit-und-kapazitaet.md` 4.4, 11; `t11-last-quoten-limits.md`

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | 15.12.2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ARCH-01 (Master v0.2 §11); Umsetzung ARCH-10, COST-01, DEMO-CNT-01 (Vorschlag) |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Monolith), ADR-004 (Hosting, Inhaberentscheid), ADR-005 (RLS, DB-Rollen), ADR-006 (Auditintegrität), ADR-008 (Offline-Deployment), ADR-012 (Anbieter-Adapter), ADR-014 (Toolchain, Ports) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt (Rolle Software-Architekt) |
| Beteiligte Fachrollen | Performance/Capacity Engineer, Datenbank-Architekt, DevOps/Platform Engineer, Security Engineer, QA/Test Engineer, Supply-Chain/Lizenz-Analyst |
| Annahme durch | Chefarchitekt/PO. Hosting-abhängige Teile (betriebener oder verwalteter Datenbankdienst, Verfügbarkeit des Zählerspeichers in der gewählten Region) folgen ADR-004 und damit dem Entscheid des Owners LeLu KLG |

## Kontext

Master v0.2 §01 P08 verlangt Rate- und Budgetlimits, §04 «tenantbezogene Quoten» und Concurrencylimits, T11 «Limits atomar, kontrollierte Degradation». §02 schlägt dafür einen «Redis-kompatiblen Dienst nur für Zähler/Rate limits, keine Promptdaten» vor; Charter H6 verlangt zusätzlich eine Variante ohne Zusatzdienst für Single-Tenant und On-Prem (§08 Variante B, offline).

Zu entscheiden sind vier Fragen:

1. In welchem Speicher werden Rate-Fenster, Concurrency-Leases und Budgetreservationen geführt?
2. Wie verhält sich das Gateway, wenn dieser Speicher ausfällt (GAP-ARCH-09, in der Spezifikation nicht definiert)?
3. Was darf im Zählerspeicher stehen (T08, DAT-049)?
4. Wie unterscheiden sich Demo D1, MVP SaaS und On-Prem/offline, und wann wird gewechselt?

Randbedingungen:

- Der Zähler ist kein Kapazitätsengpass: rund 5 Operationen je Anfrage, 10 bis 25 Operationen/s bei 100 Mandanten (`skalierbarkeit-und-kapazitaet.md` 4.4, Werte [A]/[R]). Massgebend sind Atomarität über Prozesse, Ausfallverhalten und Betriebsaufwand.
- PostgreSQL liegt ohnehin im kritischen Pfad: Audit-Start und Egress-Freigabe müssen vor dem Versand geschrieben sein (§04); fällt die Datenbank aus, sperrt das Gateway bereits heute.
- Demo D1 (Charter §13): ein Prozess, SQLite, ein Mandant; laut `release-d1-demo.md` sind Quoten und Budgets erst in R1 (COST-01), im Demo nur ein prozesslokales Limit für die Vorschau (dort als Annahme). T11 Annahme A-T11-07 deckt sich damit.
- `CounterPort` ist in ADR-014 als ausgehender Port in `gateway.domain` festgelegt (`admit`, `settle`); der Datenschutz-Kern kennt keine Zähler (IR-01 verbietet `redis` und `valkey` im Kern).
- ANNAHME: Das Gateway läuft ab dem Pilot mit mehr als einem Prozess (Profil `split` oder zweiter Worker für Verfügbarkeit, ADR-001).

## Entscheidungstreiber

1. Fail closed und keine Fail-open-Option (INV-02, OPS-059, T11 N-02).
2. Atomarität über alle Gateway-Prozesse, Limits vor teurer Arbeit (INV-36, T11 Gruppe A).
3. Keine Promptdaten, Treffertexte oder Hashes im Zählerspeicher (§04, T08, DAT-049).
4. On-Prem und offline ohne Zusatzdienst (H6, §08 Variante B, ADR-008).
5. Verfügbarkeit: keine zusätzliche Abhängigkeit im Anfragepfad ohne gemessenen Nutzen (§08: 99.5 %).
6. Lizenzlage für Auslieferung und Betrieb als Dienst (Lizenzklasse A gemäss `tech-stack-und-lizenzen.md` 6).
7. Tragfähigkeit für D1 bis zum 15.12.2026 abends ohne Umbau für den MVP.

## Optionen

### Option A: Valkey (Redis-kompatibel) als eigener Zählerdienst

Eigener Container im internen Netz (Zone Z5 in `infrastrukturplanung.md`), ohne Persistenz, Zugriff per ACL. Rate-Fenster als Schlüssel mit Ablaufzeit, Concurrency als Leases mit Ablaufzeit, Budget als Zähler. Atomarität über Einzelbefehle oder serverseitige Skripte (Befehlssemantik UNVERIFIZIERT (Modellwissen)). Redis selbst ist ab Version 8 durch die Lizenz ausgeschlossen (siehe Trade-offs); «Redis-kompatibel» heisst hier Valkey.

### Option B: Datenbank hinter `CounterPort` (PostgreSQL im MVP, SQLite im Demo)

Zählertabellen in der bestehenden Datenbank. Eine Reservation ist ein einzelnes bedingtes Upsert, das nur bei eingehaltenem Limit eine Zeile zurückgibt; Concurrency über Lease-Zeilen mit Ablaufzeit; Abrechnung in derselben Transaktion wie das Audit-Ereignis `request.completed`. Kein weiterer Dienst, ein Backup, eine Betriebsdisziplin.

### Option C: In-Memory im Gateway-Prozess

Zähler in einer Datenstruktur des Prozesses, Prüfen und Erhöhen ohne `await` dazwischen. Korrekt nur bei genau einem Prozess; Neustart leert alle Zähler.

### Option D: Hybrid, Valkey für kurzlebige Zähler, Datenbank für Budgets

Rate-Fenster und Concurrency-Leases in Valkey, Tagesbudgets in PostgreSQL. Vermeidet den Budgetverlust bei Neustart eines Valkey ohne Persistenz, hat aber beide Abhängigkeiten im Anfragepfad.

## Trade-offs

| Kriterium | A Valkey | B Datenbank hinter `CounterPort` | C In-Memory | D Hybrid |
|---|---|---|---|---|
| Atomarität | atomar je Befehl/Skript (UNVERIFIZIERT (Modellwissen)) | bedingtes Upsert; PostgreSQL: 2000 parallele Upserts aus 8 Verbindungen exakt gezählt (Spike in `datenmodell-und-mandantentrennung.md` 10); SQLite: eigene Prüfung unten, exakt | atomar innerhalb einer Ereignisschleife, nicht über Threads ohne Sperre | je Teil wie A bzw. B |
| Mehrinstanzfähigkeit | ja | ja (PostgreSQL); SQLite nur auf einem Host | nein | ja |
| Neue Ausfallart im Anfragepfad | ja, zusätzlich zur Datenbank | nein, Datenbank ist ohnehin Pflicht (§04 Audit) | nein | ja |
| Neustart des Speichers | ohne Persistenz alle Zähler weg; Budgets wären überziehbar (Kostenrisiko) | Zähler bleiben erhalten | Prozessneustart leert alles | Budgets bleiben, Fenster weg (unkritisch) |
| Datenschutz | weiterer Speicher im Canary-Scan, weitere Vertrauensgrenze | Zählertabellen unter RLS wie übrige Tabellen (ADR-005) | kein Speicher ausserhalb des Prozesses | wie A |
| Betriebsaufwand | eigener Dienst: Härtung, ACL-Secret, Überwachung, Patches, Hochverfügbarkeit | Zählertabellen, Aufräumjob für alte Fenster und abgelaufene Leases, Beobachtung von Sperrwartezeiten | keiner | Summe aus A und B |
| On-Prem/offline | Zusatzdienst, widerspricht H6 für kleine Installationen | ohne Zusatzdienst | nur Einzelprozess | Zusatzdienst |
| Lizenzlage | Valkey BSD-3-Clause (Quelle 1); Redis ab 8.0 RSALv2/SSPLv1/AGPLv3, bis 7.2 BSD-3-Clause (Quelle 2), Klasse X ab 8.0; Clients valkey-py und redis-py MIT (Quelle 3) | PostgreSQL-Lizenz, SQLite Public Domain (`tech-stack-und-lizenzen.md` 3.1, 6) | keine | wie A und B |
| Leistung | höchste, bei dieser Last ohne Nutzen (4.4) | ausreichend [A]; Risiko Sperrkonkurrenz auf der Zeile eines Mandanten | höchste | wie A |
| Demo D1 | nicht im Rahmen (ein Prozess, kein Zusatzdienst) | SQLite möglich | sofort | nicht im Rahmen |
| Umkehrbarkeit | Adapterwechsel, Budgets müssten neu aufgesetzt werden | Adapterwechsel per Konfiguration | Adapterwechsel per Konfiguration | – |

Bewertung in Worten:

- **A** ist technisch passend, bringt aber bei der gemessenen Last keinen Gewinn und eine zweite Fail-closed-Abhängigkeit. Ohne Persistenz (so geplant in `infrastrukturplanung.md`, `compose-aufbau.md`) gehen Budgets bei jedem Neustart verloren; das widerspricht dem Zweck eines Kostenlimits.
- **B** fügt keine neue Ausfallart hinzu und erlaubt, Abrechnung, `usage_daily` und Audit-Abschluss in einem Commit zu halten. Nachteil: Schreiblast und mögliche Sperrkonkurrenz bei hoher Parallelität eines einzelnen Mandanten; dafür gibt es messbare Umstiegsschwellen.
- **C** ist nur bei genau einem Prozess korrekt. Für D1 und als Test-Double der Vertragssuite (QA-108) geeignet, nie für Budgets, die einen Neustart überdauern müssen.
- **D** ist der richtige Ausbaupfad, falls B die Schwellen reisst, weil Budgets dann nicht von einem flüchtigen Speicher abhängen.

## Entscheid

**Option B als Standard für MVP SaaS und On-Prem, Option C nur im Demo D1 und in Tests, Option D als messbasierter Ausbaupfad. Option A in Reinform wird verworfen; Redis ab Version 8 ist ausgeschlossen.** Begründung: B ist die einzige Option, die Atomarität über Prozesse, On-Prem ohne Zusatzdienst und fail closed ohne neue Ausfallart vereint. Charter H6 wird damit geändert zu «`CounterPort`, Datenbank zuerst, Valkey nur bei gemessenem Bedarf und nur für kurzlebige Zähler».

### Was der `CounterPort` zählt

| Zählerart | Bezugsgrösse | Mechanismus | Ablehnung |
|---|---|---|---|
| Rate | Tenant; Vorschau-Endpunkt mit eigenem Zähler (§06) | Zähler je festem Fenster | 429 `RATE_LIMITED` mit `Retry-After` |
| Concurrency | Tenant | Lease mit Ablaufzeit (`architekturvalidierung.md` 7.7) | 429 mit `Retry-After`, sofort, ohne Warten (A-T11-04) |
| Tagesbudget | Tenant | Reservation vor dem Versand, Abrechnung danach (INV-36) | 429 mit `Retry-After` |
| Arbeitseinheiten | Tenant | wie Budget, nach SCL-06 | 429 |

Nicht im `CounterPort`: Ratenlimit vor der Authentisierung (Ingress), Circuit Breaker je Prozess (ADR-012) und Klassifizierer-Warteschlange (prozesslokal, Option WS-1 in `skalierbarkeit-und-kapazitaet.md` 6.4). Bezugsgrösse und Einheiten sind offen (A-T11-01, A-T11-02, OP-T11-02).

### Regeln

1. **Z-01 Reihenfolge:** `admit` läuft nach Authentisierung, Grössen- und Schemaprüfung und vor Policy-Snapshot, Klassifizierer und Provider (INV-36, T11 P4). Abgelehnte Anfragen erzeugen keinen Klassifizierer- und keinen Provideraufruf.
2. **Z-02 Ein Schritt je Reservation:** Prüfen und Erhöhen sind eine atomare Operation (bedingtes Upsert). Kein Lesen und späteres Schreiben.
3. **Z-03 Leases mit Ablaufzeit:** Concurrency und Budgetreservationen sind Leases. Ein abgestürzter Prozess blockiert nichts dauerhaft; ein Aufräumjob gibt abgelaufene Leases frei.
4. **Z-04 Abrechnung idempotent:** `settle` ist über die `request_id` idempotent. Im Datenbank-Adapter steht `settle` in der Transaktion von `request.completed` und dem `usage_daily`-Upsert (ADR-006). Ohne `usage` des Providers gilt die Reservation als Verbrauch (OP-CAN-07 (a)).
5. **Z-05 Abbruch vor Versand:** Ergänzend zu ADR-014 gibt `release(lease)` Concurrency frei und bucht die Reservation zurück, wenn vor Sendebeginn abgebrochen wurde. Nach Sendebeginn nie (§06: keine Wiederholung nach unklarem Providerzustand).
6. **Z-06 Keine Transaktion über Aufrufe:** `admit` und `settle` sind getrennte, kurze Transaktionen; keine Datenbanktransaktion über Inferenz oder Provider (`architekturvalidierung.md` 7.6).
7. **Z-07 Limits sind Pflichtkonfiguration:** Fehlender, null- oder negativer Wert verweigert den Start; «unbegrenzt» ist kein Default (T11 N-03).
8. **Z-08 Zeitquelle:** Fenster und Tageswechsel über die injizierte Uhr des Gateways (T11 V5). Bei mehreren Instanzen ist Zeitsynchronisation vorausgesetzt (Annahme). Tagesgrenze UTC bis zum Entscheid OP-T11-03.
9. **Z-09 Nie vom Lesereplikat:** Zähler werden nur auf dem Primärsystem gelesen und geschrieben.
10. **Z-10 Adapterwahl prüft die Topologie:** Der Adapter `memory` startet nur im Profil `all-in-one` mit genau einem Worker; jede andere Konfiguration verweigert den Start.

### Ausfallverhalten: fail closed

| Nr. | Situation | Verhalten | Begründung |
|---|---|---|---|
| F-1 | `admit` scheitert oder überschreitet die Frist (Startwert 200 ms, Annahme aus T11 G-02) | 503 mit `Retry-After` (Startwert 1 bis 5 s mit Zufallsanteil, Annahme gegen Retry-Stürme RISK-SCL-07); kein Klassifizierer-, kein Provideraufruf; Alarm | INV-02, §03 Fail closed: ohne gesicherte Limitprüfung keine teure oder kostenwirksame Arbeit |
| F-2 | Fehlercode zu F-1 | `SERVICE_UNAVAILABLE` (API-ABW-01) nach Entscheid; bis dahin prüft T11 nur Status 503 | `PRIVACY_UNAVAILABLE` beschreibt einen Zählerausfall falsch (OP-T11-01) |
| F-3 | Zählerspeicher fällt zwischen `admit` und `settle` aus, Datenbank-Adapter | identisch mit Audit-Abschlussfehler: Antwort nicht freigeben, Alarm, Start-Ereignis bleibt (§04, T14) | `settle` und `request.completed` teilen den Commit (Z-04) |
| F-4 | wie F-3, Valkey-Teil im Hybrid (Option D) | Antwort ausliefern, sofern der Audit-Abschluss gelang; Reservation bleibt als Verbrauch, Lease läuft ab; Alarm | Versand ist nicht rückgängig zu machen (§03, letzter Satz); Budget kann nicht überzogen werden, weil die Reservation die obere Schätzung trägt (OP-T11-05 (a)) |
| F-5 | Speicher wieder erreichbar | Annahme ohne Neustart des Gateways (T11 G-04) | – |
| F-6 | Konfiguration «bei Zählerausfall durchlassen» | unbekannter Schlüssel, Start verweigert (T11 N-02, OPS-059) | keine Fail-open-Option |
| F-7 | Readiness | `/health/ready` negativ, solange der Zählerspeicher nicht erreichbar ist | Lastverteiler schickt keine Anfragen an eine Instanz, die nur 503 liefern kann |

```mermaid
flowchart LR
  A["Auth, Grösse, Schema"] --> ADM{"CounterPort.admit"}
  ADM -->|"über Limit"| R429["429 mit Retry-After"]
  ADM -->|"Fehler oder Frist"| R503["503 mit Retry-After, Alarm"]
  ADM -->|"Lease"| P["Policy, Klassifizierer, Egress, Provider"]
  P --> S["settle im Commit von request.completed"]
  S -->|"Commit scheitert"| B["Antwort gesperrt (T14)"]
  S --> OK["gefilterte Antwort"]
```

### Datenregeln für den Zählerspeicher

1. **ZD-01** Schlüssel bestehen nur aus `tenant_id` (UUID), Zählerart als Aufzählungswert, interner Kennung des Bezugsobjekts (UUID von Servicekonto oder Route) und Fensterbeginn als Ganzzahl. Werte sind Ganzzahlen und Ablaufzeiten.
2. **ZD-02** Verboten sind Prompt- und Antworttexte, Treffertexte, Kategorienamen mit Inhaltsbezug, Hashes von Inhalten, API-Key-Präfixe und -Digests, IP-Adressen, Namen und E-Mail-Adressen (§04 Audit und Fehler, T08, DAT-049).
3. **ZD-03** Fehlermeldungen und Logs des Adapters enthalten keine SQL- oder Befehlsparameter (`hide_parameters`, ADR-014 R-05 sinngemäss).
4. **ZD-04** Datenbank-Adapter: Zählertabellen mit `tenant_id` im Schlüssel, RLS `ENABLE`/`FORCE`, gleiche Regeln wie `usage_daily` (ADR-005, `datenmodell-und-mandantentrennung.md` 10). Tenant nur aus verifizierter Identität (INV-21, T11 I-03).
5. **ZD-05** Nachweis über den Canary-Scan des Zählerspeichers mit Kontrollprobe (T11 I-04, B-08; T08).

### Varianten

| Aspekt | Demo D1 (Charter §13) | MVP SaaS (§08 Variante A) | On-Prem/offline (§08 Variante B, ADR-008) |
|---|---|---|---|
| Prozesse | genau einer (`all-in-one`, ein Worker) | mehrere (Profil `split`, ADR-001) | einer oder mehrere je Hardwareklasse S/M/L |
| Adapter | `memory` für Rate (Vorschau, optional Data Plane je Tenant) und Concurrency; Tagesbudget, falls im Demo gezeigt, nur im Adapter `sqlite` | `postgres` für alle Zählerarten | `postgres` für alle Zählerarten |
| Zusatzdienst | keiner | keiner; Valkey nur nach Umstiegsschwelle (Option D) | keiner, auch in Klasse L (Zähler auf dem Primärsystem, Z-09) |
| Neustart | Fenster und Leases leer (gleichwertig zum Fensterablauf); SQLite-Budget bleibt | Zähler bleiben | Zähler bleiben |
| Ausfall | Prozess weg = Demo weg; SQLite-Fehler → F-1 | F-1 bis F-7 | F-1 bis F-7; kein Netzverkehr (T15) |
| Pflicht-Tests | T11 B, M, K, N-04 (Tag `d1`); A-01 mit SQLite nur bei gezeigtem Budget; Startprüfung Z-10 | T11 vollständig | T11 vollständig, zusätzlich T15 |
| Hosting | lokal | betriebene oder verwaltete PostgreSQL gemäss ADR-004 (Inhaberentscheid) | kundeneigen |

### Umstiegskriterien

| Übergang | Kriterium | Schwelle | Status |
|---|---|---|---|
| `memory` → Datenbank | mehr als ein Prozess, mehr als ein Mandant oder ein Limit, das einen Neustart überdauern muss | binär, durch Z-10 erzwungen | Regel |
| `sqlite` → `postgres` | Pilot oder MVP (RLS, Rollen nach ADR-005) | binär, Phasentor MVP | Regel |
| `postgres` → Option D | Zählertransaktionen über 30 % der DB-Transaktionszeit oder Sperrwartezeit auf Zählerzeilen p95 über 10 ms, je in der Spitzenstunde an mindestens fünf Arbeitstagen | aus `skalierbarkeit-und-kapazitaet.md` 11 | Annahme |
| `postgres` → Option D | `admit` p95 über 20 ms an mindestens fünf Arbeitstagen | dieses ADR | Annahme |
| Option D → `postgres` | Valkey verursacht mehr 503 als die Datenbank allein, gemessen über einen Monat | dieses ADR | Annahme |

Budgets bleiben auch in Option D in der Datenbank. Ein Valkey-Zählerverlust lässt sich über `usage_daily` tagesgenau neu aufsetzen (`datenmodell-und-mandantentrennung.md` 10).

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Vertragssuite `CounterPort` | dieselbe Suite grün gegen `memory`, `sqlite`, `postgres` (später Valkey) | QA/Test Engineer | QA-108, ARCH-10 | offen |
| Atomarität über Prozesse | T11 A-01, A-02, A-04, A-05, R-05 mit `postgres`; je drei Läufe ohne Wiederholung; `fp_max_inflight` ≥ 2 | QA/Test Engineer | COST-01 | offen |
| Weitere Adapter | T11 A-03 mit `sqlite` (ein Host) und `memory` (ein Prozess) | QA/Test Engineer | COST-01 | offen |
| Fail closed | T11 G-01 bis G-04 mit Fehlerinjektion am Adapter: O1 = 0, O2 = 0, Alarm, Erholung ohne Neustart | Security Engineer | COST-01 | offen |
| Kein Fail-open, Pflichtlimits | T11 N-02, N-03 | Reviewer | API-01 | offen |
| Topologieprüfung | `memory` mit zwei Workern verweigert den Start (neuer Fall, Vorschlag T11-N-05) | QA/Test Engineer | DEMO-CNT-01 | offen |
| Datenregeln | T11 I-04, B-08 und T08: Canary-Scan des Zählerspeichers ohne Fund, Kontrollprobe gefunden | Privacy Engineer | ARCH-04 | offen |
| D1 | T11-Fälle mit Tag `d1` grün mit Demo-Anbieter | QA/Test Engineer | DEMO-CNT-01 | offen |
| Umstiegsschwellen | Messpunkte für Zählertransaktionen, Sperrwartezeit und `admit`-Dauer im DB-Lastprofil LP-8 | Performance/Capacity Engineer | SCL-09, ARCH-10 | offen |
| Grundverhalten SQLite | bedingtes Upsert ist über Verbindungen und Prozesse atomar | Chefarchitekt | – | erfüllt am 15.12.2026 (unten) |

Abnahme-Fixture: `docs/quality/testfaelle/fixtures/t11-last-quoten-limits.jsonl` (58 Fälle). Die Fixture verweist in T11-A-03 auf «Adapterliste nach ADR-012»; gemeint ist dieses ADR (siehe W-3).

Eigene Prüfung (Einmalskript, Python-Standardbibliothek, nicht im Repo, Datei-Datenbank im WAL-Modus, SQLite 3.53.1): Anweisung `INSERT … ON CONFLICT (tenant_id, scope, window_start) DO UPDATE SET used = used + excluded.used WHERE counter_window.used + excluded.used <= ? RETURNING used`, Limit 10, Startstand 3, 50 Versuche mit je 1 Einheit.

```text
python3 -I -   (10 Threads, je eigene Verbindung, Startschranke)
sqlite 3.53.1 | attempts 50 | admitted 7 | final used 10 | errors [] | distinct values True
python3 -I -   (2 Prozesse, je 25 Versuche, Startschranke)
processes 2 | attempts 50 | admitted 7 | final used 10
```

Das entspricht dem Erwartungswert von T11 A-01 (N = 50, k = 7). Geprüft ist nur SQLite auf einem Host, nicht PostgreSQL und nicht das Gateway.

Neubeurteilung, wenn (a) eine Umstiegsschwelle gerissen wird, (b) A-02 mit `postgres` nicht deterministisch grün wird, (c) ADR-004 einen Betrieb ohne eigene Datenbank vorgibt.

## Konsequenzen

**Positiv:** Kein zusätzlicher Dienst in D1, MVP und On-Prem; die Fail-closed-Kette erhält keine neue Abhängigkeit. Budget, `usage_daily` und Audit-Abschluss sind in einem Commit konsistent. On-Prem und offline brauchen keine Sonderlösung. Der Adapterwechsel ist Konfiguration; Kern und Ports bleiben (ADR-014).

**Negativ und Restrisiken:** Zusätzliche Schreiblast und mögliche Sperrkonkurrenz in PostgreSQL bei hoher Parallelität eines Mandanten (RISK-SCL-11 sinngemäss); häufig aktualisierte Zeilen erzeugen in PostgreSQL tote Tupel und brauchen Vacuum (UNVERIFIZIERT (Modellwissen) für das Ausmass). D1 zeigt weder Mehrprozess-Atomarität noch RLS der Zählertabellen. Uhrabweichungen zwischen Instanzen verschieben Fenstergrenzen (Z-08).

**Folgearbeiten:** DDL der Zählertabellen (GAP-DATA-10), Aufräumjob für Fenster und Leases (Rolle `jobs`), Adapter `memory`, `sqlite`, `postgres`, Startprüfung Z-10, Metriken ohne Mandanten-Label (`skalierbarkeit-und-kapazitaet.md` 10.3), Runbook «Zählerspeicher nicht erreichbar».

**Auswirkungen auf Sicherheit und Datenschutz:**

| Folge | Mechanismus | Invariante |
|---|---|---|
| keine ungeprüfte oder kostenwirksame Arbeit ohne Limitprüfung | F-1, F-6, Z-01 | INV-02, INV-36, OPS-059 |
| keine Rohtexte und Hashes im Zählerspeicher | ZD-01 bis ZD-03, Canary I-04 | INV-13, DAT-049, T08 |
| keine tenantübergreifende Beeinflussung | Tenant aus Identität, RLS auf Zählertabellen | INV-21, T11 I-01 bis I-03 |
| keine neue Vertrauensgrenze | kein Zusatzdienst im Standard | §02 Trust Boundaries |

**Betriebs- und Kostenfolgen:** Option B verursacht keine zusätzlichen Infrastruktur- oder Lizenzkosten; Aufwand entsteht für Zählertabellen, Aufräumjob, Beobachtung der Sperrwartezeiten und ein zusätzliches Runbook. Option D würde einen weiteren Container mit Härtung, ACL-Geheimnis, Überwachung, Patchpflege und (bei zugesagter Verfügbarkeit) Redundanz verlangen. Bei verwalteter Datenbank (ADR-004) trägt der Hosting-Anbieter einen Teil des Betriebs. Zahlen siehe internes Dokument, nicht im Repo.

### Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Stelle | Widerspruch | Auflösung |
|---|---|---|---|
| W-1 | Master v0.2 §02 Stack-Vorschlag, §08 Baseline («Rate-Limit-Service»); Charter H6 | sehen einen Redis-kompatiblen Dienst vor | Änderungsvorschlag: «Zählerspeicher hinter `CounterPort`; Standard Datenbank, Valkey optional nach Messung». Die Invariante «keine Promptdaten» gilt unverändert für jeden Zählerspeicher |
| W-2 | `tech-stack-und-lizenzen.md` D-STK-04 | empfiehlt Valkey für SaaS | nicht übernommen; Valkey nur nach Umstiegsschwelle. Die dortige Lizenzbewertung (Valkey statt Redis) bleibt gültig |
| W-3 | `architekturvalidierung.md` 8 und 11; `skalierbarkeit-und-kapazitaet.md` 11 und 16; `t11-last-quoten-limits.md` OP-T11-06; Fixture T11-A-03; `datenmodell-und-mandantentrennung.md` 10 | führen diesen Entscheid als ADR-012; im aktuellen ADR-Satz ist ADR-012 der Anbieter-Adapter | massgeblich ist ADR-011. Der Integrator korrigiert die Verweise; bis dahin bedeutet «ADR-012» in diesen Stellen dieses ADR |
| W-4 | `infrastrukturplanung.md` Z5, F05, Backup; `design/platform/ops/compose-aufbau.md` (Dienst `valkey` in den Profilen `dev`, `pilot`); `netzwerkgrenzen-und-egress.md` | planen Valkey ab Pilot | Änderungsvorschlag: `valkey` aus dem Profil `pilot` entfernen, optionales Profil nur für Messung und Option D; Flüsse F05 und Zone Z5 als optional kennzeichnen |
| W-5 | `architekturvalidierung.md` 12 | nennt die Lizenz von Valkey UNVERIFIZIERT | durch Quelle 1 belegt (BSD-3-Clause), deckungsgleich mit `tech-stack-und-lizenzen.md` |
| W-6 | Master v0.2 §03 Fail closed, letzter Satz («Antwort sperren») gegenüber T11 OP-T11-05 (a) («Antwort ausliefern») | unterschiedliches Verhalten nach Versand | im Standard (B) entfällt der Konflikt, weil F-3 dem Audit-Abschlussfehler folgt; nur für Option D gilt F-4. Bewertung: §03 zielt auf Fehler der Datenschutzprüfung, ein Abrechnungsfehler gefährdet keine Daten |

### Verträglichkeit mit anderen ADRs

| ADR | Verträglich, weil |
|---|---|
| ADR-001 Monolith | Adapter in `gateway.adapters.counters`; D1 im Profil `all-in-one`; der Zähler erzwingt keine Aufteilung |
| ADR-004 Hosting | ADR-011 verlangt nur eine PostgreSQL im freigegebenen Hosting; ob betrieben oder verwaltet, entscheidet der Owner |
| ADR-005 RLS, DB-Rollen | Zählertabellen mit `tenant_id` im Schlüssel, RLS `ENABLE`/`FORCE`, transaktionslokaler Tenant-Kontext, kurze Transaktionen. Offen ist, welche Rolle `settle` im Commit von `request.completed` ausführt (analog W5 in ADR-005) |
| ADR-006 Auditintegrität | `settle` im Commit von `request.completed`; Audit-Ereignistabellen bleiben append-only, nur Zählertabellen werden aktualisiert |
| ADR-008 Offline-Deployment | Profil `all-in-one` ohne Zusatzdienst für Zähler, wie in `architekturvalidierung.md` 11 als Schnittstelle vorgegeben; kein Netzverkehr (T15) |
| ADR-012 Anbieter-Adapter | Circuit Breaker bleibt prozesslokal und ist kein Zähler; Budgetreservation liegt vor jedem Adapteraufruf |
| ADR-014 Toolchain, Ports | `CounterPort` in `gateway.domain`, Kern unberührt (IR-01); SQLite über Standardbibliothek `sqlite3`, PostgreSQL über `asyncpg`; ein Valkey-Client käme nur per Lizenz- und Lieferkettenprüfung hinzu. Ergänzung `release` zu den Methoden `admit`/`settle` |

## Quellen

1. Valkey, Lizenztext `COPYING` (BSD 3-Clause): https://raw.githubusercontent.com/valkey-io/valkey/unstable/COPYING, Abruf 15.12.2026. Lebenszyklus (9.2.2 vom 08.12.2026, EOL 9.2: 19.11.2031): https://endoflife.date/api/valkey.json, Abruf 15.12.2026.
2. Redis, `LICENSE.txt` (ab Redis 8 Wahl zwischen RSALv2, SSPLv1, AGPLv3; 7.2 und älter BSD-3-Clause): https://raw.githubusercontent.com/redis/redis/unstable/LICENSE.txt, Abruf 15.12.2026. Lizenz von Redis 7.4: UNVERIFIZIERT (Modellwissen).
3. PyPI: valkey 6.2.0 (MIT) https://pypi.org/pypi/valkey/json; redis 8.2.1 (MIT) https://pypi.org/pypi/redis/json; Abruf 15.12.2026.
4. `docs/architecture/tech-stack-und-lizenzen.md` 3.1, 6, D-STK-04 (Lizenzklassen, PostgreSQL-Lizenz, SQLite Public Domain, Abruf dort 14.12.2026).
5. `docs/architecture/skalierbarkeit-und-kapazitaet.md` 4.4, 6.4, 11 (Last, Schwellen [A]); `docs/architecture/architekturvalidierung.md` 7.6, 7.7, 8 H6, 11; `docs/architecture/datenmodell-und-mandantentrennung.md` 10 (Upsert-Spike PostgreSQL).
6. `docs/quality/testfaelle/t11-last-quoten-limits.md` und Fixture `docs/quality/testfaelle/fixtures/t11-last-quoten-limits.jsonl`.
7. Eigene Prüfung SQLite vom 15.12.2026 (Abschnitt Validierung).
8. UNVERIFIZIERT (Modellwissen): Befehlssemantik von Valkey für atomare Zähler und Ablaufzeiten, Vacuum-Aufwand häufig aktualisierter Zeilen in PostgreSQL, Hochverfügbarkeitsmechanismen von Valkey.

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| DEMO-CNT-01 (Vorschlag) | D1: `CounterPort` mit Adapter `memory` (Vorschau-Rate, optional Data-Plane-Rate und Concurrency), Startprüfung Z-10, Fehlerpfad F-1 | ARCH-13 (ADR-014) | T11-Fälle mit Tag `d1` grün; Start mit zwei Workern verweigert |
| ARCH-10 | Adapter `postgres` mit bedingtem Upsert, Leases, `settle` im Audit-Commit; Messpunkte für die Umstiegsschwellen | DB-01, ARCH-08 | T11 A-01, A-02, R-05 grün; Messbericht |
| DB-01 | Zählertabellen mit RLS (GAP-DATA-10), Rollenzuschnitt für `settle` | ADR-005 | Migration und Cross-Tenant-Negativtest grün |
| COST-01 | Rate-, Concurrency- und Budgetlimits über `CounterPort`, 429 mit `Retry-After` | ARCH-10, COST-02 | T11 vollständig grün |
| QA-108 | Vertragssuite gegen `memory`, `sqlite`, `postgres` | ARCH-10 | Suite grün für alle Adapter |
| OPS-01 | Runbook «Zählerspeicher nicht erreichbar», Alarm, Readiness F-7; `valkey` aus Profil `pilot` (W-4) | ARCH-10 | Runbook geprüft; Compose-Profile angepasst |
| SCL-09 | LP-8 um Zählertransaktionen, Sperrwartezeit und `admit`-Dauer ergänzen | DB-01 | Schwellen aus «Umstiegskriterien» messbar |

## Offene Punkte

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Fehlercode bei Ausfall des Zählerspeichers (OP-T11-01); erweitert §06, daher Owner LeLu KLG | (a) 503 `SERVICE_UNAVAILABLE` (API-ABW-01); (b) 503 `PRIVACY_UNAVAILABLE` | (a) |
| 2 | Budgetmodell: Einheit, Höhe der Reservation, Verbrauch abgelehnter Anfragen (OP-T11-02, OP-T11-04, GAP-RA-13) | Festlegung in COST-02 | Reservation nach oberer Schätzung, Abrechnung nach `usage`, Budget zählt nur Provideraufrufe |
| 3 | DB-Rolle für Zählertabellen und für `settle` im Commit von `request.completed` | (a) Audit-Schreibrolle erhält UPDATE nur auf Zählertabellen; (b) eigene Rolle, getrennter Commit (verliert F-3) | (a), Entscheid mit ADR-005 |
| 4 | Hosting der Datenbank (ADR-004, Inhaberentscheid) | betrieben oder verwaltet | Entscheid des Owners; für dieses ADR genügt jede Variante mit Primärsystem in der freigegebenen Region |
| 5 | Änderungsvorschläge W-1 und W-4, Nummernkorrektur W-3 | annehmen oder verwerfen | annehmen; Umsetzung durch Integrator vor dem MVP-Gate |
| 6 | Tagesgrenze des Budgets (OP-T11-03) | (a) UTC; (b) `Europe/Zurich`; (c) je Tenant | (a) für den MVP |
