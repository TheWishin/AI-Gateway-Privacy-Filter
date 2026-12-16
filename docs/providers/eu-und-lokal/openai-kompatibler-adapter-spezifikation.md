# Spezifikation des generischen OpenAI-kompatiblen Adapters

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P05/P06, §02 Request Lifecycle Schritte 6 und 7, §03 Output und Fail closed, §04 SSRF, §05 `provider_configs`/`model_routes`, §06 Fehlervertrag, Tests T04/T07/T10/T15; Charter H7

## 1. Zweck und Abgrenzung

Der Adapter verbindet den Provider Router mit genau einem Wire-Format: `POST …/chat/completions` in OpenAI-kompatibler Form, ohne Streaming und ohne Tools. Er bedient Schweizer und EU-Hoster, Mistral und selbst betriebene Inferenz-Server (Ollama, vLLM, llama.cpp-Server) als **Antwortmodell**. Der lokale Klassifikator (`LocalClassifier`) ist ein anderer Port mit eigener Konfiguration und nicht Gegenstand dieses Dokuments.

| Thema | Hier geregelt | Bereits geregelt in (nicht wiederholt) |
|---|---|---|
| Ausgehende Payload, Header, Antwortprüfung, Limits, Fail-closed-Regeln des Adapters | ja | – |
| Eingehender Vertrag, Fehlercodes, `provider_dispatched`, `X-Should-Retry` | nein | `docs/architecture/api-vertrag.md` 6.4 bis 6.7 |
| Lifecycle L9 bis L11, typisierte Belege, Importregeln, `ProviderPort` | nein | `docs/architecture/architekturvalidierung.md` Abschnitte 4 bis 6 |
| Tabellen und Spalten | nur Bezug | `docs/architecture/datenmodell-und-mandantentrennung.md` |
| Prüfverfahren für neue Zielsysteme | nein | Kompatibilitäts-Checkliste (eigenes Arbeitspaket) |

P05 verlangt zwei Adapter. Gemäss Architekturvalidierung AE-14 ist das **eine** Implementierung mit zwei Egress-Profilen: `openai_compatible_external` und `openai_compatible_local` (Werte von `provider_configs.adapter_type`).

## 2. Konfigurationsmodell

Grundsatz: Kein Konfigurationswert stammt aus der Clientanfrage. Der Client liefert nur den Alias (`model`), die geprüften Nachrichtentexte und das Ausgabelimit. Alles andere kommt aus drei serverseitigen Quellen.

| Quelle | Pflege | Inhalt |
|---|---|---|
| Endpunkt-Register | geprüfte Deployment-Konfiguration, Änderung nur per Review (GAP-DATA-15) | Netzziel, TLS, Auth-Schema, Zeit- und Grössenlimits, Fähigkeitsprofil |
| `provider_configs` | Control Plane, `provider:manage`, Freigabe mit `approved_at`/`approved_by` | Zuordnung Mandant → Endpunkt, Secret-Referenz, Regionsangabe, Status |
| `model_routes` | Control Plane | Alias → Modell-ID, Routenart, erlaubte Datenklassen, Status |

Spaltennamen gemäss Datenmodell-Entwurf: §05 nennt `provider_id` und `data_class_limit`; der Entwurf ersetzt sie durch `provider_config_id`, `route_kind` und die Klassenmenge `allowed_data_classes` (DAT-015, GAP-DATA-15).

### 2.1 Parameter je Zielsystem

