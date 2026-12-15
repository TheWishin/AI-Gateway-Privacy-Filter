# API-Vertrag Gateway AI (OpenAPI 3.1) — Designentscheide und offene Punkte

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — API-Designer · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Geltungsbereich, Abgrenzung

Dieses Dokument begleitet den OpenAPI-Entwurf `packages/contracts/openapi/gateway-v1.yaml`. Master v0.2 §06 verlangt «OpenAPI 3.1 im Repo als verbindlicher Vertrag, vor Implementation Review». Die YAML-Datei ist der Vertragskandidat; dieses Dokument begründet die Designentscheide, listet jede Abweichung oder Präzisierung gegenüber §06 als Vorschlag und benennt Lücken der Spezifikation.

- **Grundlagen:** Master v0.2 §06 API Contract, ergänzt durch §02 Request Lifecycle, §03 (Entscheidungen, Output, Fail closed), §04 (Auth, Rollen, Audit und Fehler), §05 (Datenmodell) und §07 (Bedarf der UI).
- **Nicht Gegenstand:** interne Modulstruktur (Track arch), Threat Model (Track sec), Datenbankschema (Track db), Auswahl des Klassifikationsmodells (Track local-ai).
- **Status:** Entwurf. Nichts davon ist implementiert oder getestet. Der Vertrag wird erst mit dem Review-Gate verbindlich (siehe Abschnitt 12, API-02).
- **Ausgestaltung der Control Plane:** §06 legt für die Control Plane nur Methode, Pfad, Scope und ein Stichwort zum Verhalten fest. Sämtliche Request- und Response-Schemas dort sind Ausgestaltung dieses Entwurfs und damit Gegenstand des Reviews, auch wo sie nicht einzeln als Abweichung geführt sind.
- **Leseregel für die YAML-Datei:** Elemente mit `x-spec-status: proposed` stehen nicht wörtlich in §06 und brauchen eine Freigabe; `x-deviation: API-ABW-nn` verweist auf Abschnitt 7. Markiert sind nur eigenständige Elemente (Operationen, Header, Antworten, Schemas). Präzisierungen innerhalb bestehender Elemente (Grenzwerte, Aufzählungen, Beschreibungstexte, z. B. API-ABW-04, -13, -15, -16, -21, -23) tragen keine eigene Markierung. Ein unmarkiertes Element ist deshalb kein Beleg für eine Herkunft aus §06; massgeblich ist die vollständige Liste in Abschnitt 7.
- **Aufnahmeprinzip:** Einschränkende Präzisierungen und für die Kohärenz zwingende Ergänzungen sind in der YAML-Datei enthalten und markiert. Vorschläge, welche die akzeptierte Eingabefläche der Data Plane **erweitern** würden (zusätzliche Request-Felder), stehen bewusst **nicht** in der YAML-Datei, sondern nur hier als Entscheidungsvorlage (Deny by default, Master v0.2 «Verbindliche Leitplanken»).

## 2. Vertragsartefakt und Validierung

| Merkmal | Wert |
|---|---|
| Datei | `packages/contracts/openapi/gateway-v1.yaml` |
| Format | OpenAPI 3.1.0, `info.version` 0.1.0 |
| Umfang | 20 Operationen (16 aus §06, 4 als Vorschlag markiert), 58 Schemas, 38 Beispiele |
| Beispiele | ausschliesslich synthetisch (Demo Person, `demo@example.test`, offensichtlich unechte Schlüssel) |

Validierung am 14.12.2026 (temporäres venv ausserhalb des Repos, Python 3.13.18, Node 22.23.5):

```text
$ uv venv venv && uv pip install --python venv/bin/python openapi-spec-validator pyyaml
$ venv/bin/python -m openapi_spec_validator packages/contracts/openapi/gateway-v1.yaml
packages/contracts/openapi/gateway-v1.yaml: OK                      (openapi-spec-validator 0.9.0, Exit 0)

$ npx --yes @redocly/cli@2.92.0 lint packages/contracts/openapi/gateway-v1.yaml
Your API description is valid. You have 3 warnings.                 (Exit 0, 0 Fehler; Ausgabe gekürzt)
```

Die drei Redocly-Warnungen sind bekannt und bewusst nicht unterdrückt:

1. `info-license`: Die Lizenz des Repos ist noch nicht entschieden (siehe OP-API-12). Es wird keine Lizenz erfunden.
2. `operation-4xx-response` für `/health/live` und `/health/ready` (zweimal): Health-Endpunkte haben absichtlich keine 4xx-Antworten.

Zusätzlich lief ein Wegwerf-Prüfskript (nicht im Repo) mit folgenden Zusicherungen, alle erfüllt (0 Befunde): jedes Beispiel validiert gegen sein Schema (JSON Schema 2020-12 inkl. Formatprüfung); jedes Objektschema hat `additionalProperties: false`; alle 16 Endpunkte und alle 10 Fehlercodes aus §06 sind vorhanden; jede Operation hat `x-required-scopes`, `x-audit-events` und eine dazu konsistente `security`-Angabe; jede Antwort trägt `Cache-Control` und (ausser Health) `X-Request-Id`; jede 429-Antwort trägt `Retry-After`; jede zustandsändernde Session-Operation verlangt das CSRF-Token. Diese Prüfungen gehören später als Contract-Lint in die CI (API-05).

Die drei Mermaid-Diagramme dieses Dokuments wurden mit dem Parser von `mermaid` 12.4.1 syntaktisch geprüft (3 von 3 in Ordnung), aber nicht gerendert. Nicht geprüft: Darstellung auf GitHub, Verhalten generierter Clients, jede Laufzeiteigenschaft.

## 3. Überblick

```mermaid
flowchart LR
  subgraph GW["Gateway AI"]
    DP["Data Plane: /v1/chat/completions, /v1/models, /api/v1/privacy/preview"]
    CP["Control Plane: /api/v1/me, policies, audit, usage, service-accounts, keys, provider-configs"]
    OPS["Health: /health/live, /health/ready"]
  end
  SDK["Interne App oder SDK"] -- "Bearer Gateway-Token" --> DP
  WEB["Web-UI im Browser"] -- "Session-Cookie und CSRF-Token" --> DP
  WEB -- "Session-Cookie und CSRF-Token" --> CP
  AUTO["Automation, z. B. Audit-Abzug"] -- "Bearer Gateway-Token, nur audit:read und usage:read" --> CP
  PROBE["Orchestrierung im internen Netz"] --> OPS
```

Die Ebenen sind in der YAML-Datei über `x-plane` (`data`, `control`, `ops`) je Operation gekennzeichnet, nicht über das Pfadpräfix (siehe API-ABW-26).

## 4. Querschnittsregeln

### 4.1 Authentisierung und Security-Schemes

| Scheme | Mechanik | Verwendung |
|---|---|---|
| `gatewayToken` | `Authorization: Bearer <gateway-token>`; das Token ist ein API-Key eines Servicekontos, nie ein Provider-Key (§06, §04 «Keine Pass-through-Authorization») | Data Plane, lesende Auswertung (`audit:read`, `usage:read`) |
| `sessionCookie` | Server-Session nach OIDC Code + PKCE; Cookie `__Host-gw_session`; keine Tokens im Browser-Speicher (§04) | Web-UI: Data Plane und Control Plane |
| `csrfToken` | Header `X-CSRF-Token`, zusätzlich zum Cookie bei jeder zustandsändernden oder rohtexttragenden Operation (§04 «session CSRF-Schutz», §07) | nur zusammen mit `sessionCookie` |

- OpenAPI 3.1 erlaubt bei Nicht-OAuth-Schemes eine Liste von Rollennamen im Security Requirement («role names which are required for the execution», OAS 3.1.0, Security Requirement Object). Der Vertrag nutzt das für die Scopes und wiederholt sie maschinenlesbar in `x-required-scopes`.
- **Annahme (Charter H5):** BFF-Muster mit Session-Cookie. Cookie-Name, Ausgabeweg des CSRF-Tokens sowie Login-, Callback- und Logout-Routen hängen vom Frontend/BFF-ADR ab und fehlen deshalb im Vertrag (GAP-API-03).
- **Annahme:** OIDC-Access-Tokens (JWT) werden im MVP nicht als Bearer akzeptiert; die JWT-Prüfung aus T06 findet beim Login statt (GAP-API-14).
- Antwort 401 unterscheidet bewusst nicht zwischen fehlend, ungültig, abgelaufen und widerrufen; sie trägt `WWW-Authenticate: Bearer` ohne Fehlerdetails.

### 4.2 Mandant

Der Mandant wird ausschliesslich serverseitig aus der validierten Identität bestimmt (§06, P02). Kein Header, Query-Parameter oder Body-Feld wählt oder übersteuert ihn. Details zur Mehrfach-Mitgliedschaft in Abschnitt 6.9.

### 4.3 Response-Header

| Header | Vorkommen | Wert |
|---|---|---|
| `X-Request-Id` | jede Antwort ausser Health | servergeneriert, Muster `req_…`; identisch mit `error.request_id`, `id` der Completion und der Request-ID im Audit. Vom Client gesendete IDs werden ignoriert (§06). |
| `Cache-Control` | jede Antwort, auch Fehler und Control Plane | immer `no-store` (§06, §07) |
| `X-Privacy-Decision` | Data Plane, sobald ein Entscheid vorliegt | siehe 6.1 |
| `X-Policy-Version` | Data Plane, sobald der Policy-Snapshot geladen ist | opake Kennung der effektiven Policy-Version, identisch mit `policy_version` im Audit (API-ABW-07) |
| `Retry-After` | immer bei 429; optional bei 502/503 | ganze Sekunden |
| `ETag` | `GET`/`POST` Policy, `activate` | starker Validator, siehe 6.11 |
| `X-Should-Retry` | Data-Plane-Fehler nach Providerversand; 429 mit `BUDGET_EXHAUSTED` oder `Retry-After` über 60 s | `false`, siehe 6.6 und 6.7 (Vorschlag) |

### 4.4 Limits (Startwerte aus §06)

| Limit | Wert im Vertrag | Durchsetzung |
|---|---|---|
| Request-Body | 65536 Bytes (64 KiB) | 413 `PAYLOAD_TOO_LARGE`; gemessen an den gelesenen Bytes, nicht an `Content-Length` |
| Nachrichten | 1 bis 30 | Schema (`maxItems`) → 400 |
| `max_tokens` | 1 bis 2048 | Schema (`maximum`) → 400 |
| Rollen | nur `user`, `assistant` | Schema (`enum`) → 400 |
| `stream` | nur `false` | Schema (`const`) → 400 |

