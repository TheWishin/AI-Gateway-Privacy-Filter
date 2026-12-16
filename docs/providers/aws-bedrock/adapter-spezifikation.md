# Adapter-Spezifikation AWS Bedrock (Converse API)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 (Request Lifecycle Schritt 6 und 7), §03 Output und Fail closed, §04 (SSRF, Secret Exposure, Auth und Schlüssel), §05 (`provider_configs`, `model_routes`), §06 Data Plane und Fehlervertrag, §10 T07 und T10; Charter H7

Rolle: Cloud-Integrationsarchitekt. Abrufdatum aller Quellen: 15.12.2026 (Schweizer Zeit); Kürzel [B1] bis [B10] in Abschnitt 10. Aussagen ohne Quelle sind als «UNVERIFIZIERT (Modellwissen)» markiert. Begriffe und Gliederung folgen `../anthropic/adapter-spezifikation.md`; Fehlercodes und `provider_dispatched` folgen `../../architecture/api-vertrag.md` Abschnitt 6.5 und 6.7. Regionen, Profile und Jurisdiktionsklassen stehen in `faktenblatt-regionen-und-modelle.md` (im Folgenden «Faktenblatt»).

**Geltung:** Bedrock gehört laut Charter §13 nicht zum Demo-Schnitt D1. Dieses Dokument bereitet einen späteren Release vor; bis zur Anbieterfreigabe (§09) bleibt jede Bedrock-Route deaktiviert.

## 1. Grundentscheid

| Punkt | Festlegung |
|---|---|
| Eingang | Kanonische Anfrage nach Policy-Prüfung, Transformation und Egress-Recheck (§02 Schritt 5), als Typ `ApprovedEgressPayload` (wie Anthropic-Adapter) |
| Ziel-API | `POST /model/{modelId}/converse` am Endpunkt `bedrock-runtime.{region}.amazonaws.com` [B1] [B3] |
| Nicht verwendet | `InvokeModel`, `ConverseStream`, `InvokeModelWithResponseStream`, Endpunkt `bedrock-mantle` (Begründung 1.1) |
| Ausgang | Kanonische Antwort `chat.completion` gemäss §06 |
| Nicht Aufgabe des Adapters | Erkennung, Transformation, Output-Filter, Audit, Quoten, Routenfreigabe |

### 1.1 Converse gegenüber InvokeModel

| Kriterium | Converse [B1] | InvokeModel [B2] | Gewicht |
|---|---|---|---|
| Anfrageform | Einheitliches Schema für alle Modelle mit Nachrichten («consistent interface that works with all models that support messages») | Body im Format des jeweiligen Modellanbieters; Format je Modell in «Inference parameters» | hoch: Allowlist einmal statt je Modellfamilie |
| Stop-Grund | Aufzählung `stopReason` mit festen Werten | modellspezifisch | hoch: prüfbare Abbildung |
| Antwortinhalt | Union `ContentBlock`, genau ein Mitglied je Block [B4] | modellspezifisch | hoch: unbekannte Typen eindeutig erkennbar |
| Token-Nutzung | `usage.inputTokens`, `outputTokens`, `totalTokens` | modellspezifisch | mittel |
| Schmuggelweg für Felder | `additionalModelRequestFields` (beliebiges JSON) | ganzer Body | Converse: Feld wird nie gesendet (Abschnitt 4) |
| IAM-Aktion | `bedrock:InvokeModel` | `bedrock:InvokeModel` | gleich [B1] [B2] |

**Entscheid:** Converse. Die Abstraktion erlaubt einen Adapter für alle Bedrock-Modelle mit einer festen Allowlist. Nachteil: AWS kann Felder und Aufzählungswerte ergänzen (zuletzt sichtbar an `outputConfig`, `serviceTier`, `projectIdentifier`); der Adapter behandelt Unbekanntes deshalb als Sperrgrund, nicht als Durchreichung.

### 1.2 Modell-ID gegenüber Inferenzprofil-ID

`modelId` akzeptiert unter anderem Basismodell-ID oder -ARN, Inferenzprofil-ID oder -ARN, ARN eines Prompts aus Prompt management und ARN von Provisioned Throughput [B1].

