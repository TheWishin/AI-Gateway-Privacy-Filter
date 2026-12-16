# ADR-006: Integrität des Audit-Protokolls

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle 5 bis 8, §04 «Audit Tampering» und «Audit und Fehler», §05 `request_events`, `admin_events`, Tenant Enforcement und Retention, §10 T03, T08, T12, T14; INV-33, INV-34, INV-35; SEC-049, DAT-033, IF-11; GAP-DATA-18, GAP-INF-09, GAP-PRV-04; RISK-DATA-02

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | Dezember 2026 (Team); Freigabe am Phasentor 1 offen |
| Ticket | ARCH-01, AUD-01, DB-11 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-005 (RLS und DB-Rollen, Audit-Schreibrolle), ADR-007 (Schlüssel für Signaturen), ADR-004 und ADR-008 (Ort des Exportspeichers), ADR-013 (Ereignismodell, Kandidat) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Datenbank-Architekt und Security Engineer (gemäss ADR-Index); verfasst durch Chefarchitekt |
| Beteiligte Fachrollen | Privacy Engineer, DevOps/Platform Engineer, QA/Test Engineer |
| Annahme durch | Chefarchitekt/PO am Phasentor; kein Entscheid des Auftraggebers nötig (ADR-Index) |

## Kontext

Master v0.2 §04 verlangt gegen «Audit Tampering» eine append-only Schreibrolle, einen Export in getrennten kontrollierten Speicher und einen Integritätscheck; Nachweis durch Lösch- und Änderungsversuch sowie Restore. §04 «Audit und Fehler» legt fest: kein externer Aufruf ohne Auditstart; bei Abschlussfehler nach Versand keine Antwortfreigabe, Alarm, Rekonstruktion über das Start-Ereignis. §05 verlangt eine Audit-Schreibrolle ohne UPDATE/DELETE und Retention über eine eng begrenzte Maintenance-Rolle; Startfrist 90 Tage, Backups 30 Tage mit erneuter Anwendung von Löschaufträgen.

Grundlagen in diesem Repository:

- Feinschema der Ereignisse: `docs/design/observability/audit-ereignisse.md` und `docs/design/observability/audit-event.schema.json`
- DDL, Rollen, Policies und Optionsvergleich: `docs/architecture/datenmodell-und-mandantentrennung.md`, Abschnitte 6.2 bis 6.4, 8.1 bis 8.3
- Invarianten INV-33/INV-34: `docs/security/sicherheitsinvarianten.md`; Dateninventar DI-53, DI-67, DI-71: `docs/security/dateninventar.md`

Annahmen:

- **ANNAHME A1:** Das Ereignismodell (zwei oder drei Ereignisse je Anfrage) entscheidet ADR-013. Dieser ADR gilt für beide Varianten; Pflicht sind in jedem Fall `egress_authorized` vor dem Egress und `completed` vor der Antwort.
- **ANNAHME A2:** Fensterlänge 1 Stunde, Karenz 10 Minuten, Prüflauf täglich. Startwerte, nicht gemessen.
- **ANNAHME A3:** Audit-Transaktionen haben ein hartes Zeitlimit unter der Karenz. Nötig, weil `created_at` in PostgreSQL der Transaktionsbeginn ist und eine spät committete Zeile sonst in ein bereits versiegeltes Fenster fiele.

### Angreifer und Schutzziel

| Nr. | Angreifer oder Ereignis | Was er kann | Schutzziel |
|---|---|---|---|
| B1 | Logikfehler oder SQL-Injection im Gateway-Prozess | SQL mit den Rechten einer Laufzeitrolle | Ändern und Löschen verhindern |
| B2 | Kompromittierter Maintenance-Job | Löschen im Rahmen der Policy, Einfügen | Löschen nur abgelaufener ganzer Fenster; Missbrauch erkennen |
| B3 | Insider oder Admin mit vollen DB-Rechten (Owner, Superuser, Managed-DB-Administration) | Trigger entfernen, Zeilen ändern, In-DB-Ketten neu berechnen | Manipulation **erkennen** (verhindern ist nicht möglich) |
| B4 | Vollständig kompromittierter Host mit allen Zugangsdaten | alles, was der Host kann | nur bereits exportierte Fenster bleiben belegbar |
| B5 | Restore auf einen früheren Stand | Zeilen nach dem Sicherungszeitpunkt fehlen | Lücke als erwartet erkennen, nicht als Manipulation |

## Entscheidungstreiber

