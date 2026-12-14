# RB-03 Klassifikator ausgefallen oder langsam

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Verarbeitungsstrategie und Fail closed, §04 Audit und Fehler, §06 Fehlervertrag, §08 Local AI Deployment, Beobachtbarkeit und Betrieb, Initiale technische Ziele, §10 T03, T16, T18 · Runbook-ID: RB-03

Grundlagen im Repository: [lokale-ki-architektur.md](../architecture/lokale-ki-architektur.md) Abschnitte 9, 12 und 14, [skalierbarkeit-und-kapazitaet.md](../architecture/skalierbarkeit-und-kapazitaet.md) Abschnitte 6, 7 und 10, [audit-ereignisse.md](../design/observability/audit-ereignisse.md) Abschnitt 4, [api-vertrag.md](../architecture/api-vertrag.md) Abschnitte 6.2, 6.5 und 6.8, [rb-00-eskalation-und-bereitschaft.md](rb-00-eskalation-und-bereitschaft.md) (Einstieg, Schweregrade, Bereitschaft), [rb-01-datenschutzvorfall.md](rb-01-datenschutzvorfall.md).

Geltungsbereich: Der lokale Inferenzdienst für die Klassifikation antwortet nicht, ist zu langsam, gerät in Speichernot oder liefert ungültige Resultate. Gilt für Pilotbetrieb (Managed SaaS und Single-Tenant). Im Demo D1 (Ollama, ein Prozess, nur synthetische Daten) dient das Runbook als Übung, ohne Kundeninformation.

Ausgangslage, die dieses Runbook nicht ändert: Fällt der Klassifikator aus, sperrt das Gateway jede betroffene Anfrage mit `503 PRIVACY_UNAVAILABLE`. Es gibt keine externe Ausweichroute und keine Fail-open-Option (Master v0.2 §03 Fail closed, §08). Die Sicherheit hängt also nicht an einer menschlichen Reaktion. Dieses Runbook stellt die **Verfügbarkeit** wieder her, ohne Regeln aufzuweichen.

**Grundregeln (gelten in jedem Schritt)**

| Nr. | Regel |
|---|---|
| G1 | Eine Person führt: der Betriebsverantwortliche. Der Owner LeLu KLG entscheidet über Kundeninformation, Rollback auf eine frühere freigegebene Modellkombination und Mandantensperren. Ein Bereitschaftsteam ist nicht vorausgesetzt. |
| G2 | Das Gateway bleibt während der ganzen Störung im Zustand «sperren». Kein Schritt dieses Runbooks öffnet einen Weg an der Klassifikation vorbei. |
| G3 | Zeitziele sind Vorschläge (Annahme) und keine Zusage an Kunden. Zeitpunkt T+0 ist der erste Alarm oder die erste Kundenmeldung, ausserhalb der Bürozeiten der Arbeitsbeginn (Abschnitt 2, RB-00 2.2). |
| G4 | Jeder Schritt wird mit UTC-Zeitstempel im Ereignisprotokoll festgehalten (Vorlage RB-00 Abschnitt 6.2), nur Metadaten. |
| G5 | Deutet die Diagnose auf einen möglichen Abfluss hin (z. B. mehr `egress_authorized` als erfolgreich abgeschlossene Klassifikationen, oder `egress_authorized` bei rotem Readiness und offenem Circuit Breaker), wird sofort RB-01 gestartet; RB-03 ruht bis zur Einstufung. |

**Verbotsliste (abschliessend für diese Störung, keine Ausnahme mit Zeitdruck)**

| Nr. | Verboten | Grund |
|---|---|---|
| V1 | Klassifikation umgehen: Anfragen nur mit Regeln, ohne Modell, oder «vorläufig» durchlassen; Dry-run oder Preview als Ersatzroute nutzen | §02 Request Lifecycle Schritt 4, §03 Policy-Format «Dry-run nie als externe Bypass-Route» |
| V2 | Klassifikator im laufenden Betrieb abschalten oder auf die Namensheuristik des Demo D1 umschalten, um wieder Antworten zu erhalten | verringert die Erkennung; das ist eine Lockerung |
| V3 | Schwellen, Policies, `uncertain: block`, `unknown_content`, Kategorien oder das Plattform-Minimum lockern; Validierung des Modellresultats lockern; Ergebnis wiederholt anfragen, bis es validiert | §03, lokale-ki-architektur.md Abschnitt 9 Retry-Politik, §10 «nicht einfach Schwellen lockern» |
| V4 | Externen Klassifikationsdienst oder einen Cloud-Dienst für die Klassifikation einbinden, auch nicht kurzfristig | §02 «Keine Cloud-Klassifizierung», §03 «niemals an eine externe API» |
| V5 | Modell automatisch oder zur Laufzeit herunterladen (`pull`), anderes Tag oder anderen Digest laden, Modell ohne Freigabe wechseln | §03 Detector-Port, §08 Local AI Deployment |
| V6 | Inhaltsprotokolle zur Fehlersuche einschalten: Debug-Logs, Prompt-Logs, Request-Logs der Runtime, Slot-Speicherung, Speicherabbilder (Core Dumps) von Gateway oder Inferenzdienst | §04 Audit und Fehler, §08, lokale-ki-architektur.md Abschnitt 12 |
| V7 | Rohtexte, Treffertexte, Zitate, Prompt-Hashes oder Modellantworten erheben, aus Kundensystemen anfordern oder nachträglich sammeln | §04 Audit und Fehler, §04 Incident Response |
| V8 | Kontextlänge, Ausgabelimit, Chunking, Systemprompt oder Schema ad hoc ändern | verändert die Prüfung; nur über freigegebenes Manifest (Behebung 4.7) |
| V9 | Timeout oder Warteschlangen-Deadline so weit erhöhen, dass Anfragen länger als die vereinbarte Gesamtfrist warten | verschiebt Überlast nur; Wartende reissen trotzdem ihre Frist |

