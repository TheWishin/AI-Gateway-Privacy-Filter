# Adapter-Spezifikation Azure OpenAI: Abbildung kanonisches Modell auf Chat Completions (v1)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle (Schritte 6 und 7), §03 Output und Fail closed, §04 Auth und Schlüssel, §05 `provider_configs`/`model_routes`, §06 Data Plane und Fehlervertrag; T07, T10, ROUTE-01; Charter H7

Rolle: Cloud-Integrationsarchitekt. Abrufdatum aller Quellen: 15.12.2026. Quellenkürzel `[Qn]` siehe Abschnitt 11. Begriffe, Gliederung und Regelnummern folgen `docs/providers/openai/adapter-spezifikation.md` (im Folgenden «OpenAI-Spezifikation»); wo dieses Dokument nichts Abweichendes sagt, gelten deren Regeln sinngemäss. Fehlercodes und `provider_dispatched` stammen aus `docs/architecture/api-vertrag.md` Abschnitt 6.5 bis 6.7.

## 1. Zweck und Abgrenzung

Der Adapter `azure-openai` setzt eine geprüfte und transformierte kanonische Anfrage in einen Aufruf an eine Azure-OpenAI-Bereitstellung um und führt die Antwort in das Gateway-Antwortschema zurück. Er prüft keine Personendaten und sieht nur transformierten Text.

| Im Dokument | Nicht im Dokument (Verweis) |
|---|---|
| API-Form, Kopfzeilen, Body-Allowlist, Antwortabbildung, Inhaltsfilter der Plattform, Authentisierung, Fehlerabbildung, Zeitlimits, Tests | Verarbeitungsort, Bereitstellungsarten, `region_claim`, SKU-Prüfung: `faktenblatt-regionen-und-modelle.md` (Regeln R1 bis R12 dort) |
| | Aufbewahrung, Missbrauchsüberwachung, Verträge: Nachbardokumente dieses Verzeichnisses |

**Hinweis Demo D1:** Azure ist laut Charter Abschnitt 13 nicht Teil des Demo-Schnitts D1. Diese Spezifikation gilt für das MVP nach D1.

## 2. Wahl der API-Form

Azure bietet zwei Pfadformen für Chat Completions an.

| Kriterium | v1-API `POST {endpoint}/openai/v1/chat/completions` | Datierte API `POST {endpoint}/openai/deployments/{deployment-id}/chat/completions?api-version=YYYY-MM-DD` |
|---|---|---|
| Status | GA; «`api-version` is no longer a required parameter with the v1 GA API» [Q1]. Query-Parameter `api-version` optional, Werte `v1` oder `preview`, Standard `v1` [Q2] | Versionierung über `api-version` im Format YYYY-MM-DD [Q3]. Für Chat verweist [Q3] auf die Referenz der Version `2024-10-21`; neuere Funktionen erschienen zuletzt in monatlichen Vorschauversionen [Q1] |
| Bereitstellung | im Body-Feld `model` steht der **Bereitstellungsname** («Replace with your model deployment name») [Q1] | im Pfad (`deployment-id`) [Q3] |
| Änderungsverhalten | laufend erweitert; «New API response objects might be added to the API response at any time» [Q1] | eingefroren je Datum, aber ohne neue Modellfunktionen (Ableitung aus [Q1] «API evolution») |
| Authentisierung | `api-key` oder `Authorization: Bearer <Entra-Token>` [Q1][Q2] | gleich [Q3] |

**Entscheid (Entwurf):** v1-API mit festem Query-Parameter `api-version=v1`. Begründung: GA-Status, gleiche Body-Form wie der OpenAI-Adapter (Wiederverwendung von Serialisierung und Antwortprüfung), keine Abhängigkeit von einer alternden datierten Version. Der feste Wert `v1` schliesst `preview` aus. Vorschau-Kopfzeilen werden nie gesendet (Z7 im Faktenblatt: Vorschau ist von der EU Data Boundary ausgenommen).

**Folgerisiko «gepinnte Version»:** v1 ist keine eingefrorene Version. Neue Antwortfelder können ohne Ankündigung erscheinen [Q1]. Gegenmassnahme: strikte Antwortprüfung mit Unterscheidung «inhaltstragend → blockieren» und «Metadaten → ignorieren» (Abschnitt 6.3) sowie ein Vertragstest vor jeder Routenfreigabe (OP-AZ-01). Ob Microsoft für v1 Abkündigungs- oder Änderungsfristen zusagt, ist UNVERIFIZIERT (Modellwissen); in [Q1] nicht gefunden.

## 3. Eingaben des Adapters

Wie OpenAI-Spezifikation Abschnitt 3 (`messages[]`, `system_template_text`, `max_tokens`, `request_id`, Route, Anbieterkonfiguration). Azure-spezifisch:

