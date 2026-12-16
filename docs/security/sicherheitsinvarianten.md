# Sicherheitsinvarianten Gateway AI

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Security Engineer · Bezug: Master-Spezifikation v0.2

## 1. Zweck und Verwendung als Merge-Gate

Dieser Katalog übersetzt die verbindlichen Leitplanken und Master v0.2 §04 in prüfbare Invarianten. Er ist das Merge-Gate für jeden Pull Request: Ein PR wird nur gemergt, wenn keine Invariante verletzt ist und die zugeordneten automatischen Tests grün sind. Herleitung, Risiken (RISK-SEC-nn), Leak-Pfade (LP-nn), Quellenbelege (Q-nn) und zusätzliche Tests (T-SEC-nn) stehen in [threat-model.md](threat-model.md).

Regeln:

1. **Vorrang.** Bei Widersprüchen gelten zuerst die Sicherheitsinvarianten, dann API- und Produktanforderungen (Master v0.2 §12). Widersprüche werden als Gap oder ADR dokumentiert, nicht stillschweigend aufgelöst.
2. **Keine Ausnahmen im Code.** Eine Invariante wird nicht per Feature-Flag, Konfiguration oder «temporär» ausgesetzt. Ist sie nicht einhaltbar, wird die Funktion gesperrt und ein Issue eröffnet (§12 Arbeitsweise 5).
3. **Änderung des Katalogs** nur per ADR mit Review durch Security Engineer und Freigabe durch den Owner (Abschnitt 5).
4. **Jede Invariante hat mindestens einen automatischen Test.** Tests tragen die Markierung der Invariante (Vorschlag: `@pytest.mark.inv("INV-07")` bzw. Tag im Testtitel der Frontend-Tests); ein CI-Schritt schlägt fehl, wenn einer Invariante kein Test zugeordnet ist.
5. **Review.** Der Reviewer geht für die vom PR berührten Bereiche die Review-Checks durch (Kurzform in Abschnitt 4). Änderungen an Privacy Engine, Auth, Egress, Logging/Telemetrie, Migrationen, Infrastruktur und Workflows verlangen zusätzlich ein Security-Review.

Begriffe: **Rohtext** umfasst Prompts inklusive Verlauf, Providerantworten, Treffertexte, Klassifizierer-Resultate und Platzhalter-Zuordnungen (Schutzgut A-01). **Egress** ist jede Verbindung zu einem Modellziel (externer Provider oder lokaler Generationsserver). Bezeichner wie `ApprovedEgressPayload` sind Entwurfsvorschläge; verbindlich ist die Aussage, nicht der Name.

Nicht Gegenstand: Erkennungsqualität (Benchmark, Master v0.2 §10) ist ein Release-Gate, keine Invariante. Keine Invariante behauptet vollständige Erkennung.

## 2. Katalog

### A. Egress und fail closed

#### INV-01 Kein Egress ohne erfolgreiche Policy-Prüfung
- **Aussage:** Ein Modellziel wird nur angesprochen, wenn für genau diesen Request Authentisierung, Schema, Policy-Laden, Detektion, Transformation und Egress-Recheck erfolgreich abgeschlossen sind. Standardentscheid ist BLOCK.
- **Quelle:** Leitplanken (Deny by default); Master v0.2 §02 Lifecycle 3 bis 6; §03 Fail closed.
- **Durchsetzung:** Genau eine Egress-Funktion; der Provider-Adapter akzeptiert ausschliesslich ein Freigabeobjekt (`ApprovedEgressPayload`), das nur der Egress-Recheck erzeugen kann; HTTP-Client nur im Egress-Modul importierbar (Import-Regeln).
- **Test:** T03, T16, T-SEC-01, T-SEC-02.
- **Review-Check:** Gibt es einen neuen Aufrufpfad zu einem Modellziel oder einen neuen HTTP-Client ausserhalb des Egress-Moduls?

#### INV-02 Fail closed in jeder Stufe
- **Aussage:** Fehler, Timeout, Abbruch, unvollständiges oder widersprüchliches Ergebnis in Detektion, Policy, Transformation, Output-Filter oder Audit führen zu Sperre; es gibt keine Fail-open-Option.
- **Quelle:** Master v0.2 §03 Fail closed; §08 Initiale technische Ziele («keine Fail-open-Option»).
- **Durchsetzung:** Ein Orchestrator mit Ergebnis-Typen statt verstreuter `try/except`; unbekannte Exception wird zu BLOCK; kein Konfigurationsschalter, der Prüfungen überspringt; Lint gegen leere oder pauschale Exception-Behandlung im Pipeline-Code.
- **Test:** T03, T10, T16, T-SEC-01 (Matrix Stufe x Fehlerart).
- **Review-Check:** Fängt der PR Exceptions im Pipeline-Pfad ab, setzt er Defaults bei Fehlern oder führt er einen Schalter ein, der eine Prüfung umgeht?

#### INV-03 Das Modell kann Regeltreffer nicht aufheben
- **Aussage:** Resultate des lokalen Klassifizierers fügen Kandidaten hinzu; sie entfernen, verkleinern oder entschärfen nie einen Regeltreffer. Selbst gemeldete Modellkonfidenz ist keine Freigabebedingung.
- **Quelle:** Leitplanken; Master v0.2 §03 Verarbeitungsstrategie 3; §03 Detector-Port.
- **Durchsetzung:** Vereinigung der Treffermengen; Entscheidungsfunktion ist monoton (mehr Treffer ergeben nie eine schwächere Aktion); Auflösung BLOCK > REDACT > PSEUDONYMIZE > ALLOW.
- **Test:** T17, T-SEC-03 (Property-Test), T-SEC-20.
- **Review-Check:** Beeinflusst ein Modellresultat an irgendeiner Stelle das Entfernen oder Abschwächen eines Treffers?

#### INV-04 Klassifizierer-Resultate werden strikt validiert
- **Aussage:** Das Modellresultat wird gegen Schema, Typen und Wertebereiche geprüft; jeder Span wird mit dem tatsächlichen Textausschnitt verglichen (beim per ADR zulässigen Zitatverfahren: jedes Zitat wird eindeutig im Text aufgelöst). Fehlende, abgeschnittene, widersprüchliche oder nicht eindeutig zuordenbare Resultate sperren.
- **Quelle:** Master v0.2 §03 Detector-Port (Beispielresultat und Validierungsregeln); §02 Lifecycle 4.
- **Durchsetzung:** Strikter Parser mit geschlossenem Schema; `status` muss `complete` sein, gilt als Selbstauskunft des Modells aber nicht als Nachweis der Vollständigkeit (INV-05); kein Reparaturversuch an fehlerhaften Resultaten.
- **Test:** T16, T17.
- **Review-Check:** Toleriert oder repariert der Code fehlerhafte Modellresultate?

