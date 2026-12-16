# ADR-002: Identitätsprovider und OIDC-Anbindung

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Security Engineer · Bezug: Master-Spezifikation v0.2

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 Kopfteil «Entscheidungen, die der Auftraggeber noch bestätigen muss», §01 P01/P02/P11, §02 Stack und Trust Boundaries, §04 «Auth-Angriff», «Rollen und Rechte», «Auth und Schlüssel», §05 identities/memberships, §06 Control Plane, §07 User Journey 1, §08 Varianten A/B, T06, T15; INV-21, INV-26, INV-27; GAP-SEC-10, GAP-SEC-17, GAP-ARCH-07; Charter H5 und §13 (Demo D1)

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| Datum des Entscheids | offen |
| Ticket | ARCH-01, IAM-01 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Modulschnitt), ADR-004 (Hosting), ADR-007 (Schlüssel), ADR-008 (Offline), ADR-009-Kandidat (Frontend und Web-Session) |

Die Spezifikation behält die Wahl des Identitätsproviders dem Auftraggeber vor. Dieses Dokument enthält deshalb eine **Empfehlung**, keinen Entscheid. Verbindlich, unabhängig von der Produktwahl, ist der Anforderungskatalog in Abschnitt «Entscheid»: Er leitet sich aus den Sicherheitsinvarianten ab.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Security Engineer |
| Beteiligte Fachrollen | Software-Architekt, DevOps/Platform Engineer, Privacy Engineer, UX/Frontend-Architekt |
| Annahme durch | Owner LeLu KLG (Produktwahl); Chefarchitekt/PO (Anforderungskatalog) |

## Kontext

1. **Frage:** Welcher Identitätsprovider (IdP) authentisiert Personen für Webchat und Verwaltung, und welche Regeln gelten für die OIDC-Anbindung des Gateways, gleich welches Produkt gewählt wird?
2. **Warum jetzt:** S1 liefert laut Master v0.2 §11 «OIDC, Tenants/RLS» mit dem Gate «Cross-Tenant/Auth Tests grün». IAM-01 (T06) und DB-01 (T05) hängen daran. Ohne Entscheid kann IAM-01 nur gegen einen Test-IdP gebaut werden.
3. **Spezifikation:** §02 verlangt «OIDC über etablierten Identity Provider; keine selbst entwickelte Passwortauthentisierung». §04 verlangt Validierung von issuer, audience, signature und expiry, MFA für Admins, CSRF-Schutz, sichere Cookies, «OIDC Code + PKCE, keine Tokens im localStorage». §01 P02 und §06 verlangen den Mandanten «aus validierter Membership/Serviceidentität», nie aus Client-Headern. §05 führt `identities(oidc_issuer, oidc_subject, status)` und `memberships(tenant_id, identity_id, role, status)`. §08 Variante B nennt einen «kundeneigenen IdP» für Single-Tenant/On-Prem. SAML und SCIM sind P11 «Later».
4. **Vorhandene Feinkonzepte:** `docs/security/threat-model.md` Abschnitt 9.1 (OIDC-Prüfungen) und 9.3 (Session, CSRF, Cookies) sowie `docs/design/platform/auth/mandantenkontext-token-bis-datenbank.md` (Regeln MK-01 bis MK-67) gelten weiter. Dieser ADR wiederholt sie nicht, sondern verweist auf sie und ergänzt die produktabhängigen Teile.
5. **Servicekonten** authentisieren sich nicht über den IdP, sondern mit Gateway-API-Schlüsseln gemäss §04 «Auth und Schlüssel» (Threat Model 9.2, INV-27). Der IdP ist damit nur für Personen zuständig.
6. **ANNAHME A-01:** Ein grosser Teil der Schweizer KMU-Zielkunden verwaltet Konten bereits in einem Cloud-Verzeichnis (typisch im Rahmen einer Bürosoftware-Suite). Nicht belegt; Discovery (DISC-01) soll die Verteilung erheben.
7. **ANNAHME A-02:** Das Team ist klein (Master v0.2 §11: zwei Entwickler plus punktuelle Security). Betriebsaufwand eines zusätzlichen Dienstes zählt deshalb stark.

## Entscheidungstreiber

Reihenfolge nach Gewicht; Sicherheitsinvarianten zuerst.

1. **Invarianten durchsetzbar:** vollständige Token-Validierung, Tenant nur aus Identität und Mitgliedschaft (INV-21), keine Tokens im Browser (INV-26), MFA-Nachweis für Admin-Rollen prüfbar (GAP-SEC-10).
2. **Fail closed bei IdP-Ausfall** ohne Notfall-Hintertür im Kundenpfad.
3. **Datenstandort und Datenminimierung:** Wo liegen Konten und Anmeldeprotokolle (Dateninventar DI-101)? Welche Attribute erhält das Gateway?
4. **Alle Bereitstellungsvarianten** mit einem Code-Pfad: SaaS (`shared`), dedizierte Instanz (`dedicated`), On-Prem und offline (§08 B, T15, ADR-008).
5. **Kundennutzen:** Anmeldung mit dem bestehenden Firmenkonto, Austritt im eigenen Verzeichnis wirkt auch im Gateway.
6. **Betriebsaufwand und Umkehrbarkeit:** Updates, Hochverfügbarkeit, Wechsel des Produkts ohne Änderung am Gateway.
7. **Kosten** (nur qualitativ, siehe internes Dokument, nicht im Repo).