§06 nennt die Werte «konfigurierbare Startlimits». **Präzisierung:** Die Schema-Werte sind die Plattform-Obergrenzen des Vertrags v1. Mandanten- oder routenspezifische Limits dürfen tiefer liegen (dann 400 mit `details.reason: LIMIT_EXCEEDED`), nie höher; eine Anhebung ist eine Vertragsänderung (GAP-API-18).

## 5. Endpunkt × Rolle/Scope × Audit-Ereignis

Spalte «Herkunft»: §06 = wörtlich in Master v0.2 §06; V = Vorschlag (in der YAML-Datei markiert). Spalte «Auth»: T = Gateway-Token, S = Session, S+C = Session mit CSRF-Token.

| Methode und Pfad | Scope | Auth | Standardrollen (Vorschlag) | Audit-Ereignis | Herkunft |
|---|---|---|---|---|---|
| `POST /v1/chat/completions` | `chat:invoke` | T, S+C | member, tenant_owner, Servicekonto | `request.started` (spätestens vor Providerversand), danach genau eines von `request.completed`, `request.blocked`, `request.failed` | §06 |
| `GET /v1/models` | `models:read` | T, S | member, tenant_owner, policy_admin, Servicekonto | keines | §06 |
| `POST /api/v1/privacy/preview` | `privacy:preview` | T, S+C | member, policy_admin, tenant_owner; Servicekonto nur explizit | `preview.completed` oder `preview.failed` | §06 |
| `GET /api/v1/me` | keiner (authentisiert) | T, S | alle | keines | §06 |
| `PUT /api/v1/me/tenant` | keiner (aktive Mitgliedschaft) | S+C | alle Benutzer | `session.tenant_selected` | V |
| `GET /api/v1/policies` | `policy:read` | S | policy_admin, policy_approver, auditor, tenant_owner | keines | §06 |
| `POST /api/v1/policies` | `policy:write` | S+C | policy_admin | `policy.created` | §06 |
| `GET /api/v1/policies/{policy_id}` | `policy:read` | S | wie Liste | keines | V |
| `POST /api/v1/policies/{policy_id}/activate` | `policy:approve` | S+C | policy_approver, tenant_owner | `policy.activated`; bei Verstoss gegen Vier-Augen-Regel `policy.activation_denied` | §06 |
| `GET /api/v1/audit/events` | `audit:read` | T, S | auditor, tenant_owner | `audit.read` (§04 «Audit-Zugriff selbst protokollieren») | §06 |
| `GET /api/v1/usage` | `usage:read` | T, S | auditor, tenant_owner | keines | §06 |
| `GET /api/v1/service-accounts` | `service:manage` | S | tenant_owner | keines | V |
| `POST /api/v1/service-accounts` | `service:manage` | S+C | tenant_owner | `service_account.created` | §06 |
| `GET /api/v1/service-accounts/{id}/keys` | `keys:manage` | S | tenant_owner | keines | V |
| `POST /api/v1/service-accounts/{id}/keys` | `keys:manage` | S+C | tenant_owner | `api_key.created` | §06 |
| `DELETE /api/v1/keys/{key_id}` | `keys:manage` | S+C | tenant_owner | `api_key.revoked` | §06 |
| `GET /api/v1/provider-configs` | `provider:manage` | S | tenant_owner | keines | §06 |
| `POST /api/v1/provider-configs` | `provider:manage` | S+C | tenant_owner | `provider_config.created` | §06 |
| `GET /health/live`, `GET /health/ready` | keiner | keine (nur internes Netz) | Platform operator über Netzwerkzugang | keines | §06 |

Ergänzende Regeln:

- **Querschnittsereignisse:** Jede 403-Antwort `FORBIDDEN` erzeugt ein Ereignis `authz.denied` im Mandanten-Audit. Fehlgeschlagene Authentisierung (401) hat keinen verifizierten Mandanten und gehört deshalb in ein Plattform-Sicherheitsprotokoll, nicht ins Mandanten-Audit (Abstimmung mit Track sec und AUD-01).
- **Audit-Inhalt:** ausschliesslich die Allowlist aus §04 (Request-ID, pseudonyme `actor_ref`, Zeit, Policy-Version, Entscheid, Kategorienzählung, Route, Status, Latenz, Tokens/Kosten). Der Vertrag ergänzt `error_code` und `provider_dispatched`, beides Metadaten ohne Inhalt; `provider_dispatched` beantwortet im Vorfall die Frage «Umfang und Empfänger» (§04 Incident Response).
- **Rollenzuordnung ist eine Annahme.** §04 nennt Tenant owner, Policy admin, «zweiter berechtigter Freigeber», Auditor, Member, Service account, Platform operator und Support, aber keine Zuordnung zu Scopes. Die Spalte «Standardrollen» ist ein Startvorschlag ohne Wildcard-Rolle (§04 «Keine Wildcard-Rolle im Kundenpfad»); die verbindliche Matrix liefert Track sec/requirements. Der Supportzugriff (§04) ist im Vertrag nicht modelliert.
- **Verwaltungs-Scopes nur per Session (API-ABW-05):** `policy:*`, `service:manage`, `keys:manage` und `provider:manage` akzeptieren keinen API-Key. Begründung: §04 verlangt MFA für Admins, was mit einem Schlüssel nicht durchsetzbar ist; ein entwendeter Schlüssel soll keine Schlüssel ausstellen, Policies lockern oder Provider umkonfigurieren können.

## 6. Designentscheide im Detail

### 6.1 Semantik von `X-Privacy-Decision`

**Wertebereich:** genau ein Token aus `allow`, `pseudonymize`, `redact`, `block` (Kleinbuchstaben).

**Gemischte Aktionen:** Der Header trägt die **stärkste auf die Anfrage angewandte Aktion** über Eingabe- und Ausgabeprüfung hinweg, in der Ordnung aus §03 (BLOCK > REDACT > PSEUDONYMIZE > ALLOW). Eine Anfrage mit pseudonymisiertem Namen und redigierter IBAN liefert `redact`. Eine unveränderte Eingabe mit redigierter Modellantwort liefert ebenfalls `redact`.

| Situation | Header |
|---|---|
| Kein Entscheid erreicht (400, 401, 413, 415, 429, 503 vor Abschluss der Prüfung) | fehlt |
| Entscheid `block`, Antwort 403 `POLICY_BLOCKED` | `block` |
| Erfolg 200 | stärkste Aktion aus Eingabe und Ausgabe |
| Fehler nach Entscheid (502, 504, 500 nach Versand, 503 bei Ausfall der Output-Prüfung) | Entscheid der Eingabeprüfung |

- `allow` bedeutet: Keine Regel hat eine Transformation verlangt. Es ist **keine** Aussage, der Text sei frei von Personendaten (§03: «Ein syntaktisch korrektes Ergebnis ohne Treffer beweist keine Anonymität»). Diese Formulierung gehört in Entwickler- und UI-Texte.
- Der Wert ist identisch mit dem Feld `decision` des Audit-Ereignisses (§05 `request_events.decision`).
- **Alternative (verworfen):** Liste aller Aktionen (`pseudonymize, redact`). Verworfen, weil Clients dann selbst priorisieren müssten und Audit/Dashboard einen einzelnen Wert führen.
- **Ergänzender Vorschlag (API-ABW-08):** Das optionale Body-Objekt `privacy` liefert den Entscheid und die Kategorienzählung getrennt nach `input` und `output`. Der Webchat braucht das für «Zeige Kategorien und verständlichen Hinweis ohne Rohwerte» (§07). Das offizielle Python-SDK lässt zusätzliche Antwortfelder zu (Abschnitt 6.4, Messung M3).

### 6.2 Darstellung blockierter Anfragen

Blockierte Anfragen liefern **403 `POLICY_BLOCKED`** im Fehlervertrag aus §06, mit `X-Privacy-Decision: block` und `X-Policy-Version`.

**Kategorienzählung ohne Rohwerte: ja (Empfehlung).** `error.details` enthält:

| Feld | Inhalt |
|---|---|
| `stage` | `input` (vor Providerversand) oder `output` (Modellantwort gesperrt) |
| `reason` | `POLICY_RULE`, `UNSUPPORTED_LANGUAGE`, `NOT_ANALYZABLE`, `NO_ACTIVE_POLICY` |
| `category_counts` | Anzahl Treffer je Datenklasse aus §03 (z. B. `{"CH_ID": 1}`) |
| `provider_dispatched` | `false` bei `stage: input`, `true` bei `stage: output` |

Begründung und Grenzen:

- §07 verlangt für den Zustand «blocked»: «Zeige Kategorien und verständlichen Hinweis ohne Rohwerte». Ohne Zählung könnte die UI nur «gesperrt» anzeigen; Fachmitarbeitende könnten den Text nicht gezielt bereinigen.
- Die Kategorienzählung steht ohnehin auf der Audit-Allowlist (§04). Die Antwort enthält nie Treffertexte, Positionen, Konfidenzen, Schwellen oder Regel-IDs (§03 «Keine Offenlegung des Originals im Fehlertext»).
- Die Schlüssel sind die acht **Datenklassen** aus §03, nicht die feineren Entitätstypen des Policy-Formats (API-ABW-18): gröbere Auskunft, stabile Aufzählung, begrenzte Kardinalität für Metriken (§08 «Labels begrenzen»).
- **Restrisiko:** Auch grobe Zählungen sind ein Signal für Umgehungsversuche (RISK-API-02). Gegenmassnahmen wie beim Preview (6.8). Alternative: nur `code` ohne Details, oder mandantenweise abschaltbar (OP-API-02).
- Ein Output-Block ist ein Policy-Entscheid und bleibt deshalb 403 (kein automatischer Retry durch SDKs). Der Versand an den Provider ist dann bereits erfolgt und nicht rückholbar (§03 Fail closed); `provider_dispatched: true` macht das sichtbar.

### 6.3 Unbekannte Felder und doppelte JSON-Schlüssel ablehnen

§06: «Unbekannte Felder und doppelte JSON-Schlüssel ablehnen.» JSON Schema kann nur den ersten Teil ausdrücken (`additionalProperties: false`). Doppelte Schlüssel sind nach RFC 8259 §4 nicht verboten («The names within an object SHOULD be unique»), das Verhalten der Parser ist uneinheitlich. Die Regel muss deshalb im Parser durchgesetzt werden.

**Messung M1 (14.12.2026, Wegwerfcode, Python 3.13.18, FastAPI 0.168.1, Pydantic 2.14.4):**

