# RB-00 Eskalationswege, Bereitschaft und Schweregrade

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 Incident Response, §04 Audit und Fehler, §08 Beobachtbarkeit und Betrieb, §08 Release Gate, §09 Rechtsrahmen; docs/infrastructure/infrastrukturplanung.md Abschnitte 11.4, 13, 14 (RG-08), 19 (E-06, E-08)

Runbook-ID: **RB-00** · Führende Rolle: Betriebsverantwortlicher · Geltung: Pilot und Demo D1 (kein Produktivbetrieb) · Verzeichnis aller Runbooks: [README.md](README.md)

Dieses Runbook ist der Einstieg für jede Störung und jeden Verdacht. Es legt fest, wie ein Ereignis eingestuft wird, wer wen wann informiert und was ausserhalb der Bürozeiten gilt. Die fachliche Behebung steht im jeweiligen Runbook RB-01 bis RB-12.

Grundsatz: Das Gateway sperrt im Zweifel selbst (fail closed, Master v0.2 §03 Fail closed). Fällt die Privacy Engine, das Audit oder der Egress-Proxy aus, gehen keine ungeprüften Anfragen hinaus. Ein Mensch muss also nicht sofort eingreifen, um einen Abfluss zu verhindern. Menschliches Handeln dient der Behebung, der Beurteilung als Vorfall und der Information der Kunden.

## 1. Auslöser

### 1.1 Rollen in diesem Runbook

| Rolle | Aufgabe im Ereignisfall | Stellvertretung |
|---|---|---|
| Betriebsverantwortlicher | nimmt Alarme und Meldungen an, stuft ein, führt das Runbook, schreibt das Ereignisprotokoll | Owner LeLu KLG |
| Owner LeLu KLG | entscheidet über Kundeninformation, Wiederanlauf nach S1, Sperrung von Mandanten und Kosten | Betriebsverantwortlicher (nur Sofortmassnahmen, keine Wiederanlauf-Freigabe nach S1) |
| Security Engineer | fachliche Beurteilung bei S1 (Abfluss, Schlüssel, Mandantentrennung) | offen, siehe OP-03 |
| Tenant owner | Ansprechpartner beim Kunden; kann ausserhalb der Bürozeiten selbst Schlüssel widerrufen und Anbieter deaktivieren (Abschnitt 2.2) | gemäss Kundenorganisation |
| Datenschutzverantwortliche des Kunden | bewertet Meldepflichten des Kunden als Verantwortlicher (Master v0.2 §04, §09) | gemäss Kundenorganisation |

Annahme: Bei LeLu KLG stehen für den Pilot höchstens zwei Personen zur Verfügung. Eine Person kann alle Schritte dieses Runbooks allein ausführen; nur die Wiederanlauf-Freigabe nach S1 braucht den Owner LeLu KLG.

### 1.2 Schweregrade

Alle Zeitziele sind **Annahmen** für den Pilot. Sie sind interne Arbeitsziele und keine vertraglichen Zusagen (Supportzeiten offen, Infrastrukturplanung E-06).

