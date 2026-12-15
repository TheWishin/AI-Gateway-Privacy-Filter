# RB-01 Datenschutzvorfall mit Verdacht auf Abfluss

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 Incident Response, §04 Audit und Fehler, §05 Retention, §08 Beobachtbarkeit und Betrieb, §09 Rechtsrahmen, §10 T08 · Runbook-ID: RB-01

Grundlagen im Repository: [threat-model.md](../security/threat-model.md) Abschnitt 12, [sicherheitsinvarianten.md](../security/sicherheitsinvarianten.md) (INV-13, INV-14, INV-16, INV-33, INV-34), [datenschutz-design.md](../privacy/datenschutz-design.md) Abschnitte 6.2 und 10, [audit-ereignisse.md](../design/observability/audit-ereignisse.md).

**Grundregeln für dieses Runbook (gelten in jedem Schritt)**

| Nr. | Regel |
|---|---|
| G1 | Eine Person führt: der Betriebsverantwortliche. Der Owner LeLu KLG entscheidet über Einstufung, Kundeninformation und Wiederanlauf. Ein Bereitschaftsteam ist nicht vorausgesetzt. |
| G2 | Abschalten darf jede der genannten Rollen mit Betriebszugang jederzeit. Einschalten darf nur der Owner LeLu KLG mit dokumentierter Freigabe (Schritt 4.6). |
| G3 | Es gibt keine Fail-open-Option. Schlägt eine Abschaltung fehl, folgt die nächsthärtere Abschaltung, nie das Weiterlaufen. |
| G4 | Verbot: Rohtexte (Prompts, Verlauf), Treffertexte, Platzhalterwerte, Prompt- oder Antwort-Hashes, Modellantworten, Speicherabbilder von Gateway oder Inferenzdienst werden weder erhoben noch nachträglich gesammelt (Master v0.2 §04). Kein Debug- oder Diagnosemodus zur Ursachensuche (INV-16). Keine Anfrage an den Anbieter, Inhalte herauszugeben. |
| G5 | Schickt ein Kunde unaufgefordert Rohtext (z. B. «diesen Prompt habe ich gesendet»), wird er nicht ins Ereignisprotokoll oder Ticket übernommen, aus dem Eingang gelöscht und nur der Vorgang vermerkt («Rohtext erhalten und gelöscht, Zeitpunkt»). |
| G6 | Zeitziele sind Vorschläge (Annahme, abgestimmt mit threat-model.md E-11) und keine Zusage an Kunden oder Behörden. |

Annahme Geltungsbereich: Das Runbook gilt für den Pilotbetrieb (Managed SaaS und Single-Tenant). Im Demo D1 laufen nur synthetische Daten; ein Vorfall dort wird mit denselben Schritten als Übung behandelt, ohne Kundeninformation.

## 1. Auslöser

Das Runbook startet, sobald einer der folgenden Auslöser vorliegt. Ein Auslöser genügt; es wird nicht auf Bestätigung gewartet.

| Nr. | Auslöser | Quelle |
|---|---|---|
| A1 | Alarm «unerwarteter Egress»: Verbindung zu einem Ziel ausserhalb der freigegebenen Provider-Endpunkte | §08 Metrik, INV-07 |
| A2 | Canary-Fund: synthetischer Canary-Wert in Log, Trace, Datenbank, Backup, Zähler-Speicher oder Browser-Speicher | T08, T19 |
| A3 | Abgleichszeilen `reconciled` mit `status=outcome_unknown` gehäuft oder Alarm «Auditfehler» nach Versand | audit-ereignisse.md Abschnitt 4, T14 |
| A4 | Meldung eines Kunden oder Nutzenden, ein Personendatum oder vertraulicher Inhalt sei unverändert beim Anbieter angekommen (Erkennungslücke) | Kundenkanal |
| A5 | Hinweis auf mandantenübergreifenden Zugriff (RLS-Alarm, T05-Regression, Auffälligkeit in `admin_events`) | §05 Tenant Enforcement |
| A6 | Policy-Aktivierung oder Routen-Freigabe ohne gültige Freigabe in `admin_events` (Lockerung ohne zweite Identität) | INV-31, INV-32 |
| A7 | Meldung eines Anbieters über einen Vorfall in seiner Verarbeitung | Providervertrag |
| A8 | Verdacht auf kompromittierten Gateway-, Provider- oder Admin-Schlüssel mit Bezug zu Inhalten | Secret-Scan, Nutzungsanomalie |

