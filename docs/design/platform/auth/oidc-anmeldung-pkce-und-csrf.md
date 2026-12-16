# OIDC-Anmeldung mit PKCE, Sitzungs-Cookie und CSRF-Schutz

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P01/P02, §02 Stack-Vorschlag, §04 «Auth-Angriff», «Rollen und Rechte», «Auth und Schlüssel», «Audit und Fehler», §05 identities/memberships, §06 Fehlervertrag, §07 User Journey 1 und UX Acceptance, T06, T08; INV-21, INV-26; SEC-IDP-01 bis SEC-IDP-54 (ADR-002); MK-01 bis MK-26; Charter H5 und §13 (Demo D1)

## 1. Zweck, Geltung, Abgrenzung

Dieses Dokument legt den Anmeldeablauf der Weboberfläche fest: OIDC Authorization Code mit PKCE im BFF-Muster, Prüfung von Callback und ID-Token, Sitzungs-Cookie, CSRF-Schutz, Zuordnung zu `identities` und `memberships`, MFA für Administratoren, Fehler- und Logverhalten. Die Regeln konkretisieren ADR-002 (Anforderungskatalog SEC-IDP) und Threat Model 9.1/9.3; bei Abweichung gilt die strengere Regel.

| Nicht hier geregelt | Quelle |
|---|---|
| Wahl des IdP, Brokering, Plattformbetreiber-Anmeldung | `docs/adr/ADR-002-identitaetsprovider.md` |
| Mandantenkontext nach der Anmeldung, `PUT /api/v1/me/tenant` | `mandantenkontext-token-bis-datenbank.md` (MK-…) |
| API-Schlüssel der Servicekonten | `api-schluessel-format-und-speicherung.md` |
| Tabellen und `authn`-Funktionen | `docs/architecture/datenmodell-und-mandantentrennung.md` Abschnitte 5 und 7 |

**Geltung Demo D1 (Charter §13):** D1 hat kein OIDC, sondern einen lokalen Demo-Administrator. Aus diesem Dokument gelten für D1 unverändert: Cookie-Regeln (Abschnitt 7), CSRF-Regeln (Abschnitt 8), Open-Redirect-Schutz (RD-…), Fehler- und Logregeln (FE-…) und die zugehörigen Testfälle. Abschnitte 3 bis 6 und 9 gelten ab MVP.

**Annahme A1 (Routen):** Die Anmelderouten liegen unter `/bff/auth/*`; Sitzungs-Cookies werden nur auf der BFF-Routenfamilie ausgewertet (ADR-002 W3, Architekturvalidierung H5 Auflage 1). Endgültige Pfade setzt der ADR-009-Kandidat; der API-Vertrag trägt sie nach (GAP-API-03).

| Route | Methode | Zweck |
|---|---|---|
| `/bff/auth/login` | GET | Login-Versuch anlegen, Weiterleitung zum IdP; Query `return_to` optional |
| `/bff/auth/callback` | GET | Authorization Response annehmen, Code einlösen, Sitzung setzen |
| `/bff/auth/logout` | POST | Sitzung widerrufen (CSRF-pflichtig) |
| `/bff/session` | GET | Sitzungsstatus, Mitgliedschaften und CSRF-Token für die SPA (`Cache-Control: no-store`) |

## 2. Ablauf

```mermaid
sequenceDiagram
  autonumber
  participant B as Browser (SPA)
  participant G as Gateway (BFF)
  participant DB as PostgreSQL (authn-Funktionen)
  participant I as Identitätsanbieter
  B->>G: GET /bff/auth/login?return_to=/richtlinie
  G->>G: return_to prüfen (RD-01), state, nonce, code_verifier erzeugen
  G->>DB: Login-Versuch speichern (Digest der login_id, TTL 10 min)
  G-->>B: 303 zu IdP authorize, Set-Cookie __Host-gw_login (Lax)
  B->>I: GET authorize (response_type=code, client_id, redirect_uri, scope=openid, state, nonce, code_challenge, S256 [, acr_values, max_age])
  I->>B: Anmeldung, zweiter Faktor nach IdP-Regel
  I-->>B: 303 zu redirect_uri?code, state, iss
  B->>G: GET /bff/auth/callback?code&state&iss mit Cookie __Host-gw_login
  G->>DB: Login-Versuch laden und sofort verbrauchen (CB-02)
  G->>G: state, iss prüfen (CB-03 bis CB-05)
  G->>I: POST token (code, code_verifier, redirect_uri, Client-Authentisierung)
  I-->>G: id_token (+ access_token)
  G->>G: ID-Token prüfen (IT-01 bis IT-12), Tokens verwerfen
  G->>DB: authn.resolve_identity(iss, sub) bzw. redeem_invitation
  G->>DB: authn.create_session(digest, identity, mfa, auth_time, idle, absolut)
  G-->>B: 303 zu return_to, Set-Cookie __Host-gw_session, __Host-gw_login gelöscht
  B->>G: GET /bff/session
  G-->>B: 200 {memberships, active_tenant_id, mfa, csrf_token}
```

Kein Token, Code-Verifier oder Claim erreicht den Browser. Der Browser hält nur zwei Cookies (Login-Versuch, kurzzeitig; Sitzung) und das CSRF-Token im Arbeitsspeicher des Tabs.

## 3. Login-Versuch und Autorisierungsanfrage