| Fall | Standardverhalten | Folge |
|---|---|---|
| `{"model":"a","model":"b"}` mit `json.loads` | akzeptiert, letzter Wert gewinnt | Duplikat bleibt unbemerkt |
| dasselbe mit `Model.model_validate_json` (strict, `extra="forbid"`) | akzeptiert, letzter Wert gewinnt | `extra="forbid"` hilft nicht gegen Duplikate |
| dasselbe als FastAPI-Body | HTTP 200 | Standard-Stack verletzt §06 |
| ungültiger Wert, z. B. Text in `max_tokens` | HTTP 422, Antwort enthält den Eingabewert im Feld `input` | Rohtext im Fehler, verletzt §06 und §04 |
| unbekanntes Feld | HTTP 422, Antwort enthält den Feldnamen in `loc` | clientgewählter Text im Fehler |
| `NaN` als Zahl mit `json.loads` | akzeptiert | kein gültiges JSON nach RFC 8259 |

**Technische Durchsetzung (Vorgabe für API-03 und API-04):**

1. Body als Bytes lesen, mit hartem Abbruch bei 65537 gelesenen Bytes; nicht auf `Content-Length` vertrauen. Dasselbe Limit zusätzlich am Ingress (§02 Schritt 1).
2. `Content-Type` muss `application/json` sein (Charset fehlend oder UTF-8); `Content-Encoding` wird abgelehnt (415). So gilt das Limit für die tatsächlich verarbeiteten Bytes.
3. Strikt als UTF-8 dekodieren; ungültige Sequenzen → 400 `MALFORMED_JSON`.
4. Eigener Parse-Schritt vor Pydantic: `json.loads` mit `object_pairs_hook`, der bei wiederholtem Schlüssel auf **jeder** Verschachtelungsebene abbricht (→ 400 `DUPLICATE_KEY`), und mit `parse_constant`, das `NaN` und `Infinity` ablehnt. In M1 bestätigt: der Hook erkennt das Duplikat.
5. Erst danach Validierung des geparsten Objekts gegen strikte Pydantic-Modelle (`strict=True`, `extra="forbid"`). Die Modelle werden aus demselben Vertrag abgeleitet oder gegen ihn getestet (API-05).
6. Eigener Fehler-Handler ersetzt die FastAPI-Standardantwort 422: Status 400 `INVALID_REQUEST`, statischer Meldungstext, `details.reason` und optional `details.param`. `param` ist ein JSON Pointer, der **nur** aus vertragsbekannten Feldnamen und Array-Indizes gebildet wird; bei unbekanntem Feld zeigt er auf das umschliessende Objekt. Werte und unbekannte Feldnamen werden nie zurückgegeben und nie geloggt.
7. Unbekannte Query-Parameter werden ebenfalls mit 400 abgelehnt. Unbekannte Request-Header werden ignoriert, nicht weitergeleitet und nicht protokolliert (§04 «Keine … Header» im Audit).
8. Die Provider-Payload wird aus dem validierten Modell **neu aufgebaut** (§02 Schritt 6, Allowlist). Ein Parser-Unterschied zwischen Ingress/WAF und Applikation kann so keine Felder zum Provider schmuggeln (RISK-API-05).

Nachweis: Negativtests je Regel (Teil von T07), inklusive Duplikat in verschachtelten Objekten, Duplikat über Unicode-Escape (`"model"` und `"\u006dodel"`), BOM, überlange Verschachtelung.

### 6.4 Grenzen der OpenAI-Kompatibilität

§06: «begrenzte OpenAI-kompatible Text-Schnittstelle, keine vollständige Kompatibilität behaupten». Kompatibel sind Pfad (`/v1/chat/completions`, `/v1/models`), Bearer-Authentisierung, Grundform von Request und Response sowie die Hülle `{"error": {...}}`.

**Akzeptiert (Vertrag v1):**

| Feld | Regel |
|---|---|
| `model` | Alias einer freigegebenen Route, nie die Modell-ID des Providers |
| `messages[].role` | `user`, `assistant` |
| `messages[].content` | String, 1 bis 65536 Zeichen; URLs im Text bleiben Text und werden nie abgerufen |
| `max_tokens` | 1 bis 2048 |
| `stream` | nur `false` |
| `response_format` | nur `{"type": "text"}` (§06: «response_format ausser Text» ablehnen) |

**Abgelehnt mit 400 `INVALID_REQUEST`:**

| Gruppe | Beispiele | Grund |
|---|---|---|
| Rollen | `system`, `developer`, `tool`, `function` | §06: kein clientseitiger system/developer-Role im MVP |
| Werkzeuge | `tools`, `tool_choice`, `functions`, `function_call`, `parallel_tool_calls` | §06, P06 |
| Streaming | `stream: true`, `stream_options` | §06, P06 |
| Nicht-Text | Content-Part-Arrays, Bilder, Audio, Dateien, `modalities`, `audio` | §06 |
| Strukturierte Ausgabe | `response_format` mit `json_object` oder `json_schema` | §06 |
| Texttragende Zusatzfelder | `stop`, `user`, `metadata`, `messages[].name`, `prediction` | müssten als Text geprüft werden (§02 Schritt 4 «alle texttragenden Clientfelder»); im MVP nicht vorgesehen |
| Sampling und Sonstiges | `temperature`, `top_p`, `n`, `seed`, `presence_penalty`, `frequency_penalty`, `logprobs`, `logit_bias`, `store`, `service_tier`, `reasoning_effort`, `max_completion_tokens` | §06: «unbekannte Parameter ablehnen» |

**Was senden gängige OpenAI-Clients standardmässig?** Gemessen am 14.12.2026 offline gegen einen Mock-Transport (kein Netzverkehr), Paketversionen aus den Registries:

| Nr. | Client | Beobachtung |
|---|---|---|
| M2 | `openai` (PyPI) 3.69.1, Minimalaufruf | Body nur `{"model", "messages"}`. Header: `authorization`, `user-agent`, `accept`, `accept-encoding`, `content-type` und neun `x-stainless-*`-Header (Sprache, Paketversion, OS, Architektur, Runtime, Retry-Zähler, Read-Timeout). `OpenAI-Organization` und `OpenAI-Project` nur, wenn konfiguriert. |
| M3 | `openai` 3.69.1, Antwortverarbeitung | Zusätzliches Antwortfeld (`privacy`) ist lesbar. `x-request-id` wird als Request-ID übernommen. Aus dem Fehlerobjekt werden `code` und `message` gelesen; `type` und `param` dürfen fehlen. Status 403 → `PermissionDeniedError`. |
| M4 | `openai` 3.69.1, Verlauf | Wird das zurückgegebene Message-Objekt wieder in `messages` eingefügt, sendet das SDK nur `role` und `content`, solange die Gateway-Antwort nur diese Felder enthält. |
| M5 | `openai` 3.69.1, Retries | Standard `max_retries = 2`, Timeout 600 s (Connect 5 s). Eine 502-Antwort führt zu **3 Versuchen**. Mit Antwort-Header `x-should-retry: false` bleibt es bei **1 Versuch**. 403 wird nicht wiederholt. 429 mit `Retry-After: 3600` wird nicht wiederholt (SDK-Obergrenze 120 s). |
| M6 | `openai` (npm) 7.74.1, Quelltextdurchsicht | Standard 2 Retries, Timeout 10 Minuten, Retry bei 408/409/429/≥500, `x-should-retry` hat Vorrang. **Abweichend vom Python-SDK:** Ein `Retry-After` über 60 s wird ignoriert; das SDK wiederholt dann trotzdem nach kurzem Backoff (0.5 bis 8 s). Ein 429 mit `Retry-After: 3600` führt also zu 3 Versuchen, ausser `x-should-retry: false` ist gesetzt. Nicht ausgeführt, nur gelesen (`client.js`, Funktionen `shouldRetry` und `retryRequest`). |
| M7 | `langchain-openai` 1.8.10, `ChatOpenAI` Standard | Body `{"model", "stream": false, "messages"}`; `stream: false` wird immer gesendet. |
| M8 | `langchain-openai` 1.8.10 mit `max_tokens=500`, `temperature=0`, System-Nachricht | Sendet `max_completion_tokens: 500` (nicht `max_tokens`), `temperature: 0.0` und eine Nachricht mit `role: "system"`. |

Weitere Clients (Vercel AI SDK, LlamaIndex, Semantic Kernel, Low-Code-Werkzeuge) wurden nicht gemessen: Verhalten UNVERIFIZIERT.

**Folgerungen:**

1. Ein Minimalaufruf des offiziellen Python-SDK ist vertragskonform (M2). Mehr Kompatibilität darf nicht versprochen werden.
2. **System-Nachrichten sind die grösste Hürde.** Praktisch jede bestehende Integration sendet eine; M8 zeigt es für LangChain. Der Vertrag bleibt bei §06 (Ablehnung). Die Entwicklerdokumentation muss das als erste Einschränkung nennen; die serverseitige Systemvorlage ist der vorgesehene Ersatz. Eine Öffnung (System-Text als geprüfter, texttragender Input) wäre eine Produktentscheidung (OP-API-01, Option C).
3. **`max_completion_tokens`:** Die Typdefinition des Python-SDK bezeichnet `max_tokens` als «deprecated in favor of `max_completion_tokens`»; LangChain sendet nur noch den neuen Namen (M8). Ein Client, der ein Ausgabelimit setzt, scheitert damit an der strikten Ablehnung. **Vorschlag (nicht in der YAML-Datei):** `max_completion_tokens` als Alias mit denselben Grenzen akzeptieren; beide Felder zugleich → 400.
4. **`temperature`, `top_p`, `n`:** rein numerisch, nicht texttragend. **Vorschlag (nicht in der YAML-Datei):** `temperature` (0 bis 2), `top_p` (0 bis 1) und `n` (nur 1) zulassen und über die Allowlist-Payload weiterreichen, sofern die Route es erlaubt. Texttragende Felder (`stop`, `user`) bleiben abgelehnt.
5. **Automatische Retries der SDKs widersprechen §06** («Keine automatischen Retries nach unklarem Providerzustand»): Das Gateway wiederholt zwar nicht, das SDK des Kunden aber standardmässig zweimal bei 5xx (M5, M6). Das kann zu doppelter Übermittlung und Doppelabrechnung führen. Gegenmassnahme in 6.7.
6. Die `x-stainless-*`-Header und `User-Agent` enthalten Angaben zur Client-Umgebung. Sie werden nicht ausgewertet, nicht weitergeleitet und nicht protokolliert.
7. Die Antwort enthält bewusst nur `role` und `content`; damit funktioniert der übliche Verlaufsaufbau (M4). Felder wie `refusal`, `tool_calls`, `logprobs` oder `system_fingerprint` werden nie ausgegeben.
8. Der Fehlervertrag aus §06 ist mit der Fehlerbehandlung des SDK verträglich (M3); ein zusätzliches OpenAI-Feld `type` ist nicht nötig.

### 6.5 Fehlervertrag und Mapping Lifecycle → HTTP

