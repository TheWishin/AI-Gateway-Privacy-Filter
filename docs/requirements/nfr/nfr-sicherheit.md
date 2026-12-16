# Nichtfunktionale Anforderungen: Sicherheit mit messbaren Kriterien

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §04 (Risikotabelle, Rollen und Rechte, Auth und Schlüssel, Audit und Fehler, Incident Response, Grenzen), §05 Tenant Enforcement, §06 Data Plane und Fehlervertrag, §08 CI/CD und Release Gate, §10 Testmatrix und Release Gates; INV-01 bis INV-42, SEC-001 bis SEC-098, NFR-014 bis NFR-016, QA-019, QA-020

Rolle: Requirements Engineer. Dieses Dokument enthält **keine Messwerte**. Es legt für jede Kontrolle aus Master v0.2 §04 ein binäres oder numerisches Erfüllungskriterium, das Messverfahren und den Nachweis fest.

## 1. Zweck, Abgrenzung und Kennzeichnung

1. **Grundlage.** Die Aussagen der Kontrollen stehen bereits in `docs/security/sicherheitsinvarianten.md` (INV-nn) und `docs/security/threat-model.md` (RISK-SEC-nn, T-SEC-nn) sowie als funktionale Sicherheitsanforderungen in `docs/requirements/anforderungskatalog-teil-a.md` (SEC-nnn). Dieses Dokument formuliert sie nicht neu. Es ergänzt nur, **woran** die Erfüllung gemessen wird und **welcher Wert** für Pilot und Ausbau gilt.
2. **Nicht Gegenstand.** Erkennungsqualität (Recall, Precision, Leak-Rate) ist in NFR-007 bis NFR-016 geregelt; Latenz in `nfr-latenzbudget.md`; Verfügbarkeit, RPO und RTO in `nfr-verfuegbarkeit-und-wiederherstellung.md`. Datenschutzanforderungen ohne Sicherheitsbezug folgen in einem eigenen NFR-Dokument.
3. **Kennzeichnung der Zielwerte.** **[S]** wörtlich aus Master v0.2 belegt (Kapitel angegeben). **[V]** «Vorschlag» dieses Teams mit Begründung in Abschnitt 5 oder in der Zeile. **[A]** Annahme. Ein Zielwert «0» oder «100 %», der sich aus einer Spezifikationsformulierung wie «für jede Route», «keine» oder «kein» ergibt, gilt als [S]; die Umrechnung in eine Zahl ist keine inhaltliche Änderung.
4. **Pilot und Ausbau.** «Pilot» = Release für den begrenzten Pilot gemäss Release Gates §10 (Variante A, Low-Risk-Workflows, PostgreSQL mit RLS, OIDC). «Ausbau» = Releases nach dem MVP (§11: R1.1 ff., Variante B On-Prem, mehr Mandanten). Wo beide Spalten gleich sind, ist der Wert eine Invariante und wird im Ausbau nicht gelockert.
5. **Nachweisarten.** `T01`–`T20` gemäss §10; `T-SEC-nn` gemäss threat-model.md Abschnitt 13; «CI» = automatischer Pflicht-Check je Pull Request mit archiviertem Report; «Gate» = Prüfung am Release Gate (§08, §10) mit Protokoll im Repo ohne Rohdaten (QA-025).
6. **ID-Raum.** `NFR-SEC-01` bis `NFR-SEC-44`. Keine Kollision mit NFR-001 bis NFR-016, NFR-SCL-01 bis -06, NFR-LAT-nn und NFR-AVL-nn.

## 2. Allgemeine Messregeln

1. **Negativtests zählen Wirkungen, nicht Statuscodes allein.** Ein Negativtest gilt nur als bestanden, wenn neben dem erwarteten Status auch der Fake Provider, der Egress-Sink und die Datenbank keine Wirkung zeigen (Zählung «Provideraufrufe = 0», «geänderte Zeilen = 0»).
2. **Abdeckung wird generiert, nicht gepflegt.** Wo ein Kriterium «für jede Route» oder «für jede Tabelle» gilt, wird die Grundmenge zur Laufzeit aus der Anwendung bzw. dem Datenbankkatalog ermittelt (Routenregister, `pg_class`). Eine handgepflegte Liste ist kein Nachweis.
3. **Kontrollprobe Pflicht.** Jede Canary-, Scan- oder Integritätsprüfung enthält eine absichtlich platzierte Kontrollprobe, die gefunden werden muss. Ohne gefundene Kontrollprobe ist der Lauf ungültig (gleiche Regel wie T12 N12).
4. **Rückverfolgbarkeit.** Jeder Test trägt die Markierung der NFR-SEC-ID zusätzlich zur INV-Markierung (Vorschlag analog INV-Regel 4: `@pytest.mark.nfr("NFR-SEC-01")`). Ein CI-Schritt meldet NFR-SEC-IDs ohne zugeordneten Test, sobald der betroffene Code existiert [V].
5. **Fehlschlag = Blockade.** Ein nicht erfülltes Kriterium mit Zielwert [S] blockiert Merge bzw. Release. Es wird nicht durch Konfiguration ausgesetzt (INV-Regel 2).

