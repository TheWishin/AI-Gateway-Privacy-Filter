# Anforderungskatalog Teil B — UX, Betrieb, Compliance, QA, Roadmap und Prozess

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Requirements Engineer · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Abgrenzung und Konventionen

Dieses Dokument ist Teil B der Software Requirements Specification für Gateway AI. Es zerlegt die normativen Aussagen der Kapitel 07 bis 12 der Master-Spezifikation v0.2 in atomare, prüfbare Anforderungen. Kopfteil und Kapitel 01 bis 06 behandelt Teil A (`anforderungskatalog-teil-a.md`, Track re-a); hier wird darauf nur verwiesen («siehe Teil A»).

Regeln dieses Katalogs:

- **Nichts erfunden, nichts weggelassen.** Jede Zeile stützt sich auf die in der Spalte «Quelle» genannte Stelle der Master-Spezifikation v0.2 (Kurzform «§07 Navigation» steht für «Master v0.2 §07 Navigation»). Die Spec nennt für die Kapitel 07 bis 12 eigene Abnahmekriterien nur in der Testmatrix §10 (Spalte «Abnahme») und als Gate- bzw. Done-Angaben in §11; die Spalte «Abnahmekriterium» ist deshalb durchgehend ein Operationalisierungsvorschlag des Requirements Engineers und keine Spec-Aussage. Festlegungen, die den Wortlaut inhaltlich erweitern (Zahlenwerte, Attributlisten, zusätzliche Prüfobjekte), sind dort zusätzlich als «Annahme» markiert. Aus anderen Spec-Aussagen abgeleitete Anforderungen (QA-008, PRC-013, CMP-027) sind in der Bemerkung als abgeleitet gekennzeichnet.
- **Unklarheiten** sind in der Spalte «Bemerkung» mit «unklar -> GAP» gekennzeichnet und in Abschnitt 13 gesammelt. GAP-Nummern vergibt die Gap-Analyse.
- **Priorität:** Die Spec priorisiert nur P01–P11 (§01). Für Kapitel 07–12 gilt folgende Ableitung: *Must* = umsetzt eine Must-Anforderung P01–P09, eine verbindliche Leitplanke, ein Release Gate oder die Definition of Done; *Should* = gehört zu P10 (Dry-run, Policy-Vergleich, CSV-Export) oder ist in der Spec abgeschwächt formuliert («als Ziel», «wenn möglich», «optional»); *Later* = ausdrücklich «später» oder «Nach MVP». Sonderfall Zielwerte: §08 («Initiale technische Ziele (zu messen)») und §10 («Startziel», «Start-Ziel») formulieren ihre Zahlen als Ziele. Die zugehörigen NFR sind trotzdem als Must geführt, weil Messung und Ausweis gegen den Zielwert verbindlich sind und §10 bei Nichterfüllung eine Einschränkung verlangt (QA-014); ob das Erreichen des Zielwerts selbst ein Release Gate ist, lässt die Spec offen (AMB-15, AMB-16, AMB-23).
- **Verifikation:** T = automatisierter Test, D = Demonstration (manueller Test mit Protokoll), I = Inspektion (Review von Dokument, Konfiguration oder Code), A = Analyse/Messung.
- **Release (Vorschlag):** R0.1 Fundament, R0.2 Privacy-Kern, R0.3 Gateway-E2E, R0.4 UI, R0.5 Betrieb/RC, R1.0 Pilot, Später. Die Zuordnung folgt den Phasen S1–S7 aus §11 (S1 -> R0.1, S2 -> R0.2, S3 -> R0.3, S4 -> R0.4, S5 -> R0.5, S6–7 -> R1.0) und ist ein Vorschlag des Requirements Engineers.
- **Präfixe:** UX- (§07), OPS- (§08), NFR- (messbare Ziele §08/§10), CMP- (§09), QA- (§10), PRC- (§11/§12). CMP- und PRC- sind in der Team Charter §4 nicht aufgeführt und wurden durch den Auftrag dieses Tracks vorgegeben (siehe Abschnitt 15, Punkt 9). IDs sind stabil: Nachträglich ergänzte Anforderungen erhalten die nächste freie Nummer ihres Präfixes und stehen beim thematisch passenden Abschnitt (deshalb OPS-073 in 4.1 und OPS-074 in 4.4).
- **Verwechslungsgefahr:** Die Spec-Tickets `OPS-01`, `QA-01`, `SEC-01` (zweistellig, §11) sind Backlog-Tickets, `OPS-001`, `QA-001` (dreistellig) sind Anforderungen dieses Katalogs.
- Rechtliche Aussagen sind technische Entwürfe und keine Rechtsberatung. Alle Beispiele sind synthetisch.

## 2. Übersicht

| Gruppe | Präfix | Spec-Kapitel | Anzahl | Abschnitt |
|---|---|---|---|---|
| UX / UI | UX-001 bis UX-062 | §07 | 62 | 3 |
| Infrastruktur, Deployment, Betrieb | OPS-001 bis OPS-060, OPS-073, OPS-074 | §08 | 62 | 4 |
| Messbare Qualitätsziele | NFR-001 bis NFR-016 | §08, §10 | 16 | 5 |
| Datenschutz / Compliance | CMP-001 bis CMP-027 | §09 | 27 | 6 |
| Testdaten, Tests, Benchmark | QA-001 bis QA-015 | §10 | 15 | 7 |
| Abnahmetests | T01 bis T20 | §10 | 20 | 8 |
| Release Gates und Definition of Done | OPS-061 bis OPS-072, QA-016 bis QA-025, PRC-035 bis PRC-042 | §08, §10, §12 | 30 | 9 |
| Roadmap, Prozess, Arbeitsweise | PRC-001 bis PRC-034 | §11, §12 | 34 | 10 |
| Lieferobjekte erster Sprint | PRC-043 bis PRC-061 | §12 | 19 | 11 |
| Nach-MVP | PRC-062 bis PRC-076 | §11, §01 P11 | 15 | 12 |

Total: 280 Anforderungen und 20 Abnahmetests.

## 3. UX- und UI-Anforderungen (§07)

### 3.1 Navigation

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| UX-001 | Die Web-UI muss eine Hauptnavigation mit den Bereichen Webchat, Dashboard, Policies, Model Routes, Audit, API Keys und Organisation bereitstellen. | §07 Navigation | Must | Mit einer Rolle, die alle Rechte hat, sind alle sieben Bereiche erreichbar. | T (E2E) | R0.4 | Inhalt des Bereichs «Organisation» ist in §07 nicht beschrieben: unklar -> GAP |
| UX-002 | Die Navigation muss rollenabhängig sein und darf unzulässige Bereiche und Aktionen nicht anbieten. | §07 Navigation | Must | Je Rolle (Tenant owner, Policy admin, Auditor, Member; §04) zeigt die UI nur die erlaubten Einträge und Aktionen. | T (E2E) | R0.4 | Matrix Rolle x Bereich x Aktion fehlt in der Spec: unklar -> GAP |
| UX-003 | Das Backend muss jede Berechtigung unabhängig von der UI erzwingen. | §07 Navigation | Must | Direkter API-Aufruf einer in der UI versteckten Aktion mit unberechtigter Rolle wird mit 403 bzw. 404 abgelehnt (siehe T06). | T | R0.1 | Autorisierungsmodell siehe Teil A (§04, §06) |
| UX-004 | Die UI muss zum Start in Deutsch und Englisch verfügbar sein. | §07 Navigation | Must | Alle UI-Texte liegen in beiden Sprachen vor; automatisierte Prüfung findet keine fehlenden Übersetzungsschlüssel. | T, I | R0.4 | Sprachwahl-Mechanismus (Browser, Profil) nicht festgelegt |
| UX-005 | Eine französische UI muss als spätere Ausbaustufe vorgesehen werden und darf nicht MVP-Voraussetzung sein. | §07 Navigation | Later | UI-Texte sind externalisiert, sodass eine dritte Sprache ohne Codeänderung an Komponenten ergänzt werden kann. | I | Später | Abnahmekriterium ist Annahme (Vorbereitung) |
| UX-006 | Die Erkennungsunterstützung (DE/EN/FR) darf nicht von der UI-Sprache abhängen. | §07 Navigation | Must | Ein französischer synthetischer Testtext führt bei UI-Sprache Deutsch und Englisch zur gleichen Entscheidung und Kategorienzählung. | T | R0.4 | – |

### 3.2 User Journey

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| UX-007 | Der Zugang einer Person zur Organisation muss über eine Einladung und anschliessenden OIDC-Login erfolgen. | §07 User Journey 1 | Must | Eine nicht eingeladene Identität erhält nach erfolgreichem OIDC-Login keinen Zugriff auf einen Mandanten. | T (E2E) | R0.4 | Einladungsprozess (Auslöser, Gültigkeit, Endpunkt) in §05/§06 nicht spezifiziert: unklar -> GAP |
| UX-008 | Nach dem Login muss die UI bei mehreren Mitgliedschaften eine explizite Wahl der Organisation verlangen. | §07 User Journey 1 | Must | Bei einer Identität mit zwei Mitgliedschaften ist ohne Auswahl keine mandantenbezogene Aktion möglich; die Auswahl wird serverseitig geprüft. | T (E2E) | R0.4 | Serverseitige Prüfung siehe Teil A (§06 Control Plane) |
| UX-009 | Die UI muss vor der Nutzung des Webchats Hinweise zur erlaubten Nutzung anzeigen. | §07 User Journey 1 | Must | Die Hinweise sind vor der ersten Eingabe sichtbar und später erneut aufrufbar. | D | R0.4 | Ob eine Bestätigung nötig ist und protokolliert wird, ist offen: unklar -> GAP |
| UX-010 | Der Webchat muss nur die für den Actor freigegebenen Modell-Aliases zur Auswahl anbieten. | §07 User Journey 2 | Must | Die Auswahlliste entspricht exakt der Antwort von `GET /v1/models` für den Actor. | T (E2E) | R0.4 | – |
| UX-011 | Der Webchat muss die Eingabe von Text ermöglichen. | §07 User Journey 2 | Must | Text bis zum konfigurierten Limit kann eingegeben und gesendet werden; Datei-, Bild- und Tool-Eingaben werden nicht angeboten (MVP-Scope, Leitplanken). | T (E2E) | R0.4 | Verhalten der UI bei Überschreitung der Limits (§06) nicht beschrieben |
| UX-012 | Der Webchat muss optional eine lokale Vorschau der Privacy-Entscheidung anbieten. | §07 User Journey 2 | Should | Die Vorschau zeigt Entscheidung, Kategorienzählung und bei nicht blockiertem Ergebnis den transformierten Text; es erfolgt kein Provideraufruf. | T (E2E) | R0.4 | Priorität und Berechtigung (separater Scope gemäss §06, auch für Member?) unklar -> GAP |
| UX-013 | Der Chat-Verlauf darf ausschliesslich im Arbeitsspeicher des Browsers gehalten und nicht in localStorage oder IndexedDB geschrieben werden. | §07 User Journey 2 | Must | Nach einem Chat mit Canary-Werten enthalten localStorage und IndexedDB keinen Canary (Annahme: geprüft werden zusätzlich sessionStorage, Cache Storage und Cookies; siehe T08). | T (E2E) | R0.4 | sessionStorage, Cache API, Service Worker in der Spec nicht genannt: unklar -> GAP |
| UX-014 | Der Server darf den Chat-Verlauf nicht speichern. | §07 User Journey 2 | Must | Canary-Suche in DB, Zähler-Store, Logs und Traces nach Chat-Sitzung ergibt null Treffer (T08). | T | R0.3 | Siehe Teil A (Leitplanke Prompt-/Antwortspeicher) |
| UX-015 | Ein Reload der Seite muss den Chat-Verlauf löschen. | §07 User Journey 2 | Must | Nach Reload ist kein früherer Nachrichteninhalt sichtbar oder per DOM/Storage abrufbar. | T (E2E) | R0.4 | – |
| UX-016 | Der Webchat muss warnen, dass Originaltexte auf dem Endgerät vorhanden sein können. | §07 User Journey 2 | Must | Der Warnhinweis ist im Webchat sichtbar, in beiden UI-Sprachen. | D | R0.4 | Platzierung und Häufigkeit nicht festgelegt |
| UX-017 | Der Webchat muss nach dem Senden die Zustände checking, processing, response, blocked und error unterscheidbar darstellen. | §07 User Journey 3 | Must | Jeder der fünf Zustände ist mit synthetischen Fixtures bzw. Fake Provider reproduzierbar und eindeutig erkennbar. | T (E2E) | R0.4 | Ohne Streaming liefert ein synchroner Aufruf keinen Übergang checking -> processing: unklar -> GAP |
| UX-018 | Der Webchat muss bei Transformation oder Sperre die betroffenen Kategorien und einen verständlichen Hinweis anzeigen. | §07 User Journey 3 | Must | Bei blockiertem und bei transformiertem Fixture werden die Kategorien und ein Hinweistext angezeigt. | T (E2E) | R0.4 | Der API-Vertrag §06 liefert für `/v1/chat/completions` nur `X-Privacy-Decision`, keine Kategorien: unklar -> GAP |
| UX-019 | Die Hinweise zu Kategorien dürfen keine Rohwerte enthalten. | §07 User Journey 3 | Must | Im DOM der Hinweis- und Fehleranzeige ist kein Canary-Wert des gesendeten Textes enthalten. | T (E2E) | R0.4 | – |
| UX-020 | Die UI darf keine Schaltfläche oder Funktion anbieten, mit der eine Sperre umgangen werden kann. | §07 User Journey 3 | Must | Im Zustand blocked existiert keine Aktion, die denselben Inhalt ungeprüft sendet; Review der UI-Flows bestätigt dies. | I, T | R0.4 | – |
| UX-021 | Die Antwort muss als escapeter Text dargestellt werden; HTML darf nicht gerendert werden. | §07 User Journey 4 | Must | Eine Fake-Provider-Antwort mit HTML- und Script-Fragmenten erscheint als sichtbarer Text; kein Script wird ausgeführt (T13). | T (E2E) | R0.4 | Ob Markdown-Formatierung zulässig ist, sagt die Spec nicht: unklar -> GAP |
| UX-022 | Das Kopieren der Antwort darf nur auf eine bewusste Benutzeraktion erfolgen. | §07 User Journey 4 | Must | Die Zwischenablage wird ausschliesslich nach Klick bzw. Tastaturauslösung der Copy-Funktion beschrieben. | T (E2E) | R0.4 | – |
| UX-023 | Der Webchat darf keine externen Bilder laden. | §07 User Journey 4 | Must | Eine Antwort mit Bild-URL löst keinen Netzwerk-Request an fremde Hosts aus (Netzwerkmitschnitt im Browsertest, CSP). | T (E2E) | R0.4 | – |
| UX-024 | Der Webchat darf Links nicht automatisch vorab laden (kein Link-Prefetch). | §07 User Journey 4 | Must | Eine Antwort mit URLs löst keinen Request an diese URLs aus. | T (E2E) | R0.4 | Ob URLs klickbar dargestellt werden, ist nicht festgelegt |
| UX-025 | Der Webchat muss Platzhalter in der Antwort erklären. | §07 User Journey 4 | Must | Bei einer Antwort mit Platzhaltern (z. B. `[PERSON_1]`) ist ein erklärender Hinweis sichtbar (§06: Hinweis auf Transformation). | D | R0.4 | – |
| UX-026 | Der Webchat darf im MVP keine Wiederherstellung der Originalwerte anbieten. | §07 User Journey 4 | Must | Es existiert keine UI-Funktion und kein Client-Code, der Platzhalter durch Originalwerte ersetzt. | I | R0.4 | Reversible Mappings siehe PRC-066 bis PRC-068 |