| Stufe | Kriterien | Reaktionsziel in Bürozeiten (Annahme) | Ausserhalb Bürozeiten | Zuständige Rolle | Eskalation an Owner LeLu KLG |
|---|---|---|---|---|---|
| S1 kritisch | Verdacht auf Abfluss von Personendaten oder vertraulichen Inhalten; unerwarteter Egress; Verdacht auf Verletzung der Mandantentrennung; kompromittierter Schlüssel; verpasste Erkennung mit Versand an einen Anbieter | Annahme und Einstufung ≤ 15 min, Sofortmassnahmen ≤ 30 min | gemäss gewähltem Bereitschaftsmodell (Abschnitt 5.1) | Betriebsverantwortlicher, fachlich Security Engineer | sofort, spätestens 30 min nach Einstufung |
| S2 hoch | Dienst für mindestens einen Mandanten gesperrt oder nicht erreichbar, ohne Hinweis auf Abfluss: Privacy Engine ausgefallen, Auditfehler, Anbieter-Totalausfall, Zertifikat abgelaufen, Datenbank nicht verfügbar, Überwachung ausgefallen, Budget erschöpft | Annahme ≤ 30 min, Statusmitteilung an betroffene Tenant owner ≤ 2 h | nächster Arbeitstag 08:30 (Option A) oder Rufbereitschaft (Option B, nur wenn Owner es so festlegt) | Betriebsverantwortlicher | wenn nach 4 h nicht behoben oder mehr als ein Mandant betroffen |
| S3 mittel | Dienst läuft eingeschränkt oder ein Risiko baut sich auf: Kosten-Warnstufe, Zertifikat läuft in < 14 Tagen ab, Kapazität, Backup verspätet (< 20 h), erhöhte Fehlerquote eines Anbieters | nächster Arbeitstag | nächster Arbeitstag | Betriebsverantwortlicher | im Wochenbericht |
| S4 niedrig | geplanter oder angefragter Ablauf ohne Störung: Erkennungsbeschwerde über Fehlalarme, Löschbegehren, Kündigung, geplanter Modellwechsel | Eingangsbestätigung ≤ 2 Arbeitstage | nächster Arbeitstag | Betriebsverantwortlicher | nur bei Kostenfolge, Vertragsfrage oder wiederholtem Muster |

Regeln zur Einstufung:

1. Im Zweifel die höhere Stufe wählen. Herabstufen nur mit Begründung im Ereignisprotokoll.
2. Jeder Hinweis auf Abfluss hebt ein Ereignis auf S1, egal aus welchem Runbook es kommt (zum Beispiel RB-12 verpasste Erkennung → RB-01).
3. Bürozeiten (Annahme): Montag bis Freitag 08:00–17:00 Europe/Zurich, ohne gesetzliche Feiertage am Sitz der LeLu KLG. Zeitangaben im Ereignisprotokoll in UTC.

### 1.3 Zuordnung der Alarme und Meldungen

Die vier Alarme aus Master v0.2 §08 Beobachtbarkeit stehen zuerst; die übrigen stammen aus der Infrastrukturplanung Abschnitt 11.4 oder sind manuelle Meldungen.

