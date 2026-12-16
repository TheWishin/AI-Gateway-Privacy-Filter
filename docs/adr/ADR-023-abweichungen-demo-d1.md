# ADR-023: Abweichungen des Demo-Schnitts D1 von der Spezifikation

Status: Angenommen · Stand: 15.12.2026 · Bezug: Master v0.2 §02 «Stack-Vorschlag», «ADRs (vor Build)», §04 «Auth und Schlüssel», §05, §12 Einleitung (Widersprüche als ADR); Team Charter §13; `docs/backlog/release-d1-demo.md`; `docs/konzeption/phasentor-1-kriterien.md` G1-04

## Status

| Feld | Wert |
|---|---|
| Status | **Angenommen für D1**, vom Owner LeLu KLG am 15.12.2026 bestätigt |
| Datum des Entscheids | 15.12.2026 (Phasentor 1) |
| Ticket | ARCH-01; Umsetzung D1-01, D1-09, D1-10 |
| Ersetzt / ersetzt durch | wird schrittweise abgelöst: in R1 durch ADR-007 (Secret Store), in R2 durch ADR-002 (OIDC) und ADR-005 (RLS); Ziel-Release je Abweichung in der Spalte «Ablösung» |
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
| AB-1 | PostgreSQL mit RLS (§05, ADR-005) | SQLite-Datei, SQLAlchemy Core, Schema beim Start über die Metadaten angelegt; Tabelle `schema_version` | Spalte `tenant_id` in allen Tabellen (fester Wert `t_demo`); keine Spalte für Text, Treffer oder Prompt-Hash; Schema-Test «keine Textspalte» | R0: Migrationen mit `tenant_id` und Standardmandant (DB-02); R2: PostgreSQL mit RLS nach ADR-005 (DB-01, ÄV-01) |
| AB-2 | OIDC, keine selbst entwickelte Passwortauthentisierung (§02, P01) | Ein lokaler Demo-Administrator; Passwort aus `GATEWAY_ADMIN_PASSWORD` (12 bis 256 Zeichen, sonst Startabbruch) | Konstantzeitlicher Vergleich, Versuche begrenzt (Cross-Site- und Nicht-JSON-Posts vorher abgelehnt, ohne Zählung), Session-Cookie `HttpOnly`, `SameSite=Strict`, `Secure` ausser auf `localhost`; CSRF-Header bei jeder Mutation und jeder Anfrage mit Rohtext, dazu `Sec-Fetch-Site` oder `Origin` (CS-05); Gateway-Schlüssel und Sitzungs-Cookie zugleich ergeben 401 (CK-03); Sessions nur im Prozessspeicher. Restrisiko: Cookies sind auf Loopback nicht nach Port getrennt (Präzisierung 4) | R2: OIDC nach ADR-002, Demo-Anmeldung entfernt (IAM-01, ÄV-05) |
| AB-3 | Mandantentrennung (§05) | Ein Mandant | `tenant_id` bleibt im Modell, damit R2 ohne Modellbruch umstellen kann | R2: Mandanten aus vertrauenswürdiger Identität mit RLS (IAM-01, DB-01); kein zweiter Mandant vor G-R2 (ÄV-01) |
| AB-4 | Secret Store für Anbieterschlüssel (§06, INV-28) | Schlüssel aus Umgebungsvariable oder per Oberfläche nur in den Prozessspeicher; nach Neustart weg | Nie in SQLite, Log, Antwort oder Fehler; Oberfläche zeigt nur «hinterlegt» oder «nicht hinterlegt» | R1: Secret Store nach ADR-007 (ROUTE-01) |
| AB-5 | Vier-Augen-Prinzip für Lockerungen (INV-32) | Ein Administrator aktiviert Richtlinienversionen allein | Plattform-Minimum nicht abschwächbar (SECRET, CH_ID, HIGH_RISK immer BLOCK); jede Aktivierung als Ereignis ohne Inhalt protokolliert; Oberfläche sagt «Eine zweite Freigabe gibt es im Demo nicht» | R2: Rollenmodell und Vier-Augen-Freigabe (POL-02) |
| AB-6 | Echte Anbieter erst nach Gates G-01 bis G-14 (Threat Model §14.2) | Echte Anbieter standardmässig aus; Einschalten nur mit `GATEWAY_ALLOW_REAL_PROVIDERS=true` und einem Schlüssel des Kunden (in der Vorführung der Schlüssel des Owners, OW-5) | Demo-Anbieter ohne Netzwerk ist Standard; nur synthetische Daten; Oberfläche: «Nur mit synthetischen Daten verwenden.» | PILOT nach GP-19 (G-01 bis G-14) und Providerprüfung (LEG-01); in R1 Aktivierung erst nach grünem T14 (AUD-01) |
| AB-7 | Kontextbezogene Erkennung durch lokales LLM (§03) | Lokales Modell optional; ohne Modell eine sichtbar gekennzeichnete Namensheuristik | Grenze in der Oberfläche angesagt; HIGH_RISK wird ohne Modell nicht erkannt | R1 (PRIV-01) |
| AB-8 | Sprach-Gate DE/EN/FR (§03) | Kein Sprach-Gate | In der Vorführung angesagt | R1: DE/EN/FR, unbekannte Sprache sperrt (PRIV-01, T24) |
| AB-9 | Rate Limits und Quoten in Valkey (ADR-011) | Zähler im Prozessspeicher | Grenzen für Grösse, Nachrichtenzahl und `max_tokens` wie §06 | R1: Quoten und Rate-Limits für einen Mandanten (COST-01); R2: Zähler über mehrere Mandanten (COST-02); Speicher nach ADR-011 |
| AB-10 | Betrieb nach §08 | Ein Prozess, Bindung an `127.0.0.1` als Standard, kein Deployment ausserhalb lokaler Umgebungen | Container non-root (auch `ollama`), keine Telemetrie; Core Dumps und Swap (INV-20, eingeschränkt): das Gateway setzt beim Start `RLIMIT_CORE` auf 0 und unter Linux zusätzlich `PR_SET_DUMPABLE` auf 0, sonst kein Start (macOS nur `RLIMIT_CORE`, Windows ohne `resource` nur Warnung); Compose zusätzlich `ulimits core: 0` für `gateway` und `ollama`; Swap ausgeschlossen nur im Container (Compose: `memswap_limit` gleich `mem_limit`), beim Startskript ohne Container entscheidet der Host; Swap und `core_pattern` des Hosts offen (Track infra); Start bricht bei einer Bindung ausserhalb von Loopback ab, ausser im Container mit `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true` (Warnung im Log); Host-Allowlist vor dem Routing (Präzisierung 5) | PILOT Teil A: Staging, Backup/Restore, Beobachtbarkeit, Hosting nach ADR-004 (OPS-01, OPS-03) |
| AB-11 | Zugriff auf den Klassifizierer nur für Gateway-Workloads (§08 Local AI, Threat Model §10 «Interne Ziele») | Ollama ohne Authentisierung; der Digest-Pin ist keine Authentisierung | Erreichbar nur über Loopback oder das interne Compose-Netz `classifier` (`internal: true`, feste Adressen, Name statisch über `extra_hosts`); der Adapter verbindet nur zu Loopback oder `GATEWAY_OLLAMA_ALLOWED_CIDRS` und genau zur geprüften Adresse; Pin-Prüfung beim Start und in `/health/ready`; eine Frist je Klassifikation, keine komprimierten oder übergrossen Antworten (egress-providers-01, -02). Restrisiko im Threat Model §10 | R1: `llama-server --api-key` oder mTLS (LAI-04, ADR-003); kein Ablöseticket in `backlog.json` (Abgleich unten, «Offen») |
| AB-12 | Frist und Kandidatengrenzen der Regelstufe (ADR-015 E5 und M10, INV-36) | Keine Frist von 500 ms je Anfrage und keine Grenzen von 1'000 Kandidaten je Feld und 5'000 je Anfrage im Code | Regelprüfung in linearer Zeit (dos-limits-01, PR #50); Grössengrenze 64 KiB je Anfrage; ohne Frist nicht gedeckelt: bis rund 1.1 s CPU je Prüfung einer Anfrage mit 64 KiB, die nicht sperrt (Eingabe «iban-heads» aus `test_scan_performance.py` mit vorangestelltem «[», mit Egress-Recheck; gemessen am 16.12.2026); die Nutzlast von dos-limits-01 sperrt vor dem Egress-Recheck und braucht 0.28 bis 0.36 s (Messungen zu PR #50) | R1: Frist nach ST-RULE-15 (Kriterien 2 und 5 der Story), Werte nach ADR-015 E5 auf D1-Hardware messen (ADR-015, Offene Punkte Nr. 5); für die Kandidatengrenzen kein Ablöseticket in `backlog.json` (siehe «Offen») |

**Abgleich mit dem Release-Plan, 16.12.2026.** Der Entscheid für D1 (Option B, die Abweichungen AB-1 bis AB-11 und ihr Ausgleich) bleibt unverändert. AB-12 ist neu; die Bestätigung des Owners steht aus (Offene Punkte, Nr. 4). Die Spalte «Ablösung» dient als Register der D1-Abkürzungen nach ARCH-02 (Release-Plan 5.2 und Abschnitt 10, Punkt 4) und wird deshalb nachgeführt, ebenso die Stellen, die ihre Ziele wiederholen; dieser datierte Absatz nennt die bisherigen Ziel-Releases. Die Spalte folgt jetzt dem [Release-Plan](../backlog/release-plan.md) (Status Entwurf; für das Backlog inhaltlich massgeblich nach `docs/backlog/backlog-format.md`; ÄV-01, ÄV-05, Abschnitte 5.2 bis 5.5) und nennt je Abweichung das Ablöseticket aus `docs/backlog/backlog.json`, ausser bei AB-11 und den Kandidatengrenzen von AB-12 (siehe «Offen»). Nennt der Release-Plan eine andere Ticket-ID oder nur das Epic, gilt nach der Abnahme von ARCH-02 die Ticket-ID aus `backlog.json`. Geändert:

- AB-1 und AB-3 (bisher R1 bzw. R1/R2): Nach ÄV-01 und Abschnitt 5.4 liegen PostgreSQL mit RLS und Mandanten in R2 (DB-01, IAM-01), vor G-R2 gibt es keinen zweiten Mandanten. R0 bringt Migrationen mit `tenant_id` und Standardmandant (DB-02). Der Ausgleich von AB-3 nennt deshalb R2 statt R1.
- AB-2 (bisher R1): Nach ÄV-05 gilt die Demo-Anmeldung bis R1 und wird in R2 durch OIDC ersetzt (IAM-01). Präzisierung 4 nannte für das Cookie-Restrisiko «R1 mit TLS und eigenem Hostnamen»; R1 enthält dafür keinen Umfang, Staging und Hosting folgen in PILOT Teil A.
- AB-5 (bisher R1): Die Vier-Augen-Freigabe steht in Abschnitt 5.4 (R2) und in 5.3 unter «Nicht enthalten».
- AB-8 (bisher Pilot): PRIV-01 liefert in R1 DE/EN/FR, unbekannte Sprache sperrt (Abschnitt 5.3). Der Abschnitt «Auswirkungen auf das Backlog» nannte PRIV-01 schon.
- AB-9 (bisher R1): Quoten für einen Mandanten in R1 (COST-01), Zähler über mehrere Mandanten in R2 (COST-02). Die Spalte «Spezifikation» nennt Valkey nach Master §02; ADR-011 sieht als Standard die Datenbank hinter `CounterPort` vor, Valkey nur nach Messung.
- AB-10 (bisher R1/R2): Staging, Backup/Restore, Beobachtbarkeit und Hosting liegen in PILOT Teil A (OPS-01, OPS-03); R1 und R2 schliessen Staging und Backups ausdrücklich aus.
- Ziel unverändert, Ticket ergänzt: AB-4 (R1, ROUTE-01), AB-6 (PILOT nach GP-19, also G-01 bis G-14, und Providerprüfung LEG-01; dazu die Bedingung aus 5.3, Abnahme 5: echte Anbieter erst nach grünem T14). AB-7 bleibt unverändert; AB-11 behält R1 und LAI-04, ein Ticket aus `backlog.json` fehlt (siehe «Offen»).
- Nachgeführt: Zeile «Ersetzt / ersetzt durch», Konsequenz 2 und «Auswirkungen auf das Backlog».
- Neu aufgenommen: AB-12 (Frist und Kandidatengrenzen der Regelstufe fehlen in D1), festgestellt im Review von PR #50.

Offen:

- AUD-01 verlangt in R1 eine Schreibrolle ohne UPDATE und DELETE (Abschnitt 5.3). SQLite kennt keine Rollen, PostgreSQL kommt nach dem Release-Plan erst in R2. Diesen Widerspruch löst der Release-Plan, nicht dieses Register.
- AB-11: Die Authentisierung des Klassifizierer-Endpunkts hat in `backlog.json` kein Abnahmekriterium; die Kriterien von PRIV-01 nennen sie nicht. LAI-04 ist der Inferenzadapter aus ADR-003 und `docs/architecture/lokale-ki-architektur.md` und steht nicht in `backlog.json`. Vorschlag: Kriterium in PRIV-01 ergänzen.
- AB-12: Die Frist deckt ST-RULE-15 (R1) über die Kriterien 2 und 5 der Story in `docs/backlog/stories/epic-02-erkennung-regeln.md` ab (Zeitüberschreitung sperrt ohne Teilergebnis; 64 KiB bleiben unter dem konfigurierten Zeitlimit), ohne Wert und Antwortcode. Die Kandidatengrenzen nennt kein Ticket in `backlog.json`. Vorschlag: in ST-RULE-15 ein Kriterium mit den Werten aus ADR-015 E5 ergänzen (500 ms je Anfrage, 1'000 Kandidaten je Feld, 5'000 je Anfrage), mit Last- und Zeittest nach INV-36 (T11, T-SEC-22).

### Präzisierungen zu AB-2 und AB-10 (interne Sicherheitsprüfung, 16.12.2026)

1. **CS-05 in D1:** `Sec-Fetch-Site` muss, wenn vorhanden, `same-origin` sein. `Origin` muss, wenn vorhanden, `http` oder `https` mit einem erlaubten Host sein (Liste aus Präzisierung 5); `null` ist nie zulässig. Ohne `Sec-Fetch-Site` muss `Origin` genau die Origin der Anfrage sein: Schema der Verbindung (in D1 `http`), Host und Port aus dem `Host`-Header. Nur zusammen mit `Sec-Fetch-Site: same-origin` genügt ein erlaubter Host mit beliebigem Port. Fehlen bei einer Mutation mit Sitzung beide Header, folgt 403 `CSRF_CHECK_FAILED`. Abweichung vom Feinkonzept («exakt der konfigurierten Origin»): D1 hat keine konfigurierte Origin, an ihre Stelle tritt die Origin der Anfrage. Den beliebigen Port braucht nur der Vite-Entwicklungsserver (Port 5173): Er leitet an das Gateway weiter und schreibt dabei den `Host`-Header auf das Gateway um, `Origin` behält den Port 5173. Alle aktuellen Browser senden dort `Sec-Fetch-Site: same-origin`; ein Browser ohne Fetch Metadata kann über den Entwicklungsserver nichts ändern. Ein unter einer anderen Nummer veröffentlichter Container-Port braucht keine Ausnahme, weil `Host` und `Origin` denselben Port tragen. Seiten auf anderen lokalen Ports halten `Sec-Fetch-Site` (dort `same-site`), ohne Fetch Metadata die genaue Origin und in jedem Fall das CSRF-Token ab.
2. **Anmeldung:** Jeder wohlgeformte Versuch zählt. Vorher und ohne Zählung abgelehnt werden `Sec-Fetch-Site` ungleich `same-origin` und ein `Origin`, das nach Präzisierung 1 nicht zulässig ist (403 `CSRF_CHECK_FAILED`), sowie ein Body, der nicht als `application/json` deklariert ist (415). So kann keine fremde Webseite im Browser des Administrators dessen Anmeldefenster füllen. Ohne beide Header (curl, Skripte) bleibt die Anmeldung möglich.
3. **CK-03:** Gateway-Schlüssel und Sitzungs-Cookie in derselben Anfrage ergeben auf der Data Plane und bei `GET /api/v1/me` 401 (OL-T24, Threat Model 9.3). Die Konsole sendet nie einen `Authorization`-Header, Anwendungen senden kein Cookie. Verwaltungsendpunkte lehnen einen Gateway-Schlüssel wie bisher mit 403 ab (API-ABW-05).
4. **Restrisiko Cookies auf Loopback (AB-2):** Cookies sind nicht nach Port getrennt (RFC 6265, Abschnitt 8.5), und `SameSite` unterscheidet `127.0.0.1:3000` nicht von `127.0.0.1:8080`. Der Browser sendet das Sitzungs-Cookie deshalb an jeden Webdienst auf derselben Adresse. Ein anderer lokaler Dienst, der Header mitschreibt oder einem anderen Benutzer des Rechners gehört, kann die Sitzung übernehmen und das Admin-Audit mit Lesezugriffen füllen. `__Host-` und `Secure` ändern daran auf `localhost` nichts. Ausgleich in D1: Die Startanleitung verlangt, sich vor der Nutzung anderer lokaler Webdienste im selben Browserprofil abzumelden; eine Sitzung endet nach 30 Minuten ohne Aktivität. Die Demo-Adresse bleibt `http://127.0.0.1:8080`. Ablösung: eigener Hostname mit TLS statt der geteilten Loopback-Adresse; der Release-Plan nennt dafür keinen Umfang, Staging und Hosting folgen erst in PILOT Teil A (OPS-01, wie AB-10).
5. **Bindung und Host (AB-10):** `GATEWAY_BIND_HOST` nimmt nur `127.0.0.1`, `::1` und `localhost` (oder eine andere Loopback-Adresse). Eine andere Adresse startet nur mit `GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true`, das der Betreiber nur setzt, wenn der Container-Port ausschliesslich mit dem Präfix `127.0.0.1:` veröffentlicht ist (`compose.yaml`: `127.0.0.1:8080:8080`); der Start schreibt dann eine Warnung ins Log. Vor dem Routing beantwortet das Gateway jede Anfrage mit 400 `INVALID_REQUEST`, deren `Host`-Header fehlt, mehrfach vorkommt oder keiner dieser Namen ist: `127.0.0.1`, `localhost`, `[::1]` mit beliebigem Port, eine andere Loopback-Bindungsadresse und die Namen aus `GATEWAY_ALLOWED_HOSTS` (durch Kommas getrennt, ohne Port und Platzhalter). Verglichen wird ohne Gross- und Kleinschreibung und ohne abschliessenden Punkt. Das verhindert, dass eine Webseite ihren eigenen Namen per DNS-Rebinding auf 127.0.0.1 umlenkt und das Gateway als gleiche Origin anspricht.

## Validierung

1. Tests in D1: Schema ohne Textspalte, Passwort erscheint in keiner Antwort, Cookie-Attribute, CSRF-Pflicht mit Fetch Metadata und `Origin` (OL-T15), Schlüssel und Cookie zugleich (OL-T24), Cross-Site-Anmeldeposts ohne Zählung, Host-Allowlist, Startabbruch bei Bindung ausserhalb von Loopback, Startabbruch ohne Core-Dump-Schutz, Compose-Grenzen, Plattform-Minimum nicht abschwächbar, echte Anbieter ohne Freischaltung nicht erreichbar.
2. Die Kanarien-Lecktests aus `docs/quality/suiten/kanarien-lecktests.md` (Pflichtfälle für D1) laufen in der CI.

## Konsequenzen

1. D1 ist kein Pilot und keine Grundlage für Aussagen gegenüber Kunden zur Datensicherheit im Betrieb.
2. AB-1 bis AB-4: vorbereitet durch DB-02 (Migrationen, R0); abgelöst durch ROUTE-01 (Secret Store, R1) sowie IAM-01 (OIDC) und DB-01 (PostgreSQL, RLS) in R2. Die übrigen Ablösetickets nennt das Register.
3. Tests zu RLS (T05) und Cross-Tenant (T06 Teil) sind in D1 nicht anwendbar.

## Quellen

Master v0.2 §02, §04, §05, §06, §08, §11; Team Charter §13; `docs/security/sicherheitsinvarianten.md`; `docs/security/threat-model.md` §14.2.

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Abweichungen AB-1 bis AB-10 für D1 bestätigen | (a) bestätigen; (b) einzelne ablehnen | **entschieden 15.12.2026:** (a) |
| 2 | Echter Anbieter in der Vorführung | (a) nur Demo-Anbieter; (b) eigener Schlüssel mit synthetischen Daten | **entschieden 15.12.2026:** (b) für OpenAI und Anthropic |
| 3 | Abweichung AB-11 (Klassifizierer ohne Authentisierung) für D1 bestätigen | (a) bestätigen; (b) gemeinsames Token über einen Reverse Proxy schon in D1 | (a): D1 nutzt nur synthetische Daten, der Klassifizierer ist optional und nur intern erreichbar |
| 4 | Abweichung AB-12 (Regelstufe ohne Frist und Kandidatengrenzen) für D1 bestätigen | (a) bestätigen; (b) Frist und Kandidatengrenzen nach ADR-015 E5 schon in D1 | (a): D1 nutzt nur synthetische Daten; Wirkung nur auf die Verfügbarkeit, kein Datenabfluss |

## Auswirkungen auf das Backlog

- D1-01, D1-09, D1-10 setzen AB-1 bis AB-6 und AB-9 bis AB-10 um.
- R0: DB-02 bereitet AB-1 und AB-3 vor (Migrationen mit `tenant_id`, Standardmandant).
- R1: ROUTE-01 löst AB-4 ab, PRIV-01 AB-7 und AB-8, COST-01 AB-9 für einen Mandanten, ST-RULE-15 die Frist von AB-12. Für AB-11 fehlt ein Ticket in `backlog.json` (Vorschlag: Abnahmekriterium in PRIV-01), ebenso für die Kandidatengrenzen von AB-12 (Vorschlag: Kriterium in ST-RULE-15).
- R2: IAM-01 und DB-01 lösen AB-1 bis AB-3 ab, POL-02 AB-5, COST-02 den Rest von AB-9.
- PILOT: OPS-01 und OPS-03 lösen AB-10 ab; AB-6 endet mit GP-19 und der Providerprüfung (LEG-01).