Zulässig, weil nur Kapazität und nicht Erkennung betroffen: Neustart mit identischem gepinnten Digest, Senken der Parallelität (Slots), Senken der Mandanten-Parallelitätsgrenzen, Sperren einzelner Gateway-API-Keys oder Mandanten, Rollback auf eine früher freigegebene und im Manifest geführte Kombination.

## 1. Auslöser

Einstieg über RB-00: Dessen Alarme A1 (Ausfall Privacy Engine) und A12 (Inferenz-Warteschlange voll) führen hierher. Schweregrad nach RB-00 Abschnitt 1.2: S2, sobald Anfragen gesperrt werden (A1, A3, A5 bis A9); S3 bei reiner Kapazitätswarnung ohne Sperre (A2, A4 ohne Ablehnungen); S1 und RB-01 bei Hinweis auf Abfluss (G5).

Ein Signal genügt. Schwellen sind **Annahmen** (nicht gemessen) und werden nach dem Modellbenchmark und acht Wochen Pilotbetrieb überprüft (skalierbarkeit-und-kapazitaet.md Abschnitt 13, Punkt 8).

| Nr. | Signal (Metrik aus §08 Beobachtbarkeit, nur Metadaten) | Schwelle (Annahme) | Quelle |
|---|---|---|---|
| A1 | Detector-Timeouts: Anteil `reason_code=detector_timeout` an allen Anfragen | > 2 % über 5 min | §08, audit-ereignisse.md Abschnitt 4 |
| A2 | p95 der Klassifikationsdauer (Stufe Detektion, 2-KiB-Klasse) | > 5 s über 10 min (Ziel aus §08 «zu messen», kein SLO) | §08 Initiale technische Ziele |
| A3 | Rate `503 PRIVACY_UNAVAILABLE` an allen Data-Plane-Antworten | > 5 % über 5 min, oder > 0 bei gleichzeitig 0 erfolgreichen Anfragen über 2 min | §06, §08 |
| A4 | Warteschlangenlänge: Rückstand in GPU-Sekunden | > 80 % von `Q_max` über 5 min, oder Ablehnungen mit Grund «Frist» > 1 % | skalierbarkeit-und-kapazitaet.md 6.2, 10.3 |
| A5 | Readiness des Inferenzdienstes rot (`/health/ready`), auch durch `ModelPinMismatch` | 2 aufeinanderfolgende Prüfungen | lokale-ki-architektur.md Abschnitt 9 |
| A6 | Circuit Breaker vor dem Klassifikator geöffnet | einmal | lokale-ki-architektur.md Abschnitt 9 |
| A7 | Neustarts des Inferenzcontainers oder Fehler `ClassifierResourceExhausted` (OOM, Runner-Absturz) | ≥ 1 in 15 min | lokale-ki-architektur.md Abschnitt 9 |
| A8 | Anteil `reason_code=detector_invalid_result` bzw. Fehlercodes `InvalidModelOutput`, `UnresolvableSpan`, `IncompleteCoverage` | > 2 % über 15 min oder sprunghafter Anstieg nach Deploy | §03, audit-ereignisse.md Abschnitt 4 |
| A9 | Meldung eines Tenant owner: gehäufte Fehlermeldungen «Prüfung nicht verfügbar» | eine Meldung | Kundenkanal |

Hinweis zur Zuordnung: Nach lokale-ki-architektur.md Abschnitt 9 enden ungültige Modellresultate als nicht wiederholbare Sperre (`403 POLICY_BLOCKED`, Grund `NOT_ANALYZABLE`), nach audit-ereignisse.md Abschnitt 4 als `privacy_unavailable` mit `detector_invalid_result`. A8 beobachtet deshalb beide Signale, bis der Widerspruch geklärt ist (OP-4).