## Optionen

### Option A: Selbst betriebener Open-Source-IdP

LeLu betreibt einen IdP als eigenen Dienst in derselben Hosting-Umgebung wie das Gateway (ADR-004). Referenzprodukt ist Keycloak: Apache-2.0 [Q1], CNCF-Inkubationsprojekt, OIDC, OAuth 2.0 und SAML 2.0 [Q2]. Die Administrationsdokumentation (Stand 26.8.2) beschreibt OTP, WebAuthn und Passkeys, «ACR to Level of Authentication (LoA) Mapping» mit Step-up, Organisationen mit Domänen- und IdP-Zuordnung, Identity Brokering über OIDC und SAML sowie LDAP/Active-Directory-Anbindung [Q3]. Kundeneigene IdPs lassen sich damit pro Organisation anbinden (Brokering), ohne dass das Gateway mehrere Issuer kennen muss. Alternative Zitadel (selbst betrieben): seit v3 unter AGPL-3.0 für Kern, Console und Login [Q4]; nach `tech-stack-und-lizenzen.md` Lizenzklasse C, also nicht im On-Prem-Auslieferungsumfang.

### Option B: Cloud-IdP (Identity as a Service) mit Schweizer oder EU-Region

Ein externer Anbieter betreibt den IdP; LeLu konfiguriert Mandanten, Anwendungen und MFA-Regeln. Belegte Beispiele für Regionen: Zitadel Cloud nennt die Regionen USA, EU (europe-west3), Schweiz (europe-west6) und Australien auf Google Cloud; Daten im Transit können die Region verlassen [Q5]. Microsoft Entra ID speichert bei europäischem Tenant-Standort «most of the customer data» in Europa bzw. in der EU Data Boundary (EU und EFTA), mit dokumentierten Ausnahmen, unter anderem global veröffentlichten IP-Adressen und Telefonnummern bei Betrugsverdacht und optionalen mandantenübergreifenden Funktionen [Q6]. Auth0 listet öffentliche Cloud-Regionen USA, Australien, Kanada, Europa, Japan und UK, keine Schweiz [Q7]. Brokering zu Kunden-IdPs bieten diese Dienste an (UNVERIFIZIERT (Modellwissen) im Einzelnen je Tarif).

### Option C: Kundeneigener IdP, Föderation pro Mandant direkt im Gateway

Das Gateway ist OIDC-Client bei jedem Kunden-IdP. Jeder Mandant hat einen eigenen, vom Betreiber geprüften Issuer-Eintrag. Es gibt keinen zentralen IdP. Personen melden sich mit dem Firmenkonto an; Austritt und MFA regelt der Kunde. Das Gateway muss dafür mehrere Issuer sicher unterscheiden (Mix-up-Abwehr nach RFC 9700 mit `iss`-Parameter nach RFC 9207 [Q8]) und je Issuer Discovery, JWKS, Client-Registrierung und MFA-Zuordnung pflegen. Kunden ohne eigenen IdP sind ausgeschlossen, solange keine zweite Option dazukommt.

### Option D: Eigene Passwortauthentisierung im Gateway (verworfen)

Benutzerkonten mit Passwort im Gateway. Durch §02 ausgeschlossen. Aufgeführt, weil der Demo-Schnitt D1 (Charter §13) genau das für einen lokalen Demo-Administrator vorsieht (Widerspruch W1).

## Trade-offs