1. INV-33: kein Egress ohne bestätigten Auditstart, keine Antwort ohne bestätigten Abschluss; kein Betriebsmodus schaltet das ab.
2. INV-34 und Leitplanke 3: Audit und Integritätsdaten enthalten nur Allowlist-Metadaten; keine Rohtexte, Treffertexte oder Prompt-Hashes.
3. Erkennbarkeit von Änderung und Löschung auch gegenüber B3; ehrliche Aussage, wo das endet (B4).
4. Verträglichkeit mit Retention, Legal Hold, Offboarding, Löschaufträgen und Restore.
5. Kein zusätzlicher Aufwand im Pfad vor dem Egress (Latenzbudget, Serialisierung).
6. Betreibbar in SaaS und On-Prem offline (Master v0.2 §08 Variante B, ADR-008).
7. Ein Teil davon muss im Demo D1 (SQLite, Charter §13) bis zum 15.12.2026 abends laufen.

## Optionen

### Option A: Nur DB-Rechte und Trigger

Audit-Schreibrolle nur mit INSERT, `created_at` nur aus dem DB-Default, Trigger gegen UPDATE und TRUNCATE, DELETE nur für die Maintenance-Rolle jenseits der Frist (Policy `audit_retention`). Schützt gegen B1 und begrenzt B2. Gegen B3 wirkungslos: Der Owner entfernt Trigger, ein Superuser umgeht RLS. Eine Manipulation hinterlässt keinen Nachweis.

### Option B: Hash-Kette je Zeile in der Datenbank

Jede Zeile trägt den Hash ihres Vorgängers im selben Mandanten. Änderungen einzelner Zeilen werden sichtbar, solange der Kettenkopf vertrauenswürdig ist. Grenzen: Alle Inserts eines Mandanten serialisieren sich über den Kettenkopf, und zwar im Pfad vor dem Egress. Retention schneidet die Kette vorne ab. **Ein Angreifer mit vollen DB-Rechten (B3) berechnet die ganze Kette neu; ohne externen Anker zeigt die Prüfung danach «in Ordnung».** Das ist im Prüflauf unten belegt (Schritt 5).

### Option C: Batch-Hash-Kette je Mandant mit signierten Checkpoints und periodischem Export

Ein Job der Maintenance-Rolle versiegelt je Mandant und Strom (`request_events`, `admin_events`) geschlossene Zeitfenster: Zeilenzahl, Digest der Zeilen, Digest des Vorgänger-Checkpoints. Der Checkpoint wird signiert, mit dem Schlüssel aus ADR-007, auf den keine DB-Rolle Zugriff hat. Zeilen und Manifest gehen in einen getrennten Speicher mit eigenen Zugangsdaten. Ein Prüfer rechnet die Fenster aus der Datenbank nach und vergleicht sie mit Checkpoint, Signatur und Exportkopie. Die Kette entsteht beim Versiegeln, nicht beim Insert; der Pfad vor dem Egress bleibt unverändert. Grenze: Zeilen zwischen Insert und Versiegelung sind ungeschützt (Fensterlänge plus Karenz).

### Option D: WORM-Speicher oder externer Log-Dienst als primäres Audit

Jedes Ereignis wird synchron in einen unveränderbaren Speicher oder einen externen Protokolldienst geschrieben. Schutz ab dem ersten Ereignis, auch gegen B3. Kosten: Der Auditstart vor dem Egress hängt dann an einem zweiten Dienst (Verfügbarkeit, Latenz, Fail-closed bei dessen Ausfall). Unveränderbarkeit kollidiert mit Fristablauf und Offboarding (GAP-DATA-18). Für On-Prem offline ist ein externer Dienst ausgeschlossen. RLS-gefilterte Lesezugriffe der Control Plane müssten neu gebaut werden.

## Trade-offs

| Kriterium | A Rechte | B Kette in DB | C Kette + Anker + Export | D WORM / extern |
|---|---|---|---|---|
| Schutz gegen B1, B2 | ja | ja | ja | ja |
| Erkennung bei B3 | nein | nein (Neuberechnung) | ja, für versiegelte Fenster | ja |
| B4 (Host komplett) | nein | nein | nur bereits exportierte Fenster | ja, wenn Dienst getrennt verwaltet |
| Datenschutz | neutral | neutral | Exportkopie ist zweite Ablage, folgt Frist | Löschpflicht schwer umsetzbar |
| Pfad vor Egress | unverändert | Serialisierung je Mandant | unverändert | zweiter Dienst im Pfad |
| Retention, Offboarding | einfach | Kette bricht vorne | ganze Fenster, Checkpoint bleibt | Sperrfrist begrenzt Löschen |
| On-Prem offline | ja | ja | ja, Speicher beim Kunden | externer Dienst nein |
| Aufwand | gering | mittel | mittel | hoch |
| Umkehrbarkeit | – | mittel | hoch (Job abschaltbar, Schema bleibt) | gering |

