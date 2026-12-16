# Verwaltetes PostgreSQL in der Schweiz: Eignung für RLS, Rollen und Backups

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §05 Tenant Enforcement und Retention, §08 Baseline und Initiale technische Ziele (RPO/RTO), §02 ADR-004/ADR-005; `docs/architecture/datenmodell-und-mandantentrennung.md` (Abschnitte 5.2, 6.3, 6.5, 11); `docs/infrastructure/infrastrukturplanung.md` (Abschnitte 7, 10)

Recherche des Infrastruktur-Rechercheurs. Alle Angaben zu Leistungsumfang, Standort und Limits stammen aus der Dokumentation der Anbieter (Abruf 15.12.2026, Quellen am Ende). Es wurde kein Dienst bestellt oder getestet. Preise wurden nicht erhoben; eine Kostenbetrachtung gehört in den privaten Bereich (nicht im Repo). Rechtliche Fragen (Konzernsitz, Zugriff aus dem Ausland, Unterauftragsbearbeiter) sind nur als Sachstand erwähnt: rechtliche Prüfung erforderlich.

Für das Demo D1 ist PostgreSQL nicht nötig (SQLite, Charter Abschnitt 13). Dieses Dokument bereitet ADR-004 und ADR-005 für den MVP vor.

## 1. Prüfmassstab

Abgeleitet aus Master v0.2 und dem Datenmodell. «Anforderung» ist die Spaltenbezeichnung in den Bewertungstabellen (Abschnitt 4).

| ID | Anforderung | Herkunft | Was der Dienst dafür zulassen muss |
|---|---|---|---|
| A1 | RLS `ENABLE` und `FORCE` auf allen Tabellen | §05 | Owner-Rolle ohne Superuser; `ALTER TABLE … FORCE ROW LEVEL SECURITY` durch den Owner |
| A2 | App-Rollen weder Owner noch `BYPASSRLS` | §05 | eigene Rollen per `CREATE ROLE … NOSUPERUSER NOBYPASSRLS`, ohne Zwang zu einer Admin-Rolle |
| A3 | getrennte Migrationsrolle, Audit-Schreibrolle ohne UPDATE/DELETE, Maintenance-Rolle | §05 | 15 Rollen aus Datenmodell 5.2 inkl. `NOINHERIT`, `IN ROLE`, `GRANT … WITH INHERIT FALSE, SET TRUE` (ab PostgreSQL 16) |
| A4 | `SECURITY DEFINER`-Funktionen im Besitz einer eigenen Definer-Rolle | Datenmodell 6.5 Nr. 9, Abschnitt 7 | Besitzwechsel von Funktionen an eine NOLOGIN-Rolle |
| A5 | Tenant-Kontext per `set_config('app.tenant_id', $1, true)` auch mit Pooling | §05 | transaktionslokale Einstellungen über den Pooler des Anbieters |
| A6 | PostgreSQL ≥ 16 (Datenmodell 5.1), Ziel 17 oder 18 (Infrastrukturplanung Abschnitt 7) | Datenmodell, ADR-021 | Version 16, 17 oder 18 wählbar |
| B1 | RPO ≤ 24 h | §08 | kontinuierliche WAL-Sicherung oder mindestens zwei Sicherungen pro Tag |
| B2 | RTO ≤ 4 h | §08 | Wiederherstellung auf Zeitpunkt in eine neue Instanz innert Stunden, plus Journal-Abgleich (Datenmodell 11) |
| B3 | Backups verschlüsselt, Aufbewahrung 30 Tage | §05 Retention | Aufbewahrung auf 30 Tage einstellbar, nicht länger als nötig |
| B4 | Restore-Test | §08 Release Gate, T12 | Wiederherstellung in eine kurzlebige Instanz ohne Eingriff des Anbieters |
| C1 | keine öffentlich erreichbare Datenbank | §08 Baseline | rein privater Zugriff ohne öffentlichen Endpunkt |
| C2 | Daten und Backups in der Schweiz | §08 Variante A, P09 | Standort von Instanz und Backup in CH festlegbar |

## 2. Untersuchte Angebote