| ID | Regel |
|---|---|
| LG-01 | Je Aufruf von `/bff/auth/login` entstehen neu: `login_id` (32 Byte CSPRNG), `state` (32 Byte), `nonce` (32 Byte), `code_verifier` (32 Byte, base64url, 43 Zeichen; RFC 7636 erlaubt 43 bis 128). Alle mit `secrets.token_bytes`. |
| LG-02 | `code_challenge = BASE64URL(SHA-256(ASCII(code_verifier)))`, `code_challenge_method=S256`. `plain` wird nie gesendet. |
| LG-03 | Serverseitig gespeichert unter HMAC-Digest der `login_id`: `state`, `nonce`, `code_verifier`, geprüftes `return_to`, optional Einladungs-Digest, Step-up-Kennzeichen, `created_at`. Lebensdauer 10 Minuten (Vorschlag). Der Browser erhält nur `login_id` im Cookie `__Host-gw_login`. |
| LG-04 | `state` trägt keine Anwendungsdaten (kein `return_to`, kein Mandant). Die Auflage aus RFC 9700 §4.7.1, `state` mit Anwendungsdaten gegen Manipulation zu schützen, greift damit nicht. `state` bleibt einmalig und an den Browser gebunden (CB-02, CB-03; RFC 9700 §2.1). |
| LG-05 | Autorisierungsparameter fest aus Betreiberkonfiguration: `client_id`, eine einzige registrierte `redirect_uri`, `scope=openid` (SEC-IDP-06), `response_type=code`, ohne `response_mode=fragment`. Keine Parameter aus der Anfrage des Browsers ausser dem geprüften `return_to`, das den IdP nie erreicht. |
| LG-06 | Je Browser höchstens ein offener Login-Versuch, weil es nur ein Cookie `__Host-gw_login` gibt: Bringt der Aufruf von `/bff/auth/login` ein solches Cookie mit, wird der zugehörige Versuch serverseitig gelöscht und das Cookie ersetzt. Folge: Bei mehreren Tabs gelingt nur der zuletzt gestartete Login, die übrigen enden mit `abgelaufen`. Je Quelladresse ratenbegrenzt (Wert im Paket «Begrenzung von Anmeldeversuchen»). |
| LG-07 | IdP-Konfigurationsauflagen: PKCE erzwungen (Anfrage ohne `code_challenge` abgelehnt, RFC 9700 §2.1.1 und §4.8.2), Redirect-URI exakt registriert ohne Platzhalter, Code einmalig und kurzlebig, `iss` in der Authorization Response (RFC 9207), Signaturverfahren asymmetrisch. |

**Änderungsvorschlag ÄV-1 (Datenmodell):** Für LG-03 fehlt eine Ablage. Vorschlag: globale Tabelle `app.web_login_flows` (nur `authn`-Funktionen, Digest als Schlüssel, `expires_at`, Bereinigung mit `authn.purge_expired_sessions`). Alternative: verschlüsseltes Cookie (AEAD); dann ist «einmalig» (CB-02) nur mit zusätzlicher serverseitiger Verbrauchsliste erfüllbar. Empfehlung: Tabelle.

## 4. Prüfregeln für den Callback

Die Regeln werden in dieser Reihenfolge geprüft; die erste Verletzung beendet den Vorgang (Abschnitt 10). Vor Bestehen von CB-01 bis CB-06 wird kein Code eingelöst.

| ID | Regel | Fehlerklasse |
|---|---|---|
| CB-01 | Methode GET, Pfad exakt `/bff/auth/callback`; genau je ein Parameter `state` und entweder `code` oder `error`; doppelte Parameter, Längen über 2048 Zeichen oder unbekannte Parameter → Abbruch. Bekannt sind `iss`, `session_state` und, nur zusammen mit `error`, `error_description` und `error_uri` (RFC 6749 §4.1.2.1; Inhalt wird nach CB-05 verworfen). | `invalid_callback` |
| CB-02 | Cookie `__Host-gw_login` vorhanden; Login-Versuch über Digest gefunden, nicht abgelaufen. Er wird in derselben Transaktion gelöscht (einmalig), auch wenn später eine Prüfung scheitert. | `login_expired` |
| CB-03 | `state` gleich dem gespeicherten Wert, Vergleich mit `hmac.compare_digest`. | `state_mismatch` |
| CB-04 | `iss`-Parameter vorhanden und exakt gleich dem konfigurierten Issuer (RFC 9207; Pflicht nach LG-07). Fehlt er, Abbruch, solange der Betreiber den IdP nicht ausdrücklich als «ohne iss» freigegeben hat. | `issuer_mismatch` |
| CB-05 | Liefert der IdP `error`: nur Werte aus RFC 6749 §4.1.2.1 werden als Ergebniscode übernommen, `error_description` und `error_uri` werden verworfen. `access_denied` → Klasse `cancelled`. | `idp_error` / `cancelled` |
| CB-06 | Die `redirect_uri` im Token-Request ist byte-gleich mit der gesendeten; sie stammt aus der Konfiguration, nie aus der Anfrage. | – |
| CB-07 | Token-Request nur an den Token-Endpunkt aus der Discovery des konfigurierten Issuers, über TLS mit Zertifikatsprüfung, ohne Weiterleitungen, Zeitlimit 5 s (Vorschlag), Client-Authentisierung nach SEC-IDP-03. Antwort ausser 200 → Abbruch. | `token_exchange_failed` |
| CB-08 | Die Token-Antwort muss `id_token` enthalten; `token_type` gleich `Bearer` (Gross-/Kleinschreibung ignoriert). | `token_exchange_failed` |