Form gemäss §06: `{"error": {"code", "message", "request_id"}}`, ergänzt um das optionale Objekt `details` (API-ABW-02). Alle zehn Codes aus §06 sind enthalten. Vorgeschlagene Zusatzcodes (API-ABW-01): `METHOD_NOT_ALLOWED` (405), `CONFLICT` (409), `PRECONDITION_FAILED` (412), `UNSUPPORTED_MEDIA_TYPE` (415), `PRECONDITION_REQUIRED` (428), `INTERNAL_ERROR` (500), `SERVICE_UNAVAILABLE` (503). Ohne `INTERNAL_ERROR` gäbe es für unerwartete Fehler keine vertragliche Form, und Framework-Standardantworten könnten Details preisgeben.

`message` ist ein statischer Katalogtext ohne Platzhalter für Eingabewerte, standardmässig deutsch (Beispiel in §06); Sprache siehe OP-API-06. Clients verzweigen ausschliesslich über `code` und `details.reason`. RFC 9457 (Problem Details) wurde als Alternative geprüft und nicht gewählt, weil §06 die Form vorgibt und sie zur OpenAI-Fehlerhülle passt.

```mermaid
flowchart TD
  S["Eingang"] --> I1{"Grösse und Medientyp in Ordnung?"}
  I1 -- nein --> E413["413 PAYLOAD_TOO_LARGE oder 415"]
  I1 -- ja --> I2{"Authentisiert?"}
  I2 -- nein --> E401["401 UNAUTHENTICATED"]
  I2 -- ja --> I3{"Scope vorhanden?"}
  I3 -- nein --> E403A["403 FORBIDDEN"]
  I3 -- ja --> I4{"Rate, Parallelität, Budget frei?"}
  I4 -- nein --> E429["429 RATE_LIMITED"]
  I4 -- ja --> V{"JSON und Schema strikt gültig?"}
  V -- nein --> E400["400 INVALID_REQUEST"]
  V -- ja --> M{"Modellalias freigegeben?"}
  M -- nein --> E403A
  M -- ja --> P{"Policy-Snapshot und Auditstart?"}
  P -- "technischer Fehler" --> E503S["503 SERVICE_UNAVAILABLE"]
  P -- "keine aktive Policy" --> E403B["403 POLICY_BLOCKED"]
  P -- ja --> D{"Lokale Prüfung abgeschlossen?"}
  D -- "Timeout, Ausfall, Überlast" --> E503P["503 PRIVACY_UNAVAILABLE"]
  D -- "nicht analysierbar" --> E403B
  D -- ja --> R{"Entscheid"}
  R -- block --> E403B
  R -- "allow, pseudonymize, redact" --> G{"Transformation und Egress-Recheck eindeutig?"}
  G -- nein --> E403B
  G -- ja --> X["Provideraufruf"]
  X -- "Fehler oder ungültige Antwort" --> E502["502 PROVIDER_ERROR"]
  X -- "Zeitüberschreitung" --> E504["504 PROVIDER_TIMEOUT"]
  X -- "Antwort vollständig" --> O{"Output-Prüfung"}
  O -- block --> E403C["403 POLICY_BLOCKED, stage output"]
  O -- "technischer Fehler" --> E503O["503 PRIVACY_UNAVAILABLE, Antwort zurückgehalten"]
  O -- bestanden --> AU{"Auditabschluss geschrieben?"}
  AU -- nein --> E500["500 INTERNAL_ERROR, Antwort zurückgehalten"]
  AU -- ja --> OK["200 mit geprüfter Antwort"]
```

Zuordnung zu den Schritten des Request Lifecycle (Master v0.2 §02) und zu «Fail closed» (§03); `pd` = `details.provider_dispatched`:

| Schritt | Situation | HTTP / Code | `details.reason` | pd | Herkunft |
|---|---|---|---|---|---|
| 1 | Body grösser als 64 KiB | 413 `PAYLOAD_TOO_LARGE` | – | false | §06 |
| 1 | falscher Medientyp, `Content-Encoding` | 415 `UNSUPPORTED_MEDIA_TYPE` | – | false | V |
| 1 | Credentials fehlen, ungültig, abgelaufen, widerrufen | 401 `UNAUTHENTICATED` | – | false | §06 |
| 1 | Scope fehlt, CSRF-Prüfung fehlgeschlagen, Tenant nicht gewählt | 403 `FORBIDDEN` | `INSUFFICIENT_SCOPE`, `CSRF_CHECK_FAILED`, `TENANT_SELECTION_REQUIRED` | false | §06 |
| 1 | Rate-, Parallelitäts- oder Budgetlimit | 429 `RATE_LIMITED` + `Retry-After` | `RATE_LIMIT`, `CONCURRENCY_LIMIT`, `BUDGET_EXHAUSTED` | false | §06 |
| 2 | JSON fehlerhaft, Duplikat, unbekanntes Feld, nicht unterstützte Funktion, Limit | 400 `INVALID_REQUEST` | `MALFORMED_JSON`, `DUPLICATE_KEY`, `UNKNOWN_FIELD`, `UNSUPPORTED_FEATURE`, `INVALID_VALUE`, `LIMIT_EXCEEDED` | false | §06 |
| 3 | Modellalias unbekannt, nicht freigegeben oder Route deaktiviert | 403 `FORBIDDEN` | `MODEL_NOT_APPROVED` | false | V (API-ABW-14) |
| 3 | Policy-Snapshot technisch nicht ladbar | 503 `SERVICE_UNAVAILABLE` | – | false | V |
| 3 | keine aktive Policy für Mandant/Route | 403 `POLICY_BLOCKED` | `NO_ACTIVE_POLICY` | false | V |
| 3/8 | Auditstart nicht schreibbar (§04) | 503 `SERVICE_UNAVAILABLE` | – | false | V |
| 4 | Detector-Timeout, OOM, nicht erreichbar, Warteschlange voll | 503 `PRIVACY_UNAVAILABLE` | – | false | §06 |
| 4 | Sprache unbekannt oder nicht unterstützt | 403 `POLICY_BLOCKED` | `UNSUPPORTED_LANGUAGE` | false | V |
| 4 | Klassifikator-Resultat ungültig, widersprüchlich, abgeschnitten; Überlänge; nicht analysierbare Kodierung | 403 `POLICY_BLOCKED` | `NOT_ANALYZABLE` | false | V (API-ABW-24) |
| 4 | Regel verlangt BLOCK, `uncertain: block`, unbekannter Inhalt | 403 `POLICY_BLOCKED` | `POLICY_RULE` | false | §06 |
| 5 | Offset-/Mappingfehler, Egress-Recheck findet Resttreffer | 403 `POLICY_BLOCKED` | `NOT_ANALYZABLE` | false | V |
| 6 | Verbindungsaufbau scheitert, Circuit Breaker offen | 502 `PROVIDER_ERROR` | – | false | §06 |
| 6/7 | Provider antwortet mit Fehler | 502 `PROVIDER_ERROR` | bei Provider-429: `PROVIDER_RATE_LIMITED` | true | §06 |
| 6/7 | keine vollständige Antwort innert Frist | 504 `PROVIDER_TIMEOUT` | – | true (false nur bei Timeout im Verbindungsaufbau) | §06 |
| 7 | Antwort mit ungültigem Schema, Toolcall, nicht unterstütztem Typ | 502 `PROVIDER_ERROR` | – | true | §06, §03 Output |
| 7 | Antwort enthält neue sensible Daten, Policy verlangt Block | 403 `POLICY_BLOCKED`, `stage: output` | `POLICY_RULE` | true | V |
| 7 | Output-Filter technisch ausgefallen | 503 `PRIVACY_UNAVAILABLE` | – | true | V |
| 8 | Auditabschluss scheitert nach Versand (§04, T14) | 500 `INTERNAL_ERROR`, Antwort zurückgehalten | – | true | V |
| 8 | Erfolg | 200 | – | – | §06 |

Begründung für API-ABW-24: Ein ungültiges Klassifikator-Resultat hängt meist vom Inhalt ab; ein Retry mit identischem Text hilft selten. 503 würde Retries der SDKs auslösen (M5) und die lokale Inferenz unter Last zusätzlich belasten. Deshalb 503 nur für technische Nichtverfügbarkeit. Die Grenze zwischen beiden Fällen legt der Local-AI-Spike fest (offener Punkt für Track local-ai).

Fremde und nicht existierende Ressourcen sind auf allen Pfaden mit ID ununterscheidbar: 404 `NOT_FOUND` (§06). Eine Provider-Fehlermeldung wird nie weitergereicht, auch nicht gekürzt.

### 6.6 Rate-Limit-Header und `Retry-After`

- **429 `RATE_LIMITED` trägt immer `Retry-After`** (§06), ausschliesslich in ganzen Sekunden. Die Datumsform wird nicht verwendet, damit Uhrenabweichungen keine Rolle spielen.
- `details.reason` unterscheidet `RATE_LIMIT`, `CONCURRENCY_LIMIT` und `BUDGET_EXHAUSTED` (P08 Rate-/Budgetlimits), damit die UI «zu viele Anfragen» von «Budget aufgebraucht» trennen kann, ohne einen neuen Code einzuführen. Bei Budgeterschöpfung ist `Retry-After` die Zeit bis zum Periodenwechsel.
- Das Python-SDK befolgt `Retry-After` bis 120 s und wiederholt bei grösseren Werten nicht (M5). Das Node-SDK dagegen ignoriert Werte über 60 s und wiederholt nach kurzem Backoff (M6). Damit ein erschöpftes Budget keine Retry-Kaskade auslöst, trägt jede 429-Antwort mit `BUDGET_EXHAUSTED` oder mit `Retry-After` über 60 s zusätzlich `X-Should-Retry: false` (Vorschlag, API-ABW-09). Kurze Rate-Limit-Wartezeiten bleiben wiederholbar; sie verursachen keine Doppelabrechnung, weil vor dem Providerversand abgelehnt wird.
- 503 und 502 dürfen `Retry-After` tragen (optional), z. B. bei geöffnetem Circuit Breaker.
- **Keine proaktiven Rate-Limit-Header im MVP (Empfehlung).** Gründe: (a) Die IETF-Felder `RateLimit` und `RateLimit-Policy` sind noch ein Internet-Draft (draft-ietf-httpapi-ratelimit-headers-12, läuft am 24.05.2027 ab), kein RFC. (b) Es wirken mehrere Limit-Dimensionen (Schlüssel, Benutzer, Mandant, Tokens, Budget, Parallelität); ein einzelner Restwert wäre irreführend. (c) Restwerte mandantenweiter Limits würden einzelnen Mitgliedern Rückschlüsse auf die Nutzung anderer erlauben, was dem Grundsatz «keine individuellen Produktivitätsprofile» (§07) und «keine verdeckte Mitarbeitendenüberwachung» (§01) zuwiderläuft. Verbrauchswerte bleiben dem aggregierten `GET /api/v1/usage` vorbehalten (OP-API-08).
- Konkrete Limitwerte, Zählfenster und atomare Zählung sind nicht Teil des Vertrags (COST-01, T11).