| Parameter | Quelle | Wertebereich / Startwert | Regel |
|---|---|---|---|
| `endpoint_ref` | `provider_configs.endpoint_ref` | Schlüssel ins Endpunkt-Register | unbekannter Schlüssel → FC-01 |
| `base_url` | Register | Schema, Host, Port, Pfadpräfix; ohne Query, Fragment, Benutzerangabe | unveränderlich zur Laufzeit; der Adapter hängt nur das feste Suffix `/chat/completions` an |
| `egress_profile` | Register | `external` oder `local` | muss zu `adapter_type` und `model_routes.route_kind` passen, sonst FC-01 |
| `tls` | Register | `external`: `https`, TLS 1.2 oder höher, Systemvertrauensanker oder gepinntes CA-Bündel. `local`: `https` mit internem CA-Bündel, optional Client-Zertifikat | Klartext-HTTP nur gemäss Änderungsvorschlag ÄV-01 |
| `auth_scheme` | Register | `bearer` (Header `Authorization: Bearer <secret>`), `header` (fester Headername aus dem Register), `none` (nur Profil `local`) | Headername nie aus DB oder Anfrage |
| `secret_ref` | `provider_configs.secret_ref` | Referenz in den Secret Store | Secret wird je Aufruf oder kurzlebig prozesslokal geladen, nie protokolliert; fehlt es bei `auth_scheme ≠ none` → FC-02 |
| `model_id` | `model_routes.model_id` | 1 bis 200 Zeichen | wird unverändert als `model` gesendet; der Alias verlässt das Gateway nie |
| `region_claim` | `provider_configs.region_claim` | dokumentierte Angabe | rein dokumentarisch; der Adapter leitet daraus kein Routing ab und wechselt nie die Region |
| `connect_timeout_s` | Register | 5 | Annahme, Startwert |
| `write_timeout_s` | Register | 10 | Annahme, Startwert |
| `read_timeout_s` | Register | 60 (Wartezeit zwischen zwei Datenblöcken) | Annahme; ohne Streaming trifft die ganze Generierungszeit auf diese Frist |
| `pool_timeout_s` | Register | 2 | Annahme, Startwert |
| `total_deadline_s` | Register | 60, wirksam ist min(60 s, Restzeit − Reserve) gemäss Architekturvalidierung 7.5 (Gesamt-Deadline 100 s) | httpx kennt nur Connect, Read, Write und Pool; die Gesamtfrist setzt der Adapter selbst durch [Q1] |
| `max_request_bytes` | Register | 131'072 (128 KiB) | Eingang ist auf 64 KiB begrenzt (§06); Reserve für Systemvorlage und JSON-Kodierung |
| `max_response_bytes` | Register | 262'144 (256 KiB) | Annahme; gilt für den unkomprimierten Body |
| `max_concurrency` | Register | je Route festzulegen | Semaphore je Route, Überlauf → 429 gemäss API-Vertrag |
| `proxy` | Register | leer oder fester Egress-Proxy | nie aus Umgebungsvariablen (`trust_env=False`) |
| `capabilities` | Register | siehe 2.2 | je Endpunkt; Übersteuerung je Modell ist offen (OP-03) |

### 2.2 Fähigkeitsprofil

Das Profil beschreibt, was ein Zielsystem nachweislich verträgt. Es schaltet nur Fähigkeiten **ab** oder benennt Feldnamen; es kann keine Regel aus Abschnitt 3 bis 6 lockern.

| Schlüssel | Werte | Wirkung |
|---|---|---|
| `token_limit_field` | `max_tokens` (Standard) oder `max_completion_tokens` | Name des gesendeten Ausgabelimits |
| `max_output_tokens` | Ganzzahl, höchstens 2048 | Obergrenze je Route; höhere Anfragewerte lehnt der Eingang mit 400 (`LIMIT_EXCEEDED`) ab (API-Vertrag 4.4); der Adapter kürzt nie still |
| `supports_system_role` | `true`/`false` | bei `false` kann die Route keine serverseitige Systemvorlage tragen; Kombination wird bei der Aktivierung abgelehnt |
| `supports_sampling` | `true`/`false` | nur relevant, falls API-ABW-29 angenommen wird (Abschnitt 3.1, Zeile 5) |
| `finish_reason_map` | Abbildung fremder Werte auf `stop` oder `length` | Beispiel Mistral: `model_length` → `length` [Q3] |
| `discard_message_fields` | Liste von Feldnamen in `message` | diese Felder werden verworfen statt geblockt (Abschnitt 5.3) |
| `usage_expected` | `true`/`false` | bei `true` zählt eine fehlende `usage` als Betriebsauffälligkeit (Metrik), nicht als Fehler |

### 2.3 Prüfung vor jedem Aufruf (L9, Egress-Gate)

Der Router ruft den Adapter nur mit `ApprovedEgressPayload` und `EgressAuthorization` auf. Der Adapter prüft zusätzlich selbst und ohne Datenbankzugriff, anhand des `PolicySnapshot`:

1. `provider_configs.status = approved` und `model_routes.status = active`.
2. `adapter_type`, `route_kind` und `egress_profile` stimmen überein.
3. `endpoint_ref` ist im geladenen Register vorhanden und das Register hat die erwartete Prüfsumme.
4. Jede im Entscheid festgestellte Datenklasse liegt in `allowed_data_classes` (Mengenprüfung; §03 definiert keine Rangfolge der Klassen, GAP-DATA-15).
5. Das Ausgabelimit liegt bei höchstens `max_output_tokens`.

Änderungsvorschlag ÄV-03 (gegenüber Architekturvalidierung 6.2, nicht gegenüber der Master-Spezifikation): Dort lautet die Signatur `complete(payload, auth, deadline) -> ProviderRawResponse`. Dieses Dokument benötigt zusätzlich die aufgelöste Route aus dem `PolicySnapshot` und lässt den Adapter die Schemaprüfung (Abschnitt 5) selbst ausführen. Entscheid im Architektur-Review.