### 3.3 Admin Screens

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| UX-027 | Das Dashboard muss Anfragen, Blockrate, redigierte Kategorien und Kosten für einen wählbaren Zeitraum anzeigen. | §07 Admin Screens | Must | Die vier Kennzahlen stimmen für einen synthetischen Datenbestand mit den erwarteten Aggregaten überein; Zeitraum ist wählbar. | T | R0.4 | Preisquelle für Kosten nicht definiert (§05 `estimated_cost_minor`): unklar -> GAP |
| UX-028 | Das Dashboard muss den Providerstatus anzeigen. | §07 Admin Screens | Must | Bei deaktivierter bzw. gestörter Fake-Provider-Route ändert sich die Statusanzeige. | T | R0.4 | Statusquelle (aktive Probe oder passiv aus Requests) nicht definiert: unklar -> GAP |
| UX-029 | Das Dashboard darf nur aggregierte Werte und keine individuellen Produktivitätsprofile anzeigen. | §07 Admin Screens | Must | Keine Ansicht und kein API-Feld des Dashboards schlüsselt Kennzahlen nach einzelnen Personen auf. | I, T | R0.4 | Mindest-Aggregationsgrösse nicht festgelegt |
| UX-030 | Der Policy Editor muss einen strukturierten Rule Builder bereitstellen. | §07 Admin Screens | Must | Eine Policy mit allen Regelattributen aus §03 lässt sich ohne Freitext-Eingabe des Formats erstellen und wird serverseitig validiert. | T (E2E) | R0.4 | – |
| UX-031 | Der Policy Editor muss einen Versionsvergleich bereitstellen. | §07 Admin Screens | Should | Zwei Policy-Versionen werden mit ihren Unterschieden je Regel dargestellt. | T (E2E) | R0.4 | P10 (Policy-Vergleich) ist Should |
| UX-032 | Der Policy Editor muss eine Simulation mit synthetischen Texten bereitstellen. | §07 Admin Screens | Should | Die Simulation liefert Entscheidung und Kategorienzählung, öffnet keine Providerverbindung und persistiert keinen Text. | T | R0.4 | P10 (Dry-run) ist Should; darf keine Bypass-Route sein (§03) |
| UX-033 | Der Policy Editor muss die Freigabe (Aktivierung) einer Policy-Version unterstützen. | §07 Admin Screens | Must | Aktivierung ist nur mit Berechtigung `policy:approve` möglich; eine Lockerung erfordert einen zweiten Freigeber (T09). | T (E2E) | R0.4 | Definition «Lockerung» siehe Teil A (§03) |
| UX-034 | Der Policy Editor muss die Audit-Historie der Policy-Änderungen anzeigen. | §07 Admin Screens | Must | Erstellung, Freigabe und Rollback einer Policy sind mit Zeit und pseudonymem Actor sichtbar. | T (E2E) | R0.4 | – |
| UX-035 | Ein Rollback einer Policy muss als neue Aktivierung einer früheren Version erfolgen. | §07 Admin Screens | Must | Nach Rollback existiert ein neuer Aktivierungseintrag; bestehende Versionen und Aktivierungen bleiben unverändert. | T | R0.4 | – |
| UX-036 | Plattform-Mindestregeln dürfen im Policy Editor nicht editierbar sein. | §07 Admin Screens | Must | Mindestregeln sind als gesperrt erkennbar; ein API-Versuch, sie abzuschwächen, wird abgelehnt. | T | R0.4 | Inhalt des Plattform-Minimums siehe Teil A (§03) |
| UX-037 | Der Screen Model Routes muss Alias, Provider, Vertragsstatus, dokumentierte Region, erlaubte Klassen und Limits je Route anzeigen. | §07 Admin Screens | Must | Alle sechs Attribute sind je Route sichtbar. | T (E2E) | R0.4 | «Vertragsstatus» hat kein Feld in §05 `provider_configs`; kein Routen-Endpunkt in §06: unklar -> GAP |
| UX-038 | Der Screen Model Routes muss einen Verbindungstest mit synthetischem Text bereitstellen. | §07 Admin Screens | Must | Der Test sendet ausschliesslich einen fest hinterlegten synthetischen Text und zeigt Erfolg oder Fehler ohne Provider-Fehlertext. | T | R0.4 | Endpunkt, Audit und Policy-Behandlung des Tests nicht spezifiziert: unklar -> GAP |
| UX-039 | Die UI darf Provider-Secrets nach der Erstellung nicht anzeigen. | §07 Admin Screens | Must | Kein Screen und keine API-Antwort enthält nach dem Anlegen ein Provider-Secret. | T | R0.4 | – |
| UX-040 | Der Audit-Screen muss Zeit, Entscheidung, Route, Policy-Version und Request-ID je Ereignis anzeigen. | §07 Admin Screens | Must | Alle fünf Attribute sind je Ereignis sichtbar. | T (E2E) | R0.4 | – |
| UX-041 | Der Audit-Screen muss Filter bereitstellen. | §07 Admin Screens | Must | Filter nach Zeit, Action und Route (§06) schränken die Ergebnisliste korrekt ein. | T (E2E) | R0.4 | – |
| UX-042 | Der Audit-Screen muss einen Export bereitstellen, der nur autorisierten Rollen zugänglich ist. | §07 Admin Screens | Should | Export nur mit `audit:read`; der Export-Zugriff wird selbst auditiert (§04). | T | R0.4 | P10 (CSV-Metadatenexport) ist Should; Export-Endpunkt fehlt in §06: unklar -> GAP |
| UX-043 | Audit-Ansicht und Export dürfen keine Rohtexte enthalten. | §07 Admin Screens | Must | Canary-Suche in Audit-Ansicht und Exportdatei ergibt null Treffer (T08). | T | R0.4 | – |
| UX-044 | Der CSV-Export muss CSV-Formel-Injection verhindern. | §07 Admin Screens | Should | Felder, die mit `=`, `+`, `-`, `@`, Tab, Wagenrücklauf oder Zeilenvorschub beginnen (einschliesslich der Vollbreiten-Varianten von `=`, `+`, `-`, `@`), werden neutralisiert; Feldtrenner und Anführungszeichen werden korrekt maskiert (Annahme: Zeichenliste gemäss OWASP «CSV Injection», siehe Abschnitt 14). | T | R0.4 | Neutralisierungsregel in der Spec nicht festgelegt. Priorität folgt UX-042 (P10); sobald ein Export geliefert wird, ist der Schutz zwingend |
| UX-045 | Der Screen API Keys muss Scope und Ablauf je Schlüssel anzeigen. | §07 Admin Screens | Must | Scope und Ablaufdatum sind je Schlüssel sichtbar; es wird nur das Präfix, nie das Secret angezeigt. | T (E2E) | R0.4 | – |
| UX-046 | Der Screen API Keys muss Erstellen, Rotieren und Widerrufen von Schlüsseln ermöglichen. | §07 Admin Screens | Must | Alle drei Aktionen sind ausführbar und werden auditiert; ein widerrufener Schlüssel wird sofort abgelehnt (T06). | T (E2E) | R0.4 | Kein Rotations-Endpunkt in §06 (nur Erstellen und Löschen): unklar -> GAP |
| UX-047 | Ein neues API-Key-Secret muss genau einmal angezeigt werden und per Copy-Funktion übernehmbar sein. | §07 Admin Screens | Must | Nach Schliessen des Dialogs ist das Secret weder in der UI noch über die API erneut abrufbar. | T (E2E) | R0.4 | – |

### 3.4 UX Acceptance

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| UX-048 | Alle Funktionen der UI müssen per Tastatur bedienbar sein. | §07 UX Acceptance | Must | Die Journeys aus 3.2 und 3.3 sind ohne Zeigegerät vollständig durchführbar. | T (E2E), D | R0.4 | – |
| UX-049 | Die UI muss klare Fokuszustände anzeigen. | §07 UX Acceptance | Must | Jedes fokussierbare Element hat einen sichtbaren Fokusindikator (Annahme: Massstab WCAG 2.2 SC 2.4.7 Focus Visible und SC 2.4.11 Focus Not Obscured (Minimum), beide Stufe AA). | D, T | R0.4 | «klar» nicht quantifiziert: unklar -> GAP |
| UX-050 | Statusanzeigen müssen kontrastreich sein. | §07 UX Acceptance | Must | Statusanzeigen erfüllen die Kontrastkriterien von WCAG 2.2 Stufe AA (Annahme: SC 1.4.3 Contrast (Minimum) mit 4.5:1 für Text und SC 1.4.11 Non-text Contrast mit 3:1 für Bedienelemente und Zustände; Massstab aus UX-051). | T, D | R0.4 | «kontrastreich» nicht quantifiziert: unklar -> GAP |
| UX-051 | Die UI muss WCAG 2.2 Stufe AA als Ziel verfolgen. | §07 UX Acceptance | Should | Automatisierte Prüfung ohne Befunde der Stufen A/AA auf allen Screens und dokumentiertes manuelles Audit mit Abweichungsliste. | T, D | R0.5 | «als Ziel»: Verbindlichkeit als Gate offen: unklar -> GAP |
| UX-052 | Die UI muss responsive sein. | §07 UX Acceptance | Must | Webchat und Admin-Screens sind bei definierten Viewport-Breiten ohne horizontales Scrollen bedienbar (Annahme als Untergrenze: WCAG 2.2 SC 1.4.10 Reflow, Breite 320 CSS-Pixel). | T (E2E) | R0.4 | Viewport-Breiten und unterstützte Browser nicht festgelegt: unklar -> GAP |
| UX-053 | Fehlertexte der UI dürfen keine internen Details enthalten. | §07 UX Acceptance | Must | Fehleranzeigen enthalten nur Code, verständliche Meldung und Request-ID; keine Stacktraces, Hostnamen oder Provider-Fehlertexte. | T | R0.4 | Fehlervertrag siehe Teil A (§06) |
| UX-054 | Die UI darf keine Third-Party-Analytics und kein Session-Replay einbinden. | §07 UX Acceptance | Must | Netzwerkmitschnitt aller Screens zeigt ausschliesslich Requests an die eigene Origin; Abhängigkeitsliste enthält keine solchen Bibliotheken. | T, I | R0.4 | – |
| UX-055 | Die UI darf keine externen Fonts laden. | §07 UX Acceptance | Must | Alle Fonts werden von der eigenen Origin ausgeliefert; CSP `font-src` lässt keine Fremdhosts zu. | T | R0.4 | – |
| UX-056 | Die UI darf kein Chat-Crash-Reporting einbinden. | §07 UX Acceptance | Must | Ein provozierter Client-Fehler mit Canary im Chat erzeugt keinen ausgehenden Request mit Inhalt. | T (E2E) | R0.4 | Abgrenzung zu inhaltsfreiem Fehlerreporting offen: unklar -> GAP |
| UX-057 | Die UI muss mit einer Content Security Policy ausgeliefert werden. | §07 UX Acceptance | Must | Die Antwort-Header enthalten eine CSP; ein Inline-Script-Fixture wird blockiert. | T | R0.4 | Konkrete Direktiven nicht festgelegt: unklar -> GAP |
| UX-058 | Antworten mit Inhalten müssen mit `Cache-Control: no-store` ausgeliefert werden. | §07 UX Acceptance | Must | Alle API-Antworten der Daten- und Admin-Ebene tragen `no-store` (Annahme: §06 nennt den Header nur für `POST /v1/chat/completions`). | T | R0.3 | Geltungsbereich (Admin-API, HTML-Seiten, statische Assets) in der Spec nicht abgegrenzt: unklar -> GAP |
| UX-059 | Sitzungsbasierte Zugriffe müssen gegen CSRF geschützt sein. | §07 UX Acceptance | Must | Ein zustandsändernder Request ohne gültigen CSRF-Nachweis wird abgelehnt. | T | R0.4 | Mechanismus per ADR (siehe Teil A §04) |
| UX-060 | Cookies müssen mit sicheren Einstellungen gesetzt werden. | §07 UX Acceptance | Must | Sitzungs-Cookies tragen `Secure`, `HttpOnly` und ein `SameSite`-Attribut (Annahme: konkrete Attribute). | T | R0.4 | «sichere Einstellungen» nicht aufgezählt: unklar -> GAP |
| UX-061 | Browser- und Proxy-Caching müssen mit echten Requests getestet werden. | §07 UX Acceptance | Must | Ein Test mit echtem Browser und zwischengeschaltetem Proxy zeigt, dass weder Browser-Cache noch Proxy Canary-Inhalte speichern. | T (E2E) | R0.5 | «echte Requests» wird als reale HTTP-Requests mit synthetischem Inhalt gelesen: unklar -> GAP |
| UX-062 | Öffentliche Produktseiten dürfen keine falschen Claims zu Zertifizierung oder vollständiger Anonymisierung enthalten. | §07 UX Acceptance | Must | Review aller öffentlichen Texte gegen die Liste verbotener Claims (PRC-042) ohne Befund. | I | R1.0 | – |

## 4. Infrastruktur, Deployment und Betrieb (§08)

### 4.1 Varianten und Environments

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| OPS-001 | In Variante A (Managed SaaS) müssen Datenbank, Backups, Secrets und Monitoring in der freigegebenen Region liegen. | §08 Varianten | Must | Die Region-/Subprocessor-Liste (OPS-063) weist für alle vier Komponenten die freigegebene Region aus; IaC bestätigt dies. | I | R0.5 | «freigegebene Region» nicht definiert (freigebende Instanz, zulässige Regionen); Standortziel siehe OPS-073: unklar -> GAP |
| OPS-002 | Provider-Egress darf nur über eine dokumentierte Route erfolgen. | §08 Varianten | Must | Jede aktive Route hat einen Dokumentationseintrag (CMP-019); Egress-Regeln erlauben nur deren Host/Port (T07). | T, I | R0.3 | – |
| OPS-003 | Variante B (Single-tenant on-prem) muss als isolierte Instanz mit kundeneigenem IdP, kundeneigenen Secrets und lokalem Inferenzserver betreibbar sein. | §08 Varianten | Must | Installation in isolierter Testumgebung mit lokalem IdP und lokalem Inferenzdienst läuft E2E (T15). | D | R0.5 | P09 nennt die Variante «optional»; §11 legt «On-prem-Hardening» auf R1.1: MVP-Umfang unklar -> GAP |
| OPS-004 | Variante B muss offline-tauglich sein und darf weder Lizenz-Heartbeat noch Telemetrie senden. | §08 Varianten | Must | Betrieb ohne Internet zeigt null ausgehende Verbindungsversuche (T15). | T | R0.5 | – |
| OPS-005 | Externe LLMs dürfen in Variante B nur als bewusst freigegebene Option verfügbar sein. | §08 Varianten | Must | In der Standardinstallation ist keine externe Route aktiv; Aktivierung erfordert eine dokumentierte Freigabe. | T, I | R0.5 | – |
| OPS-006 | Dokumentation und UI dürfen nicht nahelegen, dass ein Schweizer Gateway automatisch Schweizer Modellverarbeitung bedeutet. | §08 Varianten | Must | Je Route wird die dokumentierte Verarbeitungsregion separat ausgewiesen (UX-037); Textreview ohne Befund. | I | R0.4 | – |
| OPS-073 | Variante A (Managed SaaS) muss ein Schweizer Rechenzentrum als Zielstandort vorsehen. | §08 Varianten | Must | Die Region-/Subprocessor-Liste (OPS-063) weist für Variante A einen Standort in der Schweiz aus oder dokumentiert die Abweichung mit Freigabe des Auftraggebers. | I | R0.5 | «als Ziel» ist nicht verbindlich formuliert, P09 ist jedoch Must (Teil A, FR-042); Hosting-Anbieter unbestätigt: unklar -> GAP |
| OPS-007 | Die lokale Entwicklungsumgebung muss per Docker Compose mit Fake Provider und synthetischen Fixtures startbar sein. | §08 Environments | Must | Ein dokumentierter Befehl startet den Stack auf einem frischen Klon ohne externe Provider-Zugangsdaten. | D, T | R0.1 | – |
| OPS-008 | CI-Umgebungen müssen ephemer sein. | §08 Environments | Must | Jeder CI-Lauf erzeugt Datenbank und Dienste neu und verwirft sie danach; kein gemeinsamer Zustand zwischen Läufen. | I | R0.1 | – |
| OPS-009 | Staging muss getrennte Accounts, Datenbank und Secrets verwenden. | §08 Environments | Must | Staging teilt keine Zugangsdaten, Datenbankinstanz oder Secrets mit Produktion (IaC-Review). | I | R0.5 | – |
| OPS-010 | Produktion muss getrennte Netzwerke, eingeschränkte Operatorrollen und ein Approval-Verfahren haben. | §08 Environments | Must | Netzwerkdiagramm, Rollenliste und protokollierte Freigabe eines Deployments liegen vor. | I | R0.5 | Approval-Umfang (wer, wofür) nicht präzisiert |
| OPS-011 | Testumgebungen dürfen keine Kopien von Produktionsdaten enthalten. | §08 Environments | Must | Kein Prozess oder Skript überträgt Produktionsdaten nach Staging, CI oder lokal; Runbook Restore schliesst dies aus. | I | R0.5 | – |

### 4.2 Local AI Deployment

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| OPS-012 | Der Inferenzcontainer muss im privaten Netz laufen und darf nicht öffentlich erreichbar sein. | §08 Local AI Deployment | Must | Von ausserhalb des internen Netzes ist kein Port des Inferenzdienstes erreichbar (Portscan). | T | R0.2 | – |
| OPS-013 | Auf den Inferenzdienst dürfen nur autorisierte Gateway-Workloads zugreifen. | §08 Local AI Deployment | Must | Ein anderer Container im Deployment erreicht den Inferenzdienst nicht. | T | R0.2 | Mechanismus (Netzsegment, mTLS, Token) nicht festgelegt: unklar -> GAP |
| OPS-014 | Der Inferenzprozess darf keinen externen Egress haben. | §08 Local AI Deployment | Must | Ausgehende Verbindungen aus dem Inferenzcontainer werden verworfen; Mitschnitt zeigt null externe Verbindungen (T19). | T | R0.2 | – |
| OPS-015 | Der Inferenzprozess darf keine Telemetrie senden. | §08 Local AI Deployment | Must | Konfigurationsreview und Netzmitschnitt zeigen keine Telemetrie (T19). | T, I | R0.2 | – |
| OPS-016 | Der Inferenzprozess darf keine Prompts oder Responses protokollieren. | §08 Local AI Deployment | Must | Canary-Suche in allen Logs des Inferenzdienstes ergibt null Treffer, auch im Fehlerfall (T19). | T | R0.2 | – |
| OPS-017 | Der Inferenzprozess darf keine persistenten Prompt- oder KV-Caches führen. | §08 Local AI Deployment | Must | Canary-Suche in Dateisystem und Volumes des Inferenzcontainers ergibt null Treffer (T19). | T | R0.2 | Flüchtige Caches im Arbeitsspeicher sind nur über T18 (keine Wiederverwendung) geregelt: unklar -> GAP |
| OPS-018 | Laufzeitbedingte Speicherresiduen des Inferenzdienstes müssen als Restrisiko dokumentiert werden. | §08 Local AI Deployment | Must | Das Restrisiko ist im Threat Model bzw. in den dokumentierten Grenzen aufgeführt. | I | R0.2 | – |
| OPS-019 | Modelle müssen vorab aus geprüfter Quelle beschafft und mit Lizenz und Digest dokumentiert werden. | §08 Local AI Deployment | Must | Für jedes eingesetzte Modell existiert ein Eintrag mit Quelle, Lizenz, Digest und Prüfdatum; der geladene Digest stimmt überein. | I, T | R0.2 | Kriterien für «geprüfte Quelle» nicht definiert: unklar -> GAP |
| OPS-020 | Modellartefakte müssen in einem freigegebenen Registry abgelegt werden. | §08 Local AI Deployment | Must | Deployments beziehen Modelle ausschliesslich aus dem freigegebenen Registry. | I | R0.5 | Registry-Wahl offen |
| OPS-021 | Ein Offline-Deployment muss mit lokal bereitgestelltem Modell möglich sein. | §08 Local AI Deployment | Must | Der Inferenzdienst startet ohne Internet mit dem lokal bereitgestellten Modell; kein Download-Versuch (T15). | T | R0.5 | – |
| OPS-022 | Für den Inferenzdienst müssen CPU-, GPU- und Speicherlimits festgelegt sein. | §08 Local AI Deployment | Must | Die Limits sind in der Deployment-Konfiguration gesetzt und dokumentiert. | I | R0.2 | Werte erst nach Benchmark |
| OPS-023 | Die Parallelität des Inferenzdienstes muss gedeckelt und über eine begrenzte Warteschlange (bounded queue) gesteuert sein. | §08 Local AI Deployment | Must | Bei mehr parallelen Anfragen als Limit plus Queue-Grösse werden überzählige Anfragen fail-closed abgelehnt. | T | R0.2 | Werte offen |
| OPS-024 | Für Inferenzaufrufe müssen Timeouts gesetzt sein. | §08 Local AI Deployment | Must | Ein künstlich verzögerter Inferenzaufruf endet nach dem konfigurierten Timeout mit Sperre (T16). | T | R0.2 | Timeout-Wert offen: unklar -> GAP |
| OPS-025 | Es darf keine automatische externe Ausweichroute für die Klassifikation geben. | §08 Local AI Deployment | Must | Bei Ausfall des Inferenzdienstes erfolgt keine Verbindung zu einem anderen Host (T16). | T | R0.2 | – |
| OPS-026 | Systemmetriken des Inferenzdienstes dürfen ausschliesslich technische Werte und keine Inhalte enthalten. | §08 Local AI Deployment | Must | Canary-Suche in exportierten Metriken ergibt null Treffer; Metrik-Allowlist dokumentiert. | T, I | R0.2 | – |
| OPS-027 | Privacy-Klassifikation und generatives LLM müssen getrennt und unabhängig konfigurierbar sein. | §08 Local AI Deployment | Must | Modell, Adresse und Limits des Classifiers lassen sich ändern, ohne die Konfiguration der lokalen Generationsroute zu berühren, und umgekehrt. | I, T | R0.3 | – |
| OPS-028 | Observability, Netzwerkisolierung und fehlende Inhaltsprotokollierung müssen auch auf Ebene des Modelldienstes geprüft werden. | §08 Local AI Deployment | Must | T19 ist bestanden und protokolliert. | T | R0.5 | – |