| Kriterium | A: OSS-IdP selbst betrieben | B: Cloud-IdP CH/EU | C: Kunden-IdP direkt | D: Passwort im Gateway |
|---|---|---|---|---|
| Sicherheit und Invarianten | Voll steuerbar: MFA-Regeln, `acr`/`amr`, Algorithmen. Zusätzliche Angriffsfläche, die LeLu selbst patchen muss | Patchen beim Anbieter; MFA und `acr` je Produkt konfigurierbar; Betreiber hat privilegierten Zugriff auf alle Konten | MFA-Nachweis hängt von jedem Kunden-IdP ab (GAP-SEC-10 je Mandant); Multi-Issuer-Logik erhöht Fehlerrisiko im Gateway | Verletzt §02; Passwort-Speicher, Reset, MFA, Sperrlogik selbst gebaut |
| Datenschutz | Konten und Anmeldeprotokolle bei LeLu im Hosting nach ADR-004 | Zusätzlicher Unterauftragsbearbeiter; Region wählbar, Ausnahmen je Anbieter dokumentiert [Q5][Q6] | Kontodaten bleiben beim Kunden; LeLu erhält nur `iss`, `sub` | Passwort-Hashes beim Gateway |
| Aufwand und Komplexität | Hoch im Betrieb (Updates, HA, Backup, Härtung); gering im Gateway | Gering im Betrieb; Einrichtung je Mandant im Anbieterportal | Hoch im Gateway (Multi-Issuer, Registrierung je Kunde); Onboarding je Kunde | Hoch und sicherheitskritisch |
| Betrieb SaaS | Eigener Dienst im CH-Hosting | Externer Dienst, Egress-Allowlist auf Anbieter-Hosts | Egress zu vielen Kunden-IdPs | – |
| Betrieb On-Prem/offline (ADR-008) | Gleiches Produkt im Bundle lieferbar oder durch Kunden-IdP ersetzbar | Nicht offline-fähig; nur `shared`/`dedicated` | Passt: Kunden-IdP im Kundennetz (§08 B) | – |
| Kunden ohne eigenen IdP | Lokale Konten im IdP mit MFA | Lokale Konten beim Anbieter | Nicht abgedeckt | – |
| Umkehrbarkeit | Gut, wenn das Gateway nur Standard-OIDC spricht | Gut unter derselben Bedingung; Kontomigration aufwendig | Gut | – |
| Lizenz | Keycloak Apache-2.0 [Q1]; Zitadel AGPL-3.0 [Q4] | Vertrag und AV-Vereinbarung nötig | – | – |
| Kosten (qualitativ) | Betriebszeit und Infrastruktur | Laufende Gebühren je Nutzer oder Mandant | Onboarding-Aufwand je Kunde | – |

Kosten: siehe internes Dokument, nicht im Repo.

Kernaussagen:

- **A** löst alle Varianten mit einem Produkt und hält Kontodaten in der eigenen Hosting-Umgebung, kostet aber laufend Betriebszeit, die A-02 knapp macht.
- **B** spart Betrieb, fügt aber einen Unterauftragsbearbeiter mit eigenen Regionsausnahmen hinzu und deckt On-Prem/offline nicht ab. Eine Schweizer Region ist nicht bei allen Anbietern verfügbar [Q7].
- **C** entspricht dem Kundenwunsch «Firmenkonto», verlagert aber die Multi-Issuer-Komplexität ins Gateway, also an die sicherheitskritischste Stelle, und lässt Kunden ohne IdP aussen vor. Das Threat Model (9.1 Nr. 3) schliesst einen mandantengelieferten Issuer im MVP aus.
- **D** ist ausgeschlossen.

## Entscheid

### Empfehlung zur Produktwahl (Entscheid des Inhabers ausstehend)

1. **Ein Issuer pro Bereitstellung.** Das Gateway vertraut je Instanz genau einem, statisch konfigurierten Issuer. Es enthält keine Multi-Issuer-Logik im MVP. Das hält die sicherheitskritische Validierung klein und entspricht Threat Model 9.1 Nr. 3.
2. **SaaS (`shared`):** Dieser Issuer ist ein von LeLu betriebener IdP, **Option A mit Keycloak** in der Hosting-Umgebung nach ADR-004. Kunden-IdPs werden dort pro Mandant als Broker-Verbindung angebunden. So erhält der Kunde die Anmeldung mit Firmenkonto (Nutzen von C), ohne dass das Gateway mehrere Issuer kennt. Kunden ohne IdP erhalten lokale Konten mit Pflicht-MFA im IdP.
3. **Ausweichoption für SaaS: Option B** mit Schweizer Region, falls der Inhaber den Betrieb eines eigenen IdP nicht tragen will. Voraussetzung: Region Schweiz vertraglich zugesichert, Unterauftragsbearbeiter dokumentiert (§09), `acr`/`amr` für MFA lieferbar. Das Gateway bleibt unverändert (Regel 1).
4. **`dedicated`:** wie SaaS oder, auf Kundenwunsch, der Kunden-IdP direkt als einziger Issuer dieser Instanz.
5. **On-Prem und offline:** Issuer ist der Kunden-IdP im Kundennetz. Für Kunden ohne geeigneten IdP liefert LeLu dasselbe OSS-Produkt im Bundle mit (Lizenzklasse A). Abhängigkeit zu ADR-008.
6. **Demo D1:** lokaler Demo-Administrator als ausdrücklich befristete Ausnahme (W1). Die Demo-Anmeldung ist ein austauschbarer Adapter hinter `IdentityPort` und wird vor jedem Pilot entfernt.

Begründung gegen die Alternativen als Hauptweg: B allein deckt On-Prem/offline nicht ab und erfordert für die Schweizer Region eine Anbieterwahl mit Einschränkungen; C allein schliesst Kunden ohne IdP aus und verlagert Komplexität ins Gateway; D ist ausgeschlossen.

### Anbieterunabhängiger Anforderungskatalog an die OIDC-Anbindung (verbindlich)

Gilt für jede Produktwahl. Die Regeln konkretisieren Threat Model 9.1 und 9.3 sowie MK-01 bis MK-26; bei Abweichung gilt die strengere Regel.