## 3. Ausgehende Anfrage

### 3.1 Allowlist der Body-Felder

Der Body wird aus dem kanonischen Anfragemodell **neu aufgebaut**. Es gibt keinen Durchreichpfad und kein Zusammenführen mit dem Client-JSON. Was in dieser Tabelle nicht steht, wird nie gesendet.

| Nr. | Feld | Pflicht | Herkunft | Begründung |
|---|---|---|---|---|
| 1 | `model` | Pflicht | `model_routes.model_id` | Zielmodell ist serverseitig festgelegt (§02 Schritt 6) |
| 2 | `messages[]` | Pflicht | `ApprovedEgressPayload` | nur transformierter, erneut geprüfter Text (§02 Schritt 5) |
| 2a | `messages[].role` | Pflicht | `system` nur aus der serverseitigen Systemvorlage und nur an Position 0; sonst `user` oder `assistant` aus der geprüften Anfrage | §06: kein clientseitiger system/developer-Role |
| 2b | `messages[].content` | Pflicht | Zeichenkette, UTF-8, nie Liste von Inhaltsteilen | keine Bilder, Dateien, URLs als Abrufauftrag (§06) |
| 3 | Ausgabelimit (`max_tokens` oder Name gemäss Profil) | Pflicht | Wert aus der validierten Anfrage (am Eingang bereits auf `max_output_tokens` begrenzt); fehlt er, gilt der Profilwert | Kosten- und Grössenbegrenzung (§04 DoS/Kosten); nie dem Anbieter-Standard überlassen |
| 4 | `stream` | Pflicht | Konstante `false` | §06, P06; wird ausdrücklich gesendet, damit kein Anbieter-Standard greift |
| 5 | `temperature`, `top_p` | optional | validierte Anfrage | nur falls API-ABW-29 angenommen ist **und** `supports_sampling = true`; sonst nie gesendet |

Ausdrücklich nie gesendet (nicht abschliessend): `tools`, `tool_choice`, `functions`, `function_call`, `parallel_tool_calls`, `response_format`, `stream_options`, `n`, `stop`, `user`, `seed`, `logprobs`, `logit_bias`, `metadata`, `store`, `service_tier`, `reasoning_effort`, `safe_prompt` sowie jede Mandanten-, Akteur- oder Request-Kennung. `response_format` entfällt ganz: der Standard der Zielsysteme ist Text, und ein gesendetes Feld wäre eine zusätzliche Abweichungsquelle.

### 3.2 Allowlist der HTTP-Header

| Header | Wert | Herkunft |
|---|---|---|
| `Host` | aus `base_url` | Register |
| `Content-Type` | `application/json` | Konstante |
| `Accept` | `application/json` | Konstante |
| `Accept-Encoding` | `identity` | Konstante; verhindert komprimierte Antworten, deren entpackte Grösse das Limit unterläuft |
| `Content-Length` | berechnet | Adapter |
| `User-Agent` | fester neutraler Wert ohne Versions-, Host- oder Mandantenangabe | Konstante |
| Auth-Header | gemäss `auth_scheme` | Secret Store |

Kein Header der Clientanfrage wird übernommen: kein `Authorization`, kein `X-Request-Id`, keine `traceparent`/`baggage`, keine `X-Forwarded-*`, keine `x-stainless-*`. Die automatische HTTP-Instrumentierung darf am Provider-Client keine Trace-Header einfügen (§08 Beobachtbarkeit).

### 3.3 Regeln zum Aufbau

1. Serialisierung mit festem Schlüsselsatz; ein Test vergleicht die gesendeten Schlüssel mit der Tabelle 3.1 (T07, T08).
2. Die Anfrage geht an genau eine URL: `base_url` + `/chat/completions`. Kein Query-String.
3. Überschreitet der serialisierte Body `max_request_bytes`, wird nicht gesendet (FC-03).
4. Ein httpx-Client je Endpunkt, erzeugt beim Start mit `follow_redirects=False`, `trust_env=False`, expliziten Timeouts, `http2=False`, ohne Cookie-Übernahme zwischen Aufrufen. Transport mit ausdrücklich `retries=0`; die eingebaute Wiederholung von httpx greift nur bei `ConnectError` und `ConnectTimeout` [Q7], FC-12 steuert der Adapter selbst.

## 4. Ablauf