Nicht Auslöser dieses Runbooks: einzelne Sperren wegen Überlänge oder nicht unterstützter Sprache (`InputNotAnalyzable`), Ausfall eines KI-Anbieters, Ausfall des Ausgabefilters aus anderer Ursache.

Randfall Ausgabeprüfung: Die Antwortprüfung nutzt denselben Inferenzdienst (skalierbarkeit-und-kapazitaet.md 4.6). Fällt er aus, enden Anfragen, die vor dem Ausfall freigegeben wurden, als `blocked_output` mit `output_filter_failed` (503 mit `provider_dispatched: true`, api-vertrag.md 6.5). Sie gehören zu dieser Störung: Der Versand an den Anbieter ist erfolgt und kostet, die Antwort wird zurückgehalten. Das ist kein Abfluss und kein Grund für RB-01; die Anzahl wird in 2.3 und 6.1 als Zählwert festgehalten.

## 2. Sofortmassnahmen (erste 15 Minuten)

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 2.1 | Betriebsverantwortlicher | Ereignisprotokoll beginnen: Auslöser-Nr. A1 bis A9, Zeitpunkt, Werte der Metriken zum Zeitpunkt des Alarms. Keine Inhalte. | T+5 min |
| 2.2 | Betriebsverantwortlicher | Fail closed bestätigen: Metrik «Egress-Verbindungen je Ziel» und `request_events` mit `event_type=egress_authorized` seit T+0 prüfen. Erwartet: Die Zahl der `egress_authorized` seit T+0 übersteigt nicht die Zahl erfolgreich abgeschlossener Klassifikationen (Metrik Detektor-Ergebnis `ok`); bei Totalausfall (Readiness rot oder Circuit Breaker offen) ist sie 0, neue Anfragen enden mit 503. Abweichung: RB-01 starten (G5). | T+10 min |
| 2.3 | Betriebsverantwortlicher | Ausmass festhalten: Rate 503 gesamt, Anzahl betroffener Mandanten (Zählung unterschiedlicher `tenant_id` mit `status=privacy_unavailable`, ohne Namen), betroffene Routen, Anzahl `blocked_output` mit `output_filter_failed` (Randfall in Abschnitt 1). Schweregrad nach RB-00 ins Protokoll. | T+10 min |
| 2.4 | Betriebsverantwortlicher | Bei geöffnetem Circuit Breaker: nicht manuell schliessen. Er schliesst nach erfolgreicher Halboffen-Prüfung selbst; manuelles Schliessen füllt die Warteschlange erneut. | T+10 min |
| 2.5 | Betriebsverantwortlicher | Entscheid Kommunikation: Liegt A3 seit mehr als 15 min vor oder ist eine Behebung über 30 min absehbar, Störungsmeldung nach Abschnitt 5 auslösen. | T+15 min |
| 2.6 | Betriebsverantwortlicher | Owner LeLu KLG über den vereinbarten Kanal informieren: Auslöser, Ausmass, erwartete Dauer. | T+15 min |

Ausserhalb der Bürozeiten (RB-00 1.2: Mo bis Fr 08:00 bis 17:00 Europe/Zurich, Annahme): Das Gateway sperrt ohne menschliches Zutun. Nach der Empfehlung in RB-00 5.1 (Option A) beginnt die Bearbeitung einer S2-Störung am nächsten Arbeitstag mit 2.1; T+0 ist dann der Arbeitsbeginn, die verstrichene Zeit wird im Protokoll ausgewiesen. Die interne Rufbereitschaft (Option B) deckt nur S1. Ob Kunden nachts eine automatische Störungsmeldung erhalten, ist offen (OP-2).

## 3. Diagnose ohne Rohtext

### Zulässige Datenquellen (abschliessend)

| Quelle | Zulässige Felder bzw. Werte |
|---|---|
| `request_events` (Audit-Allowlist §04, Felder verfeinert in audit-ereignisse.md Abschnitte 3 und 4) | `request_id`, `tenant_id`, `actor_ref` (nicht aufgelöst), `created_at`, `event_type`, `status`, `reason_code`, `policy_version`, `route_id`, `latency_ms`, `engine_release` |
| Technische Metriken §08 | RPS, Blockrate, Detector-Timeouts, p95 je Stufe, Antwortcodes, Rückstand und Wartezeit der Warteschlange, Ablehnungen nach Grund, Zustand Circuit Breaker |
| Inferenzdienst, nur technisch | Readiness, Container-Status und Neustartzähler, Exit-Code, VRAM/RAM-Spitze, GPU-Auslastung und Temperatur, belegte Slots, Laufzeit- und Modell-Digest, Fehlercodes des Adapters (`ClassifierUnavailable`, `ClassifierOverloaded`, `ClassifierTimeout`, `ClassifierResourceExhausted`, `ModelPinMismatch`, `InvalidModelOutput`, `UnresolvableSpan`, `IncompleteCoverage`) |
| Konfiguration (technische Betriebsmetadaten §08, ohne Inhalte) | Freigabemanifest (Modell-, Image-Digest, Prompt-, Schema-Version, Slots, Kontext), Deploy-Historie, `admin_events` |
| Synthetische Prüfung | Preview-Anfrage mit den Prüftexten aus 4.10 |