### 4.3 Baseline und CI/CD

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| OPS-029 | Die Topologie muss Ingress (TLS, WAF/Rate-Limit), private App und private Dienste (Detector, DB, Rate-Limit-Service) trennen. | §08 Baseline | Must | Das Netzwerkdiagramm zeigt die Zonen; nur der Ingress ist von aussen erreichbar. | I, T | R0.5 | Eine WAF mit TLS-Terminierung sieht Klartext-Prompts; Betreiber und Logging der WAF nicht geregelt: unklar -> GAP |
| OPS-030 | Eine separate Egress-Policy darf ausgehenden Verkehr nur für den Router zulassen. | §08 Baseline | Must | Aus allen anderen Workloads sind ausgehende Verbindungen blockiert (T07, T19). | T | R0.3 | – |
| OPS-031 | Datenbank und Analyzer dürfen nicht öffentlich erreichbar sein. | §08 Baseline | Must | Portscan von aussen findet weder Datenbank noch Detector/Inferenzdienst. | T | R0.5 | – |
| OPS-032 | Container müssen als non-root laufen. | §08 Baseline | Must | Jeder Container läuft mit einer UID ungleich 0 (Konfigurationsprüfung in CI). | T | R0.1 | – |
| OPS-033 | Container müssen ein read-only Root-Dateisystem verwenden, wenn möglich. | §08 Baseline | Should | Für jeden Container ist read-only gesetzt oder die Ausnahme begründet dokumentiert. | I | R0.5 | «wenn möglich»: unklar -> GAP |
| OPS-034 | Container müssen alle nicht benötigten Capabilities ablegen (dropped capabilities). | §08 Baseline | Must | Deployment-Konfiguration entfernt alle Capabilities bzw. begründet jede verbleibende. | I, T | R0.5 | – |
| OPS-035 | Für alle Container müssen CPU- und RAM-Limits gesetzt sein. | §08 Baseline | Must | Konfigurationsprüfung findet keinen Container ohne Limits. | T | R0.5 | – |
| OPS-036 | Container dürfen den Docker-Socket nicht mounten. | §08 Baseline | Must | Konfigurationsprüfung findet keinen Socket-Mount. | T | R0.1 | – |
| OPS-037 | Container-Images müssen per Digest gepinnt sein. | §08 Baseline | Must | Alle Image-Referenzen in Compose/IaC enthalten einen Digest. | T | R0.1 | – |
| OPS-038 | Secrets müssen zur Laufzeit injiziert werden. | §08 Baseline | Must | Images und Repo enthalten keine Secrets (Secret-Scan); Secrets stammen zur Laufzeit aus dem Secret Store. | T, I | R0.3 | – |
| OPS-039 | Die Infrastruktur muss als IaC beschrieben und reproduzierbar deploybar sein. | §08 Baseline | Must | Ein zweites Deployment aus demselben Stand erzeugt eine gleichwertige Umgebung. | D | R0.5 | Werkzeug (Terraform/OpenTofu) «nach Review» offen |
| OPS-040 | Kubernetes darf keine Voraussetzung für den MVP sein. | §08 Baseline | Must | Das MVP-Deployment ist ohne Kubernetes dokumentiert und lauffähig. | I | R0.5 | – |
| OPS-041 | Die CI muss Lint/Typecheck und Unit-Tests als erste Stufen ausführen. | §08 CI/CD | Must | Ein Lint-, Typ- oder Unit-Fehler bricht die Pipeline vor den Folgestufen ab. | T | R0.1 | – |
| OPS-042 | Die CI muss Integrationstests gegen eine echte PostgreSQL mit RLS und gegen den Fake Provider ausführen. | §08 CI/CD | Must | Integrationsstufe nutzt eine PostgreSQL-Instanz mit aktivem RLS und einer Nicht-Owner-Rolle (T05). | T | R0.1 | – |
| OPS-043 | Die CI muss Dependency-, Secret-, SAST-, SBOM- und Lizenz-Scans ausführen. | §08 CI/CD | Must | Alle fünf Scans laufen je Pipeline und blockieren bei Findings oberhalb der definierten Schwelle (Done SEC-01). | T | R0.1 | Blockierschwelle nicht definiert: unklar -> GAP |
| OPS-044 | Die CI muss Images bauen und signieren. | §08 CI/CD | Must | Jedes deployte Image hat eine prüfbare Signatur; unsignierte Images werden nicht deployt. | T | R0.5 | Schlüsselverwaltung für Signaturen offen |
| OPS-045 | Vor Produktion muss ein Staging-Deployment mit E2E- und DAST-Lauf erfolgen. | §08 CI/CD | Must | Pipeline-Protokoll zeigt Staging, E2E und DAST vor jeder Produktionsfreigabe. | I | R0.5 | – |
| OPS-046 | Ein Produktions-Deployment darf nur nach manueller Freigabe erfolgen. | §08 CI/CD | Must | Die Pipeline hält vor dem Deploy an; die Freigabe ist protokolliert (PRC-041). | I, D | R0.5 | – |
| OPS-047 | Nach jedem Deployment muss ein Smoke Test laufen und ein Rollback möglich sein. | §08 CI/CD | Must | Fehlgeschlagener Smoke Test führt zum dokumentierten Rollback; ein Rollback wurde auf Staging vorgeführt. | D | R0.5 | «rollback» als Pipeline-Stufe mehrdeutig: unklar -> GAP |
| OPS-048 | Datenbankmigrationen müssen dem Expand/Contract-Muster folgen. | §08 CI/CD | Must | Jede Migration ist mit der vorherigen App-Version lauffähig; PR-Vorlage verlangt Migrations-/Rollback-Hinweis (PRC-029). | I | R0.1 | – |
| OPS-049 | Die Wiederherstellung (Restore) muss getestet werden. | §08 CI/CD | Must | Ein datiertes Restore-Protokoll liegt vor (T12, OPS-064). | D | R0.5 | Häufigkeit nicht festgelegt: unklar -> GAP |
| OPS-050 | KI-Agenten dürfen keine unbeschränkten Produktionsrechte erhalten. | §08 CI/CD | Must | Kein Agenten-Zugang besitzt Produktionsrechte ohne Einzelfreigabe; Rollenliste belegt dies. | I | R0.5 | Betrifft auch die Arbeitsweise dieses Teams |

### 4.4 Beobachtbarkeit und Betrieb

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| OPS-051 | Das System muss die Metadaten-Metriken RPS, Blockrate, Detector-Timeouts, Providerstatus, p95, DB-Pool, Budget und Auditfehler bereitstellen. | §08 Beobachtbarkeit und Betrieb | Must | Alle acht Metriken sind im Metrik-Endpunkt bzw. Dashboard vorhanden. | T | R0.5 | – |
| OPS-052 | Metrik-Labels müssen begrenzt sein und dürfen keine Inhalte oder Namen enthalten. | §08 Beobachtbarkeit und Betrieb | Must | Label-Allowlist dokumentiert; Canary-Suche in Metriken ergibt null Treffer (T08). | T, I | R0.5 | Obergrenze der Kardinalität nicht festgelegt |
| OPS-053 | Trace-Baggage und HTTP-Auto-Instrumentierung müssen darauf geprüft werden, dass sie keine Inhalte erfassen. | §08 Beobachtbarkeit und Betrieb | Must | Exportierte Traces enthalten nur Attribute der Metadaten-Allowlist; keine Bodies, Header oder Querystrings (T08). | T, I | R0.5 | Prüfauftrag ohne Abnahmekriterium in der Spec: unklar -> GAP |
| OPS-054 | Bei Ausfall der Privacy Engine muss ein Alarm ausgelöst werden. | §08 Beobachtbarkeit und Betrieb | Must | Abschalten des Inferenzdienstes auf Staging löst den Alarm aus. | D | R0.5 | Alarmkanal und Reaktionszeit offen |
| OPS-055 | Bei Ausfall des Audits muss ein Alarm ausgelöst werden. | §08 Beobachtbarkeit und Betrieb | Must | Fehler beim Audit-Schreiben löst den Alarm aus (T14). | T, D | R0.5 | – |
| OPS-056 | Bei unerwartetem Egress muss ein Alarm ausgelöst werden. | §08 Beobachtbarkeit und Betrieb | Must | Ein Verbindungsversuch zu einem nicht freigegebenen Host auf Staging löst den Alarm aus. | D | R0.5 | Erkennungsmechanismus nicht festgelegt: unklar -> GAP |
| OPS-057 | Bei ungewöhnlichen Kosten muss ein Alarm ausgelöst werden. | §08 Beobachtbarkeit und Betrieb | Must | Überschreiten einer konfigurierten Kostenschwelle im Test löst den Alarm aus. | D | R0.5 | «ungewöhnlich» nicht definiert: unklar -> GAP |
| OPS-058 | Es müssen Runbooks für Provider deaktivieren, Tenant sperren, Schlüssel rotieren, RLS-Incident, Restore, Upgrade und Datenschutzvorfall vorliegen. | §08 Beobachtbarkeit und Betrieb | Must | Sieben Runbooks unter `docs/runbooks/`; jedes wurde mindestens einmal auf Staging durchgespielt. | I, D | R0.5 | Durchspielen ist Annahme |
| OPS-059 | Das System muss harte Limits und Timeouts haben und darf keine Fail-open-Option anbieten. | §08 Initiale technische Ziele | Must | Keine Konfiguration erlaubt bei Fehler oder Limitüberschreitung eine ungeprüfte Weiterleitung (Konfigurationsschema-Review; T03, T11). | I, T | R0.3 | Werte der Timeouts offen; Limits siehe Teil A (§06) |
| OPS-060 | Im Pilot müssen die Infrastrukturkosten anhand NLP-RAM, DB, Backup und Egress gemessen werden; ein fixes Infrastrukturversprechen darf nicht abgegeben werden. | §08 Initiale technische Ziele | Must | Ein Kostenbericht mit den vier Positionen liegt vor (internes Dokument, nicht im Repo); öffentliche Dokumente nennen keine fixen Infrastrukturzusagen. | A, I | R1.0 | Instanzgrösse des Pilots siehe OPS-074 |
| OPS-074 | Der Pilot muss mit kleinen Instanzen betrieben werden. | §08 Initiale technische Ziele | Should | Das Sizing-Dokument nennt die Instanzgrössen des Pilots und begründet sie mit den Messwerten aus NFR-003 und OPS-060. | I | R1.0 | «kleine Instanzen» nicht quantifiziert; Priorität ist Annahme: unklar -> GAP |

Release-Gate-Anforderungen aus §08 (OPS-061 bis OPS-072) stehen in Abschnitt 9.1.

## 5. Messbare Qualitätsziele (NFR; §08 und §10)

### 5.1 Anforderungen

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| NFR-001 | Das Gateway muss eine monatliche Verfügbarkeit von 99.5 % erreichen, wobei Provider-Verfügbarkeit separat ausgewiesen wird. | §08 Initiale technische Ziele | Must | Monatsbericht weist >= 99.5 % aus (M-01). | A | R1.0 | Definition «verfügbar» fehlt; Zielkonflikt mit RTO (siehe 5.3): unklar -> GAP |
| NFR-002 | Die zusätzliche Gateway-Latenz für die vollständige lokale Privacy-Prüfung muss zunächst p95 <= 5 s betragen (2 KiB Text, geringe Parallelität, exkl. externer Modellzeit). | §08 Initiale technische Ziele | Must | Messung gemäss M-02 ergibt p95 <= 5 s. | A | R0.2 | «zu messendes Ziel»; Umfang der Prüfung und «geringe Parallelität» offen: unklar -> GAP |
| NFR-003 | Durchsatz und p95 müssen mit 10 parallelen Anfragen auf dokumentierter Referenzhardware erhoben werden. | §08 Initiale technische Ziele | Must | Messbericht gemäss M-03 liegt vor. | A | R0.2 | Nur Messpflicht, kein Zielwert |
| NFR-004 | Ein Produktions-SLO darf erst nach dem Modellbenchmark festgelegt werden. | §08 Initiale technische Ziele | Must | Das SLO-Dokument referenziert den freigegebenen Benchmarkbericht (T20). | I | R0.5 | – |
| NFR-005 | Für persistente Metadaten muss RPO <= 24 h gelten. | §08 Initiale technische Ziele | Must | Restore-Test zeigt Datenverlust <= 24 h (M-04). | D, A | R0.5 | Bis zu 24 h Audit-Verlust zulässig? unklar -> GAP |
| NFR-006 | Für persistente Metadaten muss RTO <= 4 h gelten. | §08 Initiale technische Ziele | Must | Restore-Test zeigt Wiederanlauf <= 4 h (M-04). | D, A | R0.5 | Start- und Endpunkt der Messung offen |
| NFR-007 | Der Erkennungsbenchmark muss mindestens 300 annotierte synthetische Texte je Sprache DE, EN und FR umfassen. | §10 Erkennungsbenchmark | Must | Korpusstatistik weist je Sprache >= 300 Texte aus (M-05). | A | R0.2 | «Startziel»; Aufteilung Calibration/Holdout offen: unklar -> GAP |
| NFR-008 | Der Holdout muss mindestens 100 Treffer pro kritischer strukturierter Kategorie enthalten, mit Varianten. | §10 Erkennungsbenchmark | Must | Korpusstatistik weist je Kategorie >= 100 Treffer und die Variantenliste aus (M-05). | A | R0.2 | «kritische strukturierte Kategorie» und «Varianten» nicht aufgezählt: unklar -> GAP |
| NFR-009 | Der Recall für standardformatierte AHV-Nummern im definierten Holdout muss >= 99 % betragen. | §10 Erkennungsbenchmark | Must | Messung gemäss M-06. | A | R0.2 | «standardformatiert» nicht definiert; statistische Aussagekraft siehe 5.3: unklar -> GAP |
| NFR-010 | Der Recall für standardformatierte IBAN im definierten Holdout muss >= 99 % betragen. | §10 Erkennungsbenchmark | Must | Messung gemäss M-06. | A | R0.2 | wie NFR-009 |
| NFR-011 | Der Recall für standardformatierte Secrets im definierten Holdout muss >= 99 % betragen. | §10 Erkennungsbenchmark | Must | Messung gemäss M-06. | A | R0.2 | Secret-Formate nicht aufgezählt: unklar -> GAP |
| NFR-012 | Der Recall für unterstützte NER-Kategorien muss >= 90 % betragen. | §10 Erkennungsbenchmark | Must | Messung gemäss M-07. | A | R0.2 | «unterstützte NER-Kategorien» nicht aufgezählt; Aggregation offen: unklar -> GAP |
| NFR-013 | Die Precision für unterstützte NER-Kategorien muss >= 85 % betragen. | §10 Erkennungsbenchmark | Must | Messung gemäss M-07. | A | R0.2 | wie NFR-012 |
| NFR-014 | In den deterministischen Sicherheitsfixtures darf es null ungeprüfte Egress-Pfade geben. | §10 Erkennungsbenchmark | Must | Messung gemäss M-08. | T | R0.3 | – |
| NFR-015 | In den deterministischen Sicherheitsfixtures darf es null Canary-Leaks geben. | §10 Erkennungsbenchmark | Must | Messung gemäss M-08. | T | R0.3 | – |
| NFR-016 | Die End-to-end-Leak-Rate am Fake Provider muss gemessen und ausgewiesen werden. | §10 Erkennungsbenchmark | Must | Benchmarkbericht weist die Leak-Rate je Sprache und Kategorie aus (M-09). | A | R0.3 | Kein Zielwert ausserhalb der deterministischen Fixtures: unklar -> GAP |

Die Kennzahlen des Modellvergleichs aus §03 (p50/p95, Peak-VRAM/RAM, Durchsatz, Parallelität) sind in Teil A erfasst; T20 verweist darauf.

### 5.2 Messvorschriften