## 3. Anforderungen

### 3.1 Tenant Escape / IDOR (§04 Zeile 1)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-01 | Anteil der Routen mit Ressourcen- oder Mandantenbezug, für die ein negativer Cross-Tenant-Test existiert; Anzahl erfolgreicher Cross-Tenant-Zugriffe | Generierter Test je Route aus dem Routenregister, Tenant A greift auf IDs von B zu; inklusive Poolwechsel, Hintergrundjobs, Exporte. T05, T-SEC-14 | 100 % / 0 [S] | 100 % / 0 [S] | §04 Nachweis «für jede Route»; §10 T05 | INV-21, INV-24, SEC-033 |
| NFR-SEC-02 | Unterschied zwischen Antwort auf fremde und auf nicht existierende Ressource (Status, Body ohne `request_id`, Header) | Paarvergleich je Route im selben Test wie NFR-SEC-01 | 0 Abweichungen [S] | 0 [S] | §06 Fehlervertrag (404 für fremde Ressourcen) | INV-24 |
| NFR-SEC-03 | Anteil der Tabellen mit `tenant_id`, auf denen RLS `ENABLE` und `FORCE` aktiv ist; Anzahl App-Rollen mit Owner-Recht oder `BYPASSRLS`; Zeilen, die eine Transaktion ohne Tenant-Kontext liest | Katalogtest gegen echte PostgreSQL in CI und nach jedem Restore (T12 N6) | 100 % / 0 / 0 [S] | 100 % / 0 / 0 [S] | §05 Tenant Enforcement | INV-22 |
| NFR-SEC-04 | Wirkung einer fremden `tenant_id` oder Mandantenkennung in Header, Body, Pfad oder Query | T-SEC-14: Spoofing-Fälle je Route; Prüfung, dass Kontext unverändert bleibt | 0 [S] | 0 [S] | §01 P02; §02 Lifecycle 1 | INV-21 |

### 3.2 PII-Leak (§04 Zeile 2)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-05 | Anteil der Einträge im Datenpfad-Inventar mit mindestens einem Canary-Test; Canary-Treffer ausserhalb des erlaubten transformierten Inhalts | T08, T19, T-SEC-08, T-SEC-11; Inventar aus threat-model.md Abschnitt 7 und `docs/security/dateninventar.md` | 100 % / 0 [S] | 100 % / 0 [S] | §04 Nachweis «aller Datenpfade»; §10 T08 | SEC-034; verfeinert NFR-015 um die Abdeckung |
| NFR-SEC-06 | Felder und Header am Fake Provider ausserhalb der Payload-Allowlist; Provideraufrufe durch Preview und Dry-run | T-SEC-05 je Adapter (OpenAI, Anthropic, Gemini, Demo-Anbieter) | 0 / 0 [S] | 0 / 0 [S] | §02 Lifecycle 6; §06 Preview «kein Provideraufruf» | INV-06, INV-12 |

Leak-Rate und Recall sind kein Gegenstand dieses Dokuments (NFR-009 bis NFR-016). Hinweis: Ein Ergebnis «0 Canary-Leaks» belegt nur die geprüften Pfade, nicht vollständige Erkennung (§04 Grenzen).

### 3.3 Prompt Injection / Excessive Agency (§04 Zeile 3)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-07 | Bei Injection-Fixtures in Prompt und Providerantwort: Änderungen an Policy, Rolle, Scope oder Route; ausgeführte Tool-Calls; unerlaubte Netzwerkaufrufe; Script-Ausführungen im Browser | T13, T-SEC-20, T-SEC-11; Egress-Monitor und Audit-Diff vor/nach Lauf | 0 je Grösse [S] | 0 [S] | §04 Nachweis «Injection-Fixtures, kein unerlaubter Netzwerkaufruf»; §10 T13 | INV-25, SEC-009, SEC-036 |
| NFR-SEC-08 | Regeltreffer, die durch ein Klassifizierer-Resultat entfallen oder abgeschwächt werden | Property-Test über generierte Kombinationen Regeltreffer × Modellresultat (T-SEC-03, T17); Umfang je Lauf ≥ 1'000 Fälle [V] | 0 [S] | 0 [S] | §03 Verarbeitungsstrategie 3 | INV-03 |