| Nr. | Auslöser | Quelle (Metrik oder Kanal) | Stufe | Runbook | Was das System selbst tut |
|---|---|---|---|---|---|
| A1 | Ausfall Privacy Engine (§08) | `gateway_detector_requests_total{outcome!="ok"}` > 5 % über 5 min oder Inferenz nicht bereit | S2 | RB-03 | alle Anfragen 503 `PRIVACY_UNAVAILABLE`, kein Egress |
| A2 | Auditfehler (§08), Start | `gateway_audit_write_failures_total{stage="start"}` anhaltend | S2 | RB-07 (Ursache Datenbank), sonst Abschnitt 4 Schritt 4.4 | keine externe Anfrage (§04 Audit und Fehler) |
| A3 | Auditfehler (§08), Abschluss nach Versand | `gateway_audit_write_failures_total{stage="end"}` > 0 | S2, S1 bei gleichzeitigem A4 | RB-07, bei Verdacht RB-01 | Antwort wird nicht freigegeben; Start-Ereignis `egress_authorized` bleibt zur Rekonstruktion |
| A4 | Unerwarteter Egress (§08) | `egress_proxy_denied_total` > 0 oder Firewall-Drop aus Z2–Z5 | S1 | RB-01 | Verbindung abgelehnt |
| A5 | Ungewöhnliche Kosten (§08), Warnstufe | `gateway_budget_alerts_total{level="warn"}`, Token-Rate deutlich über gleitendem Mittel | S3 | RB-11 | nichts; Limits greifen weiter |
| A6 | Ungewöhnliche Kosten (§08), erschöpft | `gateway_budget_alerts_total{level="exhausted"}` | S2 | RB-11 | 429 `RATE_LIMITED` für den Mandanten |
| A7 | Anbieter gestört | `gateway_provider_circuit_open` = 1, `gateway_provider_requests_total{outcome}` timeout/error | S2 bei Totalausfall, sonst S3 | RB-02 | 502/504, kein automatischer Wechsel zu anderem Anbieter |
| A8 | Verfügbarkeit von aussen | synthetische Transaktion schlägt zweimal fehl | S2 | RB-08 bei Zusammenhang mit Auslieferung, sonst RB-07 oder RB-03 nach Diagnose | – |
| A9 | Backup verspätet oder Restore-Test fehlgeschlagen | Backup-Alter > 13 h (S3), > 20 h (S2) | S3/S2 | RB-07 | – |
| A10 | Zertifikat | Zertifikatsablauf < 14 Tage (S3), abgelaufen (S2) | S3/S2 | RB-05 | TLS-Verbindungen schlagen fehl, kein unverschlüsselter Betrieb |
| A11 | Überwachung ausgefallen | Totmann-Alarm der externen Gegenstelle | S2 | RB-00 (dieses Runbook, Schritt 4.5) | Schutz unverändert, nur Sichtbarkeit fehlt |
| A12 | Kapazität | DB-Pool gesättigt, Inferenz-Warteschlange voll, Platte > 80 % | S3 | RB-03 (Inferenz), RB-07 (Datenbank) | Zeitlimits und bounded queue sperren statt durchzulassen |
| A13 | Fehlgeschlagener Smoke-Test oder Fehler nach Auslieferung | Pipeline-Stufe Smoke, Anstieg `status_class="5xx"` nach Deploy | S2 | RB-08 | automatischer Rollback bei Smoke-Fehler (Infrastrukturplanung S12) |
| M1 | Kundenmeldung «Daten sind abgeflossen» oder Hinweis Dritter | Kontaktkanal Incident | S1 | RB-01 | – |
| M2 | Hinweis auf offengelegten Schlüssel | Kontaktkanal Incident, Secret-Scan | S1 | RB-04 | – |
| M3 | Kunde sieht fremde Metadaten | Kontaktkanal Incident | S1 | RB-06 | – |
| M4 | Beschwerde über Fehlalarm / verpasste Erkennung | Kontaktkanal Support | S4 / S1 bei Versand | RB-12 / RB-01 | – |
| M5 | Löschbegehren oder Kündigung | Kontaktkanal Support, Vertrag | S4 | RB-09 | – |
| M6 | Geplanter Modellwechsel | Änderungsantrag | S4 | RB-10 | Umschaltung erst nach Evaluationsschranke |
| M7 | Missbrauchsverdacht, Austesten der Vorschau | Rate-Limit-Zähler, Kundenmeldung | S2 | RB-11 | Rate-Limit greift |
| M8 | Canary-Fund in Log, Datenbank, Backup oder Browser-Speicher | Canary-Tests T08/T19 | S1 | RB-01 | – |
| M9 | Anbieter meldet Vorfall in seiner Verarbeitung; Policy-Lockerung ohne zweite Freigabe in `admin_events` | Providervertrag, Audit | S1 | RB-01 | – |

Schwellenwerte sind Startwerte aus der Infrastrukturplanung Abschnitt 11.4 (ANNAHME) und werden im Pilot kalibriert.

## 2. Sofortmassnahmen