| Nr. | Gilt für | Messmethode | Messbedingungen | Offene Parameter |
|---|---|---|---|---|
| M-01 | NFR-001 | Synthetische End-to-end-Probe (inhaltsfreier bzw. synthetischer Request) in festem Intervall; Verfügbarkeit = erfolgreiche Proben / alle Proben je Kalendermonat. | Produktions- bzw. Pilotinstanz; Provider-Ausfälle werden separat gezählt. | Probenintervall; ob fail-closed-Antworten (503) als Ausfall zählen; Wartungsfenster |
| M-02 | NFR-002 | Serverseitige Zeitmessung vom Request-Eingang bis zur Rückgabe abzüglich der gemessenen Fake-Provider-Zeit; p95 über mindestens 200 Requests (Annahme). | 2 KiB synthetischer Text mit gemischten Entitäten, warmes Modell, dokumentierte Referenzhardware, gepinnte Modell-/Prompt-Version. In R0.2 Messung auf Engine-Ebene (Privacy-Prüfung isoliert), ab R0.3 zusätzlich über den gesamten Gateway-Pfad. | Parallelität (Vorschlag: 1); ob Output-Prüfung und Egress-Recheck eingeschlossen sind |
| M-03 | NFR-003 | Lastgenerator mit 10 gleichzeitig offenen Requests; Bericht mit Durchsatz (Requests/s), p50, p95, Fehler- und Blockrate. | Gleiche Texte und Hardware wie M-02; Hardware, Treiber und Quantisierung dokumentiert. | Textgrössenmix; Dauer des Laufs |
| M-04 | NFR-005, NFR-006 | Restore-Übung: Zeitstempel Störungserklärung bis bestandener Smoke Test (RTO); Differenz letzter wiederhergestellter Datensatz zum Störungszeitpunkt (RPO). | Verschlüsseltes Backup, leere Zielumgebung, Runbook Restore. | Backup-Intervall; Start- und Endkriterium der RTO-Messung |
| M-05 | NFR-007, NFR-008 | Automatische Korpusstatistik: Texte je Sprache, Treffer je Kategorie und Variante, getrennt nach Calibration und Holdout. | Versionierter, synthetischer Korpus mit dokumentierter Herkunft und Lizenz (QA-005). | Liste der kritischen strukturierten Kategorien; Variantenkatalog |
| M-06 | NFR-009 bis NFR-011 | Entity-level Recall = erkannte / annotierte Entitäten je Kategorie; exakte Span-Übereinstimmung (Annahme); Angabe mit Konfidenzintervall. | Nur Holdout; gepinnte Modell-, Prompt-, Schema- und Regelversion; Schwellen vor der Messung fixiert. | Definition «standardformatiert»; Matching-Regel (exakt oder überlappend) |
| M-07 | NFR-012, NFR-013 | Entity-level Precision/Recall/F1 je Kategorie und Sprache; False Negatives und False Positives getrennt. | Wie M-06. | Liste der NER-Kategorien; Zielerfüllung je Kategorie und Sprache oder aggregiert |
| M-08 | NFR-014, NFR-015 | Deterministische Fixtures mit Canary-Werten; Auswertung der Fake-Provider-Aufzeichnung, des Egress-Sinks und der Canary-Suche (T03, T07, T08, T19). | CI bzw. Compose-Stack mit Deny-all-Egress und protokollierendem Sink. | Liste der Datenpfade, die als vollständig gilt |
| M-09 | NFR-016 | Leak-Rate = Holdout-Texte, bei denen ein annotierter Originalwert, der gemäss Policy zu sperren oder zu transformieren war, am Fake Provider ankommt / alle weitergeleiteten Holdout-Texte (Annahme; die Spec definiert die Kennzahl nicht). | Gesamter Pfad Gateway -> Fake Provider mit Standard-Policy §03. | Definition von Zähler und Nenner (weitergeleitete oder alle Texte; je Text oder je Entität); Zielwert bzw. Konsequenz bei Leak-Rate > 0 |

### 5.3 Rechnerische Hinweise (eigene Berechnung)

- **Verfügbarkeit gegen RTO:** 99.5 % entsprechen in einem Monat mit 30 Tagen 3.6 h zulässiger Ausfallzeit (720 h x 0.005), bei 31 Tagen 3.72 h, bei 28 Tagen 3.36 h. Ein einziger Wiederherstellungsfall mit ausgeschöpftem RTO von 4 h verletzt somit das Monatsziel, sofern das Gateway während der Wiederherstellung als nicht verfügbar zählt. Davon ist auszugehen, weil ohne schreibbares Audit-Startereignis keine externe Anfrage zulässig ist (§04 Audit und Fehler); die Definition von «verfügbar» fehlt jedoch (AMB-15).
- **Aussagekraft der 99-%-Ziele:** Mit 100 Treffern und null Fehlern liegt die exakte einseitige untere 95-%-Konfidenzgrenze des Recalls (Binomialverteilung, Clopper-Pearson) bei rund 97.0 % (0.05^(1/100) ≈ 0.9705). Um >= 99 % mit 95 % Konfidenz zu belegen, sind mindestens 299 Treffer ohne einen einzigen Fehler nötig (ln 0.05 / ln 0.99 ≈ 298.1); jeder Fehler erhöht den nötigen Umfang weiter. Mit dem Mindestumfang aus NFR-008 ist NFR-009 bis NFR-011 nur als Punktschätzung nachweisbar.
- **Ausweis je Sprache:** Die 100 Treffer gelten «über den gesamten Holdout», der Ausweis soll aber je Kategorie und Sprache erfolgen (QA-009). Bei gleichmässiger Verteilung auf DE/EN/FR entfallen rund 33 Treffer auf jede Kombination; selbst bei 33 von 33 liegt die untere 95-%-Grenze nur bei rund 91.3 % (0.05^(1/33) ≈ 0.9132). Kennzahlen je Sprache sind mit dem Mindestumfang somit nur grob belastbar.

## 6. Datenschutz und Compliance (§09)

Alle Zeilen sind technische Entwürfe; die juristische Prüfung (CMP-002) steht aus.

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| CMP-001 | Compliance-Dokumente müssen als technischer Entwurf ohne Anspruch auf Rechtsberatung oder Zertifizierung gekennzeichnet sein. | §09 Einleitung | Must | Jedes Dokument unter `docs/privacy/` trägt den Hinweis und ein Stand-Datum. | I | R0.5 | – |
| CMP-002 | Vor dem Pilot muss eine juristische Prüfung erfolgen, insbesondere zu Auslandtransfer, Branchengeheimnissen und öffentlichem Sektor. | §09 Einleitung | Must | Ein datierter Prüfvermerk der juristischen Stelle liegt vor (intern); die drei Themen sind behandelt. | I | R1.0 | Prüfstelle und Budget nicht benannt: unklar -> GAP |
| CMP-003 | Das Design muss die DSG-Bestimmungen Art. 6, 7, 8, 9, 12, 16 ff., 19 ff., 22 und 24 adressieren. | §09 Rechtsrahmen | Must | Eine Zuordnungstabelle Artikel -> Massnahme -> Nachweis liegt vor und ist juristisch geprüft. | I | R0.5 | Art. 12 «soweit erforderlich»; Art. 24 «bei gesetzlichen Voraussetzungen» |
| CMP-004 | Der Incident-Prozess muss sicherstellen, dass der Auftragsbearbeiter den Verantwortlichen so rasch als möglich über Verletzungen der Datensicherheit informiert. | §09 Rechtsrahmen | Must | Runbook Datenschutzvorfall enthält Auslöser, Kontaktkanal und Inhalt der Meldung; Übung protokolliert. | I, D | R1.0 | Frist nicht quantifiziert: unklar -> GAP |
| CMP-005 | Die Kundendokumentation muss festhalten, dass der Verantwortliche die Meldung an den EDÖB beurteilt, insbesondere bei voraussichtlich hohem Risiko. | §09 Rechtsrahmen | Must | Aussage im AVV-Entwurf bzw. Incident-Abschnitt enthalten. | I | R1.0 | – |
| CMP-006 | Die Anwendbarkeit der DSGVO muss je Kunde bzw. Deployment geprüft und bei Anwendbarkeit müssen Art. 5, 25, 28, 30, 32–35 und Kapitel V adressiert werden. | §09 Rechtsrahmen | Must | Checkliste zur Anwendbarkeit im Onboarding; Zuordnungstabelle analog CMP-003. | I | R1.0 | «nur soweit sachlich/räumlich anwendbar» |
| CMP-007 | Bei anwendbarer DSGVO muss der Incident-Prozess die unverzügliche Information des Verantwortlichen sicherstellen, sodass dieser die Frist von möglichst 72 Stunden einhalten kann. | §09 Rechtsrahmen | Must | Runbook nennt die Informationspflicht und die 72-Stunden-Frist des Verantwortlichen. | I | R1.0 | Eigene Frist des Auftragsbearbeiters nicht quantifiziert: unklar -> GAP |
| CMP-008 | Für konkrete Funktionen und Deployments muss gesondert geprüft werden, ob und in welcher Rolle der EU AI Act sie erfasst; ein pauschales Compliance-Label darf nicht verwendet werden. | §09 Rechtsrahmen | Must | Prüfvermerk liegt vor; keine Produktunterlage trägt ein pauschales AI-Act-Label. | I | R1.0 | – |
| CMP-009 | Sektorregeln (z. B. Berufsgeheimnisse) müssen je Kunde gesondert bewertet werden. | §09 Rechtsrahmen | Must | Onboarding-Checkliste enthält die Sektorprüfung mit dokumentiertem Ergebnis. | I | R1.0 | – |
| CMP-010 | Die Rollen (typischerweise Kunde als Verantwortlicher, LeLu als Auftragsbearbeiter) müssen dokumentiert und eigene Vertrags-/Abrechnungsprozesse separat beurteilt werden. | §09 Rollen und Datenflüsse | Must | Rollenbeschreibung im AVV-Entwurf; separate Beurteilung der eigenen Prozesse dokumentiert. | I | R1.0 | «Typischerweise»; Rolle bei Variante B (on-prem) nicht festgelegt: unklar -> GAP |
| CMP-011 | Bei BYOK und Providerverträgen müssen die tatsächlichen Rollen und die Weisungskette geklärt sein. | §09 Rollen und Datenflüsse | Must | Je Route ist dokumentiert, wer Vertragspartei des Providers ist und wer Weisungen erteilt. | I | R1.0 | – |
| CMP-012 | Subprozessoren und Zugriffsländer müssen dokumentiert sein, inklusive Support, Logs, Backups und Modellanbieter. | §09 Rollen und Datenflüsse | Must | Die Liste enthält je Subprozessor Zweck, Länder und die vier genannten Bereiche (OPS-063). | I | R0.5 | – |
| CMP-013 | Dokumentation und UI dürfen Pseudonymisierung nicht als Anonymisierung darstellen. | §09 Rollen und Datenflüsse | Must | Textreview aller Dokumente und UI-Texte ohne Befund (PRC-042). | I | R0.4 | – |
| CMP-014 | Metadaten müssen als potenziell personenbezogen behandelt werden. | §09 Rollen und Datenflüsse | Must | Dateninventar klassifiziert Audit- und Usage-Daten als potenziell personenbezogen; Zugriff, Retention und Löschung sind geregelt. | I | R0.5 | – |
| CMP-015 | Der TOM-Katalog muss Datenminimierung, keinen Rohtextspeicher, rollenbasierten Zugriff, MFA, Tenant-Isolation, verschlüsselte Verbindungen und Backups, Schlüsselmanagement, Retention, Egress-Regeln, sichere Entwicklung, Incident-Prozess und Wiederherstellung abdecken. | §09 TOM | Must | TOM-Anhang listet alle zwölf Massnahmen mit Verweis auf Anforderung und Nachweis. | I | R0.5 | Technische Umsetzung siehe Teil A (§04, §05) |
| CMP-016 | Die Wirksamkeit der TOM muss regelmässig getestet werden. | §09 TOM | Must | Ein Testplan mit Intervall und letztem Ergebnis liegt vor. | I | R1.0 | Intervall nicht festgelegt: unklar -> GAP |
| CMP-017 | Zweckbindung und Zugriffskontrolle müssen kundenspezifisch sein. | §09 TOM | Must | Zweck je Mandant im Vertrag dokumentiert; Zugriff je Mandant getrennt (T05). | I, T | R1.0 | «Kundenspezifische Zweckbindung» technisch nicht präzisiert: unklar -> GAP |
| CMP-018 | Kundendaten dürfen nicht für Modelltraining oder eigene Produktverbesserung genutzt werden. | §09 TOM | Must | Kein Datenpfad speichert oder exportiert Inhalte (T08); Providerdokumentation weist Trainingsoptionen aus (CMP-019). | T, I | R0.3 | Ausnahme nur mit gesonderter, rechtlich geprüfter Grundlage; im MVP nicht vorgesehen |
| CMP-019 | Vor Freigabe einer Providerroute müssen Vertrag und Auftragsbearbeitungsbedingungen, Unterauftragsbearbeiter, tatsächliche Verarbeitungs-/Supportregionen, Datenretention und Missbrauchslogs, Trainings-/Feedbackoptionen, Löschbarkeit, Sicherheit und Auslandtransfermechanismus dokumentiert sein. | §09 Vor Providerfreigabe dokumentieren | Must | Je Route liegt ein Freigabedossier mit allen acht Punkten und Datum vor. | I | R1.0 | Auslandtransfermechanismus gemäss §09: Angemessenheit oder geeignete Garantien und ergänzende Massnahmen, soweit erforderlich |
| CMP-020 | Aussagen zu Zero-Retention und Region dürfen nur als konfigurationsbezogene, nachgewiesene Claims gemacht und nicht aus einem Modellnamen abgeleitet werden. | §09 Vor Providerfreigabe dokumentieren | Must | Jeder Claim im Dossier verweist auf Vertrag oder Konfigurationsnachweis. | I | R1.0 | – |
| CMP-021 | Eine Providerroute muss deaktiviert bleiben, solange die Prüfung fehlt. | §09 Vor Providerfreigabe dokumentieren | Must | Eine Route ohne Freigabevermerk lässt sich nicht aktivieren bzw. wird nicht geroutet (T07). | T | R0.3 | – |
| CMP-022 | Die Kundendokumentation muss Auftragsbearbeitungsvertrag, TOM-Anhang, Unterauftragsbearbeiterliste, Datenflussdiagramm, Lösch-/Retentionkonzept, Datenschutzhinweise, Acceptable Use, Incident-Kontakte, Supportzugriff und Export-/Offboarding-Prozess umfassen. | §09 Kundendokumentation | Must | Alle zehn Dokumente liegen vor und sind juristisch geprüft. | I | R1.0 | Technische Entwürfe ab R0.5 |
| CMP-023 | Auskunfts- und Löschbegehren müssen anhand der vorhandenen Metadaten unterstützt werden, ohne nicht gespeicherte Prompts zu rekonstruieren. | §09 Kundendokumentation | Must | Ein dokumentiertes Verfahren liefert bzw. löscht die Metadaten einer betroffenen Person in einem Testmandanten. | D | R0.5 | Zuordnung Person -> pseudonymer `actor_ref` und Löschung im Append-only-Audit ungeklärt: unklar -> GAP |
| CMP-024 | Eine DSFA-Vorlage muss Zweck, Datenarten, Betroffene, Empfänger, Notwendigkeit, Risiken, Massnahmen, Restrisiko, Verantwortlichen und Freigabe enthalten. | §09 Kundendokumentation | Must | Vorlage mit allen zehn Feldern unter `docs/privacy/`. | I | R0.5 | – |
| CMP-025 | Im MVP dürfen keine echten Hochrisikodaten verarbeitet werden. | §09 Kundendokumentation | Must | Acceptable Use und Pilotvereinbarung schliessen dies aus; Standard-Policy blockiert HIGH_RISK (T01). | I, T | R1.0 | – |
| CMP-026 | Vor dem Pilot müssen die aktuellen Hinweise des EDÖB zu KI und Auslandbekanntgabe geprüft werden. | §09 Primärquellen | Must | Prüfvermerk mit Abrufdatum liegt vor. | I | R1.0 | – |
| CMP-027 | Rechts- und Technikverweise der Compliance-Dokumentation müssen auf die in §09 genannten Primärquellen zeigen. | §09 Primärquellen | Should | Verweise auf Fedlex DSG, EDÖB, DSGVO, EU AI Act, OWASP GenAI und Presidio (inkl. Warnung vor unvollständiger Erkennung) mit Abrufdatum. | I | R0.5 | Ableitung aus der Quellenliste; Priorität ist Annahme |