Nicht zulässig: alles aus V6 und V7. Fehlermeldungen der Runtime werden nur als Code und Länge übernommen, nicht als Text, weil sie Teile der Modellantwort enthalten können ([log-regeln-und-schwaerzungsfilter.md](../design/observability/log-regeln-und-schwaerzungsfilter.md), Q-6). Kunden werden nur nach `request_id`, Uhrzeit und Fehlercode gefragt (Runbook-Verzeichnis, gemeinsame Regel 3).

### Diagnosebaum

```mermaid
flowchart TD
  S["Alarm A1 bis A9"] --> R{"Readiness grün und Prozess läuft?"}
  R -->|"nein, Exit-Code OOM oder Neustarts"| C["Ast C Speichernot"]
  R -->|"nein, sonst"| A["Ast A Dienst nicht erreichbar"]
  R -->|"ja"| M{"ClassifierResourceExhausted oder VRAM am Limit?"}
  M -->|"ja"| C
  M -->|"nein"| Q{"Rückstand über 80 % Q_max oder Ablehnungen 'Frist'?"}
  Q -->|"ja, RPS gestiegen"| E["Ast E Überlast"]
  Q -->|"ja, RPS unverändert"| B
  Q -->|"nein"| T{"detector_timeout oder p95 über Ziel?"}
  T -->|"ja"| B["Ast B Timeout"]
  T -->|"nein"| D{"detector_invalid_result bzw. InvalidModelOutput, UnresolvableSpan?"}
  D -->|"ja"| SF["Ast D Schemafehler / ungültige Spans"]
  D -->|"nein"| X["Fehlalarm prüfen, Schwelle notieren (6.3)"]
```

### Prüfschritte und Behebung je Ast

| Ast | Nr. | Rolle | Prüfschritt | Befund → Behebung (Abschnitt 4) | Zeitziel |
|---|---|---|---|---|---|
| A Dienst nicht erreichbar | 3.A1 | Betriebsverantwortlicher | Container-Status, Exit-Code, Readiness; Fehlercode `ClassifierUnavailable` im Adapter-Zähler | Prozess beendet → 4.1; Prozess läuft, Readiness rot mit `ModelPinMismatch` → 4.2 | T+20 min |
| | 3.A2 | Betriebsverantwortlicher | Interne Netzverbindung Gateway → Inferenzdienst (Port, mTLS bzw. API-Key, Netzregel) ohne Inhalt prüfen, nur Health-Endpunkt | Netzregel oder Zertifikat geändert (laut `admin_events`, Deploy-Historie) → 4.3 | T+25 min |
| B Timeout | 3.B1 | Betriebsverantwortlicher | p95 je Stufe: liegt der Anstieg in der Wartezeit (Warteschlange) oder in der Rechenzeit (Inferenz)? | Wartezeit hoch → Ast E; Rechenzeit hoch → 3.B2 | T+20 min |
| | 3.B2 | Betriebsverantwortlicher | GPU-Auslastung, Temperatur, Taktdrosselung; belegte Slots nach Abbruch (Slot nicht freigegeben, HYP-SCL-05); fremder Prozess auf derselben GPU (z. B. generatives lokales Modell entgegen der Trennung §08) | Drosselung oder fremder Prozess → 4.4; Slots bleiben nach Abbruch belegt → 4.1 (Neustart) und OP-5 | T+30 min |
| | 3.B3 | Betriebsverantwortlicher | Verteilung `latency_ms` nach Textgrösse aus Metrik-Histogramm (keine Einzeltexte) | nur grosse Texte betroffen → Kapazitätsfrage, Ticket 6.3; Behebung über 4.5 | T+30 min |
| C Speichernot (OOM) | 3.C1 | Betriebsverantwortlicher | Exit-Code, Neustartzähler, VRAM- und RAM-Spitze gegen die Planung «Kontext × Slots» (lokale-ki-architektur.md Abschnitt 10) | laufende Slots oder Kontext weichen vom Manifest ab → 4.2; Werte im Manifest, trotzdem OOM → 4.5 | T+20 min |
| | 3.C2 | Betriebsverantwortlicher | Belegt ein zweiter Prozess VRAM? | ja → 4.4 | T+25 min |
| D Schemafehler / ungültige Spans | 3.D1 | Betriebsverantwortlicher | Zeitpunkt des Anstiegs gegen Deploy-Historie und `engine_release`; laufender Modell-, Image-Digest, Prompt- und Schema-Version gegen Manifest | Abweichung vom Manifest → 4.2; Anstieg seit freigegebener neuer Kombination → 4.7 | T+30 min |
| | 3.D2 | Betriebsverantwortlicher | Adapterparameter gegen Manifest: `temperature 0`, Seed, Thinking aus, `num_ctx`, Ausgabelimit, Constrained Decoding aktiv | Abweichung → 4.2 | T+30 min |
| | 3.D3 | Security Engineer (sonst Betriebsverantwortlicher) | Prüftexte aus 4.10 über Preview: Fehler reproduzierbar mit synthetischem Text? | reproduzierbar → 4.7; nicht reproduzierbar, nur bei Kundentexten → Zählung je Fehlercode und Textgrössenklasse dokumentieren; keine Kundentexte anfordern (V7) | T+60 min |
| E Überlast | 3.E1 | Betriebsverantwortlicher | RPS, Rückstand je Klasse, Ablehnungen nach Grund (Quote, Frist, Rückstand), grösster Tenant-Anteil an belegten Slots | Gesamtlast über Kapazität → 4.5; ein Mandant dominiert → 4.6 | T+20 min |
| | 3.E2 | Betriebsverantwortlicher | Wiederholungsmuster: steigt die Anfragerate nach 503 sprunghaft (Retry-Sturm, RISK-SCL-07)? `Retry-After` gesetzt? | Retry-Sturm → 4.6 und Hinweis an Tenant owner (5.4) | T+30 min |