### 6.7 Idempotenz und Retry-Hinweise

§06: keine persistente Response-Idempotency-Cache im MVP; mögliche Doppelabrechnung bei Client-Retry dokumentieren. Ein Idempotenz-Cache für Completions müsste Antworten speichern und verstiesse gegen «kein persistenter Prompt-/Antwortspeicher».

| Operation | Verhalten bei Wiederholung | Hinweis für Clients |
|---|---|---|
| `POST /v1/chat/completions` | **nicht idempotent**; jeder Aufruf kann einen Provideraufruf und Kosten auslösen | Retry nur, wenn `details.provider_dispatched = false`. Bei `true` oder clientseitigem Timeout: Retry kann doppelt übermitteln und doppelt abrechnen. |
| `POST /api/v1/privacy/preview` | wiederholbar (keine Seiteneffekte ausser Audit und Limitzähler) | Retry bei 503 zulässig |
| alle `GET` | sicher wiederholbar | – |
| `POST /api/v1/policies` | nicht idempotent; Wiederholung erzeugt einen weiteren Entwurf | Entwürfe sind wirkungslos bis zur Aktivierung; Dubletten am `digest` erkennbar |
| `POST …/activate` | durch `If-Match` geschützt: nach Erfolg ändert sich der ETag, ein blinder Retry liefert 412 | nach 412 Zustand neu lesen |
| `POST /api/v1/service-accounts` | Name pro Mandant eindeutig; Wiederholung liefert 409 `CONFLICT` | 409 nach Timeout bedeutet: bereits angelegt |
| `POST …/keys` | nicht idempotent; bei verlorener Antwort existiert ein Schlüssel mit unbekanntem Secret | Schlüsselliste prüfen, verwaisten Schlüssel widerrufen. Ein Idempotenz-Cache müsste das Secret speichern und ist ausgeschlossen. |
| `DELETE /api/v1/keys/{key_id}` | idempotent: erneuter Widerruf liefert 204 | bewusst ohne `If-Match` (Notfallwiderruf darf nicht an einer Vorbedingung scheitern) |
| `POST /api/v1/provider-configs` | Name pro Mandant eindeutig; Wiederholung liefert 409 | – |
| `PUT /api/v1/me/tenant` | idempotent | – |

**Signalisierung (Vorschlag, API-ABW-02 und API-ABW-09):**

- `error.details.provider_dispatched` (boolean) auf Fehlern von `POST /v1/chat/completions`: `false` = es wurde keine Providerverbindung geöffnet; `true` = die transformierte Anfrage wurde übermittelt oder könnte übermittelt worden sein. Derselbe Wert steht im Audit.
- Antwort-Header `X-Should-Retry: false` auf allen Fehlern mit `provider_dispatched = true` sowie auf 429-Antworten nach 6.6. Die offiziellen OpenAI-SDKs für Python (M5, ausgeführt) und Node (M6, Quelltext) verzichten dann auf den automatischen Retry. Der Header ist kein Standard, sondern eine Konvention dieser SDKs; andere Clients ignorieren ihn. Er ersetzt nicht den Hinweis in der Entwicklerdokumentation (`max_retries=0` setzen oder Doppelabrechnung in Kauf nehmen).
- Das Gateway selbst wiederholt Provideraufrufe nur, wenn die Anfrage eindeutig nicht gesendet wurde (§06), und nie auf eine andere Route (§02 «kein automatischer Regionswechsel», T10).

### 6.8 Preview-Endpunkt als Detektions-Orakel

`POST /api/v1/privacy/preview` gibt Entscheid, Kategorienzählung und, falls nicht blockiert, den transformierten Text zurück (§06). Der transformierte Text zeigt exakt, was erkannt wurde und was nicht.

**Risiko (RISK-API-02):** Wer den Endpunkt nutzen darf, kann systematisch Schreibweisen suchen, die der Erkennung entgehen (z. B. Trennzeichen in Kennnummern), ohne Providerkosten und mit rascher Rückmeldung. Betroffen sind kompromittierte Konten, Insider und böswillige Mandanten (§04 Angreifer). Die Erkennung ist nicht vollständig (§04 Grenzen); das Orakel senkt den Aufwand, ihre Lücken zu finden. Die Data Plane ist ein schwächeres Orakel desselben Typs (Entscheid-Header, Block-Details, Platzhalter in der Antwort).

**Gegenmassnahmen im Vertrag:**

| Massnahme | Umsetzung |
|---|---|
| Eigener Scope | `privacy:preview`, getrennt von `chat:invoke` (§06 «separater Scope») |
| Kein Detailkanal | nur `decision`, `category_counts`, `transformed_text`; keine Offsets, Treffertexte, Konfidenzen, Schwellen, Regel-IDs, kein Blockgrund |
| Eigenes, strengeres Rate-Limit | je Akteur und je Mandant, getrennt vom Chat-Limit (§06 «Rate-limited»); Werte legt COST-01 fest |
| Audit jeder Abfrage | `preview.completed` / `preview.failed` mit Entscheid und Kategorienzählung, ohne Text |
| Gleicher Erkennungspfad | dieselbe Policy- und Modellversion wie die Data Plane; `model` ist Pflicht, damit die effektive Policy der Route gilt |
| Keine Persistenz, kein Cache | `Cache-Control: no-store`, kein Provideraufruf |
| Fail closed | bei Ausfall der Prüfung 503, nie ein «ungeprüft durchgelassen» |

**Gegenmassnahmen ausserhalb des Vertrags (Empfehlung an Track sec/ops):** Alarm auf ungewöhnliche Preview-Volumen je Akteur; Servicekonten erhalten den Scope nur auf ausdrückliche Zuweisung; mandantenweise abschaltbar.

**Grenze der Gegenmassnahmen:** Eine Erkennung von Sondierungsmustern über ähnliche Texte ist nicht möglich, weil weder Texte noch Prompt-Hashes gespeichert werden dürfen (§04). Es bleibt bei mengenbasierter Erkennung. Das Restrisiko ist zu akzeptieren oder der Endpunkt ist auf Rollen mit Policy-Verantwortung zu beschränken (OP-API-03).

### 6.9 Tenant-Auswahl bei Mehrfach-Mitgliedschaft

§06: «bei mehreren Tenants nur explizite Auswahl mit serverseitiger Prüfung»; P02: Zuordnung «nicht aus Client-Headern».

| Option | Beschreibung | Bewertung |
|---|---|---|
| A (im Vertrag) | Tenant an die Session gebunden: `PUT /api/v1/me/tenant` mit `tenant_id`; Server prüft die aktive Mitgliedschaft, rotiert die Session-ID, schreibt `session.tenant_selected` | kein Tenant-Wert pro Request, damit keine IDOR-Fläche; erfüllt P02 wörtlich. Nachteil: zwei Browser-Tabs teilen sich den aktiven Mandanten (RISK-API-06). |
| B | Header `X-Tenant-Id` pro Request, serverseitig gegen Mitgliedschaften validiert | widerspricht dem Wortlaut von P02; jeder Request trägt einen manipulierbaren Selektor |
| C | Tenant im Pfad (`/api/v1/tenants/{id}/…`) | ändert alle Pfade aus §06; jede Route braucht die Mitgliedschaftsprüfung |
| D | Tenant über Hostname (Subdomain je Mandant) | abhängig vom Deployment; für On-Prem unnötig |

Festlegungen zu Option A:

- **API-Keys:** Ein Servicekonto gehört genau einem Mandanten; es gibt keine Auswahl.
- **Eine aktive Mitgliedschaft:** wird beim Login automatisch gewählt.
- **Mehrere Mitgliedschaften, keine Auswahl:** Nur `GET /api/v1/me` und `PUT /api/v1/me/tenant` funktionieren; alles andere liefert 403 `FORBIDDEN` mit `details.reason: TENANT_SELECTION_REQUIRED`. Es gibt keinen stillen Standardmandanten.
- **Fremder Mandant:** 404 `NOT_FOUND`, ununterscheidbar von «existiert nicht».
- `GET /api/v1/me` liefert `active_tenant_id`; die UI zeigt den aktiven Mandanten dauerhaft an und prüft ihn vor zustandsändernden Aktionen.

### 6.10 Versionierung und Deprecation

- **Major-Version im Pfad** (`/v1`, `/api/v1`), wie in §06. Der Vertrag trägt zusätzlich eine SemVer-Nummer in `info.version` (heute 0.1.0; 1.0.0 mit der Freigabe für den Pilot).
- **Kompatible Änderungen (Minor):** neue Endpunkte, neue optionale Request-Felder, neue Antwortfelder, neue Werte in offenen Katalogen (`event_type`).
- **Inkompatible Änderungen (neue Major-Version, neuer Pfad):** Entfernen oder Umbenennen von Feldern, strengere Validierung, geänderte Bedeutung von Codes, neue Pflichtfelder.
- **Spannung strikte Schemas vs. Evolvierbarkeit (RISK-API-07):** Request-Schemas sind geschlossen und werden durchgesetzt. Antwort-Schemas sind ebenfalls geschlossen, als Zusicherung des Servers (Contract-Test: der Server gibt nichts Undeklariertes aus). Clients sollen trotzdem tolerant lesen: unbekannte Antwortfelder und unbekannte Werte offener Kataloge ignorieren. Neue Werte in geschlossenen Enums (`ErrorCode`, `PrivacyDecision`) gelten als inkompatibel.
- **Ankündigung:** `deprecated: true` im Vertrag, Antwort-Header `Deprecation` (RFC 9745, März 2025, Standards Track) und `Sunset` (RFC 8594, Mai 2019, Informational), Eintrag im Changelog. Vorschlag für die Mindestfrist: sechs Monate ab Ankündigung, sobald v1 freigegeben ist; vor 1.0.0 keine Stabilitätszusage (OP-API-07).
- **Sicherheitsausnahme:** Eine Änderung, die eine Sicherheitsinvariante wiederherstellt, darf ohne Frist erfolgen (Charter 3.8: Security-Invarianten gehen vor).
- **Generierter Client:** Der TypeScript-Client der Web-UI wird aus dem Vertrag erzeugt (§02 «OpenAPI-generierter Client»); die CI prüft Drift zwischen Vertrag, Server und Client (API-05, API-10).

### 6.11 Pagination und ETag/If-Match