**Protokoll und Client**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-01 | Authorization Code Flow mit PKCE `S256`. Kein Implicit, kein Hybrid, kein Resource Owner Password Grant (RFC 9700 [Q8]). | T-SEC-15 |
| SEC-IDP-02 | BFF-Muster: Der OIDC-Client läuft ausschliesslich im Gateway als vertraulicher Client (RFC 10017 empfiehlt BFF für geschäftliche Anwendungen mit Personendaten [Q9]). Keine zweite Server-Laufzeit hält Tokens (W2). | Review, Architekturregel |
| SEC-IDP-03 | Client-Authentisierung am Token-Endpunkt bevorzugt mit `private_key_jwt`; sonst Client-Secret. Schlüssel bzw. Secret nur im Secret Store (ADR-007, DI-65). | Konfigurationsreview |
| SEC-IDP-04 | `state` und `nonce` je Versuch zufällig, an die Vor-Login-Session gebunden, einmalig. Redirect-URI exakt registriert; nach dem Login nur relative, serverseitig geprüfte Ziele. | T-SEC-15 |
| SEC-IDP-05 | Liefert der IdP den `iss`-Parameter in der Authorization Response, wird er geprüft (RFC 9207). Pflicht, sobald eine Instanz mehr als einen Issuer kennt [Q8]. | T-SEC-15 |
| SEC-IDP-06 | Scopes minimal: `openid`. Weitere Claims (Name, E-Mail) nur nach Entscheid in Offene Punkte Nr. 4 und nur zur Anzeige. | Review |

**Token-Validierung**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-10 | Issuer aus statischer Betreiberkonfiguration; `iss` exakt gleich. Discovery und JWKS nur über TLS von diesem Issuer. Kein vom Client oder Mandanten gelieferter Issuer (SSRF). | T06, T-SEC-15 |
| SEC-IDP-11 | Signatur mit Algorithmus-Allowlist (asymmetrisch, z. B. RS256, ES256). `none` und HMAC-Verfahren abgelehnt. Unbekannter `kid` löst höchstens eine ratenbegrenzte JWKS-Aktualisierung aus. | T-SEC-15 |
| SEC-IDP-12 | `aud` enthält die eigene Client-ID, bei mehreren Audiences zusätzlich `azp`. `exp`, `iat`, `nbf` mit Toleranz von höchstens 60 s (Vorschlag Threat Model). `nonce` gleich dem gespeicherten Wert. | T06 |
| SEC-IDP-13 | IdP-Tokens werden nach dem Callback verworfen. Kein Speichern von ID-, Access- oder Refresh-Token; die Gateway-Session hat eine eigene Laufzeit. | T08 (Canary), Review |
| SEC-IDP-14 | Access-Tokens des IdP werden auf `/v1/*` und `/api/v1/*` nicht als Bearer angenommen (Threat Model E-02 a). | T06 |

**Identität und Mandant**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-20 | Identität ist allein das Paar (`iss`, `sub`) in `identities`. E-Mail, Name, UPN sind nie Schlüssel. | T-SEC-27 |
| SEC-IDP-21 | Tenant und Rollen stammen ausschliesslich aus aktiven `memberships` (MK-01, MK-05). Organisations-, Gruppen- oder Rollen-Claims des IdP begründen keine Mitgliedschaft und keine Berechtigung. | MK-T08 |
| SEC-IDP-22 | Kein Client-Header, Pfad, Query- oder Body-Feld bestimmt den Mandanten (MK-02, MK-03). Auswahl bei mehreren Mitgliedschaften nur über `PUT /api/v1/me/tenant` mit serverseitiger Prüfung (MK-20 bis MK-26). | MK-T01 bis MK-T04, MK-T18 bis MK-T23 |
| SEC-IDP-23 | Mitgliedschaft entsteht nur durch Einlösen einer einmaligen, kurzlebigen Einladung in einer authentisierten Session (Threat Model 9.1 Nr. 9). | T-SEC-27 |
| SEC-IDP-24 | Bei Brokering: kein automatisches Verknüpfen von Konten über die E-Mail-Adresse; jede Broker-Verbindung ist einer Organisation bzw. einem Mandanten fest zugeordnet; Selbstregistrierung im IdP aus. | IdP-Konfigurationstest (IAM-04) |

**MFA für Admin-Rollen**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-30 | Admin-Rollen sind Tenant owner, Policy admin, Freigeber, Auditor und Platform operator (Rollenmatrix Threat Model 9.4). Ihre Rechte wirken nur in einer Session mit MFA-Nachweis. | T06 Rollenmatrix |
| SEC-IDP-31 | MFA-Nachweis: konfigurierter `acr`-Wert oder `amr` mit einem zugelassenen Wert (z. B. `mfa`, `hwk`, `otp` nach RFC 8176 [Q10]). Die zulässigen Werte stehen in der Betreiberkonfiguration je Issuer. Fehlt der Nachweis, erhält die Session keine Admin-Rechte (403 mit Hinweis auf erneute Anmeldung), nie stilles Herabstufen ohne Meldung. | T-SEC-15 |
| SEC-IDP-32 | Step-up für Freigaben und andere kritische Mutationen: frische Anmeldung über `max_age` bzw. `prompt=login` und Prüfung von `auth_time` (Vorschlag 15 min, Threat Model 9.3). | T-SEC-18 |
| SEC-IDP-33 | Bei Brokering gilt der MFA-Nachweis des Brokers. Ob der Broker die MFA des Kunden-IdP übernimmt oder selbst einen zweiten Faktor verlangt, ist Offener Punkt Nr. 3. | IAM-04 |