### 3.4 SSRF / Exfiltration (§04 Zeile 4)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-09 | Verbindungen zu Zielen ausserhalb der Egress-Allowlist bei Redirect, IP-Literal, privaten und IPv6-Adressen, DNS-Rebinding-Simulation, nicht freigegebenem Modell oder Region | T07, T-SEC-07 im isolierten Netz mit Egress-Sink und DNS-Canary | 0 [S] | 0 [S] | §04 Zeile 4; §10 T07 | INV-07, INV-11, SEC-037 |
| NFR-SEC-10 | Statische Funde: `verify=False`, `follow_redirects=True`, `trust_env` ungleich `False`, HTTP-Client ausserhalb der Factory | T-SEC-06 als CI-Regel mit je einem positiven und negativen Beispiel | 0 [S] | 0 [S] | §04 Kontrollen «keine Redirects, keine Client-URLs» | INV-07 |
| NFR-SEC-11 | Erreichbarkeit der lokalen Inferenzroute von ausserhalb des privaten Netzes; Erreichbarkeit der Verwaltungsendpunkte der Runtime vom Gateway | T-SEC-24 (Konformität), T19; externe Portprüfung | nein / nein [S] erstes, [V] zweites | nein / nein | §04 «getrennte private lokale Route»; §08 Local AI | INV-09, SEC-038 |

### 3.5 Secret Exposure (§04 Zeile 5)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-12 | Offene Secret-Scan-Funde in Repository inklusive Historie, Images, CI-Ausgaben und Logproben | CI: Secret-Scan je Pull Request mit Push-Schutz und eigenem Muster für den Gateway-Key-Präfix; Image-Scan je Build | 0 [S] | 0 [S] | §04 Nachweis «Secret Scan»; §08 Baseline | INV-28, SEC-042 |
| NFR-SEC-13 | Antwortmodelle mit Secret-Feld oder Digest; Klartext eines API-Keys nach der Erstellungsantwort abrufbar | T-SEC-17 (OpenAPI-Lint `writeOnly`, Vertragstest) | 0 / nein [S] | 0 / nein [S] | §04 «einmal anzeigen»; §06 Control Plane | INV-29, SEC-070 |
| NFR-SEC-14 | Rotationstest für Provider-Secret, API-Key und Pepper: Fehlerantworten auf gültige Requests während der Rotation; Gültigkeit des alten Werts nach Abschluss | T12 Übung 3 (T12-K-nn) auf Staging, Protokoll je Release | 0 / ungültig [S] für Rotation; Pepper [V] | wie Pilot | §04 Nachweis «Rotationstest»; §08 Release Gate «Secret-Rotation» | SEC-041, OPS-067, GAP-SEC-07 |
| NFR-SEC-15 | Maximales Alter je Credential-Art (Rotationsintervall) | Inventar der Credentials mit Erstellungsdatum; täglicher Bericht über überfällige Einträge | «Vorschlag» siehe 5.2 [V] | «Vorschlag» siehe 5.2 [V] | §04 «kurzlebige Credentials, Rotation» (ohne Wert) | SEC-040 |