```mermaid
sequenceDiagram
    autonumber
    participant R as Provider Router
    participant A as Adapter
    participant S as Secret Store
    participant Z as Zielsystem
    participant O as Output-Filter

    R->>A: complete(ApprovedEgressPayload, EgressAuthorization, deadline, Route aus PolicySnapshot)
    A->>A: Vorprüfung 2.3 (Status, Profil, Register, Datenklasse)
    alt Vorprüfung scheitert
        A-->>R: Fehler, provider_dispatched=false (FC-01)
    end
    A->>S: Secret zu secret_ref lesen
    S-->>A: Secret (nur im Speicher)
    A->>A: Body und Header neu aufbauen (3.1, 3.2), Grösse prüfen
    A->>Z: POST base_url/chat/completions (TLS, kein Redirect)
    Note over A,Z: Ab dem ersten gesendeten Byte gilt provider_dispatched=true
    alt TLS-Fehler
        A-->>R: 502, provider_dispatched=false, keine Wiederholung (FC-04)
    else Verbindungsaufbau scheitert vor dem ersten Anfragebyte
        A-->>R: 502 oder 504, provider_dispatched=false, höchstens eine Wiederholung (FC-12)
    else Status ungleich 200 oder Fristablauf nach Sendebeginn
        A-->>R: 502 oder 504, kein Body weitergereicht (FC-05 bis FC-09)
    else Status 200
        Z-->>A: Antwort, blockweise gelesen bis max_response_bytes
        A->>A: strikt parsen, Schema und finish_reason prüfen (5)
        alt Antwort ungültig, Toolcall, unbekannter Typ
            A-->>R: 502, provider_dispatched=true (FC-10, FC-11)
        else Antwort gültig
            A-->>R: CanonicalCompletion(text, finish_reason, usage?)
            R->>O: Antworttext prüfen (§03 Output)
        end
    end
```

`CanonicalCompletion` ist ein Arbeitsname für das kanonische Antwortmodell; der endgültige Typname folgt der Architekturvalidierung (`ProviderPort`).

## 5. Antwortvalidierung

### 5.1 Reihenfolge der Prüfungen

| Schritt | Prüfung | Bei Verstoss |
|---|---|---|
| V1 | Status ist genau 200 | FC-05 bis FC-07 |
| V2 | `Content-Type` ist `application/json` (Parameter `charset=utf-8` zulässig); kein `Content-Encoding` ausser `identity` | FC-10 |
| V3 | `Content-Length`, falls vorhanden, ≤ `max_response_bytes`; beim Lesen Abbruch, sobald das Limit überschritten ist | FC-09 |
| V4 | Body ist gültiges UTF-8 und ein JSON-Objekt; doppelte Schlüssel, `NaN`, `Infinity` und Verschachtelung über 16 Ebenen werden abgelehnt (gleicher Parser wie am Eingang, API-Vertrag 6.4) | FC-10 |
| V5 | Schema gemäss 5.2 | FC-10 oder FC-11 |
| V6 | Abbildung auf das kanonische Antwortmodell; Übergabe an den Output-Filter | – |

### 5.2 Felder der Antwort

| Feld | Anforderung | Verwendung |
|---|---|---|
| `choices` | Pflicht; Liste mit genau einem Element | – |
| `choices[0].message.role` | Pflicht; genau `assistant` | – |
| `choices[0].message.content` | Pflicht; nicht leere Zeichenkette. `null`, Liste oder Objekt → Block | Antworttext für den Output-Filter |
| `choices[0].finish_reason` | Pflicht; nach Abbildung `stop` oder `length` | wird an den Client gegeben |
| `usage` | optional; siehe 5.4 | Antwort und Nutzungszähler |
| `id`, `object`, `created`, `model`, `choices[0].index` | optional; falls vorhanden, Typprüfung (Zeichenkette bzw. Ganzzahl) | **verworfen**; das Gateway setzt `id` (Request-ID), `created` und `model` (Alias) selbst (§06 Beispiel) |
| `choices[0].logprobs` | optional; nur `null` zulässig | verworfen |

Erlaubte und gesperrte `finish_reason`-Werte:

| Wert des Zielsystems | Entscheid | Begründung |
|---|---|---|
| `stop` | zulässig | reguläres Ende |
| `length` | zulässig | Ausgabelimit erreicht; der Text wird trotzdem vollständig gefiltert |
| Werte aus `finish_reason_map` | zulässig nach Abbildung | z. B. `model_length` bei Mistral [Q3] |
| `tool_calls`, `function_call` | Block (FC-11) | §03 Output, P06, T04 |
| `content_filter` | Block (FC-11), interner Grund `provider_content_filter` | Antwort ist unvollständig oder ersetzt; kein Teiltext |
| `error` und jeder andere Wert, `null`, fehlend | Block (FC-10) | unbekannter Zustand |

### 5.3 Unbekannte Antwortfelder