### 2.1 Ablauf für jedes Ereignis

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 2.1.1 | Betriebsverantwortlicher | Alarm oder Meldung bestätigen (quittieren), Ereignisprotokoll nach Abschnitt 6.2 anlegen, Ereignis-Nr. vergeben | S1 ≤ 15 min, S2 ≤ 30 min ab Zustellung in Bürozeiten |
| 2.1.2 | Betriebsverantwortlicher | Stufe nach Tabelle 1.2 festlegen und mit Begründung protokollieren; bei S1 bestätigt der Owner LeLu KLG die Einstufung nachträglich (RB-01 G1), die Sofortmassnahmen warten nicht darauf | im selben Schritt |
| 2.1.3 | Betriebsverantwortlicher | prüfen, ob das System bereits sperrt (Spalte «Was das System selbst tut» in 1.3); Ergebnis protokollieren | ≤ 10 min nach 2.1.2 |
| 2.1.4 | Betriebsverantwortlicher | bei S1: Owner LeLu KLG über den Kanal `<kanal-incident-intern>` informieren, Inhalt nur Ereignis-Nr., Stufe, Alarmname, betroffene Route | ≤ 30 min nach Einstufung |
| 2.1.5 | Betriebsverantwortlicher | bei S1, wenn das System nicht selbst sperrt: betroffene Route deaktivieren oder Mandant sperren (Ausführung in RB-01, RB-04 oder RB-06) | ≤ 30 min nach Einstufung |
| 2.1.6 | Betriebsverantwortlicher | Metadaten sichern: Zeitfenster der betroffenen `request_events` und Metrik-Schnappschuss exportieren, Ablage im privaten Betriebsbereich | S1 ≤ 1 h, S2 ≤ 4 h |
| 2.1.7 | Betriebsverantwortlicher | zuständiges Runbook aus Tabelle 1.3 öffnen und dort weiterarbeiten | sofort nach 2.1.6 |

### 2.2 Ausserhalb der Bürozeiten

1. Das System schützt ohne menschliche Reaktion: Bei A1, A2, A3 und A4 gehen keine ungeprüften Daten hinaus. Diese Alarme werden zugestellt, ihre Bearbeitung richtet sich nach dem Bereitschaftsmodell (Abschnitt 5.1).
2. Der Tenant owner kann jederzeit selbst handeln, ohne LeLu KLG zu erreichen: Gateway-API-Schlüssel widerrufen und Anbieter-Verbindung deaktivieren (Control Plane, Master v0.2 §06 `DELETE /api/v1/keys/{id}`, `provider-configs`). Diese Möglichkeit wird im Pilotvertrag und beim Onboarding genannt.
3. Meldungen über den Kontaktkanal ausserhalb der Bürozeiten erhalten eine automatische Eingangsbestätigung mit dem Hinweis auf die Selbsthilfe nach Punkt 2 und auf die nächste Bearbeitungszeit.
4. Bei S1 nach Option A beginnt die Bearbeitung am nächsten Arbeitstag um 08:00 mit Schritt 2.1.1; das Zeitziel läuft ab diesem Zeitpunkt. Die verstrichene Zeit wird im Ereignisprotokoll ausgewiesen, nicht verschwiegen.

## 3. Diagnose ohne Rohtext

Diese Regel gilt für RB-00 bis RB-12 ohne Ausnahme.

### 3.1 Erlaubte Quellen

| Quelle | Erlaubter Inhalt | Bezug |
|---|---|---|
| Audit (`request_events`, `admin_events`) | `request_id`, `tenant_id`, pseudonymer `actor_id` (`actor_ref`), Zeit, `policy_version`, `action`/`decision`, Kategorienzählung, `route`, `status`, `latency`, Tokens/Kosten sofern vorhanden, `reason_code` aus geschlossener Liste | Master v0.2 §04 Audit und Fehler; docs/design/observability/audit-ereignisse.md |
| Technische Metriken | RPS, Blockrate, Detector-Timeouts, Providerstatus, p95, DB-Pool, Budget, Auditfehler, Egress-Ablehnungen, Backup-Alter, Zertifikatsablauf, nur mit erlaubten Labels | Master v0.2 §08 Beobachtbarkeit; Infrastrukturplanung 11.2 |
| Betriebslogs | Felder der Log-Allowlist: `request_id`, höchstens `tenant_id` als UUID, Routen-Template, Statusklasse | Infrastrukturplanung 11.3 |
| Konfiguration und Versionen | Policy-Version und Digest, Modell- und Runtime-Digest, Image-Digests, Zertifikatsdaten, Allowlist des Egress-Proxys | Master v0.2 §03, §08 |
| Kundenangaben | `request_id`, Zeitpunkt, Route, sichtbare Fehlermeldung mit Fehlercode | Master v0.2 §06 Fehlervertrag |
| Nachstellung | ausschliesslich synthetische Texte (Domains `example.test` u. ä.) in Staging oder über die Vorschau | Master v0.2 §10 Testdaten |