| Kanonisches Feld | Herkunft | Bedeutung bei Azure |
|---|---|---|
| `route.model_id` | `model_routes.model_id` (§05) | **Bereitstellungsname** in der Azure-Ressource, nicht Modellname. Annahme A-AZ-1: Bereitstellungsname, Modellname, Modellversion und SKU werden bei der Freigabe gemeinsam festgehalten (Faktenblatt R2, Backlog-Punkt 1 dort). |
| `provider.endpoint_ref` | `provider_configs` | Ressourcenhost, z. B. `<ressource>.openai.azure.com` |
| `provider.secret_ref` | `provider_configs` | Verweis auf API-Schlüssel oder auf Entra-Zugangsdaten (Abschnitt 5) |
| `provider.auth_mode` | neu, Annahme A-AZ-2 | `api_key` oder `entra` |

## 4. Abbildung Anfrage (kanonisch → Azure)

### 4.1 Verbindung und Kopfzeilen (vollständige Allowlist)

| Element | Wert | Beleg / Regel |
|---|---|---|
| Methode, Pfad, Query | `POST /openai/v1/chat/completions?api-version=v1` | fest im Code [Q2] |
| Host | aus `endpoint_ref`; zulässig nur `<ressource>.openai.azure.com` | [Q1] nennt auch `<ressource>.services.ai.azure.com`; Entra ID verlangt eine benutzerdefinierte Subdomain, der regionale Endpunkt scheitert mit 401 [Q4]. Eine Hostform genügt; Prüfung beim Start gegen die Allowlist. |
| Schema, Port | `https`, 443, Zertifikatsprüfung, TLS ≥ 1.2 | §04 |
| Authentisierung | genau eine von: `api-key: <Schlüssel aus Secret Store>` oder `Authorization: Bearer <Entra-Token>` | [Q2][Q3]. Nie die `Authorization` des Clients (§04). |
| `Content-Type`, `Accept` | `application/json` | [Q2]; `Accept` wie OpenAI-Spezifikation A2 |
| `User-Agent` | fester neutraler Wert | wie OpenAI-Spezifikation A3 |
| Vorschau-Kopfzeilen (z. B. `aoai-evals: preview`) und Vorschau-Query-Parameter (z. B. `azure-beta`, `api-version=preview`) | nie | [Q1] dokumentiert funktionsbezogene Vorschau-Kopfzeilen; das Beispiel in [Q2] verwendet `azure-beta` als Query-Parameter. Durch den festen Query (AZ-R1) ausgeschlossen. |

Regeln:

1. **AZ-R1 Fester Endpunkt.** URL = `https://` + freigegebener Host + fester Pfad + fester Query. Kein Client-URL-Feld (§02 Schritt 6).
2. **AZ-R2 Keine Redirects.** `follow_redirects=False`; jede 3xx-Antwort ist ein Anbieterfehler (§04 SSRF, T07).
3. **AZ-R3 Keine Umgebungseinstellungen.** HTTP-Client mit `trust_env=False` (keine Proxy- oder Zertifikatsvariablen aus der Umgebung).
4. **AZ-R4 Kein Wechsel.** Kein automatischer Wechsel von Host, Ressource, Region, Bereitstellung, SKU oder Anbieter, auch nicht bei 429 oder 5xx (Faktenblatt R5).
5. **AZ-R5 Kein Verbindungsaufbau ohne Freigabe.** Bei Block, fehlender Route, fehlendem Schlüssel oder fehlendem Token keine Verbindung zum Ressourcenhost (§02 Schritt 5).

### 4.2 Body (Allowlist, neu aufgebaut)

Der Body wird aus den kanonischen Feldern neu erzeugt und enthält genau diese Felder:

| Kanonisch | Azure-Feld [Q2] | Abbildung |
|---|---|---|
| `route.model_id` | `model` | Bereitstellungsname; nie Alias, nie Client-Wert |
| `system_template_text` | erste Nachricht `{"role": <system_role>, "content": <Text>}` | nur wenn konfiguriert. `system_role` je Route, Standard `developer` (das v1-Beispiel in [Q1] verwendet `developer`). Ob ältere Modelle der CH-Routen (`gpt-4.1`, `gpt-4o`) `developer` annehmen: UNVERIFIZIERT (Modellwissen), im Vertragstest zu prüfen (OP-AZ-01). |
| `messages[i].role` | `user` oder `assistant` | Reihenfolge unverändert |
| `messages[i].content` | Zeichenkette | nie Liste von Inhaltsteilen (Teiltypen `image_url`, `input_audio`, `file` existieren [Q2]) |
| `max_tokens` | `max_completion_tokens` | 1 bis 2048; umfasst sichtbare und Denk-Tokens [Q2]. `max_tokens` ist bei Azure «deprecated» [Q2]. Fehlt der Wert: Routen-Standard ≤ 2048 (wie OpenAI-Spezifikation A5). |
| (fest) | `store` | immer `false`. `store` steuert «stored completions» [Q2]; Faktenblatt R9 schliesst zustandsbehaftete Funktionen aus. |

