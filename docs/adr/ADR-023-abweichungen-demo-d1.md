# ADR-023: Abweichungen des Demo-Schnitts D1 von der Spezifikation

Status: Angenommen · Stand: 15.12.2026 · Bezug: Master v0.2 §02 «Stack-Vorschlag», «ADRs (vor Build)», §04 «Auth und Schlüssel», §05, §12 Einleitung (Widersprüche als ADR); Team Charter §13; `docs/backlog/release-d1-demo.md`; `docs/konzeption/phasentor-1-kriterien.md` G1-04

## Status

| Feld | Wert |
|---|---|
| Status | **Angenommen für D1**, vom Owner LeLu KLG am 15.12.2026 bestätigt |
| Datum des Entscheids | 15.12.2026 (Phasentor 1) |
| Ticket | ARCH-01; Umsetzung D1-01, D1-09, D1-10 |
| Ersetzt / ersetzt durch | wird mit Release R1 durch ADR-002, ADR-005, ADR-007 (Secret Store) abgelöst |
| Abhängige ADRs | ADR-001, ADR-002, ADR-005, ADR-007, ADR-010 |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt |
| Beteiligte Fachrollen | Security Engineer, Datenbank-Architekt, Privacy Engineer |
| Annahme durch | Chefarchitekt/PO; Bestätigung durch Owner LeLu KLG |

## Kontext

Der Auftraggeber will am 15.12.2026 abends ein lauffähiges Demo sehen (Charter §13). Die Spezifikation verlangt für den MVP PostgreSQL mit Row-Level-Security, OIDC-Anmeldung ohne selbst entwickelte Passwortauthentisierung, einen Secret Store für Anbieterschlüssel und das Vier-Augen-Prinzip für Lockerungen. Keiner dieser Bausteine ist bis zum Abend sicher umsetzbar. D1 verarbeitet ausschliesslich synthetische Daten und läuft nur lokal.

## Entscheidungstreiber

1. Demo am 15.12.2026 abends, mit Pull Requests, Review und grüner CI.
2. Kein Abbau der Sicherheitsinvarianten im Datenpfad: fail closed, Recheck, Antwortprüfung, kein Rohtext in Speicher und Logs.
3. Der Wechsel auf den MVP-Stack darf das Datenmodell nicht brechen.
4. Jede Abweichung ist in Oberfläche und Dokumentation sichtbar.

## Optionen

### Option A: MVP-Stack schon in D1

PostgreSQL mit RLS, OIDC über einen lokalen Identitätsprovider, Secret Store. Zeitlich nicht realistisch; ADR-002 und ADR-004 brauchen Entscheide des Owners.

### Option B: Reduzierter Stack mit dokumentierten Abweichungen (gewählt)

SQLite, lokaler Demo-Administrator, ein Mandant, Anbieterschlüssel nur im Prozessspeicher. Datenpfad unverändert streng.

### Option C: Reines Klick-Demo ohne Backend

Schnell, zeigt aber den Kern des Produkts nicht (Erkennung, Entscheidung, Egress-Recheck, Antwortprüfung).

## Trade-offs

| Kriterium | A | B | C |
|---|---|---|---|
| Termin 15.12. abends | nein | ja | ja |
| Zeigt echten Datenpfad | ja | ja | nein |
| Spezifikationstreue Datenhaltung und Anmeldung | ja | nein, dokumentiert | nein |
| Migrationsaufwand nach R1 | keiner | mittel | vollständig |

## Entscheid

Option B. Die folgenden Abweichungen gelten **nur für D1** und nur für synthetische Daten auf einem lokalen Rechner.