### 3.2 Verbote

1. Verboten ist, Rohtexte, Treffertexte, Prompt-Hashes oder Modellantworten zu erheben, anzufordern, aufzuzeichnen oder nachträglich zu sammeln (Master v0.2 §04 Incident Response: «Keine Rohtexte für Forensik nachträglich sammeln»).
2. Verboten ist, zur Diagnose Body-Logging, Debug-Level, Paketmitschnitte, Speicherabbilder oder Core-Dumps einzuschalten. Ausnahme nur über ein protokolliertes Break-Glass-Verfahren, das noch nicht festgelegt ist (OP-05); bis dahin gilt das Verbot ohne Ausnahme.
3. Verboten ist, Kunden um Beispieltexte, Screenshots mit Inhalt oder weitergeleitete Prompts zu bitten. Erfragt werden nur `request_id`, Zeit und Fehlercode. Schickt ein Kunde trotzdem Inhalte, werden sie nicht weiterverwendet, gelöscht und die Löschung wird protokolliert.
4. Ereignisprotokoll, Tickets, Chat und E-Mails enthalten keine Inhalte, keine Mandantennamen in Alarmtexten und keine Schlüssel oder Schlüsselteile.

### 3.3 Diagnoseschritte

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 3.3.1 | Betriebsverantwortlicher | Zeitfenster bestimmen: erster Alarm, letzter guter Messwert, Auslieferungen und Konfigurationsänderungen im Fenster (`admin_events`, `gateway_build_info`) | S1 ≤ 1 h, S2 ≤ 2 h |
| 3.3.2 | Betriebsverantwortlicher | Umfang bestimmen: betroffene `tenant_id`, Routen und Anzahl `request_id` je `status` im Fenster | S1 ≤ 2 h, S2 ≤ 4 h |
| 3.3.3 | Security Engineer | bei S1: Empfänger bestimmen, nur über Route, Egress-Ziel (Host aus Proxy-Ablehnung) und `egress_authorized`-Ereignisse | ≤ 4 h nach Einstufung in Bürozeiten |
| 3.3.4 | Betriebsverantwortlicher | Ergebnis im Ereignisprotokoll festhalten: Zahlen und IDs, keine Inhalte | fortlaufend |

## 4. Behebung

Die fachliche Behebung erfolgt im zuständigen Runbook. RB-00 regelt nur die Übergaben und die Fälle ohne eigenes Runbook.

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 4.1 | Betriebsverantwortlicher | Behebung nach dem zuständigen Runbook ausführen; jede Massnahme mit Zeit im Ereignisprotokoll | gemäss Runbook |
| 4.2 | Owner LeLu KLG | nach S1: Wiederanlauf freigeben, erst wenn Fix dokumentiert und mit synthetischem Test geprüft ist (Master v0.2 §04 «Wiederanlauf nur mit Freigabe und dokumentiertem Fix») | Entscheid ≤ 1 Arbeitstag nach Fix |
| 4.3 | Betriebsverantwortlicher | nach S2 und S3: Wiederanlauf selbst freigeben, wenn Smoke-Test mit synthetischem Text grün ist; Owner informieren | ≤ 30 min nach grünem Smoke-Test |
| 4.4 | Betriebsverantwortlicher | Auditfehler ohne Datenbank-Ursache (A2/A3), solange kein eigenes Runbook besteht: externe Route gesperrt lassen, Schreibrolle, Speicherplatz und Verbindung des Audit-Pools prüfen, verwaiste `egress_authorized` ohne `completed` zählen; Wiederanlauf erst, wenn `stage="start"` und `stage="end"` fehlerfrei sind | Prüfung ≤ 2 h in Bürozeiten |
| 4.5 | Betriebsverantwortlicher | Überwachung ausgefallen (A11): Erreichbarkeit der Management-Zone und der Alarmzustellung prüfen, Totmann-Gegenstelle bestätigen, danach Testalarm auslösen und Zustellung bestätigen | ≤ 4 h in Bürozeiten |
| 4.6 | Betriebsverantwortlicher | Ist die Behebung nach 4 h (S2) nicht absehbar: an Owner LeLu KLG eskalieren mit Optionen (warten, Route dauerhaft deaktivieren, Mandanten informieren) | 4 h nach Einstufung |