Serialisierung, Grössenprüfung und Namensfelder wie OpenAI-Spezifikation R8 und R9.

### 4.3 Nicht unterstützte und fest unterdrückte Felder und Funktionen

Das Gateway lehnt entsprechende Client-Felder bereits in Schritt 2 ab (§06). Der Adapter erzeugt sie nie.

| Gruppe | Felder / Funktionen [Q2] | Grund |
|---|---|---|
| Streaming | `stream`, `stream_options` | §06; Antwort wird vollständig gepuffert (§02 Schritt 7) |
| Tools | `tools`, `tool_choice`, `parallel_tool_calls`, `functions`, `function_call`; Rollen `tool`, `function` | §06, Leitplanke «keine Agententools» |
| Bilder, Audio, Dateien | Inhaltsteile `image_url`, `input_audio`, `file`; `modalities`, `audio` | §06, nur Text |
| Ausgabeformat | `response_format`, `prediction` | §06 |
| Kennungen, Sicherheitskontext | `user`, `safety_identifier`, `metadata`, `prompt_cache_key`, `prompt_cache_retention`, `user_security_context` | Datenminimierung. `user_security_context` würde u. a. `end_user_id` und `source_ip` an die Plattform senden [Q2]. |
| Erzeugungssteuerung | `n`, `temperature`, `top_p`, `stop`, `seed`, `frequency_penalty`, `presence_penalty`, `logit_bias`, `logprobs`, `top_logprobs`, `reasoning_effort`, `verbosity` | nicht im kanonischen Modell (wie OpenAI-Spezifikation Abschnitt 6) |
| Zustandsbehaftete Endpunkte | Responses API, Assistants/Threads, Files, Batch, «On Your Data»-Erweiterungen | nicht auf der Pfad-Allowlist; Faktenblatt R8, R9. Ob `data_sources` im v1-Chat noch angenommen wird: UNVERIFIZIERT (Modellwissen); in [Q2] nicht aufgeführt. |

## 5. Authentisierung

### 5.1 Varianten

| Kriterium | API-Schlüssel | Entra ID, Dienstprinzipal | Entra ID, verwaltete Identität |
|---|---|---|---|
| Kopfzeile | `api-key: <präfix>…` [Q3] | `Authorization: Bearer <token>` [Q3] | gleich |
| Geheimnis im Gateway | langlebiger Schlüssel im Secret Store | Client-Geheimnis oder Zertifikat, Rotation durch Betreiber [Q4] | keines; «Azure manages it» [Q4] |
| Voraussetzung | keine | benutzerdefinierte Subdomain [Q4]; Rolle «Cognitive Services OpenAI User» auf der Ressource [Q1][Q4] | wie Dienstprinzipal; nur wenn das Gateway auf Azure läuft [Q4] |
| Gültigkeit | bis Rotation | kurzlebiges Zugriffstoken [Q4] | gleich |
| Wirkung eines Lecks | voller Zugriff auf die Ressource bis zur Rotation | Token läuft ab; Geheimnis des Dienstprinzipals bleibt Risiko | nur Token, kurzlebig |
| Zusätzlicher Egress | keiner | Token-Endpunkt von Entra ID (UNVERIFIZIERT (Modellwissen): `login.microsoftonline.com`) | lokaler Identitätsdienst der Azure-Plattform (UNVERIFIZIERT (Modellwissen): Link-Local-Adresse 169.254.169.254) |

Token-Zielgruppe: Die Anleitungen nennen `https://ai.azure.com/.default` [Q1][Q4], die REST-Referenz `https://cognitiveservices.azure.com/.default` [Q2]. Welche verbindlich ist, klärt der Vertragstest (OP-AZ-02). Ein Token für die Verwaltungsschnittstelle (`https://management.azure.com/.default`) gilt nicht für Inferenz [Q4] und wird vom Adapter nie verwendet; die SKU-Prüfung (Faktenblatt R6) nutzt eine getrennte Identität mit Leserechten (Annahme A-AZ-3).

### 5.2 Token-Gültigkeit und Erneuerung