A ist Pflichtbasis, genügt aber §04 «Integritätscheck» nicht. B bringt ohne Anker gegen B3 keinen Nachweis und belastet den heissen Pfad. D ist für den MVP überdimensioniert und verträgt sich schlecht mit Löschpflichten. C erfüllt §04 vollständig mit vertretbarem Aufwand; die WORM-Eigenschaft aus D kann der Exportspeicher von C zusätzlich bieten, wo das Hosting es erlaubt.

## Entscheid

**A + C.** Der Exportspeicher erhält, wo verfügbar, eine Löschsperre, die höchstens so lange dauert wie die Aufbewahrungsfrist. Option B und Option D als primäres Audit werden verworfen.

### E1 Schreibrechte (Umsetzung in ADR-005)

1. Die Audit-Schreibrolle (`gw_audit_writer`) darf auf den Ereignistabellen `request_events` und `admin_events` nur INSERT, ohne Recht auf `id` und `created_at`. Kein SELECT, UPDATE oder DELETE auf Ereignisse. Das Hochzählen von `usage_daily` (ADR-005, W5 dort) bleibt ihr erlaubt; Aggregate fallen nicht unter diesen Schutz (siehe unten).
2. Trigger lehnen UPDATE und TRUNCATE auf `request_events`, `admin_events`, `audit_checkpoints` ab, auch für den Owner (der TRUNCATE-Trigger auf `audit_checkpoints` fehlt im Datenmodell, siehe W3).
3. Die Maintenance-Rolle darf in `request_events` nur `event_type = 'reconciled'` einfügen (Änderungsvorschlag W2). DELETE nur für ganze versiegelte und exportierte Fenster jenseits der Frist ohne Legal Hold (E5).
4. Keine Laufzeitrolle besitzt Tabellen oder `BYPASSRLS`. Owner- und Superuser-Zugang nur über Break-Glass mit Protokoll (RISK-DATA-02).

### E2 Start- und Abschlussereignis (INV-33)

```mermaid
sequenceDiagram
  participant G as Gateway
  participant A as Audit (DB)
  participant P as Modellziel
  G->>A: egress_authorized (Policy, Route, Entscheid, Zählung)
  alt Commit nicht bestätigt
    G-->>G: kein Verbindungsaufbau, Fehlerantwort ohne Inhalt, Alarm (T03)
  else Commit bestätigt
    G->>P: Anfrage mit transformiertem Text
    P-->>G: Antwort, lokal gepuffert und geprüft
    G->>A: completed (Status, Ausgabezählung, Latenz)
    alt Commit fehlgeschlagen oder unklar
      G-->>G: Antwort verwerfen, Fehlerantwort, Alarm höchster Stufe (T14)
      Note over A: egress_authorized bleibt, später reconciled outcome_unknown
    else bestätigt
      G-->>G: gefilterte Antwort freigeben
    end
  end
```

5. Ohne bestätigten Commit von `egress_authorized` entsteht kein Freigabeobjekt und damit kein Egress (Entscheidungstabelle A1 bis A3 in `audit-ereignisse.md`). Das gilt auch für die lokale Route und den Demo-Anbieter.
6. Schlägt `completed` nach Versand fehl, wird die gepufferte Antwort verworfen und nicht nachgeliefert (A5, A6). Der Provider-Aufruf wird nie wiederholt.
7. Der Alarm entsteht aus einem Zähler und einem Log-Eintrag mit `request_id`, Phase und Fehlerklasse. Er hängt nicht an der Datenbank.
8. Ein Abgleichsjob schreibt `reconciled` für Waisen (`audit-ereignisse.md` Regel 19; sein Ausfall ist Fall A7). `reconciled` ist ein eigenes, angefügtes Ereignis und wird mitversiegelt.

### E3 Integritätsnachweis