```mermaid
flowchart LR
  A[Alarm oder Meldung] --> B[Betriebsverantwortlicher: quittieren, einstufen]
  B -->|S1| C[Owner LeLu KLG informieren ≤ 30 min]
  C --> D[Security Engineer beiziehen]
  B -->|S2| E[Runbook ausführen]
  E -->|nach 4 h offen| C
  B -->|S3/S4| F[Ticket, Wochenbericht]
  D --> G[Tenant owner informieren]
  G --> H[Datenschutzverantwortliche des Kunden bewertet Meldepflicht]
```

## 5. Kommunikation

### 5.1 Bereitschaftsmodell

| Option | Beschreibung | Wirkung bei S1 ausserhalb Bürozeiten | Aufwand und Risiko |
|---|---|---|---|
| A Nur Bürozeiten mit automatischer Sperre | Alarme werden zugestellt, bearbeitet wird in den Bürozeiten. Schutz durch fail closed und Selbsthilfe des Tenant owner (2.2). | Bearbeitung ab nächstem Arbeitstag 08:00; bis dahin bleibt die betroffene Funktion gesperrt | kein Bereitschaftsaufwand; längere Sperrdauer; Verfügbarkeitsziel 99.5 % kann durch einen einzigen Ausfall verfehlt werden (Infrastrukturplanung E-06) |
| B Bürozeiten plus Rufbereitschaft einer Person für S1 | wie A; zusätzlich werden S1-Alarme (A4, M1–M3) ausserhalb der Bürozeiten an eine Person zugestellt, Wechsel wöchentlich zwischen Betriebsverantwortlicher und Owner LeLu KLG | Reaktion nach bestem Bemühen, Ziel ≤ 2 h (Annahme), nur Schritte 2.1.1–2.1.6 | Belastung von zwei Personen; Ferien und Krankheit nicht abgedeckt; keine Zusage möglich |
| C Rund um die Uhr mit externem Dienstleister | externer Bereitschaftsdienst nimmt Alarme an und führt Sofortmassnahmen aus | Reaktion nach Vertrag | Unterauftragsbearbeiter mit Zugang zur Betriebsumgebung (§09), Kosten, Einarbeitung; für den Pilot unverhältnismässig |

**Empfehlung:** Option A als vertragliche Regel für den Pilot (Supportzeiten = Bürozeiten, im Vertrag so benannt), ergänzt um Option B intern für S1 nach bestem Bemühen, ohne vertragliche Zusage. Begründung: Der Schutz hängt nicht von der Reaktionszeit ab (fail closed); S1-Fälle sind die einzigen, bei denen eine frühe Information der Kunden einen Unterschied macht. Entscheid durch Owner LeLu KLG (OP-01).

### 5.2 Kontaktplan (nur Rollen und Platzhalter)

| Kanal | Zweck | Erreichbarkeit | Platzhalter |
|---|---|---|---|
| Kontaktkanal Incident (extern) | Meldungen von Kunden zu S1-Verdacht | Eingang rund um die Uhr, Bearbeitung nach 5.1 | `<kanal-incident-extern>` |
| Kontaktkanal Support (extern) | S3/S4, Beschwerden, Löschbegehren | Bürozeiten | `<kanal-support>` |
| Interner Incident-Kanal | Abstimmung Betriebsverantwortlicher, Owner, Security Engineer | gemäss 5.1 | `<kanal-incident-intern>` |
| Alarmzustellung | technische Alarme, nur Alarmname, Umgebung, Zähler | rund um die Uhr zugestellt | `<alarmdienst>` (Infrastrukturplanung E-08) |
| Kundenkontakt je Mandant | Tenant owner und Datenschutzverantwortliche des Kunden | gemäss Kunde | im Vertrag hinterlegt, nicht im Repository |