**Session, Browser, Servicekonten**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-40 | Opake Session-ID (mindestens 128 Bit) im Cookie `__Host-`, `Secure`, `HttpOnly`, `SameSite=Lax` bzw. `Strict` für die Verwaltung; Session-Datensatz serverseitig (Threat Model 9.3, E-09). Keine Tokens in `localStorage`, `sessionStorage`, IndexedDB oder URL. | T-SEC-11, T-SEC-15 |
| SEC-IDP-41 | CSRF: an die Session gebundenes Token in eigenem Header plus Prüfung von `Origin`/`Sec-Fetch-Site` bei jeder zustandsändernden Anfrage. | T-SEC-15 |
| SEC-IDP-42 | Session-ID wird bei Login, Mandantenwechsel und Rollenwechsel erneuert; Idle- und absolute Laufzeit (Vorschlag 30 min / 8 h). Tenant owner kann alle Sessions einer Identität sofort beenden. | MK-T21, T-SEC-27 |
| SEC-IDP-43 | Bearer und Cookie in derselben Anfrage ergeben 401 (MK-06). | MK-T07 |
| SEC-IDP-44 | Servicekonten nutzen ausschliesslich Gateway-API-Schlüssel nach §04 (256 Bit, Präfix plus HMAC-Digest mit Pepper, einmalige Anzeige, Rotation, sofortiger Widerruf). Kein OIDC-Client-Credentials-Fluss im MVP. | T06, INV-27 |
| SEC-IDP-45 | Unterstützt der IdP OIDC Back-Channel Logout 1.0 [Q11], beendet das Gateway auf das Logout-Token hin die Sessions der Identität (Soll, schliesst GAP-SEC-17 teilweise). | IAM-06 |

**Ausfall, Logging, Netz**

| ID | Regel | Nachweis |
|---|---|---|
| SEC-IDP-50 | Discovery, JWKS oder Token-Endpunkt nicht erreichbar oder Zeitüberschreitung: Login scheitert mit verständlicher Fehlerseite (503-Fall). Kein Rückgriff auf lokale Passwörter, keine Notfall-Anmeldung im Kundenpfad. | IAM-05 |
| SEC-IDP-51 | JWKS werden mit begrenzter Lebensdauer im Prozess gehalten (erlaubter Zustand nach Architekturvalidierung). Abgelaufener Cache und unerreichbarer IdP: keine Validierung, kein Login. | IAM-05 |
| SEC-IDP-52 | Bestehende Gateway-Sessions laufen während eines IdP-Ausfalls bis zu ihrer Idle- bzw. absoluten Laufzeit weiter; API-Schlüssel sind nicht betroffen. Eine Deaktivierung im IdP wirkt in dieser Zeit nicht (Restrisiko, siehe Konsequenzen). | IAM-05 |
| SEC-IDP-53 | Keine Tokens, Codes, `state`, Cookies oder Claims-Rohwerte in Logs, Traces und Fehlern; erlaubt sind Ergebniscodes und pseudonymer `actor_ref`. | T08 |
| SEC-IDP-54 | IdP-Hosts stehen einzeln in der Egress-Allowlist (Threat Model Abschnitt 10). | Netzwerktest |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| OIDC-Negativmatrix gegen Test-IdP | `alg=none`, HMAC, falscher `iss`/`aud`/`nonce`/`state`, abgelaufen, fehlendes PKCE: alle abgelehnt | Security Engineer | IAM-02 | offen |
| Mandanten-Negativfälle | MK-T01 bis MK-T08, MK-T18 bis MK-T23 grün | QA/Test Engineer | IAM-01, DB-01 | offen |
| MFA-Durchsetzung | Session ohne MFA-Nachweis erhält keine Admin-Rechte; Freigabe ohne frische Anmeldung abgelehnt | Security Engineer | IAM-03 | offen |
| Brokering-Konfiguration | kein Konto-Verknüpfen über E-Mail; Broker-Verbindung von Mandant A erzeugt keine Mitgliedschaft in B | Security Engineer | IAM-04 | offen |
| IdP-Ausfall | IdP gestoppt: Login 503, keine Anmeldung auf anderem Weg, API-Schlüssel funktionieren, kein Egress-Unterschied | QA/Test Engineer | IAM-05 | offen |
| Browser-Speicher | Playwright findet nach Login keine Tokens in Storage, Cache, URL (T-SEC-11) | QA/Test Engineer | IAM-02 | offen |
| Offline-Betrieb | On-Prem mit Kunden-IdP im Kundennetz ohne Internet: Login funktioniert (T15) | DevOps/Platform Engineer | ADR-008 | offen |