## 4. Behebung

Alle Schritte nennen die Rolle «Betriebsverantwortlicher», sofern nicht anders angegeben. Nach jedem Schritt: Entwarnungsprüfung 4.10 und Kriterien in Abschnitt 5.

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 4.1 | Betriebsverantwortlicher | Inferenzcontainer neu starten, mit identischem Image- und Modell-Digest aus dem Manifest; Modellvolume read-only. Readiness muss Digest, Runtime-, Prompt- und Schema-Version bestätigen. Kein `pull`, kein Tag (V5). Höchstens zwei Neustarts in 30 min; danach 4.8. | T+30 min |
| 4.2 | Betriebsverantwortlicher | Konfiguration auf den Stand des Freigabemanifests zurücksetzen (Digest, Parameter, Slots, Kontext) und neu starten. Unbekannte Abweichung als möglichen Eingriff behandeln: Security Engineer beiziehen; bei Verdacht auf Manipulation RB-01. | T+45 min |
| 4.3 | Betriebsverantwortlicher | Letzte Netz- oder Zertifikatsänderung rückgängig machen (vorheriger freigegebener Stand aus Deploy-Historie). Die Isolation des Inferenznetzes (kein Egress, kein veröffentlichter Port) bleibt dabei bestehen. | T+45 min |
| 4.4 | Betriebsverantwortlicher | Fremden Prozess von der Klassifikator-GPU entfernen bzw. auf seine eigene Hardware verschieben; bei Drosselung Kühlung oder Leistungsgrenze prüfen. | T+60 min |
| 4.5 | Betriebsverantwortlicher | Parallelität (Slots) des Inferenzdienstes und die Gesamtparallelität im Gateway senken, bis kein OOM mehr auftritt und das p95 angenommener Anfragen sinkt. Das erhöht die Zahl der 503 mit `Retry-After`, ändert aber keine Prüfung. Kontext und Ausgabelimit bleiben (V8). Neuer Wert ins Ereignisprotokoll und als Ticket für die Kapazitätsplanung. | T+45 min |
| 4.6 | Betriebsverantwortlicher | Mandanten-Parallelitätsgrenze bzw. Quote für den dominierenden Mandanten senken; bei Retry-Sturm einzelne Gateway-API-Keys vorübergehend sperren. Anfragen über der gesenkten Quote erhalten `429 RATE_LIMITED` mit `Retry-After` (skalierbarkeit-und-kapazitaet.md 6.2), nicht 503. Mandantensperre (`status=suspended`) nur mit Entscheid des Owner LeLu KLG. Tenant owner vorab informieren (5.4). | T+45 min |
| 4.7 | Owner LeLu KLG | Rollback auf die vorherige freigegebene Kombination aus Modell-, Image-Digest, Prompt- und Schema-Version (T20, rollbackfähig), wenn die Störung mit einer neuen Kombination begann. Nur Kombinationen, die im Manifest als freigegeben geführt sind; kein Wechsel auf eine ungeprüfte Kombination. Ausführung durch den Betriebsverantwortlichen; Ablauf und Evaluationsschranke nach RB-10. | T+2 h |
| 4.8 | Betriebsverantwortlicher | Keine Behebung innert 2 h: Gateway bleibt im Zustand «sperren». Owner LeLu KLG entscheidet über Ersatzhardware oder Wiederherstellung des Inferenzhosts aus dem freigegebenen Artefaktlager. Kundeninformation alle 2 h aktualisieren (5.3). | T+2 h |
| 4.9 | Security Engineer (sonst Betriebsverantwortlicher) | Hat die Störung mit einer Codeänderung im Adapter, Validator oder Span-Resolver begonnen: Rückfall nach fehlerhafter Auslieferung über die CI-Pipeline (vorheriges signiertes Image), nicht durch manuelles Patchen auf dem Host (Ablauf nach RB-08). | T+2 h |
| 4.10 | Betriebsverantwortlicher | Synthetische Entwarnungsprüfung über `POST /api/v1/privacy/preview` aus dem internen Prüfmandanten (Annahme, OP-3) mit den Prüftexten unten. Ergebnis: Entscheid, `category_counts`, HTTP-Status, Dauer. | nach jedem Schritt 4.1 bis 4.9, je 5 min |