Nicht Auslöser dieses Runbooks: reine Verfügbarkeitsstörungen ohne Hinweis auf Abfluss (eigene Runbooks).

## 2. Sofortmassnahmen (erste 30 Minuten)

Ausführung durch eine Person. Reihenfolge einhalten; jeder Schritt wird mit UTC-Zeitstempel im Ereignisprotokoll (2.1) festgehalten.

### Checkliste

- [ ] 2.1 Ereignisprotokoll begonnen (T+5 min)
- [ ] 2.2 Betroffene Route deaktiviert, Wirkung geprüft (T+10 min)
- [ ] 2.3 Betroffene Schlüssel widerrufen (T+20 min)
- [ ] 2.4 Metadaten `request_events` und `admin_events` gesichert, Löschjobs angehalten (T+30 min)
- [ ] 2.5 Owner LeLu KLG informiert (T+30 min)

### Schritte 2.1 bis 2.5

| Nr. | Rolle | Handlung | Zeitziel | Abbruchkriterium und Eskalation (ohne Fail-open) |
|---|---|---|---|---|
| 2.1 | Betriebsverantwortlicher | Ereignisprotokoll anlegen (Vorlage unten). Erster Eintrag: Auslöser-Nr. (A1 bis A8), Zeitpunkt der Kenntnis in UTC, wer meldet (Rolle), betroffene Route und Mandanten soweit bekannt. Nur Metadaten, keine Inhalte. | T+5 min | Protokollablage nicht verfügbar: Einträge offline (Papier oder lokale Datei ohne Inhalte) weiterführen und später übertragen. Abschaltung (2.2) wird deswegen nicht verzögert. |
| 2.2 | Betriebsverantwortlicher | Betroffene Route deaktivieren: `model_routes.status=disabled` über die Control Plane. Ist die Route unklar oder bei A1, A2, A7: globalen Egress-Schalter setzen und Netzwerk-Egress zum Provider sperren (threat-model.md 12, Schritt 3a). Wirkung prüfen: Metrik Egress-Verbindungen je Ziel fällt auf 0, neue Anfragen enden mit `PROVIDER_ERROR` oder `PRIVACY_UNAVAILABLE`. | T+10 min (Wirkung innert 60 s nach Schaltung, Vorschlag E-11) | Egress nach 60 s nicht bei 0 oder Schalter nicht erreichbar: Netzwerkregel für den Egress auf «alles sperren» setzen. Wirkt auch das nicht: Gateway-Prozess bzw. Container stoppen. Kein Wiedereinschalten zur Diagnose. |
| 2.3 | Betriebsverantwortlicher | Betroffene Schlüssel widerrufen, zuerst den mit der grössten Aussenwirkung: Provider-Schlüssel beim Anbieter und im Secret Store; betroffene Gateway-API-Keys (`DELETE /api/v1/keys/{id}`); Sessions der betroffenen Admins invalidieren. Bei A5 und A6 zusätzlich betroffene Mandanten auf `status=suspended`. | T+20 min | Widerruf beim Anbieter nicht möglich (Konsole nicht erreichbar): Route bleibt gemäss 2.2 gesperrt, Widerruf als offene Aufgabe mit Zeitstempel protokollieren und alle 30 min erneut versuchen. Ist unklar, welcher Schlüssel betroffen ist: alle Schlüssel der betroffenen Route widerrufen. |
| 2.4 | Betriebsverantwortlicher | Metadaten sichern: Export `request_events` und `admin_events` für das Zeitfenster «letzte bekannte gute Konfiguration bis jetzt», mindestens 7 Tage zurück (Annahme), in den getrennten Speicher mit SHA-256-Prüfsumme; Prüfsumme ins Protokoll. Zusätzlich Konfigurationsstand: aktive Policy-Versionen, Routen, `provider_configs`, Image-Digests, `engine_release`. Retention- und Löschjobs für die betroffenen Mandanten anhalten (Legal Hold), damit die 90-Tage-Frist (§05) keine Belege löscht. | T+30 min | Export schlägt fehl: Datenbank-Snapshot der Audit-Tabellen über die Maintenance-Rolle; schlägt auch das fehl, Datenbank nicht verändern, keine Wiederherstellung starten, Security Engineer beiziehen. Nie: Prozess-Speicherabbild, Rohtext-Logging einschalten. |
| 2.5 | Betriebsverantwortlicher | Owner LeLu KLG über den vereinbarten Kontaktkanal informieren: Auslöser, getroffene Massnahmen 2.2 bis 2.4, Zeitpunkte. Security Engineer beiziehen, falls verfügbar. | T+30 min | Owner nicht erreichbar: Stellvertretung gemäss Abschnitt 5 (Rollen, Stellvertretung); Sperren bleiben bestehen. |