1. `model_routes.model_id` speichert genau eine ID in Kurzform, zum Beispiel `eu.anthropic.claude-haiku-5-5` (Inferenzprofil) oder eine Basismodell-ID ohne Präfix. ARN-Formen, Prompt-ARN, Prompt-Router, Marketplace-Endpunkte und Provisioned Throughput sind nicht zulässig (Annahme A-1: im MVP nicht benötigt; Prompt-ARN würde Systemtext ausserhalb des Gateways einspielen).
2. Aus Zürich (`eu-central-2`) ist laut Faktenblatt Abschnitt 1 kein Textmodell regionsgebunden aufrufbar; Claude nur über `eu.`- oder `global.`-Profile. Die Jurisdiktionsklasse leitet sich aus der Zielregionsliste ab (Faktenblatt Regel 2), nie aus dem Adapter.
3. Die Converse-Antwort enthält **kein** Feld `model` [B1]. Ein Abgleich wie im Anthropic-Adapter (dort A-6) ist nicht möglich. Die tatsächliche Zielregion ist nur nachträglich über CloudTrail sichtbar (Faktenblatt Regel 12).

## 2. Feste Verbindungsparameter

| Nr. | Parameter | Wert | Bezug |
|---|---|---|---|
| V1 | URL | `https://bedrock-runtime.<region>.amazonaws.com/model/<modelId>/converse`; `region` und `modelId` nur aus `provider_configs`/`model_routes` der freigegebenen Route | §02 Schritt 6, [B1] |
| V2 | Egress | genau dieser Host, Port 443, TLS mit Zertifikatsprüfung; Netzwerkregel je freigegebener Region | §04 SSRF |
| V3 | Pfadkodierung | `modelId` wird als ein Pfadsegment kodiert (`:` in IDs wie `…-v1:0` wird zu `%3A`); dieselbe Kodierung geht in die Signatur ein. Ob Bedrock doppelte Kodierung im kanonischen URI erwartet: UNVERIFIZIERT (Modellwissen), Vertragstest OP-6 | [B7] |
| V4 | Redirects | nie verfolgt (`follow_redirects=False`); 3xx gilt als Anbieterfehler | §04, T07 |
| V5 | Proxy | `trust_env=False`; Proxy nur bei ausdrücklicher Konfiguration | H7 |
| V6 | Client | direkter `httpx`-Aufruf; kein `boto3`-Client für Inferenz (Abschnitt 6) | H7 |
| V7 | Regionswechsel | keiner: Region, Profil und Modell sind Teil der Route; kein Wechsel von `eu.` auf `global.`, keine andere Quellregion | §02 Schritt 6, Faktenblatt Regel 7 |

## 3. Kopfzeilen der Anfrage (vollständige Allowlist)

| Nr. | Kopfzeile | Wert | Signiert |
|---|---|---|---|
| H1 | `host` | Host aus V1 | ja (Pflicht [B7]) |
| H2 | `content-type` | `application/json` | ja (Pflicht, falls vorhanden [B7]) |
| H3 | `x-amz-date` | UTC `YYYYMMDDTHHMMSSZ` [B6] | ja |
| H4 | `x-amz-security-token` | Sitzungstoken der temporären Credentials | ja [B7] |
| H5 | `authorization` | `AWS4-HMAC-SHA256 Credential=<Zugangs-ID>/<YYYYMMDD>/<region>/bedrock/aws4_request, SignedHeaders=…, Signature=…` [B7]; Dienstcode `bedrock` UNVERIFIZIERT (Modellwissen) | – |
| H6 | `accept` | `application/json` | ja (Annahme A-2) |

Regeln: Keine Client-Kopfzeile wird übernommen. Nie gesendet: `X-Amzn-Bedrock-*`, `x-amzn-trace-id`, `traceparent`, `baggage`, `user-agent` mit Mandanten- oder Personenbezug, `Authorization: Bearer …` (Bedrock-API-Schlüssel, Abschnitt 5.3). Zugangs-ID, Secret und Sitzungstoken erscheinen in keinem Log, Trace oder Fehlertext.

## 4. Abbildung der Anfrage (kanonisch → Converse)

Der Body wird als neues Objekt aus genau diesen Feldern erzeugt (§02 Schritt 6).