### Prüftexte für 4.10 (synthetisch)

| ID | Text | Erwartet (Standardpolicy §03) |
|---|---|---|
| RB03-P1 | `Bitte schreibe an Demo Person (demo@example.test).` | HTTP 200, `decision=pseudonymize`, `category_counts` `{"PERSON": 1, "CONTACT": 1}` (Schlüssel = Datenklassen, api-vertrag.md 6.2), `transformed_text` `Bitte schreibe an [PERSON_1] ([EMAIL_1]).` |
| RB03-P2 | `Die AHV-Nummer lautet 756.1234.5678.97.` | HTTP 200, `decision=block`, `category_counts` `{"CH_ID": 1}`, kein `transformed_text` |
| RB03-P3 | `Bitte fasse den Wetterbericht für morgen kurz zusammen.` | HTTP 200, `category_counts` `{}`; `decision=allow`, sofern die Route des Prüfmandanten einen freigegebenen Low-Risk-Anwendungsfall hat (Annahme, OP-3), sonst `decision=block` nach `unknown_content`; in keinem Fall 503 oder `NOT_ANALYZABLE` |

RB03-P1 stammt aus Master v0.2 §03 Transformation; P1 prüft, dass das Modell Namen meldet (ein Regeltreffer allein liefert `PERSON` nicht). Prüfziffer RB03-P2 nachgerechnet: `python3 -c "d='756123456789';s=sum(int(c)*(1 if i%2==0 else 3) for i,c in enumerate(d));print((10-s%10)%10)"` → `7` (EAN-13, Master v0.2 §03 Detektion). RB03-P2 belegt nur die Regelstufe und ersetzt P1 nicht: In der Kaskade sperrt ein Regeltreffer ohne Modellaufruf (lokale-ki-architektur.md Abschnitt 11), P2 kann also auch bei ausgefallenem Modell bestehen. Die Schlüssel von `category_counts` folgen api-vertrag.md 6.2 und dem Beispiel PV-02/PV-04 (`docs/design/api/examples/privacy-preview.json`); audit-ereignisse.md Abschnitt 5 zählt feiner (`EMAIL`, `CH_AHV`). Bis zur Festlegung der Taxonomie gilt für K2 die Antwort des Preview-Endpunkts. Die Prüftexte werden nicht mit Kundentexten ergänzt.

## 5. Kommunikation

### Rollen, Stellvertretung, ausserhalb der Bürozeiten

| Situation | Regel |
|---|---|
| Betriebsverantwortlicher nicht verfügbar | Owner LeLu KLG führt das Runbook selbst. |
| Owner LeLu KLG nicht verfügbar | Betriebsverantwortlicher darf 4.1 bis 4.6 ausführen und die Störungsmeldung nach der Vorlage unten senden. Rollback 4.7, Mandantensperre und Entscheid 4.8 warten auf den Owner. Benannte Stellvertretung fehlt (OP-1, wie RB-01 OP-1). |
| Ausserhalb der Bürozeiten | Kein Bereitschaftsteam. Das Gateway sperrt automatisch. Störungsmeldung und Behebung beginnen am nächsten Arbeitstag (RB-00 Option A, Empfehlung), früher nur, wenn der Betriebsverantwortliche den Alarm freiwillig vorher bearbeitet. Bereitschaftsmodell und automatische Meldung offen (OP-2). |
| Security Engineer | Unterstützt bei 3.D3, 4.2 und 4.9, falls verfügbar; keine Voraussetzung. |