| Kürzel | Angebot | Standort | Bemerkung |
|---|---|---|---|
| EXO | Exoscale DBaaS PostgreSQL | Zonen CH-GVA-2, CH-DK-2 | Steuerungsebene laut Anbieter von einem Partner (Aiven) [Q20] |
| NIN | Nine On-Demand Databases PostgreSQL | Zürich (Altstetten oder Rümlang) [Q14] | Tier «Business» |
| VSH | VSHN AppCat PostgreSQL (CloudNativePG) | Kubernetes-Cluster auf cloudscale-Zonen oder Managed OpenShift [Q15] | setzt Betrieb der App im selben Cluster voraus |
| INF | Infomaniak Database Service | Schweiz | Verfügbarkeit von PostgreSQL widersprüchlich belegt (Abschnitt 3) |
| AWS | Amazon RDS for PostgreSQL | Region Europe (Zurich), `eu-central-2` | Konzern ausserhalb der Schweiz: rechtliche Prüfung erforderlich |
| AZU | Azure Database for PostgreSQL Flexible Server | Region Switzerland North | wie AWS |
| GCP | Cloud SQL for PostgreSQL | Region `europe-west6` (Zürich) [Q13] | wie AWS |
| VM | Eigenbetrieb auf einer VM eines Schweizer IaaS-Anbieters | wählbar | Referenz; Datenmodell-Spike lief auf PostgreSQL 16.15 |

## 3. Merkmalstabelle je Angebot

| Merkmal | EXO | NIN | VSH | AWS | AZU | GCP |
|---|---|---|---|---|---|---|
| Versionen 16/17/18 | 18 als höchstes Upgrade-Ziel, 19 für neue Dienste; ältere Liste nicht eingesehen [Q3] | 17 und 18; Version nach Erstellung nicht änderbar [Q14] | 14 bis 18 [Q15] | 16, 17, 18 (Multi-AZ-Cluster in Zürich) [Q7] | 16.16, 17.12, 18.7; 19 nur Preview in anderen Regionen [Q10] | 16.15, 17.11, 18.6 (Standard 18) [Q12] |
| Admin-Rolle | `avnadmin`: kein Superuser, aber `rolbypassrls = t`, `CREATEROLE`, `CREATEDB`, `REPLICATION` [Q1] | `dbadmin`, darf `CREATE USER`, `GRANT`; Superuser-Status nicht angegeben [Q14] | «Super-user access» im Leistungsumfang [Q15] | `NOSUPERUSER CREATEROLE CREATEDB NOREPLICATION`, Mitglied `rds_superuser`; `BYPASSRLS` nicht erwähnt [Q5] | `NOSUPERUSER INHERIT CREATEDB CREATEROLE`, Mitglied `azure_pg_admin`; Superuser nur Microsoft [Q8] | Benutzer `postgres` ohne `SUPERUSER`/`REPLICATION`, mit `CREATEROLE`/`CREATEDB`; `BYPASSRLS` nicht erwähnt [Q11] |
| Eigene Rollen ohne Superuser-Zwang | ja (`CREATEROLE`) [Q1] | ja laut Beispiel [Q14] | ja, mehrere Benutzer [Q15] | ja [Q5] | ja [Q8] | ja [Q11] |
| Privater Zugriff | nein: öffentlicher Endpunkt mit IP-Filter; private Anbindung nicht dokumentiert [Q1] [Q2] | IP-Allowlist; privat über «Encrypted Private Service Connection», laut Doku nur aus Kubernetes- bzw. PaaS-Diensten desselben Anbieters (NKE, Deploio) [Q14] | im Kubernetes-Cluster; Netzdetails nicht angegeben [Q15] | ja: Instanz im VPC, «Public access» abschaltbar [Q6] | ja: VNet-Integration ohne öffentlichen Endpunkt [Q9] | Private IP über Private Service Connect oder Private Services Access [Q13a]; reiner Privatbetrieb UNVERIFIZIERT (Modellwissen) |
| Backup-Art | tägliches physisches Base Backup + kontinuierliches WAL-Archiv [Q2] | täglich 02–03 Uhr; logischer Dump je Datenbank, komprimiert (Beispielausgabe «Dumped and compressed database»); WAL-Archiv nicht erwähnt [Q14] | täglich 22:00, 6 Stück Standard, einstellbar [Q15] | Volume-Snapshots + Transaktionslogs alle 5 min nach S3 [Q4] [Q4b] | Snapshot täglich (differenziell) + WAL-Archiv, RPO «bis fünf Minuten» [Q9a] | automatisch; Aufbewahrung 1 Tag bis 10 Jahre je Option [Q12a] |
| Backup-Standort | Object Storage; «all data remains inside the zone-country you selected» [Q2a]; Zone nicht genannt | lokal 10 Tage (0–365 einstellbar), entfernt 7 Tage; Standorte in der Schweiz [Q14] | nicht angegeben; Beispiel nutzt Objektspeicher in Lausanne [Q16] | S3 in derselben Region [Q4] | in der Region, zonenredundant (ZRS) oder lokal redundant (LRS) je nach HA-Konfiguration; optional Geo-Backup in gepaarte Region, nur bei Erstellung wählbar [Q9a] | Standard «Multi-region»; `eu` speichert nicht in `europe-west6` → Region manuell wählen [Q12b] [Q13] |
| Verschlüsselung Backup | «encrypted» [Q2a]; Schlüsselhoheit nicht angegeben | nicht angegeben | at rest beim Cloud-Anbieter, nicht Ende-zu-Ende [Q15] | KMS-Verschlüsselung bei aktivierter Speicherverschlüsselung: UNVERIFIZIERT (Modellwissen) | AES-256, immer aktiv [Q9a] | Google- oder kundenverwaltete Schlüssel [Q12a] |
| Aufbewahrung | Plan: 1 / 2 / 14 / 30 Tage (hobbyist / startup / business / premium) [Q2] | siehe Standort | 6 Backups Standard [Q15] | 0–35 Tage [Q4a] | 7–35 Tage, bis 3 Tage zusätzlich vorgehalten [Q9a] | 1 Tag bis 10 Jahre [Q12a] |
| PITR | ja, ab ältestem Base Backup; nur als neuer Dienst (Fork) [Q2] | nicht angegeben | nicht angegeben | ja, neue Instanz [Q4b] | ja, neuer Server [Q9a] | ja (`pointInTimeRecoveryEnabled`) [Q12b]; Log-Aufbewahrung UNVERIFIZIERT |
| Hochverfügbarkeit | business: 1 Standby, premium: 2 Standbys, asynchron; Failover automatisch, nicht auslösbar [Q2b] | Cluster im Business-Tier nicht verfügbar [Q14] | 1 bis 3 Replikate [Q15] | Multi-AZ-Instanz oder Multi-AZ-Cluster mit 2 lesbaren Standbys [Q7] | zonenredundante HA in Switzerland North, synchron [Q9b] | regionale HA: UNVERIFIZIERT (Modellwissen) |
| Wartungsfenster | wöchentlich, Startzeit wählbar, kein garantiertes Ende, nicht abschaltbar [Q3a] | Fenster «Managed Server & Services»; kurze Unterbrüche ohne Ankündigung möglich [Q14] | wöchentlich, einstellbar [Q15] | wöchentlich 30 min; Standardblock Zürich 02:00–10:00 UTC; Pflicht-Updates trotzdem [Q4c] | eigenes Fenster 1 h, Ankündigung 5 Tage, Verschiebung bis 14 Tage, monatlich; kritische Updates mit kürzerer oder ohne Ankündigung [Q9c] | 1 h, «once every few months», Sperrfrist 1–90 Tage [Q12c] |