| Nr. | Kanonisches Feld | Converse-Feld | Regel | Quelle |
|---|---|---|---|---|
| R1 | `model` (Alias) | Pfadparameter `modelId` | Alias → `model_routes.model_id` der aktiven, freigegebenen Route; Alias verlässt das Gateway nie | §05, [B1] |
| R2 | `max_tokens` (1 bis 2048) | `inferenceConfig.maxTokens` | unverändert; fehlt er, setzt das Gateway vorher den Standardwert (wie Anthropic A-3) | [B1] |
| R3 | `messages[].role` `user`/`assistant` | `messages[].role` | 1:1; andere Rollen → Abbruch vor Versand | [B1] |
| R4 | `messages[].content` (String) | `messages[].content` = `[{"text": "<String>"}]` | genau ein Block `text` je Nachricht | [B4] |
| R5 | Reihenfolge, ≤ 30 Nachrichten | `messages` | unverändert; letzte Nachricht muss `user` sein (Anthropic AV-2) | – |
| R6 | serverseitige Systemvorlage | `system` = `[{"text": "<Vorlage>"}]` | nur aus Routenkonfiguration; ohne Vorlage weglassen | [B1] |
| R7 | `stream: false` | – | kein Feld; Streaming nur über eigene Operation `ConverseStream`, die nie aufgerufen wird | [B1] |
| R8 | – (Routenprofil) | `outputConfig.effort` | optional, nur aus Routenprofil (Anthropic AV-3); Wertebereich je Modell UNVERIFIZIERT | [B1] |

Prüfregel: Ein Test vergleicht den am Fake Provider empfangenen Body gegen die Schlüsselmenge {`messages`, `system`, `inferenceConfig`, `outputConfig`} und `inferenceConfig` gegen {`maxTokens`}. Jedes weitere Feld lässt den Test scheitern.

### 4.1 Nie gesendete und unterdrückte Felder

| Gruppe | Felder | Grund |
|---|---|---|
| Streaming | Operation `ConverseStream`, `InvokeModelWithResponseStream` | §02 Schritt 7 |
| Werkzeuge | `toolConfig`; Blöcke `toolUse`, `toolResult`, `toolAddition`, `toolRemoval` | §06, P06 |
| Bilder, Dateien, Medien | Blöcke `image`, `document`, `video`, `audio`, `searchResult` | §06 |
| Strukturierte Ausgabe | `outputConfig.textFormat` | §06 `response_format` nur Text |
| Zustand, Zwischenspeicher | Block `cachePoint`, `promptVariables` (Prompt management), `projectIdentifier` (Standardprojekt) | keine anbieterseitige Zustandshaltung; Projekt siehe OP-5 |
| Freies JSON | `additionalModelRequestFields`, `additionalModelResponseFieldPaths` | würde die Allowlist umgehen |
| Leitplanken des Anbieters | `guardrailConfig`, Block `guardContent` | nicht Teil des Gateway-Vertrags; Ergebnisse (`trace`) enthielten Treffertexte (`match`) [B1] |
| Zuordnung, Protokoll | `requestMetadata` | Schlüssel-Wert-Paare «to filter invocation logs» [B1]; keine Mandanten- oder Benutzerkennung an den Anbieter |
| Dienstklasse, Leistung | `serviceTier`, `performanceConfig` | Kostenwirkung ungeklärt |
| Sampling, Stopp | `temperature`, `topP`, `stopSequences` | kein kanonisches Feld im MVP (api-vertrag 6.4) |
| Denkphase | `additionalModelRequestFields.thinking` | Annahme A-3: Freigabe nur für Routen, deren Modell ohne Denkphase antwortet oder sie über `effort` begrenzt; Steuerung über Converse für Claude 5.x UNVERIFIZIERT (OP-4) |

## 5. Authentisierung

### 5.1 Signature Version 4

| Punkt | Sachstand | Quelle |
|---|---|---|
| Signierte Bestandteile | kanonische Anfrage aus Methode, URI-kodiertem Pfad, Query-String, kanonischen Kopfzeilen, Liste `SignedHeaders`, SHA-256 des Bodys (hex) | [B7] |
| Pflicht-Kopfzeilen in der Signatur | `host`, `content-type` (falls gesendet), jede `x-amz-*`-Kopfzeile, bei temporären Credentials `x-amz-security-token` | [B7] |
| Schlüsselableitung | HMAC-Kette über Datum, Region, Dienst, `aws4_request`; Signatur gilt für eine Region und einen Tag | [B5] [B7] |
| Uhrzeit | Zeitstempel UTC ohne Millisekunden; Datum im Credential-Scope muss zum Zeitstempel passen; «In most cases, a request must reach AWS within five minutes of the time stamp» | [B5] [B6] |
| Integrität | Body-Hash in der Signatur: Jede Veränderung des Bodys nach dem Signieren macht die Anfrage ungültig | [B5] |

