# Anfrage-IDs, Antwort-Header und Begrenzungs-Header

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 (Server generiert request_id, Response-Headers, Fehlervertrag), §04 (DoS/Kosten, Audit und Fehler), §05 (`request_events.request_id`), §07 (Audit-Ansicht, no-store); T08, T10, T11

## 1. Zweck und Grundlagen

Dieses Dokument legt die Querschnittsregeln für HTTP-Header fest: Erzeugung, Format und Sichtbarkeit der Anfrage-ID sowie die Header für Privacy-Entscheid, Policy-Version, Caching und Begrenzungen. Es wiederholt die Grundlagen nicht, sondern präzisiert sie.

| Grundlage | Verwendete Teile |
|---|---|
| `docs/architecture/api-vertrag.md` | 4.3 (Antwort-Header), 6.1 (`X-Privacy-Decision`), 6.3 Regel 7 (fremde Request-Header), 6.6 (`Retry-After`, keine proaktiven Rate-Limit-Header), 6.7 (`X-Should-Retry`), Abschnitt 7 (API-ABW-06, -07, -09) |
| `packages/contracts/openapi/gateway-v1.yaml` | `components.headers`, `components.schemas.RequestId`, Antwortbausteine `RateLimited`, `UnavailableDataPlane` |
| `docs/design/api/fehlerkatalog.md` | Katalogtexte, R7 (Audit ab Schritt 3), ÄV-FK-06 (`Retry-After` bei 503) |
| `docs/design/api/examples/response-headers.json` | Beispiele zu diesem Dokument (Abschnitt 6) |

Die OpenAPI-Datei bleibt unverändert. Änderungswünsche stehen in Abschnitt 7. Herkunftsangaben: `§nn` = Spezifikation, `V` = Vorschlag im OpenAPI-Entwurf (`x-spec-status: proposed` oder Präzisierung laut `api-vertrag.md` Abschnitt 7), `ÄV-HDR-nn` = Änderungsvorschlag dieses Dokuments, `Annahme` = noch nicht entschieden.

## 2. Header-Tabelle

Richtung: `→` Anfrage an das Gateway, `←` Antwort des Gateways. «Data Plane» = `POST /v1/chat/completions`, `GET /v1/models`, `POST /api/v1/privacy/preview`. «Entscheid-Endpunkte» = `POST /v1/chat/completions`, `POST /api/v1/privacy/preview`.

| Nr. | Name | Richtung | Endpunkte | Wertebereich | Pflicht | Bezug |
|---|---|---|---|---|---|---|
| H01 | `X-Request-Id` | ← | alle ausser `/health/*` | erzeugt: `^req_[0-9a-f]{32}$` (36 Zeichen); Vertrag heute: `^req_[A-Za-z0-9]{1,40}$` | ja, jede Antwort inkl. Fehler | §06 (Server generiert); Format ÄV-HDR-01 |
| H02 | `X-Request-Id` | → | alle | beliebig | nein; wird ignoriert (Regel RID-06) | V (`gateway-v1.yaml` info, `api-vertrag.md` 4.3) |
| H03 | `X-Privacy-Decision` | ← | Entscheid-Endpunkte | `allow`, `pseudonymize`, `redact`, `block` | ja bei 200 und 403 `POLICY_BLOCKED`; sonst nur, wenn ein Entscheid vorliegt | §06 (Name); Semantik V (API-ABW-06, `api-vertrag.md` 6.1) |
| H04 | `X-Policy-Version` | ← | Entscheid-Endpunkte | `^[A-Za-z0-9._:+-]{1,64}$`, opak | ja bei 200 und 403 `POLICY_BLOCKED`; sonst genau dann, wenn der Policy-Snapshot geladen wurde | §06 (Name); Format V (API-ABW-07) |
| H05 | `Cache-Control` | ← | alle, auch `/health/*` | genau `no-store` | ja | §06, §07 |
| H06 | `Retry-After` | ← | alle Operationen mit 429; optional 502, 503 | ganze Sekunden, `1` bis `2678400` (Obergrenze ÄV-HDR-02) | ja bei 429; optional bei 502, 503 | §06 (429); 502/503 V; Obergrenze ÄV-HDR-02 |
| H07 | `X-Should-Retry` | ← | Data-Plane-Fehler nach Providerversand; 429 mit Budgeterschöpfung oder `Retry-After` > 60 | genau `false` | bedingt | Vorschlag (API-ABW-09) |
| H08 | `WWW-Authenticate` | ← | alle Antworten 401 | genau `Bearer` | ja bei 401 | V |
| H09 | `Authorization` | → | Data Plane, `audit:read`, `usage:read` | `Bearer <gateway-token>` | ja ohne Session | §06 |
| H10 | `X-CSRF-Token` | → | zustandsändernde und rohtexttragende Session-Operationen | opak | ja mit Session | V (`api-vertrag.md` 4.1) |
| H11 | `ETag` / `If-Match` | ← / → | Policy lesen, anlegen, aktivieren | starker Validator | laut `api-vertrag.md` 6.11 | §06 (If-Match) |
| H12 | `X-Content-Type-Options` | ← | alle | genau `nosniff` | ja (vorgeschlagen) | Vorschlag (ÄV-HDR-03) |
| H13 | `RateLimit`, `RateLimit-Policy` | ← | – | – | nicht im MVP | Vorschlag mit Empfehlung «nein» (ÄV-HDR-04) |