**Vorlage Ereignisprotokoll** (eine Zeile pro Eintrag, keine Inhalte):

| Zeit (UTC) | Rolle | Schritt-Nr. | Handlung oder Beobachtung | Beleg (Prüfsumme, Request-ID, Ticket) |
|---|---|---|---|---|
| `<JJJJ-MM-TTThh:mm:ssZ>` | `<Rolle>` | `<2.2>` | `<Route <route_id> deaktiviert, Egress 0 nach 40 s>` | `<sha256:…>` |

## 3. Diagnose ohne Rohtext

### Zulässige Datenquellen (abschliessend)

| Quelle | Zulässige Felder | Zweck |
|---|---|---|
| `request_events` (Audit-Allowlist §04) | `request_id`, `tenant_id`, `actor_ref`, `created_at`, `event_type`, `policy_id`, `policy_version`, `route_id`, `decision`, `status`, `reason_code`, `input_category_counts`, `output_category_counts`, `latency_ms`, `tokens_in`, `tokens_out`, `engine_release` | Umfang, Zeitraum, Route, Kategorien |
| `admin_events` | `actor_ref`, `action`, `resource_id`, `safe_metadata`, `created_at` | Konfigurationsänderungen, Audit-Zugriffe |
| Konfiguration | `model_routes`, `provider_configs` (ohne Secret), `policy_activations` | Empfänger, dokumentierte Region, Freigabestatus |
| Technische Metriken §08 | RPS, Blockrate, Detector-Timeouts, Providerstatus, p95, Auditfehler, Egress-Verbindungen je Ziel, Kosten | Zeitpunkt, Wirkung der Abschaltung |
| Synthetische Nachstellung | Fake Provider, synthetische Fixtures | Mechanismus bestätigen oder ausschliessen |

`actor_ref` wird für die Diagnose nicht aufgelöst. Gezählt wird die Anzahl unterschiedlicher Werte. Eine Auflösung braucht eine eigene Begründung und erzeugt ein `admin_event` (datenschutz-design.md 6.3).