### Kommunikationsschritte

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 5.1 | Betriebsverantwortlicher | Störungsmeldung (Vorlage unten) an die Tenant owner der betroffenen Mandanten senden und auf der Statusanzeige veröffentlichen, sofern vorhanden. | T+20 min, wenn 2.5 zutrifft |
| 5.2 | Owner LeLu KLG | Störungsmeldung zur Kenntnis nehmen. Die Datenschutzverantwortliche des Kunden wird nicht gesondert informiert: Es handelt sich um eine Verfügbarkeitsstörung ohne Abfluss. Ausnahme G5: dann Kommunikation nach RB-01 Abschnitt 5. | T+30 min |
| 5.3 | Betriebsverantwortlicher | Folgemeldung mit aktuellem Stand, auch wenn sich nichts geändert hat. | alle 2 h bis zur Entwarnung |
| 5.4 | Betriebsverantwortlicher | Bei 4.6 dem betroffenen Tenant owner einzeln mitteilen, welche Grenze gesenkt oder welcher Schlüssel (Präfix) gesperrt wurde und warum. | vor oder mit 4.6 |
| 5.5 | Tenant owner | Eigene Nutzende informieren; automatische Wiederholungen in eigenen Integrationen auf `Retry-After` begrenzen. | nach Erhalt von 5.1 (Sache des Kunden) |
| 5.6 | Betriebsverantwortlicher | Entwarnung senden, wenn alle Kriterien K1 bis K6 erfüllt sind. | sofort nach K6 |

### Vorlage Störungsmeldung

```text
Betreff: Gateway AI: Prüfung vorübergehend nicht verfügbar, Referenz <RB-03-JJJJMMTT-nn>

Guten Tag

Was ist passiert
Seit <Uhrzeit> kann Gateway AI Anfragen nicht prüfen. Der lokale Dienst, der Texte
vor dem Versand prüft, <antwortet nicht | antwortet zu langsam | ist überlastet |
liefert fehlerhafte Ergebnisse>.

Was es bedeutet
Ohne Prüfung sendet Gateway AI keine Anfrage an einen KI-Anbieter. Ihre Anwendungen
erhalten die Fehlermeldung 503 PRIVACY_UNAVAILABLE <bei fehlerhaften Ergebnissen je
nach Festlegung OP-4: 403 POLICY_BLOCKED>. Es werden keine Texte ungeprüft
weitergegeben. Es gibt keinen Ersatzweg an der Prüfung vorbei.

Was Sie tun können
1. Senden Sie abgewiesene Anfragen später erneut. Beachten Sie die Wartezeit im
   Feld Retry-After.
2. Stellen Sie automatische Wiederholungen nicht schneller ein. Das verlängert die Störung.
3. Senden Sie uns keine Eingabetexte. Für Rückfragen genügen Uhrzeit und Request-ID.

Nächste Information: spätestens <Uhrzeit>.
Kontakt: <Support-Kontakt>, Referenz <RB-03-JJJJMMTT-nn>

Freundliche Grüsse
Betrieb Gateway AI, LeLu KLG
```

### Vorlage Entwarnung

```text
Betreff: Gateway AI: Prüfung wieder verfügbar, Referenz <RB-03-JJJJMMTT-nn>

Guten Tag

Seit <Uhrzeit> prüft Gateway AI Anfragen wieder. Die Störung dauerte von <Beginn>
bis <Ende>. In dieser Zeit wurden Anfragen abgewiesen und nicht an KI-Anbieter
gesendet. Die Prüfregeln wurden für die Behebung nicht verändert.
<Falls zutreffend: <Anzahl> Anfragen wurden kurz vor Beginn der Störung an den
Anbieter gesendet. Ihre Antworten hat Gateway AI zurückgehalten, weil sie nicht
geprüft werden konnten. Für diese Anfragen können beim Anbieter Kosten anfallen.>

Abgewiesene Anfragen können Sie jetzt erneut senden.
<Falls zutreffend: Bis <Uhrzeit> gelten tiefere Grenzen für gleichzeitige Anfragen.
Einzelne Anfragen können bis dahin länger dauern oder mit 429 RATE_LIMITED abgewiesen werden.>

Freundliche Grüsse
Betrieb Gateway AI, LeLu KLG
```

### Kriterien für die Entwarnung (alle erforderlich)

| Nr. | Kriterium | Beleg |
|---|---|---|
| K1 | Readiness grün; laufender Modell-, Image-Digest, Prompt- und Schema-Version entsprechen dem Freigabemanifest | Readiness-Antwort, Digest-Vergleich im Protokoll |
| K2 | Prüftexte RB03-P1 bis P3 über `privacy/preview` liefern die erwarteten Entscheide, dreimal hintereinander im Abstand von 5 min | Protokolleinträge mit `request_id` |
| K3 | Rate `503 PRIVACY_UNAVAILABLE` unter 1 % über 30 min (Annahme) | Metrik |
| K4 | p95 Klassifikationsdauer über 30 min gemessen und festgehalten; ≤ 5 s ist Ziel (§08), nicht Bedingung. Liegt er darüber, wird das intern als Ticket geführt (6.3); bleibt die Antwortzeit spürbar höher als vor der Störung oder sind Grenzen aus 4.5/4.6 noch gesenkt, nennt die Entwarnung das in einem Satz. | Metrik |
| K5 | Keine Neustarts, kein OOM, Circuit Breaker geschlossen, Rückstand unter 50 % `Q_max` über 30 min | Metrik |
| K6 | Keine Verbotsmassnahme (V1 bis V9) aktiv; jede zulässige Kapazitätsänderung (4.5, 4.6) im Protokoll | Konfigurationsvergleich mit Manifest |