Nicht in der Tabelle: Header ausserhalb des Vertrags (`User-Agent`, `x-stainless-*`, `OpenAI-Organization`, `traceparent` u. a.). Sie werden ignoriert, nicht weitergeleitet und nicht protokolliert (`api-vertrag.md` 6.3 Regel 7). Für `traceparent`, `tracestate` und `baggage` ist das eine **Annahme**, bis der Observability-Entwurf entschieden ist (§08 «Trace baggage/HTTP auto-instrumentation prüfen»).

## 3. Regeln zur Anfrage-ID

1. **RID-01 Format.** Die Anfrage-ID ist `req_` gefolgt von 32 Kleinbuchstaben-Hexadezimalzeichen, Muster `^req_[0-9a-f]{32}$`, Gesamtlänge genau 36 Zeichen, nur ASCII. Sie liegt innerhalb des geltenden Vertragsmusters `^req_[A-Za-z0-9]{1,40}$`. Das engere Muster gilt für die Erzeugung; Clients behandeln die ID als opake Zeichenkette (ÄV-HDR-01).
2. **RID-02 Zufallsquelle.** 128 Bit aus dem kryptografisch sicheren Zufallsgenerator des Betriebssystems, in Python `"req_" + secrets.token_hex(16)`. Nicht zulässig: `random`, Zähler, Zeitstempel, UUIDv1 und UUIDv7 (enthalten Zeit oder Knotenmerkmale), Werte aus Ingress oder Load Balancer.
3. **RID-03 Kein Inhaltsbezug.** Die ID wird nicht aus Prompt, Antwort, Treffern, Mandant, Actor, Schlüssel, IP-Adresse oder Zeit abgeleitet. Kein Hash, kein HMAC, keine Kürzung solcher Werte (§04 «keine Prompt-Hashes»; §03 «Keine Hashes von Namen/AHV»). Zwei identische Anfragen erhalten verschiedene IDs.
4. **RID-04 Zeitpunkt.** Die ID wird als erster Schritt der Verarbeitung im Gateway-Prozess erzeugt, vor Grössenprüfung und Authentisierung. Damit tragen auch 401, 413, 415 und 429 eine ID. Eine Anfrage hat genau eine ID; interne Teilschritte (Detektor, Provider) erhalten keine eigene, nach aussen sichtbare ID.
5. **RID-05 Eindeutigkeit.** Kollisionen sind bei 128 Bit praktisch ausgeschlossen, werden aber nicht vorausgesetzt: Meldet der Auditstart eine Verletzung der Eindeutigkeit (ÄV-HDR-05), erzeugt das Gateway eine neue ID, bevor eine Antwort oder ein Providerversand erfolgt (Annahme A5).
6. **RID-06 Client-Wert.** Ein vom Client gesendeter Header `X-Request-Id` (oder ähnlich benannte Header wie `X-Correlation-Id`) wird ignoriert: nicht übernommen, nicht zurückgegeben, nicht protokolliert, nicht im Audit gespeichert, nicht an den Provider weitergeleitet, nicht mit der Server-ID verglichen. Die Anfrage wird deswegen nicht abgelehnt. Begründung: Ein Clientwert könnte Inhalte oder Kennzeichen transportieren und Audit-Einträge vortäuschen oder kollidieren lassen. Beispiel: `HDR-EX-02`.
7. **RID-07 Ingress.** Ein vorgelagerter Reverse Proxy darf eine eigene Kennung führen, diese ersetzt aber nie die Gateway-ID und erscheint nicht in Antwort oder Audit. Der Proxy reicht den Antwort-Header `X-Request-Id` des Gateways unverändert durch (Annahme, Prüfpunkt im Deployment-Review).
8. **RID-08 Antwort.** Die ID steht in jeder Antwort im Header `X-Request-Id` (ausser `/health/*`), im Fehlerkörper als `error.request_id` und bei Erfolg von `POST /v1/chat/completions` als Feld `id`. Header und Körper sind immer identisch.
9. **RID-09 Audit.** Dieselbe ID steht in `request_events.request_id` (§05) und ist in `GET /api/v1/audit/events` als Filter `request_id` nutzbar (API-ABW-13). Ab Schritt 3 des Request Lifecycle gibt es ein Audit-Ereignis mit dieser ID, sofern der Auditspeicher schreibbar ist (`fehlerkatalog.md` R7). Für frühere Abbrüche (400, 401, 413, 415, 429) kann die ID im Audit fehlen; die Hilfe- und Supporttexte dürfen nicht versprechen, dass jede ID auffindbar ist.
10. **RID-10 Technische Logs.** Die ID ist ein zulässiges Metadatum (§04 Allowlist) und darf in technischen Logs und Metriken-Exemplaren als Korrelationsschlüssel stehen, nie zusammen mit Inhalt. Als Metrik-Label ist sie unzulässig (unbegrenzte Kardinalität, §08 «Labels begrenzen»).
11. **RID-11 Provider.** Die ID wird nicht an den Provider übermittelt. Der Adapter baut die Payload nach Allowlist (§02 Schritt 6); eine Gateway-Kennung beim Provider würde ohne Nutzen eine Verknüpfung zwischen Provider-Protokollen und Gateway-Audit schaffen. Eine vom Provider gelieferte eigene Kennung wird im MVP weder zurückgegeben noch gespeichert (offener Punkt OP-HDR-03).
12. **RID-12 Mandantenbezug beim Nachschlagen.** Die ID ist kein Berechtigungsnachweis. Eine Suche nach einer ID eines anderen Mandanten liefert eine leere Liste, ununterscheidbar von einer unbekannten ID (§06 IDOR-Schutz, T05).
13. **RID-13 Wiederholungen.** Jede Wiederholung durch den Client ist eine neue Anfrage mit neuer ID. Eine Verknüpfung von Originalanfrage und Wiederholung ist im MVP nicht vorgesehen; das ist eine Folge von RID-06 und von «keine persistente Response-Idempotency-Cache» (§06).
14. **RID-14 Anzeige im Webchat.** Der Webchat zeigt die ID im Fehlerzustand mit der Möglichkeit, sie zu kopieren, damit Personen sie an die Administration weitergeben können (§07 Audit-Ansicht zeigt die Request-ID). Bei Erfolg wird sie nicht hervorgehoben.