### Diagnoseschritte

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 3.1 | Betriebsverantwortlicher | Zeitfenster festlegen: Beginn = frühester Zeitpunkt der möglichen Ursache (Deploy, Policy-Aktivierung, Konfigurationsänderung laut `admin_events` und Deploy-Historie), Ende = wirksame Abschaltung aus 2.2. | T+1 h |
| 3.2 | Betriebsverantwortlicher | Versandte Anfragen zählen: `request_events` mit `event_type=egress_authorized` je `tenant_id` und `route_id` im Zeitfenster. Ergebnis = Obergrenze betroffener Anfragen. Separat zählen: `reconciled` mit `outcome_unknown`. | T+1 h |
| 3.3 | Betriebsverantwortlicher | Empfänger bestimmen: je `route_id` den Anbieter, das Modell, die dokumentierte Region und Aufbewahrung aus `model_routes` und `provider_configs`. Bei A1: Ziel-Host aus der Egress-Metrik. | T+1 h |
| 3.4 | Betriebsverantwortlicher | Datenkategorien summieren: `input_category_counts` und `output_category_counts` je Kategorie über die Anfragen aus 3.2. Auffällig ist jede Anfrage mit `egress_authorized` und `decision=allow`, obwohl die Zählung eine Kategorie mit Standard BLOCK enthält (`SECRET`, `HIGH_RISK`, `CH_AHV`, `CH_ID`, `CONFIDENTIAL`). | T+2 h |
| 3.5 | Betriebsverantwortlicher | Anzahl Nutzende: unterschiedliche `actor_ref` je Mandant im Zeitfenster. Zahl der in Eingaben genannten Dritten ist nicht bestimmbar und wird so ausgewiesen. | T+2 h |
| 3.6 | Security Engineer (sonst Betriebsverantwortlicher) | Mechanismus nachstellen: Bei A4 beschreibt der Kunde nur den Typ des Datums (z. B. «Telefonnummer im Format +41 … mit Schrägstrichen»), nie den Wert. Daraus synthetische Fixture bauen und gegen den Fake Provider mit derselben `engine_release` und Policy-Version laufen lassen. | T+4 h |
| 3.7 | Betriebsverantwortlicher | Einstufung gemäss Entscheidungstabelle vorschlagen, Ergebnis mit Belegen ins Protokoll. | T+4 h |
| 3.8 | Owner LeLu KLG | Einstufung entscheiden und im Protokoll bestätigen. | T+4 h |

Grenze, die im Bericht stets ausgewiesen wird: `category_counts` zählt nur **erkannte** Treffer. Bei einer Erkennungslücke fehlt gerade das unerkannte Datum in der Zählung. Inhalte sind nicht rekonstruierbar; das ist gewollt (§04, §05 Retention 0 Tage).

### Entscheidungstabelle zur Einstufung

Regeln werden von oben nach unten geprüft; die erste zutreffende Zeile gilt.

| Nr. | Bedingung aus Metadaten und Nachstellung | Einstufung | Betroffene Mandanten | Zeitraum | Route und Empfänger | Datenkategorien |
|---|---|---|---|---|---|---|
| E1 | Egress-Metrik zeigt Verbindungen zu nicht freigegebenem Ziel, oder Canary-Fund an einem Ort mit Zugriff Unbefugter | bestätigt | alle mit Verkehr im Zeitfenster | Zeitfenster aus 3.1 | Ziel-Host aus Metrik, sonst «unbekannter Empfänger» | Summe aus 3.4 als Kontext, Inhalt unbekannt |
| E2 | `egress_authorized` mit `decision=allow` und BLOCK-Kategorie in `input_category_counts` | bestätigt | Mandanten dieser Ereignisse | erstes bis letztes solches Ereignis | `route_id` dieser Ereignisse, Anbieter aus 3.3 | betroffene BLOCK-Kategorien mit Zählwert |
| E3 | `admin_events` zeigt Lockerung oder Routen-Freigabe ohne zweite Identität, danach `egress_authorized` auf dieser Route | bestätigt | Mandant der Änderung | Aktivierung bis Abschaltung | betroffene Route | Kategorien, die die gelockerte Regel betrifft |
| E4 | Mandantenübergreifender Lesezugriff in `admin_events` oder T05-Nachstellung schlägt fehl | bestätigt | lesender und gelesener Mandant | Zeitpunkt der Zugriffe | keine Provider-Route; Empfänger = fremder Mandant | Metadaten (Audit), keine Inhalte |
| E5 | Nachstellung 3.6 zeigt: Datentyp passiert unverändert, und `egress_authorized` auf der Route im Zeitfenster vorhanden | bestätigt (Erkennungslücke) | Mandanten mit Verkehr auf der Route | seit Einführung der `engine_release` | Route und Anbieter aus 3.3 | gemeldeter Typ; Anzahl nur als Obergrenze (alle Anfragen aus 3.2) |
| E6 | Kein `egress_authorized` für Mandant und Route im Zeitfenster, Egress-Metrik unauffällig | entkräftet | – | – | – | – |
| E7 | Nachstellung 3.6 zeigt Sperre oder Transformation, Audit konsistent (`started` → `egress_authorized` → `completed`), keine Abweichung in E1 bis E4 | entkräftet | – | – | – | – |
| E8 | Alles andere, insbesondere `outcome_unknown`, Auditlücke, Nachstellung nicht möglich, widersprüchliche Belege | Verdacht | wie bei «bestätigt» behandeln | wie bei «bestätigt» | wie bei «bestätigt» | als Obergrenze |