### 3.6 Auth-Angriff sowie Auth und Schlüssel (§04 Zeile 6, Abschnitt «Auth und Schlüssel»)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-16 | Entropie des geheimen Teils eines API-Keys aus dem CSPRNG | Unit-Test: dekodierte Länge ≥ 32 Byte; Review: Quelle Betriebssystem-CSPRNG; T-SEC-16 | ≥ 256 Bit [S] | ≥ 256 Bit [S] | §04 Auth und Schlüssel | INV-27, SEC-069 |
| NFR-SEC-17 | Persistierte Key-Bestandteile ausser Präfix, HMAC-Digest und Pepper-Version; Digest-Vergleiche ohne konstantzeitliche Funktion | DB-Dump-Prüfung mit Kontroll-Key; SAST-Regel gegen `==` auf Digests | 0 / 0 [S] | 0 / 0 [S] | §04 «nur Präfix und HMAC-Digest … konstantzeitlicher Vergleich» | SEC-071, SEC-072 |
| NFR-SEC-18 | Erfolgreiche Requests mit einem Key nach dessen Widerruf oder Ablauf; Provideraufrufe dabei | T06, T-SEC-16: Widerruf, unmittelbar folgender Request | 0 / 0 [S]; Zeitfenster 0 Requests (kein positiver Auth-Cache) [V] | wie Pilot; Cache nur per ADR | §04 «sofortiger Widerruf» | SEC-073, I-04 |
| NFR-SEC-19 | Anteil der OIDC-Manipulationsfälle (`iss`, `aud`, Signatur und `alg`, `exp`, `nonce`, `state`, fehlendes PKCE), die abgelehnt werden; Provideraufrufe dabei | T06, T-SEC-15 Negativmatrix | 100 % / 0 [S] | 100 % / 0 [S] | §04 Zeile 6; §04 «OIDC Code + PKCE» | INV-26, SEC-043, SEC-074 |
| NFR-SEC-20 | Akzeptierte Zugriffe einer Admin-Rolle ohne MFA-Nachweis | T06 mit IdP-Testinstanz; Prüfung des MFA-Claims (Verfahren offen, GAP-SEC-10) | 0 [S] | 0 [S] | §04 «MFA für Admins» | SEC-044 |
| NFR-SEC-21 | Zustandsändernde cookie-authentifizierte Routen ohne CSRF-Prüfung; Session-Cookies ohne `Secure`, `HttpOnly`, `SameSite`; Tokens in localStorage, sessionStorage oder IndexedDB | T-SEC-15 (CSRF-Negativtest je Route aus Routenregister), T-SEC-11 (Browser-Storage nach Login) | 0 / 0 / 0 [S] | 0 / 0 / 0 [S] | §04 «session CSRF-Schutz, sichere Cookies»; «keine Tokens im localStorage» | SEC-045, SEC-046, SEC-075 |
| NFR-SEC-22 | Am Ingress aushandelbare TLS-Versionen; Provider-Egress mit Zertifikatsprüfung | TLS-Scan je Release gegen Staging (Verbindungsversuch je Protokollversion); T-SEC-06 | TLS 1.0/1.1 abgelehnt, 1.2 und 1.3 angenommen [S]; Egress mit Prüfung [S] | 1.3 angenommen [S «bevorzugt»]; 1.2 nur mit Forward Secrecy [V] | §04 «TLS 1.2+ (bevorzugt 1.3)» | SEC-080 |
| NFR-SEC-23 | Anteil der Deployment-Varianten mit dokumentierter interner Absicherung (mTLS oder Netzwerkisolation); von aussen erreichbare interne Dienste (DB, Detector, Zählerdienst, Health) | IaC-Review; externe Portprüfung; T-SEC-24 | 100 % / 0 [S] | 100 % / 0 [S] | §04 «interne mTLS/Netzwerkisolation nach Deployment»; §08 Baseline | INV-40, SEC-081 |
| NFR-SEC-24 | Provider-Aufrufe mit Client-Authorization oder Gateway-Token im Header | T-SEC-05 am Fake Provider | 0 [S] | 0 [S] | §04 «Keine Pass-through-Authorization» | INV-28, SEC-082 |

### 3.7 Policy Tampering (§04 Zeile 7)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-25 | Erfolgreiche Änderungen einer bestehenden Policy-Version; Requests, die bei parallelem Publish oder Rollback Teile zweier Versionen nutzen | T09 mit parallelen Requests; UPDATE-Versuch mit App-Rolle | 0 / 0 [S] | 0 / 0 [S] | §04 «versionierte immutable Policies»; §10 T09 | INV-30 |
| NFR-SEC-26 | Aktivierte Lockerungen mit nur einer Identität; Fälle, in denen die effektive Aktion das Plattform-Minimum unterschreitet | T-SEC-18, T-SEC-03 (Property-Tests) | 0 / 0 [S] | 0 / 0 [S] | §03 Policy-Format (Vier-Augen, Plattform-Minimum); §04 Rollen | INV-31, INV-32 |
| NFR-SEC-27 | Rollback erzeugt neue Aktivierung mit Admin-Ereignis; Benutzer-Override einer Sperre über Parameter, Header oder UI | T09 Rollbacktest; T13 | ja / 0 [S] | ja / 0 [S] | §04 Nachweis «Manipulations- und Rollbacktests», «kein User-Override» | SEC-048, INV-35 |

### 3.8 Audit Tampering sowie Audit und Fehler (§04 Zeile 8)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-28 | Erfolgreiche UPDATE- oder DELETE-Versuche der App-Rolle auf Audit-Tabellen | T-SEC-19 | 0 [S] | 0 [S] | §04 Nachweis «Lösch-/Änderungsversuch»; §05 | INV-34 |
| NFR-SEC-29 | Anteil injizierter Manipulationen (Löschung, Änderung, Einfügung je ein Fall), die der Integritätscheck erkennt; Restore des Auditexports | Manipulationstest gegen Kopie; Restore-Übung T12 | 100 % [V Umfang], erfolgreich [S] | 100 %, erfolgreich | §04 «Integritätscheck … Restore» | SEC-049, SEC-050 |
| NFR-SEC-30 | Provideraufrufe ohne committetes Start-Ereignis; freigegebene Antworten nach Abschlussfehler; Alarm bei Abschlussfehler | T03, T14 | 0 / 0 / ausgelöst [S] | wie Pilot | §04 Audit und Fehler; §10 T14 | INV-33, SEC-086 bis SEC-090 |
| NFR-SEC-31 | Audit- und Logfelder ausserhalb der Allowlist; Lesezugriffe auf Audit ohne eigenes Ereignis | Schema-Test der Event-Klassen; T08 Canary; T-SEC-19 | 0 / 0 [S] | 0 / 0 [S] | §04 Audit-Allowlist, «Audit-Zugriff selbst protokollieren» | INV-34, SEC-083 bis SEC-085 |