## 5. Prüfregeln für das ID-Token

Umsetzung mit einer etablierten JOSE/OIDC-Bibliothek (INV-26); die Regeln sind die Abnahmekriterien für deren Konfiguration.

| ID | Regel | Quelle |
|---|---|---|
| IT-01 | Kompakte JWS-Serialisierung mit drei Teilen; verschlüsselte Tokens (JWE) im MVP abgelehnt. | Annahme |
| IT-02 | `alg` aus der Allowlist des Issuers (Vorschlag `RS256`, `ES256`, `PS256`); `none` und `HS*` abgelehnt, unabhängig vom Header. | SEC-IDP-11 |
| IT-03 | Signatur gegen den JWKS-Schlüssel mit passendem `kid`, zum `alg` passendem `kty` und `use` gleich `sig` oder nicht gesetzt (`use=enc` abgelehnt). JWKS nur vom `jwks_uri` der Discovery des konfigurierten Issuers. Unbekannter `kid`: höchstens eine JWKS-Aktualisierung je 5 Minuten (Vorschlag), danach Abbruch. `jku`, `x5u`, eingebettete `jwk` im Header werden ignoriert. | SEC-IDP-11, SEC-IDP-51 |
| IT-04 | `iss` exakt gleich dem konfigurierten Issuer (Zeichenkettenvergleich, keine Normalisierung). | OIDC Core 3.1.3.7 Nr. 2 |
| IT-05 | `aud` enthält die eigene `client_id`. Weitere Audiences → Abbruch (keine Liste vertrauenswürdiger Dritter im MVP). Ist `azp` vorhanden, muss er gleich `client_id` sein. | Nr. 3 bis 5 |
| IT-06 | `exp` > jetzt − 60 s. | Nr. 9, SEC-IDP-12 |
| IT-07 | `iat` ≤ jetzt + 60 s und `iat` ≥ jetzt − 10 min (Vorschlag); `nbf`, falls vorhanden, ≤ jetzt + 60 s. | Nr. 10 |
| IT-08 | `nonce` vorhanden und gleich dem gespeicherten Wert (`hmac.compare_digest`). Wiederholung ist durch CB-02 ausgeschlossen. | Nr. 11, RFC 9700 §4.5.3.2 |
| IT-09 | `sub` vorhanden, 1 bis 255 Zeichen (Constraint `identities_subject_ck`). | §05 |
| IT-10 | `auth_time` als Zahl übernehmen, falls vorhanden; Pflicht, wenn `max_age` gesendet wurde (Step-up), sonst Abbruch. Fehlt es ohne Step-up, gilt der Zeitpunkt des Callbacks und die Sitzung zählt nicht als «frisch» für MF-04. | Nr. 13 |
| IT-11 | `acr` und `amr` nur für die MFA-Bewertung nach Abschnitt 9 lesen. Alle übrigen Claims (Name, E-Mail, Gruppen, Organisation) werden nicht ausgewertet und nicht gespeichert. | SEC-IDP-21, DI-26 |
| IT-12 | Nach erfolgreicher Prüfung werden ID-, Access- und gegebenenfalls Refresh-Token verworfen; kein Speichern, keine Weitergabe, kein Log. | SEC-IDP-13 |

## 6. Zuordnung zu Identität, Mitgliedschaft und Sitzung

| ID | Regel |
|---|---|
| ZU-01 | Schlüssel der Identität ist allein (`iss`, `sub`) (SEC-IDP-20). `authn.resolve_identity(iss, sub)` liefert Identität und aktive Mitgliedschaften mit Rollen. |
| ZU-02 | Unbekanntes Paar ohne Einladung im Login-Versuch: keine Identität anlegen, keine Sitzung. Antwort Klasse `no_access`, gleiche Seite wie bei Identität ohne aktive Mitgliedschaft oder mit Status `disabled` (keine Unterscheidung nach aussen). |
| ZU-03 | Mit Einladung (Einladungs-Digest im Login-Versuch, eingetragen von der Einladungsroute): `authn.redeem_invitation(digest, iss, sub)` legt Identität und Mitgliedschaft atomar an (SEC-IDP-23). Ist die Einladung abgelaufen, widerrufen oder eingelöst: Klasse `no_access`. |
| ZU-04 | Sitzungskennung: 32 Byte CSPRNG, base64url (43 Zeichen). In der DB nur HMAC-SHA-256-Digest mit Pepper-Version (`web_sessions.session_digest`). Bei jeder Anmeldung neue Kennung; eine vorhandene alte Sitzung im selben Browser wird widerrufen (Schutz vor Session-Fixation). |
| ZU-05 | `authn.create_session(digest, pepper_version, identity_id, mfa, auth_time, idle=30 min, absolut=8 h)` (Vorschläge aus SEC-IDP-42). `mfa` nach MF-01. |
| ZU-06 | Genau eine aktive Mitgliedschaft: Sitzung wird sofort an diesen Mandanten gebunden; mehrere: ohne Bindung, Auswahl nach MK-20 bis MK-26. Organisations- oder Rollen-Claims haben keine Wirkung (MK-05). |
| ZU-07 | Abmeldung `POST /bff/auth/logout` (CSRF-pflichtig): `authn.revoke_session`, Cookie mit `Max-Age=0` löschen, 204. RP-initiierte Abmeldung beim IdP ist offen (Offene Punkte Nr. 3). |
| ZU-08 | Auditereignisse ohne Inhalt: `session.created` (Mandant nach Bindung), `session.revoked`, `auth.login_failed` mit Fehlerklasse, ohne `sub`, nur `actor_ref` sofern Identität bekannt. Der Demo-Schnitt D1 schreibt sie für den lokalen Demo-Administrator (D1-10); der Auditkatalog (`docs/design/observability/audit-ereignisse.md`, Abschnitt 10) führt sie mit Gründen `replaced`, `logout` und Fehlerklasse `invalid_credentials`. |