9. Kanonische Form: die gespeicherten Spalten einer Audit-Zeile als JSON mit sortierten Schlüsseln, ohne Leerraum, UTF-8; `bytea` als Kleinbuchstaben-Hex, Zeit als RFC 3339 UTC mit sechs Nachkommastellen, fehlende Werte weggelassen. Abgeleitete Exportfelder (`schema_version`, `policy_version`) gehören nicht zur kanonischen Form.
10. `rows_digest` = SHA-256 über die SHA-256-Werte der kanonischen Zeilen, sortiert nach `(created_at, id)`. Nur ein Wert je Fenster wird gespeichert, kein Hash je Zeile.
11. `chain_digest` = SHA-256 über `prev_chain_digest`, `rows_digest`, `row_count`, `tenant_id`, Strom und Fenstergrenzen. Auch leere Fenster erhalten einen Checkpoint, damit das Löschen eines ganzen Fensters auffällt.
12. Versiegelt wird erst nach `window_end` plus Karenz (A2, A3). Der Checkpoint wird über `chain_digest` signiert; Verfahren, Schlüsselverwahrung und Rotation regelt ADR-007. Gespeichert werden Schlüsselkennung und Signatur (Änderungsvorschlag W3).
13. Der Prüfer rechnet jedes Fenster aus der Datenbank nach und vergleicht es mit Checkpoint, Signatur und Exportmanifest. Ergebnis als `admin_events` (`audit.integrity_check`) mit Ergebnis `success` oder `failed`; Abweichung löst einen Alarm aus.

### E4 Export in getrennten Speicher (SEC-049, IF-11)

14. Je Mandant und Strom eigene Objekte; Ablageort aus der `tenant_id` des Kontexts, ohne Clientbestandteile (MK-58).
15. Exportzugang nur schreibend, ohne Überschreiben und Löschen. Löschen führt eine getrennte Retention-Identität aus. Zugangsdaten getrennt von der Datenbank (DI-67).
16. Löschsperre, falls vorhanden, höchstens gleich der Aufbewahrungsfrist des Mandanten (GAP-DATA-18).
17. Der Export ist ein Integritätsanker und kein Kundendownload; der Kundenexport bleibt synchron (Option a in `mandantenkontext-token-bis-datenbank.md`, Offene Punkte Nr. 2).

### E5 Retention, Löschaufträge, Offboarding, Restore

18. Retention löscht nur ganze Fenster, die vollständig älter als die Frist, versiegelt und exportiert sind. Die Grenze wird auf das Fensterende abgerundet (Änderungsvorschlag W1). Der Checkpoint des gelöschten Fensters bleibt und ist der Anker für die Prüfung ab dem nächsten Fenster. Jeder Löschlauf schreibt `admin_events` (`audit.retention_purge`) mit Fenster und Zeilenzahl.
19. Legal Hold sperrt die Löschung in DB und Export.
20. Löschaufträge für Personen (`membership_erasure`) ändern keine Audit-Zeile. Die Zuordnung `actor_ref` zur Identität wird entkoppelt, ohne die Zeilen anzufassen: je nach Verfahren aus ADR-007 durch Löschen der Zuordnungszeile (Surrogat, `datenschutz-design.md` Abschnitt 6.3 Option a) oder des `actor_nonce` (Datenmodell Abschnitt 9 Option d). Die Vernichtung einer Schlüsselversion entkoppelt dagegen alle Akteure eines Mandanten und taugt nicht für eine einzelne Person (Datenmodell Abschnitt 9, Variante c). In jedem Fall bleibt die Kette gültig, weil keine Audit-Zeile geändert wird. Ob das rechtlich genügt, ist offen (JP-08, rechtliche Prüfung erforderlich, Offener Punkt 3).
21. Offboarding löscht Zeilen, Checkpoints und Exportobjekte des Mandanten; die Bestätigung steht in `platform_events`. Eine Löschsperre im unveränderbaren Modus lässt sich nicht verkürzen (Quelle 6): Exportobjekte bleiben dann bis zum Ablauf der Sperre bestehen, auch nach dem Offboarding. Deshalb entweder eine Sperre, die eine berechtigte Retention-Identität aufheben kann, oder die Restlaufzeit vertraglich offenlegen (Offener Punkt 2).
22. Nach einem Restore meldet der Prüfer fehlende Fenster nach dem Sicherungszeitpunkt. Das Restore-Protokoll (T12) nennt diesen Zeitpunkt. Der Prüfer stuft die Lücke dann als «Restore-Lücke» ein, nicht als Manipulation. Die Exportkopie bleibt der Beleg für die Lücke (Offener Punkt 5). Umgekehrt kehren mit dem Restore bereits gelöschte Fenster und Mandanten zurück: Vor der Freigabe laufen Retention und offene `deletion_jobs` erneut (Master v0.2 §05 «restore mit erneuter Anwendung von Löschaufträgen»). Weil nur ganze Fenster gelöscht werden, bleibt die Kette dabei prüfbar.

### E6 Datenminimierung (ausdrücklich)