**Cursor-Pagination** (§06 für Policies und Audit; im Vertrag auch für Servicekonten, Schlüssel und Provider-Konfigurationen):

- Parameter `limit` (1 bis 100, Standard 50) und `cursor`; Antwort `{"data": [...], "next_cursor": "…" | null}`.
- Der Cursor ist opak, serverseitig an Mandant, Endpunkt und Filterwerte gebunden und integritätsgeschützt. Ein manipulierter, fremder oder abgelaufener Cursor liefert 400 (`INVALID_CURSOR`); er kann nie in einen anderen Mandanten führen (T05).
- Sortierung absteigend nach Zeit mit eindeutigem Tie-Breaker (Keyset, passend zu den Indizes `(tenant_id, created_at)` in §05). Keine Gesamtzahl in der Antwort.
- `GET /v1/models` bleibt ohne Cursor in der OpenAI-Listenform; `GET /api/v1/usage` ist durch den Datumsbereich (maximal 366 Tage) begrenzt.

**ETag/If-Match** (§06: «concurrency via Version/If-Match bei veränderbaren Ressourcen»): Unter den Endpunkten aus §06 ist nur die Policy-Aktivierung eine zustandsändernde Operation mit Wettlaufrisiko. Policies selbst sind unveränderlich, veränderlich ist ihr Lebenszyklus (`draft` → `active` → `superseded`).

```mermaid
sequenceDiagram
  participant A as Autor
  participant F as Freigeber
  participant G as Gateway
  A->>G: POST /api/v1/policies
  G-->>A: 201 Entwurf mit ETag e1
  F->>G: GET Policy
  G-->>F: 200 mit ETag e1 und relaxes_active_policy
  F->>G: POST activate mit If-Match e1
  alt ETag aktuell und Vier-Augen-Regel erfüllt
    G-->>F: 200 Aktivierung mit neuem ETag e2
  else Zustand oder aktive Basis geändert
    G-->>F: 412 PRECONDITION_FAILED
  else Lockerung und Freigeber ist Autor
    G-->>F: 403 FORBIDDEN mit FOUR_EYES_REQUIRED
  else If-Match fehlt
    G-->>F: 428 PRECONDITION_REQUIRED
  end
```

- Der ETag deckt den Lebenszyklus der Policy **und** die Identität der aktuell aktiven Policy desselben Aktivierungsbereichs ab. Damit schlägt die Aktivierung fehl, wenn zwischen Prüfung und Freigabe eine andere Version aktiv wurde. Das ist wesentlich, weil die Einstufung «Lockerung» relativ zur aktiven Version gilt (§03 «Vier-Augen-Prinzip für produktive Lockerungen»).
- Ob eine Aktivierung eine Lockerung ist, berechnet der Server deterministisch und zeigt es vorab in `relaxes_active_policy`. Der Client kann es nicht behaupten oder übersteuern (§04 «kein User-Override»).
- Rollback ist eine neue Aktivierung einer älteren Version (§07) und unterliegt denselben Regeln; führt er zu einer Lockerung, gilt die Vier-Augen-Regel.
- `If-Match: *` wird nicht akzeptiert. `activate` hat keinen Request-Body, insbesondere keinen Freitext (Freitext im Admin-Audit wäre ein Weg für Personendaten).
- Für `DELETE /api/v1/keys/{key_id}` gilt bewusst keine Vorbedingung (6.7). Weitere veränderbare Ressourcen (Servicekonto deaktivieren, Provider-Secret rotieren) fehlen in §06 (GAP-API-09, GAP-API-10); kommen sie hinzu, gilt für sie die If-Match-Pflicht.

## 7. Abweichungen und Präzisierungen gegenüber §06

Jeder Eintrag ist ein **Vorschlag**. «YAML» = im Vertragsentwurf enthalten (mit `x-deviation` markiert, soweit es ein eigenständiges Element ist, siehe Leseregel in Abschnitt 1); «nur Doku» = bewusst nicht im Vertrag.

| ID | Vorschlag | Begründung | Ort |
|---|---|---|---|
| API-ABW-01 | Zusatzcodes `METHOD_NOT_ALLOWED`, `CONFLICT`, `PRECONDITION_FAILED`, `UNSUPPORTED_MEDIA_TYPE`, `PRECONDITION_REQUIRED`, `INTERNAL_ERROR`, `SERVICE_UNAVAILABLE` | §06 verlangt If-Match, nennt aber keine Codes dafür; ohne 500 keine vertragliche Form für unerwartete Fehler; Auditstart-Ausfall ist kein Privacy-Ausfall | YAML |
| API-ABW-02 | Optionales `error.details` (`reason`, `param`, `stage`, `category_counts`, `provider_dispatched`) | §07 braucht Kategorien bei Block; Entwickler brauchen «klare Fehler» (§01 Personas); Retry-Sicherheit (6.7) | YAML |
| API-ABW-03 | Validierungsfehler als 400 statt Framework-Standard 422; statische Meldungen; keine Rückgabe von Werten oder unbekannten Feldnamen | §06 «400 INVALID_REQUEST», «Keine Rohpayloads»; Messung M1 | YAML |
| API-ABW-04 | Scopes der Data Plane: `chat:invoke`, `models:read`, `privacy:preview` | §06 nennt Scopes nur für die Control Plane; §04 verlangt «API-Scopes» für Servicekonten | YAML |
| API-ABW-05 | Verwaltungs-Scopes nur per Session; Servicekonten höchstens `chat:invoke`, `models:read`, `privacy:preview`, `audit:read`, `usage:read` | MFA für Admins (§04) ist mit Schlüsseln nicht durchsetzbar; Begrenzung des Schadens bei Schlüsselverlust | YAML |
| API-ABW-06 | `X-Privacy-Decision`: ein Wert, stärkste Aktion über Eingabe und Ausgabe; fehlt ohne Entscheid | §06 nennt nur den Headernamen | YAML |
| API-ABW-07 | `X-Policy-Version` als opake Kennung | Identität und Versionierung der Policy sind offen (GAP-API-06) | YAML |
| API-ABW-08 | Optionales Antwortobjekt `privacy` (Entscheid und Zählung je Stufe) | §07 «Zeige Kategorien»; Header allein tragen keine Zählung | YAML |
| API-ABW-09 | Antwort-Header `X-Should-Retry: false` nach Providerversand und bei 429 mit `BUDGET_EXHAUSTED` oder `Retry-After` über 60 s | SDK-Standard-Retries (M5, M6) gegen §06 «keine automatischen Retries»; Node-SDK ignoriert lange `Retry-After`-Werte (M6) | YAML |
| API-ABW-10 | `GET /api/v1/policies/{policy_id}` mit ETag; `activate` verlangt `If-Match`, hat keinen Body | §06 verlangt If-Match, bietet aber keinen Weg, einen ETag zu lesen | YAML |
| API-ABW-11 | `PUT /api/v1/me/tenant` für die explizite Tenant-Auswahl | §06 verlangt die Auswahl, definiert keinen Endpunkt | YAML |
| API-ABW-12 | `GET /api/v1/service-accounts`, `GET /api/v1/service-accounts/{id}/keys` | §07 «API Keys»-Ansicht; ohne Liste ist kein gezielter Widerruf möglich | YAML |
| API-ABW-13 | Audit-Filter `decision` (für «Action»), `event_type`, `stream`, `request_id`; Zeitfenster höchstens 31 Tage, Standard 24 Stunden | «Action» ist mehrdeutig (GAP-API-04); Index `(tenant_id, request_id)` in §05; begrenzte Abfragekosten | YAML |
| API-ABW-14 | Unbekannter oder nicht freigegebener Modellalias → 403 `FORBIDDEN`, ununterscheidbar | keine Aufzählung fremder Aliases; T07 «unapproved model … blockiert» | YAML |
| API-ABW-15 | Letzte Nachricht muss `user` sein; `content` nur als String; `response_format` nur `{"type":"text"}` | eindeutige Semantik; Content-Parts würden Nicht-Text-Typen öffnen | YAML |
| API-ABW-16 | Preview: `model` ist Pflicht; blockiertes Ergebnis ist HTTP 200 mit `decision: block` | effektive Policy hängt von der Route ab; §06 «transformed_text bei nicht blockiertem Ergebnis» beschreibt ein Ergebnis, keinen Fehler | YAML |
| API-ABW-17 | Provider-Konfiguration mit `endpoint_ref` statt URL; Status `pending_review` nach Anlage | §05 `endpoint_ref`; §04 SSRF «feste Providerendpunkte»; §09 «Bei fehlender Prüfung Route deaktiviert lassen» | YAML |
| API-ABW-18 | `category_counts` nach den acht Datenklassen aus §03; `PolicyDefinition` als provisorisches, geschlossenes Schema mit `schema_version` statt `version` | zwei Taxonomien in §03 (GAP-API-05); `version` kollidiert mit der Policy-Version | YAML |
| API-ABW-19 | 429 mit `details.reason` inkl. `BUDGET_EXHAUSTED`; `Retry-After` nur in Sekunden | P08 Budgetlimits ohne eigenen Code in §06 | YAML |
| API-ABW-20 | Nur `application/json` in UTF-8; kein `Content-Encoding`; unbekannte Query-Parameter → 400 | Limit muss für verarbeitete Bytes gelten; «unbekannte Felder ablehnen» konsequent | YAML |
| API-ABW-21 | Schlüsselformat `gwk_<8 Zeichen>_<43 Zeichen base64url>`; Ablauf Pflicht, höchstens 365 Tage | §04: ≥ 256 Bit Entropie, Präfix persistiert, «kurzlebige Credentials»; ein erkennbares Präfix erlaubt dem eigenen Secret-Scanner, Gateway-Schlüssel in Prompts zu finden | YAML |
| API-ABW-22 | Usage mit optionalen `decision_counts` und `category_counts` | §07 Dashboard (Blockrate, redigierte Kategorien); `usage_daily` in §05 führt sie nicht (GAP-API-11) | YAML |
| API-ABW-23 | Mitgliedschaft mit `roles` (Liste) und zusätzlicher Rolle `policy_approver` | §04 «zweiter berechtigter Freigeber»; §05 hat nur ein Feld `role` | YAML |
| API-ABW-24 | Ungültiges Klassifikator-Resultat → 403 `POLICY_BLOCKED` (`NOT_ANALYZABLE`) statt 503; Output-Block → 403 mit `stage: output` | 6.5; keine Retry-Last durch SDKs | YAML |
| API-ABW-25 | Health-Antwort nur `{"status": …}`; keine Authentisierung, nur internes Netz | §06 «intern; keine Konfigdetails» | YAML |
| API-ABW-26 | Preview nach `/v1/privacy/preview` verschieben | Preview trägt Rohtext und liegt in §06 unter «Data Plane», aber unter dem Präfix der Control Plane; Netz- und Logging-Regeln (§02) wären mit Präfixen einfacher. Im Vertrag steht unverändert der Pfad aus §06. | nur Doku |
| API-ABW-27 | `route_kind` (`external`/`local`) in der Modellliste | Nutzende sollen sehen, ob Text das Haus verlässt (§08 «Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung») | YAML |
| API-ABW-28 | `DELETE /api/v1/keys/{key_id}` idempotent und ohne `If-Match` | §04 «sofortiger Widerruf» | YAML |
| API-ABW-29 | `max_completion_tokens` als Alias; `temperature`, `top_p`, `n = 1` zulassen | 6.4, Messungen M7/M8; erweitert die Eingabefläche | nur Doku |
| API-ABW-30 | `adapter_type` zusätzlich `anthropic`, `google_gemini`, `demo_offline` (lokale Simulation ohne Netzwerk) | §01 P05 nennt nur zwei OpenAI-kompatible Adapter; die verbindlichen Ergänzungen des Inhabers (Charter Abschnitt 9: Mehranbieter-Ziel, schmale Adapter pro Anbieter) und der Demo-Schnitt D1 (Charter Abschnitt 13: Adapter für OpenAI, Anthropic, Google Gemini, Demo-Anbieter als Standard) brauchen weitere Werte. Kein automatischer Wechsel zwischen Adaptern. | YAML |