Leitgedanke: Nichts aus der Anbieterantwort erreicht den Client ausser Text, `finish_reason` und drei Zählern. Unbekannte Felder können daher nie durchsickern; die Frage ist nur, wann sie auf einen nicht unterstützten Antworttyp hinweisen.

| Ort | Feld | Wert | Entscheid |
|---|---|---|---|
| oberste Ebene, `usage`, `choices[0]` | unbekannt (z. B. `system_fingerprint`, `service_tier`, `timings` bei llama.cpp [Q5]) | beliebig | verwerfen; nur ein Zähler «unbekannte Felder» ohne Feldnamen und ohne Werte |
| `message` | `tool_calls`, `function_call`, `audio` | nicht `null` und nicht leer | Block (FC-11) |
| `message` | `refusal` | nicht `null` und nicht leer | Block (FC-11); der Ablehnungstext wird nicht weitergegeben |
| `message` | `annotations` | nicht leere Liste | Block (FC-11); Verweise auf abgerufene Quellen sind ein nicht unterstützter Typ |
| `message` | in `discard_message_fields` gelistet (z. B. Felder für Denkschritte lokaler Modelle; Feldnamen je Server UNVERIFIZIERT (Modellwissen)) | beliebig | verwerfen, nie weitergeben, nie protokollieren |
| `message` | sonstiges unbekanntes Feld | `null`, leere Zeichenkette, leere Liste | verwerfen |
| `message` | sonstiges unbekanntes Feld | nicht leer | Block (FC-11) |
| `choices` | mehr als ein Element | – | Block (FC-10); `n` wurde nie gesendet |

Annahme: Verworfene Felder aus `discard_message_fields` gelten nicht als Output im Sinn von §03, weil sie das Gateway nicht verlassen. Der Output-Filter sieht ausschliesslich `content`.

### 5.4 Nutzungszähler

| Fall | Verhalten |
|---|---|
| `usage` vorhanden; `prompt_tokens`, `completion_tokens`, `total_tokens` sind Ganzzahlen von 0 bis 10'000'000 | die drei Werte werden übernommen; weitere Unterfelder verworfen |
| `usage` fehlt oder ist `null` | Feld in der Clientantwort **weglassen** (§06); Metrik `usage_missing`; Antwort bleibt gültig |
| `usage` vorhanden, aber unvollständig oder mit falschem Typ | wie fehlend behandeln; Metrik `usage_invalid` |

Die OpenAI-Referenz führt `usage` als optional [Q2], Mistral als Pflichtfeld der Antwort [Q3]. Für Ollama nennt die Kompatibilitätsseite `usage` nur im Zusammenhang mit Streaming [Q4]; das Verhalten ohne Streaming ist je Version zu messen. Der Adapter schätzt keine Tokens; ob und wie COST-01 fehlende Werte ersetzt, ist offen (OP-04).

## 6. Fail-closed-Regeln

`pd` = `provider_dispatched`. HTTP-Codes gemäss API-Vertrag 6.5; dieser Abschnitt führt keine neuen Codes ein. Werte in Klammern sind `details.reason`.