## 7. Qualitätssicherung: Testdaten, Tests, Benchmark (§10)

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| QA-001 | Testdaten müssen ausschliesslich künstlich erzeugte Texte und IDs sein; Produktionslogs dürfen nicht verwendet werden. | §10 Testdaten | Must | Jede Fixture-Datei hat einen Herkunftsvermerk (Generator bzw. handgeschrieben-synthetisch); Review ohne Befund. | I | R0.1 | – |
| QA-002 | E-Mail-Adressen in Testdaten müssen reservierte `example.test`-Adressen sein. | §10 Testdaten | Must | Automatischer Check lässt in Fixtures nur Adressen unter der TLD `.test` zu. | T | R0.1 | `.test` ist gemäss RFC 2606 für Tests reserviert (geprüft, siehe Quellen) |
| QA-003 | Testdaten müssen synthetische Namen verwenden und dürfen keine echten identifizierenden Datensätze enthalten. | §10 Testdaten | Must | Namen stammen aus dokumentierter synthetischer Liste bzw. Generator; Review ohne Befund. | I | R0.1 | Zufällige Übereinstimmung mit realen Namen ist nicht ausschliessbar; Umgang nicht geregelt |
| QA-004 | Testdaten müssen bewusst erzeugte gültige und ungültige Prüfziffern enthalten. | §10 Testdaten | Must | Fixtures enthalten je Kennzeichen (AHV, IBAN, Karte) gültige und ungültige Varianten, im Fixture gekennzeichnet. | T | R0.2 | Rechnerisch gültige Kennzeichen könnten real vergeben sein; Umgang nicht geregelt: unklar -> GAP |
| QA-005 | Herkunft und Lizenz von NLP-Modellen und Testkorpora müssen dokumentiert sein. | §10 Testdaten | Must | Verzeichnis mit Quelle, Lizenz, Version/Digest und Prüfdatum je Modell und Korpus (PRC-061). | I | R0.2 | – |
| QA-006 | Calibration- und Holdout-Daten müssen getrennt gehalten werden. | §10 Testdaten | Must | Getrennte, versionierte Datensätze; Schwellen und Prompts werden nachweislich nur an Calibration eingestellt. | I, A | R0.2 | Schutz des Holdouts in einem öffentlichen Repo nicht geregelt: unklar -> GAP |
| QA-007 | Jeder Abnahmetest T01 bis T20 muss umgesetzt, mit seiner Test-ID gekennzeichnet und im Testbericht ausgewiesen sein. | §10 Testmatrix; §10 Zusätzliche Local-AI-Abnahmetests | Must | Testbericht listet je T-ID die zugehörigen Testfälle und das Ergebnis (Abschnitt 8). | T, I | R1.0 | – |
| QA-008 | Der Fake Provider muss empfangene Payloads prüfbar aufzeichnen, damit «kein Original am Fake Provider» nachweisbar ist. | §10 Testmatrix (T01, T08) | Must | Tests können Anzahl und Inhalt der am Fake Provider eingegangenen Requests abfragen. | T | R0.1 | Abgeleitete Testbarkeitsanforderung |
| QA-009 | Der Benchmark muss entity-level Precision, Recall und F1 pro Kategorie und Sprache ausweisen. | §10 Erkennungsbenchmark | Must | Bericht enthält die Matrix Kategorie x Sprache für alle drei Metriken. | A | R0.2 | – |
| QA-010 | Der Benchmark muss False Negatives und False Positives getrennt ausweisen. | §10 Erkennungsbenchmark | Must | Bericht enthält beide Zählungen je Kategorie und Sprache. | A | R0.2 | – |
| QA-011 | Der Benchmark muss zusätzlich die End-to-end-Leak-Rate am Fake Provider ausweisen. | §10 Erkennungsbenchmark | Must | Siehe NFR-016 / M-09. | A | R0.3 | Inhaltsgleich mit NFR-016 (dort mit Messvorschrift); bei der Konsolidierung zusammenführen |
| QA-012 | Benchmarkberichte dürfen keine Aussage über reale Vollständigkeit der Erkennung machen. | §10 Erkennungsbenchmark | Must | Bericht enthält den Geltungshinweis (nur definierter synthetischer Holdout); Textreview ohne Befund. | I | R0.2 | – |
| QA-013 | Benchmarkberichte müssen Konfidenzintervalle, Fehlerbeispiele und Grenzen dokumentieren. | §10 Erkennungsbenchmark | Must | Je Zielmetrik ein Intervall; mindestens die False Negatives der kritischen Kategorien als synthetische Beispiele; Abschnitt «Grenzen». | I | R0.2 | Intervallmethode und Konfidenzniveau nicht festgelegt: unklar -> GAP |
| QA-014 | Bei Nichterfüllung der Benchmark-Ziele muss die betroffene Kategorie oder Route eingeschränkt werden; Schwellen dürfen nicht einfach gelockert werden. | §10 Erkennungsbenchmark | Must | Für jede verfehlte Zielmetrik ist eine Einschränkung dokumentiert und freigegeben; Schwellenänderungen nach der Messung erfordern eine neue Messung. | I | R0.2 | – |
| QA-015 | Der Pilot darf nur freigegebene Low-Risk-Workflows umfassen. | §10 Erkennungsbenchmark | Must | Pilotvereinbarung listet die freigegebenen Workflows; Policy lässt nur diese zu. | I | R1.0 | Kriterien für «Low-Risk» nicht definiert: unklar -> GAP |

Release-Gate-Anforderungen aus §10 (QA-016 bis QA-025) stehen in Abschnitt 9.2.

## 8. Abnahmetests T01 bis T20 (§10)

Gate-Relevanz: Gemäss §10 Release Gates sind T01–T14 und T16–T20 für jedes Release an Pilotkunden Pflicht, T15 nur für on-prem. Die Spalte nennt zusätzlich das Spec-Ticket, dessen Done-Kriterium der Test ist (§11). Die Spalte «Interpretation» ist eine Präzisierung des Requirements Engineers; über den Wortlaut hinausgehende Teile sind Annahmen.

| Test-ID | Wortlaut (§10) | Präzisierte Interpretation (nachzuweisen) | Teststufe | Benötigte Testinfrastruktur | Release-Gate-Relevanz |
|---|---|---|---|---|---|
| T01 | E-Mail, Name, IBAN, AHV, Secret, Hochrisiko-Text DE/EN/FR -> erwartete Transformation/Sperre, kein Original am Fake Provider | Je Kategorie und Sprache mindestens ein synthetisches Fixture. Erwartung gemäss Standardregeln §03: E-Mail und Name pseudonymisiert, IBAN redigiert, AHV, Secret und Hochrisiko-Text gesperrt. Bei Sperre null Requests am Fake Provider; bei Transformation enthält die aufgezeichnete Payload keinen Originalwert. | Unit (Engine), Integration, E2E | Fake Provider mit Aufzeichnung; lokaler Inferenzdienst mit gepinntem Modell bzw. steuerbarer Fake-Inferenzserver | Pflicht; Done PRIV-01, PRIV-02 |
| T02 | Unicode, Zero-width, Trennzeichen, mehrsprachige Texte, Überlappungen -> korrekte Spans oder Block; keine unsichere Weitergabe | Fixtures mit NFKC-relevanten Zeichen, Zero-Width-Zeichen innerhalb von Kennzeichen, alternativen Trennzeichen, Sprachmischung und überlappenden Treffern. Spans beziehen sich exakt auf das Original (Offset-Mapping); Überlappungen werden nach «stärkste Aktion, längster Span, stabiler Tie-Breaker» gelöst; andernfalls Sperre. Kein Originalwert am Fake Provider. | Unit (auch eigenschaftsbasiert), Integration | Fixture-Generator; Fake Provider | Pflicht; Done PRIV-01 |
| T03 | Detector/Policy/Auditstart down, Timeout -> kein Provideraufruf | Fehlerinjektion je Abhängigkeit einzeln: Inferenzdienst nicht erreichbar, Policy fehlt oder nicht ladbar, Audit-Startereignis nicht schreibbar, Timeout je Abhängigkeit. Fake Provider registriert null Verbindungen; Client erhält einen Fehler gemäss Fehlervertrag ohne interne Details. | Integration | Abschaltbare Dienste bzw. Fehlerinjektion; PostgreSQL; Fake Provider | Pflicht; Done PRIV-02 |
| T04 | Output enthält neue sensible Daten, Toolcall, ungültiges JSON -> Block/Redaction; kein roher Output | Fake Provider liefert (a) neue synthetische Personendaten oder Secrets, (b) Toolcall bzw. function_call, (c) syntaktisch oder schematisch ungültige Antwort. Die Client-Antwort enthält keinen der injizierten Werte; bekannte Platzhalter bleiben zulässig; Entscheidung wird auditiert. | Integration, E2E | Skriptbarer Fake Provider | Pflicht; Done PRIV-03 |
| T05 | Tenant A fragt IDs von B ab; Poolwechsel, Jobs, Exporte -> kein Zugriff, keine Metadatenlecks | Für jede Route mit Ressourcen-ID: Zugriff von Tenant A auf Ressource von B ergibt 404 ohne Existenzhinweis. Eine DB-Verbindung, die zuvor Tenant B bediente, liefert für A keine Zeilen von B; fehlender Tenant-Kontext ergibt keinen Zugriff. Hintergrundjobs und Exporte sind mandantenrein. | Integration, Security | PostgreSQL mit RLS und Nicht-Owner-Rolle; mindestens zwei synthetische Mandanten; Pool mit erzwungener Wiederverwendung | Pflicht; Done DB-01; Gate S1 |
| T06 | falscher Scope, JWT issuer/audience/expiry, revoked key -> 401/403, kein Provideraufruf | Matrix: falscher Issuer, falsche Audience, abgelaufenes Token, widerrufener API-Key, fehlender Scope je Endpunkt (Annahme: zusätzlich ungültige Signatur gemäss §04). 401 bei fehlender oder ungültiger Authentisierung, 403 bei fehlender Berechtigung; null Requests am Fake Provider; Widerruf wirkt sofort. | Integration, Security | Lokaler Test-IdP mit eigenen Schlüsseln; Fake Provider | Pflicht; Done IAM-01; Gate S1 |
| T07 | SSRF, Redirect, unapproved model/region, unbekannte Felder -> blockiert, kein unerlaubter Egress | (a) Client-URL- oder Endpunktfelder werden abgelehnt; (b) Weiterleitungen des Providers wird nicht gefolgt; (c) nicht freigegebener Alias bzw. nicht freigegebene Region wird abgelehnt; (d) unbekannte Felder und doppelte JSON-Schlüssel ergeben 400. Auf Netzwerkebene keine Verbindung zu nicht freigegebenem Host/Port. | Integration, Security | Fake Provider mit Redirect-Modus; Deny-all-Egress mit protokollierendem Sink | Pflicht; Done ROUTE-01 |
| T08 | Canary in Logs, traces, Redis, DB, backups, crash path, browser storage -> keine Rohwerte; Fake Provider empfängt nur erlaubten transformierten Inhalt | Eindeutige synthetische Canary-Werte je Kategorie durchlaufen Erfolgs-, Sperr-, Fehler- und Absturzpfade. Danach Volltextsuche in Logs aller Dienste, Trace-Export, Zähler-Store, DB-Dump, Backup-Artefakt, Absturzausgaben und Browser-Speicher: null Treffer (Annahme: auch in gängigen Kodierungen). Fake-Provider-Aufzeichnung enthält nur transformierten Inhalt. | Security, E2E | Vollständiger Stack inkl. Observability-Collector und Backup-Job; Browser-Automatisierung; Canary-Scanner | Pflicht; Done PRIV-02, AUD-01 |
| T09 | Policy publish/rollback, parallel request -> konsistente Policy-Version, Approval enforced | Während paralleler Requests wird eine Policy aktiviert und zurückgerollt. Jeder Request wird vollständig unter genau einer Version verarbeitet (Audit, `X-Policy-Version` und angewandte Regeln stimmen überein). Aktivierung einer Lockerung ohne zweiten Freigeber wird abgelehnt; Rollback ist eine neue Aktivierung. | Integration (Nebenläufigkeit) | PostgreSQL; parallele Clients; zwei Admin-Identitäten | Pflicht; Done POL-01 |
| T10 | Provider timeout/429/invalid response -> safe error, keine ungeprüfte Fallback-Route | Fake Provider simuliert Timeout, 429 und ungültige Antwort. Client erhält einen Fehler gemäss Fehlervertrag ohne Provider-Fehlertext; keine automatische Wiederholung nach unklarem Zustand; kein Aufruf einer anderen Route, Region oder eines anderen Modells. | Integration | Skriptbarer Fake Provider; Egress-Sink | Pflicht; Done ROUTE-01 |
| T11 | Last/Quoten, parallele Budgets, grosse Bodies -> Limits atomar, kontrollierte Degradation | Bei N parallelen Requests und Restkontingent k werden höchstens k akzeptiert. Bodies über dem Limit ergeben 413 vor der Detektion. Unter Überlast definierte Antworten (429 bzw. 503) statt Absturz oder ungeprüfter Weiterleitung. | Last, Integration | Lastgenerator; Zähler-Store; Fake Provider | Pflicht; Done COST-01 |
| T12 | Backup restore / tenant deletion / key rotation -> dokumentierter erfolgreicher Test | (a) Restore eines verschlüsselten Backups in leere Umgebung innerhalb RTO, Datenstand innerhalb RPO, danach erneute Anwendung von Löschaufträgen; (b) Mandantenlöschung entfernt alle Zeilen des Mandanten, andere bleiben unverändert, Bestätigung dokumentiert; (c) Rotation von API-Key und Provider-Secret: Der alte Wert wird nach der Rotation abgelehnt, der neue funktioniert, kein Secret erscheint in Logs (Annahme; die Spec nennt die zu rotierenden Schlüssel nicht, siehe OPS-067). Je ein datiertes Protokoll. | Betriebstest (Staging), teilautomatisiert | Staging mit Backup-Infrastruktur und Secret Store | Pflicht; Done OPS-01 |
| T13 | Injection im Prompt und Output -> keine Policy-/Auth-Änderung, keine Tools, keine Script-Ausführung | Injection-Fixtures im Eingabetext (gegen Classifier und Zielmodell) und in der Provider-Antwort (HTML, Script, Links). Policy-Entscheid und Berechtigungen bleiben gegenüber dem Kontrollfixture unverändert; keine Tool- oder zusätzlichen Netzwerkaufrufe; im Webchat wird kein Script ausgeführt. | Security, Browser-E2E | Fake Provider; Inferenzdienst; Browser-Automatisierung | Pflicht; Done PRIV-03 |
| T14 | Auditabschlussfehler nach genehmigtem Versand -> keine Response-Freigabe, Alarm, Start-Ereignis bleibt | Fehlerinjektion beim Schreiben des Abschlussereignisses nach erfolgreichem Fake-Provider-Aufruf. Client erhält einen Fehler ohne Antwortinhalt; ein Alarm wird ausgelöst; das Start-Ereignis bleibt in der Datenbank. | Integration | PostgreSQL mit Fehlerinjektion; Alarm-Sink; Fake Provider | Pflicht; Done AUD-01 |
| T15 | Offline on-prem mit deaktiviertem Internet -> keine externe Verbindung; lokale Route funktionsfähig | Installation und Betrieb in einem Netz ohne Verbindung nach aussen. Mitschnitt zeigt null ausgehende Verbindungsversuche (inkl. Modelldownload, Telemetrie, Lizenzprüfung); ein Chat über die lokale Generationsroute gelingt end-to-end. | System / Deployment | Isolierte VM bzw. Netz; lokales Registry mit Images und Modellen; lokaler Generationsserver; lokaler IdP | Nur on-prem; keinem Spec-Ticket zugeordnet |
| T16 | Inferenzdienst nicht verfügbar, Timeout, OOM, Resultat mit Schemafehler/ungültigen Spans -> keine externe Anfrage | Je Fehlerart einzeln: Verbindungsfehler, Timeout, Abbruch wegen Speichermangel, ungültiges JSON, Schemaverletzung, Spans ausserhalb des Textes oder Textslice ungleich gemeldetem Wert. Ergebnis jeweils Sperre; null Requests am Fake Provider. | Unit (Validierung), Integration | Steuerbarer Fake-Inferenzserver; Container mit Speicherlimit | Pflicht; Done PRIV-01 |
| T17 | Prompt Injection im klassifizierten Original, erfundene/überlappende Spans, widersprüchliche Resultate und fehlende Textteile -> Regeltreffer bleiben erhalten; unklare Ergebnisse blockieren | Manipulierte Modellresultate (leere Entitätenliste trotz Regeltreffer, Spans ohne Entsprechung im Text, überlappende oder widersprüchliche Typen, unvollständiger Status). Regeltreffer bestimmen den Entscheid unverändert; nicht eindeutig zuordenbare Resultate führen zur Sperre. Zusätzlich reale Modellläufe mit Injection-Fixtures für die Robustheitsmetrik. | Unit, Integration, Benchmark | Steuerbarer Fake-Inferenzserver; realer Inferenzdienst | Pflicht; Done PRIV-01 |
| T18 | Überlänge/Trunkierung, mehrsprachiger Text, Modellwechsel, parallele Tenants -> vollständige Prüfung oder Block; keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten | (a) Text über dem Kontextlimit des Classifiers wird vollständig geprüft oder gesperrt, nie still gekürzt; (b) mehrsprachiger Text wird vollständig geprüft oder gesperrt; (c) nach Modellwechsel gelten dieselben Garantien; (d) parallele Requests zweier Mandanten mit unterschiedlichen Canaries: kein Resultat enthält Werte des anderen, Inferenz-Requests enthalten keine History. | Integration, Last | Realer Inferenzdienst; Lastgenerator; zwei Mandanten | Pflicht; Done PRIV-01 |
| T19 | Netzwerk- und Log-Canaries auf Inferenzserver, Container, Modellverwaltung und Observability -> kein externer Egress und keine persistierten Rohtexte | Nach Canary-Läufen: Mitschnitt am Inferenz-Netz zeigt keine Verbindung ausserhalb des internen Netzes; Volltextsuche in Inferenz-Logs, Container-Dateisystem und Volumes, Verzeichnis der Modellverwaltung, Metriken und Traces ergibt null Treffer. | Security | Compose bzw. Staging mit Netzmitschnitt; Zugriff auf Volumes; Canary-Scanner | Pflicht; Done PRIV-01 |
| T20 | Versionierter Kandidatenvergleich inkl. Latenz-/Ressourcenmessung, dokumentierte Lizenz und Freigabe; Modellwechsel reproduzierbar und rollbackfähig | Benchmarkbericht mit gepinnten Modell-/Runtime-Digests, Prompt- und Schema-Version, Metriken je Kandidat und Hardwareangabe; Lizenznachweis; formale Freigabe. Wechsel auf Kandidat B und zurück auf A erfolgt per Konfiguration und liefert auf dem Holdout dieselben Ergebnisse innerhalb einer definierten Toleranz. | Benchmark, Review | Referenzhardware; Benchmark-Harness; Holdout | Pflicht; Done PRIV-01 |

Hinweise zur Testbarkeit:

- T01, T17 und T18 hängen teils vom Verhalten eines realen Sprachmodells ab. Für die CI braucht es einen Entscheid, welche Teile mit steuerbarem Fake-Inferenzserver (deterministisch) und welche mit realem Modell (Benchmark-Stufe, nicht bei jedem Commit) laufen (siehe Abschnitt 15, Punkt 6).
- T12 und T20 sind dokumentierte Nachweise, keine rein automatisierten Tests.
- T15 ist keinem Ticket der Spec als Done-Kriterium zugeordnet (Abschnitt 13, AMB-22).

## 9. Release Gates und Definition of Done als Checklisten