## 8. Lücken und Widersprüche der Spezifikation

| ID | Lücke oder Widerspruch | Spec-Stelle | Vorschlag |
|---|---|---|---|
| GAP-API-01 | Keine Endpunkte für Model Routes (Anlegen, Freigeben, Verbindungstest) | §05 `model_routes`, §07 «Model Routes» vs. §06 | Endpunkte ergänzen (API-12); ohne sie ist `GET /v1/models` nicht befüllbar |
| GAP-API-02 | Keine Endpunkte für Organisation, Mitglieder, Einladungen, Teams | §07 Navigation und User Journey Schritt 1, §05 `memberships`, `teams` | Mindestumfang entscheiden (OP-API-10) |
| GAP-API-03 | Login, Callback, Logout und Ausgabe des CSRF-Tokens fehlen | §04 Auth, §07 UX Acceptance | im Frontend/BFF-ADR festlegen und im Vertrag nachtragen |
| GAP-API-04 | Filter «Action» mehrdeutig: Privacy-Aktion oder Admin-Aktion | §06 Audit, §04 Allowlist `action`, §05 `decision` und `admin_events.action` | API-ABW-13 |
| GAP-API-05 | Zwei Taxonomien: Datenklassen (Tabelle) und Entitäten (Policy-Format, z. B. `CH_AHV`, `EMAIL`, `IBAN`) ohne Abbildung | §03 | Abbildung Entität → Datenklasse durch Track privacy; bis dahin API-ABW-18 |
| GAP-API-06 | Policy-Identität unklar: Verhältnis `id`/`version`, Bedeutung von `scope_id`, Version des Plattform-Minimums in `X-Policy-Version` | §05 `policies`, `policy_activations`; §03 Policy-Format | ADR zum Policy-Modell; Header bleibt opak |
| GAP-API-07 | Fehlercodes für 405, 409, 412, 415, 428, 500 und generisches 503 fehlen | §06 Fehlervertrag | API-ABW-01 |
| GAP-API-08 | Zuordnung der Fail-closed-Fälle zu HTTP fehlt (Sprache unbekannt, keine Policy, Output-Block, Auditabschlussfehler) | §03 Fail closed, §04 Audit und Fehler | Tabelle in 6.5 |
| GAP-API-09 | Provider-Konfiguration ohne Ändern, Secret-Rotation, Freigabe, Deaktivierung | §06 vs. §04 «Rotation», §05 `approved_at`, Runbook «Provider deaktivieren» (§08) | Endpunkte ergänzen (API-12) |
| GAP-API-10 | Servicekonto nicht deaktivierbar, Scopes nicht änderbar; unter §06 existiert praktisch keine «veränderbare Ressource» für If-Match | §06 | Endpunkte ergänzen (API-12) |
| GAP-API-11 | Dashboard-Kennzahlen (Blockrate, redigierte Kategorien, Providerstatus) nicht aus `usage_daily` ableitbar | §07 Dashboard vs. §05 | Aggregat erweitern (Track db), API-ABW-22 |
| GAP-API-12 | P10 (Should) ohne Endpunkte: Dry-run, Policy-Vergleich, CSV-Export | §01 P10, §07 Policy Editor und Audit | nach MVP-Kern einplanen; Export mit Schutz vor CSV-Formel-Injection |
| GAP-API-13 | «OpenAI-kompatibel» vs. Ablehnung von `system` und unbekannten Parametern: gängige Clients scheitern | §06, P05/P06; Messungen M7/M8 | OP-API-01 |
| GAP-API-14 | «Gateway-Token»: unklar, ob auch OIDC-JWT als Bearer gilt | §06 Auth, T06 | Annahme: nur API-Keys; im IdP-ADR bestätigen |
| GAP-API-15 | Preview: Auswahl von Policy/Route und «explizit erlaubte lokale Low-Risk-Textvorschau» nicht definiert | §06 | API-ABW-16, OP-API-03 |
| GAP-API-16 | Sprache der Fehlermeldungen nicht festgelegt (Beispiel deutsch, UI DE/EN) | §06, §07 | OP-API-06 |
| GAP-API-17 | Löschaufträge und Offboarding ohne API | §05 `deletion_jobs` | vorerst Betriebsprozess; später API |
| GAP-API-18 | «Konfigurierbare Startlimits»: wer konfiguriert in welchem Rahmen; Eingabelimit in Zeichen oder Tokens fehlt | §06, §02 Schritt 2 | 4.4; Eingabelimit nach Local-AI-Spike |
| GAP-API-19 | Preview liegt unter `/api/v1`, gehört aber zur Data Plane | §06, §02 «getrennte Routen … Netzwerkregeln» | API-ABW-26 |
| GAP-API-20 | Zeitpunkt des Audit-Startereignisses (Request-Beginn oder unmittelbar vor Egress) nicht festgelegt | §04, §02 Schritt 8 | mit AUD-01 klären; Vertrag verlangt nur «spätestens vor Providerversand» |
| GAP-API-21 | Demo-Schnitt D1 braucht Vertragsteile, die fehlen: (a) Anmeldung und Abmeldung des lokalen Demo-Administrators (Passwort aus Konfiguration, kein OIDC) und Ausgabe des CSRF-Tokens; (b) Freigabe einer Provider-Konfiguration und Anlage einer Modellroute, sonst bleibt `GET /v1/models` leer und jede Completion endet mit `MODEL_NOT_APPROVED`; (c) Vier-Augen-Regel: D1 hat einen einzigen Administrator und ausdrücklich kein Vier-Augen-Rollenmodell, der Vertrag verlangt für Lockerungen einen zweiten Freigeber (403 `FOUR_EYES_REQUIRED`) | Charter Abschnitt 13 (D1) vs. §06; GAP-API-01, -03, -09 | vor der D1-Umsetzung (a) und (b) als markierte Vorschläge in den Vertrag aufnehmen (Vertrag zuerst, dann Code); (c) siehe OP-API-13 |

Risiken aus Sicht des Vertrags:

| ID | Risiko | Schwere | Massnahme |
|---|---|---|---|
| RISK-API-01 | Doppelte Übermittlung und Doppelabrechnung durch automatische SDK-Retries | hoch | 6.7: `provider_dispatched`, `X-Should-Retry`, Dokumentation, Test mit echten SDKs (API-06, API-07) |
| RISK-API-02 | Preview und Block-Details als Detektions-Orakel | mittel | 6.8; Restrisiko bleibt |
| RISK-API-03 | Kompatibilitätslücken führen zu Umgehung des Gateways oder Druck auf Aufweichung | mittel | ehrliches Kompatibilitätsprofil, OP-API-01 vor Pilot entscheiden |
| RISK-API-04 | Rohtext in Validierungsfehlern durch Framework-Standardverhalten (M1) | hoch | API-04, Canary-Test T08 auf Fehlerpfaden |
| RISK-API-05 | Parser-Unterschiede (Duplikate) zwischen Ingress/WAF und Applikation | mittel | 6.3 Punkt 8; nur die Applikation entscheidet |
| RISK-API-06 | Verwechslung des aktiven Mandanten bei mehreren Browser-Tabs | niedrig bis mittel | Anzeige und Prüfung in der UI; Option B/C nur per ADR |
| RISK-API-07 | Geschlossene Antwort-Schemas bremsen die Weiterentwicklung | niedrig | 6.10, tolerante Clients |

## 9. Selbstprüfung nach Rollen-Checkliste

Angewandt wurden die Prüfpunkte der Rolle API-Reviewer, soweit sie auf einen Vertragsentwurf passen:

| Prüfpunkt | Stand |
|---|---|
| Keine Secrets oder Tokens im Artefakt | erfüllt; Beispiele sind offensichtlich unecht |
| Keine Auth-internen Felder in Antwortmodellen | erfüllt; Digest, Pepper, Secret-Referenzen und echte Endpunkte erscheinen nie; das Schlüssel-Secret nur einmal in `ApiKeyCreated` |
| Request-Validierung für alle schreibenden Endpunkte | erfüllt; geschlossene Schemas mit Grenzen |
| Pagination auf Listen-Endpunkten | erfüllt, ausser `GET /v1/models` (OpenAI-Form, begrenzt) und `GET /api/v1/usage` (durch Datumsbereich begrenzt) |
| Antwortmodelle und Fehlerbeschreibungen je Operation | erfüllt |
| CORS | nicht Teil des Vertrags; Annahme Same-Origin über BFF, keine Wildcard-Origins mit Credentials (Track sec/ux) |
| Zeitlimits externer Aufrufe | Vertrag kennt 504; konkrete Fristen offen (Track perf/ops) |

## 10. Quellen (Abruf 14.12.2026)