| Regel | Auslöser | Verhalten | Code | pd |
|---|---|---|---|---|
| FC-01 | Vorprüfung 2.3 scheitert (Status, Profil, Register, Datenklasse) | keine Verbindung | 403 `FORBIDDEN` (`MODEL_NOT_APPROVED`); Datenklasse ausserhalb `allowed_data_classes`: 403 `POLICY_BLOCKED` (`POLICY_RULE`), Zuordnung gemäss AN-05 | false |
| FC-02 | Secret fehlt oder Secret Store nicht erreichbar | keine Verbindung; kein Aufruf ohne Auth | 502 `PROVIDER_ERROR` | false |
| FC-03 | serialisierter Body grösser als `max_request_bytes` oder Ausgabelimit über `max_output_tokens` | keine Verbindung | 502 `PROVIDER_ERROR` | false |
| FC-04 | TLS-Fehler: Zertifikat ungültig, Hostname passt nicht, Protokoll unter 1.2, Kette nicht im Vertrauensanker | Abbruch; **keine** Wiederholung (Präzisierung gegenüber Architekturvalidierung F17, die auch bei TLS-Fehlern eine Wiederholung zulässt: ein Zertifikatsfehler ist kein flüchtiger Zustand); kein Ausweichen auf Klartext oder schwächere Prüfung; Alarm | 502 `PROVIDER_ERROR` | false |
| FC-05 | Antwortstatus 3xx (Redirect) | `Location` wird weder gelesen noch gefolgt; Body verworfen; Alarm «unerwarteter Egress-Versuch» | 502 `PROVIDER_ERROR` | true |
| FC-06 | Antwortstatus 429 | Body verworfen; `Retry-After` des Anbieters wird nicht durchgereicht | 502 `PROVIDER_ERROR` (`PROVIDER_RATE_LIMITED`) | true |
| FC-07 | jeder andere Status ausser 200 (auch 201, 202, 204, 401, 403, 5xx) | Body höchstens bis zum Grössenlimit gelesen und verworfen; nur Statusklasse als Metrik | 502 `PROVIDER_ERROR` | true |
| FC-08 | Zeitüberschreitung nach Sendebeginn (Write, Read oder `total_deadline_s`) | Verbindung schliessen, nicht in den Pool zurückgeben; Teilantwort verwerfen | 504 `PROVIDER_TIMEOUT` | true |
| FC-09 | Überlänge: `Content-Length` oder gelesene Bytes über `max_response_bytes`; komprimierte Antwort trotz `identity` | Lesen abbrechen, Verbindung schliessen, nichts parsen | 502 `PROVIDER_ERROR` | true |
| FC-10 | ungültiges JSON, falscher Medientyp, Schemaverstoss, unbekannter `finish_reason`, Verbindungsabbruch mitten in der Antwort | Antwort verwerfen | 502 `PROVIDER_ERROR` | true |
| FC-11 | Toolcall, `function_call`, Audio, Ablehnung, Inhaltsfilter des Anbieters, nicht unterstützter Inhaltstyp, unbekanntes nicht leeres `message`-Feld | Antwort sperren (§03 Output) | 502 `PROVIDER_ERROR` | true |
| FC-12 | Verbindungsaufbau scheitert **vor** dem ersten Anfragebyte: DNS-Fehler, Verbindung abgelehnt, Connect- oder Pool-Timeout | höchstens **eine** Wiederholung gegen denselben Endpunkt innerhalb der Gesamtfrist; danach Fehler | 502 `PROVIDER_ERROR`; bei Connect-Timeout 504 `PROVIDER_TIMEOUT` | false |
| FC-13 | Sicherung je Route ausgelöst (Circuit Breaker offen) | keine Verbindung | 502 `PROVIDER_ERROR` | false |
| FC-14 | unerwarteter interner Fehler im Adapter | wie FC-10, falls bereits gesendet; sonst ohne Verbindung | 502 `PROVIDER_ERROR` | je nach Zeitpunkt |

Übergreifende Regeln:

1. **Keine Wiederholung nach unklarem Zustand.** Sobald ein Byte der Anfrage geschrieben wurde, wiederholt der Adapter nie, auch nicht bei Verbindungsabbruch auf einer wiederverwendeten Verbindung (§06).
2. **Kein Anbieter- oder Regionswechsel.** FC-12 wiederholt nur gegen denselben `endpoint_ref`. Es gibt keine Ausweichroute, keinen zweiten `base_url`, kein Ersatzmodell (§02 Schritt 6, T10). Ein Wechsel ist immer eine Konfigurationsänderung mit Freigabe.
3. **Kein Fehlertext des Anbieters** gelangt in Antwort, Log, Trace oder Audit. Erlaubt sind: Statusklasse, interner Grundcode aus einer festen Liste, Dauer, Bytezahl.
4. **Kein Teiltext.** Der Output-Filter erhält nur eine vollständig gelesene, vollständig validierte Antwort.
5. **Zielprüfung der Adresse.** Vor dem Verbinden prüft der Adapter die aufgelöste IP gegen das Profil: `external` verweigert private, Loopback-, Link-Local- und Metadaten-Adressen; `local` erlaubt nur die im Register genannten Netze. Läuft `external` über einen festen Egress-Proxy, löst der Proxy den Zielnamen auf; dann muss die Zielprüfung im Proxy durchgesetzt werden, der Adapter prüft nur die Proxy-Adresse. Diese Prüfung ergänzt die Netzwerkregeln (§04 SSRF), sie ersetzt sie nicht.
6. **Sicherung je Route** zählt nur technische Fehler (FC-04 bis FC-10, FC-12), nie Policy-Blocks; Schwellenwerte legt der Betrieb fest (OP-05).

## 7. Unterschiede der Profile

| Punkt | `openai_compatible_external` | `openai_compatible_local` |
|---|---|---|
| Schema | nur `https` | `https`; Klartext nur gemäss ÄV-01 |
| Authentisierung | `bearer` oder `header`, nie `none` | `bearer`, `header` oder `none` |
| Zieladresse | öffentlich, über Egress-Policy des Routers | privates Netz oder Loopback; kein externer Egress (T15) |
| Proxy | optional fester Egress-Proxy | keiner |
| Antwortprüfung, Fail-closed-Regeln, Allowlist | identisch | identisch |

