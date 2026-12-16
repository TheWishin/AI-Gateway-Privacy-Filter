<!--
Pull-Request-Vorlage Gateway AI
Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Engineering Manager · Bezug: Master-Spezifikation v0.2
Regeln: docs/process/engineering-handbuch.md (Abschnitte 8 bis 11).

PR-Titel: englisch, Conventional Commits, Ticket in Klammern,
z. B. "feat(privacy): add AHV13 checksum recognizer (PRIV-01)".
Beschreibung: deutsch. Jedes Pflichtfeld ausfüllen oder "nicht betroffen" mit einem Satz begründen.

DIESES REPOSITORY IST ÖFFENTLICH. Keine Rohprompts, keine echten Daten, keine Secrets,
keine Personennamen, keine internen Hostnamen, keine Details unbehobener Schwachstellen.
-->

## Zusammenfassung

<!-- Was ändert sich und warum? Zwei bis fünf Sätze. -->

## Pflichtfelder (Master v0.2 §12 Arbeitsweise 4)

### 1. Ticket

<!-- Genau ein Ticket: ID und Issue-Verweis, z. B. PRIV-01, Closes #NN oder Refs #NN.
     "Closes" schliesst das Issue beim Merge; nur im letzten PR eines Tickets verwenden, sonst "Refs". -->

### 2. Anforderungen

<!-- Umgesetzte oder berührte Anforderungs-IDs (FR-, NFR-, SEC-, PRV-, OPS-, UX-, QA-, CON-)
     und die Akzeptanzkriterien des Tickets, die dieser PR erfüllt. -->

### 3. Architekturentscheid

<!-- Betroffene ADR(s) oder "kein Architekturentscheid berührt, weil ...".
     Abweichung von der Spezifikation nur mit ADR oder GAP-Verweis. -->

### 4. Tests

<!-- Neue und geänderte Tests, zugeordnete Test-IDs (T01–T20, weitere).
     Negative Fälle? Was wurde NICHT getestet und warum? -->

### 5. Datenschutz- und Security-Auswirkungen

<!-- Berührte Datenflüsse, Datenkategorien, Egress, Logging, Audit, Auth, Mandantentrennung.
     Zutreffende Auslöserfragen C-01 bis C-16 und Invarianten (INV-nn) aus
     docs/security/sicherheitsinvarianten.md, Abschnitt 4, nennen. Oder "keine, weil ...". -->

### 6. Migrations- und Rollback-Hinweis

<!-- Migration (Expand/Contract), Verträglichkeit mit der Vorversion, Rollback-Weg.
     Oder "nicht betroffen, weil ...". -->

## Sicherheitsinvarianten-Kurzcheck

<!-- Ankreuzen heisst: geprüft und eingehalten. Nicht ankreuzbare Punkte unten erklären;
     ein offener Punkt ist ein Blocker. -->

- [ ] **Kein Rohtext in Logs oder Fehlern:** keine Prompts, Antworten, Treffertexte, Modellantworten oder Prompt-Hashes in Logs, Traces, Metriken, Fehlermeldungen, Caches oder Audit.
- [ ] **Fail-closed:** jeder neue oder geänderte Fehlerpfad sperrt; kein Fallback, kein Fail-open-Schalter.
- [ ] **Mandantenkontext serverseitig:** Mandant und Actor stammen aus der verifizierten Identität, nie aus Client-Headern oder dem Request-Body; RLS wird nicht umgangen.
- [ ] **Nur synthetische Testdaten:** keine echten Namen, Adressen, Kennnummern oder Schlüssel; E-Mail-Adressen nur mit reservierten Testdomains; Test-Secrets offensichtlich unecht.
- [ ] **Keine neuen Egress-Pfade:** keine neuen ausgehenden Ziele, keine Telemetrie, keine vom Client gesteuerten URLs, keine Redirects, kein Nachladen zur Laufzeit.
- [ ] **Modell entscheidet nicht:** kein Ergebnis des lokalen Modells hebt einen Regeltreffer oder eine Policy-Entscheidung auf.
- [ ] **Keine neue Persistenz von Inhalten:** keine Speicherung von Prompts, Antworten oder Platzhalter-Zuordnungen (Datenbank, Datei, Cache, Browser-Speicher).
- [ ] **Keine verbotenen Claims** in Code, UI-Texten und Dokumentation (z. B. «100% anonym», «DSGVO-zertifiziert», «alle KI-Nutzung geschützt»).

<!-- Erklärung zu nicht angekreuzten Punkten: -->

## Sensitive Pfade und Lockerungen

- [ ] Dieser PR berührt **keinen** sensitiven Pfad (Privacy-Kern, Auth, Audit, Provider-Adapter/Egress, Logging/Telemetrie, Migrationen/RLS, CI/Infra, Abhängigkeiten/Modelle, API-Vertrag, Policy-Defaults, Sicherheitsdokumente/-tests; Handbuch 9.3).
- [ ] Dieser PR berührt einen sensitiven Pfad: zusätzlicher **Security-Review** und Freigabe durch einen Menschen nötig (Label `review:security`).
- [ ] Dieser PR enthält eine **Lockerung** (Handbuch 15.4): Begründung, ADR- oder Ticket-Verweis und Freigabe durch zwei Menschen nötig.

## Dokumentation

- [ ] Doku, Runbook, ADR und Changelog sind aktualisiert **oder** nicht betroffen, weil: <!-- Begründung -->

## Autorenschaft und Review

<!-- Rollen statt Personennamen. -->

- Autor: <!-- Mensch oder KI-Agent, mit Fachrolle -->
- Code-Review: <!-- Mensch oder KI-Agent, mit Rolle; nicht identisch mit dem Autor -->
- Security-Review (falls nötig): <!-- Rolle -->

## Vor «Ready for review»

- [ ] PR setzt genau ein Ticket um und ist klein genug für einen Review (Richtwert 400 geänderte Zeilen).
- [ ] Lokale Vorprüfung (Format, Lint, Typen, Tests) und CI-Pflichtchecks sind grün.
- [ ] Der Branch ist auf dem Stand von `main`.
- [ ] Beschreibung, Diff und Testausgaben enthalten keine Secrets, echten Daten oder vertraulichen Angaben.