## 4. Regeln zu Entscheid-, Policy- und Cache-Headern

1. **HDR-01 `X-Privacy-Decision`.** Werte und Semantik gelten unverändert nach `api-vertrag.md` 6.1: stärkste angewandte Aktion über Eingabe und Ausgabe, kein Header ohne Entscheid. Der Wert ist identisch mit `request_events.decision`. Bei `POST /api/v1/privacy/preview` ist er identisch mit dem Feld `decision` im Körper.
2. **HDR-02 `X-Policy-Version`.** Gesetzt genau dann, wenn der Policy-Snapshot geladen wurde (Schritt 3). Damit trägt ein 503 `PRIVACY_UNAVAILABLE` aus Schritt 4 den Header (`HDR-EX-06`), ein 503 `SERVICE_UNAVAILABLE` aus Schritt 3 nicht. Der Wert ist identisch mit `policy_version` im Audit.
3. **HDR-03 `Cache-Control: no-store`.** Auf jeder Antwort, auch bei Fehlern, Control Plane und Health. Keine Ausnahmen für `GET /v1/models` oder statische Konfigurationsantworten. Zusätzliche Header wie `Pragma` oder `Expires` werden nicht gesetzt; `no-store` genügt nach RFC 9111 Abschnitt 5.2.2.5 (UNVERIFIZIERT (Modellwissen), Quelle vor Implementierung prüfen).
4. **HDR-04 Keine Inhalte in Headern.** Kein Header trägt Treffertexte, Kategorienamen mit Werten, Modell-Endpunkte, Providernamen oder Provider-Header. Kategorien und Zählung stehen ausschliesslich im Körper (Vorschlag `privacy`, API-ABW-08).
5. **HDR-05 Werteform.** Alle vom Gateway gesetzten Header-Werte sind ASCII ohne Leer- und Steuerzeichen am Rand. Header-Namen sind nach HTTP nicht case-sensitiv; Clients dürfen sich nicht auf die Schreibweise verlassen.