Folgen der Einstufung:

| Einstufung | Route und Schlüssel | Kommunikation | Nachbereitung |
|---|---|---|---|
| bestätigt | bleiben gesperrt bis 4.6 | Erstinformation (Abschnitt 5) | vollständig (Abschnitt 6) |
| Verdacht | bleiben gesperrt bis 4.6 | Erstinformation als Verdacht | vollständig; Einstufung spätestens im Vorfallbericht erneut prüfen |
| entkräftet | Wiederanlauf nach 4.6, verkürzte Freigabe ohne Fix zulässig, wenn Ursache Fehlalarm belegt | Kunde informieren, wenn er den Hinweis gegeben hat (A4) oder wenn er die Abschaltung bemerkt hat | Kurzbericht, Ticket für Alarm-Feinjustierung |

## 4. Behebung

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 4.1 | Security Engineer (sonst Betriebsverantwortlicher) | Ursache als deterministische, synthetische Fixture festhalten; Test zuerst schreiben, er muss vor dem Fix fehlschlagen. | T+1 Arbeitstag |
| 4.2 | Security Engineer (sonst Betriebsverantwortlicher) | Fix umsetzen. Bei Erkennungslücke: Kategorie oder Route einschränken, nicht Schwellen lockern (§10). Bei unberechtigter Lockerung: vorherige Policy-Version aktivieren (Verschärfung, sofort zulässig). | nach Lage |
| 4.3 | Security Engineer (sonst Betriebsverantwortlicher) | Fix per Pull Request mit unabhängigem Review; betroffene Invariante und Test im Katalog ergänzen (sicherheitsinvarianten.md Abschnitt 3). | nach Lage |
| 4.4 | Betriebsverantwortlicher | Alle in 2.3 widerrufenen Schlüssel neu ausgeben; Provider-Schlüssel nur neu, nicht reaktiviert. | vor 4.6 |
| 4.5 | Betriebsverantwortlicher | Bei Rohtext-Fund (A2): betroffene Log- oder Speichersegmente inklusive Kopien isolieren; Löschung erst nach Entscheid des Owner LeLu KLG unter Beachtung des Legal Hold. Beim Anbieter Löschung gemäss Vertrag beantragen (ohne Inhalte zu übermitteln). | T+1 Arbeitstag |
| 4.6 | Owner LeLu KLG | Wiederanlauf freigeben, nur wenn alle Kriterien unten erfüllt sind; Freigabe mit Zeitpunkt im Protokoll und als `admin_event`. | nach Lage |

**Wiederanlauf-Kriterien (alle erforderlich)**

| Nr. | Kriterium | Beleg |
|---|---|---|
| W1 | Fix dokumentiert: Ursache, Änderung, Pull Request mit Review | PR-Link |
| W2 | Regressionstest aus 4.1 grün, T08-Canary-Suite grün, T03 (fail closed) grün | CI-Lauf |
| W3 | Alle berührten Schlüssel rotiert (4.4) | Protokolleinträge |
| W4 | Route und Policy-Version entsprechen der freigegebenen Konfiguration; Plattform-Minimum aktiv | Konfigurationsexport mit Prüfsumme |
| W5 | Datenschutzverantwortliche des Kunden über Wiederanlauf vorab informiert, wenn Einstufung «bestätigt» oder «Verdacht» | Protokolleintrag |
| W6 | Freigabe durch den Owner LeLu KLG | Protokolleintrag, `admin_event` |