## 7. Cookie-Spezifikation

| Merkmal | `__Host-gw_session` | `__Host-gw_login` |
|---|---|---|
| Wert | Sitzungskennung (ZU-04), opak | `login_id` (LG-01), opak |
| `Secure` | ja | ja |
| `HttpOnly` | ja | ja |
| `SameSite` | `Lax` (Vorschlag ÄV-3; bis zum Entscheid für Verwaltung `Strict` nach SEC-IDP-40) | `Lax` (Pflicht: der Callback ist eine seitenübergreifende Top-Level-Navigation vom IdP) |
| `Path` | `/` (vom Präfix verlangt) | `/` |
| `Domain` | nicht gesetzt (vom Präfix verlangt) | nicht gesetzt |
| `Max-Age` | nicht gesetzt (Sitzungs-Cookie); Laufzeit serverseitig | 600 |
| Ausgewertet auf | nur `/bff/*` (A1) | nur `/bff/auth/callback` |

| ID | Regel |
|---|---|
| CK-01 | Kein Token, kein CSRF-Token, keine Sitzungskennung in `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, URL oder `document.cookie`-lesbaren Cookies (INV-26, SEC-IDP-40). ESLint-Verbot der Storage-APIs in `apps/web`. |
| CK-02 | Anfragen mit einem Sitzungs-Cookie, das nicht dem Format (43 Zeichen base64url) entspricht, gelten als nicht authentisiert (401), ohne DB-Abfrage. |
| CK-03 | Bearer-Header und Sitzungs-Cookie zugleich → 401 (MK-06, SEC-IDP-43). |
| CK-04 | Antworten auf `/bff/*` tragen `Cache-Control: no-store`; `Set-Cookie` nie auf zwischenspeicherbaren Antworten. |

**Änderungsvorschlag ÄV-3 (`SameSite=Lax` statt `Strict` für die Verwaltung):** SEC-IDP-40 nennt «`SameSite=Lax` bzw. `Strict` für die Verwaltung». Dieses Dokument schlägt `Lax` für das einzige Sitzungs-Cookie vor; bis zum Entscheid (Offene Punkte Nr. 2) gilt nach Abschnitt 1 die strengere Regel aus SEC-IDP-40. Begründung: Mit `Strict` sendet der Browser das Cookie nach der Weiterleitungskette vom IdP und beim Öffnen eines Links aus E-Mail oder Chat nicht mit; die Oberfläche erschiene abgemeldet. RFC 10017 §6.1.3.2 empfiehlt `Strict`, verlangt es aber nicht. `Lax` sendet das Cookie nicht bei seitenübergreifenden POST-, PUT-, PATCH- und DELETE-Anfragen; der eigentliche CSRF-Schutz ist Abschnitt 8. `Strict` für die Verwaltung bleibt Option (Offene Punkte Nr. 2).

**Hinweis Präfix `__Host-Http-`:** Neuere Browser kennen das Präfix `__Host-Http-`, das zusätzlich `HttpOnly` erzwingt und das Setzen aus JavaScript verhindert; RFC 10017 §6.1.3.2 nennt es. Weil der Name mit `__Host-` beginnt, setzen ältere Browser zumindest die `__Host-`-Regeln durch. Die Browserunterstützung ist uneinheitlich (Quelle 7). Der API-Vertrag nennt `__Host-gw_session`; ein Wechsel ist Offene Punkte Nr. 1.

## 8. CSRF-Schutz

**Gewähltes Verfahren:** sitzungsgebundenes Synchronizer-Token im eigenen Header `X-CSRF-Token`, kombiniert mit Fetch-Metadata- und Origin-Prüfung. Begründung: OWASP nennt das serverseitig erzeugte, an die Sitzung gebundene Token und Fetch Metadata als Hauptverfahren, `SameSite` nur als Zusatz (Quelle 4). Der eigene Header erzwingt bei seitenübergreifenden Anfragen einen CORS-Preflight, den das Gateway nicht freigibt (RFC 10017 §6.1.3.3.2). Ein Double-Submit-Cookie entfällt, weil der Server die Sitzung ohnehin kennt und so kein zusätzliches, aus JavaScript lesbares Cookie entsteht.

| ID | Regel |
|---|---|
| CS-01 | Zustandsändernd sind alle Methoden ausser GET, HEAD, OPTIONS. GET verändert nie Zustand, auch nicht `/bff/auth/logout`. |
| CS-02 | Token: `csrf = BASE64URL(HMAC-SHA-256(K_csrf, "csrf-v1" ‖ session_id_digest))`. `K_csrf` liegt im Secret Store (DI-65). Kein eigener Speicher nötig; neue Sitzungskennung (Login, Mandantenwechsel MK-23) ergibt ein neues Token. |
| CS-03 | Ausgabe nur über `GET /bff/session` (JSON, `no-store`). Die SPA hält das Token im Arbeitsspeicher (DI-91) und lädt es nach Reload neu. Kein Token in HTML, URL oder Cookie. |
| CS-04 | Prüfung bei jeder zustandsändernden Anfrage mit Sitzungs-Cookie, vor jeder Fachlogik: Header vorhanden, genau einmal, konstantzeitlich gleich dem berechneten Wert. |
| CS-05 | Zusätzlich: `Sec-Fetch-Site` vorhanden → nur `same-origin` zulässig. Fehlt der Header → `Origin` muss exakt der konfigurierten Origin entsprechen (`null` nie zulässig). Fehlen beide → Ablehnung. |
| CS-06 | `Content-Type: application/json` für alle zustandsändernden Anfragen mit Body; andere Typen → 415 (verhindert einfache Formular-POSTs zusätzlich). |
| CS-07 | CORS: keine `Access-Control-Allow-Origin`-Antwort auf `/bff/*`, `/api/v1/*`, `/v1/*` für Browser-Origins; kein `Access-Control-Allow-Credentials`. |
| CS-08 | Verletzung von CS-04 bis CS-05 → 403 `FORBIDDEN`, `details.reason: CSRF_CHECK_FAILED` (wie `docs/design/api/privacy-preview.md` und UX-Fehlerfall F06; im API-Vertrag noch nicht geführt, GAP-API-03). Ereignis zählt in die Anomalieerkennung, ohne Header-Werte. |
| CS-09 | Login-CSRF (Anmelden des Opfers mit fremdem Konto) wird durch CB-02/CB-03 abgewehrt: Ein Callback ohne passenden, im selben Browser angelegten Login-Versuch wird verworfen. |

## 9. MFA für Administratoren

| ID | Regel |
|---|---|
| MF-01 | `mfa = true`, wenn `acr` einem für den Issuer konfigurierten Wert entspricht **oder** `amr` mindestens einen konfigurierten Wert enthält (Vorschlag: `mfa`, `hwk`, `otp`, `swk`, `sc` nach RFC 8176). `amr = ["pwd"]` allein ergibt `false`. Werte je Issuer in der Betreiberkonfiguration (SEC-IDP-31). |
| MF-02 | Rollen `tenant_owner`, `policy_admin` (einschliesslich Freigaberecht, GAP-DATA-02), `auditor` und die Plattformrolle wirken nur in Sitzungen mit `mfa = true` (SEC-IDP-30). Geprüft in der Autorisierungsschicht je Anfrage aus `authn.resolve_session` (Feld `mfa`), nicht in der Oberfläche. |
| MF-03 | Fehlt der Nachweis: Die Sitzung wird angelegt; Rechte der Rolle `member` gelten. Admin-Endpunkte antworten 403 `FORBIDDEN`, `details.reason: MFA_REQUIRED`. Die Oberfläche zeigt: «Für diese Aktion ist eine Anmeldung mit zweitem Faktor nötig. Melden Sie sich erneut an.» mit Schaltfläche, die `/bff/auth/login` mit `acr_values` (konfigurierter Wert) aufruft. Kein stilles Herabstufen ohne Meldung. |
| MF-04 | Step-up für Freigabe von Richtlinien und für Schlüsselverwaltung: `auth_time` der Sitzung höchstens 15 min alt (SEC-IDP-32); sonst 403 `details.reason: REAUTHENTICATION_REQUIRED`, erneuter Login mit `max_age=900`. |
| MF-05 | `acr_values` ist für den IdP nur ein Wunsch (OIDC Core). Massgeblich ist allein der geprüfte Claim im ID-Token nach MF-01. |
| MF-06 | Kann der IdP weder `acr` noch `amr` liefern, ist er für Mandanten mit Admin-Rollen nicht zulässig (Bedingung aus ADR-002, GAP-SEC-10). |

**Änderungsvorschlag ÄV-2 (Datenmodell):** `authn.resolve_session` liefert `authenticated_at` nicht. MF-04 braucht es. Vorschlag: Rückgabespalte `authenticated_at` ergänzen (deckt sich mit MK-Dokument ÄV-4).

## 10. Fehlerverhalten, Logging, Open-Redirect-Schutz

| ID | Regel |
|---|---|
| FE-01 | Callback-Fehler: 303 zu `/anmeldung/fehler?grund=<klasse>`; `<klasse>` aus der festen Liste `abgebrochen`, `abgelaufen`, `kein_zugang`, `technisch`. Zuordnung: CB-02 → `abgelaufen`; CB-05 mit `access_denied` → `abgebrochen`; ZU-02, ZU-03 → `kein_zugang`; alle übrigen Fehler (CB-01, CB-03, CB-04, CB-05 mit anderem Wert, CB-06 bis CB-08, IT-01 bis IT-12) → `technisch`. Die Seite zeigt Request-ID, nie den verletzten Prüfschritt. |
| FE-02 | Texte nach Hausstil, Beispiel `abgelaufen`: «Die Anmeldung hat zu lange gedauert. Starten Sie die Anmeldung erneut.» `kein_zugang`: «Für dieses Konto besteht kein Zugang. Wenden Sie sich an die Administration Ihrer Organisation.» |
| FE-03 | IdP, Discovery, JWKS oder Token-Endpunkt nicht erreichbar: Klasse `technisch`; abweichend von FE-01 antworten Login bzw. Callback direkt mit Status 503 und der Fehlerseite, ohne Weiterleitung, weil `grund=technisch` allein den Ausfall nicht von einem Prüfungsfehler unterscheidet. Kein lokaler Rückfall (SEC-IDP-50). |
| FE-04 | Nicht geloggt (SEC-IDP-53): `code`, `state`, `nonce`, `code_verifier`, Token, Cookie-Werte, CSRF-Token, Claims, `sub`, `error_description`, Query-Strings der Routen `/bff/auth/*` und der Einladungsroute. Zugriffslogs führen dort nur den Pfad. |
| FE-05 | Geloggt werden: Request-ID, Ergebniscode (`oidc.state_mismatch`, `oidc.aud_mismatch`, …), Issuer-Kennung aus der Konfiguration, Dauer, `actor_ref` sofern bekannt. Ausnahmen aus der JOSE-Bibliothek werden auf Ergebniscodes abgebildet; ihr Text wird nicht geloggt. |
| RD-01 | `return_to` ist nur gültig, wenn es (a) höchstens 256 Zeichen hat, (b) dem Muster `/(?:[A-Za-z0-9_~-]+/?)*` vollständig entspricht (kein `//`, kein `\`, kein `%`, kein `.`, keine Steuerzeichen, kein Schema) und (c) mit einem Präfix aus der Allowlist der Oberflächenrouten beginnt (nicht `/bff`, `/api`, `/v1`, `/health`). Sonst gilt `/`, ohne Fehlermeldung. |
| RD-02 | `return_to` wird beim Login geprüft, im Login-Versuch gespeichert und nach dem Callback aus dem Speicher gelesen, nie aus Callback-Parametern. Die Weiterleitung setzt den Pfad relativ zur eigenen Origin. |
| RD-03 | Nach der Abmeldung leitet die Oberfläche zu einer festen Seite; kein Parameter bestimmt das Ziel. |

Ausgeführte Prüfung von RD-01 (b) und Präfixregel `/bff/` mit `python3 -I` (Standardbibliothek, Wegwerfcode, nicht im Repo), 14.12.2026:

```
Befehl: python3 -I -c "import re; P=re.compile(r'/(?:[A-Za-z0-9_~-]+/?)*'); ..."
Ausgabe je Wert: fullmatch(P) und nicht startswith('/bff/')
(nur Muster: '/bff/auth/login' True, nachgeprüft 14.12.2026)
'/' True | '/richtlinie' True | '/protokoll/filter/' True
'//evil.example' False | '/\\evil.example' False | 'https://evil.example' False
'/%2F%2Fevil.example' False | '/a/../b' False | '/bff/auth/login' False
'/a//b' False | 'javascript:alert(1)' False | '/ok\r\nX: y' False | '' False
```

Befund: Der Pfad `/bff` ohne Schrägstrich besteht das Muster; die Präfixregel (c) muss deshalb als positive Allowlist umgesetzt werden, nicht als Ausschluss von `/bff/`.

PKCE-Prüfvektor RFC 7636 Anhang B, nachgerechnet mit `python3 -I` (hashlib, base64): `code_verifier` `dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk` ergibt `E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM`, Ergebnis `True`. Der Vektor gehört als Unit-Test zu LG-02.

## 11. Testmatrix

Alle Fälle gegen einen Test-IdP mit synthetischen Konten (`*.example.test`) und lokal erzeugten Testschlüsseln. «Kein Cookie» heisst: weder `__Host-gw_session` gesetzt noch Sitzung in der DB.

| ID | Fall | Erwartung | Regel | Spec-Test |
|---|---|---|---|---|
| OL-T01 | Gültiger Ablauf, eine Mitgliedschaft | 303 zu `return_to`, Cookie mit allen Attributen aus Abschnitt 7, Sitzung gebunden | ZU-05, ZU-06 | T06 |
| OL-T02 | ID-Token mit fremdem `iss` | `technisch`, kein Cookie | IT-04 | T06 |
| OL-T03 | `aud` ohne eigene `client_id`; `aud` mit Zusatz-Audience; `azp` fremd | je `technisch`, kein Cookie | IT-05 | T06 |
| OL-T04 | `exp` 61 s in der Vergangenheit; `iat` 11 min alt; `iat` 2 min in der Zukunft | je `technisch` | IT-06, IT-07 | T06 |
| OL-T05 | `alg: none`; `HS256` mit `client_secret` signiert; unbekannter `kid` zweimal in 5 min | je `technisch`; höchstens ein JWKS-Abruf | IT-02, IT-03 | T06 |
| OL-T06 | Signatur verändert (ein Byte) | `technisch` | IT-03 | T06 |
| OL-T07 | `nonce` fehlt oder abweichend | `technisch` | IT-08 | T06 |
| OL-T08 | `state` abweichend; `state` fehlt | `technisch`, Code wird nicht eingelöst (Fake-IdP zählt 0 Token-Requests) | CB-03 | T06 |
| OL-T09 | Callback ohne `__Host-gw_login`; zweiter Callback mit demselben Login-Versuch; Versuch älter als 10 min | `abgelaufen`, kein Token-Request | CB-02, CS-09 | T06 |
| OL-T10 | `iss`-Parameter fremd oder fehlend | `technisch`, kein Token-Request | CB-04 | T06 |
| OL-T11 | Token-Request mit falschem `code_verifier` (Fake-IdP prüft) | IdP lehnt ab → `technisch` | LG-02, CB-07 | T06 |
| OL-T12 | Autorisierungsanfrage enthält `code_challenge_method=S256` und keine Token im Browser (Playwright liest alle Storage-Arten, Cookies, URL-Verlauf) | erfüllt, keine Token-Fragmente | LG-02, CK-01 | T06, T08 |
| OL-T13 | `return_to` je Wert der Liste in Abschnitt 10 plus `/bff` | gültige Werte erhalten, alle anderen ergeben `/` | RD-01, RD-02 | T07 |
| OL-T14 | POST auf Admin-Endpunkt ohne `X-CSRF-Token`; mit Token einer anderen Sitzung; mit Token vor Mandantenwechsel | je 403 `CSRF_CHECK_FAILED`, keine Zustandsänderung | CS-02, CS-04, CS-08 | T06 |
| OL-T15 | Gültiges Token, aber `Sec-Fetch-Site: cross-site`; ohne Fetch-Metadata mit `Origin: null`; ohne beide Header | je 403 | CS-05 | T06 |
| OL-T16 | Formular-POST `text/plain` von fremder Origin | 403 oder 415, keine Zustandsänderung | CS-06, CS-07 | T06 |
| OL-T17 | `GET /bff/auth/logout` | 405, Sitzung bleibt | CS-01 | T06 |
| OL-T18 | Admin mit `amr: ["pwd"]` legt über die Sitzung eine Richtlinie an (Pfad nach A1 und ADR-009-Kandidat; der Vertragspfad `POST /api/v1/policies` ist nach ADR-002 W3 Bearer-Routen vorbehalten) | 403 `MFA_REQUIRED`; Member-Funktionen erreichbar | MF-01 bis MF-03 | T06 |
| OL-T19 | Admin mit `amr: ["pwd","otp"]`, `auth_time` 20 min alt, aktiviert Richtlinie | 403 `REAUTHENTICATION_REQUIRED`; nach Login mit `max_age=900` erfolgreich | MF-04 | T06 |
| OL-T20 | Login-Antwort mit Gruppen-Claim «tenant_owner» für Identität ohne Mitgliedschaft | `kein_zugang`, keine Identität angelegt | ZU-02, IT-11 | T05, T06 |
| OL-T21 | Sitzungs-Cookie vor dem Login gesetzt (Fixation-Versuch), danach Login | neue Kennung, alte widerrufen | ZU-04 | T06 |
| OL-T22 | Canary-Werte in `code`, `state`, `error_description` und Claims; danach Logs, Traces und Audit durchsuchen | kein Canary gefunden | FE-04, FE-05 | T08 |
| OL-T23 | IdP-Token-Endpunkt antwortet nicht | Fehlerseite 503 `technisch`, kein lokaler Rückfall | FE-03 | T06 |
| OL-T24 | Bearer und Cookie zugleich | 401 | CK-03 | T06 |
| OL-T25 | Callback mit `error=access_denied` und Canary in `error_description`; Callback mit `error=server_error` | `abgebrochen` bzw. `technisch`, kein Token-Request, Canary nicht in Logs | CB-01, CB-05, FE-01, FE-04 | T06, T08 |
| OL-T26 | Callback mit doppeltem `state`, mit unbekanntem Parameter, mit `code` und `error` zugleich | `technisch`, kein Token-Request | CB-01 | T06 |
| OL-T27 | Fake-IdP prüft `redirect_uri` exakt: Konfiguration mit abweichendem Wert (zusätzlicher Schrägstrich, andere Gross-/Kleinschreibung, Query-Zusatz) | IdP lehnt ab → `technisch`; Konfigurationsprüfung beim Start meldet Abweichung zur Registrierung | LG-05, LG-07, CB-06 | T06, T07 |
| OL-T28 | Zwei Logins in zwei Tabs nacheinander gestartet, dann beide Callbacks | erster `abgelaufen`, zweiter erfolgreich; höchstens ein Login-Versuch je Browser in der DB | LG-06, CB-02 | T06 |

## 12. Quellen

Abrufdatum aller URLs: 14.12.2026.

1. RFC 9700, Best Current Practice for OAuth 2.0 Security: PKCE für öffentliche Clients Pflicht, für vertrauliche Clients empfohlen, `S256` als einzige Methode ohne Offenlegung des Verifiers (§2.1.1), exakter Vergleich der Redirect-URI (§2.1), keine offenen Weiterleitungen (§2.1), `state` nach erster Verwendung ungültig (§4.2.4, «SHOULD»), Manipulationsschutz nur für `state` mit Anwendungsdaten verlangt (§4.7.1), PKCE-Downgrade-Abwehr (§4.8.2), Nonce-Prüfung (§4.5.3.2), Mix-up-Abwehr mit `iss` (§4.4.2.1). https://www.rfc-editor.org/rfc/rfc9700.html
2. RFC 10017 (BCP 212), OAuth 2.0 for Browser-Based Applications, August 2026: BFF hält Tokens, Cookie `Secure` und `HttpOnly` Pflicht, `SameSite=Strict` empfohlen, Präfix `__Host-Http-`, `Path=/`, ohne `Domain` (§6.1.3.2); CSRF-Abwehr Pflicht (§6.1.3.3), eigener Header mit CORS-Preflight empfohlen (§6.1.3.3.2), `SameSite=Strict` allein nur ausreichend ohne andere Anwendungen auf derselben Site (§6.1.3.3.1). https://www.rfc-editor.org/rfc/rfc10017.txt
3. OpenID Connect Core 1.0, ID-Token-Validierung (§3.1.3.7), Definitionen `acr`, `amr`, `auth_time`, `max_age`. https://openid.net/specs/openid-connect-core-1_0.html
4. OWASP Cross-Site Request Forgery Prevention Cheat Sheet: Synchronizer-Token, signiertes Double-Submit, Fetch Metadata als Hauptsignal, Origin-Prüfung ohne `null`, eigener Header, SameSite nur als Zusatz. https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
5. RFC 7636, PKCE: Verifier 43 bis 128 Zeichen (§4.1), Prüfvektor Anhang B (nachgerechnet, Abschnitt 10). https://www.rfc-editor.org/rfc/rfc7636.html
6. RFC 9207 (`iss` in der Authorization Response) und RFC 8176 (`amr`-Werte): wie in ADR-002 [Q8], [Q10] zitiert; Wortlaut in diesem Paket nicht erneut abgerufen.
7. Browserunterstützung `__Http-`/`__Host-Http-`: caniuse https://caniuse.com/mdn-http_headers_set-cookie_http_host-http_prefixes, Mozilla-Bug 1982555 https://bugzilla.mozilla.org/show_bug.cgi?id=1982555, WebKit-Bug 296267 https://bugs.webkit.org/show_bug.cgi?id=296267. Stand je Browser nicht eindeutig.
8. Verhalten von `SameSite=Strict` nach seitenübergreifenden Weiterleitungsketten: UNVERIFIZIERT (Modellwissen); in OL-T01 mit Chromium, Firefox und WebKit prüfen.
9. RFC 6749 §4.1.2.1: sieben `error`-Werte (`invalid_request`, `unauthorized_client`, `access_denied`, `unsupported_response_type`, `invalid_scope`, `server_error`, `temporarily_unavailable`), optional `error_description` und `error_uri`. https://www.rfc-editor.org/rfc/rfc6749.html

## 13. Auswirkungen auf das Backlog

- **IAM-01:** Regeln LG, CB, IT, ZU, CK, CS, RD, FE als Akzeptanzkriterien; OL-T01 bis OL-T28 als Teil von T06. Fake-IdP mit Zähler für Token-Requests und konfigurierbaren Fehlern.
- **IAM-03 (MFA):** MF-01 bis MF-06, OL-T18, OL-T19.
- **DB-01:** ÄV-1 (`web_login_flows`), ÄV-2 (`authenticated_at` in `resolve_session`).
- **API-01:** Routen aus A1 und Gründe `CSRF_CHECK_FAILED`, `MFA_REQUIRED`, `REAUTHENTICATION_REQUIRED` im Vertrag (GAP-API-03).
- **UI-01 / Demo D1:** Cookie- und CSRF-Middleware, `/bff/session`, Fehlerseite `/anmeldung/fehler` schon für den lokalen Demo-Administrator; Tests OL-T13 bis OL-T17 und OL-T24 laufen in D1 ohne IdP, OL-T22 dort nur mit Canary-Werten in Cookie, CSRF-Token und Passwortfeld.
- **AUD-01:** Ereignisse aus ZU-08 in den Auditkatalog aufnehmen (für D1 erledigt, Abschnitt 10 des Katalogs; für OIDC um den Mandanten nach Bindung zu ergänzen).

## 14. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Cookie-Name | (a) `__Host-gw_session` wie API-Vertrag; (b) `__Host-Http-gw_session` | (a) im MVP; (b) nach Prüfung der Browserunterstützung, rückwärtsverträglich wegen `__Host-`-Anfang |
| 2 | `SameSite` für Verwaltung (ÄV-3 gegenüber SEC-IDP-40) | (a) `Lax` überall; (b) zweites Cookie `Strict` nur für Admin-Mutationen, wie SEC-IDP-40 | (a), ADR-002 entsprechend anpassen; CSRF-Token und Fetch Metadata tragen den Schutz, (b) erhöht Komplexität ohne neuen Schutz gegen gleiche Site. Bis zum Entscheid gilt (b). |
| 3 | Abmeldung beim IdP | (a) nur Gateway-Sitzung beenden; (b) zusätzlich RP-initiierte Abmeldung; (c) zusätzlich Back-Channel Logout (SEC-IDP-45) | (a) plus (c), sobald IdP gewählt; (b) für gemeinsam genutzte Geräte prüfen |
| 4 | Ablage Login-Versuch (ÄV-1) | (a) Tabelle `web_login_flows`; (b) verschlüsseltes Cookie mit Verbrauchsliste | (a) |
| 5 | Zeitwerte (Login-Versuch 10 min, `iat` 10 min, Toleranz 60 s, Idle 30 min, absolut 8 h, Step-up 15 min) | Vorschläge | mit Security Engineer und IdP-Konfiguration bestätigen |
| 6 | Annahme A1 Routenfamilie `/bff/*` | im ADR-009-Kandidaten entscheiden | A1 übernehmen |