#### INV-05 Vollständige Prüfung aller Textfelder, keine stille Kürzung
- **Aussage:** Alle texttragenden Client-Felder inklusive Verlauf werden geprüft. Überlänge oder Trunkierung im Klassifizierer-Kontext führt zu Sperre, nie zu Teilprüfung.
- **Quelle:** Master v0.2 §02 Lifecycle 4; §03 (Context- und Outputlimits); §06 Data Plane.
- **Durchsetzung:** Request-Modelle kennen Text nur als registriertes, geprüftes Feld oder als geschlossene Menge (Enum, begrenzter Bezeichner); Längenprüfung in der Einheit des Klassifizierers (Tokens) vor dem Aufruf; Vollständigkeit wird aus dieser Prüfung und den Laufzeitmetadaten der Runtime abgeleitet, nicht aus der Selbstauskunft des Modells; Kürzungsoptionen der Runtime abgeschaltet; Steuer-Token des gepinnten Modells im Nutzertext sperren (threat-model.md LT-11).
- **Test:** T18, T-SEC-04 (Meta-Test Feldabdeckung), T-SEC-20.
- **Review-Check:** Führt der PR ein neues Request-Feld ein, das Text tragen kann, und ist es in der Prüfung registriert?

#### INV-06 Unabhängiger Egress-Recheck und neu aufgebaute Payload
- **Aussage:** Nach der Transformation wird der ausgehende Text erneut geprüft. Die Provider-Payload und ihre Header werden aus einer Allowlist neu aufgebaut; kein Client-Feld und kein Client-Header wird durchgereicht.
- **Quelle:** Master v0.2 §02 Lifecycle 5 und 6; §03 Verarbeitungsstrategie 5; §02 Stack («kein blindes Forwarding»).
- **Durchsetzung:** Payload-Builder mit fester Feldliste; Recheck als eigene Funktion mit eigenem Testsatz.
- **Test:** T01, T07, T-SEC-05 (Fake Provider prüft exakte Feld- und Headermenge).
- **Review-Check:** Wird ein neues Feld oder ein neuer Header an den Provider gesendet, und steht es in der Allowlist?

#### INV-07 Feste, freigegebene Egress-Ziele
- **Aussage:** Ziele stammen aus freigegebener Serverkonfiguration; kein URL-, Host- oder Endpunktfeld vom Client. Keine Redirects, keine Proxy- oder Zertifikatsvariablen aus der Umgebung, Zertifikatsprüfung immer aktiv. Anwendung und Netzwerk setzen die Allowlist unabhängig durch.
- **Quelle:** Master v0.2 §02 Lifecycle 6; §04 SSRF/Exfiltration; §08 Baseline. Belege zum HTTP-Client: threat-model.md Q-01, Q-02.
- **Durchsetzung:** HTTP-Client-Factory mit `follow_redirects=False`, `trust_env=False`, festem CA-Bundle; Adressprüfung gegen Sperrbereiche; Default-Deny-Netzwerk-Policy bzw. Egress-Proxy; keine rekursive Auflösung externer Namen für Workloads mit Rohtext (threat-model.md Abschnitt 10).
- **Test:** T07, T-SEC-06 (statisch), T-SEC-07 (Netzwerk).
- **Review-Check:** Entsteht ein HTTP-Client ausserhalb der Factory, oder wird eine URL aus Request- oder Mandantendaten gebildet?

#### INV-08 Kein Fallback, kein unsicherer Retry
- **Aussage:** Es gibt keinen automatischen Wechsel auf andere Route, Provider, Region oder Modell und keinen Retry nach unklarem Providerzustand.
- **Quelle:** Leitplanken (keine Fallbacks); Master v0.2 §02 Lifecycle 6; §06 Fehlervertrag; §08 Local AI Deployment.
- **Durchsetzung:** Routenauflösung liefert genau ein Ziel; Retry nur vor dem Versand und begrenzt; keine Fallback-Liste im Datenmodell.
- **Test:** T10.
- **Review-Check:** Enthält der PR Retry-, Failover- oder «best effort»-Logik im Egress-Pfad?

#### INV-09 Lokale Inferenz ist isoliert und gepinnt
- **Aussage:** Klassifizierer und lokaler Generationsserver sind nur über explizit konfigurierte interne Adressen erreichbar, haben keinen externen Egress, laden zur Laufzeit nichts nach und laufen mit gepinntem Modell-, Runtime-, Prompt- und Schema-Stand. Zwischen Requests wird kein Kontext wiederverwendet.
- **Quelle:** Master v0.2 §03 Detector-Port; §08 Local AI Deployment; §10 T18, T19.
- **Durchsetzung:** Netzwerk-Policy ohne Egress; Digest-Prüfung beim Start und wiederkehrend im Betrieb; Modellverzeichnis read-only; für das Gateway ist nur der Inferenzpfad der Runtime erreichbar, nicht deren Verwaltungsendpunkte (threat-model.md RISK-SEC-15); Env-Allowlist der Runtime (Cloud- und Debug-Funktionen aus, threat-model.md LP-13); zustandslose Aufrufe.
- **Test:** T15, T18, T19, T-SEC-24.
- **Review-Check:** Ändert der PR Modell, Runtime, Prompt, Schema oder Runtime-Konfiguration, und sind Digest, Version und Benchmark-Freigabe nachgeführt?

#### INV-10 Antworten werden vollständig gepuffert und geprüft
- **Aussage:** Kein Byte einer Providerantwort erreicht den Client vor abgeschlossener Schema- und Output-Prüfung. Kein Streaming. Tool-Calls, nicht unterstützte Typen und ungültige Schemata sperren. Providerfehler werden nie roh weitergereicht.
- **Quelle:** Master v0.2 §02 Lifecycle 7; §03 Output; §06 Fehlervertrag.
- **Durchsetzung:** Antwort mit Grössen- und Zeitlimit lesen, strikt parsen, durch den Output-Filter führen; Antwortobjekt wird aus geprüften Werten neu gebaut.
- **Test:** T04, T10, T13, T-SEC-21.
- **Review-Check:** Gibt es einen Pfad, der Provider-Inhalte, -Header oder -Fehlertexte ungefiltert zurückgibt?

#### INV-11 Keine Auflösung von URLs oder Dateien
- **Aussage:** Das Gateway ruft nie eine URL aus Request- oder Antwortinhalten ab und öffnet keine vom Client benannten Dateien.
- **Quelle:** Master v0.2 §02 Lifecycle 2; §06 Data Plane.
- **Durchsetzung:** Kein HTTP-Client ausserhalb des Egress-Moduls (INV-01, INV-07); keine Dateisystemzugriffe im Request-Pfad.
- **Test:** T07, T-SEC-07 (Netzwerksenke registriert keine Verbindung).
- **Review-Check:** Verarbeitet der PR URLs oder Pfade anders als als reinen Text?