**Infomaniak (INF):** Die Infrastrukturplanung (Abruf 14.12.2026) fand PostgreSQL als «Available soon». Eine Wissensdatenbankseite mit Aktualisierungsdatum 14.12.2026 nennt dagegen DBaaS-Cluster für «MySQL, MariaDB, PostgreSQL» [Q17]. Die Produktseite war beim Abruf nicht auswertbar. Versionen, Rollenmodell, Backups und Netz: **UNVERIFIZIERT**. INF wird deshalb in Abschnitt 4 nicht bewertet (Prüfauftrag PT-12).

**Widerspruch EXO:** Die Übersichtsseite spricht bei Premium von «synchronous replication» und «hourly backups» [Q2a], die HA-Seite von asynchroner Replikation und abgelehnter Einstellung `quorum` [Q2b], die Backup-Seite von täglichen Base Backups auf allen Plänen [Q2]. Massgeblich für das RPO bei Failover sind die HA- und die Backup-Seite, bis ein Test das Gegenteil zeigt.

**Hinweis NIN:** Die Sicherung ist ein logischer Dump. Unter `FORCE ROW LEVEL SECURITY` liefert ein Dump nur dann alle Zeilen, wenn er als Superuser oder mit `BYPASSRLS` läuft; sonst bricht `pg_dump` ab oder sichert nur sichtbare Zeilen (Datenmodell 6.5 Nr. 7). Unter welcher Rolle das Sicherungsskript des Anbieters läuft, ist nicht dokumentiert (PT-13).