## 6. Nachbereitung

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 6.1 | Betriebsverantwortlicher | Störungsbericht ohne Rohtext: Zeitachse in UTC, Auslöser, Ast, Ursache, Massnahmen, Dauer, Anzahl 503, Anzahl `output_filter_failed` nach Versand und betroffene Mandanten als Zählwerte, Messwerte K3 bis K5. | 3 Arbeitstage (Annahme) |
| 6.2 | Owner LeLu KLG | Bericht abnehmen; über dauerhafte Kapazitätsänderung entscheiden (zweite Instanz, andere Slotzahl). Neue Kombination nur nach Benchmark und Freigabe (T20). | 5 Arbeitstage (Annahme) |
| 6.3 | Betriebsverantwortlicher | Backlog-Tickets: Ursache, Alarm-Schwelle (Fehlalarm oder zu spät), Kapazität, Runbook-Änderung; Verweis auf RB-03 und Referenz. | mit 6.1 |
| 6.4 | Security Engineer (sonst Betriebsverantwortlicher) | Regressionstest für die Ursache synthetisch nachbauen und in die CI aufnehmen: T16 (nicht verfügbar, Timeout, OOM, Schemafehler, ungültige Spans → keine externe Anfrage), T03 (Detector down → kein Provideraufruf), T18 (Überlänge, Modellwechsel, parallele Tenants → vollständige Prüfung oder Block). | mit dem Fix |
| 6.5 | Betriebsverantwortlicher | Lastprofil LP-7 (Inferenzdienst unter Last beenden) bei nächster Gelegenheit wiederholen, wenn die Ursache Kapazität oder Slot-Freigabe war. | vor nächstem Release |
| 6.6 | Betriebsverantwortlicher | Prüfen, ob während der Störung Inhaltsdaten entstanden sind (z. B. Runtime-Log mit erhöhter Stufe); falls ja, RB-01 starten. | mit 6.1 |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Stellvertretung des Owner LeLu KLG für Rollback (4.7), Mandantensperre und Entscheid 4.8 nicht benannt | (a) zweite Person benennen; (b) Betriebsverantwortlicher darf Rollback auf die unmittelbar vorherige Kombination selbst auslösen | (a) vor Pilot; gemeinsam mit RB-01 OP-1 |
| OP-2 | Bereitschaftsmodell ist nicht entschieden (RB-00 OP-01); RB-00 Option B deckt nur S1, ein nächtlicher Klassifikator-Ausfall (S2) bleibt bis zum nächsten Arbeitstag gesperrt. Offen ist auch eine automatische Störungsmeldung an Tenant owner ausserhalb der Bürozeiten. Im Vertrag muss stehen, dass die Prüfung nachts ausfallen kann und dann sperrt | (a) Option A und automatische Meldung bei A3 über `<alarmdienst>`; (b) Option B auf S2 ausdehnen, nach bestem Bemühen; (c) nur Option A ohne automatische Meldung | (a) mit ehrlicher Angabe im Pilotvertrag; Entscheid Owner LeLu KLG zusammen mit RB-00 OP-01 |
| OP-3 | Interner Prüfmandant mit Scope `privacy:preview` für 4.10 ist nicht spezifiziert (Platform operator hat keinen Kundendatenzugriff, §04 Rollen) | (a) eigener Mandant nur für synthetische Prüfung; (b) Prüfung über CI-Smoke-Test gegen Produktion | (a) |
| OP-4 | Widerspruch: ungültiges Modellresultat → `403 NOT_ANALYZABLE` (lokale-ki-architektur.md 9) oder `privacy_unavailable` mit `detector_invalid_result` (audit-ereignisse.md 4) | Track API legt fest | Klärung vor D1-Umsetzung; Signal A8 bis dahin auf beide Werte |
| OP-5 | Schwellen A1 bis A9, K3, K5 und `Q_max` sind Annahmen; ob die Runtime einen Slot nach Abbruch freigibt (HYP-SCL-05), ist ungemessen | nach Benchmark und acht Wochen Pilot festlegen | Messung LP-7 im Spike |
| OP-6 | Kein Ersatz bei Ausfall der einzigen GPU (RISK-LAI-07); ein GPU-freier Betrieb mit eingeschränkter Route wäre nur als vorab freigegebene, verschärfte Policy zulässig, nie ad hoc | (a) zweite Instanz; (b) vorab freigegebene NER-only-Konfiguration mit eingeschränkter externer Route; (c) akzeptierter Ausfall | Entscheid in ADR-003 bzw. Track scale |
| OP-7 | Öffentliche Statusanzeige für Störungen existiert nicht | (a) einfache statische Statusseite; (b) nur E-Mail an Tenant owner | (b) für Pilot |