#### INV-12 Kein Bypass über Vorschau, Dry-run oder Verbindungstest
- **Aussage:** Preview und Dry-run lösen nie einen Provideraufruf aus. Der Verbindungstest einer Modellroute sendet ausschliesslich einen festen, eingebauten synthetischen Text. Es gibt keinen generischen Proxy-Endpunkt.
- **Quelle:** Master v0.2 §03 Policy-Format («Dry-run nie als externe Bypass-Route»); §06 (Preview, «kein generischer Proxy-Endpunkt»); §07 Model Routes.
- **Durchsetzung:** Preview-Code hat keinen Zugriff auf den Egress-Port; Testtext ist eine Konstante im Code; der Verbindungstest läuft durch dieselbe Pipeline und dieselbe Egress-Funktion wie jeder Request (INV-01) und wird auditiert (INV-33, INV-35).
- **Test:** T-SEC-02, T-SEC-05 (Fake Provider erhält bei Preview null Aufrufe; Verbindungstest-Payload entspricht der Konstante).
- **Review-Check:** Führt der PR einen Endpunkt oder eine Admin-Funktion ein, die Text an ein Modellziel senden kann?

### B. Keine Rohtexte ausserhalb des flüchtigen Request-Speichers

#### INV-13 Keine Persistenz von Rohtext
- **Aussage:** Rohtext, Treffertexte, Platzhalter-Zuordnungen und daraus abgeleitete Hashes werden nirgends persistiert: nicht in Datenbank, Zählerdienst, Dateien, Queues, Caches oder Backups.
- **Quelle:** Leitplanken; Master v0.2 §04 Audit und Fehler (keine Treffertexte, keine Prompt-Hashes); §05 («Keine Textpayloads», Retention 0 Tage); §03 Transformation (keine Hashes als Anonymisierung).
- **Durchsetzung:** Keine Freitextspalten für Request-Daten; Zähler-Schlüssel nur aus serverseitigen IDs; keine Memoisierung auf Text; Pipeline ohne Broker; Root-Dateisystem read-only.
- **Test:** T08, T-SEC-08 (Canary-Scan über DB-Dump, Zählerdienst, Dateisystem). Keine Memoisierung: Ruff-Regel TID251 (`functools.lru_cache`, `functools.cache` in `packages/privacy` und `packages/inference`, threat-model.md LP-20) und `tests/architecture/test_core_purity.py`.
- **Review-Check:** Schreibt der PR Werte in DB, Zählerdienst, Datei oder Cache, die aus Request- oder Antworttext stammen können?

#### INV-14 Logs, Traces und Metriken nur aus einer Metadaten-Allowlist
- **Aussage:** Beobachtbarkeitsdaten enthalten nur freigegebene Metadatenfelder. Nie enthalten: Rohtext, Treffertexte, Modellantworten, Prompt-Hashes, Header, Query-Strings, Stacktraces mit Payload, Secrets.
- **Quelle:** Leitplanken; Master v0.2 §04 Audit und Fehler; §02 Stack (OpenTelemetry nur mit Metadaten-Allowlist); §08 Beobachtbarkeit.
- **Durchsetzung:** Einziger Log-Kanal ist ein typisierter Event-Logger; Span-Attribute und Exception-Events laufen durch einen Allowlist-Prozessor; Metrik-Labels nur aus Enums; keine HTTP- oder DB-Auto-Instrumentation mit Inhalten (threat-model.md LP-04 bis LP-07, LP-14).
- **Test:** T08, T19, T-SEC-08.
- **Review-Check:** Enthält der PR einen Log-, Span- oder Metrikaufruf mit einer Variablen, die Text, Header oder eine Exception-Meldung tragen kann?

#### INV-15 Fehlerantworten folgen dem Fehlervertrag
- **Aussage:** Jede Fehlerantwort besteht aus Code, statischer Meldung und request_id. Kein Eingabe-Echo, keine Provider-Fehlertexte, keine Stacktraces, keine internen Details.
- **Quelle:** Master v0.2 §06 Fehlervertrag; §03 Transformation («Keine Offenlegung des Originals im Fehlertext»); §07 UX Acceptance.
- **Durchsetzung:** Eigene Handler für Validierungs-, HTTP- und unerwartete Fehler; Meldungen aus festem Katalog; Modelle mit unterdrückter Eingabe in Fehlern (threat-model.md LP-01 bis LP-03, Q-03, Q-04).
- **Test:** T10, T-SEC-09 (Fuzzing mit Canary).
- **Review-Check:** Gibt der PR eine Meldung zurück, die aus einer Exception, einer Eingabe oder einer Providerantwort gebildet wird?

#### INV-16 Keine Debug- oder Diagnosemodi in Produktion
- **Aussage:** In produktiven Umgebungen sind Debug-Modus, Debug-Log-Level, Traceback-Antworten, Header-Capture und Request-Logging der Inferenz-Runtime ausgeschlossen. Unsichere Konfiguration verhindert den Start.
- **Quelle:** Master v0.2 §02 Lifecycle 1 (keine Requestbody-Logs); §08 Local AI Deployment (keine Prompt-/Response-Logs); §08 Beobachtbarkeit.
- **Durchsetzung:** Start-Selbsttest mit Deny-Liste für Umgebungsvariablen und Flags; Konfiguration als typisiertes Objekt ohne freie Schalter (threat-model.md LP-03, LP-05, LP-13, LP-17).
- **Test:** T-SEC-10, T-SEC-24.
- **Review-Check:** Führt der PR einen Diagnose- oder Debug-Schalter, eine neue Umgebungsvariable oder ein höheres Log-Detail ein?

#### INV-17 Browser hält Rohtext nur im Arbeitsspeicher
- **Aussage:** Der Webchat speichert Verlauf und Eingaben nur im RAM der Seite. Kein localStorage, sessionStorage, IndexedDB, Cache Storage, Service Worker; kein Rohtext in URLs; Antworten mit `Cache-Control: no-store`.
- **Quelle:** Master v0.2 §07 User Journey 2; §06 Response-Headers; §04 Auth und Schlüssel (keine Tokens im localStorage).
- **Durchsetzung:** ESLint-Verbote für Storage-APIs und Konsole; kein Persistenz-Plugin im State-Management; Header zentral gesetzt.
- **Test:** T08, T-SEC-11 (Playwright-Scan nach Canary-Chat).
- **Review-Check:** Nutzt der PR Browser-Speicher, URL-Parameter oder eine Bibliothek mit Persistenz für Chat-Inhalte?

#### INV-18 Ausgabe wird als Text dargestellt, nie ausgeführt
- **Aussage:** Antworttexte und alle fremdbestimmten Werte werden escaped dargestellt. Kein HTML-Rendering, keine externen Bilder, kein Link-Prefetch, keine automatische Zwischenablage. CSV-Exporte neutralisieren Formeln.
- **Quelle:** Master v0.2 §03 Output; §07 User Journey 4; §07 Admin Screens (CSV-Formel-Injection); §07 UX Acceptance (CSP).
- **Durchsetzung:** Kein `dangerouslySetInnerHTML`; restriktive Content-Security-Policy; kein Markdown-Renderer ohne freigegebenes ADR.
- **Test:** T13, T-SEC-11, T-SEC-21.
- **Review-Check:** Rendert der PR Inhalte als HTML oder Markdown, lädt er externe Ressourcen oder lockert er die CSP?