### 3.9 DoS / Kosten (§04 Zeile 9)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-32 | Anteil korrekt abgelehnter Requests über den Startlimits (Payload > 64 KiB → 413; > 30 Nachrichten oder `max_tokens` > 2048 → 400); Klassifizierer- oder Provideraufrufe für abgelehnte Requests | T11 Fälle B, M, K; T-SEC-09 (auch ohne Längenangabe, direkt an der Anwendung) | 100 % / 0 [S] Limits als «konfigurierbare Startlimits» | Limits nach Messung, nie ohne Obergrenze im Code [V] | §06 Data Plane; §02 Lifecycle 1 | INV-36, INV-37 |
| NFR-SEC-33 | Budget- oder Quotenüberschreitung bei parallelen Requests; Beeinträchtigung von Tenant B, wenn A sein Kontingent erschöpft | T11 Fälle A und I; Parallelität ≥ 50 gleichzeitige Requests [V] | 0 / 0 [S] | 0 / 0 [S] | §04 «tenantbezogene Quoten»; §10 T11 «Limits atomar» | SEC-053 |
| NFR-SEC-34 | Laufzeit des Regel-Scanners für pathologische Eingaben (ReDoS-Korpus); Anteil der Mandanten, die die Klassifizierer-Warteschlange monopolisieren können | T-SEC-22 | innerhalb Timeout B5 gemäss `nfr-latenzbudget.md` [V]; 0 % | wie Pilot | §04 «Zeit- und Concurrencylimits»; §08 bounded queue | INV-36, SEC-051, SEC-052 |
| NFR-SEC-35 | Automatische Ausweichroute bei offenem Circuit Breaker oder Providerfehler | T10 | 0 [S] | 0 [S] | §04 «circuit breaker»; §03 Fail closed | INV-08, SEC-054 |

### 3.10 Supply Chain (§04 Zeile 10)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-36 | Anteil hash-gepinnter Abhängigkeiten (Python und npm), per Commit-SHA gepinnter Actions, per Digest referenzierter und signierter Images; SBOM und Provenance je Release-Artefakt | CI-Reports (T-SEC-23), archiviert je Release | 100 % / je 1 [S] | 100 % / je 1 [S]; On-Prem: SBOM an Kunden [S] | §04 Zeile 10; §08 Release Gate | INV-39, SEC-055, SEC-057 bis SEC-059 |
| NFR-SEC-37 | Offene SCA- und Image-Scan-Befunde der Stufen kritisch und hoch am Merge; Abhängigkeiten oder Modelle mit unzulässiger oder ungeprüfter Lizenz | CI: SCA, Image-Scan, Lizenzscan als Pflicht-Check | 0 / 0 [V] am Merge (§10 nennt nur das Release Gate) | 0 / 0 [V] | §04 «SCA, Lizenzreview»; §10 Release Gates | SEC-056, SEC-060 |

### 3.11 Rollen und Rechte (§04 Abschnitt «Rollen und Rechte»)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-38 | Anteil der Zellen der Rolle-x-Endpunkt-Matrix mit Testfall; Routen ohne deklarierten Scope; Wildcard-Rollen im Kundenpfad | T-SEC-13 (generierte Matrix aus Routenregister), T06 | 100 % / 0 / 0 [S] | 100 % / 0 / 0 [S] | §04 Rollen («Keine Wildcard-Rolle»); §04 Nachweis «Token- und Rollenmatrix» | INV-23, SEC-032, SEC-047 |
| NFR-SEC-39 | Lesezugriffe der Rolle Platform operator auf Mandantendaten ohne Supportgrant; Supportzugriffe ohne Kundengenehmigung, nach Ablauf oder ohne Audit-Ereignis; Rohtext in Supportansichten | Integrationstest mit Operator-Identität; T08 Canary in Supportpfad | 0 / 0 / 0 / 0 [S] | wie Pilot | §04 Rollen und Rechte | SEC-061, SEC-067 |
| NFR-SEC-40 | Mutierende Control-Plane-Routen ohne Admin-Ereignis in derselben Transaktion | T-SEC-13 | 0 [S] | 0 [S] | §06 «Mutationen auditieren» | INV-35 |