## 4. Bewertung gegen §05 und §08

Legende: **erfüllt** = laut Quelle ohne Zusatz; **mit Auflage** = erfüllbar mit genannter Bedingung; **nicht erfüllt** = mit dem Standardangebot nicht erreichbar. Alle Bewertungen ohne eigenen Test.

### 4.1 §05 Tenant Enforcement (A1–A6)

| Angebot | Bewertung | Begründung | Auflage | Quelle |
|---|---|---|---|---|
| EXO | mit Auflage | Eigene Rollen ohne Superuser möglich. `avnadmin` hat `BYPASSRLS`; nach PostgreSQL-Regel darf nur eine Rolle mit `BYPASSRLS` diese Eigenschaft vergeben [Q18], `avnadmin` könnte also auch BYPASSRLS-Rollen anlegen | `avnadmin` nur als Notfallzugang (Break-Glass) im Secret Store, nie als Migrations- oder App-Rolle; Start-Selbsttest der App (Datenmodell 6.5 Nr. 7); PT-01, PT-02 | [Q1] [Q18] |
| NIN | mit Auflage | Rollen und Grants per SQL laut Beispiel; Attribute von `dbadmin` unbekannt; Versionen 17/18 passen | Attribute von `dbadmin` und Bootstrap aus 5.2 testen (PT-01) | [Q14] |
| VSH | mit Auflage | Superuser-Zugang wird angeboten; ein Superuser umgeht RLS immer (Datenmodell 6.5 Nr. 7) | Superuser-Zugang verwahren wie `avnadmin`; App nur im selben Kubernetes-Cluster | [Q15] |
| AWS | mit Auflage | Admin ohne Superuser, eigene Rollen möglich; ob `rds_superuser` RLS umgeht, ist nicht dokumentiert | PT-01, PT-02 | [Q5] |
| AZU | mit Auflage | wie AWS; Admin-Attribute ohne `BYPASSRLS` aufgezählt, Rechte von `azure_pg_admin` nicht im Detail | PT-01, PT-02 | [Q8] |
| GCP | mit Auflage | wie AWS; `BYPASSRLS` nicht erwähnt | PT-01, PT-02 | [Q11] |
| VM | erfüllt | volle Kontrolle; DDL, Policies und 15 Rollen am 14.12.2026 auf PostgreSQL 16.15 mit gut 100 Prüfschritten getestet (Spike) | 17/18 und Pooling noch offen (PT-03, PT-11) | Datenmodell Abschnitt 1 |

Für alle verwalteten Angebote gilt zusätzlich: Der Anbieter behält eine eigene Superuser-Rolle (`postgres` bei EXO [Q1a], `rdsadmin` bei AWS [Q5], `azuresu` bei AZU [Q8]; bei GCP sind keine Kundenrollen mit `SUPERUSER` möglich, die Systemrollen des Anbieters sind nicht im Detail beschrieben [Q11]). Diese Rolle umgeht RLS. Das ist kein Mangel gegenüber §05 (dort sind App-Rollen gemeint), muss aber als Zugriffsmöglichkeit des Anbieters in die Subprozessor- und TOM-Dokumentation (Master v0.2 §09).

### 4.2 §08 RPO/RTO und §05 Backups (B1–B4)

