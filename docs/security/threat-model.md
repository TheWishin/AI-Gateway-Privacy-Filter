# Threat Model Gateway AI

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Security Engineer · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Geltungsbereich und Methode

Dieses Dokument konkretisiert Master v0.2 §04 (Security Requirements & Threat Model) für den MVP (Text-API und Webchat). Es liefert Schutzgüter, Angreifermodelle, Vertrauensgrenzen, ein Datenflussdiagramm, eine STRIDE-Analyse, die Risikotabelle, ein Leak-Pfad-Inventar für den vorgeschlagenen Stack, LLM-spezifische Bedrohungen, Vorgaben für AuthN/AuthZ, Egress-Kontrolle, CI/CD und Incident Response. Die daraus abgeleiteten, testbaren Regeln stehen im Schwesterdokument [sicherheitsinvarianten.md](sicherheitsinvarianten.md) (INV-01 ff., Merge-Gate).

Abgrenzung: DDL/RLS-Details (Track data), rechtliche Einordnung (Track privacy), Infrastruktur-Härtung im Detail (Track infra). Dieses Dokument nennt dort nur die Sicherheitsanforderung, nicht die Umsetzung.

Methode und Kennzeichnung:

- Jede Aussage verweist auf «Master v0.2 §NN» oder ist als **Annahme** bzw. **Vorschlag** markiert. Stack-Aussagen beruhen auf den Arbeitshypothesen H1 bis H8 der Team Charter (Python/FastAPI/Pydantic v2, SQLAlchemy 2, PostgreSQL mit RLS, httpx, React, Redis-kompatibler Zählerdienst) und sind bis zu den ADRs Annahmen.
- Aussagen über Drittprodukte sind in Abschnitt 15 mit Quelle und Abrufdatum belegt (Kürzel **[Q-nn]**) oder als **UNVERIFIZIERT (Modellwissen)** markiert.
- Risikobewertung qualitativ: Eintritt N/M/H (niedrig/mittel/hoch), Auswirkung M/H/K (mittel/hoch/kritisch), jeweils **brutto**, also ohne Kontrollen. Es handelt sich um eine Experteneinschätzung vor Implementierung, nicht um Messwerte.
- Tests: `T01` bis `T20` stammen aus Master v0.2 §10. Zusätzliche Sicherheitstests heissen `T-SEC-nn` (Abschnitt 13) und sind ein Vorschlag an den Track QA.
- Es wird nicht behauptet, dass dieses Modell vollständig ist. Master v0.2 §04 Grenzen gilt: Das Gateway verhindert keine Datenabflüsse ausserhalb seiner Pfade und keine semantisch unerkannten Geheimnisse; ein unabhängiger Pentest vor dem produktiven Pilot bleibt Pflicht.

## 2. Schutzgüter

Grundlage: Master v0.2 §04 Schutzgüter. Die Unterteilung und die Schutzziele (C Vertraulichkeit, I Integrität, A Verfügbarkeit) sind eine Konkretisierung.

| ID | Schutzgut | Umfang | Primäres Ziel | Bemerkung |
|---|---|---|---|---|
| A-01 | Rohtexte | Prompts inkl. Verlauf, Providerantworten, Treffertexte, Klassifizierer-Resultate (Feld `value`), flüchtige Platzhalter-Zuordnung | C | Lebensdauer nur im RAM eines Requests (§02 Lifecycle 8, §05 Retention) |
| A-02 | Provider-Schlüssel | API-Keys externer Provider, Verweise im Secret Store | C | Missbrauch verursacht Kosten und Datenabfluss unter Kundenidentität |
| A-03 | Gateway-Zugangsdaten | API-Keys der Servicekonten, Pepper/HMAC-Schlüssel, Session-Schlüssel, OIDC-Client-Secret, DB-Credentials | C, I | Die Vertraulichkeit der Keys beruht auf 256 Bit Entropie; der Pepper verhindert vor allem, dass bei DB-Schreibzugriff eigene Digests eingeschleust werden (§04 Auth und Schlüssel, Abschnitt 9.2) |
| A-04 | Policy-Integrität | Policy-Versionen, Aktivierungen, Plattform-Minimum, Klassifizierer-Prompt/Schema, Modell-Digest | I | Manipulation wirkt wie ein stiller Bypass |
| A-05 | Mandantenzuordnung | Identität zu Tenant, Memberships, Scopes, RLS-Kontext | I | §02 Lifecycle 1, §05 Tenant Enforcement |
| A-06 | Auditdaten | request_events, admin_events, Exporte | I, C | Metadaten können personenbezogen sein (§09 Rollen und Datenflüsse) |
| A-07 | Verfügbarkeit und Budget | Gateway, Klassifizierer (GPU/CPU), Provider-Kontingente, Kosten | A | Fail closed macht den Klassifizierer zum Verfügbarkeitsengpass |
| A-08 | Build- und Deploymentschlüssel | CI-Tokens, Signaturschlüssel, Registry-Zugang, IaC-State | I, C | §04 Schutzgüter |
| A-09 | Modellartefakte und Runtime | Gewichte, Runtime-Image, Konfiguration des Inferenzdienstes | I | §03 Detector-Port: Digest pinnen, kein Download zur Laufzeit |

## 3. Angreifermodelle

Master v0.2 §04 nennt kompromittierte Konten, bösartige Mandanten, manipulierte Providerantworten, Insider und Lieferkettenangriffe. TA-01, TA-06 und TA-09 sind Ergänzungen.

| ID | Angreifer | Fähigkeiten | Ziele |
|---|---|---|---|
| TA-01 | Externer, nicht authentifizierter Angreifer | Internetzugang zum Ingress, beliebige HTTP-Requests | Auth umgehen, DoS, Informationsabfluss über Fehler |
| TA-02 | Kompromittiertes Benutzer- oder Servicekonto | Gültige Session oder gültiger API-Key eines Mandanten | Daten anderer Nutzer/Mandanten, Kostenmissbrauch, Detektion ausmessen |
| TA-03 | Bösartiger Mandant | Tenant owner mit allen Mandantenrechten, eigene Policies und Provider-Konfiguration; kontrolliert in der Regel auch den IdP des Mandanten und kann dort weitere Identitäten anlegen | Tenant Escape, SSRF über Konfiguration, Ressourcenmonopolisierung, Umgehung des Vier-Augen-Prinzips |
| TA-04 | Manipulierter oder kompromittierter Provider/Netzpfad | Kontrolliert Antwortinhalt, Status, Header, Timing | Aktiven Inhalt einschleusen, Parser angreifen, Kosten verfälschen |
| TA-05 | Insider (Operator, Support, Entwickler) | Infrastrukturzugang, Logzugriff, Deploy-Rechte je nach Rolle | Rohtexte oder Schlüssel einsehen, Kontrollen abschalten |
| TA-06 | Autor fremder Inhalte (indirekte Injection) | Platziert Text, den ein legitimer Nutzer in den Prompt kopiert | Klassifizierer oder Zielmodell fehlsteuern |
| TA-07 | Lieferkettenangreifer | Manipulierte Abhängigkeit, Action, Basis-Image oder Modelldatei | Codeausführung im Build oder zur Laufzeit, Exfiltration |
| TA-08 | Angreifer im internen Netz | Position neben Detector, DB oder Zählerdienst | Ungeschützte interne Dienste ansprechen, mitlesen |
| TA-09 | Unachtsamer legitimer Nutzer | Kein Vorsatz | Sendet Hochrisikodaten, aktiviert Debug, lockert Policy |

Ausserhalb der Abwehrfähigkeit dieses Modells: vollständig kompromittierter Host (Master v0.2 §02 Trust Boundaries: Software allein garantiert dann keine Vertraulichkeit) und kompromittiertes Endgerät des Nutzers (§07 User Journey 2: Originale können auf dem Endgerät vorhanden sein). Beides wird als Restrisiko RISK-SEC-22 geführt.

## 4. Vertrauensgrenzen und Datenfluss

Master v0.2 §02 Trust Boundaries nennt Client, IdP, Gateway, Detector, DB, Secret Store, Provider und Observability als getrennte Vertrauensbereiche. Ergänzt werden Ingress (TB-03), Build/Lieferkette (TB-10) und der getrennte Export- und Backup-Speicher (TB-11, §04 Audit Tampering), weil dort Rohtext, Code bzw. Auditdaten die Grenze queren.

```mermaid
flowchart LR
  subgraph TB01["TB-01 Client, nicht vertrauenswürdig"]
    BR["Browser: Webchat und Admin-UI"]
    SVC["Interne App mit Servicekonto"]
  end
  subgraph TB02["TB-02 Identity Provider"]
    IDP["OIDC IdP"]
  end
  subgraph TB03["TB-03 Ingress"]
    ING["TLS-Ingress, WAF, Rate-Limit"]
  end
  subgraph TB04["TB-04 Gateway-Prozess, modularer Monolith"]
    AUTH["P1 Auth, Limits, Schema"]
    PE["P2 Privacy Engine: Regeln, Policy, Transformation, Egress-Recheck"]
    RT["P3 Provider Router und Adapter"]
    OF["P4 Output-Filter"]
    CP["P5 Control Plane"]
    AUD["P6 Audit Writer"]
    TEL["P7 Telemetrie-Allowlist"]
  end
  subgraph TB05["TB-05 Detector, internes Netz ohne Egress"]
    CLS["Lokaler Klassifizierer"]
  end
  subgraph TB06["TB-06 Datenhaltung"]
    DB[("PostgreSQL mit RLS")]
    RL[("Zählerdienst")]
  end
  subgraph TB07["TB-07 Secret Store und KMS"]
    SS["Secret Store"]
  end
  subgraph TB08["TB-08 Modellziele"]
    EXT["Externer Provider, freigegeben"]
    LOC["Lokaler Generationsserver"]
  end
  subgraph TB09["TB-09 Observability"]
    OBS["Metriken, Traces, Logs"]
  end
  subgraph TB10["TB-10 Build und Lieferkette"]
    CI["CI/CD, Registry, Modellartefakte"]
  end
  subgraph TB11["TB-11 Getrennter Export- und Backup-Speicher"]
    BAK[("Auditexport und Backups")]
  end

  BR -->|"F01 HTTPS: Rohtext, Session-Cookie"| ING
  SVC -->|"F02 HTTPS: Rohtext, API-Key"| ING
  BR -->|"F03 OIDC Code und PKCE"| IDP
  ING -->|"F04 Rohtext"| AUTH
  AUTH -->|"F05 Token-Tausch, JWKS"| IDP
  AUTH -->|"F06 Zähler, nur IDs"| RL
  AUTH -->|"F07 Identität, Policy-Snapshot"| DB
  AUTH -->|"F08 Rohtext im RAM"| PE
  PE -->|"F09 normalisierter Rohtext"| CLS
  CLS -->|"F10 strukturiertes Resultat"| PE
  PE -->|"F11 Audit-Start"| AUD
  PE -->|"F12 transformierter Text"| RT
  RT -->|"F13 Secret-Abruf"| SS
  RT -->|"F14 transformierter Text, Provider-Key"| EXT
  RT -->|"F15 transformierter Text"| LOC
  EXT -->|"F16 Antwort, untrusted"| OF
  LOC -->|"F17 Antwort, untrusted"| OF
  OF -->|"F18 Audit-Ende"| AUD
  AUD -->|"F19 Metadaten-Allowlist"| DB
  OF -->|"F20 gefilterte Antwort oder Fehlervertrag"| ING
  AUTH -->|"F21 Admin-Aktion"| CP
  CP -->|"F22 Konfiguration, Policies"| DB
  CP -->|"F23 Secret write-only"| SS
  TEL -->|"F24 Metadaten-Allowlist"| OBS
  DB -->|"F25 Backup, Auditexport"| BAK
  CI -->|"F26 signierte Images, Modelle"| AUTH
  OF <-->|"F27 Antworttext zur Prüfung, strukturiertes Resultat"| CLS
  AUTH -->|"F28 Abruf Pepper und Session-Schlüssel"| SS
```

Lesehilfe: F20 wird vom Ingress über die bestehende Verbindung F01/F02 an den Client zurückgegeben. F26 steht stellvertretend für das Deployment aller Laufzeitkomponenten (Gateway, Inferenzdienst, Ingress). F27 ist der zweite Klassifizierer-Aufruf je Request für die Prüfung der Providerantwort (§03 Verarbeitungsstrategie 6). Ein Egress-Proxy (Empfehlung in Abschnitt 10) ist nicht eingezeichnet, weil er noch nicht entschieden ist (E-01).

| Fluss | Daten | Sensitivität | Verbindliche Schutzmassnahme (Spec-Bezug) |
|---|---|---|---|
| F01, F02, F04 | Prompt, Verlauf, Zugangsdaten | Rohtext, Secret | TLS 1.2+, Bodylimit 64 KiB, keine Body-Logs (§02 Lifecycle 1); TLS-Terminierung nur in eigener Kontrolle (GAP-SEC-09, Abschnitt 16) |
| F03, F05 | Authorization Code, ID Token, JWKS | Secret | Code + PKCE, vollständige Token-Validierung (§04 Auth-Angriff) |
| F06 | Zähler | Metadaten | nur serverseitige IDs als Schlüssel, keine Promptdaten (§02 Stack) |
| F07, F19, F22 | Identität, Policies, Audit | Metadaten | RLS, Tenant-Kontext je Transaktion, Audit-Allowlist (§05, §04 Audit und Fehler) |
| F08 bis F10, F27 | Rohtext, Treffer, Providerantwort | Rohtext | nur internes Netz, kein Egress, keine Logs, strikte Resultatvalidierung (§03 Detector-Port); Transport durch Netzwerkisolation und je nach Deployment mTLS geschützt (§04 Auth und Schlüssel); Verwaltungsendpunkte der Runtime für das Gateway nicht erreichbar (RISK-SEC-15) |
| F12, F14, F15 | Transformierter Text | weiterhin potenziell personenbezogen (§02 Trust Boundaries) | neue Allowlist-Payload, fester Endpunkt, Egress nur zu freigegebenem Host/Port (§02 Lifecycle 6) |
| F13, F23, F28 | Provider-Secret, Pepper, Session-Schlüssel | Secret | Secret Store, write-only über API (§06 Control Plane) |
| F16, F17 | Providerantwort | untrusted | vollständig puffern, Schema und Output prüfen, keine rohen Fehler (§02 Lifecycle 7) |
| F20 | Antwort, Fehler | gefiltert | Fehlervertrag ohne Rohpayload, `Cache-Control: no-store` (§06) |
| F24 | Telemetrie | Metadaten | Metadaten-Allowlist, keine Inhalte in Labels (§02 Stack, §08 Beobachtbarkeit) |
| F25 | Auditexport, Backups | Metadaten | verschlüsselt, getrennter kontrollierter Speicher, Integritätscheck (§04 Audit Tampering, §05 Retention) |
| F26 | Code, Images, Modelle | Integrität | signierte Images, gepinnte Digests, kein Download zur Laufzeit (§04 Supply Chain, §03) |

## 5. STRIDE je Element und Fluss

S Spoofing, T Tampering, R Repudiation, I Information Disclosure, D Denial of Service, E Elevation of Privilege. Die Zahl in Klammern verweist auf das Risiko RISK-SEC-nn (Abschnitt 6); «–» bedeutet: für dieses Element kein eigenständiges Szenario identifiziert.