Neubeurteilung, wenn: der gewählte IdP `acr`/`amr` nicht liefern kann; Discovery mehr als 30 % Kunden ohne eigenen IdP zeigt (dann gewinnt der lokale Kontenbetrieb an Gewicht) oder fast nur Kunden mit IdP (dann Option C neu prüfen); der Betrieb von Option A die Patch-Frist für kritische Lücken nicht einhält.

## Konsequenzen

**Positiv:** Das Gateway spricht nur Standard-OIDC gegen einen Issuer; Produktwechsel ändern Konfiguration, nicht Code. Ein Code-Pfad für SaaS, dedizierte Instanz und On-Prem. Kein Token verlässt den Server. Der IdP sieht nie Prompt- oder Antwortinhalte.

**Negativ und Restrisiken:**

- Option A bringt einen weiteren sicherheitskritischen Dienst in den Betrieb (Updates, Härtung, Backup, Hochverfügbarkeit). Ein kompromittierter IdP kann beliebige Identitäten ausstellen; der Schaden bleibt durch Mitgliedschaftsprüfung (SEC-IDP-21, SEC-IDP-23) auf eingeladene Identitäten begrenzt, nicht ausgeschlossen.
- IdP-Ausfall verhindert neue Anmeldungen für alle Mandanten der Instanz (RISK-SEC-06, Verfügbarkeitsziel §08 99.5 %). Hochverfügbarkeit des IdP ist Teil von ADR-004.
- Fenster bis Session-Ablauf nach Deaktivierung im IdP, falls kein Back-Channel Logout (GAP-SEC-17, RISK-SEC-26).
- MFA ist nur so stark wie die Konfiguration des ausstellenden IdP; bei Brokering zusätzlich abhängig von Offener Punkt Nr. 3 (GAP-SEC-10).
- Wer den IdP eines Mandanten kontrolliert, kann sich zweite Identitäten verschaffen (Threat Model 9.5 Nr. 9); das Vier-Augen-Prinzip belegt zwei Identitäten, nicht zwei Personen.

**Folgearbeiten:** OIDC-Adapter unter `gateway.adapters.oidc` hinter `IdentityPort` (Architekturvalidierung); IdP-Konfiguration als Code mit Review; Runbooks «IdP-Ausfall», «Signaturschlüssel des IdP rotiert», «Sessions einer Identität beenden»; Eintrag des IdP-Produkts mit Version und Lizenz in `tech-stack-und-lizenzen.md` nach Entscheid; Unterauftragsbearbeiterliste (§09) bei Option B.

**Auswirkungen auf Sicherheit und Datenschutz:**

| Thema | Folge |
|---|---|
| Datenstandort des IdP | A: im Hosting nach ADR-004 (Ziel Schweiz). B: Region des Anbieters mit dessen dokumentierten Ausnahmen [Q5][Q6]; Auslandbekanntgabe nach DSG Art. 16 ff. prüfen, rechtliche Prüfung erforderlich. C bzw. On-Prem: beim Kunden. |
| Übertragene Identitätsattribute | An das Gateway nur `iss`, `sub`, `acr`/`amr`, `auth_time` (SEC-IDP-06). Gespeichert nur `identities(oidc_issuer, oidc_subject, status)`. Anzeigename/E-Mail nur nach Offener Punkt Nr. 4. |
| Daten beim IdP | Konten, Faktoren, Anmeldeprotokolle mit IP und Zeitstempel (DI-101): personenbezogen. Aufbewahrung und Zugriff je Option im AV-Vertrag bzw. Betriebskonzept festlegen. |
| Neue Vertrauensgrenze | TB-02 Identity Provider (Threat Model). Bei Brokering zusätzlich Kunden-IdP → Broker. |
| Egress | Gateway → IdP (Token-Endpunkt, JWKS); Broker → Kunden-IdPs. Keine Inhalte. |
| Fail closed | Ohne erfolgreiche Validierung keine Session, kein `TenantContext`, kein Zugriff (MK-08 bis MK-10). |

**Betriebsfolgen je Variante:**

| Variante | IdP | Betrieb durch | Besonderheit |
|---|---|---|---|
| SaaS `shared` | LeLu-IdP (A) oder Cloud-IdP mit CH-Region (B); Kunden-IdP per Brokering | LeLu bzw. Anbieter | IdP-HA, Backup und Restore mit Abgleich nach RISK-SEC-25 |
| `dedicated` | wie SaaS oder Kunden-IdP direkt | LeLu | eigener Issuer je Instanz möglich |
| On-Prem | Kunden-IdP oder mitgeliefertes OSS-Produkt | Kunde | Kunde verantwortet MFA-Konfiguration; LeLu liefert Prüfliste SEC-IDP-30 bis -33 |
| Offline | IdP im Kundennetz | Kunde | B ausgeschlossen; T15 inklusive Login |

### Widersprüche zu vorhandenen Dokumenten