#### INV-19 Keine externe Telemetrie
- **Aussage:** Weder Backend, Frontend noch Inferenzdienst senden Daten an Dritte: keine Analytics, kein Session-Replay, kein Crash-Reporting, keine externen Fonts, kein Lizenz-Heartbeat. Telemetrie geht nur an intern konfigurierte Ziele.
- **Quelle:** Leitplanken (keine Telemetrie); Master v0.2 §07 UX Acceptance; §08 Varianten (ohne Lizenz-Heartbeat/Telemetry); §12 Arbeitsweise 5.
- **Durchsetzung:** Abhängigkeits-Denylist; CSP `connect-src 'self'`; Default-Deny-Egress.
- **Test:** T15, T19, T-SEC-12.
- **Review-Check:** Fügt der PR eine Abhängigkeit oder Ressource hinzu, die selbstständig Verbindungen nach aussen aufbaut?

#### INV-20 Kein Swap, keine Core Dumps
- **Aussage:** Prozesse, die Rohtext halten (Gateway, Inferenzdienst), laufen ohne Swap und ohne Core Dumps.
- **Quelle:** Master v0.2 §02 Lifecycle 8.
- **Durchsetzung:** `RLIMIT_CORE=0` und `PR_SET_DUMPABLE=0` beim Start des Gateway-Prozesses, Container ohne Swap, Host-`core_pattern` ohne Crash-Collector (`RLIMIT_CORE` wirkt nicht, wenn der Host Core Dumps an ein Programm leitet; threat-model.md LP-09, Q-21); Umsetzung auf Host-Ebene im Track infra.
- **Test:** T-SEC-10, T-SEC-24.
- **Review-Check:** Ändert der PR Prozessstart, Container-Limits oder Host-Konfiguration dieser Dienste?

### C. Identität, Mandantentrennung, Autorisierung

#### INV-21 Tenant und Actor stammen nur aus verifizierter Identität
- **Aussage:** Mandant und handelnde Identität werden serverseitig aus Session oder API-Key bestimmt, nie aus Client-Headern, Body, Pfad oder Query. Bei mehreren Mandanten gilt nur eine explizite, serverseitig geprüfte Auswahl.
- **Quelle:** Master v0.2 §01 P02; §02 Lifecycle 1; §06 Control Plane.
- **Durchsetzung:** Request-Kontext wird ausschliesslich in der Auth-Schicht erzeugt und ist unveränderlich; kein Modellfeld `tenant_id` in Client-Requests; Mitgliedschaften entstehen nur für das Paar (`iss`, `sub`), nie über den E-Mail-Claim (threat-model.md Abschnitt 9.1).
- **Test:** T05, T-SEC-14, T-SEC-27.
- **Review-Check:** Liest der PR eine Mandanten- oder Benutzerkennung aus Client-Daten, oder ordnet er Identitäten über einen anderen Claim als (`iss`, `sub`) zu?

#### INV-22 Tenant-Kontext in jeder Datenbanktransaktion
- **Aussage:** Jede Transaktion auf mandantenbezogenen Daten setzt den Tenant-Kontext aus der verifizierten Identität; ohne Kontext gibt es keinen Zugriff. RLS ist aktiviert und erzwungen; App-Rollen sind weder Owner noch dürfen sie RLS umgehen.
- **Quelle:** Master v0.2 §05 Tenant Enforcement.
- **Durchsetzung:** Zentrale Session-Factory setzt den Kontext transaktionslokal; kein direkter Verbindungszugriff im Anwendungscode; getrennte Migrationsrolle. DDL-Details: Track data.
- **Test:** T05 (echte PostgreSQL, Pool-Wechsel, Hintergrundjobs); Katalogtest «alle Mandantentabellen mit erzwungener RLS».
- **Review-Check:** Fügt der PR eine Tabelle, einen Job oder einen DB-Zugriff ausserhalb der Session-Factory hinzu?

#### INV-23 Jede Route deklariert Authentisierung und Scope
- **Aussage:** Jede Route ausser den internen Health-Endpunkten verlangt Authentisierung und eine explizite Scope-Prüfung. Neue Routen sind standardmässig verweigert. Keine Wildcard-Rolle im Kundenpfad.
- **Quelle:** Master v0.2 §04 Rollen und Rechte; §06 Control Plane; §07 Navigation (Backend erzwingt Rechte).
- **Durchsetzung:** Routen werden nur über eine Factory registriert, die einen Scope verlangt; Matrix Rolle x Endpunkt maschinenlesbar (threat-model.md Abschnitt 9.4).
- **Test:** T06, T-SEC-13 (Meta-Test über alle registrierten Routen, generierte Matrix).
- **Review-Check:** Führt der PR eine Route ein oder ändert er einen Scope, und ist die Matrix nachgeführt?

#### INV-24 Kein Zugriff und kein Existenz-Orakel für fremde Ressourcen
- **Aussage:** Jede `resource_id` wird gegen den Mandanten des Aufrufers geprüft. Fremde und nicht existierende Ressourcen liefern dieselbe 404-Antwort.
- **Quelle:** Master v0.2 §06 Control Plane (IDOR-Schutz); §06 Fehlervertrag (404 für fremde Ressourcen).
- **Durchsetzung:** Zugriff nur über mandantengebundene Repository-Funktionen; zusammengesetzte Schlüssel (§05).
- **Test:** T05, T-SEC-14 (je Route generiert).
- **Review-Check:** Lädt der PR eine Ressource nur anhand ihrer ID?

#### INV-25 Autorisierung ist unabhängig vom LLM
- **Aussage:** Kein Modelloutput (Klassifizierer oder Zielmodell) beeinflusst Authentisierung, Autorisierung, Policy-Auswahl, Routenwahl oder Konfiguration. Modelle lösen keine Aktionen aus.
- **Quelle:** Leitplanken; Master v0.2 §04 Prompt Injection / Excessive Agency; §03 Output.
- **Durchsetzung:** Die Privacy-Bibliothek hat keinen Zugriff auf Auth-, Policy-Verwaltungs- oder Routing-Module; Modellresultate sind reine Datenobjekte.
- **Test:** T13, T-SEC-02.
- **Review-Check:** Wird ein Modellresultat für eine Entscheidung ausserhalb der Trefferbildung verwendet?