| Angebot | Bewertung | Begründung | Auflage | Quelle |
|---|---|---|---|---|
| EXO | mit Auflage | WAL-Archiv deckt RPO; 30 Tage nur im Plan premium, business hat 14 Tage; Restore nur als neuer Dienst | Plan premium oder eigene verschlüsselte Zusatzsicherung auf 30 Tage; IP-Filter des Forks neu setzen; Backup-Zone bestätigen lassen (PT-08) | [Q2] [Q2a] |
| NIN | nicht erfüllt | ein logischer Dump pro Tag hält RPO ≤ 24 h nicht sicher ein (Infrastrukturplanung Abschnitt 10); entfernte Kopie nur 7 Tage; Verschlüsselung und PITR nicht belegt; Vollständigkeit des Dumps unter FORCE RLS offen | nur mit zusätzlicher eigener Sicherung mindestens alle 12 h, Klärung der Verschlüsselung und PT-13 | [Q14] |
| VSH | nicht erfüllt (Standard) | tägliche Sicherung, 6 Stück, PITR nicht genannt, keine Ende-zu-Ende-Verschlüsselung im Standard | Aufbewahrung auf 30 Tage, eigener Bucket mit Verschlüsselung, PITR klären | [Q15] |
| AWS | mit Auflage | Logs alle 5 min, Aufbewahrung bis 35 Tage, PITR in neue Instanz; Verschlüsselung muss beim Erstellen aktiviert sein (UNVERIFIZIERT) | Aufbewahrung 30 Tage setzen; Restore-Dauer messen (PT-06) | [Q4] [Q4a] [Q4b] |
| AZU | mit Auflage | RPO bis 5 min, 7–35 Tage, AES-256 immer aktiv; bis 3 Tage zusätzliche Vorhaltung verlängert die tatsächliche Löschfrist | Löschfrist in Vertragsunterlagen mit «bis 33 Tage» angeben oder Aufbewahrung auf 27 Tage setzen; Geo-Backup nur, wenn die gepaarte Region in der Schweiz liegt (UNVERIFIZIERT (Modellwissen): Switzerland West) | [Q9a] |
| GCP | mit Auflage | Standard-Backupstandort liegt ausserhalb von `europe-west6` | Backup-Region `europe-west6` fest setzen; Log-Aufbewahrung für PITR verifizieren (PT-08) | [Q12a] [Q12b] [Q13] |
| VM | mit Auflage | erfüllbar, aber nur durch eigene Arbeit: WAL-Archiv, Verschlüsselung, Aufbewahrung, Restore-Übung (Infrastrukturplanung Abschnitt 10) | Werkzeugwahl für WAL-Archiv (UNVERIFIZIERT (Modellwissen): pgBackRest, WAL-G) und Restore-Übung vor Pilot | Infrastrukturplanung |

RTO ≤ 4 h ist bei keinem Angebot belegt: Alle verwalteten Dienste stellen in eine **neue** Instanz wieder her. Danach folgen Umstellen der Verbindung, Journal-Abgleich und Mandantentrennungstests (Datenmodell 11, Restore-Reihenfolge). Die Gesamtdauer ist nur im Restore-Test messbar (PT-06).

### 4.3 Netz und Standort (C1, C2)

| Angebot | C1 privat | C2 Standort CH | Quelle |
|---|---|---|---|
| EXO | nicht erfüllt (öffentlicher Endpunkt mit IP-Filter, GAP-INF-18) | mit Auflage (Zonenland laut Anbieter; Objektspeicher-Zone nicht genannt) | [Q1] [Q2a] |
| NIN | mit Auflage (Private Service Connection nur aus NKE/Deploio des Anbieters; sonst IP-Allowlist) | erfüllt laut Anbieter | [Q14] |
| VSH | mit Auflage (nur clusterintern) | mit Auflage (Backup-Ziel selbst festlegen) | [Q15] [Q16] |
| AWS | erfüllt (VPC, Public access aus) | erfüllt für Instanz und Backups in der Region | [Q4] [Q6] |
| AZU | erfüllt (VNet-Integration) | erfüllt für ZRS-Backups in der Region | [Q9] [Q9a] |
| GCP | mit Auflage (Privat-IP belegt, öffentliche IP abschalten UNVERIFIZIERT) | mit Auflage (Backup-Region setzen) | [Q12b] [Q13] [Q13a] |
| VM | erfüllt (eigenes privates Netz) | erfüllt (Standortwahl beim IaaS-Anbieter) | Infrastrukturplanung |

## 5. Entscheidungstabelle: verwalteter Dienst gegen Eigenbetrieb