| Nr. | Widerspruch | Behandlung |
|---|---|---|
| W1 | Charter §13 Demo D1: «Lokaler Demo-Administrator (Passwort aus Konfiguration …)» gegenüber Master v0.2 §02 «keine selbst entwickelte Passwortauthentisierung» | Befristete Ausnahme nur für das Demo mit synthetischen Daten, nicht produktiv deployt. Umsetzung als eigener Adapter hinter `IdentityPort`, Session- und CSRF-Regeln SEC-IDP-40 bis -43 gelten auch dort. Entfernung vor Pilot (IAM-07). |
| W2 | Master v0.2 §02 «z. B. Next.js» gegenüber Charter H5 (Vite-SPA + BFF) | SEC-IDP-02 verlangt den OIDC-Client im Gateway. Next.js wäre nur ohne eigene Authentisierung und ohne Tokens verträglich; damit entfällt sein Hauptvorteil. Entscheid im ADR-009-Kandidaten; Architekturvalidierung (AE-08) und Lieferkettensicht (D-STK-10) stützen H5. |
| W3 | Architekturvalidierung H5 Auflage 1: Cookie nur auf `/bff/*`, Bearer nur auf `/v1/*` und `/api/v1/*`. Dagegen zeigt `mandantenkontext-token-bis-datenbank.md` Pfad B `GET /api/v1/policies` mit Sitzungs-Cookie, und Threat Model 9.3 nennt Routen, die Cookie und Bearer annehmen | Unabhängig davon gilt MK-06/SEC-IDP-43. Empfehlung: eine Authentisierungsart je Routenfamilie (Auflage 1), Pfad B entsprechend auf `/bff/*` anpassen. Entscheid im ADR-009-Kandidaten. |
| W4 | `bereitstellungsvarianten.md`: «ein IdP-Mandant bzw. eine Verbindung je Kunde» und Kunden-IdP per Föderation; Threat Model 9.1 Nr. 3: kein mandantengelieferter Issuer im MVP | Aufgelöst durch Empfehlung Regel 1: Föderation pro Mandant am Broker, Gateway mit einem Issuer. Nr. 10 des Threat Model (mehrere Issuer) bleibt Ausbaustufe. |
| W5 | Master v0.2 T06 prüft «JWT issuer/audience/expiry» für die API; Servicekonten nutzen aber API-Schlüssel ohne JWT | Wie Threat Model E-02: JWT-Prüfungen aus T06 gelten dem Login-Callback; für die API gelten Schlüsselprüfungen. |

### Verträglichkeit mit ADR-001 und ADR-004

Beide ADRs entstehen parallel; die Aussagen beruhen auf Master v0.2 §02 und den Hinweisen zum Arbeitspaket. Weicht der endgültige Text ab, wird dieser Abschnitt nachgezogen.

- **ADR-001 (modularer Monolith):** verträglich. Login, Callback und Logout sind Teil der Rolle `control` im selben Image; kein eigener Auth-Dienst im Gateway. Der IdP ist ein externer Dienst, kein Modul des Monolithen.
- **ADR-004 (Hosting und Verträge):** verträglich unter Bedingungen. Option A läuft in derselben Hosting-Umgebung und erbt deren Region; Hochverfügbarkeit und Backup des IdP gehören in die Hosting-Planung. Option B ist ein zusätzlicher Unterauftragsbearbeiter, der in die Regions- und Unterauftragsbearbeiterliste gehört. Kein automatischer Regionswechsel, analog §02 Schritt 6.

## Quellen

Abrufdatum aller Quellen: 14.12.2026.