#### INV-26 OIDC, Session und CSRF vollständig geprüft
- **Aussage:** ID Tokens werden auf Issuer, Audience, Signatur (Algorithmus-Allowlist), Ablauf und Nonce geprüft; Login mit Code + PKCE. Tokens liegen nie in Browser-Speichern. Sessions laufen über Secure-/HttpOnly-/SameSite-Cookies; jede zustandsändernde cookie-authentifizierte Anfrage ist CSRF-geschützt.
- **Quelle:** Master v0.2 §04 Auth-Angriff; §04 Auth und Schlüssel; §07 UX Acceptance.
- **Durchsetzung:** Etablierte OIDC-Bibliothek, keine eigene Token-Kryptografie; zentrale Cookie- und CSRF-Middleware (threat-model.md Abschnitt 9.1 und 9.3).
- **Test:** T06, T-SEC-15, T-SEC-27.
- **Review-Check:** Ändert der PR Login, Einladung, Token-Prüfung, Session-Laufzeit, Cookie-Attribute, CORS oder nimmt er Routen von der CSRF-Prüfung aus?

#### INV-27 API-Keys: hohe Entropie, nur Digest gespeichert, sofort widerrufbar
- **Aussage:** API-Keys haben mindestens 256 Bit Zufall aus dem CSPRNG, werden einmal angezeigt und nur als Präfix und HMAC-Digest mit Pepper gespeichert. Vergleich konstantzeitlich. Widerruf und Ablauf wirken beim nächsten Request.
- **Quelle:** Master v0.2 §04 Auth und Schlüssel; §01 P01.
- **Durchsetzung:** Ein Modul für Erzeugung und Prüfung; Pepper nur im Secret Store; kein positiver Auth-Cache im MVP; Fehlversuche drosseln die Quelle, sperren aber nie den Key (threat-model.md Abschnitt 9.2, Q-17, Q-18).
- **Test:** T06, T12, T-SEC-16.
- **Review-Check:** Speichert, loggt oder cacht der PR Key-Material, oder vergleicht er Digests mit `==`?

#### INV-28 Provider-Zugangsdaten nur aus dem Secret Store, kein Passthrough
- **Aussage:** Die Client-Authorization wird nie an einen Provider weitergegeben. Provider-Secrets kommen zur Laufzeit aus dem Secret Store und erscheinen nicht in Code, Images, Umgebungsdateien im Repo, Datenbank, Logs oder Antworten.
- **Quelle:** Master v0.2 §04 Auth und Schlüssel; §04 Secret Exposure; §06 (nie Provider-Key); §08 Baseline (Secret injection zur Laufzeit).
- **Durchsetzung:** Header-Allowlist im Adapter (INV-06); Datenmodell hält nur `secret_ref`; Secret-Scan in CI.
- **Test:** T-SEC-05, T08 mit Secret-Canary, Secret-Scan.
- **Review-Check:** Berührt der PR Secrets, Umgebungsvariablen oder Provider-Header?

#### INV-29 Secrets sind über die API nur schreibbar
- **Aussage:** Nach der Erstellung gibt keine Antwort ein Secret zurück: weder Provider-Secrets noch API-Key-Geheimnisse (ausser der einmaligen Anzeige bei der Erzeugung), auch nicht maskiert mit ableitbaren Teilen ausser dem Präfix.
- **Quelle:** Master v0.2 §06 Control Plane; §07 Admin Screens.
- **Durchsetzung:** Getrennte Ein- und Ausgabemodelle; Secret-Felder im OpenAPI-Vertrag als `writeOnly`.
- **Test:** T-SEC-17.
- **Review-Check:** Enthält ein Antwortmodell ein Feld, das ein Secret oder dessen Digest trägt?

### D. Policy- und Audit-Integrität

#### INV-30 Policies sind unveränderliche Versionen; ein Request nutzt genau eine
- **Aussage:** Eine Policy-Version wird nach dem Anlegen nie geändert. Aktivierung ist ein eigener, auditierter Vorgang. Jeder Request arbeitet mit einer konsistenten Momentaufnahme aus Policy und Modellfreigabe und protokolliert deren Version. Es gibt keinen Override durch Nutzer.
- **Quelle:** Master v0.2 §02 Lifecycle 3; §03 Policy-Format; §04 Policy Tampering.
- **Durchsetzung:** Nur INSERT auf Policy-Versionen; Digest über die Definition; Snapshot wird einmal je Request geladen und unverändert durchgereicht.
- **Test:** T09.
- **Review-Check:** Ändert der PR bestehende Policy-Datensätze oder lädt er Policy-Teile mehrfach innerhalb eines Requests?

#### INV-31 Das Plattform-Minimum ist nicht unterschreitbar
- **Aussage:** Keine Mandanten-Policy und keine Freigabe schwächt die Plattform-Mindestregeln ab.
- **Quelle:** Master v0.2 §03 Policy-Format; §07 Admin Screens (Mindestregeln nicht editierbar).
- **Durchsetzung:** Prüfung beim Kompilieren der Policy **und** abschliessende Begrenzung bei der Auswertung (effektive Aktion ist mindestens die des Plattform-Minimums).
- **Test:** T-SEC-03 (Property-Test über generierte Policies).
- **Review-Check:** Ändert der PR Plattform-Defaults, die Aktionsordnung oder die Policy-Auswertung?

#### INV-32 Lockerungen brauchen eine zweite Identität
- **Aussage:** Die Aktivierung einer Policy-Version, die gemäss deterministischer Vergleichsfunktion eine Lockerung ist, verlangt Antrag und Freigabe durch zwei verschiedene, berechtigte Identitäten; die Autorenschaft allein gilt nicht als Zustimmung. Die Freigabe ist an Digest, Scope und Vergleichsbasis gebunden. Nicht vergleichbare Änderungen gelten als Lockerung. Änderungen an Modellrouten und Provider-Konfigurationen mit lockernder Wirkung unterliegen derselben Regel.
- **Quelle:** Master v0.2 §03 Policy-Format (Vier-Augen-Prinzip); §04 Rollen und Rechte; §06 (`policy:approve`). Formale Definition: threat-model.md Abschnitt 9.5 (Vorschlag, Entscheidung E-03 offen).
- **Durchsetzung:** Serverseitige Funktion `is_loosening(alt, neu)`; Prüfung Antragsteller ungleich Freigeber auf Identitätsebene; Servicekonten ohne Antrags- und Freigaberecht. Grenze: belegt sind zwei Identitäten, nicht zwei natürliche Personen (threat-model.md Abschnitt 9.5, Regel 9).
- **Test:** T09, T-SEC-18.
- **Review-Check:** Fügt der PR eine Policy-Dimension oder ein veränderbares Routen- bzw. Provider-Attribut hinzu, und ist es in der Vergleichsfunktion und deren Tests berücksichtigt?

#### INV-33 Audit-Start vor Egress, Audit-Ende vor Antwort
- **Aussage:** Ohne erfolgreich geschriebenes Start-Ereignis wird kein Modellziel angesprochen. Schlägt das Abschluss-Ereignis nach dem Versand fehl, wird die Antwort nicht freigegeben und ein Alarm ausgelöst; das Start-Ereignis bleibt erhalten.
- **Quelle:** Master v0.2 §04 Audit und Fehler; §02 Lifecycle 8; §11 (AUD-01 vor erstem echten Provideraufruf).
- **Durchsetzung:** Audit-Start ist Vorbedingung des Freigabeobjekts (INV-01); Antwortfreigabe erst nach bestätigtem Abschluss.
- **Test:** T03, T14.
- **Review-Check:** Ändert der PR die Reihenfolge von Audit, Egress und Antwort?