1. **AZ-A1** Die Ablaufzeit wird aus der Token-Antwort gelesen, nicht aus dem Token selbst. Microsoft empfiehlt, Zugriffstoken als undurchsichtige Zeichenketten zu behandeln und die mitgelieferten Metadaten (u. a. Ablaufzeit) für das Caching zu nutzen [Q5].
2. **AZ-A2** Die Standardlebensdauer von 60 bis 90 Minuten [Q5] gilt laut derselben Seite nur für Token registrierter APIs, nicht für Microsoft-eigene APIs. Für Azure OpenAI ist die Lebensdauer damit nicht belegt: UNVERIFIZIERT (Modellwissen). Der Adapter verlässt sich auf keinen festen Wert.
3. **AZ-A3** Erneuerung, sobald die Restgültigkeit unter 5 Minuten fällt (Annahme A-AZ-4), höchstens ein Erneuerungsvorgang gleichzeitig je Identität.
4. **AZ-A4** Token nur im Arbeitsspeicher; nie in Datenbank, Log, Trace, Fehlertext oder Audit (Leitplanke 3).
5. **AZ-A5** Scheitert der Token-Bezug, wird keine Verbindung zum Ressourcenhost geöffnet: 502 `PROVIDER_ERROR`, `provider_dispatched: false`.
6. **AZ-A6** Bei 401 der Plattform wird das zwischengespeicherte Token verworfen; die laufende Anfrage wird **nicht** wiederholt (Abschnitt 8).

### 5.3 Empfehlung

| Betriebsart | Empfehlung | Begründung |
|---|---|---|
| Gateway auf Azure gehostet | verwaltete Identität, API-Schlüssel der Ressource deaktivieren | kein speicherbares Geheimnis [Q4]; kurzlebige Credentials entsprechen §04 «kurzlebige Credentials». Die Abschaltbarkeit lokaler Schlüssel ist UNVERIFIZIERT (Modellwissen), OP-AZ-03. |
| Gateway ausserhalb Azure (On-Prem, Schweizer Hoster) | Dienstprinzipal mit Zertifikat | Geheimnis bleibt, aber Zugriff erfolgt nur über kurzlebige Token und Rollen |
| Pilot ohne Entra-Einrichtung | API-Schlüssel im Secret Store, Rotation dokumentiert | einfachster Weg; höchste Schadenswirkung bei Leck. Nur als befristete Ausnahme. |

Bezug des Tokens: Charter H7 verlangt direkte httpx-Adapter ohne Anbieter-SDK. Für den Token-Bezug stehen zwei Wege offen: eigene Implementierung des Client-Credentials-Ablaufs mit httpx oder die Bibliothek `azure-identity` ausschliesslich für den Token-Bezug. Entscheid in OP-AZ-04. Kein OpenAI- oder Azure-OpenAI-SDK für den Inferenzaufruf.

## 6. Abbildung Antwort (Azure → kanonisch)

### 6.1 Vorprüfungen

Wie OpenAI-Spezifikation V1 bis V6, mit einer Azure-Abweichung:

| Nr. | Prüfung | Bei Verstoss |
|---|---|---|
| AV1 | Status 200 | Fehlerpfad (Abschnitt 7) |
| AV2 | `Content-Type` beginnt mit `application/json` | blockieren |
| AV3 | vollständig gepuffert, ≤ Antwortlimit (Annahme wie OpenAI-Spezifikation A8) | blockieren |
| AV4 | gültiges JSON, UTF-8, keine doppelten Schlüssel, Wurzel Objekt | blockieren |
| AV5 | `object`, **falls vorhanden**, gleich `chat.completion` | blockieren. Das Antwortbeispiel in [Q2] enthält kein Feld `object`; eine Pflichtprüfung wie in der OpenAI-Spezifikation würde gültige Antworten sperren (Annahme A-AZ-5, im Vertragstest zu prüfen). |
| AV6 | `choices` mit genau einem Element | blockieren |

«Blockieren» = 502 `PROVIDER_ERROR`, `provider_dispatched: true`, Audit ohne Inhalt (`api-vertrag.md` 6.5, Schritt 7).

### 6.2 Feldabbildung

| Azure-Feld [Q2] | Kanonisch | Abbildung |
|---|---|---|
| `object` (falls vorhanden, AV5) | `object` | nicht übernommen; Gateway setzt immer fest `chat.completion` (§06 Antwortbeispiel), auch wenn die Plattform das Feld nicht liefert |
| `id`, `created`, `model`, `system_fingerprint` | – | nicht übernommen; Gateway setzt `id` = `request_id`, `created` = Gateway-Zeit, `model` = Alias. Abweichendes `model` nur als Metrik (die Plattform kann den Modell- statt den Bereitstellungsnamen liefern: UNVERIFIZIERT (Modellwissen)). |
| `choices[0].index` | `choices[0].index` | fest `0` |
| `choices[0].message.role` | `role` | muss `assistant` sein [Q2], sonst blockieren |
| `choices[0].message.content` | `content` | nicht leere Zeichenkette; geht an den Output-Filter (§03) |
| `choices[0].finish_reason` | `finish_reason` | Abschnitt 6.4 |
| `usage.prompt_tokens`, `usage.completion_tokens`, `usage.total_tokens` | `usage.*` | unverändert, wenn alle drei vorhanden und Ganzzahlen ≥ 0; sonst `usage` **weglassen**, Antwort nicht sperren (§06; OpenAI-Spezifikation R11) |
| `usage.*_details`, `choices[0].logprobs` | – | verworfen |
| `choices[0].content_filter_results` [Q2]; Filterergebnisse zur Eingabe (Typ `AzureContentFilterResultForPrompt` [Q2]; Feldname `prompt_filter_results` nur im Bildbeispiel von [Q3] belegt, für Chat UNVERIFIZIERT (Modellwissen)) | – | nie an den Client, nie ins Log; Auswertung nur als Zähler (Abschnitt 6.5). Unabhängig vom Feldnamen greift AU8. |
| Antwortkopfzeile `apim-request-id` [Q2], `x-ratelimit-*` [Q7] | – | nie an den Client; `apim-request-id` als Audit-Kandidat wie OP-OAI-05 |