1. [Q1] Keycloak, Repository mit Lizenzangabe Apache-2.0: https://github.com/keycloak/keycloak
2. [Q2] Keycloak, Projektseite (Open Source, OIDC/OAuth 2.0/SAML 2.0, CNCF incubation project, Brokering, LDAP/AD): https://www.keycloak.org/
3. [Q3] Keycloak Server Administration Guide, Version 26.8.2 (OTP, WebAuthn, Passkeys, ACR-to-LoA-Mapping, Step-up, Organisationen, Identity Brokering, LDAP/AD): https://www.keycloak.org/docs/latest/server_admin/index.html
4. [Q4] Zitadel, Wechsel von Apache 2.0 zu AGPL-3.0 ab v3: https://zitadel.com/blog/apache-to-agpl
5. [Q5] Zitadel Cloud, Datenregionen (USA, EU, Schweiz, Australien auf Google Cloud; Transit kann Region verlassen): https://help.zitadel.com/where-is-zitadel-cloud-data-stored
6. [Q6] Microsoft Entra ID, Datenspeicherung für europäische Kunden (EU Data Residency/Boundary, Ausnahmen): https://learn.microsoft.com/en-us/entra/fundamentals/data-storage-eu
7. [Q7] Auth0, Public Cloud Service Endpoints (Regionen us, au, ca, eu, jp, uk): https://auth0.com/docs/troubleshoot/customer-support/operational-policies/public-cloud-service-endpoints
8. [Q8] RFC 9700, Best Current Practice for OAuth 2.0 Security, Januar 2025 (PKCE, kein Implicit Grant, Mix-up-Abwehr mit RFC 9207): https://www.rfc-editor.org/rfc/rfc9700.html
9. [Q9] RFC 10017 (vormals draft-ietf-oauth-browser-based-apps), OAuth 2.0 for Browser-Based Applications, BCP, August 2026, Abschnitt 6.1 Backend for Frontend: https://datatracker.ietf.org/doc/draft-ietf-oauth-browser-based-apps/
10. [Q10] RFC 8176, Authentication Method Reference Values, Juni 2017: https://www.rfc-editor.org/rfc/rfc8176.html
11. [Q11] OpenID Connect Back-Channel Logout 1.0 (Final, Errata-Stand 15.12.2023): https://openid.net/specs/openid-connect-backchannel-1_0.html
12. Brokering-Funktionen und Tarifabhängigkeiten der Cloud-IdPs im Einzelnen: UNVERIFIZIERT (Modellwissen).
13. Betriebsaufwand von Keycloak (Update-Takt, Datenbankmigrationen bei Upgrades): UNVERIFIZIERT (Modellwissen); im Spike IAM-04 erheben.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | IdP für SaaS | (a) Option A, selbst betriebenes OSS-Produkt (Keycloak) im CH-Hosting; (b) Option B, Cloud-IdP mit vertraglich zugesicherter Schweizer Region; (c) Option C allein, nur Kunden-IdPs | (a); (b) als Ausweichoption, falls kein Betriebsaufwand für einen eigenen IdP getragen werden soll. Kosten: siehe internes Dokument, nicht im Repo |
| 2 | Föderation mit Kunden-IdPs | (a) Brokering am LeLu-IdP pro Mandant; (b) mehrere Issuer direkt im Gateway | (a) im MVP; (b) frühestens nach Pilot mit eigenem ADR |
| 3 | MFA bei Brokering | (a) Broker verlangt immer eigenen zweiten Faktor für Admin-Rollen; (b) Broker übernimmt MFA-Nachweis des Kunden-IdP, wenn dieser `amr`/`acr` liefert; (c) nur Konfigurationsauflage an den Kunden | (b) mit Rückfall auf (a), wenn kein Nachweis kommt; (c) genügt nicht für GAP-SEC-10 |
| 4 | Anzeigedaten von Personen | (a) nur technische Kennung; (b) Anzeigename aus Einladung; (c) Name und E-Mail aus IdP-Claims | (b): kein zusätzlicher Claim nötig, Mandant pflegt Namen selbst (Datenmodell Offener Punkt 2) |
| 5 | Authentisierung der Plattformbetreiber | (a) eigener Realm/Issuer mit hardwaregebundenem Faktor, ohne Brokering; (b) Kommandozeile nur im Betriebsnetz | (a) für Verwaltung, (b) für Notfall; im Paket «Ersteinrichtung und Notfallzugang» festlegen |
| 6 | Demo D1 mit lokalem Passwort (W1) | (a) Ausnahme befristet bis vor Pilot; (b) Demo bereits mit Test-IdP | (a), weil der Demo-Termin keinen IdP-Betrieb zulässt; Entfernung als Pilot-Gate |

## Auswirkungen auf das Backlog

Ticketnummern sind Vorschläge; der Integrator vergibt sie endgültig.

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| IAM-02 | OIDC-RP-Adapter im Gateway nach SEC-IDP-01 bis -14 gegen Test-IdP | IAM-01, ADR-009-Kandidat | OIDC-Negativmatrix (T-SEC-15) und Browser-Speicher-Test grün |
| IAM-03 | MFA- und Step-up-Durchsetzung über `acr`/`amr`, `auth_time` | IAM-02 | Admin-Rechte nur mit Nachweis, Freigabe nur mit frischer Anmeldung |
| IAM-04 | IdP-Einrichtung als Code nach Entscheid Nr. 1 und 2 (Realm, Clients, Broker-Regeln, MFA) inklusive Betriebsaufwand-Spike | Entscheid des Inhabers, ADR-004 | Brokering-Negativtests grün, Konfiguration im Review |
| IAM-05 | Ausfallverhalten: Timeouts, JWKS-Cache, Fehlerseite, Runbook «IdP-Ausfall» | IAM-02 | Ausfalltest grün, Runbook geübt |
| IAM-06 | Back-Channel Logout und «Sessions einer Identität beenden» | IAM-02 | T-SEC-27 grün; GAP-SEC-17 teilweise geschlossen |
| IAM-07 | Entfernung der Demo-Anmeldung (W1) | Pilot-Gate | kein Passwortpfad im Code, Suche in CI schlägt bei Wiedereinführung an |
| DOC | Eintrag IdP-Produkt, Version, Lizenz in `tech-stack-und-lizenzen.md`; W3 in Mandantenkontext-Dokument bereinigen | Entscheid Nr. 1, ADR-009-Kandidat | Review abgeschlossen |