23. Audit, Checkpoints, Manifeste und Exportkopien enthalten keine Rohtexte, keine Treffertexte, keine Platzhalterwerte und keine Prompt- oder Antwort-Hashes.
24. Alle Hashwerte dieses ADR werden ausschliesslich über Metadaten-Datensätze der Allowlist (Master v0.2 §04) berechnet. Kein Hash bezieht sich auf Inhalte; diese existieren in der Datenbank nicht.
25. Checkpoints enthalten nur `tenant_id`, Strom, Fenster, Zeilenzahl, Digests, Signatur, Schlüsselkennung und `export_ref`, kein `actor_ref`.

### Abgrenzung Demo D1 und MVP

| Element | Demo D1 (SQLite, ein Prozess, ein Mandant) | MVP (PostgreSQL) |
|---|---|---|
| Append-only | SQLite-Trigger `BEFORE UPDATE` und `BEFORE DELETE` mit `RAISE(ABORT)` auf Audit- und Admin-Ereignissen; kein Löschpfad, da D1 keine Retention-Jobs hat | E1 vollständig |
| Schreibrolle | SQLite kennt keine Rollen: ein einziges Modul `AuditWriter` mit nur Insert-Methoden; Review-Check | `gw_audit_writer` gemäss ADR-005 |
| Start/Abschluss | E2 vollständig, auch für den Demo-Anbieter; Fehlerinjektion in Tests | E2 vollständig |
| Admin-Ereignisse | Änderung der Control Plane und `admin_events`-Eintrag in einer SQLite-Transaktion (`BEGIN IMMEDIATE`, Port `UnitOfWork`); ist der Eintrag nicht schreibbar, bleibt die Änderung aus und die API antwortet mit 503 (INV-35); Fehlerinjektion in Tests | INV-35 in PostgreSQL; Verhalten beim Widerruf offen (OP-LZ-06 im Lebenszyklus der API-Schlüssel) |
| Alarm | Log-Eintrag ohne Inhalt und Zähler in Health/Übersicht | Metrik `gateway_audit_write_failures_total`, Alarmkatalog |
| Abgleich | beim Prozessstart: jedes `egress_authorized` ohne `completed` erhält `reconciled outcome_unknown` (D1 nutzt ADR-013 Variante b). Setzt Änderungsvorschlag W9 voraus; ohne W9 nur Log-Eintrag und Zähler beim Start | periodischer Job |
| Allowlist | Pydantic strict mit `extra="forbid"`, CHECKs in SQLite | zusätzlich DB-CHECKs, JSON-Schema |
| Integritätsnachweis | kanonische Form und Fenster-Digest als Bibliotheksfunktion mit Unit-Tests (übernehmbar ins MVP); die Funktion normalisiert die in SQLite gespeicherten Millisekunden auf sechs Nachkommastellen. Optional: Aktion «Integrität prüfen» mit dem Hinweis «kein Schutz gegen Zugriff auf die Datenbankdatei» | E3 mit Signatur |
| Export, Signatur, Retention | nicht im D1 | E4, E5 |

Zurücksetzen des Demos durch Löschen der Datenbankdatei ist genau Fall B3. Das Demo zeigt damit die Grenze, nicht einen Schutz.

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| T03 | Auditstart nicht schreibbar oder unklarer Commit → Fake Provider erhält keinen Aufruf | QA/Test Engineer | AUD-01 | offen |
| T14 | `completed` scheitert nach Versand → keine Antwort, Alarm, `egress_authorized` bleibt, später `reconciled outcome_unknown` | QA/Test Engineer | AUD-01 | offen |
| T08 | Canary-Suche schliesst Checkpoints, Manifeste und Exportobjekte ein; kein Treffer | Privacy Engineer | AUD-01 | offen |
| T12 | Restore, Offboarding und Schlüsselrotation: Prüfer meldet Restore-Lücke korrekt, nach Offboarding keine Objekte des Mandanten, Signaturprüfung nach Rotation | DevOps/Platform Engineer | OPS-01, DB-11 | offen |
| §04 Manipulationstest | UPDATE/DELETE durch Laufzeitrollen scheitert; Änderung mit Owner-Rechten wird vom Prüfer erkannt | Security Engineer | DB-11 | offen |
| T05-34 | Exportjob mit manipuliertem Mandantenparameter liefert keine Zeile eines fremden Mandanten | Datenbank-Architekt | DB-11 | offen |
| Prüflauf Konzept | siehe unten | Chefarchitekt | ARCH-01 | erfüllt im Dezember 2026 (nur Modell, kein Produktcode) |