## 5. Begrenzungs-Header bei 429 und 503

1. **LIM-01 Pflicht bei 429.** Jede Antwort 429 `RATE_LIMITED` trägt `Retry-After` als ganze Sekunden (§06). Die Datumsform wird nicht verwendet (`api-vertrag.md` 6.6).
2. **LIM-02 Berechnung.** `Retry-After` ist die auf ganze Sekunden aufgerundete Zeit, bis die verletzte Begrenzung wieder eine Anfrage zulässt, mindestens `1`. Gelten mehrere Begrenzungen gleichzeitig, zählt die längste Wartezeit.
3. **LIM-03 Gründe.** `RATE_LIMIT`: Restdauer des Zählfensters. `CONCURRENCY_LIMIT`: fester kurzer Wert (Annahme: `1`), weil das Ende laufender Anfragen nicht vorhersagbar ist. `BUDGET_EXHAUSTED`: Zeit bis zum Periodenwechsel, gedeckelt nach ÄV-HDR-02; zusätzlich `X-Should-Retry: false` (API-ABW-09, `HDR-EX-05`). Der Grund steht im Vorschlag `details.reason`, nie in einem Header.
4. **LIM-04 Keine Fremdnutzung erkennbar.** `Retry-After` nennt nur eine Dauer. Restkontingente, Grenzwerte oder Verbrauch anderer Mitglieder werden nicht übermittelt (`api-vertrag.md` 6.6 Grund c).
5. **LIM-05 Kein Entscheid-Header bei 429.** Die Begrenzung greift in Schritt 1, vor jedem Policy-Entscheid; `X-Privacy-Decision` und `X-Policy-Version` fehlen (`HDR-EX-04`).
6. **LIM-06 Provider-429.** Ein 429 des Providers wird als 502 `PROVIDER_ERROR` gemeldet (`api-vertrag.md` 6.5). Der `Retry-After`-Wert des Providers wird nicht durchgereicht. Das Gateway darf ein eigenes `Retry-After` setzen, wenn sein Circuit Breaker offen ist; weil die Anfrage übermittelt wurde, gilt `X-Should-Retry: false`.
7. **LIM-07 503.** `Retry-After` bei 503 ist optional; wann er erscheint, regelt der Vorschlag ÄV-FK-06 (volle Warteschlange: ja, Ausfall: nein). `HDR-EX-07` zeigt den Fall «Warteschlange voll» unter dieser Voraussetzung.
8. **LIM-08 Messung.** Grenzwerte, Zählfenster und atomare Zählung gehören zu COST-01 und T11, nicht zu diesem Dokument.

## 6. Beispiele und Prüfung

Datei: `docs/design/api/examples/response-headers.json`. Werte sind wie in HTTP als Zeichenketten notiert. Gateway-Token nur als Auslassung `<gateway-token>`.