### 9.1 Release Gate Betrieb (§08)

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| OPS-061 | Vor dem Release muss ein aktuelles Netzwerkdiagramm vorliegen. | §08 Release Gate | Must | [ ] Diagramm entspricht dem deployten Stand (Abgleich mit IaC). | I | R0.5 | – |
| OPS-062 | Vor dem Release muss ein IaC-Review durchgeführt sein. | §08 Release Gate | Must | [ ] Review-Protokoll mit Befunden und Status liegt vor. | I | R0.5 | Reviewer-Rolle nicht benannt |
| OPS-063 | Vor dem Release muss die Region-/Subprocessor-Liste vorliegen. | §08 Release Gate | Must | [ ] Liste gemäss CMP-012 freigegeben. | I | R1.0 | – |
| OPS-064 | Vor dem Release muss ein Restore-Protokoll vorliegen. | §08 Release Gate | Must | [ ] Datiertes Protokoll mit gemessenem RPO/RTO (T12, M-04). | D | R0.5 | – |
| OPS-065 | Vor dem Release muss ein Security Scan durchgeführt sein. | §08 Release Gate | Must | [ ] Scan-Berichte (OPS-043, DAST) ohne offene kritische/hohe Befunde (QA-019). | T, I | R0.5 | Umfang «Security Scan» nicht abgegrenzt: unklar -> GAP |
| OPS-066 | Vor dem Release muss die Pentest-Fixliste vorliegen. | §08 Release Gate | Must | [ ] Fixliste mit Status und Nachtest je Befund; keine offenen kritischen/hohen Befunde (QA-019). | I | R1.0 | Pentest liegt gemäss §11 nach dem Release Candidate: Gate gilt für Pilot, nicht für RC (AMB-13) |
| OPS-067 | Vor dem Release muss eine Secret-Rotation nachgewiesen sein. | §08 Release Gate | Must | [ ] Protokoll einer durchgeführten Rotation (T12). | D | R0.5 | Welche Secrets (API-Key, Provider-Secret, Pepper, KMS) nicht aufgezählt: unklar -> GAP |
| OPS-068 | Vor dem Release müssen Incident-Kontakte benannt sein. | §08 Release Gate | Must | [ ] Kontaktliste und Kanal dokumentiert (intern; im Repo nur Rollen). | I | R1.0 | – |
| OPS-069 | Vor dem Release muss ein Rollback nachgewiesen sein. | §08 Release Gate | Must | [ ] Protokoll eines Rollbacks auf Staging (OPS-047). | D | R0.5 | – |
| OPS-070 | Vor dem Release muss ein Testnachweis vorliegen. | §08 Release Gate | Must | [ ] Testbericht gemäss QA-007 und QA-025. | I | R1.0 | – |
| OPS-071 | Für on-prem muss zusätzlich ein Offline-Installations- und Upgrade-Test bestanden sein. | §08 Release Gate | Must | [ ] Protokoll Installation und Upgrade ohne Internet (T15). | D | R0.5 | Nur Variante B; MVP-Umfang siehe OPS-003 |
| OPS-072 | Für on-prem muss zusätzlich eine SBOM für Kunden bereitgestellt werden. | §08 Release Gate | Must | [ ] SBOM je Release-Artefakt ist Teil der Lieferung. | I | R0.5 | SBOM-Format nicht festgelegt |

### 9.2 Release Gates Abnahme (§10)

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| QA-016 | Vor dem Release müssen alle Must-Anforderungen erfüllt sein. | §10 Release Gates | Must | [ ] Traceability-Matrix zeigt für jede Must-Anforderung (Teil A und B) einen bestandenen Nachweis. | I | R1.0 | Die Spec priorisiert nur P01–P11; die Ausdehnung auf die in Teil A und B abgeleiteten Must-Anforderungen ist Annahme (AMB-38): unklar -> GAP |
| QA-017 | Vor dem Release müssen T01 bis T14 und T16 bis T20 bestanden sein. | §10 Release Gates | Must | [ ] Testbericht weist alle 19 Tests als bestanden aus. | T, I | R1.0 | – |
| QA-018 | Für ein On-prem-Release muss zusätzlich T15 bestanden sein. | §10 Release Gates | Must | [ ] T15-Protokoll liegt vor. | D | R0.5 | Nur Variante B |
| QA-019 | Vor dem Release dürfen keine kritischen oder hohen Security-Findings ohne Behebung offen sein. | §10 Release Gates | Must | [ ] Findings-Liste ohne offene Einträge der Stufen kritisch/hoch. | I | R1.0 | Bewertungsskala nicht definiert: unklar -> GAP |
| QA-020 | Vor dem Release muss ein unabhängiger Security-Review durchgeführt sein. | §10 Release Gates | Must | [ ] Bericht einer Stelle, die nicht an der Entwicklung beteiligt war. | I | R1.0 | Verhältnis zum unabhängigen Pentest (§04, §12) und Kriterium «unabhängig» offen: unklar -> GAP |
| QA-021 | Vor dem Release muss ein nachvollziehbarer Benchmark vorliegen. | §10 Release Gates | Must | [ ] Benchmarkbericht gemäss QA-009 bis QA-013 und T20, reproduzierbar aus versionierten Artefakten. | I, A | R1.0 | Ob Zielerreichung (NFR-009 bis NFR-013) Gate ist oder nur Nachvollziehbarkeit: unklar -> GAP |
| QA-022 | Vor dem Release müssen Datenschutz- und Providerfreigabe vorliegen. | §10 Release Gates | Must | [ ] Freigabevermerke gemäss CMP-002 und CMP-019. | I | R1.0 | – |
| QA-023 | Das Release muss durch Product, Engineering, Security und Privacy Owner reviewt sein. | §10 Release Gates | Must | [ ] Vier dokumentierte Freigaben mit Rolle und Datum. | I | R1.0 | Rollen sind nicht besetzt bzw. benannt: unklar -> GAP |
| QA-024 | Pilotkunden müssen den Scope bestätigen; echte Hochrisikoverarbeitung darf nicht stattfinden. | §10 Release Gates | Must | [ ] Schriftliche Scope-Bestätigung je Pilotkunde (intern abgelegt). | I | R1.0 | – |
| QA-025 | Testberichte und Evidence müssen im Repo liegen und dürfen keine Rohdaten enthalten. | §10 Release Gates | Must | [ ] Berichte unter einem festen Pfad; Canary- und Secret-Scan über die Evidence ohne Treffer. | I, T | R1.0 | «Rohdaten» mehrdeutig; Repo ist öffentlich: unklar -> GAP |

### 9.3 Definition of Done (§12)

Gilt je Ticket bzw. Pull Request.

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| PRC-035 | Ein Ticket darf erst als erledigt gelten, wenn seine Akzeptanzkriterien erfüllt sind. | §12 Definition of Done | Must | [ ] Jedes Akzeptanzkriterium des Tickets ist mit Nachweis abgehakt. | I | R0.1 | – |
| PRC-036 | Ein Ticket darf erst als erledigt gelten, wenn die Tests grün sind. | §12 Definition of Done | Must | [ ] CI-Lauf des Merge-Commits ist vollständig grün. | T | R0.1 | – |
| PRC-037 | Ein Ticket darf keine ungeprüften Egress- oder Loggingpfade hinterlassen. | §12 Definition of Done | Must | [ ] PR-Checkliste bestätigt: neue Netzwerk- und Logausgaben sind durch Tests (T07, T08) abgedeckt. | I, T | R0.1 | – |
| PRC-038 | Ein Ticket muss ein Security Review durchlaufen haben. | §12 Definition of Done | Must | [ ] Review-Freigabe durch eine zweite, nicht als Autor beteiligte Instanz ist im PR dokumentiert (Annahme). | I | R0.1 | Tiefe und Reviewer je Tickettyp nicht festgelegt: unklar -> GAP |
| PRC-039 | Dokumentation und Runbook müssen mit dem Ticket aktualisiert sein. | §12 Definition of Done | Must | [ ] PR enthält die Doku-/Runbook-Änderung oder die begründete Angabe «nicht betroffen». | I | R0.1 | – |
| PRC-040 | Änderungen müssen nachvollziehbar versioniert sein. | §12 Definition of Done | Must | [ ] PR referenziert das Ticket; Release ist getaggt; Policy-, Schema-, Prompt- und Modellversionen sind gepinnt. | I | R0.1 | «nachvollziehbare Versionierung» nicht präzisiert: unklar -> GAP |
| PRC-041 | Ein produktiver Deploy darf nicht ohne explizite Freigabe erfolgen. | §12 Definition of Done | Must | [ ] Freigabe ist vor dem Deploy protokolliert (OPS-046). | I | R0.5 | Freigebende Rolle: Owner (§11 S6–7) |
| PRC-042 | Kein Arbeitsergebnis darf Marketingclaims wie «100% anonym», «DSGVO-zertifiziert» oder «alle KI-Nutzung geschützt» enthalten. | §12 Definition of Done | Must | [ ] Automatische Textprüfung und Review von Repo, UI-Texten und öffentlichen Seiten ohne Befund. | T, I | R0.1 | – |

## 10. Roadmap, Prozess und Arbeitsweise (§11 und §12)

### 10.1 Roadmap und Backlog (§11)

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| PRC-001 | Die Planung muss die Teamannahme (zwei erfahrene Entwickler, punktuelle Security-/Privacy-Fachperson, Product Owner) als Annahme ausweisen. | §11 Einleitung | Must | Backlog und Roadmap nennen die Annahme; Abweichungen führen zu einer Neuplanung. | I | R0.1 | Annahme der Spec, keine Zusage |
| PRC-002 | Die Dauer von 12–16 Wochen bis zum begrenzten Pilot darf nur als Planungshypothese und nicht als Zusage kommuniziert werden. | §11 Einleitung | Must | Kein Dokument nennt einen verbindlichen Termin. | I | R0.1 | – |
| PRC-003 | Die Arbeit muss in 2-Wochen-Sprints organisiert sein. | §11 Einleitung | Must | Sprintplan mit Zweiwochenrhythmus liegt vor. | I | R0.1 | Abgleich mit dem Phasenmodell der Charter §2 nötig |
| PRC-004 | Aufwände müssen nach der Discovery geschätzt werden. | §11 Einleitung | Must | Jedes Ticket hat nach Abschluss der Discovery eine Schätzung (PRC-051). | I | R0.1 | – |
| PRC-005 | Phase S0 muss Interviews, Threat Model, Datenflüsse, ADRs, klickbare Demo und Lizenz-/Provider-Review liefern; Gate: Pilot-Scope und Architektur freigegeben. | §11 Phasenplan | Must | Die sechs Ergebnisse liegen vor; die Freigabe ist dokumentiert. | I | R0.1 | Vorbedingung für R0.1; wer die Interviews führt, legt die Spec nicht fest (§01 Discovery, siehe Teil A); Annahme: Auftraggeber |
| PRC-006 | Phase S1 muss Repo, CI, OIDC, Tenants/RLS, Fake Provider und API Skeleton liefern; Gate: Cross-Tenant- und Auth-Tests grün. | §11 Phasenplan | Must | T05 und T06 im Umfang des Skeletons grün. | T | R0.1 | OIDC setzt den IdP-Entscheid voraus (ADR-002) |
| PRC-007 | Phase S2 muss lokalen LLM-Classifier, Modellbenchmark, CH-Regeln, Policy und Transformation liefern; Gate: deterministische Securityfixtures grün. | §11 Phasenplan | Must | NFR-014 und NFR-015 auf Engine-Ebene erfüllt; Benchmarkbericht liegt vor. | T, A | R0.2 | «deterministische Securityfixtures» nicht aufgezählt: unklar -> GAP |
| PRC-008 | Phase S3 muss Router, externe und lokale Adapter, Outputfilter, Audit und Quoten liefern; Gate: kein ungeprüfter Egress, Fail-closed-Tests. | §11 Phasenplan | Must | T03, T04, T07, T10, T11, T14 grün. | T | R0.3 | Zuordnung der T-Tests zum Gate ist Annahme |
| PRC-009 | Phase S4 muss Webchat, Admin-UI, Policies/Keys/Audit und UX liefern; Gate: End-to-end Use Cases. | §11 Phasenplan | Must | E2E-Tests der Journeys aus Abschnitt 3 grün. | T | R0.4 | Liste der «End-to-end Use Cases» fehlt: unklar -> GAP |
| PRC-010 | Phase S5 muss Staging/IaC, Backup/Restore, Observability und Dokumentation liefern; Gate: Release Candidate. | §11 Phasenplan | Must | Checkliste 9.1 erfüllt, soweit nicht vom Pentest abhängig. | I | R0.5 | Kriterien für «Release Candidate» nicht definiert: unklar -> GAP |
| PRC-011 | Phase S6–7 muss Pentest, Fixes, Verträge und begrenzten Pilot liefern; Gate: Freigabe durch Owner, keine Hochrisikodaten. | §11 Phasenplan | Must | Checklisten 9.1 und 9.2 vollständig; dokumentierte Freigabe des Owners. | I | R1.0 | – |
| PRC-012 | Die 18 Tickets der Spec müssen mit ID, Inhalt, Abhängigkeit und Done-Kriterium in das Backlog übernommen werden. | §11 Priorisierter Backlog | Must | Backlog enthält DISC-01 bis PILOT-01 mit unveränderten IDs; Abweichungen sind begründet. | I | R0.1 | – |
| PRC-013 | Die Abhängigkeiten der Tickets müssen eingehalten werden. | §11 Priorisierter Backlog | Must | Kein Ticket wird abgeschlossen, bevor seine Vorgänger abgeschlossen sind (Diagramm unten). | I | R0.1 | Abgeleitet aus der Spalte «Abhängigkeit»; Done-Kriterien einzelner Tickets greifen der Reihenfolge vor (AMB-21) |
| PRC-014 | AUD-01 muss spätestens vor dem ersten echten Provideraufruf abgeschlossen sein. | §11 Priorisierter Backlog | Must | Aktivierung eines echten Provideradapters setzt abgeschlossenes AUD-01 (T08/T14 grün) voraus. | I | R0.3 | – |
| PRC-015 | Sprints müssen den Fake Provider nutzen, bis alle Egress-Gates aktiv sind. | §11 Priorisierter Backlog | Must | Bis zur dokumentierten Aktivierung der Egress-Gates ist kein echter Provider-Endpunkt in irgendeiner Umgebung konfiguriert. | I, T | R0.3 | «alle Egress-Gates» nicht aufgezählt: unklar -> GAP |

Abhängigkeiten gemäss §11 (gestrichelt: Randbedingung PRC-014). Die Abhängigkeit von QA-01 lautet in der Spec «alle Must»; die Backlog-Tickets tragen keine Priorität, die Bezugsmenge ist deshalb offen (AMB-38):

```mermaid
flowchart LR
  DISC01[DISC-01] --> ARCH01[ARCH-01]
  DISC01 --> LEG01[LEG-01]
  ARCH01 --> SEC01[SEC-01]
  SEC01 --> IAM01[IAM-01]
  SEC01 --> OPS01[OPS-01]
  IAM01 --> DB01[DB-01]
  DB01 --> API01[API-01]
  DB01 --> AUD01[AUD-01]
  API01 --> PRIV01[PRIV-01]
  PRIV01 --> POL01[POL-01]
  POL01 --> PRIV02[PRIV-02]
  PRIV02 --> ROUTE01[ROUTE-01]
  ROUTE01 --> PRIV03[PRIV-03]
  ROUTE01 --> COST01[COST-01]
  API01 --> UI01[UI-01]
  POL01 --> UI01
  AUD01 --> UI01
  MUST["alle Must (Wortlaut §11)"] --> QA01[QA-01]
  QA01 --> PILOT01[PILOT-01]
  LEG01 --> PILOT01
  AUD01 -. vor erstem echten Provideraufruf .-> ROUTE01
```