| Kriterium | Verwalteter Dienst (CH-Anbieter: EXO, NIN, VSH) | Verwalteter Dienst (Hyperscaler-Region CH: AWS, AZU, GCP) | Eigenbetrieb auf VM |
|---|---|---|---|
| Rollenmodell aus Datenmodell 5.2 | voraussichtlich ja; Admin- bzw. Superuser-Zugang mit RLS-Umgehung zu verwahren | voraussichtlich ja; Admin-Attribute testen | ja (Spike auf 16.15) |
| Privater Zugriff (§08 Baseline) | EXO nein, NIN nur aus NKE/Deploio des Anbieters, VSH nur im Cluster | ja | ja |
| RPO ≤ 24 h | EXO ja; NIN, VSH nur mit Zusatzsicherung | ja (WAL bzw. Logs im Minutenbereich) | ja, wenn WAL-Archiv betrieben und überwacht wird |
| RTO ≤ 4 h | Restore als neuer Dienst, messen | Restore als neue Instanz, messen | abhängig von Personen, Ersatzhost und Übung |
| 30 Tage Aufbewahrung | EXO nur premium; NIN/VSH einstellbar bzw. teilweise fest | einstellbar | frei |
| Betriebsaufwand für das Team | tief bis mittel (Upgrades, Patches, Failover beim Anbieter) | tief bis mittel; zusätzlich Cloud-Konto, IAM, Netz | hoch: Patches, Major-Upgrades, HA, Backup-Überwachung, Restore-Übungen, Bereitschaft |
| Fachliche Risiken | weiterer Unterauftragnehmer (EXO: Aiven [Q20], VSH auf cloudscale); Wartung ohne garantiertes Ende (EXO, NIN) | Konzern ausserhalb CH: rechtliche Prüfung erforderlich; Plattform-Komplexität | Einzelpersonenrisiko; Fehlkonfiguration von Backup und HA; keine Herstellergarantie |
| Kontrolle über Superuser | Anbieter (EXO; NIN nicht dokumentiert) oder Kunde (VSH) | Anbieter | eigenes Team |
| Logische Dumps trotz RLS (Datenmodell 6.5 Nr. 7) | EXO möglich (`avnadmin` hat BYPASSRLS); NIN-Sicherung ist selbst ein Dump (PT-13); VSH mit Superuser möglich | offen (PT-09) | möglich mit eigener, eng verwahrter Rolle |
| Bindung an Plattform | mittel (Backups nicht exportierbar bei EXO [Q1a]) | mittel bis hoch (Backups nicht exportierbar bei AZU [Q9a]) | tief |

**Empfehlung (Annahme, zur Entscheidung in ADR-004/ADR-005):**

1. **Pilot:** Eigenbetrieb auf VM in einem privaten Netz beim gewählten Schweizer IaaS-Anbieter, PostgreSQL 17 oder 18, mit WAL-Archiv und clientseitig verschlüsseltem Dump alle 12 Stunden an einen zweiten Schweizer Standort (Infrastrukturplanung Abschnitt 10). Grund: einziges Modell mit getesteter Rollen- und RLS-Konfiguration, privatem Netz und Schweizer Standort ohne zusätzlichen Unterauftragnehmer.
2. **Ausbau:** Wechsel auf einen verwalteten Dienst erst, wenn PT-01 bis PT-08 bestanden sind. Unter den Schweizer Anbietern ist EXO funktional am nächsten, scheitert aber an C1. Unter den Hyperscalern erfüllen AWS und AZU C1 und C2 laut Dokumentation; ihr Einsatz hängt an der rechtlichen Prüfung.
3. Unabhängig vom Entscheid: Admin- und Superuser-Zugänge des Dienstes sind Break-Glass-Zugänge; die App verbindet sich nur mit den Login-Rollen aus Datenmodell 6.3.

## 6. Offene Prüfaufträge (nur durch praktischen Test beantwortbar)