Regeln:

1. Signiert wird als letzter Schritt nach dem Serialisieren; die signierten Bytes sind die gesendeten Bytes.
2. Die Systemuhr des Gateways wird per NTP synchronisiert und überwacht. Abweichung über 60 s → Health `ready` = nein und keine Bedrock-Aufrufe (Annahme A-4: Schwelle deutlich unter fünf Minuten).
3. Keine Signatur über die Query-String-Variante (vorsignierte URL).

### 5.2 Identitäten

| Option | Lebensdauer | Bewertung |
|---|---|---|
| A: IAM-Rolle mit temporären Credentials über STS `AssumeRole` | 900 s bis zur maximalen Sitzungsdauer der Rolle (1 bis 12 h), Standard 3600 s; Rollenverkettung höchstens 1 h [B9] | **Empfehlung.** Erfüllt §04 «kurzlebige Credentials». Für Kundenkonten (BYOK) mit Vertrauensrichtlinie und `ExternalId` [B9]. |
| B: Langlebige Zugangsschlüssel eines IAM-Benutzers | bis zur Rotation | abgelehnt; AWS verweist auf «Alternatives to long-term access keys» [B8] |
| C: Bedrock-API-Schlüssel kurzfristig | bis 12 h, nur in der erzeugenden Region, erbt Rechte des Prinzipals [B8] | nicht im MVP: Inhaberschlüssel ohne Bindung an Anfrage und Zeitpunkt; geht ein Wert verloren, ist er bis Ablauf voll nutzbar |
| D: Bedrock-API-Schlüssel langfristig | bis konfiguriertes Ablaufdatum; legt IAM-Benutzer an; «for exploration only» [B8] | abgelehnt |

Regeln zur Option A:

1. Im Secret Store (`secret_ref`) liegt nur, was die Basisidentität des Gateways braucht. Rollen-ARN und `ExternalId` stehen in `provider_configs` (kein Geheimnis, aber nur `provider:manage`).
2. Sitzungsdauer 900 s; Erneuerung spätestens 300 s vor Ablauf, nie während einer laufenden Anfrage. Läuft die Sitzung ab und ist keine neue verfügbar → kein Aufruf, 502 mit `provider_dispatched: false`.
3. Die Herkunft der Basisidentität (Workload-Rolle der Hosting-Plattform oder eigene Lösung ausserhalb von AWS) hängt von ADR-004 Hosting ab: OP-2.
4. Die Gateway-Rolle verbietet API-Schlüssel ausdrücklich: Deny `bedrock:CallWithBearerToken` [B8].

### 5.3 Minimale IAM-Richtlinie (synthetisch)

Beispiel für Route `(bedrock-runtime.eu-central-2.amazonaws.com, eu-central-2, eu.anthropic.claude-haiku-5-5)`, Konto `111122223333` (Beispielkonto der AWS-Dokumentation). Zielregionen laut Faktenblatt 4.1. AWS verlangt bei einem Profil zusätzlich das Basismodell «in each Region associated with it»; mit `bedrock:InferenceProfileArn` ist das Basismodell nur über das Profil nutzbar [B10].