#### INV-34 Audit ist append-only, allowlist-basiert und selbst protokolliert
- **Aussage:** Die Anwendung kann Audit-Ereignisse weder ändern noch löschen. Ereignisse enthalten nur die Felder der Allowlist; keine Treffertexte, Prompt-Hashes, Header, Query-Strings oder Stacktraces. Lesezugriffe auf Audit-Daten werden protokolliert.
- **Quelle:** Master v0.2 §04 Audit und Fehler; §04 Audit Tampering; §05 Tenant Enforcement (Audit-Schreibrolle ohne UPDATE/DELETE).
- **Durchsetzung:** Eigene DB-Rolle; geschlossene, typisierte Event-Klassen; Retention nur über die Maintenance-Rolle.
- **Test:** T08, T-SEC-19.
- **Review-Check:** Fügt der PR ein Audit-Feld hinzu oder nimmt ein Feld freie Zeichenketten auf?

#### INV-35 Jede Mutation der Control Plane wird auditiert
- **Aussage:** Jede zustandsändernde Verwaltungsaktion erzeugt ein Admin-Ereignis mit Akteur, Aktion, Ressource und Zeit; schlägt das Schreiben fehl, findet die Mutation nicht statt.
- **Quelle:** Master v0.2 §06 Control Plane («Mutationen auditieren»); §04 Rollen und Rechte (Supportzugriff mit Audit).
- **Durchsetzung:** Mutation und Admin-Ereignis in derselben Transaktion; Routen-Factory verlangt eine Audit-Aktion für mutierende Methoden.
- **Test:** T-SEC-13.
- **Review-Check:** Enthält der PR eine mutierende Route oder einen Job ohne Admin-Ereignis?

### E. Eingabe und Ressourcen

#### INV-36 Harte Limits vor teurer Arbeit, Quoten atomar
- **Aussage:** Grössen-, Nachrichten-, Token-, Zeit- und Concurrency-Limits sowie Mandantenquoten greifen, bevor Klassifizierer oder Provider belastet werden, in der Reihenfolge Authentisierung, Rate-Limit, Schema, Grösse. Budget- und Quotenprüfung ist atomar.
- **Quelle:** Master v0.2 §02 Lifecycle 1 und 2; §04 DoS/Kosten; §06 Data Plane (Startlimits); §08 Local AI Deployment (bounded queue, Timeouts); §10 T11.
- **Durchsetzung:** Limits als Konfiguration mit Obergrenzen im Code; Bodylimit zusätzlich in der Anwendung beim Lesen des Bodys, nicht nur am Ingress und nicht nur anhand der Längenangabe; Gesamtfrist je Provider-Call; Reservierung vor dem Aufruf, Abrechnung danach; Zeitbudget für den Rule Scanner.
- **Test:** T11, T-SEC-22.
- **Review-Check:** Führt der PR Arbeit vor Authentisierung oder Limitprüfung aus, oder hebt er ein Limit an?

#### INV-37 Striktes Eingabeschema
- **Aussage:** Unbekannte Felder, doppelte JSON-Schlüssel, nicht unterstützte Rollen, Typen und Parameter, ungültige Unicode-Sequenzen sowie andere Content-Types als JSON werden abgelehnt. `stream` ist immer `false`.
- **Quelle:** Master v0.2 §02 Lifecycle 2; §06 (unbekannte Felder und doppelte JSON-Schlüssel ablehnen; Data Plane).
- **Durchsetzung:** Modelle mit `extra="forbid"` und striktem Typmodus; eigener JSON-Parser-Schritt für doppelte Schlüssel, da der Standardparser sie akzeptiert (threat-model.md Q-20); Content-Type-Allowlist.
- **Test:** T07, T-SEC-09.
- **Review-Check:** Lockert der PR ein Modell (optionale Freifelder, `Any`, `dict`) oder akzeptiert er einen weiteren Content-Type?

### F. Lieferkette, Betrieb, Aussagen

#### INV-38 Nur synthetische Daten, keine echten Secrets
- **Aussage:** Repository, Tests, Fixtures, Demos, CI und Dokumentation enthalten ausschliesslich synthetische Daten und offensichtlich unechte Secrets. Keine Produktionskopien in Testumgebungen.
- **Quelle:** Leitplanken; Master v0.2 §10 Testdaten; §08 Environments; §12 Arbeitsweise 3 und 4.
- **Durchsetzung:** Fixture-Linter (nur reservierte Testdomains wie `example.test`), Secret-Scan, Review.
- **Test:** T-SEC-23.
- **Review-Check:** Enthält der PR Beispieldaten, die echt sein könnten, oder Schlüssel, die nicht eindeutig als unecht erkennbar sind?

#### INV-39 Gepinnte und verifizierte Artefakte
- **Aussage:** Abhängigkeiten sind mit Hashes gepinnt, Images per Digest referenziert und signiert, Modellartefakte mit dokumentiertem Digest und Lizenz hinterlegt. Zur Laufzeit wird nichts nachgeladen.
- **Quelle:** Master v0.2 §04 Supply Chain; §08 Baseline; §08 Local AI Deployment; §03 Detector-Port.
- **Durchsetzung:** Installation nur aus Lockfiles; Signatur- und Digest-Prüfung im Deployment und beim Start.
- **Test:** T20, T-SEC-23.
- **Review-Check:** Fügt der PR eine Abhängigkeit, eine Action, ein Image oder ein Modell hinzu, und sind Lizenz, Version und Digest dokumentiert?

#### INV-40 Gehärtete Laufzeit, keine öffentlich erreichbaren internen Dienste
- **Aussage:** Container laufen als Nicht-Root mit reduzierten Capabilities und ohne Docker-Socket; Datenbank, Detector, Zählerdienst und Health-Endpunkte sind nicht öffentlich erreichbar.
- **Quelle:** Master v0.2 §08 Baseline; §06 (Health intern).
- **Durchsetzung:** IaC und Compose-Definitionen mit Konformitätsprüfung; Details: Track infra.
- **Test:** T-SEC-24.
- **Review-Check:** Öffnet der PR einen Port, mountet er Host-Ressourcen oder erhöht er Container-Rechte?

#### INV-41 Keine unzulässigen Aussagen
- **Aussage:** UI, API-Texte, Dokumentation und Repository enthalten keine Zusicherung vollständiger Erkennung, Anonymität, Rechtskonformität, Zertifizierung oder Marktführerschaft.
- **Quelle:** Leitplanken; Master v0.2 §04 Grenzen; §07 UX Acceptance; §12 Definition of Done.
- **Durchsetzung:** Claim-Linter mit Phrasenliste über Text- und UI-Dateien; Review.
- **Test:** T-SEC-23.
- **Review-Check:** Enthält der PR nutzer- oder kundensichtbare Aussagen über Schutzwirkung?