Nach dem Wiederanlauf beobachtet der Betriebsverantwortliche 60 Minuten lang Egress je Ziel, Blockrate und Auditfehler. Abweichung: sofort erneut 2.2, ohne Rückfrage.

## 5. Kommunikation

### Rollen, Stellvertretung, ausserhalb der Bürozeiten

| Situation | Regel |
|---|---|
| Betriebsverantwortlicher nicht verfügbar | Owner LeLu KLG führt das Runbook selbst. |
| Owner LeLu KLG nicht verfügbar | Sperren bleiben bestehen; Einstufung und Kundeninformation warten auf den Owner. Eine benannte Stellvertretung fehlt (offener Punkt OP-1). |
| Ausserhalb der Bürozeiten | Kein Bereitschaftsteam. Wer einen Auslöser bemerkt, führt 2.1 bis 2.4 aus (G2). Alarmweg und Erreichbarkeit nachts und am Wochenende sind nicht festgelegt (offener Punkt OP-2). |
| Security Engineer | Unterstützt bei 3.6 und 4.1 bis 4.3, falls verfügbar; keine Voraussetzung für die Sofortmassnahmen. |

### Meldepflichten: Sachstand, keine Rechtsberatung

**Vermerk: rechtliche Prüfung erforderlich.** Die Tabelle gibt den Sachstand gemäss Master v0.2 §09 und datenschutz-design.md 10.1 wieder. Sie enthält keine Fristzusage von LeLu KLG. Die Bewertung der Meldepflicht liegt bei der Datenschutzverantwortlichen des Kunden.

| Rolle | Sachstand | Quelle |
|---|---|---|
| LeLu KLG als Auftragsbearbeiter | informiert den Verantwortlichen so rasch als möglich über eine Verletzung der Datensicherheit | DSG Art. 24 Abs. 3, Fedlex SR 235.1, https://www.fedlex.admin.ch/eli/cc/2022/491/de |
| Kunde als Verantwortlicher | meldet dem EDÖB so rasch als möglich, wenn die Verletzung voraussichtlich zu einem hohen Risiko führt; informiert Betroffene, wenn zu deren Schutz erforderlich oder vom EDÖB verlangt | DSG Art. 24 Abs. 1 und 4, Fedlex wie oben |
| Bei anwendbarer DSGVO: Auftragsverarbeiter | meldet dem Verantwortlichen unverzüglich | DSGVO Art. 33 Abs. 2, https://eur-lex.europa.eu/eli/reg/2016/679/oj |
| Bei anwendbarer DSGVO: Verantwortlicher | meldet der Aufsichtsbehörde unverzüglich und möglichst binnen 72 Stunden, ausser bei voraussichtlich fehlendem Risiko | DSGVO Art. 33 Abs. 1, EUR-Lex wie oben |

Prüfstand: Beide Quellen-URLs am 14.12.2026 erreichbar (HTTP 200 bzw. 202); der Wortlaut wurde dabei nicht erneut im Volltext abgeglichen. Ob die DSGVO anwendbar ist, entscheidet sich je Kunde (Merkmal «DSGVO anwendbar», datenschutz-design.md 4.1). Ob eine Erkennungslücke an einen freigegebenen Anbieter (E5) eine Verletzung der Datensicherheit ist, ist offen (datenschutz-design.md 10.3, JP-10).