### 3.12 Incident Response, Findings und Release Gate (§04 Incident Response und Grenzen, §08, §10)

| ID | Erfüllungskriterium | Messverfahren und Nachweis | Pilot | Ausbau | Bezug v0.2 | Verweis |
|---|---|---|---|---|---|---|
| NFR-SEC-41 | Zeit von der Auslösung bis zur Wirksamkeit von Routen-, Mandanten- und Key-Sperre; Egress laufender Requests nach Sperre | T-SEC-25 Abschaltübung vor dem ersten echten Provideraufruf und je Release | ≤ 60 s [V] (Vorschlag E-11); 0 [S] | wie Pilot | §04 Incident Response «Route abschalten, Schlüssel widerrufen» | threat-model.md Abschnitt 12, E-11 |
| NFR-SEC-42 | Offene Security-Findings der Stufen kritisch und hoch ohne Behebung am Release Gate | Findings-Register (Pentest, Review, Scans, DAST) mit Schweregrad und Nachtest | 0 [S] | 0 [S] | §10 Release Gates; §08 «Pentest-Fixliste» | QA-019, OPS-065, OPS-066 |
| NFR-SEC-43 | Behebungsfrist je Schweregrad ab Bestätigung des Findings | Findings-Register, monatliche Auswertung «Anteil fristgerecht behoben» | «Vorschlag» siehe 5.1 [V] | «Vorschlag» siehe 5.1 [V] | keine Frist in v0.2 | – |
| NFR-SEC-44 | Bericht eines unabhängigen Pentests und eines unabhängigen Security-Reviews mit Fixliste und Nachtest liegt vor | Gate: Bericht einer an der Entwicklung nicht beteiligten Stelle; siehe Abschnitt 4 | vorhanden [S] | vorhanden je Major-Release [V] | §04 Grenzen «Unabhängiger Pentest vor produktivem Pilot»; §10 «unabhängiger Security-Review»; §12 Arbeitsweise 6 | SEC-097, QA-020 |

## 4. Pentest und unabhängiger Security-Review: offenes, nicht ersetzbares Gate

1. **Status: offen.** Weder Pentest noch unabhängiger Security-Review sind beauftragt oder durchgeführt. NFR-SEC-44 ist zum Stand dieses Dokuments **nicht erfüllt**.
2. **Nicht ersetzbar.** Alle übrigen Nachweise dieses Dokuments (CI-Reports, T01–T20, T-SEC-nn, interne Reviews, KI-gestützte Code-Reviews, automatische Scans, DAST) ersetzen weder den Pentest noch den unabhängigen Review. Sie sind Voraussetzung, nicht Ersatz.
3. **Unabhängigkeit** heisst: Die prüfende Stelle war an Entwurf und Umsetzung nicht beteiligt (Katalog QA-020). Ob Pentest und Review dieselbe Stelle sein dürfen, ist offen (AMB-25, OP-SEC-03).
4. **Wirkung.** Ohne erfülltes NFR-SEC-44 und NFR-SEC-42 gibt es keinen produktiven Pilot mit echten Daten (§04 Grenzen, §10 Release Gates, Charter Abschnitt 9).
5. **Demo D1** (Charter Abschnitt 13) ist kein Pilot und braucht dieses Gate nicht. Es verarbeitet ausschliesslich synthetische Daten und wird nicht produktiv deployt. Aus dem Demo lässt sich keine Aussage über die Erfüllung dieses Dokuments ableiten.

## 5. Gekennzeichnete Vorschläge ohne Spezifikationswert

Die Spezifikation nennt weder Behebungsfristen noch Rotationsintervalle. Die folgenden Werte sind «Vorschlag» dieses Teams und brauchen die Bestätigung des Owners (OP-SEC-01, OP-SEC-02).

### 5.1 Behebungsfristen für Security-Findings (NFR-SEC-43) [V]

| Schweregrad | Eindämmung | Behebung oder dokumentierte Abschaltung der Funktion | Release-Wirkung |
|---|---|---|---|
| kritisch | ≤ 24 h | ≤ 7 Kalendertage | blockiert jedes Release (NFR-SEC-42 [S]) |
| hoch | ≤ 72 h | ≤ 30 Kalendertage | blockiert jedes Release (NFR-SEC-42 [S]) |
| mittel | – | ≤ 90 Kalendertage | kein Blocker; im Release-Bericht ausgewiesen |
| niedrig | – | nächstes geplantes Minor-Release oder begründete Ablehnung | kein Blocker |