### 6.3 Unerwartete und gesperrte Antwortteile

| Nr. | Beobachtung | Verhalten |
|---|---|---|
| AU1 | `message.tool_calls` nicht leer, `message.function_call` nicht `null`, `finish_reason` ∈ {`tool_calls`, `function_call`} [Q2] | blockieren (§03 Output, T04) |
| AU2 | `message.audio` nicht `null` | blockieren |
| AU3 | `message.annotations` nicht leer (`url_citation` [Q2]) | blockieren |
| AU4 | `message.refusal` nicht `null` | blockieren (wie OpenAI-Spezifikation A12) |
| AU5 | `message.reasoning_content` (Azure-Erweiterung [Q2]) | verwerfen, nie weitergeben, nie protokollieren; nicht blockieren (Annahme A-AZ-6) |
| AU6 | `content` keine Zeichenkette | blockieren |
| AU7 | unbekanntes Feld in `message` mit nicht leerem Wert | blockieren (fail closed) |
| AU8 | unbekanntes Feld auf oberster Ebene, in `choices[0]` oder `usage` | ignorieren, nicht weitergeben |
| AU9 | `personally_identifiable_information.redacted_text` in `content_filter_results` [Q2] | verwerfen; der Text wird weder weitergegeben noch protokolliert. Inhaltstext ausserhalb von `message` gilt nie als Antwort. |
| AU10 | `text/event-stream` oder Teilereignisse | blockieren |

### 6.4 `finish_reason`

Azure-Werte laut [Q2]: `stop`, `length`, `tool_calls`, `content_filter`, `function_call`. Kanonische Werte: `stop`, `length`, `content_filter`.