```json
{"Version":"2012-10-17","Statement":[
 {"Sid":"Profile","Effect":"Allow","Action":["bedrock:InvokeModel"],
  "Resource":["arn:aws:bedrock:eu-central-2:111122223333:inference-profile/eu.anthropic.claude-haiku-5-5"]},
 {"Sid":"ModelViaProfileOnly","Effect":"Allow","Action":["bedrock:InvokeModel"],
  "Resource":["arn:aws:bedrock:eu-central-1::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-central-2::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-north-1::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-south-1::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-south-2::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-west-1::foundation-model/anthropic.claude-haiku-5-5","arn:aws:bedrock:eu-west-3::foundation-model/anthropic.claude-haiku-5-5"],
  "Condition":{"StringEquals":{"bedrock:InferenceProfileArn":"arn:aws:bedrock:eu-central-2:111122223333:inference-profile/eu.anthropic.claude-haiku-5-5"}}},
 {"Sid":"NoGlobalRouting","Effect":"Deny","Action":["bedrock:InvokeModel*"],"Resource":"*",
  "Condition":{"StringEquals":{"aws:RequestedRegion":"unspecified"}}},
 {"Sid":"NoStreamNoBearer","Effect":"Deny","Action":["bedrock:InvokeModelWithResponseStream","bedrock:CallWithBearerToken"],"Resource":"*"}
]}
```

Hinweise: (1) `bedrock:InvokeModel` statt `bedrock:InvokeModel*` schliesst Streaming aus; Converse benötigt `bedrock:InvokeModel` [B1]. (2) AWS verlangt die Berechtigung «on both the inference target and the project» [B1]; ARN-Form des Standardprojekts UNVERIFIZIERT (OP-5). (3) Die Basismodell-ID ohne `eu.` ist aus der Profil-ID abgeleitet: UNVERIFIZIERT, beim Nachweis mit `GetInferenceProfile` prüfen (Faktenblatt Regel 10).

## 6. Zeitlimits und Wiederholungen

| Nr. | Regel |
|---|---|
| Z1 | Verbindungsaufbau 5 s, Gesamtfrist je Anfrage 60 s (konfigurierbar je Route, höchstens 120 s); Annahme A-5, nach Messung festlegen |
| Z2 | Die Antwort wird vollständig gepuffert, Obergrenze 1 MiB (Annahme A-5); Überschreitung → Abbruch, 502 |
| Z3 | Wiederholung **nur**, wenn die Anfrage eindeutig nicht gesendet wurde: DNS-Fehler, TCP-Verbindung abgelehnt, TLS-Handshake gescheitert, Verbindungs-Timeout vor dem ersten gesendeten Byte. Höchstens 1 Wiederholung, gleiche Route (§06) |
| Z4 | Keine Wiederholung nach dem ersten gesendeten Byte, auch nicht bei 429, 5xx, `ExpiredTokenException` oder Lese-Timeout (§06 «keine automatischen Retries nach unklarem Providerzustand») |
| Z5 | Kein Ausweichen auf andere Region, anderes Profil oder anderes Modell (§02 Schritt 6, T10) |
| Z6 | Kein AWS-SDK-Client für Inferenz: Laut AWS wiederholt das SDK etwa `ModelNotReadyException` «automatically … up to 5 times» [B1]. Wird für STS ein SDK genutzt, dann mit `max_attempts = 1` und ohne zusätzliche Kopfzeilen (Konfigurationsname UNVERIFIZIERT) |
| Z7 | Keine Telemetrie, keine Auto-Instrumentierung der HTTP-Bibliothek mit Kopfzeilen- oder Body-Erfassung (§08) |

## 7. Abbildung der Antwort (Converse → kanonisch)

### 7.1 Vorbedingungen (sonst 502 `PROVIDER_ERROR`, `provider_dispatched: true`)

1. HTTP 200, `content-type` beginnt mit `application/json`, Body gültiges JSON ohne doppelte Schlüssel, innerhalb Z2.
2. `output` enthält genau das Mitglied `message` (Union [B1]); `output.message.role` = `assistant`.
3. `output.message.content` ist eine Liste; jeder Block hat genau ein Mitglied aus Tabelle 7.2.
4. `stopReason` ist ein Wert aus Tabelle 7.3.
5. `trace`, `additionalModelResponseFields` sind abwesend (nie angefordert); sonst sperren.

Unbekannte Felder auf oberster Ebene (`metrics`, `serviceTier`, `performanceConfig`, künftige Felder) werden ignoriert und nie weitergegeben.

### 7.2 Inhaltsblöcke

| Block | Verhalten |
|---|---|
| `text` | übernehmen; mehrere Textblöcke in Reihenfolge ohne Trennzeichen verketten |
| `reasoningContent` | gemäss Entscheid zu Anthropic AV-4; bis dahin sperren (fail closed) |
| `toolUse`, `toolResult`, `toolAddition`, `toolRemoval` | sperren (§03 Output) |
| `citationsContent`, `image`, `document`, `video`, `audio`, `searchResult`, `guardContent`, `cachePoint` | sperren |
| fehlend, leer, mehrere Mitglieder, unbekannt | sperren |