Ausgeführter Prüflauf (Wegwerfskript im privaten Arbeitsbereich, nicht im Repository; nur Python-Standardbibliothek, SQLite im Arbeitsspeicher, synthetische Zeilen, Testschlüssel offensichtlich unecht). Befehl: `python3 -I check.py`. Umgebung: Python 3.13.18, SQLite 3.53.1. Modell: drei Fenster mit je vier Zeilen, HMAC-SHA-256 als Platzhalter für die Signatur aus ADR-007.

| Schritt | Ergebnis |
|---|---|
| 1 Ausgangslage prüfen | `ok` |
| 2 UPDATE und DELETE gegen Trigger | beide abgewiesen: `audit is append-only` |
| 3 Trigger entfernt, eine Zeile geändert | erkannt: `window 1: db differs from checkpoint` |
| 4 Kette neu berechnet, ohne Signaturschlüssel | erkannt: `bad signature` für Fenster 1 und 2 |
| 5 Kette neu berechnet und neu signiert (Schlüssel auf demselben Host), ohne externen Anker | **nicht erkannt: `ok`** |
| 6 wie 5, Vergleich mit Exportkopie | erkannt: `differs from external anchor` für Fenster 1 und 2 |
| 7 ganzes Fenster 0 über den Retention-Pfad gelöscht, Prüfung ab Fenster 1 | `ok` |
| 8 verbleibende Zeilen nach Schritt 7 | 8 |
| 9 Löschgrenze mitten in Fenster 1 | erkannt: `window 1: db differs from checkpoint` (Grund für W1) |

Widerlegt wäre der Entscheid, wenn der Versiegelungsjob im Pilot die Datenbank merklich belastet oder wenn die rechtliche Prüfung das Löschen einzelner Zeilen verlangt (dann Neubeurteilung von E3 und E5).

## Widersprüche zu vorhandenen Konzeptdokumenten und Änderungsvorschläge

| Nr. | Dokument | Widerspruch | Änderungsvorschlag |
|---|---|---|---|
| W1 | `docs/architecture/datenmodell-und-mandantentrennung.md`, Abschnitt 6.2 (`app.audit_delete_cutoff()`, Policy `audit_retention`) | Löschgrenze zeilengenau; zerstört den Digest eines teilweise gelöschten Fensters (Schritt 9) | Grenze auf das Ende des letzten versiegelten und exportierten Fensters abrunden |
| W2 | dasselbe, Policy `audit_append` auf `request_events` | `gw_maintenance` darf beliebige Ereignistypen einfügen; `audit-ereignisse.md` Abschnitt 2 sieht nur `reconciled` vor | `WITH CHECK (event_type = 'reconciled')` für `gw_maintenance` |
| W3 | dasselbe, Abschnitt 8.2 Option 3 und DDL `audit_checkpoints` | keine Signatur; leere Fenster nicht geregelt; TRUNCATE-Trigger nur für `policies`, `request_events`, `admin_events` | Spalten `signature`, `signing_key_id`, `sealed_at`; Checkpoint auch bei `row_count = 0`; TRUNCATE-Trigger auch für `audit_checkpoints` |
| W4 | dasselbe, Abschnitt 6.3, Zeile `gw_maintenance` «keine Digests» | Maintenance berechnet Checkpoint-Digests | klarstellen: gemeint sind vermutlich `api_keys.digest` |
| W5 | dasselbe, CHECK `stream IN ('request_events','admin_events')` | `platform_events` (ohne Mandant) ist nicht abgedeckt | eigener Strom mit Plattform-Checkpoints (Offener Punkt 6) |
| W6 | `docs/architecture/architekturvalidierung.md`, Abschnitt 5.3 | Ereignis- und Statusnamen (`request.incomplete`, `request.rejected`, `released`, `egress_state`) weichen von `audit-event.schema.json` ab (`reconciled`, `completed` mit `rejected`) | `audit-event.schema.json` ist massgeblich; Bereinigung mit ADR-013 |
| W7 | `docs/design/observability/audit-event.schema.json` und `audit-ereignisse.md` AN-1, AN-2, Regel 6 | Exportform (`actor_ref` als Hex, abgeleitetes `policy_version`, `schema_version`, weggelassene `{}`-Zählobjekte, ein bis sechs Nachkommastellen) ist nicht die gespeicherte Zeile | Digest über die kanonische Form der gespeicherten Spalten (E3 Regel 9); der Export muss alle gespeicherten Spalten enthalten, sonst ist der Digest nicht nachrechenbar |
| W8 | `docs/design/observability/audit-ereignisse.md` §7 Regel 23 | Alarm über Metrik und Alarmkatalog; D1 hat keinen Metrikstack | im D1 Log-Eintrag und Zähler in Health/Übersicht (Abgrenzungstabelle) |
| W9 | `docs/architecture/datenmodell-und-mandantentrennung.md`, Abschnitt 13.1 («kein Reconciler») und DDL 13.2 `request_events` | CHECKs erlauben nur `egress_authorized` und `completed` sowie keinen Status `outcome_unknown`; der Abgleich beim Start aus der Abgrenzungstabelle scheitert daran | D1-DDL um `event_type = 'reconciled'` und `status = 'outcome_unknown'` (`reason_code` `egress_without_completion`) erweitern; sonst bleibt im D1 nur Log und Zähler |
| W10 | dasselbe, DDL 13.2, gegenüber `audit-event.schema.json` | D1 speichert `actor_type = 'demo_admin'` und die Spalte `detector_mode`; beides lehnt das Schema ab (`additionalProperties=false`) | Schema um eine D1-Variante ergänzen oder D1 an das Schema angleichen; der Digest ist nicht betroffen, weil er über die gespeicherten Spalten läuft (E3 Regel 9) |
| W11 | dasselbe, Abschnitt 8.2, Festlegungen zu Option 3 | «`created_at` aus dem DB-Default, sodass nachträglich keine Zeile in ein geschlossenes Fenster gelangt» trifft nicht zu: `now()` ist der Transaktionsbeginn (Quelle 7) | Karenz plus hartes Zeitlimit für Audit-Transaktionen (Annahmen A2, A3) |
| W12 | `docs/adr/ADR-005-rls-db-rollen.md`, Verträglichkeit mit ADR-006 (ANNAHME «Rollennamen und Rechte unverändert») | ADR-006 verengt die Rechte von `gw_maintenance` (W1, W2) | Rollennamen bleiben; ADR-005 übernimmt W1 und W2 bei der Nachführung |