### Kommunikationsschritte

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 5.1 | Betriebsverantwortlicher | Erstinformation nach dem Textgerüst in Abschnitt 5 vorbereiten, nur mit Angaben aus Abschnitt 3. | sobald Einstufung 3.8 vorliegt |
| 5.2 | Owner LeLu KLG | Text freigeben und an den Tenant owner und die Datenschutzverantwortliche des Kunden über den vereinbarten Incident-Kontakt senden. | so rasch als möglich; interner Zielwert (Annahme, datenschutz-design.md 10.1, vertraglich zu bestätigen): innert 24 h nach Feststellung |
| 5.3 | Datenschutzverantwortliche des Kunden | Risiko beurteilen, eigenes Wissen über Inhalte ergänzen, über Meldung an Behörde und Betroffene entscheiden. | nach eigener Pflicht des Kunden |
| 5.4 | Betriebsverantwortlicher | Folgeinformation mit Incident-Extrakt (Angaben aus 3.2 bis 3.5, Grenzen aus Abschnitt 3) an dieselben Empfänger. | interner Zielwert (Annahme): innert 48 h nach Feststellung |
| 5.5 | Tenant owner | Eigene Nutzende und Integrationen informieren, neue Gateway-API-Keys einsetzen. | nach Lage des Kunden |
| 5.6 | Owner LeLu KLG | Abschlussinformation mit Fix und Wiederanlauf an Tenant owner und Datenschutzverantwortliche des Kunden. | nach 4.6 |

Bei E4 werden beide Mandanten informiert, je ohne Angaben über den anderen Mandanten.

### Textgerüst Erstinformation an den Tenant owner

Platzhalter in spitzen Klammern; keine Inhalte, keine Treffertexte, keine Namen von Nutzenden.

```text
Betreff: Gateway AI: <Verdacht auf | bestätigter> Datenschutzvorfall, Referenz <RB-01-JJJJMMTT-nn>

Guten Tag

Was ist passiert
Am <Datum> um <Uhrzeit> haben wir festgestellt, dass <Beschreibung des Mechanismus
ohne Inhalte, z. B. "Anfragen über die Route <Alias> ohne vollständige Prüfung an
<Anbieter> gesendet worden sein könnten">. Der Zeitraum ist <Beginn> bis <Ende>.
Betroffen ist Ihre Organisation mit höchstens <Anzahl> Anfragen von <Anzahl> Nutzenden.
Empfänger war <Anbieter>, Region gemäss Vertrag <Region>.

Was es bedeutet
Gateway AI speichert keine Eingaben und Antworten. Wir können deshalb nicht sagen,
welche Inhalte betroffen sind. Die Zahlen oben sind Obergrenzen aus Protokolldaten.
In diesen Anfragen hat die Prüfung folgende Kategorien gezählt: <Kategorie: Anzahl>.
Nicht erkannte Daten sind darin nicht enthalten.
Die Route ist seit <Uhrzeit> gesperrt. Betroffene Schlüssel haben wir widerrufen.

Was Sie tun können
1. Prüfen Sie, welche Anwendungen in diesem Zeitraum die Route <Alias> genutzt haben.
2. Ersetzen Sie die Gateway-API-Keys <Präfixe> durch neue Schlüssel.
3. Beurteilen Sie mit Ihrer Datenschutzverantwortlichen, ob eine Meldepflicht besteht.
   Wir stellen Ihnen bis <Datum> einen Auszug der Protokolldaten zur Verfügung.
4. Senden Sie uns keine Eingabetexte. Für die Abklärung genügen Typ und Format
   eines Datums, zum Beispiel "Telefonnummer mit Schrägstrichen".

Kontakt: <Incident-Kontakt>, Referenz <RB-01-JJJJMMTT-nn>

Freundliche Grüsse
<Rolle>, LeLu KLG
```

## 6. Nachbereitung

| Nr. | Rolle | Handlung | Zeitziel |
|---|---|---|---|
| 6.1 | Betriebsverantwortlicher | Vorfallbericht ohne Rohtext erstellen (Gliederung unten) und mit Ereignisprotokoll und Prüfsummen ablegen. | 5 Arbeitstage nach Wiederanlauf (Annahme) |
| 6.2 | Owner LeLu KLG | Vorfallbericht abnehmen; Einstufung final bestätigen oder ändern. | 10 Arbeitstage nach Wiederanlauf (Annahme) |
| 6.3 | Betriebsverantwortlicher | Backlog-Ticket je Massnahme anlegen (Ursache, Alarmlücke, Runbook-Änderung) mit Verweis auf RB-01 und Referenz. | mit 6.1 |
| 6.4 | Security Engineer (sonst Betriebsverantwortlicher) | Regressionstest gemäss T08 dauerhaft in die CI aufnehmen: synthetischer Canary auf dem Fehlerpfad; Fake Provider empfängt nur erlaubten transformierten Inhalt; keine Rohwerte in Logs, Traces, DB, Backups, Crash-Pfad, Browser-Speicher. | mit 4.3 |
| 6.5 | Betriebsverantwortlicher | Threat Model (Leak-Pfad), Invariantenkatalog und dieses Runbook aktualisieren; Legal Hold aus 2.4 nach Entscheid des Owner LeLu KLG aufheben. | mit 6.1 |