| ID | Szenario | Status | Besonderheit |
|---|---|---|---|
| HDR-EX-01 | Erfolg, pseudonymisiert | 200 | `id` im Körper gleich `X-Request-Id` |
| HDR-EX-02 | Erfolg mit Client-`X-Request-Id` | 200 | Server-ID weicht vom Clientwert ab (RID-06) |
| HDR-EX-03 | Block durch Richtlinie | 403 | `X-Privacy-Decision: block` |
| HDR-EX-04 | Ratenlimit | 429 | `Retry-After: 30`, kein Entscheid-Header |
| HDR-EX-05 | Budget aufgebraucht | 429 | `Retry-After: 43200`, `X-Should-Retry: false` (Vorschlag) |
| HDR-EX-06 | Datenschutzprüfung ausgefallen | 503 | `X-Policy-Version` ja, `X-Privacy-Decision` nein |
| HDR-EX-07 | Warteschlange voll (Preview) | 503 | `Retry-After: 5`, setzt ÄV-FK-06 voraus |

Die Werte von `X-Privacy-Decision` stammen aus dem Wertebereich in `api-vertrag.md` 6.1 (`allow`, `pseudonymize`, `redact`, `block`). Die Fehlermeldungen sind wörtlich die Katalogtexte aus `docs/design/api/examples/errors.json`.

Prüfung am 15.12.2026, ausgeführt im Repository-Verzeichnis:

```text
$ python3 -m json.tool docs/design/api/examples/response-headers.json > /dev/null && echo "OK, Exit $?"
OK, Exit 0
```

Zusätzliche Konsistenzprüfung mit Python-Standardbibliothek (einmaliger Befehl, kein Code im Repo). Zusicherungen: jede ID erfüllt das Erzeugungs- und das Vertragsmuster und ist eindeutig; `Cache-Control` ist `no-store`; `X-Privacy-Decision` liegt im Wertebereich; ID im Körper gleich Header; 429 trägt `Retry-After` ≥ 1; 403 trägt `block`; 429 und 503 tragen keinen Entscheid-Header; ein Client-`X-Request-Id` weicht von der Server-ID ab; alle Werte sind Zeichenketten.

```text
$ python3 -I -c "<Zusicherungen wie oben>"
7 Sätze geprüft, 0 Befunde
```

Erzeugungsregel RID-01/RID-02 stichprobenartig geprüft:

```text
$ python3 -I -c "import secrets,re; p=re.compile(r'^req_[0-9a-f]{32}$'); ids=['req_'+secrets.token_hex(16) for _ in range(10000)]; print(all(p.fullmatch(i) for i in ids), len(set(ids)), {len(i) for i in ids})"
True 10000 {36}
```

Nicht geprüft: Validierung gegen die Schemas der OpenAPI-Datei (bräuchte ein Fremdpaket; gehört in die CI, vgl. ÄV-FK-04), Verhalten realer SDKs mit den Headern ausser den Messungen M3, M5, M6 in `api-vertrag.md`.

## 7. Änderungsvorschläge an `packages/contracts/openapi/gateway-v1.yaml`