`usage_daily` wird per Upsert geschrieben und fällt nicht unter diesen Integritätsschutz. Das ist eine bewusste Grenze: Aggregate sind kein Audit.

## Konsequenzen

**Positiv:** §04 «Audit Tampering» wird vollständig abgedeckt. Manipulation durch volle DB-Rechte wird für versiegelte Fenster erkennbar. Der Pfad vor dem Egress bleibt unverändert. Retention und Offboarding funktionieren ohne Kettenbruch.

**Negativ und Restrisiken:**

- Zeilen vor der Versiegelung sind gegenüber B3 ungeschützt (höchstens Fensterlänge plus Karenz). Ein Angreifer kann sie unbemerkt entfernen.
- B4 mit Zugriff auf Signaturschlüssel und Exportzugang kann künftige Fenster fälschen. Bereits exportierte Fenster bleiben nur bei Löschsperre oder getrennter Verwaltung des Speichers belastbar.
- A6: `completed succeeded` belegt die Freigabe durch das Gateway, nicht die Zustellung.
- Zählwerte bleiben Metadaten mit möglichem Personenbezug (`audit-ereignisse.md` Regel 16).

**Folgearbeiten:** DDL-Anpassungen W1 bis W5 (MVP) sowie W9 und W10 (D1-DDL, vor DEMO-DB-01); Nachführung von Datenmodell 8.2 (W11) und ADR-005 (W12); Versiegelungs- und Prüfjob; Exportadapter; Runbooks «Integritätsalarm» und «Restore-Lücke»; Signaturschlüssel in ADR-007; Ort des Exportspeichers in ADR-004 und ADR-008.

**Auswirkungen auf Sicherheit und Datenschutz:** neuer Datenfluss DB → Exportspeicher mit Metadaten (DI-71), neue Vertrauensgrenze zum Exportspeicher und zum Signaturdienst. Keine Inhalte in einem neuen Fluss (E6).

### Betriebs- und Kostenfolgen (qualitativ, ohne Preise)

| Bereich | Folge |
|---|---|
| Speicher | zweiter, getrennt verwalteter Speicher je Umgebung; Volumen wächst mit der Ereignismenge, begrenzt durch die Frist |
| Signatur | Signaturvorgänge skalieren mit Mandanten × Ströme × Fenster, nicht mit Anfragen |
| Rechenlast | Versiegeln und Prüfen lesen jedes Fenster; Prüflauf ausserhalb der Spitzenzeit |
| Betrieb | zwei neue Alarme (Auditschreibfehler, Integritätsabweichung), zwei Runbooks, Rotation von Export- und Signaturschlüsseln |
| On-Prem | Kunde stellt getrennten Speicher mit eigener Administration bereit; ohne Löschsperre bleibt nur die Signatur plus Kopie in einen anderen Verwaltungsbereich |
| Kosten im Detail | siehe internes Dokument, nicht im Repo |