| Element / Fluss | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| Client und F01/F02 | gestohlene Session oder Key (06) | manipulierte Requests, unbekannte Felder, doppelte JSON-Schlüssel (24) | Nutzer bestreitet Anfrage (08) | Browser-Cache, Storage, History (11) | grosse Bodies, viele Requests (09) | Client-Header als Tenant (01) |
| IdP und F03/F05 | gefälschte Tokens, Issuer-Verwechslung (06); Zuordnung über den E-Mail-Claim (26) | Algorithmus-Confusion, JWKS-Austausch (06) | – | Tokens in URL oder Storage (06) | IdP-Ausfall sperrt Login (09) | Claim-Missbrauch für Rollen (06) |
| Ingress F04 | Vortäuschen interner Header wie `X-Forwarded-For` (06) | Request Smuggling zwischen Ingress und App (21) | fehlende Request-ID-Kette (08) | Body in WAF-/Proxy-Logs und Temp-Dateien (11) | Erschöpfung vor Auth (09) | direkter Zugriff auf App unter Umgehung des Ingress (21) |
| P1 Auth, Limits, Schema | Key-Raten, Session-Fixation (06) | Schema-Umgehung, Typverwechslung (24) | – | Eingabe-Echo in Validierungsfehlern (11) | Limits nicht atomar (09, 18) | fehlende Scope-Prüfung auf Route (01, 06) |
| P2 Privacy Engine | – | Offset-Manipulation, Platzhalter-Kollision (13, 19) | Entscheidung nicht reproduzierbar (07) | Treffertexte in Logs, Exceptions (11); Speicherresiduen (22) | ReDoS im Rule Scanner (09) | Modellresultat hebt Regel auf (03); Fehlerpfad lässt ungeprüften Text passieren (12) |
| Klassifizierer F09/F10, F27 | fremder Dienst an interner Adresse (15) | manipuliertes Modell, Modelltausch über die Verwaltungs-API der Runtime, Under-Reporting (13, 15) | – | Prompt-Logs, KV-Cache, Debug-Dumps (11) | GPU-Sättigung, OOM (09) | Runtime-Ausbruch, Egress (15) |
| P3 Router, F14/F15 | DNS-Spoofing, Rebinding (04) | Proxy-Variablen, Redirects (04) | Versand ohne Audit-Start (08) | Passthrough von Feldern oder Headern (02, 04); erlaubter Host mit fremdem Konto, DNS (27) | Provider-Timeouts binden Worker (09) | Tenant-gesteuerter Endpunkt erreicht interne Dienste (04) |
| Provider F16/F17 | gefälschter Endpunkt (04) | manipulierte Antwort, aktive Inhalte (14) | Provider bestreitet Empfang | Provider speichert transformierten Text (02) | 429, Hänger (09) | Tool-Call oder Instruktion in Antwort (03, 14) |
| P4 Output-Filter, F20 | – | Platzhalter-Fälschung (19) | – | neue sensible Daten im Output, Fehlertexte (14, 11); Entscheidung als Orakel (16) | Übergrosse Antwort (09) | Script-Ausführung im Browser (20) |
| P5 Control Plane | Admin-Session-Diebstahl (06) | Policy-Lockerung ohne Freigabe, Lockerung über Routenänderung (07) | Mutationen ohne Audit (08) | Secret-Anzeige, CSV-Export (05, 20) | – | Rollenausweitung, IDOR (01); Verbindungstest oder Dry-run als Bypass (24) |
| PostgreSQL | geteilte DB-Rolle (01) | Audit-Änderung, Migration als App-Rolle (08); Restore reaktiviert widerrufenen Zustand (25) | – | Statement-Logs, Backups (11, 05); Profilbildung aus Metadaten (23) | Pool-Erschöpfung (09) | BYPASSRLS, fehlender Tenant-Kontext (01) |
| Zählerdienst | unauthentifizierter Zugriff im Netz (21) | Zähler zurücksetzen (09) | – | Schlüssel mit Inhalten (11) | Ausfall: fail closed (09) | – |
| Secret Store | gestohlene Workload-Identität (05) | Secret-Austausch (05) | Zugriff ohne Protokoll (17) | Secrets in Env, Image, Log (05) | Ausfall sperrt Provider-Route (09) | zu breite Leserechte (05, 17) |
| P7 und Observability | – | Log-Injection über Feldwerte (08) | – | Rohtext in Spans, Labels, Exceptions (11) | Kardinalitätsexplosion (09) | – |
| CI/CD, Registry, Modelle | gefälschte Maintainer-Identität (10) | manipulierte Abhängigkeit, Action, Modell (10, 15) | unsignierte Artefakte (10) | Secrets in CI-Logs, Fork-PRs (05, 10) | – | Pipeline mit Produktionsrechten (10, 17) |

## 6. Risikotabelle

RISK-SEC-01 bis RISK-SEC-10 decken die zehn Risiken der Tabelle in Master v0.2 §04 ab; RISK-SEC-11 bis RISK-SEC-27 sind Ergänzungen. E/A = Eintritt/Auswirkung brutto. P = präventiv, D = detektiv.

| ID | Bedrohung | Szenario | E/A | Kontrollen | Nachweis/Test | Restrisiko |
|---|---|---|---|---|---|---|
| RISK-SEC-01 | Tenant Escape / IDOR | TA-02/TA-03 ruft Ressourcen-IDs eines fremden Mandanten ab; Hintergrundjob oder Pool-Verbindung trägt falschen Tenant-Kontext | M/K | P: Tenant aus verifizierter Identität, RLS ENABLE+FORCE, zusammengesetzte FKs, Scope-Prüfung je Route, 404 für fremde Ressourcen (§04, §05, §06). D: Alarm auf RLS-Verweigerungen, Audit der Admin-Aktionen | T05, T-SEC-13, T-SEC-14; INV-21 bis INV-24 | Logikfehler in neuen Routen; durch Meta-Tests begrenzt |
| RISK-SEC-02 | PII-Leak an Provider | Nicht erkannte Entität (Name, Freitext über Gesundheit) verlässt das Gateway im transformierten Text | H/K | P: Regeln + lokaler Klassifizierer, zweite Egress-Prüfung, Low-Risk-Scope, `unknown_content`-Sperre (§03). D: Leak-Rate im Benchmark, Canary-Tests | T01, T02, T08, T20, T-SEC-20; INV-01, INV-03 bis INV-06 | **Bleibt wesentlich**: keine vollständige Erkennung möglich (§03, §10 Erkennungsbenchmark); nur Low-Risk-Workflows im Pilot |
| RISK-SEC-03 | Prompt Injection / Excessive Agency | Eingebetteter Text verlangt Freigabe, Tool-Nutzung oder Policy-Änderung | H/H | P: LLM entscheidet weder Policy noch Rechte, keine Tools, kein URL-Abruf, Output untrusted (§04, §03 Output). D: Injection-Signale als Heuristik | T13, T17, T-SEC-20; INV-03, INV-10, INV-11, INV-25 | Fehlsteuerung des Zielmodells bleibt möglich; Wirkung auf Text begrenzt |
| RISK-SEC-04 | SSRF / Exfiltration über Egress | Client- oder Tenant-gesteuerte URL, Redirect, DNS-Rebinding oder Proxy-Variable lenkt den Router auf interne oder fremde Ziele | M/K | P: feste Endpunkte, keine Client-URLs, keine Redirects, `trust_env=False`, IP-Bereichsprüfung, Netzwerk-Policy als zweite Schicht (§02 Lifecycle 6, §04). D: Alarm bei unerwartetem Egress (§08) | T07, T15, T-SEC-06, T-SEC-07; INV-06, INV-07, INV-11 | Fehlkonfiguration der Netzwerk-Policy; Egress-Trennung im Monolithen ungeklärt (GAP-SEC-01); ein freigegebener Host schützt nicht vor einem fremden Konto beim selben Provider (RISK-SEC-27) |
| RISK-SEC-05 | Secret Exposure | Provider-Key in Env, Image-Layer, Log, CI-Ausgabe oder API-Antwort | M/K | P: Secret Store, kurzlebige Credentials, Rotation, write-only API, kein Passthrough (§04). D: Secret Scan, Nutzungsalarme beim Provider | T12, T-SEC-05, T-SEC-17; INV-28, INV-29 | Key im Prozess-RAM zur Laufzeit; kompromittierter Host |
| RISK-SEC-06 | Auth-Angriff | Token-Fälschung, Session-Diebstahl, CSRF, Key-Leak, fehlendes MFA | M/K | P: OIDC-Validierung, PKCE, MFA für Admins, sichere Cookies, CSRF-Schutz, API-Key-Design (§04). D: Fehlversuchszähler, Anomalie-Alarm | T06, T-SEC-15, T-SEC-16; INV-26, INV-27 | MFA-Durchsetzung hängt vom IdP ab (GAP-SEC-10) |
| RISK-SEC-07 | Policy Tampering | Lockerung ohne zweite Freigabe, Änderung einer aktiven Version, Unterschreiten des Plattform-Minimums; Lockerung über Modellroute oder Provider-Konfiguration statt über die Policy; Aktivierung eines fremden Entwurfs; Wiederverwendung einer Freigabe für einen anderen Scope | M/K | P: immutable Versionen, Vier-Augen-Prinzip mit formaler Lockerungsdefinition (Abschnitt 9.5), Bindung der Freigabe an Digest, Scope und Vergleichsbasis, Clamp auf Plattform-Minimum (§03 Policy-Format). D: Admin-Audit, Benachrichtigung bei Aktivierung und bei Vergabe der Freigeber-Rolle | T09, T-SEC-03, T-SEC-18; INV-30 bis INV-32 | Kollusion zweier Berechtigter; eine Person mit zwei Identitäten (Abschnitt 9.5); Ein-Personen-Mandanten (E-04) |
| RISK-SEC-08 | Audit Tampering | Löschen oder Ändern von Ereignissen; Versand ohne Start-Ereignis | N/H | P: append-only Schreibrolle, Start-Ereignis vor Egress, Export in getrennten Speicher (§04, §05). D: Integritätscheck, Protokollierung des Audit-Zugriffs | T14, T-SEC-19; INV-33 bis INV-35 | DB-Superuser kann manipulieren; Export begrenzt das Zeitfenster |
| RISK-SEC-09 | DoS / Kosten | Maximalgrosse Requests sättigen den Klassifizierer; Budget wird parallel überzogen; ReDoS | H/H | P: Grössen-, Token-, Zeit- und Concurrency-Limits vor teurer Arbeit, tenantbezogene Quoten, bounded queue, Circuit Breaker (§04, §08); Bodylimit zusätzlich in der Anwendung, Gesamtfrist je Provider-Call (LT-06, LT-09). D: Kosten- und Timeout-Alarme | T11, T-SEC-22; INV-36 | Fail closed bedeutet Verfügbarkeitsverlust bei Detector-Ausfall (gewollt) |
| RISK-SEC-10 | Supply Chain | Kompromittierte Abhängigkeit, GitHub Action, Basis-Image oder Build-Pipeline | M/K | P: gepinnte Abhängigkeiten mit Hashes, signierte Images, Provenance, SBOM, SCA, Lizenzreview (§04, §08 CI/CD). D: CI-Reports, Signaturprüfung beim Deploy | T-SEC-23; INV-38, INV-39 | Zero-Day in gepinnter Version; Frontend-Abhängigkeiten laufen im Browser im selben Kontext wie der Rohtext |
| RISK-SEC-11 | Rohtext-Leak über Nebenkanäle | Rohtext gelangt in Logs, Traces, Fehlerantworten, Statement-Logs, Caches oder Browser-Speicher (Abschnitt 7) | H/K | P: Logging/Tracing nur über typisierte Allowlist, eigener Fehlerhandler, `no-store`, keine Storage-APIs (§02, §04 Audit und Fehler, §07). D: Canary-Suite in CI und Staging | T08, T19, T-SEC-08 bis T-SEC-11; INV-13 bis INV-17, INV-19 | Neue Bibliotheksversion ändert Logverhalten; durch Canary-Regression begrenzt |
| RISK-SEC-12 | Fail-open durch Fehlerbehandlung | Verschluckte Exception, Timeout-Default, Feature-Flag oder «temporärer» Fallback lässt ungeprüften Text passieren | M/K | P: einziger Orchestrator mit Default BLOCK, typgebundene Freigabe (`ApprovedEgressPayload`), keine Fail-open-Option (§03 Fail closed, §08). D: Zähler «Egress ohne Freigabe» muss strukturell null sein | T03, T10, T16, T-SEC-01, T-SEC-02; INV-01, INV-02, INV-08 | Fehler im Orchestrator selbst; Review-Pflicht |
| RISK-SEC-13 | Gezielte Detektionsumgehung | Obfuskation (Base64, Homoglyphen, Zero-Width), über Nachrichten verteilte Entitäten, Injection gegen den Klassifizierer | H/H | P: Normalisierungsansicht mit Offset-Mapping, begrenzte Dekodierung, Sperre bei nicht analysierbarem Inhalt, Regeln unabhängig vom Modell (§03 Detektion). D: Robustheitsmessung im Benchmark | T02, T17, T18, T-SEC-20; INV-03 bis INV-05 | **Bleibt wesentlich**: semantische Umschreibung ist nicht erkennbar |
| RISK-SEC-14 | Manipulierte Providerantwort / aktiver Output | Antwort enthält HTML, Markdown-Bild mit Exfiltrations-URL, Tool-Call, fremde Platzhalter, Übergrösse | M/H | P: Schema- und Grössenprüfung, Output-Filter, Escaping, keine externen Bilder, CSP (§03 Output, §07). D: Block-Zähler Output | T04, T13, T-SEC-11, T-SEC-21; INV-10, INV-18 | API-Kunden rendern Antwort selbst unsicher |
| RISK-SEC-15 | Kompromittierter Inferenzdienst / Modellartefakt | Manipulierte Gewichte unterdrücken Treffer; Runtime lädt nach oder sendet Daten aus; Cloud-Funktion der Runtime aktiv; Modelltausch zur Laufzeit über die Verwaltungsendpunkte der Runtime (bei Ollama Teil derselben API wie die Inferenz [Q-30]); ein im Modellartefakt eingebettetes Chat-Template wird ausgeführt [Q-29] | N/K | P: Digest-Pinning, geprüfte Quelle, kein Egress, kein Download zur Laufzeit, Runtime-Konfiguration als Allowlist, Modellverzeichnis read-only, für das Gateway ist nur der Inferenzpfad erreichbar (Pfad-Allowlist vor der Runtime), Digest-Prüfung beim Start und wiederkehrend im Betrieb (§03 Detector-Port, §08 Local AI). D: Netzwerk-Canaries, Alarm bei Digest-Abweichung | T15, T19, T-SEC-24; INV-09, INV-39 | Regel-Scanner bleibt wirksam; LLM-Anteil der Erkennung fällt aus |
| RISK-SEC-16 | Detektions-Orakel | Angreifer misst über Preview, `X-Privacy-Decision`, Kategorienzählung und Fehlerdifferenzen, welche Schreibweise unerkannt bleibt | M/M | P: Preview mit eigenem Scope und Rate-Limit (§06), keine Treffer-Rohwerte, einheitliche Fehlerantworten. D: Musteralarm auf Preview-Nutzung | T-SEC-09, T-SEC-13; INV-15 | Legitime Nutzer benötigen Rückmeldung; Orakel nur verlangsamt |
| RISK-SEC-17 | Missbrauch privilegierter Zugänge | Operator aktiviert Debug-Logging, liest RAM, nutzt Supportzugang ohne Genehmigung | N/K | P: kein Standardzugriff auf Kundendaten, zeitlich begrenzter Support mit Kundengenehmigung, keine Wildcard-Rolle (§04 Rollen). D: Audit des Supportzugriffs, Konfigurations-Selbsttest | T-SEC-10, T-SEC-13; INV-16, INV-23 | Root auf dem Host ist technisch nicht verhinderbar (§02) |
| RISK-SEC-18 | Nebenläufigkeit / TOCTOU | Request nutzt halb aktivierte Policy; widerrufener Key gilt aus Cache weiter; parallele Requests überziehen Budget | M/H | P: konsistente versionierte Momentaufnahme je Request (§02 Lifecycle 3), Widerruf ohne positiven Cache, atomare Zähler (§10 T11). D: Abgleich Usage gegen Limits | T09, T11, T-SEC-16; INV-27, INV-30, INV-36 | Kurzes Fenster bei verteilten Zählern |
| RISK-SEC-19 | Platzhalter-Kollision und -Fälschung | Nutzertext enthält `[PERSON_1]`; Antwort enthält nicht vergebene Platzhalter oder fordert deren Auflösung | M/M | P: Kollisionen erkennen und neutralisieren, kein persistentes Mapping, keine Reidentifikation (§03 Transformation); nur im Request vergebene Platzhalter gelten als bekannt. D: Zähler Kollisionen | T04, T-SEC-21; INV-42 | Verwirrung beim Nutzer; kein Vertraulichkeitsverlust |
| RISK-SEC-20 | Browser-seitige Angriffe | XSS über Antworttext oder Admin-Felder, CSRF auf Policy-Aktivierung, Clickjacking, CSV-Formel-Injection | M/H | P: Escaping, kein HTML-Rendering, CSP, SameSite-Cookie + CSRF-Token, `frame-ancestors 'none'`, CSV-Neutralisierung (§07). D: DAST | T13, T-SEC-11, T-SEC-15; INV-18, INV-26 | Browser-Erweiterungen des Nutzers |
| RISK-SEC-21 | Konfigurationsdrift / unsichere Betriebsmodi | Debug-Modus in Produktion, öffentlich erreichbarer Detector oder DB, Ingress-Bypass, Zählerdienst ohne Auth; abweichende HTTP-Auswertung zwischen Ingress und Anwendung (Request Smuggling); ungeprüft übernommene Weiterleitungs-Header | M/K | P: Start-Selbsttest bricht bei unsicherer Konfiguration ab, IaC-Review, keine öffentlich erreichbare DB/Analyzer (§08 Baseline); Anwendung nur vom Ingress erreichbar; Weiterleitungs-Header nur von der Adresse des Ingress akzeptiert (Uvicorn `--forwarded-allow-ips` [Q-26]); Requests mit mehrdeutiger Längenangabe abgelehnt. D: Konformitätstests, externe Port-Prüfung | T-SEC-10, T-SEC-24; INV-16, INV-40 | Manuelle Notfalländerungen ausserhalb IaC |
| RISK-SEC-22 | Speicherresiduen / kompromittierter Host | Rohtext in RAM, Swap, Core Dump, VM-Snapshot; Angreifer mit Host-Root | N/K | P: Swap und Core Dumps deaktiviert (einschliesslich Host-Einstellung, LP-09), kein RAM-Snapshot, minimale Verweildauer (§02 Lifecycle 8, §08 Local AI). D: Start-Selbsttest | T-SEC-10, T-SEC-24; INV-20 | **Akzeptiert**: kein RAM-Zeroing in Python (§02); Host-Kompromittierung nicht abwehrbar |
| RISK-SEC-23 | Rückschluss aus Metadaten | Audit und Nutzung erlauben Profilbildung einzelner Personen oder verraten seltene Kategorien | M/M | P: pseudonymer actor_id, Allowlist, nur aggregierte Dashboards, Audit-Zugriff protokolliert (§04, §07 Admin Screens). D: Auswertung der Audit-Lesezugriffe | T-SEC-19; INV-34 | Kleine Mandanten: Pseudonym leicht zuordenbar (Track privacy) |
| RISK-SEC-24 | Umgehungspfade der Pipeline | Dry-run, Verbindungstest, Admin-Funktion oder neuer Endpunkt sendet Text am Privacy-Pfad vorbei; ein nicht registriertes Textfeld oder eine Parser-Differenz (unbekanntes Feld, doppelter JSON-Schlüssel) trägt Text an der Prüfung vorbei | M/K | P: genau eine Egress-Funktion, Verbindungstest mit festem synthetischem Text über dieselbe Pipeline, Preview ohne Provideraufruf, kein generischer Proxy-Endpunkt, striktes Schema mit Feldabdeckungstest (§02 Lifecycle 2, §03 Policy-Format, §06). D: Architekturtest | T-SEC-02, T-SEC-04, T-SEC-05, T-SEC-09; INV-01, INV-05, INV-12, INV-37 | Künftige Features (Dateien, Tools) brauchen eigenes Threat Model (§11) |
| RISK-SEC-25 | Restore reaktiviert überholten Sicherheitszustand | Nach der Wiederherstellung aus einem Backup gelten widerrufene API-Keys, entfernte Mitgliedschaften, deaktivierte Routen oder eine frühere, lockerere Policy-Aktivierung wieder; §05 verlangt die erneute Anwendung nur für Löschaufträge | N/K | P: Restore-Runbook mit Abgleich aller Widerrufe, Sperren und Aktivierungen seit dem Backup-Zeitpunkt aus dem getrennten Auditexport; Egress bleibt bis zum Abgleich gesperrt; Rotation von Provider-Keys und Sessions nach dem Restore (§05 Retention, §08 Runbooks). D: Vergleich des Sicherheitszustands vor und nach dem Restore | T12, T-SEC-26 | Ereignisse zwischen letztem Auditexport und Ausfall fehlen (RPO, §08) |
| RISK-SEC-26 | Fehlerhafte Identitätsbindung bei Ein- und Austritt | Einladung wird über den E-Mail-Claim statt über (`iss`, `sub`) gebunden, sodass eine fremde Identität mit gleicher E-Mail-Angabe die Mitgliedschaft erhält; im IdP deaktivierte Person arbeitet mit laufender Session weiter; API-Keys bleiben nach dem Austritt der Person nutzbar, die sie kennt | M/K | P: Einladung als einmaliges, kurzlebiges Token, das in einer authentifizierten Session eingelöst wird; E-Mail-Claim nie als Schlüssel; begrenzte Session-Laufzeit und sofortiges Beenden aller Sessions einer Identität; Key-Rotation als Teil des Austritts (Abschnitt 9.1, §01 P01 und P02, §07 User Journey 1). D: Audit von Einladung, Einlösung und Rollenvergabe | T06, T-SEC-27; INV-21, INV-26 | Ohne Abmelde-Signal des IdP bleibt ein Fenster bis zum Session-Ablauf (GAP-SEC-17) |
| RISK-SEC-27 | Exfiltration über erlaubte Kanäle | Code im Gateway- oder Inferenz-Container (TA-07) sendet Rohtext über DNS-Anfragen, an ein fremdes Konto beim freigegebenen Provider-Host oder über den internen Telemetrie-Pfad | N/K | P: Workloads mit Rohtext ohne rekursive externe Namensauflösung; exakte, kontospezifische Hostnamen statt Wildcards, wo der Provider sie anbietet; Telemetrie-Allowlist am Entstehungsort (Abschnitt 10, LP-06). D: DNS-Canary, Volumen- und Zielalarme am Egress | T19, T-SEC-07, T-SEC-08; INV-07, INV-09, INV-14, INV-19 | Ein freigegebener Provider-Host unterscheidet nicht zwischen eigenem und fremdem Konto; nur über Lieferkettenkontrollen begrenzbar |