| Nr. | Änderung | Begründung | Ort |
|---|---|---|---|
| ÄV-HDR-01 | In der Beschreibung von `RequestId` die Erzeugungsregel festhalten («`req_` + 32 Hex-Kleinbuchstaben aus 128 Bit CSPRNG; Clients behandeln den Wert als opak»). Das Schema-Muster bleibt `^req_[A-Za-z0-9]{1,40}$`; ein Contract-Test prüft erzeugte IDs gegen `^req_[0-9a-f]{32}$`. | §06 sagt nur «Server generiert request_id». Ohne Regel sind Zufallsquelle und Länge implementierungsabhängig. Ein enges Schema-Muster würde die bestehenden Beispielwerte (`req_example`, `req_cc01example`) ungültig machen und Clients an ein Format binden, das später wechseln kann. | `components.schemas.RequestId` |
| ÄV-HDR-02 | `RetryAfter` und `RetryAfterOptional` erhalten `maximum: 2678400` (31 Tage). | Ohne Obergrenze ist ein Grenzwerttest nicht formulierbar; Budgetperioden sind höchstens ein Kalendermonat (Annahme zu COST-01). | `components.headers.RetryAfter`, `RetryAfterOptional` |
| ÄV-HDR-03 | Header `X-Content-Type-Options: nosniff` auf allen Antworten aufnehmen (neuer Baustein, `x-spec-status: proposed`). | Verhindert, dass Browser JSON-Fehlerkörper als anderen Typ interpretieren; §07 verlangt CSP, no-store und sichere Einstellungen, nennt diesen Header aber nicht. Kein Datenschutzbezug, geringer Aufwand. | `components.headers`, alle Antworten |
| ÄV-HDR-04 | **Nicht** aufnehmen: `RateLimit` und `RateLimit-Policy`. Nur als Option für eine spätere Vertragsversion vormerken. | Begründung unverändert aus `api-vertrag.md` 6.6: Internet-Draft statt RFC, mehrere Limit-Dimensionen, Rückschlüsse auf Nutzung anderer Mitglieder. Aufgeführt, weil der Auftrag weitere Begrenzungs-Header als Vorschlag verlangt. | – |
| ÄV-HDR-05 | Hinweis in der Beschreibung von `XRequestId`: «genau eine ID je Anfrage». Im Datenmodell die Eindeutigkeit für `(tenant_id, request_id, event_type)` festlegen; der Index `(tenant_id, request_id)` aus §05 bleibt als Suchindex. | Der Audit-Filter `request_id` setzt voraus, dass eine ID genau eine Anfrage bezeichnet. Da Start- und Abschlussereignis derselben Anfrage in `request_events` liegen, kann `(tenant_id, request_id)` allein nicht eindeutig sein (Abstimmung mit Track db). | `XRequestId`; Datenmodell |
| ÄV-HDR-06 | In der Beschreibung von `XPolicyVersionOptional` ergänzen: «gesetzt genau dann, wenn der Snapshot geladen wurde; gilt auch für 503 `PRIVACY_UNAVAILABLE`». | Der Eintrag `PRIVACY_UNAVAILABLE` in `examples/errors.json` zeigt den Header nicht, obwohl der Snapshot in Schritt 3 vor der Detektion geladen wird. Die Regel macht das prüfbar; das Beispiel ist bei der nächsten Überarbeitung des Fehlerkatalogs anzupassen. | `components.headers.XPolicyVersionOptional` |

## 8. Annahmen

| Nr. | Annahme |
|---|---|
| A1 | `traceparent`, `tracestate` und `baggage` werden im MVP ignoriert (Abschnitt 2). |
| A2 | Der Ingress reicht `X-Request-Id` des Gateways unverändert durch (RID-07). |
| A3 | `CONCURRENCY_LIMIT` liefert `Retry-After: 1` (LIM-03). |
| A4 | Budgetperioden sind höchstens ein Kalendermonat (ÄV-HDR-02). |
| A5 | Bei Kollision der ID erzeugt der Auditstart eine neue ID (RID-05). |

## Offene Punkte

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-HDR-01 | Schema-Muster der Anfrage-ID eng oder weit? | A: weit lassen, Erzeugung beschreiben (ÄV-HDR-01). B: Muster auf `^req_[0-9a-f]{32}$` verengen und alle Beispiele anpassen. | A. Clients bleiben unabhängig vom Format. |
| OP-HDR-02 | Soll der Webchat die ID auch bei Erfolg anzeigen? | A: nur bei Fehler (RID-14). B: immer, klein im Detailbereich. | A für Demo D1; B nach Rückmeldung der Pilotkunden prüfen. |
| OP-HDR-03 | Soll die Kennung des Providers im Audit gespeichert werden, um Rückfragen beim Provider zu ermöglichen? | A: nein (heute, §04 Allowlist). B: als zusätzliches Metadatum nach Prüfung durch Privacy Engineer. | A im MVP. B erfordert eine Erweiterung der Allowlist und ist als Änderungsvorschlag an §04 zu führen. |
| OP-HDR-04 | Werden Trace-Header (`traceparent`) übernommen, sobald OpenTelemetry eingeführt wird? | A: nie aus dem Client übernehmen, intern neu starten. B: übernehmen. | A. Sonst gilt dieselbe Begründung wie RID-06. |