| Nr. | Spezifikation | D1 | Ausgleich in D1 | Ablösung |
|---|---|---|---|---|
| AB-1 | PostgreSQL mit RLS (§05, ADR-005) | SQLite-Datei, SQLAlchemy Core, Schema beim Start über die Metadaten angelegt; Tabelle `schema_version` | Spalte `tenant_id` in allen Tabellen (fester Wert `t_demo`); keine Spalte für Text, Treffer oder Prompt-Hash; Schema-Test «keine Textspalte» | R1: PostgreSQL, Alembic, RLS nach ADR-005 |
| AB-2 | OIDC, keine selbst entwickelte Passwortauthentisierung (§02, P01) | Ein lokaler Demo-Administrator; Passwort aus `GATEWAY_ADMIN_PASSWORD` (mindestens 12 Zeichen, sonst Startabbruch) | Konstantzeitlicher Vergleich, Versuche begrenzt (Cross-Site- und Nicht-JSON-Posts vorher abgelehnt, ohne Zählung), Session-Cookie `HttpOnly`, `SameSite=Strict`, `Secure` ausser auf `localhost`; CSRF-Header bei jeder Mutation und jeder Anfrage mit Rohtext, dazu `Sec-Fetch-Site` oder `Origin` (CS-05); Gateway-Schlüssel und Sitzungs-Cookie zugleich ergeben 401 (CK-03); Sessions nur im Prozessspeicher. Restrisiko: Cookies sind auf Loopback nicht nach Port getrennt (Präzisierung 4) | R1: OIDC nach ADR-002 |
| AB-3 | Mandantentrennung (§05) | Ein Mandant | `tenant_id` bleibt im Modell, damit R1 ohne Modellbruch umstellen kann | R1/R2 |
| AB-4 | Secret Store für Anbieterschlüssel (§06, INV-28) | Schlüssel aus Umgebungsvariable oder per Oberfläche nur in den Prozessspeicher; nach Neustart weg | Nie in SQLite, Log, Antwort oder Fehler; Oberfläche zeigt nur «hinterlegt» oder «nicht hinterlegt» | R1: ADR-007 mit Secret Store |
| AB-5 | Vier-Augen-Prinzip für Lockerungen (INV-32) | Ein Administrator aktiviert Richtlinienversionen allein | Plattform-Minimum nicht abschwächbar (SECRET, CH_ID, HIGH_RISK immer BLOCK); jede Aktivierung als Ereignis ohne Inhalt protokolliert; Oberfläche sagt «Eine zweite Freigabe gibt es im Demo nicht» | R1 |
| AB-6 | Echte Anbieter erst nach Gates G-01 bis G-14 (Threat Model §14.2) | Echte Anbieter standardmässig aus; Einschalten nur mit `GATEWAY_ALLOW_REAL_PROVIDERS=true` und einem Schlüssel des Kunden (in der Vorführung der Schlüssel des Owners, OW-5) | Demo-Anbieter ohne Netzwerk ist Standard; nur synthetische Daten; Oberfläche: «Nur mit synthetischen Daten verwenden.» | Pilot nach GP-19 |
| AB-7 | Kontextbezogene Erkennung durch lokales LLM (§03) | Lokales Modell optional; ohne Modell eine sichtbar gekennzeichnete Namensheuristik | Grenze in der Oberfläche angesagt; HIGH_RISK wird ohne Modell nicht erkannt | R1 (PRIV-01) |
| AB-8 | Sprach-Gate DE/EN/FR (§03) | Kein Sprach-Gate | In der Vorführung angesagt | Pilot |
| AB-9 | Rate Limits und Quoten in Valkey (ADR-011) | Zähler im Prozessspeicher | Grenzen für Grösse, Nachrichtenzahl und `max_tokens` wie §06 | R1 |
| AB-10 | Betrieb nach §08 | Ein Prozess, Bindung an `127.0.0.1` als Standard, kein Deployment ausserhalb lokaler Umgebungen | Container non-root (auch `ollama`), keine Telemetrie; Core Dumps und Swap (INV-20, eingeschränkt): das Gateway setzt beim Start `RLIMIT_CORE` auf 0 und unter Linux zusätzlich `PR_SET_DUMPABLE` auf 0, sonst kein Start (macOS nur `RLIMIT_CORE`, Windows ohne `resource` nur Warnung); Compose zusätzlich `ulimits core: 0` für `gateway` und `ollama`; Swap ausgeschlossen nur im Container (Compose: `memswap_limit` gleich `mem_limit`), beim Startskript ohne Container entscheidet der Host; Swap und `core_pattern` des Hosts offen (Track infra); Start bricht bei einer Bindung ausserhalb von Loopback ab, ausser im Container mit `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true` (Warnung im Log); Host-Allowlist vor dem Routing (Präzisierung 5) | R1/R2 |
| AB-11 | Zugriff auf den Klassifizierer nur für Gateway-Workloads (§08 Local AI, Threat Model §10 «Interne Ziele») | Ollama ohne Authentisierung; der Digest-Pin ist keine Authentisierung | Erreichbar nur über Loopback oder das interne Compose-Netz `classifier` (`internal: true`, feste Adressen, Name statisch über `extra_hosts`); der Adapter verbindet nur zu Loopback oder `GATEWAY_OLLAMA_ALLOWED_CIDRS` und genau zur geprüften Adresse; Pin-Prüfung beim Start und in `/health/ready`; eine Frist je Klassifikation, keine komprimierten oder übergrossen Antworten (egress-providers-01, -02). Restrisiko im Threat Model §10 | R1: `llama-server --api-key` oder mTLS (LAI-04) |