Befunde zu den Zielsystemen, soweit für das Profil relevant (Abruf 14.12.2026):

| Zielsystem | Befund | Folge für das Profil | Quelle |
|---|---|---|---|
| OpenAI-Referenzformat | `finish_reason`: `stop`, `length`, `tool_calls`, `content_filter`, `function_call` (veraltet); `usage` optional; `message` kennt `refusal`, `tool_calls`, `annotations`, `audio` | Grundlage für 5.2 und 5.3 | [Q2] |
| Mistral | `finish_reason`: `stop`, `length`, `model_length`, `error`, `tool_calls`; `usage` Pflicht; eigene Felder `safe_prompt`, `random_seed` | `finish_reason_map: {model_length: length}`; eigene Felder werden nie gesendet | [Q3] |
| Ollama | `/v1/chat/completions` unterstützt u. a. `max_tokens`, `temperature`, `top_p`, `stream`; nicht unterstützt: `tool_choice`, `logit_bias`, `user`, `n`; lokal wird ein API-Schlüssel verlangt, aber ignoriert | `auth_scheme: none` oder Platzhalterwert; der Schutz liegt im Netz, nicht im Schlüssel | [Q4] |
| llama.cpp-Server | Dokumentation erhebt «no strong claims of compatibility»; Antwort enthält zusätzlich `timings`; `--api-key` verfügbar | unbekannte Felder der obersten Ebene verwerfen (5.3) | [Q5] |
| vLLM | `user` wird ignoriert; bietet Chat Completions unter `/v1/chat/completions` | keine Sonderbehandlung; Felder für Denkschritte UNVERIFIZIERT (Modellwissen) | [Q6] |

## 8. Änderungsvorschläge und Annahmen

| ID | Art | Inhalt | Begründung |
|---|---|---|---|
| ÄV-01 | Änderungsvorschlag | Klartext-HTTP für das Profil `local` zulassen, **nur** wenn Gateway und Inferenz-Server auf demselben Host über Loopback oder einen Unix-Socket verbunden sind. In jedem anderen Fall bleibt TLS Pflicht. | §04 verlangt TLS 1.2+ und sieht interne mTLS/Netzwerkisolation «nach Deployment» vor. Ollama und llama.cpp liefern TLS nicht von sich aus mit (UNVERIFIZIERT (Modellwissen)); ein vorgeschalteter TLS-Terminator auf demselben Host bringt auf der Loopback-Strecke keinen Schutzgewinn. Ohne Annahme des Vorschlags gilt: immer TLS. |
| ÄV-02 | Änderungsvorschlag | `provider_configs` verweist per `endpoint_ref` auf ein Endpunkt-Register, das auch Zeitlimits, Grössenlimits und das Fähigkeitsprofil trägt. | §05 nennt `endpoint_ref`, definiert das Ziel aber nicht (GAP-DATA-15). Limits und Profil sind sicherheitsrelevant und sollen nicht über die Control Plane eines Mandanten änderbar sein. |
| ÄV-03 | Änderungsvorschlag (Architekturvalidierung) | `ProviderPort.complete` erhält zusätzlich die aufgelöste Route und liefert ein validiertes kanonisches Ergebnis statt `ProviderRawResponse` (Abschnitt 2.3). | Vorprüfung und Antwortvalidierung sind adapterspezifisch (Fähigkeitsprofil, `finish_reason_map`). |
| AN-01 | Annahme | Alle Startwerte in 2.1 (Fristen, Grössen) | Die Spezifikation nennt keine Werte; der API-Vertrag führt die Fristen als offen. Messung im Piloten. |
| AN-02 | Annahme | Eine leere Antwort (`content` leer) ist ein Fehler (FC-10), kein gültiges Ergebnis. | Ein leerer Text ist für den Client nicht von einem Defekt unterscheidbar. |
| AN-03 | Annahme | Dem Zielsystem wird keine Request-ID mitgegeben. | Datenminimierung; erschwert die Fehlersuche beim Anbieter (OP-02). |
| AN-04 | Annahme | Felder aus `discard_message_fields` gelten nicht als Output im Sinn von §03. | Sie verlassen das Gateway nicht. |
| AN-05 | Annahme | Eine Datenklasse ausserhalb `allowed_data_classes` ist ein Policy-Entscheid (403 `POLICY_BLOCKED`), Status-, Profil- und Registerfehler sind fehlende Freigabe (403 `FORBIDDEN`). | API-Vertrag 6.5 regelt den Fall nicht ausdrücklich; die Prüfung im Adapter ist eine zweite Linie hinter der Policy Engine. |

## 9. Prüfbarkeit

