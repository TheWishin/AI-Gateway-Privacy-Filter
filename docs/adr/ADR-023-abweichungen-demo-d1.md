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
| AB-2 | OIDC, keine selbst entwickelte Passwortauthentisierung (§02, P01) | Ein lokaler Demo-Administrator; Passwort aus `GATEWAY_ADMIN_PASSWORD` (mindestens 12 Zeichen, sonst Startabbruch) | Konstantzeitlicher Vergleich, Versuche begrenzt, Session-Cookie `HttpOnly`, `SameSite=Strict`, `Secure` ausser auf `localhost`; CSRF-Header bei jeder Mutation und jeder Anfrage mit Rohtext; Sessions nur im Prozessspeicher | R1: OIDC nach ADR-002 |
| AB-3 | Mandantentrennung (§05) | Ein Mandant | `tenant_id` bleibt im Modell, damit R1 ohne Modellbruch umstellen kann | R1/R2 |
| AB-4 | Secret Store für Anbieterschlüssel (§06, INV-28) | Schlüssel aus Umgebungsvariable oder per Oberfläche nur in den Prozessspeicher; nach Neustart weg | Nie in SQLite, Log, Antwort oder Fehler; Oberfläche zeigt nur «hinterlegt» oder «nicht hinterlegt» | R1: ADR-007 mit Secret Store |
| AB-5 | Vier-Augen-Prinzip für Lockerungen (INV-32) | Ein Administrator aktiviert Richtlinienversionen allein | Plattform-Minimum nicht abschwächbar (SECRET, CH_ID, HIGH_RISK immer BLOCK); jede Aktivierung als Ereignis ohne Inhalt protokolliert; Oberfläche sagt «Eine zweite Freigabe gibt es im Demo nicht» | R1 |
| AB-6 | Echte Anbieter erst nach Gates G-01 bis G-14 (Threat Model §14.2) | Echte Anbieter standardmässig aus; Einschalten nur mit `GATEWAY_ALLOW_REAL_PROVIDERS=true` und einem Schlüssel des Kunden (in der Vorführung der Schlüssel des Owners, OW-5) | Demo-Anbieter ohne Netzwerk ist Standard; nur synthetische Daten; Oberfläche: «Nur mit synthetischen Daten verwenden.» | Pilot nach GP-19 |
| AB-7 | Kontextbezogene Erkennung durch lokales LLM (§03) | Lokales Modell optional; ohne Modell eine sichtbar gekennzeichnete Namensheuristik | Grenze in der Oberfläche angesagt; HIGH_RISK wird ohne Modell nicht erkannt | R1 (PRIV-01) |
| AB-8 | Sprach-Gate DE/EN/FR (§03) | Kein Sprach-Gate | In der Vorführung angesagt | Pilot |
| AB-9 | Rate Limits und Quoten in Valkey (ADR-011) | Zähler im Prozessspeicher | Grenzen für Grösse, Nachrichtenzahl und `max_tokens` wie §06 | R1 |
| AB-10 | Betrieb nach §08 | Ein Prozess, Bindung an `127.0.0.1` als Standard, kein Deployment ausserhalb lokaler Umgebungen | Container non-root, keine Telemetrie | R1/R2 |
| AB-11 | Zugriff auf den Klassifizierer nur für Gateway-Workloads (§08 Local AI, Threat Model §10 «Interne Ziele») | Ollama ohne Authentisierung; der Digest-Pin ist keine Authentisierung | Erreichbar nur über Loopback oder das interne Compose-Netz `classifier` (`internal: true`, feste Adressen, Name statisch über `extra_hosts`); der Adapter verbindet nur zu Loopback oder `GATEWAY_OLLAMA_ALLOWED_CIDRS` und genau zur geprüften Adresse; Pin-Prüfung beim Start und in `/health/ready`; eine Frist je Klassifikation, keine komprimierten oder übergrossen Antworten (egress-providers-01, -02). Restrisiko im Threat Model §10 | R1: `llama-server --api-key` oder mTLS (LAI-04) |

## Validierung

1. Tests in D1: Schema ohne Textspalte, Passwort erscheint in keiner Antwort, Cookie-Attribute, CSRF-Pflicht, Plattform-Minimum nicht abschwächbar, echte Anbieter ohne Freischaltung nicht erreichbar.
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