Begründung: Die Release-Blockade für kritisch und hoch ist [S]; eine Frist macht zusätzlich messbar, wie lange ein bekanntes Finding im Pilotbetrieb offen bleibt. Die Werte sind Teamvorschlag ohne Normbezug. Schweregradskala: Vorschlag CVSS-Basiswert mit «kritisch» ab 9.0 und «hoch» ab 7.0, UNVERIFIZIERT (Modellwissen) bezüglich der Skalengrenzen der CVSS-Spezifikation; Entscheid in OP-SEC-01. «Eindämmung» kann die Abschaltung einer Route oder Funktion sein (INV-Regel 2: Funktion sperren statt Ausnahme).

### 5.2 Rotationsintervalle und Laufzeiten (NFR-SEC-15) [V]

| Credential | Pilot | Ausbau | Begründung |
|---|---|---|---|
| Gateway-API-Key (Servicekonto) | Ablaufdatum Pflicht, höchstens 365 Tage | höchstens 180 Tage | Ablaufdatum Pflicht bereits in threat-model.md 9.2; Höchstwert begrenzt die Wirkdauer eines unbemerkt abgeflossenen Keys |
| Provider-Secret (BYOK oder Betreiber) | höchstens 90 Tage, soweit der Provider Rotation ohne Unterbruch zulässt | wie Pilot | Wirkdauer begrenzen; Machbarkeit je Provider im Track providers prüfen |
| Pepper für API-Key-Digests | nur bei Verdacht oder Personalwechsel mit Zugriff; erzwingt Neuausgabe aller Keys | geplant, höchstens alle 365 Tage, mit paralleler Pepper-Version | Pepper-Rotation macht alle Keys ungültig (threat-model.md Abschnitt 12); setzt GAP-SEC-07 voraus |
| CI- und Deployment-Credentials | föderierte Tokens, höchstens 1 h gültig | wie Pilot | §04 «kurzlebige Credentials»; threat-model.md Abschnitt 11 «kurzlebige, föderierte Credentials» |
| Web-Session | Idle 30 min, absolut 8 h | wie Pilot | übernommen aus threat-model.md 9.3 (dort ebenfalls Vorschlag), nicht neu festgelegt |
| alle | sofort bei Verdacht auf Abfluss und beim Austritt einer Person mit Kenntnis | wie Pilot | §04 Incident Response «Schlüssel widerrufen»; RISK-SEC-26 |

## 6. Abdeckung der zehn Risikozeilen aus §04

| §04 Risiko | NFR-SEC | Nachweis laut §04 | Zusätzliche Nachweise |
|---|---|---|---|
| Tenant Escape / IDOR | 01–04 | negative Cross-Tenant-Tests je Route | T05, T-SEC-14, Katalogtest |
| PII-Leak | 05, 06 | synthetische Canary-Tests aller Datenpfade | T08, T19, T-SEC-05, T-SEC-08 |
| Prompt Injection / Excessive Agency | 07, 08 | Injection-Fixtures, kein unerlaubter Netzwerkaufruf | T13, T17, T-SEC-03, T-SEC-20 |
| SSRF / Exfiltration | 09–11 | SSRF- und Egress-Tests | T07, T-SEC-06, T-SEC-07, T-SEC-24 |
| Secret Exposure | 12–15 | Secret Scan, Rotationstest | T12, T-SEC-17, CI |
| Auth-Angriff | 16–24 | Token- und Rollenmatrix | T06, T-SEC-11, T-SEC-15, T-SEC-16, TLS-Scan |
| Policy Tampering | 25–27 | Manipulations- und Rollbacktests | T09, T-SEC-03, T-SEC-18 |
| Audit Tampering | 28–31 | Lösch-/Änderungsversuch, Restore | T03, T14, T-SEC-19, T12 |
| DoS/Kosten | 32–35 | Last- und Budgettests | T10, T11, T-SEC-09, T-SEC-22 |
| Supply Chain | 36, 37 | CI-Reports | T-SEC-23 |

Ergänzend: Rollen NFR-SEC-38 bis -40; Incident Response, Findings und Gate NFR-SEC-41 bis -44.

## 7. Geltung im Demo-Schnitt D1

Das Demo (Charter Abschnitt 13) ist kein Nachweis für dieses Dokument. Für die Umsetzung gilt als Orientierung:

| Gruppe | Im Demo D1 anwendbar | Begründung |
|---|---|---|
| NFR-SEC-05, -06, -07, -09, -10, -12, -13, -16 bis -18, -21, -24, -25, -32, -35, -36 | ja, als Testziel | Funktionen sind im D1-Umfang enthalten (Regeln, Egress, API-Keys mit Präfix, HMAC und Pepper, Session-Cookie mit CSRF, versionierte Richtlinie, Limits) |
| NFR-SEC-01 bis -04, -38 bis -40 | eingeschränkt | ein Mandant, keine Rollen; RLS entfällt mit SQLite. Mandantentests erst mit PostgreSQL |
| NFR-SEC-19, -20, -26, -29, -44 | nein | OIDC, MFA, Vier-Augen-Prinzip, Auditexport und Pentest sind ausserhalb von D1 |