| Regel | Nachweis mit Fake Provider | Spec-Test |
|---|---|---|
| Allowlist 3.1 und 3.2 | Fake Provider zeichnet Schlüssel und Headernamen auf; Vergleich mit fester Liste; Anfrage mit Zusatzfeldern am Eingang erzeugt keinen Aufruf | T07, T08 |
| FC-05 | Fake Provider antwortet 302 auf einen zweiten Listener; dieser darf keinen Aufruf sehen | T07 |
| FC-04 | selbst signiertes Zertifikat, falscher Hostname | T07 |
| FC-06 bis FC-10 | 429, 500, verzögerte Antwort, abgeschnittenes JSON, Body über dem Limit, doppelte Schlüssel | T10 |
| FC-11 | Antwort mit `tool_calls`, `finish_reason: tool_calls`, `content` als Liste | T04 |
| Regeln 1 und 2 | Zähler am Fake Provider: genau ein Aufruf je Anfrage nach Sendebeginn; kein Aufruf an eine andere Route | T10 |
| 5.4 | Antwort ohne `usage` → Clientantwort ohne `usage` | §06 |
| Profil `local` | Aufruf bei gesperrtem Internet | T15 |

## 10. Quellen

| Nr. | Quelle | Abruf |
|---|---|---|
| Q1 | HTTPX, Timeouts (Standard 5 s; Connect, Read, Write, Pool): https://www.python-httpx.org/advanced/timeouts/ | 14.12.2026 |
| Q2 | OpenAI API-Referenz, Chat-Completion-Objekt: https://developers.openai.com/api/reference/resources/chat | 14.12.2026 |
| Q3 | Mistral API-Referenz, Chat Completion: https://docs.mistral.ai/api/endpoint/chat | 14.12.2026 |
| Q4 | Ollama, OpenAI-Kompatibilität: https://docs.ollama.com/api/openai-compatibility | 14.12.2026 |
| Q5 | llama.cpp, README des Servers: https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md | 14.12.2026 |
| Q6 | vLLM, Online Serving: https://docs.vllm.ai/en/latest/serving/online_serving/ | 14.12.2026 |
| Q7 | HTTPX, Transports («retried … in case an httpx.ConnectError or an httpx.ConnectTimeout occurs»): https://www.python-httpx.org/advanced/transports/ | 14.12.2026 |

Alle Befunde sind Momentaufnahmen der Dokumentation, nicht eigene Messungen. Die Seiten Q2, Q3 und Q5 wurden nur teilweise ausgewertet (Seitenlänge); nicht ausgeführt wurde ein Aufruf gegen ein echtes Zielsystem. Die Befunde Q1 bis Q6 wurden im Review erneut abgerufen und bestätigt. UNVERIFIZIERT (Modellwissen): Standardwert von `retries` im httpx-Transport (Q7 nennt keinen, daher ausdrücklich `retries=0`), TLS-Fähigkeit von Ollama und llama.cpp ohne Vorschaltkomponente, Feldnamen für Denkschritte.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Wird ÄV-01 (Klartext auf Loopback) angenommen? | A: immer TLS. B: Ausnahme nur Loopback/Unix-Socket. | B für On-Premises mit einem Host; Entscheid durch Security Engineer |
| OP-02 | Korrelationskennung an das Zielsystem senden? | A: keine. B: zufällige, nicht ableitbare Kennung je Aufruf in einem festen Header. | A im MVP; B prüfen, falls Anbieter-Support sie verlangt |
| OP-03 | Fähigkeitsprofil je Endpunkt oder je Modell? | A: je Endpunkt. B: je Endpunkt mit Übersteuerung je `model_id`. | B, sobald ein Endpunkt Modelle mit verschiedenem Verhalten bedient |
| OP-04 | Umgang mit fehlender `usage` in `usage_daily` und Budgets | A: als unbekannt führen. B: lokale Schätzung, gekennzeichnet. | Entscheid in COST-01; der Adapter schätzt nicht |
| OP-05 | Startwerte für Fristen, `max_response_bytes`, Parallelität und Sicherung je Route | Messung mit Pilot-Zielsystemen | Werte aus AN-01 bis zur Messung |
| OP-06 | Schutz gegen DNS-Umlenkung zwischen Adressprüfung und Verbindungsaufbau | A: nur Netzwerkregeln. B: Verbindung auf die geprüfte IP mit SNI/Host aus dem Register. | B im Spike prüfen (Machbarkeit mit httpx nicht verifiziert) |
| OP-07 | Verhalten von Ollama, vLLM und llama.cpp bei `usage`, `finish_reason` und Zusatzfeldern ohne Streaming | Messung je gepinnter Version in der Kompatibilitäts-Checkliste | vor Freigabe jeder lokalen Route |