| ID | Prüfauftrag | Angebote | Erwartetes Ergebnis |
|---|---|---|---|
| PT-01 | Rollen-Bootstrap aus Datenmodell 5.2 mit der Admin-Rolle des Dienstes ausführen (`NOINHERIT`, `IN ROLE`, `GRANT … WITH INHERIT FALSE, SET TRUE`) | alle verwalteten | alle 15 Rollen angelegt; `rolsuper` und `rolbypassrls` überall `false` |
| PT-02 | Attribute der Admin- und Plattformrollen lesen (`SELECT rolname, rolsuper, rolbypassrls FROM pg_roles`) und prüfen, ob sie RLS-geschützte Zeilen lesen | AWS, AZU, GCP, NIN | dokumentierter Befund je Dienst für die TOM |
| PT-03 | `FORCE ROW LEVEL SECURITY` mit `set_config(…, true)` über den Pooler des Anbieters im Transaction Mode; Prepared Statements mit asyncpg | EXO (PgBouncer-Komponente [Q1]), AZU (eingebauter PgBouncer [Q9b]), VM | kein Kontext über Transaktionsgrenzen; Fälle T05-11 bis T05-13 grün |
| PT-04 | `SECURITY DEFINER`-Funktionen an `gw_authn_definer` übertragen und aufrufen | alle | Besitzwechsel erlaubt; Funktionen sehen nur Punkt-Lookups |
| PT-05 | Rollenbezogene Timeouts (`ALTER ROLE … SET statement_timeout`, `idle_in_transaction_session_timeout`) ohne Superuser | alle verwalteten | Werte wirksam |
| PT-06 | PITR einer synthetischen Datenbank in neue Instanz, Journal-Abgleich, Mandantentrennungstests; Zeit stoppen | Kandidat des Ausbaus, VM | Gesamtdauer deutlich unter 4 h; Protokoll für T12 |
| PT-07 | Löschfrist der Backups nachweisen (Backup älter als Aufbewahrung nicht mehr wiederherstellbar) | AZU (+3 Tage), EXO (31 Base Backups), VM | tatsächliche Höchstdauer dokumentiert |
| PT-08 | Backup-Standort schriftlich bestätigen lassen bzw. per Konfiguration nachweisen | EXO (Objektspeicher-Zone), GCP (Region `europe-west6`), VSH | Standort Schweiz belegt |
| PT-09 | Logischer Dump für die Rückfallebene: kann der Dienst eine eng verwahrte BYPASSRLS-Rolle anlegen? | AWS, AZU, GCP, NIN | ja, oder Alternative: mandantenweise `COPY (SELECT …)` im Tenant-Kontext |
| PT-10 | Privater Zugriff ohne öffentlichen Endpunkt | NIN (Private Service Connection), GCP | Verbindung nur aus dem privaten Netz möglich |
| PT-11 | DDL und Policies des Datenmodells auf PostgreSQL 17 und 18 laden und Spike-Prüfschritte wiederholen | alle | gleiche Ergebnisse wie auf 16.15 |
| PT-12 | Verfügbarkeit und Eigenschaften von PostgreSQL bei Infomaniak klären | INF | Bewertung nach Abschnitt 4 möglich |
| PT-13 | Tägliche Anbietersicherung einer Datenbank mit FORCE RLS und zwei synthetischen Mandanten zurückspielen und Zeilenzahlen vergleichen | NIN | Sicherung vollständig; sonst eigene Sicherung zwingend |

## 7. Quellen (Abruf 15.12.2026)