| Quelle | Verwendung |
|---|---|
| Master-Spezifikation v0.2, §01 bis §12 | Grundlage |
| OpenAPI Specification 3.1.0, https://spec.openapis.org/oas/v3.1.0.html | Rollennamen im Security Requirement |
| RFC 8259 §4, https://www.rfc-editor.org/rfc/rfc8259.txt | Eindeutigkeit von Objektnamen ist nur SHOULD |
| RFC 9110 (§10.2.3 Retry-After, §13.1.1 If-Match, §15.5.13 412), https://www.rfc-editor.org/rfc/rfc9110.txt | Vorbedingungen, Retry-After |
| RFC 6585, https://www.rfc-editor.org/rfc/rfc6585.txt | Statuscodes 428 und 429 |
| RFC 9457, https://www.rfc-editor.org/rfc/rfc9457.txt | Problem Details (geprüfte Alternative) |
| RFC 9745, https://www.rfc-editor.org/rfc/rfc9745.txt; RFC 8594, https://www.rfc-editor.org/rfc/rfc8594.txt | Header `Deprecation` und `Sunset` |
| draft-ietf-httpapi-ratelimit-headers-12, https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/ | Status Internet-Draft |
| `openai` 3.69.1, https://pypi.org/project/openai/ | Messungen M2 bis M5 (installiert, offline ausgeführt) |
| `openai` 7.74.1, https://www.npmjs.com/package/openai | M6 (Quelltext des Pakets gelesen, nicht ausgeführt) |
| `langchain-openai` 1.8.10, https://pypi.org/project/langchain-openai/ | Messungen M7, M8 |
| `fastapi` 0.168.1, `pydantic` 2.14.4 (PyPI) | Messung M1 |
| `openapi-spec-validator` 0.9.0 (Apache-2.0 laut Feld `license_expression` der PyPI-Metadaten), https://pypi.org/project/openapi-spec-validator/; `@redocly/cli` 2.92.0 (MIT), https://www.npmjs.com/package/@redocly/cli | Validierung |

Alle Messungen sind Momentaufnahmen der genannten Versionen und wurden mit Wegwerfcode ausserhalb des Repos durchgeführt; sie sind in API-06 als wiederholbare Tests nachzubauen.

## 11. Offene Punkte und Entscheidungen für den Auftraggeber

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-API-01 | Wie weit geht das Kompatibilitätsprofil? | A: strikt nach §06. B: zusätzlich `max_completion_tokens`, `temperature`, `top_p`, `n = 1` (API-ABW-29). C: zusätzlich clientseitige System-Nachrichten als geprüfter Text. | **B** für den MVP: rein numerische Felder, deutlich weniger Reibung (M7/M8). C erst nach Pilot-Rückmeldung und eigener Risikobetrachtung; bis dahin als Einschränkung klar dokumentieren. |
| OP-API-02 | Kategorienzählung in der Block-Antwort? | A: nur Code. B: `stage`, `reason`, `category_counts`. C: wie B, je Mandant abschaltbar. | **B**; §07 verlangt Kategorien ohne Rohwerte. C als spätere Option. |
| OP-API-03 | Wer darf die Preview nutzen? | A: alle Mitglieder mit strengem Limit, Servicekonten nur explizit. B: nur Rollen mit Policy-Verantwortung. C: je Mandant einstellbar, Standard A. | **C**; §07 sieht die Vorschau im Webchat vor, das Orakel-Risiko bleibt steuerbar. |
| OP-API-04 | Tenant-Auswahl | A: an Session gebunden. B: validierter Header. C: Pfad. | **A** (6.9). |
| OP-API-05 | Verwaltungs-Scopes für API-Keys? | A: nur Session. B: auch Schlüssel (Automatisierung). | **A** im MVP; B nur mit eigenem Sicherheitskonzept. |
| OP-API-06 | Sprache der Fehlermeldungen | A: nur Deutsch. B: Deutsch und Englisch über `Accept-Language`, Standard Deutsch. | **B**, passend zur UI (§07 DE/EN); Clients verzweigen ohnehin über `code`. |
| OP-API-07 | Deprecation-Frist für v1 | A: 6 Monate. B: 12 Monate. | **A** als Mindestfrist ab Freigabe 1.0.0; vertraglich mit Pilotkunden abstimmen. |
| OP-API-08 | Proaktive Rate-Limit-Header | A: keine, nur `Retry-After`. B: Felder des IETF-Entwurfs. | **A** im MVP (6.6). |
| OP-API-09 | Preview-Pfad verschieben (API-ABW-26)? | A: Pfad aus §06 behalten. B: `/v1/privacy/preview`. | **B**, solange noch nichts implementiert ist. |
| OP-API-10 | Fehlende Verwaltungs-Endpunkte in den MVP-Vertrag? | A: nur §06. B: Model Routes, Provider-Rotation/-Freigabe, Servicekonto deaktivieren. C: zusätzlich Mitglieder/Einladungen. | **B**; ohne Model Routes ist die Data Plane nicht konfigurierbar. C abhängig vom IdP-Entscheid. |
| OP-API-11 | Lebensdauer von API-Keys | A: Pflichtablauf, höchstens 365 Tage, Vorschlagswert 90. B: Ablauf optional. | **A** (§04 «kurzlebige Credentials»). |
| OP-API-12 | Lizenzangabe im Vertrag (`info.license`) | hängt von der Lizenz des Repos ab | Entscheid des Auftraggebers; bis dahin bleibt die Lint-Warnung stehen. |
| OP-API-13 | Vier-Augen-Regel im Demo D1 mit nur einem Administrator (GAP-API-21 c) | A: Regel bleibt aktiv; Lockerungen sind im Demo nicht aktivierbar. B: Nur im Demo-Modus (Serverkonfiguration, in Produktionskonfiguration nicht verfügbar) darf der Administrator Lockerungen selbst aktivieren; die Oberfläche zeigt «Demo: Vier-Augen-Prinzip nicht aktiv», das Audit-Ereignis `policy.activated` vermerkt die Lockerung. C: zweiter Demo-Benutzer als Freigeber. | **B**: §03 verlangt das Vier-Augen-Prinzip für «produktive Lockerungen», das Demo ist kein Produktivsystem (Charter Abschnitt 13). Der Vertrag bleibt unverändert; nur der Server entscheidet anhand der Konfiguration. |

ADR-Kandidaten aus diesem Track (Nummern vergibt die Integration): OpenAI-Kompatibilitätsprofil; Fehlervertrag und Retry-Signalisierung; Tenant-Auswahl und Session-Bindung (zusammen mit dem Frontend/BFF-ADR); Policy-Modell (Identität, Version, Aktivierungsbereich); API-Versionierung und Deprecation.

## 12. Auswirkungen auf das Backlog

Das Spec-Ticket API-01 («Schema, Limits, Fake Provider») bleibt bestehen. Vorgeschlagene Ergänzungen; Grössen sind grobe Einschätzungen ohne Schätzklausur (S = bis 2 Tage, M = bis 1 Woche, L = mehr):

| Ticket | Inhalt | Abhängigkeit | Done-Kriterium | Grösse | Phase |
|---|---|---|---|---|---|
| API-02 | Review und Freigabe des Vertrags v1 inkl. Entscheide OP-API-01 bis OP-API-13 | ARCH-01 | Review durch Engineering, Security, Privacy; `info.version` 0.2.0 | S | S0 |
| API-03 | Strikter Request-Parser (Grösse, Medientyp, UTF-8, Duplikate, `NaN`, Query-Parameter) | API-02, SEC-01 | Negativtests aus 6.3 grün, Teil von T07 | M | S1 |
| API-04 | Einheitlicher Fehler-Handler und Meldungskatalog; kein 422, keine Rückgabe von Eingaben | API-03 | Canary in Fehlerpfaden nicht auffindbar (T08) | M | S1 |
| API-05 | Contract-Lint und Contract-Tests in der CI (beide Validatoren, Prüfungen aus Abschnitt 2, Antwortkonformität) | SEC-01 | CI blockiert Abweichungen zwischen Vertrag und Server | M | S1 |
| API-06 | Kompatibilitäts-Testsuite mit offiziellen SDKs (Python, Node) und LangChain gegen Fake Provider; veröffentlichtes Kompatibilitätsprofil | API-01 | Messungen M2 bis M8 als automatisierte Tests | M | S3 |
| API-07 | `provider_dispatched` und `X-Should-Retry` durchgängig (Antwort und Audit) | ROUTE-01, AUD-01 | T10 und T14 prüfen Wert und Header; SDK wiederholt nicht | M | S3 |
| API-08 | Cursor-Pagination (mandantengebunden, integritätsgeschützt) und ETag/If-Match | DB-01 | Fremder oder manipulierter Cursor → 400; Wettlauf bei Aktivierung → 412 (T05, T09) | M | S1–S2 |
| API-09 | Tenant-Auswahl mit Session-Rotation | IAM-01 | Negativtests: fremder Mandant 404, ohne Auswahl 403 | S | S1 |
| API-10 | Generierter TypeScript-Client und Drift-Prüfung | API-02, UI-01 | Build bricht bei Drift | S | S4 |
| API-11 | 429-Antworten mit `Retry-After` und `reason` für Rate, Parallelität, Budget | COST-01 | T11 prüft Header und Gründe | S | S3 |
| API-12 | Ergänzende Verwaltungs-Endpunkte nach OP-API-10 (Model Routes, Provider-Rotation und -Freigabe, Servicekonto deaktivieren) | API-02, ROUTE-01 | Vertrag erweitert, If-Match-Pflicht, Cross-Tenant-Tests | L | S3–S4 |
| API-13 | Versionierungs- und Deprecation-Richtlinie, Changelog des Vertrags | API-02 | Richtlinie im Repo, Header `Deprecation`/`Sunset` vorbereitet | S | S5 |

Auswirkungen auf bestehende Tickets:

- **API-01:** «Vertrag + negative Tests» umfasst neu ausdrücklich die Fehlerpfade (kein Rohtext in Fehlern) und die Duplikat-Regel.
- **AUD-01:** Ereigniskatalog aus Abschnitt 5 übernehmen; Felder `error_code` und `provider_dispatched`; Zeitpunkt des Startereignisses klären (GAP-API-20).
- **DB-01:** `usage_daily` um Entscheid- und Kategorienzähler erweitern (GAP-API-11); mehrere Rollen je Mitgliedschaft (API-ABW-23); Eindeutigkeit von Servicekonto- und Provider-Konfigurationsnamen je Mandant.
- **POL-01:** Policy-Modell (GAP-API-06), deterministische Lockerungsprüfung, finales `PolicyDefinition`-Schema; der Vertrag übernimmt es.
- **PRIV-01/PRIV-02:** Abbildung Entität → Datenklasse (GAP-API-05); Abgrenzung «technisch nicht verfügbar» gegen «nicht analysierbar» (API-ABW-24).
- **IAM-01, UI-01:** Login-, Logout- und CSRF-Routen in den Vertrag nachtragen (GAP-API-03).
- **COST-01:** getrennte Limits für die Preview (6.8).
- **Demo D1 (Charter Abschnitt 13):** vor Umsetzung GAP-API-21 schliessen (Login/Logout/CSRF, Provider-Freigabe, Modellroute) und OP-API-13 entscheiden; Adapterwerte nach API-ABW-30.
