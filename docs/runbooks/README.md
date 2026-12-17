# Runbook-Verzeichnis Gateway AI

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 Incident Response, §08 Beobachtbarkeit und Betrieb, §12 (`docs/runbooks/`); docs/infrastructure/infrastrukturplanung.md Abschnitt 13

Handlungsanleitungen für Betriebs- und Störfälle, geschrieben für eine kleine Firma ohne Bereitschaftsteam. Einstieg ist immer [RB-00](rb-00-eskalation-und-bereitschaft.md): einstufen, informieren, dann das zuständige Runbook ausführen. Das System sperrt im Zweifel selbst (fail closed); kein Runbook setzt voraus, dass ein Mensch sofort eingreift, um einen Abfluss zu verhindern.

## Verzeichnis

| RB-ID | Titel | Datei | Auslöser | Alarmquelle | Infra §13 alt |
|---|---|---|---|---|---|
| RB-00 | Eskalationswege, Bereitschaft und Schweregrade | [rb-00-eskalation-und-bereitschaft.md](rb-00-eskalation-und-bereitschaft.md) | jedes Ereignis; Überwachung ausgefallen | alle; Totmann-Alarm | – |
| RB-01 | Datenschutzvorfall mit Verdacht auf Abfluss | [rb-01-datenschutzvorfall.md](rb-01-datenschutzvorfall.md) | unerwarteter Egress, Kundenmeldung, verpasste Erkennung mit Versand | `egress_proxy_denied_total`, Firewall-Drop, Kontaktkanal Incident | RB-07, RB-09 |
| RB-02 | Ausfall oder Deaktivierung eines KI-Anbieters | [rb-02-ki-anbieter-ausfall.md](rb-02-ki-anbieter-ausfall.md) | Zeitüberschreitung, 429, ungültige Antworten, Totalausfall, bewusste Abschaltung | `gateway_provider_circuit_open`, `gateway_provider_requests_total` | RB-01 |
| RB-03 | Klassifikator ausgefallen oder langsam | [rb-03-klassifikator-ausfall.md](rb-03-klassifikator-ausfall.md) | Ausfall Privacy Engine, Timeouts, Speichernot, ungültige Resultate | `gateway_detector_requests_total{outcome}`, Warteschlange | RB-08 |
| RB-04 | Kompromittierter Schlüssel | [rb-04-schluessel-kompromittiert.md](rb-04-schluessel-kompromittiert.md) | Hinweis auf offengelegten Gateway-, Anbieter- oder Plattformschlüssel | Secret-Scan, Kontaktkanal Incident | RB-03 |
| RB-05 | Zertifikatsablauf | [rb-05-zertifikatsablauf.md](rb-05-zertifikatsablauf.md) | Zertifikat läuft in < 14 Tagen ab oder ist abgelaufen | Metrik Zertifikatsablauf | – |
| RB-06 | Verdacht auf Verletzung der Mandantentrennung | [rb-06-mandantentrennung-vorfall.md](rb-06-mandantentrennung-vorfall.md) | Kunde sieht oder ändert fremde Metadaten, fehlgeschlagener Cross-Tenant-Test | Kontaktkanal Incident, CI (T05) | RB-02, RB-04 |
| RB-07 | Wiederherstellung der Datenbank | [rb-07-datenbank-wiederherstellung.md](rb-07-datenbank-wiederherstellung.md) | Datenverlust, Beschädigung, Fehlmigration, Backup verspätet, Auditfehler mit DB-Ursache | Backup-Alter, `gateway_audit_write_failures_total`, `gateway_db_pool_*` | RB-05 |
| RB-08 | Rückfall nach fehlerhafter Auslieferung | [rb-08-rueckfall-nach-auslieferung.md](rb-08-rueckfall-nach-auslieferung.md) | fehlgeschlagener Smoke-Test, Fehleranstieg nach Deploy | Pipeline Smoke, `gateway_http_requests_total{status_class}` | RB-06 |
| RB-09 | Löschbegehren und Mandantenkündigung | [rb-09-loeschbegehren-und-kuendigung.md](rb-09-loeschbegehren-und-kuendigung.md) | Auskunfts- oder Löschbegehren, Kündigung | Kontaktkanal Support, Vertrag | RB-13 |
| RB-10 | Modellwechsel mit Evaluationsschranke | [rb-10-modellwechsel.md](rb-10-modellwechsel.md) | geplanter Wechsel von Modell, Laufzeit oder Klassifikations-Prompt | Änderungsantrag | RB-11 |
| RB-11 | Missbrauch, Kostenanomalie und Sperrung eines Mandanten | [rb-11-missbrauch-und-sperrung.md](rb-11-missbrauch-und-sperrung.md) | ungewöhnliche Kosten, Lastspitzen, Austesten der Erkennung | `gateway_budget_alerts_total`, `gateway_ratelimit_rejections_total` | RB-02 |
| RB-12 | Beschwerde über Fehlalarme oder verpasste Erkennung | [rb-12-erkennungsbeschwerde.md](rb-12-erkennungsbeschwerde.md) | Kundenmeldung zur Erkennungsqualität | Kontaktkanal Support | – |