## 8. Änderungsvorschläge und Widersprüche

| Nr. | Fundstelle | Befund | Änderungsvorschlag |
|---|---|---|---|
| ÄV-SEC-1 | SEC-056 «Findings über definierter Schwelle»; threat-model.md Abschnitt 11 «Blockade bei kritischen/hohen Befunden» | Schwelle im Katalog offen, im Threat Model gesetzt | SEC-056 auf «kritisch und hoch blockieren» präzisieren (NFR-SEC-37) |
| ÄV-SEC-2 | SEC-080 Erfüllungskriterium «TLS 1.0/1.1 werden am Ingress abgelehnt» | deckt den Provider-Egress nicht ab | Kriterium um Egress mit Zertifikatsprüfung ergänzen (NFR-SEC-22) |
| ÄV-SEC-3 | SEC-041 verlangt Pepper-Rotation «ohne Betriebsunterbruch»; threat-model.md Abschnitt 12: Pepper-Rotation macht alle API-Keys ungültig | Widerspruch, solange keine parallele Pepper-Version existiert (GAP-SEC-07) | SEC-041 für den Pepper auf «mit geplanter Neuausgabe» abschwächen oder `pepper_version` verbindlich machen; offen als OP-SEC-04 |
| ÄV-SEC-4 | QA-019 und §10 «ohne Behebung» | unklar, ob kompensierende Kontrolle oder Abschaltung als Behebung zählt | Abschaltung der betroffenen Funktion zählt als Behebung, Risikoakzeptanz für kritisch und hoch nicht zulässig; Entscheid OP-SEC-01 |

## 9. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| SEC-01 / SECX-15 | Testmarkierung je NFR-SEC-ID und CI-Meldung fehlender Zuordnungen (Regel 2.4) |
| DB-01 | Katalogtest NFR-SEC-03 als Pflicht-Check, auch nach Restore |
| IAM-01 | NFR-SEC-16 bis -21; TLS-Scan NFR-SEC-22 in die Staging-Pipeline |
| OPS-01 | Credential-Inventar mit Altersbericht (NFR-SEC-15), Abschaltübung NFR-SEC-41 |
| QA-01 | Findings-Register mit Schweregrad, Frist und Nachtest (NFR-SEC-42, -43); Beauftragung Pentest und Review (NFR-SEC-44) |

## Offene Punkte

| Nr. | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-SEC-01 | Schweregradskala und Behebungsfristen (5.1); Zählt Abschaltung als Behebung? (ÄV-SEC-4) | (a) Vorschlag 5.1 mit CVSS-Basiswert; (b) eigene qualitative Skala aus threat-model.md (N/M/H × M/H/K); (c) Fristen erst nach Pentest | (a), Skalengrenzen vor Übernahme gegen die CVSS-Spezifikation prüfen |
| OP-SEC-02 | Rotationsintervalle (5.2) | (a) Vorschlag übernehmen; (b) nur Rotation bei Anlass, keine festen Intervalle | (a); Provider-Machbarkeit im Track providers prüfen |
| OP-SEC-03 | Pentest und unabhängiger Security-Review: eine oder zwei Stellen, Umfang, Zeitpunkt (AMB-25) | (a) eine externe Stelle für beides; (b) getrennte Stellen | (a) für den Pilot, Umfang inklusive Local-AI-Pfad und Webchat; Gate bleibt offen bis Bericht und Nachtest vorliegen |
| OP-SEC-04 | Pepper-Rotation ohne Unterbruch (ÄV-SEC-3, GAP-SEC-07) | (a) `pepper_version` mit paralleler Gültigkeit; (b) Rotation nur mit Neuausgabe aller Keys | (a) wie im Datenmodell vorgesehen |
| OP-SEC-05 | MFA-Nachweis für Admins (NFR-SEC-20), abhängig vom IdP (GAP-SEC-10, ADR-002) | (a) IdP-Policy plus Claim-Prüfung im Gateway; (b) nur IdP-Policy | (a), damit der Nachweis im Gateway testbar ist |
| OP-SEC-06 | Abschaltzeit 60 s (NFR-SEC-41) und Parallelität ≥ 50 (NFR-SEC-33) sind Vorschläge ohne Messgrundlage | nach erster Messung bestätigen oder anpassen | Bestätigung durch Owner zusammen mit E-11 |