Personen, Telefonnummern und Adressen stehen nur im privaten Betriebsbereich und werden vor dem Pilot geprüft (Release Gate RG-08).

### 5.3 Wer informiert wen wann

| Nr. | Stufe | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|---|
| 5.3.1 | S1 | Betriebsverantwortlicher | Owner LeLu KLG informieren | ≤ 30 min nach Einstufung |
| 5.3.2 | S1 | Owner LeLu KLG | Security Engineer beiziehen | ≤ 1 h nach Einstufung |
| 5.3.3 | S1 | Owner LeLu KLG | Tenant owner der betroffenen Mandanten informieren: was bekannt ist, was gesperrt wurde, was der Kunde tun kann, nächste Mitteilung | unverzüglich gemäss Vertrag; Arbeitsziel ≤ 24 h nach Einstufung |
| 5.3.4 | S1 | Tenant owner | Datenschutzverantwortliche des Kunden informieren | Sache des Kunden |
| 5.3.5 | S1 | Datenschutzverantwortliche des Kunden | Meldepflichten des Kunden bewerten | Sache des Kunden |
| 5.3.6 | S2 | Betriebsverantwortlicher | Statusmitteilung an betroffene Tenant owner, danach bei jeder Änderung und bei Behebung | ≤ 2 h in Bürozeiten |
| 5.3.7 | S3/S4 | Betriebsverantwortlicher | Kunde nur bei eigener Betroffenheit, sonst Wochenbericht an Owner LeLu KLG | wöchentlich |

Meldepflichten (Sachstand nach Master v0.2 §09, **rechtliche Prüfung erforderlich**): LeLu KLG ist typischerweise Auftragsbearbeiter und informiert den Verantwortlichen so rasch als möglich über Datensicherheitsverletzungen (DSG Art. 24). Der Kunde als Verantwortlicher beurteilt eine Meldung an den EDÖB, insbesondere bei voraussichtlich hohem Risiko. Soweit die DSGVO anwendbar ist, meldet der Verantwortliche grundsätzlich unverzüglich und möglichst binnen 72 Stunden (Art. 33). LeLu KLG trifft diese Bewertung nicht für den Kunden.

Inhalt jeder Kundenmitteilung: was passiert ist, welche Funktion gesperrt ist, was der Kunde jetzt tun kann, wann die nächste Mitteilung folgt. Keine Inhalte, keine Vermutungen über Ursachen ohne Befund, keine Aussagen wie «keine Daten betroffen» ohne Diagnose nach Abschnitt 3.

## 6. Nachbereitung

### 6.1 Schritte

| Nr. | Rolle | Handlung | Zeitziel (Annahme) |
|---|---|---|---|
| 6.1.1 | Betriebsverantwortlicher | Ereignisprotokoll abschliessen: Ende, Dauer, Stufe, betroffene Mandanten (Anzahl), Massnahmen | S1/S2 ≤ 2 Arbeitstage nach Behebung |
| 6.1.2 | Betriebsverantwortlicher, Owner LeLu KLG | Nachbesprechung ohne Schuldzuweisung: Ursache, Wirkung der Sperre, Zeitziele erreicht oder nicht | S1 ≤ 5 Arbeitstage, S2 ≤ 10 Arbeitstage |
| 6.1.3 | Betriebsverantwortlicher | Folgemassnahmen als Backlog-Tickets anlegen; Runbook und Schwellenwerte anpassen, falls sie nicht gepasst haben | ≤ 5 Arbeitstage nach Nachbesprechung |
| 6.1.4 | Owner LeLu KLG | bei S1: Abschlussmitteilung an Tenant owner | ≤ 10 Arbeitstage nach Behebung |
| 6.1.5 | Betriebsverantwortlicher | vor dem Pilot und danach vierteljährlich: Testalarm über `<alarmdienst>` zustellen und Erreichbarkeit aller Kanäle aus 5.2 prüfen, Ergebnis protokollieren (Release Gate RG-08) | vierteljährlich |
| 6.1.6 | Betriebsverantwortlicher | Verzeichnis [README.md](README.md) und Tabelle 1.3 nachführen, wenn ein Runbook oder Alarm hinzukommt | bei jeder Änderung |