#### INV-42 Platzhalter sind request-lokal und nicht umkehrbar
- **Aussage:** Platzhalter gelten nur innerhalb eines Requests; es gibt kein persistentes Mapping und keine Reidentifikation. Platzhalterähnliche Zeichenfolgen aus Nutzertext oder Providerantwort, die im Request nicht vergeben wurden, werden erkannt und neutralisiert. Platzhalter sind keine Hashes der Originalwerte.
- **Quelle:** Master v0.2 §03 Transformation; §03 Output; §01 P07.
- **Durchsetzung:** Zuordnung lebt im Request-Objekt und wird nicht serialisiert; Output-Filter kennt die Menge vergebener Platzhalter. Offen ist das Verhalten im mehrstufigen Chat, wenn Platzhalter früherer Antworten im Verlauf stehen (threat-model.md GAP-SEC-18).
- **Test:** T01, T04, T-SEC-21.
- **Review-Check:** Speichert, serialisiert oder exportiert der PR eine Zuordnung zwischen Platzhalter und Original?

## 3. Zuordnung Invariante, Risiko, Test

| Invariante | Risiken | Tests | Automatisierung |
|---|---|---|---|
| INV-01 | RISK-SEC-02, -12, -24 | T03, T16, T-SEC-01, T-SEC-02 | Test + Architekturregel |
| INV-02 | RISK-SEC-12 | T03, T10, T16, T-SEC-01 | Test + Lint |
| INV-03 | RISK-SEC-02, -03, -13 | T17, T-SEC-03, T-SEC-20 | Property-Test |
| INV-04 | RISK-SEC-02, -13 | T16, T17 | Test |
| INV-05 | RISK-SEC-02, -13, -24 | T18, T-SEC-04, T-SEC-20 | Meta-Test |
| INV-06 | RISK-SEC-02, -04 | T01, T07, T-SEC-05 | Test |
| INV-07 | RISK-SEC-04, -27 | T07, T-SEC-06, T-SEC-07 | Lint + Netzwerktest |
| INV-08 | RISK-SEC-12 | T10 | Test |
| INV-09 | RISK-SEC-15, -27 | T15, T18, T19, T-SEC-24 | Test + Konformität |
| INV-10 | RISK-SEC-03, -14 | T04, T10, T13, T-SEC-21 | Test |
| INV-11 | RISK-SEC-03, -04 | T07, T-SEC-07 | Netzwerktest |
| INV-12 | RISK-SEC-24 | T-SEC-02, T-SEC-05 | Test + Architekturregel |
| INV-13 | RISK-SEC-11 | T08, T-SEC-08 | Canary |
| INV-14 | RISK-SEC-11, -27 | T08, T19, T-SEC-08 | Canary + Lint |
| INV-15 | RISK-SEC-11, -16 | T10, T-SEC-09 | Fuzzing |
| INV-16 | RISK-SEC-11, -17, -21 | T-SEC-10, T-SEC-24 | Selbsttest |
| INV-17 | RISK-SEC-11 | T08, T-SEC-11 | E2E + Lint |
| INV-18 | RISK-SEC-14, -20 | T13, T-SEC-11, T-SEC-21 | E2E + Lint |
| INV-19 | RISK-SEC-11, -27 | T15, T19, T-SEC-12 | Denylist + Netzwerktest |
| INV-20 | RISK-SEC-22 | T-SEC-10, T-SEC-24 | Selbsttest + Konformität |
| INV-21 | RISK-SEC-01, -26 | T05, T-SEC-14, T-SEC-27 | Test |
| INV-22 | RISK-SEC-01 | T05 | Integrationstest |
| INV-23 | RISK-SEC-01, -17 | T06, T-SEC-13 | Meta-Test |
| INV-24 | RISK-SEC-01 | T05, T-SEC-14 | Generierter Test |
| INV-25 | RISK-SEC-03 | T13, T-SEC-02 | Architekturregel |
| INV-26 | RISK-SEC-06, -20, -26 | T06, T-SEC-15, T-SEC-27 | Test |
| INV-27 | RISK-SEC-06, -18 | T06, T12, T-SEC-16 | Test |
| INV-28 | RISK-SEC-05 | T08, T-SEC-05 | Test + Secret-Scan |
| INV-29 | RISK-SEC-05 | T-SEC-17 | Vertragstest |
| INV-30 | RISK-SEC-07, -18 | T09 | Test |
| INV-31 | RISK-SEC-07 | T-SEC-03 | Property-Test |
| INV-32 | RISK-SEC-07 | T09, T-SEC-18 | Property-Test |
| INV-33 | RISK-SEC-08 | T03, T14 | Test |
| INV-34 | RISK-SEC-08, -23 | T08, T-SEC-19 | Integrationstest |
| INV-35 | RISK-SEC-08 | T-SEC-13 | Meta-Test |
| INV-36 | RISK-SEC-09, -18 | T11, T-SEC-22 | Last- und Zeittest |
| INV-37 | RISK-SEC-24 | T07, T-SEC-09 | Fuzzing |
| INV-38 | RISK-SEC-10 | T-SEC-23 | Linter + Secret-Scan |
| INV-39 | RISK-SEC-10, -15 | T20, T-SEC-23 | CI-Gate |
| INV-40 | RISK-SEC-21 | T-SEC-24 | Konformität |
| INV-41 | – (Leitplanke) | T-SEC-23 | Linter |
| INV-42 | RISK-SEC-19 | T01, T04, T-SEC-21 | Test |

## 4. PR-Checkliste (Kurzform für die PR-Vorlage)

Der Autor beantwortet jede Frage mit «nein» oder «ja, siehe …». Bei «ja» prüft der Reviewer die genannten Invarianten im Detail.