## 7. Leak-Pfad-Inventar für den Stack

Jede Zeile nennt eine Stelle, an der Rohtext (A-01) oder ein Secret ungewollt persistiert oder ausgegeben werden kann, die Gegenmassnahme und einen automatisierbaren Test. Canary = eindeutige synthetische Zeichenkette (z. B. `CANARY-SYNTH-0001`), die durch Erfolgs- und Fehlerpfade geschickt und danach in allen Senken gesucht wird (Master v0.2 §10 T08, T19).

| ID | Stelle | Mechanismus | Gegenmassnahme | Automatischer Test |
|---|---|---|---|---|
| LP-01 | FastAPI-Validierungsfehler | Der Standard-Handler gibt `exc.errors()` als `detail` zurück; Pydantic-Fehler enthalten den Eingabewert. Bei ungültigem JSON trägt die Exception den Body (`body=e.doc`) [Q-03, Q-04] | Eigener Handler für `RequestValidationError`, der nur den Fehlervertrag (§06) liefert; Status 400 statt 422; kein Zugriff auf `exc.body` oder `exc.errors()` in Ausgabe oder Log | T-SEC-09: ungültige Bodies mit Canary, Antwort und Logs frei von Canary |
| LP-02 | Pydantic `ValidationError` (str/repr) | Textdarstellung zeigt Eingabewert und Typ, sofern `hide_input_in_errors` nicht gesetzt ist (Default False) [Q-03] | Gemeinsame Basisklasse mit `hide_input_in_errors=True`, `extra="forbid"`, strict; Fehlerauswertung nur mit `errors(include_input=False)` | Meta-Test über alle Modellklassen; Canary in `str(exc)` |
| LP-03 | Exception-Meldungen und Tracebacks | `str(exc)` enthält oft Werte (z. B. `JSONDecodeError`, eigene f-String-Meldungen); Starlette liefert im Debug-Modus Traceback-Seiten mit lokalen Variablen (`capture_locals=True`) [Q-05] | Globaler Handler loggt nur Exception-Klasse, Codeposition und request_id; Domänen-Exceptions mit statischen Meldungen und Enum-Codes; `debug=False` per Start-Selbsttest erzwungen; Lint-Regel gegen Payload-Variablen in `raise`/Log-Aufrufen | T-SEC-01 mit Canary je Stufe; T-SEC-10 |
| LP-04 | Uvicorn Access-Log | Loggt Pfad inklusive Query-String [Q-06] | `--no-access-log`; eigenes Zugriffsprotokoll mit Routen-Template, Status, Latenz, request_id; Query-Parameter auf Data-Plane-Routen ablehnen; nie Tokens in URLs | T-SEC-08: Request mit Canary im Query, Log-Scan |
| LP-05 | Debug-Logs von Bibliotheken | Debug-Level von HTTP-Client, ASGI-Server oder asyncio kann Header oder Argumente ausgeben. **UNVERIFIZIERT (Modellwissen)** im Detail | Root-Logger WARNING, eigene Logger INFO, Drittlogger nie unter WARNING; Log-Level und `PYTHONASYNCIODEBUG` im Start-Selbsttest geprüft; einziger Log-Kanal ist ein typisierter Event-Logger | T-SEC-08 (Scan nach Canary und nach Authorization-Wert), T-SEC-10 |
| LP-06 | OpenTelemetry Auto-Instrumentation | ASGI-Spans enthalten URL und Query-String (redigiert werden nur Werte einer festen Liste von Parameternamen); Header-Capture per Env-Variable aktivierbar; SDK-`record_exception` schreibt `str(exception)` und Stacktrace als Span-Event; SQLAlchemy-Instrumentation setzt Statement-Attribute [Q-07, Q-08, Q-09] | Nur manuelle Spans; `SpanProcessor`/Exporter-Wrapper verwirft alle Attribute ausserhalb der Allowlist und reduziert Exception-Events auf den Typ; keine Header-Capture-Variablen; Export nur an internen Collector; keine Propagation von `traceparent`/`baggage` zum Provider; eingehender Trace-Kontext von Clients wird verworfen, jede Anfrage beginnt eine neue Trace (§08 Beobachtbarkeit, LP-23) | T-SEC-08 mit In-Memory-Exporter; T-SEC-05 prüft Header am Fake Provider |
| LP-07 | DB-Statement-Logs | SQLAlchemy zeigt Parameter in INFO-Logs und in `StatementError`, sofern `hide_parameters` nicht gesetzt ist; PostgreSQL loggt Bind-Parameter je nach `log_parameter_max_length` (Default -1 = vollständig), sobald Statement-Logging aktiv ist, und schreibt den Text fehlgeschlagener Statements ins Log (`log_min_error_statement`, Default `ERROR`) [Q-10, Q-11] | `echo=False`, `hide_parameters=True`; PostgreSQL: `log_parameter_max_length=0`, `log_parameter_max_length_on_error=0`, `log_statement` höchstens `ddl`; ausschliesslich parametrisierte Statements, damit Statement-Texte keine Werte enthalten; keine Freitextspalten für Request-Daten (§05) | T-SEC-08: DB-Dump und PG-Log nach Canary durchsuchen; Konfigurationstest |
| LP-08 | Zähler-Keys | Schlüssel aus Client-Zeichenketten (Modellname, Key, E-Mail) persistieren Inhalte im Zählerdienst | Schlüssel nur aus serverseitigen IDs (Tenant-UUID, Key-ID, Route-ID) und Zeitfenster; Werte nur Ganzzahlen (§02 Stack: keine Promptdaten) | T-SEC-08: vollständiger Key-/Value-Scan gegen Muster-Allowlist und Canary |
| LP-09 | Crash Dumps und Swap | Core Dump oder Swap enthält Heap mit Prompts. `RLIMIT_CORE` allein genügt nicht: Leitet der Host Core Dumps über `core_pattern` an ein Programm (Crash-Collector), wird das Limit nicht angewendet [Q-21] | `RLIMIT_CORE=0` **und** `prctl(PR_SET_DUMPABLE, 0)` im Gateway-Prozess [Q-22]; Host-`core_pattern` ohne Collector (für fremde Binaries wie die Inferenz-Runtime die einzige wirksame Stelle; Umsetzung Track infra); kein Swap für Gateway- und Inferenz-Container (§02 Lifecycle 8) | T-SEC-10 (Selbsttest RLIMIT und Dumpable-Attribut), T-SEC-24 (nach provoziertem Absturz weder Core-File noch Collector-Eintrag, Swap aus). Stand D1 (16.12.2026): Gateway setzt beides beim Start und startet sonst nicht (macOS nur `RLIMIT_CORE`, Windows nur Warnung); `compose.yaml` setzt für `gateway` und `ollama` `ulimits core: 0` und `memswap_limit` gleich `mem_limit`; Host-Einstellungen offen (Track infra) |
| LP-10 | Reverse Proxy / WAF | Body-Logging oder Audit-Log der WAF; Beispiel nginx: schreibt Request-Bodies grösser als `client_body_buffer_size` (Default 8k/16k) in eine temporäre Datei [Q-12] und lagert gepufferte Antworten, die nicht in die Puffer passen, ebenfalls in temporäre Dateien aus (`proxy_max_temp_file_size`, Default 1024m) [Q-23]; Zugriffslog mit Query-String und Referer; TLS-terminierender Drittanbieter sieht Rohtext | Body-Puffer mindestens so gross wie das Bodylimit (64 KiB), Antwortpufferung ohne temporäre Dateien (`proxy_max_temp_file_size 0`), weder Body noch Query-String noch Referer in Log-Formaten, WAF ohne Body-Audit-Log; Ingress in eigener Kontrolle oder Dienst in Subprozessor-Liste | T-SEC-24: Canary-Request, danach Scan von Proxy-Logs und Temp-Verzeichnissen; Konfigurations-Lint |
| LP-11 | Browser | HTTP-Cache, bfcache, History/URL, localStorage/sessionStorage/IndexedDB, Service Worker, Autofill, Konsole; cloudgestützte Rechtschreib- und Übersetzungsfunktionen des Browsers, die Feldinhalte und Seitentext (etwa den Verlauf mit dem Originaltext) an den Browserhersteller senden können [Q-24]; ebenso Schreibhilfen und KI-Assistenten von Browser oder Betriebssystem, die Feldinhalte oder den Seiteninhalt lesen | `Cache-Control: no-store`, Verlauf nur im RAM, keine Storage-APIs, kein Service Worker, kein Rohtext in URLs, `autocomplete="off"`, `spellcheck="false"` und `translate="no"` am Ein- und Ausgabebereich, ESLint-Verbote (§06, §07). D1: `<html translate="no">` und `<meta name="google" content="notranslate">` sperren die Seitenübersetzung für die ganze Konsole; Eingabefeld, Verlauf, Vorschau, Feld und Liste der eigenen Begriffe sowie der einmal angezeigte API-Schlüssel tragen zusätzlich selbst `translate="no"` und die Klasse `notranslate`; Eingabe- und Begriffsfeld ohne Rechtschreibprüfung, Autokorrektur, Schreibvorschläge des Browsers (`writingsuggestions="false"`), Autofill und `name` (UX-112, F-37). Grenze: `translate="no"` und `writingsuggestions="false"` sind Hinweise an den Browser; Erweiterungen und Schreibassistenten, die der Nutzer selbst aufruft, können sie übergehen, und KI-Assistenten, die den Seiteninhalt lesen (etwa in einer Seitenleiste des Browsers), hält kein Attribut auf (RISK-UX-01) | T-SEC-11: Playwright liest nach Canary-Chat alle Storage-Arten, Cache und Navigationseinträge; D1: Vitest prüft die Attribute in `index.html`, an Eingabe, Verlauf, Vorschau, Begriffen und Schlüsselanzeige; der Browsertest prüft, dass der Verlauf mit dem Originaltext nicht übersetzbar ist |
| LP-12 | Fehlerreporting / APM | SDKs erfassen lokale Variablen, Request-Bodies, Breadcrumbs und senden an Dritte | Im MVP keine solchen SDKs in Backend und Frontend (§07 UX Acceptance, Leitplanken: keine Telemetrie); Abhängigkeits-Denylist in CI; CSP `connect-src 'self'` | T-SEC-12 |
| LP-13 | Inferenzserver | Ollama: `OLLAMA_DEBUG_LOG_REQUESTS` schreibt Request-Bodies in ein Temp-Verzeichnis; für das MLX-Backend existiert ein Konversations-Cache auf Platte (Ablauf-Default 24h, Grössen-Default 10 % der Platte, 0 deaktiviert); Cloud-Funktionen (Remote-Inferenz, Websuche) sind nur abgeschaltet, wenn `OLLAMA_NO_CLOUD` oder das Feld `disable_ollama_cloud` in der Server-Konfigurationsdatei gesetzt ist [Q-13]. Verhalten anderer Runtimes (llama.cpp, vLLM): **UNVERIFIZIERT (Modellwissen)**, im Local-AI-Spike prüfen | Env-Allowlist für den Inferenz-Container, Debug-Variablen verboten, Cloud-Funktionen aus, Root-FS read-only, Modellverzeichnis read-only, kein Egress (§08 Local AI Deployment) | T19, T-SEC-24: Env-Prüfung, FS-Diff und Log-Scan nach Canary-Lauf |
| LP-14 | Metrik-Labels | Labels mit Client-Werten (Modellstring, Pfad mit IDs, Fehlermeldung) | Label-Werte nur aus Enums; Routen-Template statt Pfad; unbekannt wird `other`; keine Namen (§08 Beobachtbarkeit) | T-SEC-08: `/metrics` nach Fuzz-Lauf gegen Werte-Allowlist und Kardinalitätsgrenze |
| LP-15 | Audit- und Admin-Events | Freie Felder (`safe_metadata`, `category_counts`) nehmen Text auf | Geschlossene, typisierte Event-Klassen (Enum, Ganzzahl, UUID, Zeit); kein generisches Dict (§04 Audit und Fehler) | T-SEC-19 (Feld-Allowlist), T-SEC-08 |
| LP-16 | Provider-Fehlertexte | Provider wiederholt Teile des Prompts in Fehlermeldungen | Abbildung auf feste Codes (§06 Fehlervertrag); Fehler-Body weder loggen noch weiterreichen | T10, T-SEC-21 (Fake Provider mit Canary im Fehlertext) |
| LP-17 | HTTP-Client-Umgebung | httpx liest standardmässig Proxy- und Zertifikatsvariablen (`trust_env=True`); Python aktiviert TLS-Key-Logging, wenn `SSLKEYLOGFILE` gesetzt ist; `trust_env=False` ändert daran nichts, weil httpx den TLS-Kontext über `ssl.create_default_context()` erzeugt [Q-01, Q-02, Q-14] | Client nur über Factory mit `trust_env=False`, festem CA-Bundle, `follow_redirects=False`; Start-Selbsttest bricht bei gesetzten Variablen ab. Umgesetzt: Der Provider-Transport leert `keylog_filename` im TLS-Kontext (`gw_inference/transport.py`, Test `tests/unit/inference/test_transport_tls.py`); der Start-Selbsttest fehlt noch (ÄV-NM-04) | T-SEC-06, T-SEC-10 |
| LP-18 | Temporäre Dateien | Multipart-Parser von Starlette lagert Uploads in `SpooledTemporaryFile` aus [Q-15] | Nur `application/json` akzeptieren; Formular- und Multipart-Parsing nie aufrufen; Root-FS read-only | T-SEC-09 (falscher Content-Type wird abgelehnt), T-SEC-24 |
| LP-19 | Queues und Hintergrundjobs | Auslagerung der Prüfung in einen Broker würde Rohtext persistieren | Pipeline läuft im Request-Prozess; `packages/privacy` ohne Netz-, DB- und Logging-Importe (Charter H3) | T-SEC-02 |
| LP-20 | In-Prozess-Caches | Memoisierung auf Textargumenten, Resultat-Cache des Klassifizierers | Keine Caches mit Text als Schlüssel oder Wert; keine Wiederverwendung zwischen Requests (§10 T18) | T18; Ruff-Regel TID251 gegen `functools.lru_cache` und `functools.cache` in `packages/privacy/src` und `packages/inference/src`, dazu `tests/architecture/test_core_purity.py` (PR #50) |
| LP-21 | Felder an den Provider | `user`-Parameter, Client-IP, weitergereichte Header, Trace-Kontext | Payload und Header ausschliesslich aus Allowlist neu aufgebaut (§02 Lifecycle 6) | T-SEC-05 |
| LP-22 | Entwicklungs- und CI-Artefakte | Testausgaben, Snapshots, CI-Logs, KI-Coding-Tools | Nur synthetische Daten (§10 Testdaten, §12 Arbeitsweise 4); Fixture-Linter; keine Produktionskopien (§08) | T-SEC-23 |
| LP-23 | Client-gesteuerte Kennungen und frei wählbare Bezeichnungen | Werte wie `X-Request-Id`, `traceparent`/`baggage`, `User-Agent` oder frei vergebene Namen (Servicekonto, Key-Bezeichnung, Team) können Personendaten tragen und gelangen als vermeintliche Metadaten in Logs, Spans, Audit und Exporte | request_id ausschliesslich serverseitig erzeugt (§06); Client-Kennungen werden weder übernommen noch protokolliert; frei wählbare Bezeichnungen gelten als Mandantendaten: nicht in Logs, Spans oder Metrik-Labels, im Audit nur die Ressourcen-ID | T-SEC-08: Canary in Kopfzeilen und Ressourcennamen, Scan aller Senken |

## 8. LLM-spezifische Bedrohungen

### 8.1 Bedrohungen und Kontrollen

| ID | Bedrohung | Wirkung | Kontrollen | Grenze / Restrisiko |
|---|---|---|---|---|
| LT-01 | Prompt Injection gegen den Klassifizierer (Under-Reporting) | Text weist das lokale Modell an, keine Entitäten zu melden | Originaltext als untrusted data, striktes Ausgabeschema, keine freie Antwort (§03); Regeltreffer unabhängig und nicht aufhebbar; `status` ungleich `complete` sperrt; `unknown_content` nur für freigegebene Low-Risk-Fälle. **Vorschlag**: Kontroll-Entität (bekannte synthetische Entität wird dem Klassifizierer-Input beigefügt; fehlt sie im Resultat, gilt die Klassifizierung als unvollständig) als Heuristik, per ADR | Ein leeres, syntaktisch korrektes Resultat beweist keine Anonymität (§03). Robustheit wird gemessen, nicht garantiert (§03 Modellvergleich) |
| LT-02 | Erfundene, verschobene oder überlappende Spans | Falsche Transformation, Offset-Fehler | Slice-Vergleich `text[start:end] == value`, Wertebereiche, deterministische Überlappungsauflösung, sonst Sperre (§03) | keine über die Sperre hinaus |
| LT-03 | Injection gegen das Zielmodell: Exfiltration über die Antwort | Antwort enthält Link oder Bild mit Daten in der URL | Keine Tools, kein URL-Abruf, Antwort als escapeter Text, keine externen Bilder, kein Link-Prefetch (§03 Output, §07) | API-Kunden müssen die Antwort selbst als untrusted behandeln (in API-Doku festhalten) |
| LT-04 | Aufforderung, Platzhalter aufzulösen | Zielmodell soll `[PERSON_1]` durch den echten Namen ersetzen | Das Gateway besitzt kein persistentes Mapping und führt keine Reidentifikation durch (§03 Transformation); das Zielmodell kennt das Original nicht; geratene Namen sind neue sensible Daten und laufen durch den Output-Filter | Halluzinierte, plausibel wirkende Personendaten im Output sind möglich |
| LT-05 | Indirekte Injection (TA-06) | Eingefügter Fremdtext steuert das Zielmodell | Kein Client-seitiger system/developer-Role (§06); Systemvorlage serverseitig und ohne Geheimnisse; keine Tools | Inhaltliche Fehlsteuerung der Antwort liegt ausserhalb der Kontrolle des Gateways |
| LT-06 | Manipulierte Providerantwort | Tool-Call, mehrere Choices, Content als Liste mit Bild-URL, Übergrösse, Kompressionsbombe, Steuerzeichen, falsche `usage`-Werte | Antwort vollständig puffern, striktes Schema, nur `choices[0]` mit Text, Grössenlimit, Gesamtfrist je Aufruf (die Timeouts von httpx gelten je Operation, nicht für die Gesamtdauer [Q-25]; D1 begrenzt deshalb im Transport jede Netzoperation, also Verbindungsaufbau, TLS-Handshake, Schreiben (als Ganzes, auch über unverschlüsseltes TCP) und jedes Lesen von Kopf und Body, auf die Restzeit der Frist, schliesst die Verbindung bei Überschreitung und lässt höchstens vier 1xx-Zwischenantworten zu; nur die Namensauflösung des Systems läuft mit ihren eigenen Zeitlimits, egress-providers-03), Dekompressionslimit, Wertebereichsprüfung für `usage`, eigene `id` und Alias statt Providerwerten, Header nicht weiterreichen (§02 Lifecycle 7) | – |
| LT-07 | Aktive Inhalte im Output | HTML/Script, `javascript:`-Links, Markdown-Bilder, Bidi- und Steuerzeichen | React-Escaping ohne `dangerouslySetInnerHTML`; CSP (Abschnitt 9.3); Steuerzeichen neutralisieren; CSV-Export gegen Formel-Injection (§07) | Entscheidung zum Markdown-Rendering offen (E-07, Abschnitt 16) |
| LT-08 | Obfuskation | Base64/Hex, Homoglyphen, Zero-Width, Bidi, Unicode-Tag-Zeichen, Vollbreite-Ziffern, gesperrte Schreibweise, über Nachrichten oder über eine Chunk-Grenze des Klassifizierers verteilte Entitäten, einzelne Surrogate und NUL-Zeichen | NFKC-Analyseansicht mit Offset-Mapping, Zero-Width erkennen/entfernen, begrenzte Base64-Prüfung, Sperre bei nicht analysierbarem Inhalt, keine rekursive Dekompression (§03 Detektion). **Vorschlag**: zusätzliche Confusables-Ansicht, Prüfung des verketteten Verlaufs, Ablehnung ungültiger Unicode-Sequenzen und von NUL am Schema, Chunking nur mit Überlappung und Abdeckungsnachweis (siehe [lokale-ki-architektur.md](../architecture/lokale-ki-architektur.md)) | Ausgeschriebene Zahlen und semantische Umschreibungen bleiben unerkannt |
| LT-09 | Kosten-DoS | Maximale Kontexte, `max_tokens`-Ausreizung, Preview als kostenloser Klassifizierer-Lasttest, ReDoS | Reihenfolge Auth, Rate-Limit, Schema, Grössenlimit vor dem Klassifizierer; Limits aus §06 (64 KiB, 30 Nachrichten, `max_tokens` höchstens 2048); atomare Budget-Reservierung; Concurrency-Deckel je Tenant; Regex mit Längen- und Zeitbudget; Bodylimit zusätzlich in der Anwendung beim Lesen des Bodys (die Uvicorn-Einstellungen kennen kein Body-Grössenlimit [Q-26]; ein Ingress-Limit allein schützt nicht bei Ingress-Bypass) | Der Output-Filter löst je Request einen zweiten Klassifizierer-Aufruf aus (Kapazitätsplanung, Track perf) |
| LT-10 | Systemvorlage wird offengelegt | Zielmodell gibt die serverseitige Vorlage aus | Vorlage enthält keine Geheimnisse und keine Sicherheitslogik | Offenlegung ist einkalkuliert |
| LT-11 | Steuer-Token- und Template-Injection, erzwungene Trunkierung | Nutzertext enthält Zeichenfolgen in der Form der Rollen- oder Endmarker des Klassifizierermodells oder ist so lang, dass die Runtime den Kontext kürzt. Der Klassifizierer sieht nur einen Teil oder hält Nutzertext für eine Anweisung; der Provider erhält den ganzen Text | Regeltreffer unabhängig vom Modell; deterministische Vorprüfung: Vorkommen der Marker des gepinnten Modells im Nutzertext sperrt; Vollständigkeit wird aus Längenprüfung und Laufzeitmetadaten der Runtime abgeleitet, nicht aus der Selbstauskunft `status`; Kürzungsoptionen der Runtime ausdrücklich abgeschaltet (Details und Messplan: [lokale-ki-architektur.md](../architecture/lokale-ki-architektur.md)); Fixtures in T-SEC-20 | Ob eine Runtime Steuer-Token im Nutzertext interpretiert, hängt von Runtime und Template ab: **UNVERIFIZIERT (Modellwissen)**, im Local-AI-Spike zu messen |

### 8.2 Bezug zu den OWASP-GenAI-Risiken

Zuordnung zu «OWASP Top 10 for LLM Applications 2025» [Q-16]. Gemäss Master v0.2 §04 Grenzen werden diese Risiken nur teilweise abgedeckt; die Tabelle ist keine Vollständigkeits- oder Konformitätsaussage.

| OWASP-Eintrag | Relevanz im MVP | Abdeckung |
|---|---|---|
| LLM01 Prompt Injection | hoch | LT-01, LT-03 bis LT-05, LT-11; RISK-SEC-03, RISK-SEC-13. Begrenzung der Wirkung, keine Verhinderung |
| LLM02 Sensitive Information Disclosure | Kernzweck | RISK-SEC-02, RISK-SEC-11; Abschnitt 7 |
| LLM03 Supply Chain | hoch | RISK-SEC-10, RISK-SEC-15; Abschnitt 11 |
| LLM04 Data and Model Poisoning | mittel | Kein Training im MVP (§03, §09 TOM); Integrität fremder Gewichte nur über Quelle, Digest und Benchmark |
| LLM05 Improper Output Handling | hoch | LT-06, LT-07; RISK-SEC-14, RISK-SEC-20 |
| LLM06 Excessive Agency | gering | Keine Tools, keine Aktionen (§06); RISK-SEC-03 |
| LLM07 System Prompt Leakage | gering | LT-10 |
| LLM08 Vector and Embedding Weaknesses | nicht anwendbar | Kein RAG und keine Embeddings im MVP |
| LLM09 Misinformation | vorhanden | Nicht adressiert; inhaltliche Richtigkeit ist kein Produktziel. Nutzerhinweis im Webchat empfohlen |
| LLM10 Unbounded Consumption | hoch | LT-09; RISK-SEC-09 |

## 9. Authentisierung und Autorisierung

### 9.1 OIDC-Validierung (Webchat und Admin-UI)

Grundlage: Master v0.2 §04 Auth-Angriff, §04 Auth und Schlüssel. Verbindliche Prüfungen beim Callback:

1. Authorization Code Flow mit PKCE (`S256`); `state` und `nonce` je Login-Versuch zufällig, an die Vor-Login-Session gebunden und einmalig.
2. Redirect-URI exakt vergleichen; keine offenen Weiterleitungen nach dem Login (nur relative, serverseitig geprüfte Ziele).
3. Issuer aus statischer Konfiguration; `iss` exakt gleich; Discovery und JWKS nur von diesem Issuer über TLS. Kein vom Client oder Mandanten gelieferter Issuer im MVP (sonst SSRF-Fläche, Abschnitt 10).
4. Signaturprüfung mit Algorithmus-Allowlist (asymmetrisch, z. B. RS256/ES256); `none` und symmetrische Verfahren ablehnen; unbekannter `kid` löst höchstens eine ratenbegrenzte JWKS-Aktualisierung aus.
5. `aud` enthält die eigene Client-ID (bei mehreren Audiences zusätzlich `azp`); `exp`, `iat`, `nbf` mit kleiner Toleranz (**Vorschlag** 60 s); `nonce` gleich dem gespeicherten Wert.
6. Identität ist ausschliesslich das Paar (`iss`, `sub`) (§05 identities); E-Mail ist kein Schlüssel. Tenant und Rollen stammen aus `memberships`, nicht aus frei wählbaren Claims (§01 P02).
7. MFA für Admin-Rollen: nur durchsetzbar, wenn der IdP `amr`/`acr` oder eine gleichwertige Zusicherung liefert; sonst als IdP-Konfigurationsauflage dokumentieren (GAP-SEC-10, Abschnitt 16).
8. Tokens verlassen den Server nicht: BFF-Muster gemäss Charter H5; kein Token im `localStorage` (§04).
9. Bindung der Einladung (**Vorschlag**, GAP-SEC-17): Eine Einladung (§07 User Journey 1) ist ein einmaliges, kurzlebiges Token, das nach erfolgreichem Login in der authentifizierten Session eingelöst wird und an Mandant und erwarteten Issuer gebunden ist. Die Mitgliedschaft entsteht für das Paar (`iss`, `sub`) der einlösenden Identität. Der `email`-Claim dient höchstens der Anzeige: Er kann je nach IdP veränderbar und unverifiziert sein; Anwendungen, die Konten darüber zuordnen, sind übernehmbar [Q-27].
10. Mehrere Issuer (**Vorschlag**): Betreibt jeder Mandant einen eigenen IdP, stammt der Issuer je Mandant aus betreibergeprüfter Konfiguration, nicht aus einem ungeprüften Selbsteintrag. Bei mandantenfähigen IdP-Endpunkten wird zusätzlich die Mandantenkennung des IdP gegen die Konfiguration geprüft. Der `iss`-Parameter der Authorization Response wird ausgewertet (RFC 9207 [Q-28]), um Issuer-Verwechslung zu verhindern.
11. Austritt: Wird eine Person im IdP deaktiviert, endet ihr Zugang spätestens mit der Session-Laufzeit (Abschnitt 9.3); der Tenant owner kann alle Sessions einer Identität sofort beenden. Ein Abmelde-Signal des IdP ist in der Spec nicht vorgesehen (GAP-SEC-17).

### 9.2 API-Key-Design (Servicekonten)

Grundlage: Master v0.2 §04 Auth und Schlüssel, §06 (Bearer-Token, nie Provider-Key).

- **Format:** wie im API-Vertrag festgelegt ([api-vertrag.md](../architecture/api-vertrag.md), API-ABW-21): `gwk_<prefix>_<secret>`. `prefix` (8 Zeichen) ist öffentlich und dient der Suche, `secret` sind 32 Byte aus dem Betriebssystem-CSPRNG (`secrets.token_bytes(32)` [Q-17]), kodiert als 43 Zeichen base64url. Weil base64url das Trennzeichen `_` enthält, wird der Key anhand der festen Längen zerlegt, nie durch Trennen am Unterstrich. Das feste Kennzeichen `gwk_` erlaubt Secret-Scannern die Erkennung. **Vorschlag**: zusätzliches Umgebungskennzeichen, damit ein Staging-Key in Produktion schon am Format scheitert (mit Track api abzustimmen).
- **Speicherung:** nur `prefix` und ein HMAC-SHA-256-Digest mit Pepper (Umfang der Eingabe gemäss Datenmodell, Track data). Der Pepper liegt im Secret Store, nicht in der DB. Wegen 256 Bit Entropie ist kein langsames Passwort-Hashing nötig, und ein DB-Abfluss allein erlaubt keine Rückrechnung der Keys. Der Pepper leistet zusätzlich: Wer nur Schreibzugriff auf die DB erlangt, kann keinen gültigen Digest für einen selbst gewählten Key einfügen.
- **Prüfung:** Datensatz über `prefix` laden, HMAC berechnen, mit `hmac.compare_digest` vergleichen [Q-18]. Bei unbekanntem `prefix` wird ebenfalls ein HMAC berechnet und dieselbe 401-Antwort geliefert (kein Unterscheidungsmerkmal).
- **Lebenszyklus:** einmalige Anzeige; Ablaufdatum Pflicht; Rotation durch überlappende Schlüssel; Widerruf wirkt beim nächsten Request (**Vorschlag**: kein positiver Auth-Cache im MVP, damit «sofortiger Widerruf» aus §04 ohne Zeitfenster gilt).
- **Bindung:** Tenant, Servicekonto, Scopes und Modell-Allowlist ergeben sich aus dem Key-Datensatz (§04 Rollen). Der Lookup geschieht vor Kenntnis des Tenants und braucht daher einen eng begrenzten DB-Pfad (§05: globale Identität nur für den Auth-Service; Umsetzung Track data).
- **Hygiene:** Keys nie in URLs; in Logs nur die Ressourcen-ID des Keys bzw. `prefix`; Fehlversuche je Quelle begrenzen, aber nie einen Key wegen Fehlversuchen sperren (der `prefix` ist nicht geheim, ein Servicekonto liesse sich sonst von aussen aussperren); Pepper-Version je Key speichern, damit eine Pepper-Rotation planbar ist (GAP-SEC-07, Abschnitt 16).

### 9.3 Session, CSRF, Cookies und Browser-Header

- Session-ID opak, mindestens 128 Bit zufällig, serverseitig gespeichert; Erneuerung bei Login und Rollenwechsel; Idle- und absolute Laufzeit (**Vorschlag** 30 min / 8 h, für Admin-Aktionen Step-up nach 15 min).
- Cookie: Präfix `__Host-`, `Secure`, `HttpOnly`, `SameSite=Lax` (Admin-UI nach Möglichkeit `Strict`), `Path=/`, kein `Domain`. Demo D1 auf Loopback: Cookies sind nicht nach Port getrennt, jeder andere lokale Webdienst erhält das Sitzungs-Cookie (Restrisiko in ADR-023 AB-2, Präzisierung 4).
- Host-Header: Das Gateway beantwortet nur Anfragen an die Hostnamen, unter denen es erreichbar sein soll; ein anderer, fehlender oder mehrfacher `Host`-Header ergibt 400 vor dem Routing. Sonst lenkt eine Webseite ihren eigenen Namen per DNS-Rebinding auf die Adresse des Gateways um und spricht es als gleiche Origin an. D1: `127.0.0.1`, `localhost`, `[::1]` mit beliebigem Port und `GATEWAY_ALLOWED_HOSTS` (ADR-023 AB-10, Präzisierung 5).
- CSRF: für jede zustandsändernde, cookie-authentifizierte Anfrage ein an die Session gebundenes Token in einem eigenen Header **und** Prüfung von `Origin` bzw. `Sec-Fetch-Site`. Routen, die Cookie und Bearer akzeptieren (Data Plane für Webchat und Servicekonten), werten je Anfrage genau ein Verfahren aus; eine Anfrage mit beiden wird abgelehnt.
- CORS: keine Wildcards; Data Plane ohne browserseitige Cross-Origin-Freigabe.
- Header: `Content-Security-Policy` mit `default-src 'none'`, `script-src 'self'`, `style-src 'self'`, `img-src 'self'`, `connect-src 'self'`, `base-uri 'none'`, `form-action 'self'`, `frame-ancestors 'none'`; dazu `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` (§06, §07 UX Acceptance).

### 9.4 Rollen- und Scope-Matrix

Rollen gemäss Master v0.2 §04 Rollen und Rechte, Endpunkte und Scopes gemäss §06. Rollen sind additiv. Legende: ● erlaubt, ○ erlaubt mit Bedingung, – verweigert. Mit ¹ markierte Scopes sind in der Spec nicht benannt und hier **Vorschläge**.

| Endpunkt | Scope | Tenant owner | Policy admin | Freigeber | Auditor | Member | Service account | Platform operator | Support |
|---|---|---|---|---|---|---|---|---|---|
| POST /v1/chat/completions | `chat:invoke`¹ | – | – | – | – | ● | ○ Scope und Modell-Allowlist | – | – |
| GET /v1/models | `models:read`¹ | ● | ● | ● | – | ● | ● | – | – |
| POST /api/v1/privacy/preview | `privacy:preview`¹ | – | ● | ● | – | ○ falls vom Mandanten erlaubt | ○ nur mit Scope | – | – |
| GET /api/v1/me | authentifiziert | ● | ● | ● | ● | ● | ● | – | ● |
| GET /api/v1/policies | `policy:read` | ● | ● | ● | ● | – | – | – | ○ mit Grant |
| POST /api/v1/policies | `policy:write` | – | ● | – | – | – | – | – | – |
| POST /api/v1/policies/{id}/activate | `policy:approve` | – | ○ nur ohne Lockerung | ○ bei Lockerung nicht der Autor | – | – | – | – | – |
| GET /api/v1/audit/events | `audit:read` | – | – | – | ● | – | – | – | ○ mit Grant |
| GET /api/v1/usage | `usage:read` | ● | – | – | ● | – | – | – | ○ mit Grant |
| POST /api/v1/service-accounts | `service:manage` | ● | – | – | – | – | – | – | – |
| POST /api/v1/service-accounts/{id}/keys | `keys:manage` | ● | – | – | – | – | – | – | – |
| DELETE /api/v1/keys/{id} | `keys:manage` | ● | – | – | – | – | – | – | – |
| GET/POST /api/v1/provider-configs | `provider:manage` | ● | – | – | – | – | – | – | – |
| GET /health/live, /health/ready | keiner, nur internes Netz | – | – | – | – | – | – | ● | – |

Erläuterungen und Annahmen:

- Die gesamte Zuordnung von Rollen zu Scopes in dieser Matrix ist ein **Vorschlag**; §04 und §06 legen sie nicht fest (GAP-SEC-03).
- Wer Rollen vergibt, kann sich mittelbar jede Berechtigung verschaffen. Die Mitgliederverwaltung fehlt in §06 (GAP-SEC-05); sie ist als mutierende, auditierte Aktion zu führen, und die Vergabe der Rollen Policy admin, Freigeber und Auditor wird dem Mandanten gemeldet (Abschnitt 9.5, Regel 9).
- Die Rolle «Freigeber» ist in §04 nur umschrieben («zweiter berechtigter Freigeber»); sie wird hier als eigene Rolle mit `policy:approve` geführt. Policy admin erhält `policy:approve` nur für Aktivierungen ohne Lockerung.
- Tenant owner und Auditor nutzen den Webchat nur, wenn sie zusätzlich Member sind (Least Privilege). Tenant owner liest Audit-Ereignisse nur mit zusätzlicher Auditor-Rolle (Bezug §01 Nicht-Ziele: keine verdeckte Mitarbeitendenüberwachung). Beides ist ein Vorschlag und in Abschnitt 16 zur Entscheidung vorgelegt (E-06).
- Platform operator hat keinen Zugang über Mandantenrouten (§04: keine Wildcard-Rolle im Kundenpfad). Eine Plattform-Admin-Ebene ist in §06 nicht spezifiziert (GAP-SEC-05).
- Jede Zelle wird als Testfall in T-SEC-13 erzeugt; die Matrix wird dazu maschinenlesbar neben dem OpenAPI-Vertrag gepflegt.

### 9.5 Vier-Augen-Prinzip und formale Definition von «Lockerung»

Master v0.2 §03 Policy-Format verlangt das Vier-Augen-Prinzip für produktive Lockerungen, definiert «Lockerung» aber nicht. **Vorschlag** für eine deterministische, serverseitig berechnete Definition:

Eine Policy-Version `P` wird auf einen Strengevektor abgebildet. Für jede Dimension gilt eine Ordnung «strenger oder gleich»:

| Dimension | Strenger bedeutet |
|---|---|
| Aktion je Entitätskategorie | höher in BLOCK > REDACT > PSEUDONYMIZE > ALLOW (§03) |
| Schwelle je Kategorie | kleinerer Wert (mehr Treffer lösen aus) |
| Abgedeckte Kategorien | Regel vorhanden; Entfernen fällt auf den Plattform-Default zurück und wird mit diesem verglichen |
| `mode` | `enforce` ist strenger als jede andere Einstellung; ein anderer Wert ist für eine externe Route nicht aktivierbar (§03: Dry-run nie als externe Bypass-Route) |
| `uncertain`, `unknown_language`, `unknown_content` | `block` ist strenger als jede andere Einstellung |
| `supported_languages` | Teilmenge ist strenger, sofern `unknown_language: block` gilt; sonst nicht vergleichbar |
| `output_mode` | `enforce` ist strenger als jede andere Einstellung |
| Freigegebene Routen und `data_class_limit` | weniger Routen, tieferes Limit; lokale Route gilt nicht pauschal als strenger (§03) |
| Freigegebene Low-Risk-Anwendungsfälle | Teilmenge ist strenger |
| Mandantenspezifische Regeln und Wörterbücher | Obermenge ist strenger, soweit Einträge nur zusätzliche Treffer erzeugen; jede Ausnahme oder Ignorierliste ist eine Lockerung |

Definition: Die Aktivierung von `P_neu` für einen Scope ist eine **Lockerung**, wenn `P_neu` gegenüber der aktuell aktiven Version `P_alt` in mindestens einer Dimension weniger streng ist. Nicht vergleichbare Änderungen gelten als Lockerung. Fehlt `P_alt`, wird gegen den Plattform-Default (§03 Datenklassen) verglichen. Ein Rollback auf eine weniger strenge Version ist eine Lockerung. Unterschreitet `P_neu` das Plattform-Minimum, ist sie nicht aktivierbar, auch nicht mit Freigabe (§03).

Regeln für die Freigabe:

1. Die Aktivierung einer Lockerung besteht aus zwei getrennten, je authentifizierten Handlungen: Antrag und Freigabe. Freigeber ist eine andere Identität (`identities.id`) als der Antragsteller; Servicekonten können weder beantragen noch freigeben. Die Autorenschaft einer Version gilt nicht als Zustimmung zu ihrer Aktivierung: Sonst könnte eine einzelne Person einen fremden, nie zur Aktivierung gedachten Entwurf allein in Kraft setzen.
2. Die Freigabe ist an den `digest` der Version, den Ziel-Scope und die Vergleichsbasis (die beim Antrag aktive Version) gebunden und verfällt nach kurzer Frist. Weicht einer dieser Werte bei der Aktivierung ab, schlägt sie fehl; eine Freigabe lässt sich nicht für einen anderen Scope wiederverwenden.
3. Freigeber besitzt `policy:approve` im selben Mandanten und eine frische, MFA-gestützte Anmeldung (Step-up).
4. Verschärfungen darf eine einzelne berechtigte Person sofort aktivieren (Notfall).
5. Autor, Antragsteller, Freigeber, Digest, Scope, Ergebnis von `is_loosening` und Zeit werden in `admin_events` festgehalten.
6. Änderungen ausserhalb der Policy mit gleicher Wirkung gelten ebenfalls als Lockerung und brauchen dieselbe Freigabe: neue oder reaktivierte Modellroute, höheres `data_class_limit`, anderer Endpunkt, Adapter oder Region, geänderter Vertragsstatus einer Provider-Konfiguration. Andernfalls umgeht `provider:manage` das Vier-Augen-Prinzip (GAP-SEC-16).
7. Antrag und Freigabe sind im Datenmodell (§05 `policy_activations` kennt nur `approved_by`) und in der API (§06 kennt nur `activate`) noch nicht getrennt abgebildet (GAP-SEC-16).
8. Vergleichsbasis ist immer die zum Zeitpunkt der Aktivierung tatsächlich aktive Version; eine zwischenzeitliche Aktivierung macht offene Anträge ungültig.
9. Grenze: Das Verfahren belegt zwei Identitäten, nicht zwei natürliche Personen. Wer den IdP des Mandanten oder die Rollenvergabe kontrolliert (TA-03), kann sich eine zweite Identität verschaffen. Gegenmassnahmen sind nur detektiv: Audit und Meldung jeder Rollenvergabe, **Vorschlag** einer Wartefrist zwischen Vergabe der Freigeber-Rolle und erster Freigabe.

### 9.6 Supportzugriff

Grundlage: Master v0.2 §04 Rollen und Rechte. Anforderungen: kein stehender Zugang; Grant je Mandant mit Zweck und Ablaufzeit; Genehmigung durch den Tenant owner; nur lesende Metadaten-Scopes; jede Nutzung erzeugt ein für den Mandanten sichtbares Audit-Ereignis; automatischer Ablauf; keine Rohtexte (es existieren keine). Eine Freigabe von Policy-Lockerungen über einen Supportgrant ist damit nicht vereinbar (E-04). Direkter DB- oder Hostzugriff durch Operatoren ist ein getrennter Break-Glass-Prozess mit eigener DB-Rolle, Alarm und Nachkontrolle. In §05 und §06 fehlen dafür Tabelle und Endpunkte (GAP-SEC-05).

## 10. SSRF- und Egress-Kontrolle

Grundlage: Master v0.2 §02 Lifecycle 6, §04 SSRF/Exfiltration, §08 Baseline. Prinzip: Der Router verbindet sich ausschliesslich mit Zielen, die vor der Laufzeit freigegeben wurden; die Anwendung und das Netzwerk setzen das unabhängig voneinander durch.

| Thema | Anforderung |
|---|---|
| Feste Endpunkte | Der Client wählt nur einen Alias; die Route löst serverseitig auf einen freigegebenen Endpunkt auf. Kein URL-, Host- oder Base-URL-Feld im Request (§06). **Vorschlag**: `endpoint_ref` verweist auf einen vom Betreiber gepflegten Endpunktkatalog; Mandanten tragen keine freien URLs ein (sonst SSRF durch TA-03, verstärkt durch den Verbindungstest aus §07) |
| URL-Prüfung | Nur `https`, exakter Hostname aus der Allowlist, Port aus der Allowlist, keine Userinfo, keine IP-Literale, IDN normalisiert; Prüfung bei Konfiguration und bei jedem Verbindungsaufbau |
| DNS-Rebinding | Auflösung und Verbindung dürfen nicht auseinanderfallen: aufgelöste Adresse gegen Sperrbereiche prüfen und genau diese Adresse verwenden, oder die Auflösung einem Egress-Proxy mit FQDN-Allowlist überlassen (empfohlen) |
| Sperrbereiche | Loopback, RFC-1918-Netze, Link-Local `169.254.0.0/16` (inkl. Cloud-Metadatendienst), CGNAT `100.64.0.0/10`, `0.0.0.0/8`, Multicast; IPv6 `::1`, `fe80::/10`, `fc00::/7`, IPv4-mapped `::ffff:0:0/96`, NAT64 `64:ff9b::/96`. Die Liste ist nicht abschliessend; massgeblich ist die positive Prüfung: Die Adresse muss global routbar sein (Python `ipaddress`, Eigenschaft `is_global` [Q-31]) und zum freigegebenen Hostnamen gehören. IPv6-Egress deaktivieren, falls nicht benötigt |
| Redirects | httpx folgt standardmässig keinen Redirects (`follow_redirects=False`) [Q-01]; dies wird explizit gesetzt, und jede 3xx-Antwort ist ein `PROVIDER_ERROR` |
| Proxy-Umgebungsvariablen | httpx wertet standardmässig `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR` aus (`trust_env=True`) [Q-01, Q-02]. Verbindlich `trust_env=False`; ein Egress-Proxy wird explizit konfiguriert; Start-Selbsttest bricht bei gesetzten Variablen ab |
| TLS | Zertifikatsprüfung nie deaktivieren; festes CA-Bundle; TLS 1.2+ (§04) |
| Egress-Proxy | Falls eingesetzt (E-01): nur `CONNECT` zu freigegebenem Hostnamen und Port, keine TLS-Unterbrechung (der Proxy sieht weder transformierten Text noch Provider-Key), nur für das Gateway erreichbar, Protokoll nur mit Ziel, Zeit und Volumen |
| DNS als Exfiltrationskanal | Workloads mit Rohtext (Gateway, Inferenzdienst) erhalten keine rekursive Auflösung externer Namen; interne Ziele über interne Zone oder statische Konfiguration; externe Namen löst nur der Egress-Pfad auf. Sonst trägt jede DNS-Anfrage Daten nach aussen, auch bei gesperrtem Egress |
| Erlaubter Host, fremdes Konto | Eine Host-Allowlist verhindert nicht, dass Code im Gateway Daten mit fremden Zugangsdaten an denselben Provider-Host sendet (RISK-SEC-27). Wo der Provider kontospezifische Hostnamen anbietet, exakte Namen statt Wildcards freigeben; im Übrigen Restrisiko, das nur Lieferkettenkontrollen begrenzen (Abschnitt 11) |
| Interne Ziele | Klassifizierer und lokaler Generationsserver nur über explizit konfigurierte interne Adresse (§03), aus Betreiberkonfiguration und nicht aus Mandantendaten; Zugriff nur für Gateway-Workloads (§08 Local AI). **D1 (egress-providers-01):** Compose hängt `ollama` nur an das interne Netz `classifier` (`internal: true`, festes Subnetz, feste Adresse); das Gateway löst `ollama` statisch über `extra_hosts` auf, der Name geht nie an einen DNS-Server. Der Adapter löst je Verbindung einmal auf, verbindet nur zu Loopback oder zu Adressen in `GATEWAY_OLLAMA_ALLOWED_CIDRS` (Standard: das Compose-Netz) und verbindet genau zur geprüften Adresse; sonst sperrt er vor dem Versand (503 `PRIVACY_UNAVAILABLE`). Die Pin-Prüfung läuft beim Start und in `/health/ready` (zwischengespeichert, ohne Text). **Restrisiko D1:** Der Klassifizierer-Endpunkt ist nicht authentisiert; der Digest-Pin ist keine Authentisierung (Digests sind öffentlich). Wer im internen Netz oder auf Loopback die konfigurierte Adresse übernimmt (TA-07, kompromittierter Container oder Host), erhält Rohtext und bestimmt die Befunde. Ein gemeinsames Token über einen kleinen Reverse Proxy oder `llama-server --api-key` bzw. mTLS ist nicht Teil von D1 (ADR-023 AB-11) |
| Weitere ausgehende Verbindungen | IdP (Token-Endpunkt, JWKS), Secret Store/KMS, interner Telemetrie-Collector: je eigener Allowlist-Eintrag. Keine Modell- oder Paketdownloads zur Laufzeit (§03); bei Nutzung von Hugging-Face-Bibliotheken `HF_HUB_OFFLINE` und `HF_HUB_DISABLE_TELEMETRY` setzen [Q-19] |
| Netzwerk-Policy (zweite Schicht) | Default-Deny für ausgehenden Verkehr aller Workloads; nur der Egress-Pfad erreicht externe Ziele; Detector, DB und Zählerdienst ohne jeden Egress (§08 Baseline). Alarm bei unerwartetem Egress (§08 Beobachtbarkeit) |
| Inhalte | URLs im Text werden nie abgerufen (§06); der Webchat lädt keine externen Ressourcen und führt kein Prefetch aus (§07) |

**Architekturhinweis (GAP-SEC-01):** §08 Baseline verlangt eine «separate Egress-Policy nur für Router». In einem modularen Monolithen (§02) ist der Router ein Modul desselben Prozesses; eine Netzwerk-Policy wirkt auf den ganzen Container. Empfehlung: externer Verkehr ausschliesslich über einen kleinen, eigenständigen Egress-Proxy mit FQDN-Allowlist; der Gateway-Container selbst hat keine direkte externe Route. Entscheidung per ADR (E-01, Abschnitt 16).

## 11. Sicherheitsanforderungen an CI/CD und Supply Chain

Grundlage: Master v0.2 §04 Supply Chain, §08 CI/CD, §12 Arbeitsweise 4. Das Repository ist öffentlich (Team Charter); daraus folgen zusätzliche Anforderungen.

| Bereich | Anforderung |
|---|---|
| Branch-Schutz | `main` geschützt; Merge nur per Pull Request mit unabhängigem Review; zusätzliches Security-Review über CODEOWNERS für `packages/privacy`, Auth, Router/Egress, Logging/Telemetrie, `migrations`, `infra` und Workflow-Dateien; Pflicht-Checks inklusive Invarianten-Suite |
| Workflows | Actions auf Commit-SHA gepinnt; Standardberechtigung minimal (`contents: read`); keine Secrets für Fork-Pull-Requests; kein `pull_request_target` mit Checkout fremden Codes; kurzlebige, föderierte Credentials statt langlebiger Tokens |
| Runner | Für das öffentliche Repo keine selbst gehosteten Runner für Pull Requests; insbesondere wird die Entwicklungs-GPU (§03) nicht als CI-Runner für ungeprüften Code eingebunden |
| Abhängigkeiten | Lockfiles mit Hashes (Python und npm); Installation nur aus dem Lockfile; Lifecycle-Skripte bei npm deaktiviert, soweit möglich; SCA mit Blockade bei kritischen/hohen Befunden; Lizenzprüfung; neue Abhängigkeit ist ein eigener Review-Punkt; Denylist für Telemetrie- und Analytics-SDKs; Namen interner Workspace-Pakete gegen Verwechslung mit gleichnamigen öffentlichen Paketen absichern (Bindung an lokale Quelle bzw. Index) |
| Statische Prüfung | Lint, strikte Typprüfung, SAST; eigene Regeln für die Invarianten (z. B. kein `verify=False`, kein `follow_redirects=True`, HTTP-Client nur aus der Factory, kein `dangerouslySetInnerHTML`, keine Storage-APIs) |
| Secrets | Secret-Scan im Pull Request und in der Historie; Push-Schutz; eigenes Muster für den Gateway-Key-Präfix; Test-Secrets offensichtlich unecht (Team Charter) |
| Artefakte | SBOM je Image; Images signiert, mit Build-Provenance; Basis-Images per Digest gepinnt; Image-Scan; keine Secrets in Layern (§08 Baseline) |
| Modellartefakte | Quelle, Lizenz und Digest dokumentiert; Ablage im freigegebenen Registry; Digest-Prüfung beim Start des Inferenzdienstes; nur datenbasierte Formate ohne Codeausführung beim Laden; eingebettete Chat-Templates gehören zum geprüften, gepinnten Artefakt, weil sie beim Laden von einer Template-Engine verarbeitet werden (bekannter Fall einer Codeausführung über ein Template in den Modell-Metadaten [Q-29]) (§08 Local AI, §03) |
| Testgates | Unit, Integration mit echter PostgreSQL-RLS und Fake Provider, Sicherheits-Suite (T-SEC), Canary-Suite; E2E/DAST auf Staging (§08 CI/CD) |
| Deployment | Manuelle Freigabe; Signaturprüfung vor dem Start; getrennte Staging-/Produktions-Credentials; keine Produktionskopien in Testumgebungen (§08 Environments) |
| KI-Werkzeuge | Keine KI-Agenten mit unbeschränkten Produktionsrechten (§08); keine Secrets oder Rohprompts in KI-Coding-Tools oder CI (§12) |
| Nachweis | CI-Reports (SBOM, SCA, Scan, Signatur) je Release archiviert (§04 Nachweis Supply Chain, §08 Release Gate) |

## 12. Technischer Incident-Response-Ablauf

Grundlage: Master v0.2 §04 Incident Response, §08 Runbooks. Rechtliche Bewertung und Meldepflichten: Track privacy (§09). Zeitziele sind **Vorschläge** und vom Auftraggeber zu bestätigen.

```mermaid
flowchart TD
  D["1 Erkennen: Alarm oder Meldung"] --> TR["2 Triage: Schweregrad, betroffene Route und Mandanten"]
  TR --> C1["3a Route abschalten"]
  TR --> C2["3b Schlüssel widerrufen"]
  TR --> C3["3c Mandant oder Konto sperren"]
  C1 --> P["4 Metadaten sichern"]
  C2 --> P
  C3 --> P
  P --> S["5 Umfang und Empfänger ermitteln"]
  S --> N["6 Information an Kunden, Bewertung der Meldepflichten"]
  N --> F["7 Fix, Regressionstest, Security-Review"]
  F --> R["8 Wiederanlauf nur mit Freigabe"]
  R --> L["9 Nachbereitung, Threat Model aktualisieren"]
```

**Vorbereitung (vor dem ersten echten Provider-Call zwingend):** Abschaltmechanismen existieren und sind geübt (T-SEC-25): globaler Egress-Schalter (Anwendung und Netzwerk-Policy), Route `status=disabled`, Mandant `status=suspended`, Widerruf einzelner API-Keys, Invalidierung aller Sessions, Widerruf von Provider-Keys beim Provider, Pepper-Rotation als letzte Stufe (macht alle API-Keys ungültig und erfordert deren Neuausgabe). Verantwortliche und Kontaktkanal sind benannt (§04).

| Schritt | Technische Massnahme |
|---|---|
| 3a Route abschalten | Bei Verdacht auf Datenabfluss zuerst Netzwerk-Egress sperren, danach Route in der Konfiguration deaktivieren. Laufende Requests enden ohne Egress mit `PRIVACY_UNAVAILABLE` oder `PROVIDER_ERROR`. Keine automatische Ausweichroute (§08) |
| 3b Schlüssel widerrufen | Je nach Lage: Gateway-API-Keys, Sessions, Provider-Keys (beim Provider und im Secret Store), OIDC-Client-Secret, DB-Credentials, CI-/Registry-Tokens, Signaturschlüssel. Reihenfolge: zuerst der Schlüssel mit der grössten Aussenwirkung |
| 3c Sperren | Mandant, Servicekonto oder Identität sperren; Supportgrants beenden |
| 4 Metadaten sichern | Export der `request_events` und `admin_events` des Zeitfensters in den getrennten Speicher mit Prüfsumme; Konfigurationsstand (aktive Policy-Versionen, Routen, Image-Digests, SBOM); Infrastruktur- und Netzwerk-Flow-Logs. **Keine** Speicherabbilder der Gateway- oder Inferenzprozesse und kein nachträgliches Sammeln von Rohtexten (§04) |
| 5 Umfang | Aus Audit-Metadaten: betroffene Mandanten, Routen, Zeitraum, Empfänger (Provider), Anzahl Requests und Kategorienzählung. Inhalte sind nicht rekonstruierbar; das ist gewollt und wird im Bericht ausgewiesen |
| 7 Fix | Ursache als deterministische Fixture nachstellen (synthetisch), Test zuerst, dann Korrektur; betroffene Invariante und Test im Katalog ergänzen |
| 8 Wiederanlauf | Nur mit dokumentierter Freigabe (§04); alle berührten Schlüssel rotiert; Canary-Suite grün |

Szenarien und erste Massnahmen:

| Szenario | Auslöser | Erste technische Massnahmen |
|---|---|---|
| Rohtext in Logs oder Traces gefunden | Canary-Monitor, Review | Betroffenen Exportpfad stoppen; betroffene Logsegmente inklusive Kopien und Indizes isolieren (Zugriff sperren); Umfang aus Metadaten bestimmen; Löschung nach Entscheid von Owner und Privacy Owner (Aufbewahrungspflichten und Legal Hold prüfen, §05 Retention); Leak-Pfad als LP-Eintrag und Test ergänzen |
| Unerkannte Entität an Provider gesendet | Kundenmeldung, Benchmark | Route oder Kategorie einschränken (§10: nicht Schwellen lockern); Löschmöglichkeit beim Provider gemäss Vertrag prüfen (Track privacy) |
| Cross-Tenant-Zugriff | RLS-Alarm, T05-Regression | Betroffene Route sperren; Runbook «RLS-Incident» (§08); Audit-Lesezugriffe auswerten |
| Schlüssel kompromittiert | Secret-Scan, Nutzungsanomalie | Sofortiger Widerruf, Rotation, Auswertung der Nutzung seit vermutetem Abfluss |
| Kompromittierte Abhängigkeit oder Image | SCA-Meldung, Signaturfehler | Deployment stoppen, auf letzten verifizierten Digest zurück, alle zur Laufzeit erreichbaren Secrets rotieren |
| Policy unberechtigt gelockert | Admin-Audit | Vorherige Version aktivieren (Verschärfung, sofort möglich), Sessions der Beteiligten beenden |
| Inferenzdienst verhält sich abweichend | Netzwerk-Canary, Digest-Abweichung | Dienst isolieren; Gateway sperrt wegen fail closed automatisch; Artefakt gegen dokumentierten Digest prüfen |
| Wiederherstellung aus Backup | Restore nach Ausfall oder Vorfall | Egress gesperrt halten; Widerrufe, Sperren und Aktivierungen seit dem Backup-Zeitpunkt aus dem Auditexport nachziehen; Provider-Keys und Sessions rotieren; erst danach Wiederanlauf (RISK-SEC-25) |

## 13. Zusätzliche Sicherheitstests (Vorschlag an Track QA)

| ID | Test | Prüft |
|---|---|---|
| T-SEC-01 | Fault-Injection-Matrix: je Pipeline-Stufe Exception, Timeout, ungültiges Resultat, Task-Abbruch; erwartet null Provider-Calls und keinen Antwortinhalt | INV-01, INV-02 |
| T-SEC-02 | Architekturtest: HTTP-Client nur im Egress-Modul; `packages/privacy` ohne Netz-, DB-, Logging-Importe; Adapter akzeptiert nur `ApprovedEgressPayload` | INV-01, INV-12, INV-25 |
| T-SEC-03 | Property-Tests: zusätzliche Treffer schwächen die Entscheidung nie; effektive Policy unterschreitet das Plattform-Minimum nie | INV-03, INV-31 |
| T-SEC-04 | Meta-Test Feldabdeckung: jedes Textfeld der Request-Modelle ist als geprüft registriert oder als geschlossene Menge typisiert | INV-05 |
| T-SEC-05 | Payload-Allowlist am Fake Provider: exakt erlaubte Felder und Header; kein Gateway-Token, kein Trace-Kontext, kein `user`-Feld; Preview erzeugt null Aufrufe | INV-06, INV-12, INV-28 |
| T-SEC-06 | Statische Egress-Regeln: kein `verify=False`, kein `follow_redirects=True`, `trust_env=False`, Client nur aus Factory | INV-07 |
| T-SEC-07 | Netzwerk-Egress-Konformität im isolierten Netz: Redirect, IP-Literal, private und IPv6-Adressen, DNS-Rebinding-Simulation; nur Allowlist-Ziel erreichbar; DNS-Canary: Anfrage nach einem nicht freigegebenen Namen aus Gateway- und Inferenz-Container verlässt das interne Netz nicht | INV-07, INV-11 |
| T-SEC-08 | Canary-Suite Backend: Logs, Span-Export, `/metrics`, DB-Dump, PostgreSQL-Log, Zählerdienst, Container-Dateisystem nach Erfolgs- und Fehlerpfaden; Canary auch in Kopfzeilen und Ressourcennamen (LP-23) | INV-13, INV-14 |
| T-SEC-09 | Fehlervertrags-Fuzzing: Typfehler, defektes JSON, doppelte Schlüssel (vom Standardparser nicht abgelehnt [Q-20]), Überlänge (auch ohne Längenangabe und direkt an der Anwendung), ungültige Unicode-Sequenzen, falscher Content-Type; Antwort entspricht §06, kein Echo | INV-15, INV-37 |
| T-SEC-10 | Konfigurations-Selbsttest: Start bricht ab bei Debug-Flags, verbotenen Umgebungsvariablen, Log-Level unter INFO, `RLIMIT_CORE` ungleich 0, Prozess als dumpable markiert (D1: Teil Core Dumps automatisiert in `tests/unit/gateway/test_process_hardening.py`) | INV-16, INV-20 |
| T-SEC-11 | Browser-Suite (Playwright): Storage, Cache, History, Netzwerkziele und CSP nach Canary-Chat; XSS- und Markdown-Fixtures im Output | INV-17, INV-18 |
| T-SEC-12 | Telemetrie-Denylist und Egress-Senke: keine Analytics-/Crash-SDKs, keine Verbindung zu Dritt-Hosts | INV-19 |
| T-SEC-13 | Routen-Meta-Test und generierte Rolle-x-Endpunkt-Matrix; jede mutierende Route erzeugt ein `admin_event` | INV-23, INV-35 |
| T-SEC-14 | Tenant-Spoofing und IDOR: fremde `tenant_id` in Header/Body ohne Wirkung; fremde Ressource liefert dasselbe 404 wie eine nicht existierende | INV-21, INV-24 |
| T-SEC-15 | OIDC-Negativmatrix (`alg=none`, symmetrische Signatur, falscher `iss`/`aud`/`nonce`/`state`, abgelaufen, fehlendes PKCE), CSRF-Negativtest, Cookie-Attribute | INV-26 |
| T-SEC-16 | API-Key: Länge und Zufallsquelle, nur Präfix und Digest gespeichert, Widerruf wirkt beim nächsten Request, einheitliche Fehlerantwort, Key nie im Log, Fehlversuche sperren den Key nicht | INV-27 |
| T-SEC-17 | Secret-Write-only: keine Secret-Felder in Antworten; OpenAPI-Lint | INV-29 |
| T-SEC-18 | `is_loosening`-Property-Tests, Freigabe durch den Antragsteller abgelehnt, Aktivierung eines fremden Entwurfs ohne zweite Identität abgelehnt, Bindung an Digest, Scope und Vergleichsbasis, Rollback auf lockerere Version und lockernde Routenänderung brauchen Freigabe | INV-32 |
| T-SEC-19 | Audit: UPDATE/DELETE mit App-Rolle scheitert, Lesezugriff wird protokolliert, Feld-Allowlist | INV-34 |
| T-SEC-20 | Obfuskations- und Injection-Korpus (synthetisch): deterministische Fixtures (inklusive Steuer-Token des gepinnten Modells und Überlänge, LT-11) müssen sperren; übrige liefern die Egress-Leak-Rate | INV-03, INV-05 |
| T-SEC-21 | Provider-Antwort-Härtetest: Tool-Call, mehrere Choices, Listen-Content, Übergrösse, Kompression, 3xx, fremde Platzhalter, Steuerzeichen, Canary im Fehlertext, tröpfelnde Antwort gegen die Gesamtfrist | INV-10, INV-18, INV-42 |
| T-SEC-22 | ReDoS- und Fairness-Test: pathologische Eingaben mit Zeitbudget; ein Mandant kann die Klassifizierer-Warteschlange nicht monopolisieren | INV-36 |
| T-SEC-23 | Supply-Chain-Gates: Lock mit Hashes, gepinnte Actions, Signatur und Provenance, Modell-Digest, Fixture- und Claim-Linter | INV-38, INV-39, INV-41 |
| T-SEC-24 | Infrastruktur-Konformität: Container-Härtung, keine öffentlichen Ports für DB/Detector, Env-Allowlist des Inferenzdienstes, Verwaltungsendpunkte der Runtime vom Gateway aus nicht erreichbar, kein Swap, Host-`core_pattern`, Proxy-Konfiguration | INV-09, INV-16, INV-20, INV-40 |
| T-SEC-25 | Abschaltübung: Route, Mandant und Key sperren wirkt innerhalb der Zielzeit; laufende Requests enden ohne Egress | Abschnitt 12 |
| T-SEC-26 | Restore-Test (Ergänzung zu T12): nach Wiederherstellung und Abgleich sind zuvor widerrufene Keys, beendete Sessions, entfernte Mitgliedschaften, deaktivierte Routen und abgelöste Policy-Aktivierungen nicht wirksam | RISK-SEC-25 |
| T-SEC-27 | Identitätsbindung: Einladung nur einmal und nur in authentifizierter Session einlösbar; abweichender Issuer oder gefälschter E-Mail-Claim führt zu keiner Mitgliedschaft; nach «Sessions beenden» scheitert der nächste Request | INV-21, INV-26 |

## 14. Priorisierung für den MVP

### 14.1 Top-10-Risiken

Priorisierung nach Bruttorisiko, Nähe zum Produktversprechen und Wahrscheinlichkeit eines Umsetzungsfehlers im gewählten Stack.

| Rang | Risiko | Begründung |
|---|---|---|
| 1 | RISK-SEC-02 PII-Leak an Provider | Kernversprechen; Restrisiko prinzipbedingt, nur über Scope und Benchmark steuerbar |
| 2 | RISK-SEC-11 Rohtext über Nebenkanäle | Der Stack echot Eingaben standardmässig an mehreren Stellen (LP-01 bis LP-07) |
| 3 | RISK-SEC-12 Fail-open | Ein einzelner Fehlerpfad genügt für ungeprüften Egress |
| 4 | RISK-SEC-01 Tenant Escape | Mandantenfähiges SaaS; Fehler wirkt mandantenübergreifend |
| 5 | RISK-SEC-04 SSRF / Egress | Egress ist Produktfunktion; Trennung im Monolithen ungeklärt |
| 6 | RISK-SEC-13 Detektionsumgehung | Günstig für Angreifer, reduziert die Wirksamkeit von Rang 1 |
| 7 | RISK-SEC-06 Auth-Angriff | Voraussetzung aller übrigen Kontrollen |
| 8 | RISK-SEC-05 Secret Exposure | Provider-Keys haben direkte Kosten- und Datenwirkung |
| 9 | RISK-SEC-09 DoS / Kosten | Fail closed macht den Klassifizierer zum Engpass für alle Mandanten |
| 10 | RISK-SEC-10 Supply Chain | Öffentliches Repo, viele Abhängigkeiten, Modellartefakte |

Knapp dahinter: RISK-SEC-14 (aktiver Output), RISK-SEC-07 (Policy Tampering), RISK-SEC-24 (Umgehungspfade), RISK-SEC-26 (Identitätsbindung).

### 14.2 Zwingend fertig vor dem ersten echten Provider-Call

Grundlage: Master v0.2 §11 («AUD-01 muss spätestens vor erstem echten Provideraufruf abgeschlossen sein»; Fake Provider, bis alle Egress-Gates aktiv sind), §12 Arbeitsweise 3, §09 Vor Providerfreigabe. Bis zur Datenschutz- und Security-Freigabe gelten ausschliesslich synthetische Daten (Leitplanken).

| Nr. | Voraussetzung | Nachweis |
|---|---|---|
| G-01 | AuthN, Tenant-Kontext, Scope-Prüfung auf allen Routen | T05, T06, T-SEC-13, T-SEC-14 |
| G-02 | Striktes Schema und alle Limits vor teurer Arbeit | T07, T11, T-SEC-09 |
| G-03 | Privacy-Pipeline vollständig, inklusive fail closed und Egress-Recheck | T01 bis T03, T16 bis T18, T-SEC-01 bis T-SEC-04 |
| G-04 | Output-Filter und Antwortvalidierung | T04, T13, T-SEC-21 |
| G-05 | Audit-Start und Audit-Ende mit Fehlerverhalten | T14, T-SEC-19 |
| G-06 | Egress-Kontrolle in zwei Schichten inklusive DNS, Allowlist-Payload | T07, T-SEC-05 bis T-SEC-07 |
| G-07 | Provider-Key ausschliesslich im Secret Store, nicht in Env, Image, DB oder Log | T-SEC-17, Secret-Scan |
| G-08 | Leak-Pfad-Suite grün für Backend, Inferenzdienst und Browser | T08, T19, T-SEC-08 bis T-SEC-12 |
| G-09 | Fehlerbehandlung Provider ohne Fallback und ohne Retry nach unklarem Zustand | T10 |
| G-10 | Budget- und Rate-Limits atomar; zusätzlich Ausgabenlimit auf Provider-Seite gesetzt | T11 |
| G-11 | Abschaltmechanismen geübt, Incident-Kontakte benannt | T-SEC-25 |
| G-12 | CI-Gates aktiv (Secret-Scan, SCA, Invarianten-Suite als Pflicht-Check) | T-SEC-23 |
| G-13 | Provider-Route dokumentiert und freigegeben (Vertrag, Region, Retention); eigener Test-Key mit engem Limit | Freigabe durch Privacy und Security Owner (§09, §10 Release Gates) |
| G-14 | Klassifizierer-Runtime gehärtet: kein Egress, Verwaltungsendpunkte nicht erreichbar, Digest geprüft, Kürzung des Kontexts nachweislich ausgeschlossen | T16, T18, T19, T-SEC-20, T-SEC-24 |

## 15. Verifizierte Fakten zu Drittprodukten

Abrufdatum der Quellen Q-01 bis Q-20: 14.12.2026; Q-21 bis Q-31: 15.12.2026. Verhalten wurde am jeweiligen Hauptzweig bzw. an der aktuellen Dokumentation geprüft; vor der Implementierung ist es gegen die tatsächlich gepinnten Versionen zu wiederholen (Regressionstests T-SEC-08 bis T-SEC-10 decken Änderungen ab).

| Kürzel | Aussage | Quelle |
|---|---|---|
| Q-01 | httpx: `follow_redirects` Default `False`, `trust_env` Default `True`; der TLS-Kontext entsteht über `ssl.create_default_context()` | https://raw.githubusercontent.com/encode/httpx/master/httpx/_client.py und .../httpx/_config.py |
| Q-02 | httpx wertet `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR` aus | https://www.python-httpx.org/environment_variables/ |
| Q-03 | Pydantic: `hide_input_in_errors` Default `False`; Fehler zeigen Eingabewert und Typ; `errors(include_input=...)` | https://docs.pydantic.dev/latest/api/config/ und https://docs.pydantic.dev/latest/api/pydantic_core/ |
| Q-04 | FastAPI: Standard-Handler liefert `{"detail": jsonable_encoder(exc.errors())}`; bei JSON-Dekodierfehler `RequestValidationError(..., body=e.doc)` | https://raw.githubusercontent.com/fastapi/fastapi/master/fastapi/exception_handlers.py und .../fastapi/routing.py |
| Q-05 | Starlette `ServerErrorMiddleware`: im Debug-Modus Traceback-Antwort mit `capture_locals=True` | https://raw.githubusercontent.com/encode/starlette/master/starlette/middleware/errors.py |
| Q-06 | Uvicorn: Access-Log-Pfad enthält den Query-String; Schalter `--no-access-log`, `--proxy-headers`, `--forwarded-allow-ips` | https://raw.githubusercontent.com/encode/uvicorn/master/uvicorn/protocols/utils.py und .../uvicorn/main.py |
| Q-07 | OpenTelemetry ASGI-Instrumentation: URL mit Query-String, redigiert wird nur eine feste Parameterliste (`redact_query_string`); Header-Capture über `OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST`/`_RESPONSE` | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/instrumentation/opentelemetry-instrumentation-asgi/src/opentelemetry/instrumentation/asgi/__init__.py |
| Q-08 | OpenTelemetry SDK `record_exception`: schreibt `str(exception)` als Message und den formatierten Stacktrace | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python/main/opentelemetry-sdk/src/opentelemetry/sdk/trace/__init__.py |
| Q-09 | OpenTelemetry SQLAlchemy-Instrumentation setzt Statement-Attribute und bietet SQL-Commenter | https://raw.githubusercontent.com/open-telemetry/opentelemetry-python-contrib/main/instrumentation/opentelemetry-instrumentation-sqlalchemy/src/opentelemetry/instrumentation/sqlalchemy/engine.py |
| Q-10 | SQLAlchemy `hide_parameters`: Parameter erscheinen sonst in INFO-Logs und in `StatementError` | https://docs.sqlalchemy.org/en/20/core/engines.html |
| Q-11 | PostgreSQL 17: `log_parameter_max_length` Default -1 (vollständig), `log_parameter_max_length_on_error` Default 0, `log_statement` Werte none/ddl/mod/all, `log_min_error_statement` Default `ERROR` | https://www.postgresql.org/docs/17/runtime-config-logging.html |
| Q-12 | nginx: `client_body_buffer_size` Default 8k/16k; grössere Bodies werden ganz oder teilweise in eine temporäre Datei geschrieben | https://nginx.org/en/docs/http/ngx_http_core_module.html |
| Q-13 | Ollama-Konfiguration: `OLLAMA_DEBUG_LOG_REQUESTS` («Log inference request bodies and replay curl commands to a temp directory»), `OLLAMA_KV_CACHE_DIR`/`_DISK_TTL`/`_DISK_SIZE` (MLX-Konversations-Cache auf Platte: Ablauf-Default 24h, Grössen-Default 10 %, 0 deaktiviert), `OLLAMA_NO_CLOUD` («Disable Ollama cloud features (remote inference and web search)»; alternativ Feld `disable_ollama_cloud` in `~/.ollama/server.json`), `OLLAMA_HOST` Default 127.0.0.1:11434 | https://raw.githubusercontent.com/ollama/ollama/main/envconfig/config.go |
| Q-14 | Python `ssl.create_default_context()` aktiviert Key-Logging, wenn `SSLKEYLOGFILE` gesetzt ist | https://docs.python.org/3/library/ssl.html |
| Q-15 | Starlette-Formparser nutzt `SpooledTemporaryFile` (Schwelle 1 MB) | https://raw.githubusercontent.com/encode/starlette/master/starlette/formparsers.py |
| Q-16 | OWASP Top 10 for LLM Applications 2025: LLM01 bis LLM10 mit den in Abschnitt 8.2 genannten Titeln | https://genai.owasp.org/llm-top-10/ |
| Q-17 | Python `secrets.token_bytes` | https://docs.python.org/3/library/secrets.html |
| Q-18 | Python `hmac.compare_digest` zur Reduktion von Timing-Angriffen | https://docs.python.org/3/library/hmac.html |
| Q-19 | Hugging Face Hub: `HF_HUB_OFFLINE`, `HF_HUB_DISABLE_TELEMETRY` | https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables |
| Q-20 | Python `json`: wiederholte Objektschlüssel werden standardmässig nicht abgelehnt, der letzte Wert gewinnt; `object_pairs_hook` erlaubt eigene Behandlung | https://docs.python.org/3/library/json.html |
| Q-21 | Linux core(5): `RLIMIT_CORE` wird ignoriert bzw. nicht angewendet, wenn Core Dumps über `core_pattern` an ein Programm geleitet werden | https://man7.org/linux/man-pages/man5/core.5.html |
| Q-22 | Linux `PR_SET_DUMPABLE`: legt fest, ob für den Prozess Core Dumps erzeugt werden | https://man7.org/linux/man-pages/man2/PR_SET_DUMPABLE.2const.html |
| Q-23 | nginx: `proxy_max_temp_file_size` Default 1024m; Antworten, die nicht in die Puffer passen, werden teilweise in eine temporäre Datei geschrieben; 0 schaltet das ab | https://nginx.org/en/docs/http/ngx_http_proxy_module.html |
| Q-24 | Berichte von 2022: erweiterte Rechtschreibprüfung in Chrome und Edge sendet Feldinhalte an den Hersteller; empfohlene Gegenmassnahme `spellcheck="false"`. Sekundärquelle; heutiges Verhalten der Browser **UNVERIFIZIERT (Modellwissen)** | https://www.schneier.com/blog/archives/2022/09/leaking-passwords-through-the-spellchecker.html |
| Q-25 | httpx-Timeouts (connect, read, write, pool) gelten je Operation; der Read-Timeout begrenzt das Warten auf den nächsten Datenblock, nicht die Gesamtdauer | https://raw.githubusercontent.com/encode/httpx/master/docs/advanced/timeouts.md |
| Q-26 | Uvicorn-Einstellungen: kein Schalter für ein Body-Grössenlimit; `--proxy-headers` standardmässig aktiv, vertraut werden nur Adressen aus `--forwarded-allow-ips` (Default 127.0.0.1 und ::1) | https://raw.githubusercontent.com/encode/uvicorn/master/docs/settings.md |
| Q-27 | Der `email`-Claim eignet sich nicht zur Identifikation oder Autorisierung (unverifiziert und veränderbar; Kontoübernahme bei Zuordnung über E-Mail) | https://learn.microsoft.com/en-us/entra/identity-platform/migrate-off-email-claim-authorization |
| Q-28 | RFC 9207: OAuth 2.0 Authorization Server Issuer Identification (`iss` in der Authorization Response) | https://www.rfc-editor.org/rfc/rfc9207.txt |
| Q-29 | CVE-2024-34359: Codeausführung in llama-cpp-python über ein Chat-Template in den Metadaten einer Modelldatei (Template-Engine ohne Sandbox). Über Websuche bestätigt; die Seite selbst war per Direktabruf nicht erreichbar | https://nvd.nist.gov/vuln/detail/CVE-2024-34359 |
| Q-30 | Ollama-API: Verwaltungsendpunkte (Create, Copy, Delete, Pull, Push) sind Teil derselben API wie die Inferenz; die API-Dokumentation beschreibt keine Authentisierung | https://raw.githubusercontent.com/ollama/ollama/main/docs/api.md |
| Q-31 | Python `ipaddress`: Eigenschaft `is_global`; `is_private` ist das Gegenteil, ausser im Bereich 100.64.0.0/10 | https://docs.python.org/3/library/ipaddress.html |

Nicht verifiziert und entsprechend gekennzeichnet: Debug-Logverhalten von HTTP-Client-Unterbibliotheken (LP-05), Log- und Cache-Verhalten von llama.cpp und vLLM (LP-13), Details zur IP-Bindung in httpx-Transporten (Abschnitt 10, deshalb Empfehlung Egress-Proxy), die Interpretation von Steuer-Token im Nutzertext je Runtime (LT-11), das heutige Verhalten browserseitiger Cloud-Rechtschreibprüfung und Seitenübersetzung sowie die Beachtung von `translate="no"` durch alle Browser-Übersetzer und von `writingsuggestions="false"` durch die Schreibhilfen der Browser (LP-11), das Fehlen jeder eingebauten Authentisierung in Ollama über die Aussage der API-Dokumentation hinaus (RISK-SEC-15).

## 16. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Thema | Optionen | Empfehlung |
|---|---|---|---|
| E-01 | Egress-Trennung im Monolithen (GAP zu §02/§08) | (a) Gateway-Container mit direktem Egress und Netzwerk-Allowlist; (b) eigener Egress-Proxy mit FQDN-Allowlist, Gateway ohne externe Route; (c) Router als eigener Dienst | (b): kleinste Komponente mit Aussenverbindung, wirksame zweite Schicht, kein Umbau des Monolithen |
| E-02 | Authentisierung Webchat und Bedeutung von `Bearer <gateway-token>` (§06, T06) | (a) BFF mit Session-Cookie für Browser, API-Keys für Servicekonten; (b) OIDC-Access-Tokens als Bearer im Browser; (c) beides | (a): keine Tokens im Browser, klare Trennung; JWT-Tests aus T06 gelten dem Login-Callback |
| E-03 | Definition «Lockerung» und Vier-Augen-Regeln (Abschnitt 9.5) | (a) Vorschlag übernehmen, inklusive getrenntem Antrag, Bindung an Scope und Vergleichsbasis sowie Routenänderungen als Lockerung; (b) jede Aktivierung braucht zwei Personen; (c) nur manuelle Einstufung | (a), mit konservativer Regel «nicht vergleichbar = Lockerung» |
| E-04 | Mandanten mit nur einer Admin-Person | (a) Lockerungen nicht möglich, bis eine zweite berechtigte Person existiert; (b) zweite Freigabe durch den Betreiber; (c) Wartefrist mit Benachrichtigung statt zweiter Person | (a) für den Pilot. (b) widerspricht Abschnitt 9.6 (Supportzugriff nur lesend) und §04 (Betreiber ohne Standardzugriff, keine Wildcard-Rolle) und gäbe dem Betreiber Einfluss auf Kundenrichtlinien; nur mit eigenem, je Vorgang vom Mandanten genehmigtem Grant und nach Privacy-Prüfung. (c) nicht ohne Privacy-Prüfung |
| E-05 | Provider-Endpunkte | (a) Betreiber-Katalog, Mandant wählt nur aus; (b) Mandant trägt freie URL ein | (a) im SaaS; On-Prem über Betreiberkonfiguration |
| E-06 | Audit-Leserecht des Tenant owner und Webchat-Recht für Admin-Rollen (Abschnitt 9.4) | (a) Rollen strikt getrennt, additive Vergabe; (b) Owner erhält alles | (a) |
| E-07 | Darstellung der Antwort im Webchat (§07: escapeter Text) | (a) reiner Text; (b) eingeschränktes Markdown ohne Links, Bilder und HTML; (c) volles Markdown | (a) für den MVP; (b) erst nach eigenem Review und Tests (T-SEC-11) |
| E-08 | Ingress/WAF (§08 Baseline) | (a) selbst betriebener Ingress, WAF ohne Body-Logging; (b) Managed WAF/CDN mit TLS-Terminierung beim Dritten | (a); (b) nur mit Aufnahme in die Subprozessor-Liste und Privacy-Prüfung |
| E-09 | Session-Speicher (§02: Zählerdienst nur für Zähler) | (a) PostgreSQL; (b) verschlüsseltes zustandsloses Cookie; (c) Zählerdienst erweitern | (a): sofortiger Widerruf möglich, keine Zweckänderung des Zählerdienstes |
| E-10 | Kontroll-Entität für den Klassifizierer (LT-01) | (a) einführen und im Spike messen; (b) verzichten | (a) als Heuristik, ausdrücklich keine Sicherheitsgrenze |
| E-11 | Zeitziele Incident Response und Wirksamkeit der Abschaltung | Vorschlag: Eindämmung innert 1 h nach Bestätigung, Abschaltung wirksam innert 60 s | Bestätigung oder Anpassung durch Owner, Abgleich mit Verträgen (Track privacy) |
| E-12 | Forensik ohne Rohtexte (§04) | (a) grundsätzlich keine Speicherabbilder; (b) Ausnahme mit Freigabe von Owner und Kunde | (a) als Regel, (b) nur dokumentiert im Einzelfall |
| E-13 | Entscheidungs-Orakel (`X-Privacy-Decision`, Preview) | (a) Header und Kategorienzählung für alle; (b) Detailgrad je Rolle/Scope | (b): Member sieht Kategorien, Servicekonten nur die Entscheidung, sofern nicht anders freigegeben |

Festgestellte Lücken und Widersprüche der Spezifikation (Kurzfassung; Details in der Track-Zusammenfassung):

- GAP-SEC-01: Egress-Policy «nur für Router» ist im Monolithen netzwerktechnisch nicht abgrenzbar (§02 vs. §08).
- GAP-SEC-02: Typ des Bearer-Tokens und Transport der Webchat-Authentisierung unklar (§06, §04, T06).
- GAP-SEC-03: Data-Plane-Scopes, Rolle «Freigeber» und Zuordnung Rolle zu Scope fehlen (§04, §06).
- GAP-SEC-04: «Lockerung» sowie Wertebereiche von `mode` und `output_mode` nicht definiert (§03).
- GAP-SEC-05: Control-Plane-API unvollständig gegenüber UI und Datenmodell: Modellrouten, Mitglieder/Teams, Audit-Export, Offboarding, Supportgrants, Abschaltfunktionen, Plattform-Admin-Ebene (§05, §06, §07).
- GAP-SEC-06: Audit-Allowlist enthält keine Detector-/Modell-/Prompt-/Schema-Version, obwohl diese gepinnt und reproduzierbar sein sollen (§03, §04, T20); fehlgeschlagene Authentisierungen ohne Tenant haben keinen definierten Ablageort.
- GAP-SEC-07: `api_keys` ohne Pepper-/Schlüsselversion; Pepper-Rotation nicht beschrieben (§04, §05).
- GAP-SEC-08: Mandantenspezifische Muster und Wörterbücher (Klasse CONFIDENTIAL) sind selbst vertraulich, liegen aber in `policies.definition_json` und im Policy-Editor (§03, §05, §07).
- GAP-SEC-09: WAF/Ingress als möglicher Dritter mit Rohtextsicht nicht als Vertrauensgrenze geführt (§02, §08).
- GAP-SEC-10: MFA für Admins nur über IdP-Zusicherung durchsetzbar; IdP offen (§04, ADR-002).
- GAP-SEC-11: Fehlercode für eine nach dem Providerversand gesperrte Antwort fehlt im Fehlervertrag (§03 Fail closed, §06).
- GAP-SEC-12: In-Memory-Prompt-Cache des Inferenzdienstes: §08 verbietet nur persistente Caches, T18 jede Wiederverwendung zwischen Kontexten.
- GAP-SEC-13: Limits vor der Authentisierung (Login, unauthentifizierte Requests) nicht spezifiziert (§04 nennt nur tenantbezogene Quoten).
- GAP-SEC-14: Verbindungstest der Modellroute: Herkunft des Testtexts und Schutz vor Missbrauch als Bypass nicht festgelegt (§07).
- GAP-SEC-15: ID-Kollision zwischen Anforderungspräfix `SEC-` (Team Charter) und Spec-Ticket `SEC-01` (§11).
- GAP-SEC-16: Vier-Augen-Prinzip ist umgehbar, solange nur Policies versioniert sind: Modellrouten und Provider-Konfigurationen sind veränderbar (§05, §06), obwohl §02 Lifecycle 3 eine versionierte Momentaufnahme aus Policy und Modellfreigabe verlangt; Antrag und Freigabe sind weder in `policy_activations` noch in der API getrennt abgebildet.
- GAP-SEC-17: Bindung einer Einladung an eine Identität, Beenden von Sessions bei Deaktivierung im IdP und Umgang mit API-Keys beim Austritt sind nicht spezifiziert (§01 P01/P02, §07 User Journey 1).
- GAP-SEC-18: Mehrstufiger Chat: Platzhalter aus früheren Antworten stehen im Verlauf der nächsten Anfrage, gelten dort aber nicht als vergeben (§03 Transformation: Platzhalter pro Request, Kollisionen neutralisieren; §06: Verlauf wird geprüft). Das Verhalten ist nicht festgelegt.
- GAP-SEC-19: §05 verlangt nach einem Restore nur die erneute Anwendung von Löschaufträgen, nicht von Widerrufen, Sperren und Policy-Aktivierungen (RISK-SEC-25).

## 17. Auswirkungen auf das Backlog

Der Präfix `SECX-` ist provisorisch (wegen GAP-SEC-15); die endgültigen Ticket-IDs vergibt der Integrator.

| Ticket (Vorschlag) | Inhalt | Bezug | Abhängigkeit | Release-Hinweis |
|---|---|---|---|---|
| SECX-01 | Sicherheitsinvarianten als Merge-Gate: PR-Vorlage, CODEOWNERS, Pflicht-Checks | INV-Katalog | SEC-01 | S1 |
| SECX-02 | Typisierter Event-Logger, Fehlerhandler gemäss Fehlervertrag, Start-Selbsttest | LP-01 bis LP-05, LP-17 | API-01 | S1 |
| SECX-03 | Telemetrie-Allowlist (Span-Prozessor, Label-Enums) | LP-06, LP-14 | SECX-02 | S3 |
| SECX-04 | Canary-Suite Backend, Inferenzdienst, Browser | T08, T19, T-SEC-08, T-SEC-11 | SECX-02, PRIV-01 | S2 bis S4 |
| SECX-05 | Egress-Architektur: HTTP-Client-Factory, Egress-Proxy, Netzwerk-Konformitätstest | Abschnitt 10, E-01 | ROUTE-01 | S3, vor echtem Provider |
| SECX-06 | API-Key-Verfahren und OIDC-Negativmatrix | Abschnitt 9.1, 9.2 | IAM-01 | S1 |
| SECX-07 | Maschinenlesbare Rolle-x-Scope-Matrix mit generierten Tests | Abschnitt 9.4 | IAM-01, API-01 | S1 |
| SECX-08 | `is_loosening` und Freigabe-Workflow | Abschnitt 9.5 | POL-01 | S2 |
| SECX-09 | Fault-Injection-Matrix und Architekturtests | T-SEC-01, T-SEC-02 | PRIV-02 | S2 bis S3 |
| SECX-10 | Obfuskations- und Injection-Korpus (synthetisch) | T-SEC-20 | PRIV-01 | S2 |
| SECX-11 | Provider-Antwort-Härtetest und Output-Rendering-Tests | T-SEC-21 | PRIV-03, UI-01 | S3 bis S4 |
| SECX-12 | Abschaltmechanismen und Incident-Runbooks, Übung | Abschnitt 12 | OPS-01, AUD-01 | S5, vor echtem Provider |
| SECX-13 | Härtung der Inferenz-Runtime (Env-Allowlist, Digest-Prüfung, kein Egress) | LP-13, RISK-SEC-15 | PRIV-01 | S2 |
| SECX-14 | Supply-Chain-Gates für das öffentliche Repo | Abschnitt 11 | SEC-01 | S1 |
| SECX-19 | Identitätsbindung: Einladungs-Token, Sessions beenden, Austrittsablauf, Negativtests | Abschnitt 9.1, RISK-SEC-26, T-SEC-27 | IAM-01 | S1 |
| SECX-20 | Sicherheitszustand nach Restore: Abgleich aus Auditexport, Test | RISK-SEC-25, T-SEC-26 | OPS-01, AUD-01 | S5 |

Auswirkungen auf bestehende Spec-Tickets: ARCH-01 erhält dieses Dokument als Lieferobjekt; SEC-01 wird um die Anforderungen aus Abschnitt 11 erweitert; ROUTE-01 darf erst nach Erfüllung von G-01 bis G-14 gegen einen echten Provider getestet werden; POL-01 und ROUTE-01 müssen Routenänderungen in die Lockerungsprüfung einbeziehen (GAP-SEC-16); AUD-01 bleibt gemäss §11 Voraussetzung des ersten echten Provideraufrufs.

## 18. Interne Sicherheitsprüfung vom 16.12.2026

Geprüft wurde `main` mit Stand `d83b1c4` in fünf Dimensionen: Anmeldung und Weboberfläche, Datenschutz-Invarianten, Ausgang zu Klassifizierer und Anbietern, Grenzen gegen Überlastung sowie Secrets, CI und Betrieb. Eine zweite, unabhängige Prüfung hat jeden Befund nachvollzogen, wo möglich am laufenden Prozess, im Browser oder im Container; ihre Korrekturen an Umfang und Schweregrad gelten. Drei gemeldete Befunde hat sie widerlegt (schon dokumentiert und akzeptiert oder ohne Sicherheitsgrenze, die eine Korrektur wiederherstellen könnte). Sie zählen nicht. Bestätigt sind 17 Befunde, davon 5 mittel und 12 niedrig, keiner hoch oder kritisch.

| ID | Bereich | Schweregrad nach Verifikation | Status (16.12.2026) |
|---|---|---|---|
| auth-web-01 | Weboberfläche: Verlauf mit dem Originaltext war für die Seitenübersetzung des Browsers nicht gesperrt (LP-11) | mittel | behoben, PR #37 (gemergt) |
| privacy-invariants-web-translate-missing | wie auth-web-01, gefunden in der Dimension Datenschutz-Invarianten | mittel | behoben, PR #37 (gemergt) |
| auth-web-02 | Eingang: `Host`-Header ohne Allowlist (DNS-Rebinding auf die Anmeldung) | niedrig | behoben, PR #38 (gemergt) |
| auth-web-03 | Anmeldung: Cross-Site-Posts zählten gegen die Login-Drossel | niedrig | behoben, PR #38 (gemergt) |
| auth-web-04 | CSRF-Prüfung ohne Rückfall auf `Origin` (CS-05); Schlüssel und Sitzungs-Cookie zugleich angenommen (CK-03) | niedrig | behoben, PR #38 (gemergt) |
| auth-web-05 | Sitzungs-Cookie auf Loopback nicht nach Port getrennt | niedrig | als Restrisiko dokumentiert, PR #38 (gemergt) |
| auth-web-06 | Bindung ausserhalb von Loopback startete ohne Abbruch | niedrig | behoben, PR #38 (gemergt) |
| egress-providers-01 | Klassifizierer: Name `ollama` ging bei fehlendem Container an LAN- oder Upstream-DNS | mittel | behoben, PR #39 (gemergt) |
| egress-providers-02 | Klassifizierer: Grössengrenze erst nach dem Entpacken, keine Gesamtfrist | niedrig | behoben, PR #39 (gemergt) |
| egress-providers-03 | Anbieter-Ausgang: Gesamtfrist je Aufruf nicht durchgesetzt | niedrig | behoben, PR #39 (gemergt) |
| dos-limits-01 | Datenschutz-Kern: Rechenzeit des Regel-Scanners je Anfrage | mittel | behoben (Laufzeit linear), PR #50 (gemergt); Frist und Kandidatengrenzen nach ADR-015 E5 fehlen weiterhin (ADR-023 AB-12) |
| dos-limits-02 | Datenschutz-Kern: Klassifizierer-Aufrufe je Anfrage ohne Gesamtfrist | mittel | behoben, PR #47 (gemergt); Grenzen des Tors (je Prozess, kein `Retry-After`) im PR beschrieben |
| privacy-invariants-text-memoization | Datenschutz-Kern: Caches auf Fragmenten von Anfragetext (LP-20) | niedrig | behoben, PR #50 (gemergt) |
| privacy-invariants-canary-coverage-gaps | Tests: Kanarien-Suite ohne Fehlerinjektion in der Privacy-Vorschau | niedrig | behoben, PR #50 (gemergt) |
| secrets-ci-ops-01 | Betrieb: Core Dumps nicht abgeschaltet (INV-20, LP-09) | niedrig | behoben, PR #44 (gemergt) |
| secrets-ci-ops-03 | Betrieb: Ausschlüsse im Build-Kontext des Images | niedrig | behoben, PR #44 (gemergt) |
| secrets-ci-ops-05 | Betrieb: optionaler Dienst `ollama` ohne Container-Härtung | niedrig | behoben, PR #44 (gemergt) |

PR #41 hat einen Testkonflikt zwischen PR #38 und PR #40 auf `main` behoben (nur Testcode). Die Spalte «Status» gibt den Stand vom 16.12.2026 wieder; alle genannten PRs sind gemergt.

**Befunde im Einzelnen.** Stand der Prüfung von `d83b1c4`, ohne die schon mit PR #37 bis #39 behobenen. Beschrieben sind Bereich, Wirkung und Abhilfe, keine Nachstellung. Den aktuellen Status nennt die Tabelle.

- dos-limits-01: Bei bestimmten Kombinationen von Treffern wächst die Rechenzeit des Regel-Scanners stärker als linear; schon eine Anfrage innerhalb der Grössengrenzen verlangsamt den Prozess spürbar. Wirkung: Verfügbarkeit, kein Datenabfluss. Abhilfe: Zuordnung mit linearer Laufzeit, Kandidaten- und Zeitbudget nach ADR-015 E5 (RISK-SEC-09, LT-09, INV-36, T-SEC-22).
- dos-limits-02: Mit zugeschaltetem lokalem Modell sind Zahl und Gesamtdauer der Klassifizierer-Aufrufe je Anfrage nicht begrenzt. Wirkung: Verfügbarkeit; die Anfrage sperrt weiterhin fail closed. Abhilfe: Gesamtfrist je Anfrage, früher Abbruch nach einer Sperre, begrenzte Warteschlange (INV-LAI-10). Das Demo-Drehbuch läuft ohne lokales Modell.
- privacy-invariants-text-memoization: Prozessweite Caches behalten Fragmente von Anfragetext über Anfragen hinweg, entgegen LP-20 und INV-13; die dort genannte Lint-Regel fehlt. Wirkung: vernachlässigbar, weil die Einträge nur wenige Zeichen lang sind, keiner Anfrage oder Person zugeordnet, begrenzt und nur im Arbeitsspeicher. Abhilfe: Caches entfernen oder auf feste Zeichenmengen beschränken, Lint-Regel nach LP-20.
- privacy-invariants-canary-coverage-gaps: Die Kanarien-Suite injiziert Fehler nur über den Chat-Pfad. Wirkung: Erkennungslücke; ein künftiges Leck im Fehlerlog der Vorschau bliebe unbemerkt, heute besteht keines. Abhilfe: Fehlerinjektion auch über die Vorschau (T-SEC-01, SECX-09).
- secrets-ci-ops-01: Weder der Gateway-Prozess noch `compose.yaml` setzen Core-Limit, Dumpable-Attribut oder Swap-Grenze. Wirkung: Vertraulichkeit, Reste von Rohtext in einem Core Dump nach einem Absturz, abhängig von der Konfiguration des Hosts (LP-09, RISK-SEC-22). Abhilfe: Limit und Attribut beim Start setzen, Core- und Swap-Grenzen in Compose, Selbsttest T-SEC-10.
- secrets-ci-ops-03: Die Ausschlüsse in `.dockerignore` gelten nur im Wurzelverzeichnis des Build-Kontexts. Wirkung: Vertraulichkeit; ein lokal gebautes Image kann von Git ignorierte Dateien aus Paketverzeichnissen enthalten. Die CI baut kein Image. Abhilfe: Ausschlüsse für alle Verzeichnisebenen, Inhalt des Images prüfen.
- secrets-ci-ops-05: Der optionale Dienst `ollama` läuft als root, mit beschreibbarem Root-Dateisystem und ohne Ressourcen- und Core-Grenzen, anders als ADR-023 AB-10 («Container non-root») und `docs/design/platform/ops/container-haertung.md`. Wirkung: Vertraulichkeit (Speicherreste im Container-Layer nach einem Absturz) und Verfügbarkeit. Abhilfe: Benutzer ohne root, Root-Dateisystem nur lesbar, Core- und Speichergrenzen in Compose (G-14).

**Restrisiken nach den Korrekturen.** Sie stehen in den genannten Abschnitten und werden hier nicht wiederholt:

- Namensauflösung ausserhalb der Gesamtfrist: Die Auflösung des Systems läuft mit eigenen Zeitlimits, die Frist wird danach geprüft (LT-06). Im Compose-Betrieb kommt `ollama` aus `/etc/hosts`, ohne DNS (Abschnitt 10 «Interne Ziele»).
- Klassifizierer ohne Authentisierung: Wer die konfigurierte Adresse im internen Netz oder auf Loopback übernimmt, erhält Rohtext (Abschnitt 10 «Interne Ziele», RISK-SEC-15, ADR-023 AB-11).
- Sitzungs-Cookie auf Loopback nicht nach Port getrennt (Abschnitt 9.3, ADR-023 AB-2 Präzisierung 4).
- `translate="no"` und `writingsuggestions="false"` sind Hinweise an den Browser: Übersetzer-Erweiterungen und Schreibassistenten können sie übergehen, KI-Assistenten, die den Seiteninhalt lesen, hält kein Attribut auf (LP-11, RISK-UX-01 im UX-Konzept, nicht verifizierte Punkte in Abschnitt 15).
- Bindung im Container: `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true` ist eine Zusicherung des Betreibers; das Gateway kann die Veröffentlichung des Container-Ports nicht prüfen und schreibt eine Warnung ins Log (ADR-023 AB-10, Präzisierung 5).
- Regelstufe ohne Frist und Kandidatengrenzen: Die Rechenzeit wächst linear, ist aber nicht gedeckelt; eine Anfrage mit 64 KiB kann rund 1 s CPU je Prüfung binden (ADR-015 E5, ADR-023 AB-12).