### 7.3 `stopReason` → `finish_reason`

Werteliste laut [B1]; kanonische Werte `stop`, `length`, `content_filter`.

| `stopReason` | Kanonisch | Verhalten |
|---|---|---|
| `end_turn` | `stop` | Text an Output-Filter; leerer Text → 502 (wie Anthropic OP-3) |
| `max_tokens` | `length` | Text (auch leer) an Output-Filter |
| `model_context_window_exceeded` | `length` | wie `max_tokens` (Annahme A-6) |
| `content_filtered` | `content_filter` | vorhandenen Text an Output-Filter, sonst `""`; HTTP 200 (wie Anthropic A-5) |
| `guardrail_intervened` | – | sperren: es wird keine Leitplanke gesendet, Wert unerwartet |
| `stop_sequence` | – | sperren: keine Stopp-Sequenzen gesendet |
| `tool_use`, `malformed_tool_use` | – | sperren (§03 Output) |
| `malformed_model_output` | – | sperren |
| unbekannt oder fehlend | – | sperren |

### 7.4 Übrige Felder und `usage`

| Converse-Feld | Kanonisch | Regel |
|---|---|---|
| – | `id` = `request_id`, `object`, `created`, `choices[0].index` = 0, `model` = Alias | vom Gateway gesetzt; Converse liefert kein `id` und kein `model` [B1] |
| `output.message.role` | `choices[0].message.role` | Konstante `assistant` |
| verketteter Text | `choices[0].message.content` | erst nach Output-Filter (§03) |
| `usage.inputTokens` | `usage.prompt_tokens` | 1:1 |
| `usage.outputTokens` | `usage.completion_tokens` | 1:1 |
| – | `usage.total_tokens` | Summe der beiden; `usage.totalTokens` nur zur Plausibilisierung |
| `usage.cacheReadInputTokens`, `cacheWriteInputTokens`, `cacheDetails` | – | erwartet 0 oder abwesend (kein `cachePoint`); Wert > 0 → Metrik, Antwort bleibt gültig |
| `metrics.latencyMs` | – | nur interne Metrik |

Regel `usage` (§06): Fehlt `usage`, ist `inputTokens` oder `outputTokens` keine nicht negative Ganzzahl, oder weicht `totalTokens` von der Summe ab, wird das kanonische `usage` weggelassen und eine Metrik erhöht. Keine Schätzung. Ob `inputTokens` Cache-Tokens einschliesst: UNVERIFIZIERT; ohne `cachePoint` ohne Wirkung.

## 8. Fehlerabbildung

Kein Text aus Anbieterantworten (Body-Feld `message`, Kopfzeilen) gelangt an Client, Log oder Audit. Klassifiziert wird nach HTTP-Status und Fehlertyp. Der Fehlertyp steht nach Modellwissen in der Kopfzeile `x-amzn-ErrorType` (UNVERIFIZIERT); er wird gegen eine feste Werteliste geprüft und nur als Metrik-Label verwendet, Unbekanntes als `other`. `pd` = `details.provider_dispatched`; bei `pd = true` zusätzlich `X-Should-Retry: false` (api-vertrag 6.7).