| Nr. | Frage | Invarianten |
|---|---|---|
| C-01 | Neuer oder geänderter Weg, auf dem Text ein Modellziel erreichen kann, oder Verarbeitung von URLs und Pfaden? | INV-01, INV-06, INV-07, INV-08, INV-11, INV-12 |
| C-02 | Neue oder geänderte Fehlerbehandlung, Defaults oder Schalter im Request-Pfad? | INV-02, INV-15, INV-16 |
| C-03 | Änderung an Detektion, Trefferauflösung, Transformation oder Output-Filter, oder Verwendung eines Modellresultats ausserhalb der Trefferbildung? | INV-03, INV-04, INV-05, INV-10, INV-25, INV-42 |
| C-04 | Neues Request- oder Response-Feld, neuer Parameter, neuer Content-Type? | INV-05, INV-29, INV-37 |
| C-05 | Neuer Log-, Span-, Metrik- oder Audit-Aufruf, neues Feld darin? | INV-14, INV-34 |
| C-06 | Neuer Schreibzugriff auf DB, Zählerdienst, Datei, Cache oder Browser-Speicher? | INV-13, INV-17, INV-22 |
| C-07 | Neue Route, neuer Scope, geänderte Rollenprüfung oder Ressourcenabfrage per ID? | INV-21, INV-23, INV-24, INV-35 |
| C-08 | Änderung an Login, Session, Cookies, CSRF, CORS, API-Keys oder Secrets? | INV-26, INV-27, INV-28, INV-29 |
| C-09 | Änderung an Policy-Format, Policy-Auswertung, Aktivierung, Plattform-Defaults oder an veränderbaren Attributen von Modellrouten und Provider-Konfigurationen? | INV-30, INV-31, INV-32 |
| C-10 | Änderung an Reihenfolge oder Inhalt von Audit-Start und Audit-Ende? | INV-33, INV-34 |
| C-11 | Rendering fremdbestimmter Inhalte, CSP, externe Ressourcen im Frontend? | INV-18, INV-19 |
| C-12 | Neue Abhängigkeit, Action, Image, Modell, Runtime-Konfiguration oder Umgebungsvariable? | INV-09, INV-16, INV-19, INV-39 |
| C-13 | Änderung an Limits, Timeouts, Queues, Quoten? | INV-36 |
| C-14 | Änderung an Containern, Ports, Netzwerk, Prozessstart? | INV-20, INV-40 |
| C-15 | Neue Beispiel- oder Testdaten, kundensichtbare Texte? | INV-38, INV-41 |
| C-16 | Sind für jede berührte Invariante Tests ergänzt oder angepasst und im PR benannt? | alle |

Zusätzlich verlangt Master v0.2 §12 Arbeitsweise 4 in jedem PR: Ticket, Anforderungen, Architekturentscheidung, Tests, Datenschutz-/Security-Auswirkungen, Migrations-/Rollback-Hinweis.

## 5. Ausnahmen und Änderungen am Katalog

- **Verletzung entdeckt:** PR wird nicht gemergt. Ist die Verletzung bereits auf `main`, gilt sie als Security-Finding; betrifft sie einen Pfad mit echten Daten, greift der Incident-Ablauf (threat-model.md Abschnitt 12).
- **Invariante nicht einhaltbar:** Funktion sperren, Issue eröffnen, ADR mit Alternativen vorlegen (Master v0.2 §12 Arbeitsweise 5). Es gibt keine zeitlich befristete Ausnahme im produktiven Pfad.
- **Neue Invariante:** bei neuem Datenpfad, neuem Vertrauensbereich oder nach einem Vorfall. Nach-MVP-Funktionen (Dateien, reversible Mappings, MCP; Master v0.2 §11) erhalten ein eigenes Threat Model und eigene Invarianten, bevor Code entsteht.
- **Änderung oder Streichung:** nur per ADR, mit Begründung, Auswirkung auf Risiken und Tests, Review durch Security Engineer und Freigabe durch den Owner. Die IDs bleiben stabil; gestrichene IDs werden nicht neu vergeben.
- **Versionierung:** Der Katalog wird mit dem Code versioniert; die PR-Vorlage verweist auf den Stand im selben Commit.

## 6. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| I-01 | Verbindlichkeit des Katalogs | (a) alle Invarianten sind harte Merge-Gates; (b) Abstufung in «hart» und «Soll» | (a): die Aussagen stammen aus den verpflichtenden Teilen der Spezifikation; Durchsetzungsmechanismen und einzelne Konkretisierungen (z. B. INV-12, INV-27, INV-32) sind Vorschläge und werden mit den genannten Entscheidungen bestätigt |
| I-02 | Freigabe von Katalogänderungen | (a) Security Engineer und Owner; (b) zusätzlich Privacy Owner bei Gruppe B und D | (b) |
| I-03 | Zeitpunkt der Automatisierung | (a) alle zugeordneten Tests vor dem Phase-Gate zur Implementierung als Gerüst vorhanden; (b) Tests entstehen mit dem jeweiligen Ticket, das Gate prüft nur die Zuordnung | (b), mit CI-Prüfung «jede Invariante hat mindestens einen Test», sobald der betreffende Code existiert |
| I-04 | «Sofortiger Widerruf» in INV-27 | (a) kein Auth-Cache, DB-Abfrage je Request; (b) Cache mit kurzer, dokumentierter Frist | (a) für den MVP; (b) erst bei gemessenem Bedarf per ADR |
| I-05 | API-Dokumentation in Produktion (`/docs`, OpenAPI-Auslieferung) | (a) deaktiviert; (b) nur authentifiziert; (c) öffentlich | (a) in Produktion; der Vertrag liegt ohnehin im öffentlichen Repo |
| I-06 | Durchsetzungsmuster für INV-01 (Freigabeobjekt und Import-Regeln) | (a) wie vorgeschlagen; (b) nur Tests ohne strukturelle Regel | (a), als ADR festhalten |

Weitere Entscheidungen mit Auswirkung auf einzelne Invarianten stehen in threat-model.md Abschnitt 16: E-01 (INV-07), E-02 (INV-26), E-03 und E-04 (INV-32), E-07 (INV-18), E-09 (INV-26, INV-27). Offene Lücken mit Wirkung auf Invarianten: GAP-SEC-16 (INV-30, INV-32), GAP-SEC-17 (INV-21, INV-26), GAP-SEC-18 (INV-42).

## 7. Auswirkungen auf das Backlog

| Ticket (Vorschlag) | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| SECX-01 | PR-Vorlage mit Checkliste C-01 bis C-16, CODEOWNERS für sicherheitskritische Pfade, Pflicht-Check «Invarianten» | SEC-01 | Merge ohne ausgefüllte Checkliste und grünen Check nicht möglich |
| SECX-15 | Rückverfolgbarkeit: Testmarkierung je Invariante und CI-Schritt, der fehlende Zuordnungen meldet | SECX-01 | CI schlägt fehl, wenn eine Invariante mit vorhandenem Code keinen Test hat |
| SECX-16 | Statische Regeln für INV-02, INV-07, INV-14, INV-17, INV-18 (Lint/SAST) | SEC-01 | Regeln laufen als Pflicht-Check, je Regel ein positives und ein negatives Beispiel |
| SECX-17 | Architekturregeln für INV-01, INV-12, INV-25 (Import-Grenzen, Freigabeobjekt) | API-01 | T-SEC-02 grün |
| SECX-18 | Fixture- und Claim-Linter für INV-38 und INV-41 | SEC-01 | T-SEC-23 deckt beide Linter ab |

Der Präfix `SECX-` ist provisorisch (siehe GAP-SEC-15 in threat-model.md); die endgültigen Ticket-IDs vergibt der Integrator. Die Tickets SECX-02 bis SECX-14 sowie SECX-19 und SECX-20 sind in threat-model.md Abschnitt 17 beschrieben; jedes Spec-Ticket (IAM-01, DB-01, API-01, PRIV-01 bis PRIV-03, POL-01, ROUTE-01, AUD-01, COST-01, UI-01, OPS-01) erhält als Abnahmekriterium zusätzlich die Tests der von ihm berührten Invarianten gemäss Abschnitt 3.