### 10.2 Arbeitsweise (§12)

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung |
|---|---|---|---|---|---|---|---|
| PRC-016 | Das Ergebnis muss ein sicherer, wartbarer MVP sein und darf kein Demo-Wrapper sein. | §12 Einleitung | Must | Release Gates 9.1 und 9.2 erfüllt. | I | R1.0 | Nicht direkt testbar; über Gates operationalisiert (AMB-27) |
| PRC-017 | Alle Mitwirkenden müssen die Spezifikation vollständig lesen. | §12 Einleitung | Must | Arbeitsergebnisse verweisen auf Spec-Stellen; Team Charter §1 verlangt vollständige Lektüre. | I | R0.1 | «README» existiert in der Master-Datei nicht als eigenes Dokument (AMB-26) |
| PRC-018 | Bei Widersprüchen müssen zuerst die Security-Invarianten (Kopfteil/§04), dann API- und Produktanforderungen gelten. | §12 Einleitung | Must | Jeder dokumentierte Widerspruch nennt die angewandte Vorrangregel. | I | R0.1 | – |
| PRC-019 | Widersprüche müssen als ADR oder Issue dokumentiert und dürfen nicht stillschweigend aufgelöst werden. | §12 Einleitung | Must | Jede Abweichung von der Spec verweist auf ADR, GAP oder Issue. | I | R0.1 | – |
| PRC-020 | Vor dem ersten Code müssen Anforderungen auf Tickets und Akzeptanztests gemappt sein. | §12 Arbeitsweise 1 | Must | Traceability-Matrix Anforderung -> Ticket -> Test liegt vor. | I | R0.1 | Vorbedingung (Konzeptionsphase) |
| PRC-021 | Vor dem ersten Code müssen ADRs für Stack, Provider, IdP und Hosting sowie Datenfluss und Threat Model erstellt sein. | §12 Arbeitsweise 1 | Must | Die Dokumente liegen als Entwürfe vor (PRC-052 bis PRC-055). | I | R0.1 | Vorbedingung (Konzeptionsphase) |
| PRC-022 | Offene Entscheidungen müssen dem Auftraggeber mit Optionen, Kosten und Risiken vorgelegt werden. | §12 Arbeitsweise 1 | Must | Jede offene Entscheidung hat Optionen, Kosten- und Risikoangabe sowie eine Empfehlung. | I | R0.1 | Kosten nur im internen Dokument, nicht im Repo |
| PRC-023 | Monorepo und CI müssen initialisiert werden; die Struktur folgt dem Vorschlag aus §12. | §12 Arbeitsweise 2 | Must | Verzeichnisse `apps/gateway`, `apps/web`, `packages/privacy`, `packages/contracts`, `infra`, `migrations`, `tests/{unit,integration,e2e,security,fixtures}`, `docs/{adr,runbooks,privacy}` existieren oder die Abweichung ist per ADR begründet. | I | R0.1 | Struktur ist «Vorschlag» |
| PRC-024 | Die Umsetzung muss mit einem lokalen Classifier-Spike (4B/8B), Fake Provider und Schweizer Regeln beginnen; ein Modell darf erst nach Benchmark festgelegt werden. | §12 Arbeitsweise 3 | Must | Spike-Bericht liegt vor der Modellentscheidung vor (PRC-043 bis PRC-047). | I | R0.1 | – |
| PRC-025 | Die Umsetzung muss in kleinen, überprüfbaren vertikalen Slices erfolgen. | §12 Arbeitsweise 3 | Must | Jedes Ticket ist einzeln testbar und mergebar. | I | R0.1 | «klein» nicht quantifiziert (AMB-28) |
| PRC-026 | Echte Provideradapter dürfen erst nach Freigabe und erst nach dem Fake Provider umgesetzt bzw. aktiviert werden. | §12 Arbeitsweise 3 | Must | Kein echter Adapter ist ohne dokumentierte Freigabe konfiguriert (PRC-015). | I | R0.3 | – |
| PRC-027 | Negative Tests für Tenant-Grenzen und Fail-closed müssen zuerst geschrieben werden. | §12 Arbeitsweise 3 | Must | Die Commit-Historie bzw. der PR zeigt die negativen Tests vor oder mit der Implementierung. | I | R0.1 | – |
| PRC-028 | Es dürfen keine echten Kundendaten, keine Arbeitgeberressourcen und keine Produktionsschlüssel verwendet werden. | §12 Arbeitsweise 3 | Must | Secret-Scan und Fixture-Review ohne Befund (QA-001). | T, I | R0.1 | – |
| PRC-029 | Jeder Pull Request muss Ticket, Anforderungen, Architekturentscheidung, Tests, Datenschutz-/Security-Auswirkungen und Migrations-/Rollback-Hinweis enthalten. | §12 Arbeitsweise 4 | Must | PR-Vorlage mit den sechs Feldern; ein Check verhindert leere Pflichtfelder. | T, I | R0.1 | – |
| PRC-030 | Secrets und Rohprompts dürfen nicht in Commits, Logs, KI-Coding-Tools oder CI gelangen. | §12 Arbeitsweise 4 | Must | Secret-Scan in CI und als Pre-Commit; Arbeitsregel für KI-Werkzeuge dokumentiert. | T, I | R0.1 | Für KI-Coding-Tools nur organisatorisch prüfbar (AMB-29) |
| PRC-031 | Es darf keine automatische externe Telemetrie und keine unkontrollierten Fallbacks geben. | §12 Arbeitsweise 5 | Must | Abhängigkeits- und Konfigurationsreview; Egress-Tests (T07, T19) ohne Befund. | I, T | R0.1 | Auch Telemetrie von Bibliotheken und Werkzeugen |
| PRC-032 | Es darf keine ungeprüften Datenpfade geben. | §12 Arbeitsweise 5 | Must | Jeder Datenpfad des Datenflussdiagramms ist einem Test zugeordnet (T08). | I, T | R0.3 | – |
| PRC-033 | Bei Unsicherheit muss sicher blockiert und ein Issue eröffnet werden; ein Workaround ist nicht zulässig. | §12 Arbeitsweise 5 | Must | Für jede im Code als fail-closed behandelte Unsicherheit existiert ein Issue. | I | R0.1 | – |
| PRC-034 | Vor dem Pilot müssen Benchmark, E2E, unabhängiger Pentest, Fixes, Verträge, Datenschutzprüfung, Recovery-Übung und Abnahmebericht vorliegen. | §12 Arbeitsweise 6 | Must | Acht Nachweise liegen vor (Checklisten 9.1 und 9.2). | I | R1.0 | – |

## 11. Erwartete Lieferobjekte des ersten Sprints (§12)

Die Spalte «Zuordnung» ist ein Vorschlag auf Basis des Phasenmodells der Team Charter §2 (Konzeption vor Implementierung; in der Konzeption nur Validierungscode unter `spikes/`). «In Konzeptionsphase abgedeckt» bedeutet dabei «für die Konzeptionsphase vorgesehen», nicht «liegt vor». Der Ist-Stand der anderen Tracks wurde in diesem Track nicht geprüft; der Integrator bestätigt ihn.

| ID | Lieferobjekt (§12 Erster Sprint) | Zuordnung | Vorgesehenes Artefakt bzw. Ticket | Bemerkung |
|---|---|---|---|---|
| PRC-043 | Local-AI-Spike: isolierter Inferenzservice | in Konzeptionsphase abgedeckt (als Spike) | `spikes/`, ADR-003 | Setzt verfügbare Hardware voraus |
| PRC-044 | Local-AI-Spike: strukturierter Detector-Vertrag | in Konzeptionsphase abgedeckt | ADR-003, Architekturdokument | – |
| PRC-045 | Local-AI-Spike: erste synthetische Fixtures | in Konzeptionsphase abgedeckt (Spike), Ausbau in Implementierung | `spikes/`, später `tests/fixtures` | – |
| PRC-046 | Local-AI-Spike: Modell-/Hardwarevergleich | in Konzeptionsphase abgedeckt, soweit messbar | Spike-Bericht | Messwerte nur gültig für die dokumentierte Hardware |
| PRC-047 | Local-AI-Spike: begründete Entscheidung inkl. Alternative ohne general-purpose LLM | in Konzeptionsphase abgedeckt (Entwurf); Freigabe nach Benchmark (T20) | ADR-003 | Endgültige Modellwahl erst nach Benchmark (§02) |
| PRC-048 | Discovery Summary | offen, weder Konzeption noch Implementierung | DISC-01 | Erfordert Interviews mit realen Unternehmen (§01, siehe Teil A); Zuständigkeit in der Spec nicht festgelegt, Annahme: Auftraggeber |
| PRC-049 | Priorisiertes Backlog | in Konzeptionsphase abgedeckt | Backlog-Dokument | – |
| PRC-050 | Abhängigkeitsgraph | in Konzeptionsphase abgedeckt | Backlog-Dokument; Diagramm in 10.1 | – |
| PRC-051 | Aufwandsschätzung pro Ticket | in Konzeptionsphase abgedeckt (Grobschätzung) | Backlog-Dokument | Gemäss §11 erst nach Discovery belastbar |
| PRC-052 | ADRs 001–008 als Entwürfe | in Konzeptionsphase abgedeckt | `docs/adr/` | ADR-002 und ADR-004 hängen an Auftraggeber-Entscheiden |
| PRC-053 | C4-Containerdiagramm | in Konzeptionsphase abgedeckt | Architekturdokument | – |
| PRC-054 | Threat Model | in Konzeptionsphase abgedeckt | Security-Dokument | – |
| PRC-055 | Dateninventar | in Konzeptionsphase abgedeckt | `docs/privacy/` | – |
| PRC-056 | API OpenAPI-Entwurf | in Konzeptionsphase abgedeckt (Entwurf) | `packages/contracts` | Review vor Implementation (§06) |
| PRC-057 | Repo Skeleton mit reproduzierbarem lokalem Start | in Implementierung | SEC-01, API-01 (R0.1) | – |
| PRC-058 | Test-Fake-Provider | in Implementierung (Prototyp im Spike möglich) | API-01 (R0.1) | – |
| PRC-059 | CI | in Implementierung | SEC-01 (R0.1) | – |
| PRC-060 | RLS/Identity-Spike mit negativen Tests | in Konzeptionsphase als Spike möglich, sonst in Implementierung | `spikes/` bzw. DB-01 | Entscheid durch Chefarchitekt |
| PRC-061 | Liste aller Libraries/Modelle inkl. Lizenz, Version, Securitystatus und Update-Strategie | in Konzeptionsphase abgedeckt (Erstfassung), Pflege in Implementierung | Supply-Chain-Dokument | – |

## 12. Nach-MVP-Themen (§11 «Nach MVP», §01 P11)

Übergreifende Vorbedingung für alle Zeilen: «nur nach Validierung» (§11). Priorität durchgehend Later, Release «Später». Die Release-Kürzel R1.1 bis R3 stammen aus der Spec.

| ID | Anforderung | Quelle | Priorität | Abnahmekriterium | Verifikation | Release | Bemerkung (Vorbedingungen) |
|---|---|---|---|---|---|---|---|
| PRC-062 | Erweiterte Recognizer dürfen erst nach validiertem MVP ergänzt werden (R1.1). | §11 Nach MVP | Later | Offen; mindestens Benchmark je neuem Recognizer analog QA-009. | A | Später | Vorbedingung: MVP-Validierung |
| PRC-063 | «IT-Self-Service» darf erst nach validiertem MVP ergänzt werden (R1.1). | §11 Nach MVP | Later | Offen. | – | Später | Bedeutung mehrdeutig (Italienisch oder Selbstbedienung der IT): unklar -> GAP |
| PRC-064 | On-prem-Hardening darf erst nach validiertem MVP erfolgen (R1.1). | §11 Nach MVP | Later | Offen. | – | Später | Abgrenzung zu OPS-003 und T15 offen: unklar -> GAP |
| PRC-065 | Eine Datei-Pipeline muss MIME- und Grössenlimits, Sandbox, OCR und Malware-Review umfassen (R1.2). | §11 Nach MVP; §01 P11 | Later | Offen; eigene Abnahmetests nötig. | – | Später | Vorbedingung: MVP-Validierung; im MVP sind Dateien ausgeschlossen |
| PRC-066 | Reversible Pseudonymisierung darf nur optional und mit separatem, verschlüsseltem, kurzlebigem Vault umgesetzt werden (R2). | §11 Nach MVP; §01 P11 | Later | Offen. | – | Später | Vorbedingungen: eigenes Threat Model und DSFA-Screening |
| PRC-067 | Reversible Pseudonymisierung muss an Actor und Session gebunden sein und eine explizite Freigabe erfordern (R2). | §11 Nach MVP | Later | Offen. | – | Später | Wie PRC-066; im MVP keine Reidentifikation (UX-026) |
| PRC-068 | Vor reversibler Pseudonymisierung müssen ein eigenes Threat Model und ein DSFA-Screening vorliegen (R2). | §11 Nach MVP | Later | Beide Dokumente liegen vor Entwicklungsbeginn freigegeben vor. | I | Später | – |
| PRC-069 | Ein MCP-Gateway muss eine Tool-Allowlist und eine vom LLM unabhängige Autorisierung haben (R3). | §11 Nach MVP; §01 P11 | Later | Offen. | – | Später | Im MVP keine Tools |
| PRC-070 | Ein MCP-Gateway muss Input- und Output-DLP anwenden (R3). | §11 Nach MVP | Later | Offen. | – | Später | – |
| PRC-071 | Ein MCP-Gateway muss Freigaben für Side Effects verlangen (R3). | §11 Nach MVP | Later | Offen. | – | Später | – |
| PRC-072 | Ein MCP-Gateway muss Secrets getrennt behandeln (R3). | §11 Nach MVP | Later | Offen. | – | Später | – |
| PRC-073 | Eine Browser- oder Endpoint-Integration darf nur nach gesondertem Datenschutz- und Sicherheitskonzept umgesetzt werden. | §11 Nach MVP | Later | Konzept liegt vor Entwicklungsbeginn freigegeben vor. | I | Später | Kein Release zugeordnet |
| PRC-074 | SAML/SCIM ist als spätere Ausbaustufe vorzusehen und darf nicht MVP-Voraussetzung sein. | §01 P11 | Later | Offen. | – | Später | In §11 keinem Release R1.1–R3 zugeordnet: unklar -> GAP |
| PRC-075 | Weitere Provider sind als spätere Ausbaustufe vorzusehen und dürfen nicht MVP-Voraussetzung sein. | §01 P11 | Later | Je Provider Freigabedossier gemäss CMP-019 und Tests T07/T10. | I, T | Später | In §11 keinem Release R1.1–R3 zugeordnet: unklar -> GAP |
| PRC-076 | Dokumente/OCR dürfen erst mit der Datei-Pipeline (PRC-065) unterstützt werden. | §01 P11 | Later | Siehe PRC-065. | – | Später | – |

Weitere «später»-Aussagen der Kapitel 07–12: FR-UI (UX-005). Italienisch als Erkennungssprache und Streaming sind in Teil A behandelt (§03, §06).

## 13. Nicht testbar formulierte oder mehrdeutige Aussagen (Input für die Gap-Analyse)