Schweregrade, Zuordnung jedes Alarms und Bereitschaftsmodell: RB-00 Abschnitte 1.2, 1.3 und 5.1.

## Weitere Anleitungen

Anleitungen für geplante Abläufe ohne Störfall. Sie folgen nicht der Gliederung der Runbooks unten.

| Titel | Datei | Zweck | Führende Rolle |
|---|---|---|---|
| Beta-Release veröffentlichen | [beta-release.md](beta-release.md) | geprüftes Paket des Workflows `release` als GitHub-Pre-Release veröffentlichen; der Workflow hat nur Leserechte, Tag und Release entstehen von Hand | Release-Verantwortliche |

## Gemeinsame Regel: Diagnose ohne Rohtext

1. Diagnose stützt sich ausschliesslich auf Metadaten der Audit-Allowlist (Master v0.2 §04 Audit und Fehler) und auf technische Metriken (§08 Beobachtbarkeit).
2. Verboten ist, Rohtexte, Treffertexte, Prompt-Hashes oder Modellantworten zu erheben, anzufordern oder nachträglich zu sammeln. Kein Body-Logging, kein Debug-Level, keine Mitschnitte oder Speicherabbilder zur Diagnose.
3. Von Kunden werden nur `request_id`, Zeit und Fehlercode erfragt. Nachstellung nur mit synthetischen Texten.
4. Ereignisprotokolle nach der Vorlage in RB-00 Abschnitt 6.2: ohne Felder für Inhalte.

## Einheitliche Gliederung jedes Runbooks

1. Kopf gemäss Charter Abschnitt 10 mit Runbook-ID.
2. **Auslöser:** Alarm oder Meldung, Schweregrad nach RB-00.
3. **Sofortmassnahmen:** nummerierte Schritte mit Rolle, Handlung, Zeitziel (Annahme).
4. **Diagnose ohne Rohtext:** nur erlaubte Quellen nach obiger Regel.
5. **Behebung:** Schritte bis zum Wiederanlauf; nach S1 Freigabe durch Owner LeLu KLG.
6. **Kommunikation:** wer wen wann informiert; Meldepflichten nur als Sachstand mit Vermerk «rechtliche Prüfung erforderlich».
7. **Nachbereitung:** Protokoll, Nachbesprechung, Folgetickets.
8. **Offene Punkte** (auch wenn leer: «keine»).

Zulässige Rollen in Schritten: Betriebsverantwortlicher, Owner LeLu KLG, Security Engineer, Datenschutzverantwortliche des Kunden, Tenant owner. Jeder Schritt ist von einer Person ohne Bereitschaftsteam ausführbar. Kontaktangaben nur als Rollen und Platzhalter.

## Offene Punkte

- Die Spalte «Infra §13 alt» ist ein Änderungsvorschlag: Die Infrastrukturplanung Abschnitt 13 auf diese Nummerierung umstellen. Dort genannte Runbooks ohne Entsprechung (Auditfehler, Break-Glass, On-Prem-Offline-Upgrade) sowie «Erster Tag eines Pilotkunden» fehlen noch (RB-00 OP-04, OP-05).
- Dateien RB-01 bis RB-12 entstehen in parallelen Arbeitspaketen; Links sind bis zu deren Abnahme ungeprüft.