| Fall | Azure | Bedingung | Ergebnis |
|---|---|---|---|
| AF1 | `stop` | Inhalt nicht leer | `stop` |
| AF2 | `length` | Inhalt nicht leer | `length` |
| AF3 | `content_filter` | Inhalt nicht leer (laut [Q6] «in rare cases with longer responses, a partial result») | `content_filter`; Teiltext geht an den Output-Filter |
| AF4 | `content_filter` | Inhalt leer oder `null` (Normalfall: «don't return any content when the content is filtered» [Q6]) | blockieren, 502 |
| AF5 | `tool_calls`, `function_call` | – | blockieren |
| AF6 | `stop`/`length` | Inhalt leer | blockieren |
| AF7 | fehlt, `null`, unbekannt | – | blockieren |

### 6.5 Inhaltsfilter der Plattform

Azure prüft Eingabe und Ausgabe mit einem eigenen Inhaltsfilter (Kategorien u. a. Hass, Sexualität, Gewalt, Selbstverletzung; optional Prompt Shields, geschütztes Material, PII) [Q6]. Dieser Filter ist **keine Sicherheitsgrenze des Gateways**; massgeblich bleiben Egress-Recheck und Output-Filter (§03).

| Ergebnis der Plattform | Erkennung | Gateway-Verhalten |
|---|---|---|
| Eingabe gefiltert | HTTP 400, `error.code` = `content_filter` [Q6] | 502 `PROVIDER_ERROR`, `provider_dispatched: true`; Zähler `azure_prompt_filtered`; kein Plattformtext an den Client. Änderungsvorschlag ÄV-AZ-01. |
| Ausgabe gefiltert | `finish_reason` = `content_filter` [Q6] | AF3/AF4 |
| Filter nicht ausgeführt | Objekt `error` in `content_filter_results` («request still completes without content filtering») [Q6] | nicht blockieren, Zähler `azure_filter_error`; der eigene Output-Filter läuft ohnehin (Annahme A-AZ-7) |
| Nur Annotation | Ergebnisse mit `filtered: false` | ignorieren |

Konfiguration: Der Filter wird je Bereitstellung über eine Filterkonfiguration gesetzt; vollständiges Abschalten oder «Annotate only» für Ausgaben braucht eine Genehmigung von Microsoft [Q6]. Empfehlung: Standardkonfiguration belassen, PII-Ausgabefilter nicht aktivieren (er würde transformierte Platzhaltertexte zusätzlich verändern und `redacted_text` erzeugen; Annahme A-AZ-8). Fehlalarme des Plattformfilters auf harmlose Texte sind in Foren berichtet, aber nicht offiziell belegt: UNVERIFIZIERT (Modellwissen).

## 7. Fehlerabbildung

Kein Plattform-Fehlertext, kein `error.message`, kein `inner_error` erreicht Client, Log oder Audit. Ausgewertet werden nur Status, `error.code` und Zeitwerte. `pd` = `details.provider_dispatched`.

| Nr. | Plattform-Situation | Gateway | `details.reason` | pd | Zusatz |
|---|---|---|---|---|---|
| AE1 | Token-Bezug scheitert (AZ-A5) | 502 `PROVIDER_ERROR` | – | false | Alarm «Identität» |
| AE2 | DNS-, TCP- oder TLS-Fehler vor dem Senden | 502 `PROVIDER_ERROR` | – | false | eine Wiederholung zulässig (AZ-W2) |
| AE3 | Zeitüberschreitung im Verbindungsaufbau | 504 `PROVIDER_TIMEOUT` | – | false | gemäss `api-vertrag.md` 6.5 |
| AE4 | 3xx | 502 `PROVIDER_ERROR` | – | true | AZ-R2, T07 |
| AE5 | 400 mit `code` = `content_filter` | 502 `PROVIDER_ERROR` | – (Vorschlag ÄV-AZ-01) | true | Abschnitt 6.5 |
| AE6 | 400 sonst, 413, 422 | 502 `PROVIDER_ERROR` | – | true | Alarm «Adapterfehler» |
| AE7 | 401 | 502 `PROVIDER_ERROR` | – | true | Token verwerfen (AZ-A6), Alarm |
| AE8 | 403 | 502 `PROVIDER_ERROR` | – | true | Alarm «Rolle fehlt»; Rollenvergabe kann bis 5 Minuten brauchen [Q4] |
| AE9 | 404 (Bereitstellung unbekannt [Q4]) | 502 `PROVIDER_ERROR` | – | true | Route sperren bis zur Prüfung (Faktenblatt R6) |
| AE10 | 408 | 504 `PROVIDER_TIMEOUT` | – | true | Annahme A-AZ-9 |
| AE11 | 429 | 502 `PROVIDER_ERROR` | `PROVIDER_RATE_LIMITED` | true | `Retry-After` = `retry-after-ms` [Q7] in ganzen Sekunden aufgerundet, höchstens 60 (Annahme A-AZ-10); fehlt der Wert, kein `Retry-After` |
| AE12 | 500, 502, 503 | 502 `PROVIDER_ERROR` | – | true | Circuit Breaker zählt |
| AE13 | 504 der Plattform | 504 `PROVIDER_TIMEOUT` | – | true | – |
| AE14 | Lesezeitüberschreitung nach dem Senden | 504 `PROVIDER_TIMEOUT` | – | true | – |
| AE15 | Verbindungsabbruch nach Beginn des Sendens | 502 `PROVIDER_ERROR` | – | true | unklarer Zustand |
| AE16 | 200 mit ungültiger Antwort (Abschnitt 6) | 502 `PROVIDER_ERROR` | – | true | T10 «invalid response» |
| AE17 | anderer Status | 502 `PROVIDER_ERROR` | – | true | – |

Bei jedem Fehler mit `pd: true` setzt das Gateway `X-Should-Retry: false` (`api-vertrag.md` 6.7). Die 429-Varianten «Rate limit», «System capacity» und «temporäre Absenkung» [Q7] werden nicht unterschieden: Die ersten beiden sind nur über den Fehlertext erkennbar, die temporäre Absenkung zusätzlich über einen Vergleich von `x-ratelimit-limit-tokens` mit der konfigurierten TPM [Q7]. Für den Client ändert die Unterscheidung nichts; das Gateway darf sie höchstens aus Kopfzeilen als Betriebsmetrik ableiten, nie aus dem Fehlertext.

## 8. Zeitlimits und Wiederholungen

1. **AZ-W1 Keine Wiederholung nach unklarem Zustand.** Sobald Bytes der Anfrage gesendet sein könnten, wiederholt das Gateway nicht (§06), auch nicht bei 429, 5xx, 401 oder Lesezeitüberschreitung.
2. **AZ-W2 Einzige Wiederholung.** Höchstens eine Wiederholung zum **selben** Endpunkt, nur wenn die Verbindung nachweislich vor dem Senden scheiterte (DNS-Auflösung, TCP-Aufbau, TLS-Handshake). Der Gesamtzeitrahmen wird dadurch nicht verlängert.
3. **AZ-W3 Zeitlimits (Annahme A-AZ-11, zu messen):** Verbindungsaufbau 5 s, Token-Bezug 5 s, Gesamtfrist je Anfrage 60 s einschliesslich Token-Bezug und vollständigem Puffern. Überschreitung beim Token-Bezug → AE1 (502, pd false), im Verbindungsaufbau → AE3 (504, pd false), nach Beginn des Sendens → AE14 (504, pd true).
4. **AZ-W4 Keine SDK-Mechanismen.** Kein OpenAI- oder Azure-SDK im Inferenzpfad. Die Plattformdokumentation empfiehlt SDK-Retries mit Standard «two retries» [Q7]; diese sind mit §06 unvereinbar. Direkter httpx-Aufruf, `follow_redirects=False`, `trust_env=False`, keine Telemetrie. Wird für den Token-Bezug `azure-identity` gewählt (OP-AZ-04), sind dessen Wiederholungen nur für den Token-Endpunkt zulässig, und Telemetrie- bzw. Protokollierungsoptionen sind abzuschalten: UNVERIFIZIERT (Modellwissen), welche Optionen die Bibliothek dafür bietet.
5. **AZ-W5 Circuit Breaker** je Route; offener Zustand → 502 `PROVIDER_ERROR`, pd false, ohne jeden Verbindungsversuch und ohne die Wiederholung aus AZ-W2 (`api-vertrag.md` 6.5, Schritt 6).

## 9. Testfälle gegen den Fake Provider

Alle Tests laufen in der CI ausschliesslich gegen den Fake Provider (§08, `docs/quality/teststrategie.md`), mit synthetischen Texten.

| ID | Bezug | Fake-Provider-Verhalten | Erwartung |
|---|---|---|---|
| AZ-T07-01 | T07 | antwortet 302 mit `Location` auf fremden Host | 502, pd true, keine zweite Verbindung |
| AZ-T07-02 | T07 | Route mit Host ausserhalb der Allowlist (z. B. regionaler Endpunkt) | Start bzw. Routenfreigabe abgelehnt, kein Egress |
| AZ-T07-03 | T07 | Route mit nicht freigegebener SKU oder `model-router` | Route gesperrt (Faktenblatt R2, R7) |
| AZ-T07-04 | T07 | empfängt Body | Feldmenge exakt {`model`, `messages`, `max_completion_tokens`, `store`}; Query exakt `api-version=v1` |
| AZ-T07-05 | T07, §04 | empfängt Kopfzeilen | genau eine Auth-Kopfzeile; Wert ≠ Gateway-Token des Clients; keine Vorschau-Kopfzeilen |
| AZ-T10-01 | T10 | 429 mit `retry-after-ms: 2500` | 502, `PROVIDER_RATE_LIMITED`, pd true, `Retry-After: 3`, genau ein Aufruf |
| AZ-T10-02 | T10 | keine Antwort bis Frist | 504, pd true, keine Wiederholung, keine andere Route |
| AZ-T10-03 | T10 | TCP-Verbindung abgelehnt | 502, pd false, höchstens zwei Verbindungsversuche zum selben Endpunkt |
| AZ-T10-04 | T10 | 200 mit `tool_calls` | 502, pd true, kein Antwortteil an Client |
| AZ-T10-05 | T10 | 200 mit `finish_reason: content_filter`, `content: null` | 502, pd true |
| AZ-T10-06 | T10 | 400, `code: content_filter`, Fehlertext mit Kanarienwert | 502; Kanarienwert weder in Antwort noch Log |
| AZ-T10-07 | T10 | 200 ohne `usage` | 200, `usage` fehlt |
| AZ-T10-08 | T10 | 200 mit unbekanntem Feld in `message` | 502 |
| AZ-T10-09 | T10 | 200 mit `redacted_text` und `reasoning_content` (Kanarienwerte) | 200; beide Werte weder in Antwort noch Log |
| AZ-T10-10 | §04 | Token-Endpunkt nicht erreichbar | 502, pd false, kein Aufruf am Ressourcenhost |
| AZ-T10-11 | T10, §04 | 401 auf gültig aussehendes Token | 502, pd true, genau ein Aufruf; nächste Anfrage bezieht ein neues Token (AZ-A6) |

## 10. Annahmen und Änderungsvorschläge

| ID | Art | Inhalt |
|---|---|---|
| A-AZ-1 | Annahme | `model_id` = Bereitstellungsname; Modellname, Version, SKU in der Route festgehalten |
| A-AZ-2 | Annahme | `provider_configs` erhält `auth_mode` (`api_key`, `entra`); §05 kennt das Feld nicht |
| A-AZ-3 | Annahme | getrennte Identität mit Leserechten für SKU-Prüfung |
| A-AZ-4 | Annahme | Token-Erneuerung bei < 5 Minuten Restgültigkeit |
| A-AZ-5 | Annahme | `object` optional |
| A-AZ-6, A-AZ-7, A-AZ-8 | Annahme | `reasoning_content` verwerfen; Filterfehler der Plattform nicht blockieren; PII-Ausgabefilter der Plattform nicht aktivieren |
| A-AZ-9, A-AZ-10, A-AZ-11 | Annahme | 408 → 504; `Retry-After` aus `retry-after-ms`, Obergrenze 60 s; Zeitlimits 5/5/60 s |
| ÄV-AZ-01 | Änderungsvorschlag | `details.reason` um `PROVIDER_CONTENT_FILTERED` ergänzen (AE5). Begründung: Ein Retry mit gleichem Text hilft nicht; Entwickler brauchen den Unterschied zu einem Plattformausfall. Kein Inhalt, nur Kategorie. |
| ÄV-AZ-02 | Änderungsvorschlag | `model_routes.system_role` und `default_max_tokens` wie ÄV-OAI-03 auch für Azure |

## 11. Quellen

Abgerufen am 15.12.2026 (kurz nach Mitternacht MEZ). «Stand» = von der Seite gemeldetes Änderungsdatum.

| Kürzel | Titel und URL | Stand |
|---|---|---|
| Q1 | Azure OpenAI in Microsoft Foundry Models v1 API — https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle | 05.06.2026 |
| Q2 | Microsoft Foundry REST Reference, Azure OpenAI, Chat (v1) — https://learn.microsoft.com/en-us/rest/api/microsoft-foundry/azureopenai/chat?view=rest-microsoft-foundry-v1 | 09.07.2026 |
| Q3 | Azure OpenAI image and audio REST API reference (2024-10-21), Abschnitte Authentication und REST API versioning (für Chat verweist die Seite auf die REST-Referenz 2024-10-21) — https://learn.microsoft.com/en-us/azure/foundry/openai/reference | 24.06.2026 |
| Q4 | Configure Azure OpenAI with Microsoft Entra ID authentication (classic) — https://learn.microsoft.com/en-us/azure/foundry-classic/openai/how-to/managed-identity | 04.08.2026 |
| Q5 | Access tokens in the Microsoft identity platform — https://learn.microsoft.com/en-us/entra/identity-platform/access-tokens | 05.12.2026 |
| Q6 | Content filtering for Microsoft Foundry Models (classic) — https://learn.microsoft.com/en-us/azure/foundry-classic/foundry-models/concepts/content-filter | 19.10.2026 |
| Q7 | Manage Azure OpenAI in Microsoft Foundry Models quota — https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota | 13.08.2026 |

Grenzen: Nur öffentliche Dokumentation geprüft, kein Aufruf gegen eine echte Ressource. Die Beispiele in [Q6] zeigen die ältere Completions-Form; die Übertragung auf Chat Completions ist eine Ableitung. Dokumentation ist keine vertragliche Zusage.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-AZ-01 | v1 ist nicht eingefroren; Verhalten von `developer`-Rolle, `store: false` und fehlendem `object` bei CH-Modellen ungeprüft | (a) Vertragstest mit synthetischem Text vor jeder Routenfreigabe und nach Plattformänderungen; (b) datierte API `2024-10-21` | (a); Abnahmeschritt in ROUTE-01 |
| OP-AZ-02 | Token-Zielgruppe `ai.azure.com` oder `cognitiveservices.azure.com` | im Vertragstest beide prüfen | dokumentierte Variante aus den Anleitungen [Q1][Q4] zuerst |
| OP-AZ-03 | Abschalten der API-Schlüssel einer Ressource bei Entra-Betrieb | Recherche in offizieller Dokumentation, Azure Policy | vor Pilot klären |
| OP-AZ-04 | Token-Bezug: eigene httpx-Implementierung oder `azure-identity` nur für Token | (a) eigene Implementierung (kleine Angriffsfläche, mehr Eigenverantwortung für Krypto bei Zertifikaten); (b) Bibliothek mit Lizenz- und Supply-Chain-Prüfung | (b) nach Prüfung durch Security und Supply-Chain; Entscheid per ADR-007 |
| OP-AZ-05 | Egress-Ausnahme für Token-Endpunkt bzw. Link-Local-Identitätsdienst widerspricht pauschaler SSRF-Sperre | eng begrenzte Ausnahme nur für die Token-Komponente | mit Security-Track und Infrastrukturplanung festlegen |

## Auswirkungen auf das Backlog

1. ROUTE-01: Adapter `azure-openai` mit Testfällen AZ-T07-01 bis AZ-T10-11; Vertragstest als Freigabeschritt.
2. §05-Änderungsvorschläge bündeln: `auth_mode` (A-AZ-2), `system_role`, `default_max_tokens` (ÄV-AZ-02), SKU-Felder (Faktenblatt).
3. API-Vertrag: Entscheid zu ÄV-AZ-01 (`PROVIDER_CONTENT_FILTERED`).
4. ADR-007 Schlüsselmanagement: Entra-ID-Varianten und Token-Bezug (OP-AZ-04).