### Präzisierungen zu AB-2 und AB-10 (interne Sicherheitsprüfung, 16.12.2026)

1. **CS-05 in D1:** `Sec-Fetch-Site` muss, wenn vorhanden, `same-origin` sein. `Origin` muss, wenn vorhanden, `http` oder `https` mit einem erlaubten Host sein (Liste aus Präzisierung 5); `null` ist nie zulässig. Ohne `Sec-Fetch-Site` muss `Origin` genau die Origin der Anfrage sein: Schema der Verbindung (in D1 `http`), Host und Port aus dem `Host`-Header. Nur zusammen mit `Sec-Fetch-Site: same-origin` genügt ein erlaubter Host mit beliebigem Port. Fehlen bei einer Mutation mit Sitzung beide Header, folgt 403 `CSRF_CHECK_FAILED`. Abweichung vom Feinkonzept («exakt der konfigurierten Origin»): D1 hat keine konfigurierte Origin, an ihre Stelle tritt die Origin der Anfrage. Den beliebigen Port braucht nur der Vite-Entwicklungsserver (Port 5173): Er leitet an das Gateway weiter und schreibt dabei den `Host`-Header auf das Gateway um, `Origin` behält den Port 5173. Alle aktuellen Browser senden dort `Sec-Fetch-Site: same-origin`; ein Browser ohne Fetch Metadata kann über den Entwicklungsserver nichts ändern. Ein unter einer anderen Nummer veröffentlichter Container-Port braucht keine Ausnahme, weil `Host` und `Origin` denselben Port tragen. Seiten auf anderen lokalen Ports halten `Sec-Fetch-Site` (dort `same-site`), ohne Fetch Metadata die genaue Origin und in jedem Fall das CSRF-Token ab.
2. **Anmeldung:** Jeder wohlgeformte Versuch zählt. Vorher und ohne Zählung abgelehnt werden `Sec-Fetch-Site` ungleich `same-origin` und ein `Origin`, das nach Präzisierung 1 nicht zulässig ist (403 `CSRF_CHECK_FAILED`), sowie ein Body, der nicht als `application/json` deklariert ist (415). So kann keine fremde Webseite im Browser des Administrators dessen Anmeldefenster füllen. Ohne beide Header (curl, Skripte) bleibt die Anmeldung möglich.
3. **CK-03:** Gateway-Schlüssel und Sitzungs-Cookie in derselben Anfrage ergeben auf der Data Plane und bei `GET /api/v1/me` 401 (OL-T24, Threat Model 9.3). Die Konsole sendet nie einen `Authorization`-Header, Anwendungen senden kein Cookie. Verwaltungsendpunkte lehnen einen Gateway-Schlüssel wie bisher mit 403 ab (API-ABW-05).
4. **Restrisiko Cookies auf Loopback (AB-2):** Cookies sind nicht nach Port getrennt (RFC 6265, Abschnitt 8.5), und `SameSite` unterscheidet `127.0.0.1:3000` nicht von `127.0.0.1:8080`. Der Browser sendet das Sitzungs-Cookie deshalb an jeden Webdienst auf derselben Adresse. Ein anderer lokaler Dienst, der Header mitschreibt oder einem anderen Benutzer des Rechners gehört, kann die Sitzung übernehmen und das Admin-Audit mit Lesezugriffen füllen. `__Host-` und `Secure` ändern daran auf `localhost` nichts. Ausgleich in D1: Die Startanleitung verlangt, sich vor der Nutzung anderer lokaler Webdienste im selben Browserprofil abzumelden; eine Sitzung endet nach 30 Minuten ohne Aktivität. Die Demo-Adresse bleibt `http://127.0.0.1:8080`. Ablösung: R1 mit TLS und eigenem Hostnamen.
5. **Bindung und Host (AB-10):** `GATEWAY_BIND_HOST` nimmt nur `127.0.0.1`, `::1` und `localhost` (oder eine andere Loopback-Adresse). Eine andere Adresse startet nur mit `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true`, das der Betreiber nur setzt, wenn der Container-Port ausschliesslich mit dem Präfix `127.0.0.1:` veröffentlicht ist (`compose.yaml`: `127.0.0.1:8080:8080`); der Start schreibt dann eine Warnung ins Log. Vor dem Routing beantwortet das Gateway jede Anfrage mit 400 `INVALID_REQUEST`, deren `Host`-Header fehlt, mehrfach vorkommt oder keiner dieser Namen ist: `127.0.0.1`, `localhost`, `[::1]` mit beliebigem Port, eine andere Loopback-Bindungsadresse und die Namen aus `GATEWAY_ALLOWED_HOSTS` (durch Kommas getrennt, ohne Port und Platzhalter). Verglichen wird ohne Gross- und Kleinschreibung und ohne abschliessenden Punkt. Das verhindert, dass eine Webseite ihren eigenen Namen per DNS-Rebinding auf 127.0.0.1 umlenkt und das Gateway als gleiche Origin anspricht.