| Situation / Status | Fehlertyp [B1] [B2] [B3] | Gateway | `details.reason` | pd |
|---|---|---|---|---|
| keine gültige Sitzung, Route nicht aktiv, Uhr abweichend (5.1 Regel 2) | – | 502 `PROVIDER_ERROR` | – | false |
| DNS, Verbindung abgelehnt, TLS gescheitert (nach Z3) | – | 502 `PROVIDER_ERROR` | – | false |
| Timeout im Verbindungsaufbau | – | 504 `PROVIDER_TIMEOUT` | – | false |
| Lese-Timeout, Gesamtfrist Z1 überschritten, Verbindung nach Senden abgebrochen | – | 504 `PROVIDER_TIMEOUT` | – | true |
| 3xx | – | 502 `PROVIDER_ERROR` | – | true |
| 400 | `ValidationException`, `MalformedHttpRequestException`, `RequestAbortedException` | 502 `PROVIDER_ERROR` | – | true |
| 400 | `ServiceQuotaExceededException` (InvokeModel), `ThrottlingException` (laut Common Errors 400) | 502 `PROVIDER_ERROR` | `PROVIDER_RATE_LIMITED` | true |
| 401, 403 | `NotAuthorized`, `AccessDeniedException`, `ExpiredTokenException`, `IncompleteSignature`, `UnrecognizedClientException`, `OptInRequired` | 502 `PROVIDER_ERROR` + Alarm «Bedrock-Berechtigung» | – | true |
| 404 | `ResourceNotFoundException`, `UnknownOperationException` | 502 `PROVIDER_ERROR` + Alarm «Route prüfen» | – | true |
| 408 | `ModelTimeoutException`, `RequestTimeoutException` | 504 `PROVIDER_TIMEOUT` | – | true |
| 413 | `RequestEntityTooLargeException` | 502 `PROVIDER_ERROR` | – | true |
| 424 | `ModelErrorException` | 502 `PROVIDER_ERROR` | – | true |
| 429 | `ThrottlingException` | 502 `PROVIDER_ERROR` | `PROVIDER_RATE_LIMITED` | true |
| 429 | `ModelNotReadyException` | 502 `PROVIDER_ERROR` | – | true |
| 500, 503, andere 5xx | `InternalServerException`, `InternalFailure`, `ServiceUnavailableException` | 502 `PROVIDER_ERROR` | – | true |
| jeder andere Status | – | 502 `PROVIDER_ERROR` | – | true |
| 200 mit Verstoss gegen 7.1 bis 7.3 | – | 502 `PROVIDER_ERROR` | – | true |

Begründungen: (1) 401/403 werden nicht als 401/403 an den Client gegeben, weil sie die Gateway-Identität betreffen, nicht den Client. (2) `pd = true` auch bei Auth-Fehlern, weil die transformierte Anfrage den Gateway bereits verlassen hat (api-vertrag 6.7: «übermittelt oder könnte übermittelt worden sein»). (3) Widerspruch in der AWS-Doku: `ThrottlingException` ist operationsbezogen 429 [B1], in Common Errors 400 [B3]; beide Fälle werden gleich behandelt.

## 9. Testfälle gegen den Fake Provider

Der Fake Provider bildet `POST /model/{modelId}/converse` nach, prüft Form und Vorhandensein der SigV4-Kopfzeilen mit offensichtlich unechten Credentials und öffnet keine Netzverbindung nach aussen.

| ID | Bezug | Aufbau | Erwartung |
|---|---|---|---|
| TB-01 | T07 | Client sendet Feld `toolConfig`, `additionalModelRequestFields` oder `stream: true` | 400 am Eingang, kein Aufruf am Fake |
| TB-02 | T07 | Fake antwortet 302 auf anderen Host | kein Folgeaufruf, 502, pd = true |
| TB-03 | T07 | Route mit `global.`-Profil oder fremder Region ohne Freigabe | 403 `MODEL_NOT_APPROVED`, kein Aufruf |
| TB-04 | T07 | Body am Fake gegen Schlüsselmenge aus Abschnitt 4 | keine weiteren Felder, kein Client-Header, Auth-Kopfzeile ≠ Gateway-Token |
| TB-05 | T07 | Konfigurierter Host weicht von `bedrock-runtime.<region>.amazonaws.com` ab | Route lässt sich nicht aktivieren |
| TB-06 | T10 | Fake antwortet erst nach Gesamtfrist | 504, pd = true, genau 1 Aufruf |
| TB-07 | T10 | Fake verweigert Verbindung beim ersten Versuch | genau 1 Wiederholung; danach 502, pd = false |
| TB-08 | T10 | 429 `ThrottlingException`; 400 `ThrottlingException`; 429 `ModelNotReadyException` | 502, `PROVIDER_RATE_LIMITED` bei den ersten beiden, genau 1 Aufruf, kein Wechsel der Route |
| TB-09 | T10 | 400, 403, 404, 408, 424, 500, 503 mit Canary-Text im Body | Status gemäss Abschnitt 8; Canary in keiner Antwort, keinem Log |
| TB-10 | T10, T04 | 200 mit `toolUse`, mit unbekanntem Block, mit `stopReason` `guardrail_intervened` oder unbekannt | 502, keine Antwortteile an den Client |
| TB-11 | T10 | 200 ohne `usage` | 200 ohne `usage`, Metrik erhöht |
| TB-12 | T03 | Uhr des Gateways um 6 min verstellt | kein Aufruf, 502, pd = false |