## Quellen

1. Master-Spezifikation v0.2, §02, §04, §05, §10 (Quelle der Wahrheit).
2. `docs/design/observability/audit-ereignisse.md`, `docs/design/observability/audit-event.schema.json`.
3. `docs/architecture/datenmodell-und-mandantentrennung.md`, Abschnitte 6.2 bis 6.4 und 8.
4. `docs/security/sicherheitsinvarianten.md` (INV-33, INV-34), `docs/security/dateninventar.md` (DI-53, DI-67, DI-71), `docs/privacy/datenschutz-design.md` (6.4, 6.5).
5. Prüflauf mit Python 3.13.18 und SQLite 3.53.1, lokal ausgeführt im Dezember 2026 (SQLite-Trigger mit `RAISE(ABORT)`, `hashlib`, `hmac`).
6. Amazon S3 User Guide, «Locking objects with Object Lock», https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html, abgerufen 14.12.2026: WORM-Modell mit Modus «governance» (mit Sonderrecht aufhebbar) und «compliance» (Frist nicht verkürzbar, auch nicht durch den Root-Benutzer). Für andere S3-kompatible Speicher und On-Prem-Produkte: UNVERIFIZIERT (Modellwissen); vor ADR-004 und ADR-008 je Anbieter zu prüfen.
7. PostgreSQL-Dokumentation, «Date/Time Functions and Operators», https://www.postgresql.org/docs/current/functions-datetime.html, abgerufen 14.12.2026: `now()` entspricht `transaction_timestamp()` und liefert den Beginn der laufenden Transaktion.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Signaturverfahren für Checkpoints (ADR-007) | a) asymmetrische Signatur, Prüfung ohne Geheimnis; b) HMAC, Prüfer braucht den Schlüssel | a), damit Auditor und Kunde unabhängig prüfen können |
| 2 | Exportspeicher und Löschsperre (ADR-004, ADR-008) | a) Objektspeicher mit Löschsperre ≤ Frist; b) Speicher ohne Sperre, Zugang nur schreibend; c) On-Prem: Kopie in die Sicherung des Kunden | a) für SaaS mit aufhebbarem Sperrmodus, damit Offboarding vor Fristende möglich bleibt (E5 Regel 21); b) oder c) für On-Prem |
| 3 | Rechtlich verlangtes Löschen einzelner Audit-Zeilen (JP-08) | a) Entkopplung je Person (Zuordnung oder `actor_nonce` löschen, ADR-007), Zeilen bleiben bis Fristablauf; b) Neuversiegelung des Fensters mit protokolliertem Grund; c) Merkle-Blätter je Zeile | a); b) nur bei rechtlicher Pflicht; rechtliche Prüfung erforderlich |
| 4 | Fensterlänge und Exportintervall | 15 Minuten, 1 Stunde, 24 Stunden | 1 Stunde als Startwert; Lücke gegen Last abwägen |
| 5 | Umgang mit der Restore-Lücke | a) Exportkopie bleibt Beleg, keine Rückführung; b) Rückimport über einen eigenen Pfad | a); b) bräuchte ein Schreibrecht auf `created_at` und schwächt E1 |
| 6 | Abdeckung `platform_events` | a) eigener Plattform-Strom; b) nicht abdecken | a) |

## Auswirkungen auf das Backlog

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| AUD-01 | Audit-Start und -Abschluss, Alarm, Abgleich (E2) | DB-01, ADR-013 | T03, T14 grün |
| AUD-02 (Vorschlag) | D1: SQLite-Trigger, `AuditWriter`, Abgleich beim Start, kanonische Form und Fenster-Digest mit Unit-Tests | W9 im D1-DDL (DEMO-DB-01) | Fehlerinjektionstests für T03 und T14 im D1 grün; UPDATE/DELETE im Test abgewiesen |
| DB-11 | `audit_checkpoints` mit W1 bis W5, Versiegelungs- und Prüfjob, Protokoll `audit.integrity_check` | DB-09, ADR-005, ADR-007 | Manipulationstest (§04) schlägt an |
| AUD-03 (Vorschlag) | Exportadapter, Retention-Identität, Löschsperre, Offboarding der Exporte | DB-11, OPS-01, ADR-004/008 | SEC-049 und T12 nachgewiesen |
| OPS-01 | Runbooks «Integritätsalarm» und «Restore-Lücke» | AUD-03 | Restore-Übung mit korrekt eingestufter Lücke |

Ticketnummern mit «Vorschlag» vergibt der Integrator.