## Validierung

1. Tests in D1: Schema ohne Textspalte, Passwort erscheint in keiner Antwort, Cookie-Attribute, CSRF-Pflicht mit Fetch Metadata und `Origin` (OL-T15), Schlüssel und Cookie zugleich (OL-T24), Cross-Site-Anmeldeposts ohne Zählung, Host-Allowlist, Startabbruch bei Bindung ausserhalb von Loopback, Startabbruch ohne Core-Dump-Schutz, Compose-Grenzen, Plattform-Minimum nicht abschwächbar, echte Anbieter ohne Freischaltung nicht erreichbar.
2. Die Kanarien-Lecktests aus `docs/quality/suiten/kanarien-lecktests.md` (Pflichtfälle für D1) laufen in der CI.

## Konsequenzen

1. D1 ist kein Pilot und keine Grundlage für Aussagen gegenüber Kunden zur Datensicherheit im Betrieb.
2. Für R1 entstehen die Tickets DB-01 (PostgreSQL, RLS), IAM-01 (OIDC), OPS-01 (Secret Store) mit den Ablösungen AB-1 bis AB-4.
3. Tests zu RLS (T05) und Cross-Tenant (T06 Teil) sind in D1 nicht anwendbar.

## Quellen

Master v0.2 §02, §04, §05, §06, §08, §11; Team Charter §13; `docs/security/sicherheitsinvarianten.md`; `docs/security/threat-model.md` §14.2.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Abweichungen AB-1 bis AB-10 für D1 bestätigen | (a) bestätigen; (b) einzelne ablehnen | **entschieden 15.12.2026:** (a) |
| 2 | Echter Anbieter in der Vorführung | (a) nur Demo-Anbieter; (b) eigener Schlüssel mit synthetischen Daten | **entschieden 15.12.2026:** (b) für OpenAI und Anthropic |
| 3 | Abweichung AB-11 (Klassifizierer ohne Authentisierung) für D1 bestätigen | (a) bestätigen; (b) gemeinsames Token über einen Reverse Proxy schon in D1 | (a): D1 nutzt nur synthetische Daten, der Klassifizierer ist optional und nur intern erreichbar |

## Auswirkungen auf das Backlog

- D1-01, D1-09, D1-10 setzen AB-1 bis AB-6 und AB-9 bis AB-10 um.
- R1: DB-01, IAM-01, OPS-01 lösen AB-1 bis AB-4 ab; PRIV-01 löst AB-7 und AB-8 ab.