## 10. Quellen

Alle offizielle AWS-Dokumentation, abgerufen am 15.12.2026.

| Kürzel | Seite |
|---|---|
| B1 | Converse, API Reference: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html |
| B2 | InvokeModel, API Reference: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_InvokeModel.html |
| B3 | Common Error Types (Bedrock): https://docs.aws.amazon.com/bedrock/latest/APIReference/CommonErrors.html |
| B4 | ContentBlock: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_ContentBlock.html |
| B5 | AWS Signature Version 4 for API requests: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv.html |
| B6 | Elements of an AWS API request signature: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-signing-elements.html |
| B7 | Create a signed AWS API request: https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_sigv-create-signed-request.html |
| B8 | Bedrock API keys: https://docs.aws.amazon.com/bedrock/latest/userguide/api-keys.html |
| B9 | STS AssumeRole: https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html |
| B10 | Prerequisites for inference profiles: https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-prereq.html |

Prüftiefe: nur Dokumentation, kein AWS-Konto, kein echter Aufruf. Die Gültigkeit des JSON-Blocks in 5.3 wurde mit `python3 -c "import json,re,sys; [json.loads(b) for b in re.findall(r'\x60{3}json\n(.*?)\n\x60{3}', open(sys.argv[1]).read(), re.S)]" adapter-spezifikation.md` geprüft (Ergebnis: ein Block, kein Fehler).

## 11. Annahmen

| ID | Inhalt |
|---|---|
| A-1 | Nur Kurzform-IDs von Basismodellen und Systemprofilen; keine ARNs, Prompts, Router, Provisioned Throughput |
| A-2 | `accept: application/json` wird gesendet; von AWS für Converse nicht verlangt |
| A-3 | Denkphase: nur Routen, die ohne zusätzliches JSON-Feld eine reine Textantwort liefern |
| A-4 | Uhrabweichung über 60 s sperrt Bedrock-Aufrufe |
| A-5 | Zeitlimits 5 s / 60 s und Antwortgrenze 1 MiB als Startwerte |
| A-6 | `model_context_window_exceeded` ist eine abgeschnittene Antwort wie `max_tokens` |

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | SigV4-Implementierung | A: eigene Implementierung mit Standardbibliothek (`hmac`, `hashlib`) und AWS-Beispielwerten als Testvektoren. B: `botocore` nur als Signaturbibliothek, ohne Client | A für einen schmalen Adapter (H7), B nur per ADR nach Prüfung von Retries, Kopfzeilen und Credential-Kette |
| OP-2 | Basisidentität für `AssumeRole` ausserhalb von AWS (Schweizer Hosting) | Workload-Identität der Plattform, eigene Föderation, im Notfall langlebiger Schlüssel nur für `sts:AssumeRole` | in ADR-004/ADR-007 entscheiden; langlebige Schlüssel nur mit Rotation und ohne Bedrock-Rechte |
| OP-3 | Protokollierung von Inhalten auf AWS-Seite (Invocation Logging, Missbrauchserkennung) | im Paket Aufbewahrung belegen | vor Routenfreigabe; Converse verweist auf «account or project configuration» [B1] |
| OP-4 | Steuerung der Denkphase für Claude 5.x über Converse | `outputConfig.effort` allein, `additionalModelRequestFields` per Ausnahme, oder nur Modelle ohne Denkphase | bis zum Vertragstest nur Modelle ohne Denkphase freigeben |
| OP-5 | IAM-Berechtigung auf das Standardprojekt (`projectIdentifier`) | ARN-Form im Konto ermitteln und in 5.3 ergänzen | Pflicht vor erster Freigabe |
| OP-6 | Vertragstest gegen die echte API (Pfadkodierung V3, `x-amzn-ErrorType`, Dienstcode `bedrock`, Basismodell-IDs) | manuell ausgelöster Test mit synthetischem Text nach Anbieterfreigabe | in CI nur Fake Provider (§08) |