**Gliederung Vorfallbericht** (nur Metadaten, Zählwerte und Konfiguration):

1. Referenz, Einstufung (E-Nr.), Auslöser (A-Nr.).
2. Zeitachse in UTC aus dem Ereignisprotokoll.
3. Umfang: Mandanten, Zeitraum, Routen, Empfänger, Anzahl Anfragen und Nutzende als Obergrenzen, Kategoriensummen.
4. Grenzen: Inhalte nicht rekonstruierbar, unerkannte Daten nicht gezählt, Lücken im Audit.
5. Ursache und Fix mit PR-Verweis, Regressionstest.
6. Kommunikation: Zeitpunkte von 5.2, 5.4, 5.6.
7. Wiederanlauf: Kriterien W1 bis W6 mit Belegen.
8. Massnahmen und Tickets.

Ausgeschlossen im Bericht: Rohtexte, Treffertexte, Platzhalterwerte, Hashes von Inhalten, Modellantworten, aufgelöste `actor_ref`.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Stellvertretung des Owner LeLu KLG für Einstufung, Kundeninformation und Wiederanlauf ist nicht benannt | (a) zweite Person der LeLu KLG benennen; (b) Security Engineer als Vertretung nur für Kundeninformation; (c) keine Vertretung, Sperren bleiben bis zur Rückkehr | (a) vor Pilot |
| OP-2 | Alarmweg und Erreichbarkeit ausserhalb der Bürozeiten fehlen | (a) Alarm per Push an den Betriebsverantwortlichen mit Reaktion nach bestem Bemühen; (b) automatische Routen-Sperre bei Alarm A1 ohne menschliche Reaktion; (c) vertragliche Reaktionszeit nur werktags | (a) plus (b) für A1; in Verträgen ehrlich ausweisen |
| OP-3 | Zeitziele (60 s Abschaltung, 1 h Eindämmung, 24 h und 48 h Kundeninformation) sind Vorschläge | bestätigen oder anpassen; Abgleich mit Verträgen | Bestätigung durch Owner LeLu KLG, Prüfung JP-10 |
| OP-4 | Rechtliche Einordnung der Erkennungslücke an einen freigegebenen Anbieter (E5) als Verletzung der Datensicherheit | juristische Prüfung | rechtliche Prüfung erforderlich vor Pilot |
| OP-5 | Legal Hold für Audit-Daten ist im Datenmodell nicht vorgesehen (Retention-Job und `deletion_jobs` kennen keinen Halt) | (a) Feld bzw. Sperre je Mandant; (b) Export mit Prüfsumme als einziger Beleg | (a) als Ticket im Retention-Paket |
| OP-6 | Globaler Egress-Schalter und Netzwerk-Egress-Sperre sind im Demo D1 nicht als eigener Mechanismus spezifiziert | (a) Konfigurationsschalter im Gateway; (b) nur Prozess stoppen | (a) für Pilot, (b) genügt für D1 |
| OP-7 | Die Rollenliste dieses Runbooks kennt keinen «Privacy Owner LeLu» (datenschutz-design.md 10.1); dessen Aufgaben liegen hier beim Owner LeLu KLG | Rollenzuordnung bestätigen | Owner LeLu KLG übernimmt, bis eine Person benannt ist |
| OP-8 | Übung des Runbooks (T-SEC-25) vor dem ersten echten Provider-Aufruf | Tabletop mit synthetischem Szenario | vor Pilot einmal durchführen und protokollieren |