### 6.2 Vorlage Ereignisprotokoll

Das Protokoll enthält nur Zeiten, Rollen, Metadaten und Entscheidungen. Es gibt bewusst kein Feld für Inhalte. Ablage im privaten Betriebsbereich, nicht im Repository.

Kopf:

| Feld | Wert |
|---|---|
| Ereignis-Nr. | `<JJJJ-MM-TT-nn>` |
| Schweregrad | S1 / S2 / S3 / S4 (mit Änderungen und Begründung) |
| Runbook | RB-nn |
| Auslöser | Alarm A1–A13 oder Meldung M1–M9 aus Tabelle 1.3 |
| Betroffene Mandanten | Anzahl und `tenant_id` (UUID) |
| Betroffene Anfragen | Anzahl, `request_id` nur soweit für Diagnose nötig |
| Beginn / Ende (UTC) | `<zeit>` / `<zeit>` |

Verlauf:

| Zeit (UTC) | Rolle | Beobachtung | Massnahme | Entscheidung |
|---|---|---|---|---|
| 2026-12-14T09:12Z | Betriebsverantwortlicher | A1: `outcome="timeout"` 38 % über 5 min | Alarm quittiert, Stufe S2 | RB-03 ausführen |
| 2026-12-14T09:20Z | Betriebsverantwortlicher | 503 `PRIVACY_UNAVAILABLE` für alle Routen, kein Egress | Statusmitteilung an Tenant owner | keine Eskalation, Prüfung nach 4 h |

Ausfüllregeln: «Beobachtung» enthält nur Metrikwerte, Statuscodes, Zählungen und IDs. «Massnahme» und «Entscheidung» nennen Handlung und Rolle. Inhalte, Zitate aus Anfragen oder Antworten, Mandantennamen und Schlüsselteile sind unzulässig.

## Offene Punkte

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Bereitschaftsmodell und Supportzeiten (Infrastrukturplanung E-06) | A, B oder C aus 5.1 | A vertraglich, B intern für S1 nach bestem Bemühen; Entscheid Owner LeLu KLG vor Pilot |
| OP-02 | Stellvertretung bei gleichzeitiger Abwesenheit beider Personen (Ferien, Krankheit) | (a) angekündigte Abwesenheit, Option A gilt, Tenant owner vorab informiert; (b) externe Vertretung | (a) für den Pilot |
| OP-03 | Rolle Security Engineer ist bei LeLu KLG nicht besetzt | (a) externe Fachperson mit Rahmenvereinbarung; (b) Owner übernimmt mit Checkliste | (a), Vereinbarung vor Pilot |
| OP-04 | Kein eigenes Runbook für Auditfehler (T14) und für den ersten Tag eines Pilotkunden | (a) RB-13 und RB-14 ergänzen; (b) bei Abschnitt 4.4 belassen | (a) in einer Folgerunde |
| OP-05 | Break-Glass-Verfahren für Diagnose fehlt (Infrastrukturplanung RB-12 alt) | (a) eigenes Runbook mit Vier-Augen und Protokoll; (b) dauerhaftes Verbot | (b) bis zum Entscheid; Rohtextverbot gilt unabhängig davon |
| OP-06 | Nummerierung RB-01 bis RB-14 in der Infrastrukturplanung Abschnitt 13 weicht von diesem Verzeichnis ab | Änderungsvorschlag: Infrastrukturplanung auf das Verzeichnis in [README.md](README.md) umstellen | Abgleich durch den Integrator |
| OP-07 | Alle Zeitziele und Schwellenwerte sind Annahmen | im Pilot messen und kalibrieren | Überprüfung nach den ersten drei Monaten Pilot |