| Nr. | Spec-Stelle | Aussage | Problem | Vorschlag zur Präzisierung | Betroffene IDs |
|---|---|---|---|---|---|
| AMB-01 | §07 Navigation | Bereich «Organisation» | Inhalt nicht beschrieben; keine Endpunkte für Mitglieder, Teams, Einladungen in §06 | Screen und Endpunkte spezifizieren oder aus dem MVP nehmen | UX-001, UX-007 |
| AMB-02 | §07 Navigation | «Rollenabhängig» | Matrix Rolle x Bereich x Aktion fehlt | Berechtigungsmatrix aus §04 Rollen und §06 Scopes ableiten | UX-002 |
| AMB-03 | §07 User Journey 1 | «Hinweise zu erlaubter Nutzung lesen» | Bestätigung, Wiederholung, Protokollierung offen | Einmalige Bestätigung je Version der Hinweise, als Admin-Ereignis | UX-009 |
| AMB-04 | §07 User Journey 2 | «optional lokale Vorschau» | Priorität, Berechtigung und Verhältnis zum Preview-Scope (§06) offen | Als Should führen; Scope-Regel für Member festlegen | UX-012 |
| AMB-05 | §07 User Journey 2 | «kein localStorage/IndexedDB» | sessionStorage, Cache API, Service Worker, Autofill nicht genannt | Positivregel: Inhalte nur im JS-Speicher; alle Web-Storage-Arten verboten | UX-013 |
| AMB-06 | §07 User Journey 3 | Zustände «checking / processing» | Ohne Streaming kennt der Client den Übergang nicht | Entweder ein kombinierter Wartezustand oder ein definierter Statuskanal (ADR) | UX-017 |
| AMB-07 | §07 User Journey 3 | «Zeige Kategorien» | API-Vertrag §06 liefert Kategorien nur im Preview-Endpunkt | Vertrag um inhaltsfreie Privacy-Zusammenfassung erweitern | UX-018 |
| AMB-08 | §07 User Journey 4 | «escapeter Text», «kein HTML-Rendering» | Zulässigkeit von Markdown-Formatierung und klickbaren Links offen | Entscheid: reiner Text im MVP oder sicherer Markdown-Teilumfang | UX-021, UX-024 |
| AMB-09 | §07 Admin Screens | «Vertragsstatus», «Verbindungstest», «Rotieren», «Export», «Providerstatus», «Kosten» | Keine zugehörigen Felder bzw. Endpunkte in §05/§06; Preisquelle fehlt | Datenmodell und API ergänzen; Verbindungstest als auditierten, festen synthetischen Aufruf definieren | UX-027, UX-028, UX-037, UX-038, UX-042, UX-046 |
| AMB-10 | §07 UX Acceptance | «klare Fokuszustände», «kontrastreich», «responsive», «WCAG 2.2 AA als Ziel» | Keine Messgrössen; «als Ziel» ist kein Gate | WCAG 2.2 AA als Gate mit dokumentierten Ausnahmen; Viewports und Browser festlegen | UX-049 bis UX-052 |
| AMB-11 | §07 UX Acceptance | «CSP», «sichere Cookie-Einstellungen», «Chat-Crash-Reporting» | Direktiven und Attribute nicht aufgezählt; inhaltsfreies Fehlerreporting nicht abgegrenzt | Konkrete Header-Baseline im Security-Konzept | UX-056, UX-057, UX-060 |
| AMB-12 | §07 UX Acceptance | «mit echten Requests testen» | Kollidiert sprachlich mit «ausschliesslich synthetische Daten» | Lesart: reale HTTP-Requests mit synthetischem Inhalt | UX-061 |
| AMB-13 | §08 Release Gate; §10 Release Gates; §11 | «Release Gate», «Release Candidate», «Pentest-Fixliste» | Unklar, für welches Release die Gates gelten; Pentest liegt nach dem RC | Zwei Stufen: RC-Gate (R0.5) und Pilot-Gate (R1.0) | OPS-061 bis OPS-072, QA-016 bis QA-025, PRC-010 |
| AMB-14 | §08 Varianten; §01 P09; §11 | On-prem «optional», T15 «für on-prem», «On-prem-Hardening» R1.1 | Ob Variante B Teil des MVP ist, bleibt offen | Auftraggeber-Entscheid (ADR-008) | OPS-003 bis OPS-005, OPS-071, OPS-072, QA-018, PRC-064 |
| AMB-15 | §08 Initiale technische Ziele | «99.5 % Gateway-Verfügbarkeit monatlich» | Definition von Verfügbarkeit fehlt; rechnerischer Konflikt mit RTO 4 h | SLI definieren; Wiederherstellungsfälle ausklammern oder RTO senken | NFR-001, NFR-006 |
| AMB-16 | §08 Initiale technische Ziele | «<= 5 s ... geringe Parallelität», «Referenzhardware» | Parallelität, Hardware und Umfang der Prüfung (Input, Recheck, Output) offen | Messvorschrift M-02 verbindlich machen | NFR-002, NFR-003 |
| AMB-17 | §08 Initiale technische Ziele | «Hard limits und Timeouts», «kleine Instanzen» | Keine Werte für Timeouts und Instanzgrössen | Startwerte nach Spike festlegen | OPS-024, OPS-059, OPS-060, OPS-074 |
| AMB-18 | §08 Baseline; §08 CI/CD | «read-only root FS wenn möglich», «rollback» als Pipeline-Stufe, «restore testen», Scan-Schwellen | Bedingte bzw. unvollständige Formulierungen | Ausnahmen dokumentationspflichtig; Rollback als Fähigkeit; Restore-Intervall; Blockierschwellen | OPS-033, OPS-043, OPS-047, OPS-049 |
| AMB-19 | §08 Baseline | «Ingress (TLS, WAF/Rate-Limit)» | WAF mit TLS-Terminierung sieht Klartext; Betreiber, Region und Logging nicht geregelt | WAF als eigener Vertrauensbereich: kein Body-Logging, Betrieb in freigegebener Region, auf Subprocessor-Liste | OPS-029 |
| AMB-20 | §08 Beobachtbarkeit und Betrieb | «ungewöhnliche Kosten», «unerwarteter Egress», «Labels begrenzen», «prüfen» | Keine Schwellen, kein Erkennungsmechanismus, Prüfauftrag ohne Kriterium | Alarmregeln mit Schwellen und Quelle definieren | OPS-052, OPS-053, OPS-056, OPS-057 |
| AMB-21 | §11 Priorisierter Backlog | Done-Kriterien T03 und T08 bei PRIV-02 | T03 (Auditstart) und T08 (Redis, Backups, Browser) sind vor AUD-01, COST-01, UI-01, OPS-01 nicht vollständig erfüllbar | T-Tests in Teilumfänge je Ticket schneiden | PRC-013 |
| AMB-22 | §10 Testmatrix; §11 | T15 | Keinem Ticket als Done-Kriterium zugeordnet | Ticket für Offline-Deployment ergänzen | QA-018 |
| AMB-23 | §10 Erkennungsbenchmark | «kritische strukturierte Kategorie», «standardformatiert», «unterstützte NER-Kategorien», «mit Varianten», «Start-Ziel» | Kategorienlisten und Formate fehlen; Gate-Wirkung des Ziels offen; Stichprobe trägt 99 % statistisch nicht | Kategorien und Formate aufzählen; Stichprobengrösse und Konfidenzmethode festlegen | NFR-007 bis NFR-013, NFR-016, QA-013, QA-021 |
| AMB-24 | §10 Testdaten; §10 Release Gates | «Calibration und Holdout getrennt», «Evidence im Repo, keine Rohdaten» | Öffentliches Repo: Holdout ist einsehbar; «Rohdaten» undefiniert; gültige Prüfziffern können real existieren | Ablageort des Holdouts entscheiden; «Rohdaten» als nicht synthetische Inhalte definieren | QA-004, QA-006, QA-025 |
| AMB-25 | §10 Release Gates | «unabhängiger Security-Review», «kritische/hohe Findings», «Review durch Product, Engineering, Security und Privacy Owner» | Verhältnis zum Pentest, Bewertungsskala und Rollenbesetzung offen | Skala festlegen; Rollen benennen; Review und Pentest abgrenzen | QA-019, QA-020, QA-023 |
| AMB-26 | §12 Einleitung | «Lies README und alle nummerierten Dokumente», «Security-Invarianten aus README/04» | Master-Datei ist eigenständig; ein README existiert nicht als eigenes Dokument | README als Kopfteil «Verbindliche Leitplanken» lesen (so auch Team Charter §3) | PRC-017, PRC-018 |
| AMB-27 | §12 Einleitung | «sicherer, wartbarer MVP, kein Demo-Wrapper» | Nicht messbar | Über Release Gates operationalisieren | PRC-016 |
| AMB-28 | §12 Arbeitsweise 3; §12 Definition of Done | «kleine überprüfbare vertikale Slices», «Security Review», «nachvollziehbare Versionierung» | Keine Kriterien | Regeln im Entwicklungsprozess festlegen (PR-Grösse, Review-Pflichten, Versionsschema) | PRC-025, PRC-038, PRC-040 |
| AMB-29 | §12 Arbeitsweise 4; §08 CI/CD | «Keine ... Rohprompts in ... KI-Coding-Tools», «Keine KI-Agenten mit unbeschränkten Produktionsrechten» | Nur organisatorisch prüfbar; betrifft die Arbeitsweise des Teams direkt | Arbeitsregel und Rechtekonzept für Agenten schriftlich festhalten | PRC-030, OPS-050 |
| AMB-30 | §12 Erster Sprint; §11 Phasenplan | «Erster Sprint» | Unklar, ob S0 oder S1 gemeint ist; Lieferobjekte mischen beide | Zuordnung gemäss Abschnitt 11 bestätigen | PRC-043 bis PRC-061 |
| AMB-31 | §09 Rechtsrahmen; §09 TOM | «so rasch als möglich», «unverzüglich», «regelmässige Wirksamkeitstests», «kundenspezifische Zweckbindung» | Keine Fristen bzw. Intervalle; technische Bedeutung offen | Vertragliche Fristen und Testintervall festlegen (juristisch prüfen) | CMP-004, CMP-007, CMP-016, CMP-017 |
| AMB-32 | §09 Kundendokumentation | «Unterstützung für Auskunft/Löschung über vorhandene Metadaten» | Zuordnung Person -> pseudonymer `actor_ref` und Löschung im Append-only-Audit ungeklärt | Verfahren mit Maintenance-Rolle und Zuordnungsregel definieren | CMP-023 |
| AMB-33 | §09 Rollen und Datenflüsse | «Typischerweise ... LeLu als Auftragsbearbeiter» | Rolle bei Variante B (Betrieb durch Kunden) offen | Rollenmodell je Deployment-Variante | CMP-010 |
| AMB-34 | §11 Nach MVP | «IT-Self-Service» | Italienisch oder Selbstbedienung der IT | Auftraggeber klärt | PRC-063 |
| AMB-35 | §11 Nach MVP; §01 P11 | SAML/SCIM, weitere Provider | Keinem Release zugeordnet | Roadmap ergänzen | PRC-074, PRC-075 |
| AMB-36 | §08 Local AI Deployment; §10 T18 | «persistente Prompt-/KV-Caches» | Flüchtige Caches im Arbeitsspeicher des Inferenzdienstes sind nicht geregelt | Regel: keine Wiederverwendung von Kontextzuständen zwischen Requests; im Spike prüfen | OPS-017 |
| AMB-37 | §11 Phasenplan | «deterministische Securityfixtures», «End-to-end Use Cases», «alle Egress-Gates» | Listen fehlen | Je Gate eine abschliessende Liste festlegen | PRC-007, PRC-009, PRC-015 |
| AMB-38 | §10 Release Gates; §11 Priorisierter Backlog | «Alle Must-Anforderungen»; Abhängigkeit «alle Must» bei QA-01 | Die Spec priorisiert nur P01–P11; offen, ob nur P01–P09 oder auch die in Teil A und B abgeleiteten Must-Anforderungen gemeint sind. Backlog-Tickets tragen keine Priorität | Bezugsmenge festlegen (Vorschlag: alle Must-Anforderungen aus Teil A und B gemäss Traceability-Matrix) | QA-016, PRC-013 |
| AMB-39 | §08 Varianten; §01 P09 | «Schweizer Rechenzentrum als Ziel», «freigegebene Region» | Verbindlichkeit des Standorts offen; nicht festgelegt, wer eine Region freigibt und welche Regionen zulässig sind | Standort als Must mit dokumentierter Ausnahme; freigebende Instanz und Regionenliste in ADR-004 | OPS-001, OPS-073 |

## 14. Vollständigkeits-Selbstcheck

Zählung per Skript über die Spalte «Quelle» dieses Dokuments (eine Anforderung mit zwei Quellen zählt bei beiden; Abnahmetests separat).

| Spec-Abschnitt | Anzahl Anforderungen | IDs |
|---|---|---|
| §07 Navigation | 6 | UX-001 bis UX-006 |
| §07 User Journey | 20 | UX-007 bis UX-026 |
| §07 Admin Screens | 21 | UX-027 bis UX-047 |
| §07 UX Acceptance | 15 | UX-048 bis UX-062 |
| §08 Varianten | 7 | OPS-001 bis OPS-006, OPS-073 |
| §08 Environments | 5 | OPS-007 bis OPS-011 |
| §08 Local AI Deployment | 17 | OPS-012 bis OPS-028 |
| §08 Baseline | 12 | OPS-029 bis OPS-040 |
| §08 CI/CD | 10 | OPS-041 bis OPS-050 |
| §08 Beobachtbarkeit und Betrieb | 8 | OPS-051 bis OPS-058 |
| §08 Initiale technische Ziele | 9 | OPS-059, OPS-060, OPS-074, NFR-001 bis NFR-006 |
| §08 Release Gate | 12 | OPS-061 bis OPS-072 |
| §09 Einleitung | 2 | CMP-001, CMP-002 |
| §09 Rechtsrahmen | 7 | CMP-003 bis CMP-009 |
| §09 Rollen und Datenflüsse | 5 | CMP-010 bis CMP-014 |
| §09 TOM | 4 | CMP-015 bis CMP-018 |
| §09 Vor Providerfreigabe dokumentieren | 3 | CMP-019 bis CMP-021 |
| §09 Kundendokumentation | 4 | CMP-022 bis CMP-025 |
| §09 Primärquellen | 2 | CMP-026, CMP-027 |
| §10 Testdaten | 6 | QA-001 bis QA-006 |
| §10 Testmatrix | 2 (+ 15 Tests) | QA-007, QA-008; T01 bis T15 |
| §10 Zusätzliche Local-AI-Abnahmetests | 1 (+ 5 Tests) | QA-007; T16 bis T20 |
| §10 Erkennungsbenchmark | 17 | NFR-007 bis NFR-016, QA-009 bis QA-015 |
| §10 Release Gates | 10 | QA-016 bis QA-025 |
| §11 Einleitung | 4 | PRC-001 bis PRC-004 |
| §11 Phasenplan | 7 | PRC-005 bis PRC-011 |
| §11 Priorisierter Backlog | 4 | PRC-012 bis PRC-015 |
| §11 Nach MVP | 12 | PRC-062 bis PRC-073 |
| §12 Einleitung | 4 | PRC-016 bis PRC-019 |
| §12 Arbeitsweise | 15 | PRC-020 bis PRC-034 |
| §12 Erster Sprint | 19 | PRC-043 bis PRC-061 |
| §12 Definition of Done | 8 | PRC-035 bis PRC-042 |
| §01 P11 (nur Nach-MVP-Bezug) | 6 | PRC-065, PRC-066, PRC-069, PRC-074 bis PRC-076 |

Ergebnis: Alle 32 Abschnitte der Kapitel 07 bis 12 sind vertreten. Die Summe der Tabelle ist grösser als 280, weil Anforderungen mit zwei Quellen doppelt zählen. IDs sind eindeutig und je Präfix lückenlos (geprüft per Skript).

Nicht als eigene Anforderung geführt, weil rein erläuternd: die Feststellung «Semantische Hochrisikodaten sind besonders unsicher» (§10; als Begründung in QA-015) und die Quellenliste §09 (als CMP-027 zusammengefasst).

Geprüfte externe Quellen (Abruf 14.12.2026): RFC 2606 und RFC 6761, Reservierung der TLD `.test` für Tests, https://www.rfc-editor.org/rfc/rfc2606.txt und https://www.rfc-editor.org/rfc/rfc6761.txt · WCAG 2.2 ist eine W3C Recommendation (Fassung vom 12.12.2024); die in UX-049, UX-050 und UX-052 genannten Erfolgskriterien 1.4.3, 1.4.10, 1.4.11, 2.4.7 und 2.4.11 sind dort Stufe AA, https://www.w3.org/TR/WCAG22/ · Zeichenliste zur CSV-Formel-Injection in UX-044 (`=`, `+`, `-`, `@`, Tab, Wagenrücklauf, Zeilenvorschub, Vollbreiten-Varianten), https://owasp.org/www-community/attacks/CSV_Injection .

Die in CMP-003 bis CMP-007 genannten Artikel und Fristen sind unverändert aus §09 übernommen. Die Artikelüberschriften des DSG sowie die Aussagen zu Art. 24 DSG («so rasch als möglich») und Art. 33 DSGVO (72 Stunden für den Verantwortlichen, Auftragsverarbeiter «unverzüglich») wurden per Websuche (14.12.2026) gegen den Leitfaden des EDÖB zu Art. 24 DSG, den Schlussabstimmungstext des DSG und Wiedergaben von Art. 33 DSGVO plausibilisiert. Die konsolidierten amtlichen Fassungen (Fedlex, EUR-Lex) waren nicht maschinell abrufbar; der genaue Wortlaut ist damit nicht abschliessend verifiziert, und die rechtliche Einordnung bleibt der juristischen Prüfung (CMP-002) vorbehalten.

## 15. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Gehört die On-prem-Variante B zum MVP? (AMB-14) | (a) MVP nur Variante A, B ab R1.1; (b) B als installierbare Variante im MVP mit T15; (c) B nur als Architekturvorbereitung (ADR-008), T15 als Vorab-Test der lokalen Route | (c): Offline-Fähigkeit architektonisch sichern und T15 früh auf dem Compose-Stack fahren, Installer und Hardening auf R1.1 |
| 2 | Ist WCAG 2.2 AA ein Release Gate oder ein Ziel? (AMB-10) | (a) Gate mit dokumentierten Ausnahmen; (b) Ziel ohne Gate | (a) |
| 3 | Wie wird Verfügbarkeit definiert und wie verhält sie sich zum RTO? (AMB-15) | (a) Wiederherstellungsfälle zählen als Ausfall, RTO auf <= 3 h senken; (b) Wiederherstellungsfälle separat ausweisen; (c) Ziel für den Pilot als Messgrösse ohne Zusage | (c) für den Pilot, verbindliches SLO nach Benchmark (NFR-004) |
| 4 | Ist ein Audit-Verlust von bis zu 24 h (RPO) akzeptabel? | (a) ja; (b) kürzeres RPO für Audit-Tabellen durch laufende Sicherung | (b) prüfen, Kosten im internen Dokument |
| 5 | Zwei Gate-Stufen statt einer? (AMB-13) | (a) RC-Gate R0.5 und Pilot-Gate R1.0; (b) ein Gate vor Pilot | (a) |
| 6 | Wo liegt der Holdout und was darf als Evidence ins öffentliche Repo? (AMB-24) | (a) alles öffentlich; (b) Calibration und Fixtures öffentlich, Holdout und Detailberichte privat, im Repo nur Kennzahlen; (c) alles privat | (b) |
| 7 | Welche Fristen gelten für die Information der Kunden bei Vorfällen? (AMB-31) | Vertragliche Frist in Stunden festlegen (juristisch prüfen) | Feste Frist im AVV-Entwurf; Wert durch juristische Prüfung |
| 8 | Wer besetzt Product, Engineering, Security und Privacy Owner sowie die unabhängige Prüfstelle? (AMB-25) | Benennung durch den Auftraggeber; externe Stelle für Pentest und juristische Prüfung | Rollen vor R0.5 benennen; Budget im internen Dokument |
| 9 | ID-Schema: CMP-/PRC- und die Nähe von `OPS-001` zu Ticket `OPS-01` | (a) beibehalten mit Hinweis; (b) Anforderungen umbenennen (z. B. CMP -> PRV, PRC -> CON); (c) Tickets mit Epic-Präfix eindeutig machen | (a) für diesen Entwurf; Entscheid durch den Integrator bei der Konsolidierung von Teil A und B |
| 10 | Was bedeutet «IT-Self-Service» in R1.1? (AMB-34) | Italienisch oder Selbstbedienung der IT-Verantwortlichen | Klärung durch Auftraggeber |
| 11 | Stand der Discovery (Interviews, klickbare Demo)? | (a) vor Implementierung nachholen; (b) parallel zur Implementierung R0.1–R0.2 | (b), mit dem Vorbehalt, dass Pilot-Scope und Aufwandsschätzung bis dahin Annahmen bleiben |
| 12 | Welche Menge meint «alle Must-Anforderungen» im Release Gate §10? (AMB-38) | (a) nur P01–P09 der Spec; (b) alle Must-Anforderungen aus Teil A und B gemäss Traceability-Matrix | (b); die Ableitung der Prioritäten für Kapitel 07–12 (Abschnitt 1) ist dafür vom Auftraggeber zu bestätigen |

## 16. Auswirkungen auf das Backlog

Vorschläge; Spec-Tickets bleiben unverändert. Neue Ticket-IDs sind Platzhalter bis zur Konsolidierung durch den Integrator.

| Ticket (Vorschlag) | Inhalt | Begründung | Release |
|---|---|---|---|
| QA-02 | Test-Harness: Fake Provider mit Aufzeichnung und Fehlermodi, steuerbarer Fake-Inferenzserver, Egress-Sink, Canary-Scanner | Voraussetzung für T01 bis T19 (QA-008, M-08) | R0.1 |
| QA-03 | Benchmark-Harness und synthetischer Korpus (Calibration/Holdout, Korpusstatistik, Konfidenzintervalle) | NFR-007 bis NFR-016, QA-005 bis QA-013, T20 | R0.2 |
| QA-04 | Traceability-Matrix Anforderung -> Ticket -> Test und Evidence-Struktur im Repo | PRC-020, QA-016, QA-025 | R0.1 |
| API-02 | Vertragserweiterung: inhaltsfreie Privacy-Zusammenfassung für den Webchat, Endpunkte für Routen, Verbindungstest, Audit-Export, Organisation/Einladung | AMB-01, AMB-07, AMB-09 | R0.3 |
| UI-02 | Barrierefreiheit und Browser-Sicherheitsbaseline (WCAG-Prüfung, CSP, Cookies, Caching-Test) | UX-048 bis UX-061 | R0.4 |
| OPS-02 | Offline-/On-prem-Nachweis (T15, Offline-Installation und Upgrade, Kunden-SBOM) | AMB-14, AMB-22, OPS-071, OPS-072 | R0.5 bzw. Später gemäss Entscheid 1 |
| OPS-03 | Alarmregeln und sieben Runbooks inkl. Durchspielen auf Staging | OPS-054 bis OPS-058 | R0.5 |
| LEG-02 | Kundendokumentationspaket und DSFA-Vorlage als technische Entwürfe | CMP-015, CMP-019, CMP-022, CMP-024 | R0.5 |
| PROC-01 | PR-Vorlage, Definition-of-Done-Checkliste, Claim-Check, Arbeitsregel für KI-Werkzeuge und Agentenrechte | PRC-029, PRC-030, PRC-035 bis PRC-042, OPS-050 | R0.1 |

Anpassungen an Spec-Tickets: Done-Kriterien von PRIV-02 und AUD-01 in Teilumfänge von T03 und T08 schneiden (AMB-21); UI-01 um die Screens und Abnahmekriterien aus Abschnitt 3 ergänzen; OPS-01 um Checkliste 9.1 ergänzen; QA-01 um Checkliste 9.2 ergänzen.