- [Q1] Exoscale, Managed PostgreSQL Service Architecture: https://community.exoscale.com/product/dbaas/service-specific/postgresql/overview/service-architecture/index.md
- [Q1a] Exoscale, Managed PostgreSQL Security: https://community.exoscale.com/product/dbaas/service-specific/postgresql/overview/security/index.md
- [Q2] Exoscale, Backups and Point-In-Time Recovery: https://community.exoscale.com/product/dbaas/service-specific/postgresql/overview/backups-and-pitr/index.md
- [Q2a] Exoscale, DBaaS Overview: https://community.exoscale.com/product/dbaas/overview/index.md
- [Q2b] Exoscale, High Availability: https://community.exoscale.com/product/dbaas/service-specific/postgresql/overview/high-availability/index.md
- [Q3] Exoscale, Upgrade to a New PostgreSQL Major Version: https://community.exoscale.com/product/dbaas/service-specific/postgresql/how-to/upgrade-major-version/index.md
- [Q3a] Exoscale, Apply Maintenance Updates: https://community.exoscale.com/product/dbaas/service-specific/postgresql/how-to/apply-maintenance-updates/index.md
- [Q4] AWS, Introduction to backups (RDS): https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.html
- [Q4a] AWS, Backup retention period: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.BackupRetention.html
- [Q4b] AWS, Restoring a DB instance to a specified time: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html
- [Q4c] AWS, Maintaining a DB instance: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_UpgradeDBInstance.Maintenance.html
- [Q5] AWS, Understanding the rds_superuser role: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Appendix.PostgreSQL.CommonDBATasks.Roles.rds_superuser.html
- [Q6] AWS, Working with a DB instance in a VPC: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html
- [Q7] AWS, Supported Regions and DB engines for Multi-AZ DB clusters: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.RDS_Fea_Regions_DB-eng.Feature.MultiAZDBClusters.html
- [Q8] Microsoft, Manage Users in Azure Database for PostgreSQL Flexible Server: https://learn.microsoft.com/en-us/azure/postgresql/security/security-manage-database-users
- [Q9] Microsoft, Network with Private Access (Virtual Network Integration): https://learn.microsoft.com/en-us/azure/postgresql/network/concepts-networking-private
- [Q9a] Microsoft, Backup and Restore in Azure Database for PostgreSQL Flexible Server: https://learn.microsoft.com/en-us/azure/postgresql/backup-restore/concepts-backup-restore
- [Q9b] Microsoft, What Is Azure Database for PostgreSQL flexible server? (Regionentabelle, HA, PgBouncer): https://learn.microsoft.com/en-us/azure/postgresql/overview
- [Q9c] Microsoft, Planned Maintenance: https://learn.microsoft.com/en-us/azure/postgresql/configure-maintain/concepts-maintenance
- [Q10] Microsoft, Supported versions of PostgreSQL: https://learn.microsoft.com/en-us/azure/postgresql/configure-maintain/concepts-supported-versions
- [Q11] Google Cloud, About PostgreSQL users (Cloud SQL): https://docs.cloud.google.com/sql/docs/postgres/users
- [Q12] Google Cloud, Database versions and version policies: https://docs.cloud.google.com/sql/docs/db-versions
- [Q12a] Google Cloud, About Cloud SQL backups: https://docs.cloud.google.com/sql/docs/postgres/backup-recovery/backups
- [Q12b] Google Cloud, Create and manage on-demand and automatic backups: https://docs.cloud.google.com/sql/docs/postgres/backup-recovery/backing-up
- [Q12c] Google Cloud, About maintenance on Cloud SQL instances: https://docs.cloud.google.com/sql/docs/postgres/maintenance
- [Q13] Google Cloud, Cloud SQL locations: https://docs.cloud.google.com/sql/docs/postgres/locations
- [Q13a] Google Cloud, About private IP: https://docs.cloud.google.com/sql/docs/postgres/private-ip
- [Q14] Nine, On-Demand Databases PostgreSQL (Business): https://docs.nine.ch/docs/on-demand-databases/on-demand-databases-postgresql/
- [Q15] VSHN, PostgreSQL by VSHN with CloudNativePG: https://products.vshn.ch/appcat/postgresql_cnpg.html
- [Q16] VSHN, Restore VSHN PostgreSQL Database in APPUiO Cloud: https://openshift.docs.vshn.ch/app-catalog/how-tos/appcat/vshn/postgres/manual-restore.html
- [Q17] Infomaniak, Wissensdatenbank «Web hosting using database management systems»: https://www.infomaniak.com/en/support/faq/418/web-hosting-using-database-management-systems-mysql-mariadb-postgresql-sqlite
- [Q18] PostgreSQL 17 Dokumentation, CREATE ROLE: https://www.postgresql.org/docs/17/sql-createrole.html
- [Q20] Angabe «powered by Aiven» übernommen aus `docs/infrastructure/infrastrukturplanung.md` (dort [Q3]/[Q5], Abruf 14.12.2026); nicht erneut abgerufen. Indiz in [Q1]: plattformeigene Rollen mit Präfix `_aiven`

## 8. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Datenbankbetrieb im Pilot (ADR-005/ADR-004) | (a) Eigenbetrieb VM; (b) EXO mit ADR-Ausnahme zu C1; (c) Hyperscaler-Region CH | (a); (c) erst nach rechtlicher Prüfung |
| 2 | Umgang mit RLS-umgehenden Admin-Rollen verwalteter Dienste | (a) Break-Glass mit Vier-Augen-Zugriff; (b) Dienst ausschliessen | (a), in TOM und Subprozessor-Liste aufnehmen |
| 3 | Löschfrist der Backups im Vertrag | (a) «bis 30 Tage»; (b) dienstabhängige Höchstfrist (z. B. AZU bis 33 Tage) | (b), nach PT-07 |
| 4 | Infomaniak-Angebot | (a) nachrecherchieren; (b) zurückstellen | (a) über PT-12 |
| 5 | Zugriff aus dem Ausland und Konzernsitz der Anbieter | Sachstand nur angedeutet | rechtliche Prüfung erforderlich (LEG-01) |

**Auswirkungen auf das Backlog:** PT-01 bis PT-13 als Spike-Tickets unter OPS-01 bzw. DB-01 (Datenmodell: DB-08 Spike-Skripte ins Repo, DB-18 Journal); Restore-Protokoll aus PT-06 ist Nachweis für T12.
