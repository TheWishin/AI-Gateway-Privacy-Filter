# Kanonisches Anfrage- und Antwortmodell der Provider-Schicht

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle Schritte 6 und 7, §03 Output, §04 Auth und Schlüssel, §06 Data Plane und Fehlervertrag; Charter §9 Mehranbieter-Ziel; `docs/architecture/api-vertrag.md` 4.3, 4.4, 6.4; `docs/architecture/architekturvalidierung.md` Stufen L8 bis L12, 6.2 Ports, 7.3; `packages/contracts/openapi/gateway-v1.yaml`

## 1. Zweck und Abgrenzung

Dieses Dokument legt das anbieterneutrale Datenmodell fest, das zwischen Privacy Engine und Provider-Adaptern gilt. Es besteht aus zwei Typen:

| Typ | Richtung | Entsteht in | Wird verbraucht von |
|---|---|---|---|
| `CanonicalRequest` | Privacy Engine → Adapter | Egress-Recheck (Stufe L8) | genau einem Provider-Adapter (L10) |
| `CanonicalResponse` | Adapter → Output-Filter | Provider-Adapter nach Pufferung und Schemaprüfung (L10/L11) | Output-Filter (L11), danach Antwort-Serialisierer (L12) |

Nicht Gegenstand: öffentlicher Vertrag (siehe `api-vertrag.md`), Port-Signatur und Fehlerklassen, Fähigkeitsmatrix, Modellkatalog, Routing, Schlüsselablage, Zeitlimits. Diese Themen haben eigene Dokumente in `docs/design/providers/`.

Einordnung in die Typen der Architekturvalidierung (Abschnitt Ports, «Typisierte Belege»):

| Typ der Architekturvalidierung | Verhältnis zum kanonischen Modell |
|---|---|
| `ApprovedEgressPayload` | Beleg-Hülle; ihr Nutzinhalt ist genau ein `CanonicalRequest`. Nur der Egress-Recheck kann sie erzeugen. |
| `ProviderRawResponse` | wird durch `CanonicalResponse` präzisiert: Der Adapter liefert keine Anbieterstruktur nach oben, sondern nur die kanonische Form (Namensabgleich: OP-CAN-01). |
| `ReleasableResponse` | Ergebnis des Output-Filters; trägt den geprüften Text. `finish_reason` und `usage` werden unverändert aus `CanonicalResponse` übernommen. |

```mermaid
flowchart LR
  PE["Privacy Engine<br/>Transformation + Recheck"] -->|CanonicalRequest| AD["Provider-Adapter"]
  AD -->|"Allowlist-Payload, neu gebaut"| PR["Freigegebener Anbieter"]
  PR -->|"Anbieterantwort, gepuffert"| AD
  AD -->|CanonicalResponse| OF["Output-Filter"]
  OF -->|ReleasableResponse| SE["Antwort-Serialisierer"]
```

## 2. CanonicalRequest

Herkunft: **Client** = aus der öffentlichen Anfrage, nach Schemaprüfung und Transformation; **Server** = vom Gateway erzeugt; **Policy** = aus dem `PolicySnapshot` (Stufe L5).

| Nr. | Feld | Typ | Pflicht | Grenzwert / Wertebereich | Herkunft |
|---|---|---|---|---|---|
| Q1 | `schema_version` | Ganzzahl (Literal) | ja | genau `1` | Server |
| Q2 | `request_id` | String | ja | Muster `req_…` gemäss `api-vertrag.md` 4.3 | Server |
| Q3 | `route_id` | String (opake Kennung) | ja | Kennung der im Snapshot aufgelösten Modellroute; keine URL, kein Hostname | Policy |
| Q4 | `system_template` | Objekt `SystemTemplate` oder `null` | nein | höchstens eines | Policy |
| Q5 | `messages` | Liste von `CanonicalMessage` | ja | 1 bis 30 Einträge (§06); letzter Eintrag hat Rolle `user` (API-ABW-15) | Client |
| Q6 | `max_tokens` | Ganzzahl | ja | 1 bis 2048 (§06); zusätzlich ≤ Routenlimit aus dem Snapshot | Client, sonst Policy (A-CAN-02) |

`CanonicalMessage`:

| Nr. | Feld | Typ | Pflicht | Grenzwert / Wertebereich | Herkunft |
|---|---|---|---|---|---|
| M1 | `role` | Aufzählung | ja | `user`, `assistant` | Client |
| M2 | `content` | `SensitiveText` (String, `architekturvalidierung.md` 7.3) | ja | 1 bis 131072 Unicode-Codepoints (A-CAN-03); ausschliesslich transformierter Text | Client, transformiert durch Privacy Engine |

`SystemTemplate`:

| Nr. | Feld | Typ | Pflicht | Grenzwert / Wertebereich | Herkunft |
|---|---|---|---|---|---|
| S1 | `template_id` | String (opake Kennung) | ja | Kennung aus dem Snapshot | Policy |
| S2 | `version` | String oder Ganzzahl (opak) | ja | Version aus dem Snapshot | Policy |
| S3 | `text` | String | ja | 1 bis 8192 Codepoints (A-CAN-04); fester Serverinhalt ohne Einsetzung von Clientwerten (A-CAN-05) | Policy |

Regeln zur Verwendung:

1. Für den Aufbau der Anbieter-Payload verwendet der Adapter ausschliesslich die Felder Q4 bis Q6. Q3 bestimmt nur das Ziel und erscheint nie als Wert in der Payload. Q1 dient der Versionsprüfung, Q2 der internen Korrelation (INV-CAN-08).
2. `route_id` ist die einzige Bindung an Anbieter, Modell, Region, Endpunkt und Schlüssel. Sie wird gegen die Routenkonfiguration desselben Snapshots aufgelöst; der Adapter erhält das Ergebnis als `ProviderTarget` (siehe `port-provider-adapter-und-fehlerklassen.md`). Eine Anfrage ist damit an genau eine Route gebunden; ein Wechsel verlangt einen neuen `CanonicalRequest` und einen neuen Recheck (Charter §9 «kein stiller Wechsel»).
3. Wie `system_template.text` im Anbieterformat erscheint (eigenes Feld oder erste Nachricht), entscheidet der Adapter gemäss Fähigkeitsmatrix. Der Text selbst bleibt unverändert.
4. Das Modell kennt kein Ausgabeformat-Feld. Textausgabe ist die einzige Betriebsart und wird vom Adapter fest gesetzt, soweit der Anbieter ein solches Feld verlangt.

## 3. CanonicalResponse

Herkunft: **Provider** = aus der Anbieterantwort normalisiert; **Server** = vom Adapter gesetzt.

| Nr. | Feld | Typ | Pflicht | Grenzwert / Wertebereich | Herkunft |
|---|---|---|---|---|---|
| R1 | `schema_version` | Ganzzahl (Literal) | ja | genau `1` | Server |
| R2 | `content` | `SensitiveText` (String, `architekturvalidierung.md` 7.3) | ja | 0 bis 65536 Codepoints (A-CAN-06); ungeprüfter Anbietertext | Provider |
| R3 | `finish_reason` | Aufzählung (geschlossen) | ja | `stop`, `length`, `content_filter` (Wertebereich aus `gateway-v1.yaml`, Schema `ChatChoice`; Master §06 zeigt nur `stop`) | Provider, normalisiert durch Adapter |
| R4 | `usage` | Objekt `CanonicalUsage` oder `null` | nein | `null`, wenn der Anbieter keine vollständigen Zahlen liefert | Provider |

`CanonicalUsage`:

| Nr. | Feld | Typ | Pflicht | Grenzwert / Wertebereich | Herkunft |
|---|---|---|---|---|---|
| U1 | `input_tokens` | Ganzzahl | ja | 0 bis 10 000 000 (Plausibilitätsgrenze, A-CAN-07) | Provider |
| U2 | `output_tokens` | Ganzzahl | ja | 0 bis 10 000 000 (Plausibilitätsgrenze, A-CAN-07) | Provider |

Bedeutung von `finish_reason`:

| Wert | Bedeutung | Abbildung im Adapter |
|---|---|---|
| `stop` | Der Anbieter hat die Antwort regulär beendet. | nur die Anbieterwerte, die die Fähigkeitsmatrix ausdrücklich als reguläres Ende führt |
| `length` | Die Antwort wurde wegen `max_tokens` oder des Kontextlimits des Anbieters abgeschnitten. | nur ausdrücklich geführte Werte |
| `content_filter` | Der Anbieter hat die Antwort aus eigenen Inhaltsgründen gekürzt oder verweigert. | nur ausdrücklich geführte Werte |

Regeln zur Normalisierung:

1. Die Abbildung Anbieterwert → kanonischer Wert ist eine geschlossene Tabelle je Adapter. Ein Anbieterwert, der dort fehlt, führt zum Fehler `ProviderFailed` (Klasse `ProviderInvalidResponse` im Port-Dokument; 502 `PROVIDER_ERROR`, Fehlerpfad F20 der Architekturvalidierung). Wo dieses Dokument `ProviderFailed` nennt, ist bei Antwortfehlern immer diese Klasse gemeint. Es gibt keinen Standardwert.
2. Signalisiert die Anbieterantwort einen Werkzeugaufruf, mehrere Antwortvarianten, Nicht-Text-Teile oder ein anderes als das erwartete Schema, entsteht kein `CanonicalResponse`, sondern `ProviderFailed` (§03 Output, T04).
3. `content_filter` beschreibt ausschliesslich ein Signal des Anbieters. Eingriffe des eigenen Output-Filters verändern `finish_reason` nicht; sie erscheinen in `X-Privacy-Decision` und im Objekt `privacy` (`api-vertrag.md` 6.1).
4. `usage` wird nur gesetzt, wenn beide Zahlen als nicht negative Ganzzahlen innerhalb von U1 und U2 vorliegen. Fehlt eine Zahl oder ist sie nicht plausibel, ist `usage = null`; die Antwort selbst bleibt gültig (Ausnahme zu INV-CAN-13). Das Gateway schätzt und ergänzt keine Zahlen. Abrechnung in diesem Fall: OP-CAN-07.
5. Der Adapter verändert `content` nicht (kein Kürzen, kein Trimmen, keine Zeichensatzkorrektur). Ist der Text nicht gültiges UTF-8 oder überschreitet er R2, entsteht `ProviderFailed`.

## 4. Invarianten

Durchsetzung: **Typ** = Modellvalidierung (Pydantic strict, `extra="forbid"`, unveränderlich), **Test** = Konformitäts- oder Fitnesstest, **Review** = Pflicht-Review Security.

| ID | Invariante | Durchsetzung |
|---|---|---|
| INV-CAN-01 | **Kein Rohtext.** `messages[].content` enthält nur Text, der Transformation und Egress-Recheck bestanden hat. Ein `CanonicalRequest` entsteht nur im Egress-Recheck und nur als Inhalt einer `ApprovedEgressPayload`. | Typ (Konstruktion nur im Recheck-Modul), Test T01, T08 |
| INV-CAN-02 | **Keine Client-URL.** Kein Feld trägt URL, Hostnamen, Port, Region oder Pfad des Anbieters. Der Endpunkt folgt allein aus `route_id` und der festen Routenkonfiguration (§02 Schritt 6). URLs innerhalb von `content` sind Text und werden nie abgerufen (§06). | Typ, Test T07 |
| INV-CAN-03 | **Kein Provider-Schlüssel.** Kein Feld trägt Schlüssel, Token, Schlüsselreferenz oder Authorization-Header. Der Adapter bezieht den Schlüssel getrennt über `SecretPort`. Das Gateway-Token des Clients wird nie weitergereicht (§04 «Keine Pass-through-Authorization»). | Typ, Test, Review |
| INV-CAN-04 | **Keine unbekannten Felder.** Beide Typen und alle Untertypen lehnen zusätzliche Felder ab (`extra="forbid"`), ohne Typumwandlung (strict). Es gibt kein Feld für freie Zusatzdaten (`extra`, `metadata`, `provider_options`). | Typ, Test |
| INV-CAN-05 | **Geschlossene Aufzählungen.** `role` ∈ {`user`, `assistant`}; `finish_reason` ∈ {`stop`, `length`, `content_filter`}. Jeder andere Wert ist ein Fehler, nie eine stille Abbildung. | Typ, Konformitätstest je Adapter |
| INV-CAN-06 | **Neue Payload statt Weiterleitung.** Der Adapter baut die Anbieter-Payload Feld für Feld aus dem `CanonicalRequest`. Er hat keinen Zugriff auf die ursprüngliche Clientanfrage, deren Header oder deren Bytes («kein blindes Forwarding», §02). | Signatur von `ProviderPort.complete` (Beleg-Typen, Ziel und Frist als Parameter, kein Parameter mit der Clientanfrage), zusätzliche Importregel für `gateway.adapters.providers` (Vorschlag), Test am Fake-Provider |
| INV-CAN-07 | **Vollständiger Recheck.** Der Egress-Recheck deckt jedes texttragende Feld der Anfrage ab: `messages[].content` und `system_template.text` (siehe A-CAN-05, GAP-ARCH-03). | Test |
| INV-CAN-08 | **Interne Kennungen bleiben intern.** `request_id`, `route_id`, `template_id` und Mandanten- oder Akteurkennungen gehen nicht an den Anbieter. Das Modell führt keine Mandanten- oder Akteurkennung. | Test am Fake-Provider (Feld-Allowlist) |
| INV-CAN-09 | **Unveränderlich und flüchtig.** Beide Objekte sind nach der Erzeugung unveränderlich, leben nur für die Dauer der Anfrage und werden nicht gespeichert, zwischengespeichert oder serialisiert, ausser in die Anbieter-Payload. Ihre Textdarstellung (`repr`) gibt keinen Inhalt aus. | Typ, Canary-Test T08 |
| INV-CAN-10 | **Eine Antwort.** Ein `CanonicalResponse` trägt genau einen Assistententext. Mehrere Varianten, Teilantworten oder Datenströme sind nicht darstellbar (§02 Schritt 7). | Typ |
| INV-CAN-11 | **Antwort ist ungeprüft.** `CanonicalResponse.content` darf den Prozessbereich des Output-Filters nicht umgehen: Der Antwort-Serialisierer akzeptiert nur `ReleasableResponse`. | Typ, Fitnesstest |
| INV-CAN-12 | **Versionsprüfung.** Ein Adapter verarbeitet nur `schema_version`-Werte, die er ausdrücklich unterstützt; sonst Fehler vor dem Verbindungsaufbau. | Test |
| INV-CAN-13 | **Grenzwerte beim Erzeugen.** Verletzt ein Wert einen Grenzwert aus Abschnitt 2, wird vor dem Egress-Gate gesperrt; verletzt ein Wert einen Grenzwert aus Abschnitt 3, entsteht `ProviderFailed`. Einzige Ausnahme: ungültige Token-Zahlen ergeben `usage = null` (Abschnitt 3, Regel 4). Kein stilles Kürzen. | Typ, Test |

## 5. Abbildung kanonische Antwort → öffentliche Antwort

Ziel ist das Schema `ChatCompletionResponse` aus `packages/contracts/openapi/gateway-v1.yaml` (Master §06 Data Plane). Die Abbildung erfolgt erst nach Output-Filter und Audit-Abschluss (L12).

| Öffentliches Feld | Quelle | Regel |
|---|---|---|
| `id` | `CanonicalRequest.request_id` | identisch mit `X-Request-Id`; nie die Antwortkennung des Anbieters |
| `object` | Konstante | `chat.completion` |
| `created` | Serveruhr | Unix-Sekunden zum Zeitpunkt der Serialisierung; nie der Zeitstempel des Anbieters (A-CAN-08) |
| `model` | Alias aus der Clientanfrage | nie die Modellkennung des Anbieters (§06 `GET /v1/models`: «nur für Actor freigegebene Aliases»; `api-vertrag.md` 6.4) |
| `choices` | Konstante Struktur | genau ein Eintrag |
| `choices[0].index` | Konstante | `0` |
| `choices[0].message.role` | Konstante | `assistant` |
| `choices[0].message.content` | `ReleasableResponse` | geprüfter Text; nie `CanonicalResponse.content` direkt (INV-CAN-11) |
| `choices[0].finish_reason` | `CanonicalResponse.finish_reason` | unverändert |
| `usage` | `CanonicalResponse.usage` | **nur wenn Provider liefert:** bei `usage = null` fehlt die Eigenschaft ganz (kein `null`, keine Nullen) |
| `usage.prompt_tokens` | `usage.input_tokens` | unverändert |
| `usage.completion_tokens` | `usage.output_tokens` | unverändert |
| `usage.total_tokens` | berechnet | `input_tokens + output_tokens` |
| `privacy` | Privacy Engine | nicht Teil des kanonischen Modells (API-ABW-08) |
| Header `X-Request-Id`, `X-Privacy-Decision`, `X-Policy-Version`, `Cache-Control` | Gateway | nicht Teil des kanonischen Modells (`api-vertrag.md` 4.3) |

Hinweise für die Kundendokumentation:

1. `prompt_tokens` zählt, was der Anbieter gezählt hat: den transformierten Text einschliesslich der serverseitigen Systemvorlage. Die Zahl kann deshalb von einer Zählung des Originaltexts abweichen.
2. Redigiert der Output-Filter die Antwort, bleibt `completion_tokens` der Wert des Anbieters.
3. Sperrt der Output-Filter die Antwort, gibt es keine öffentliche Erfolgsantwort; es gilt der Fehlervertrag (`api-vertrag.md` 6.2). `usage` bleibt dann intern für Audit und Zählung verfügbar (§04 Audit-Allowlist «Tokens/Kosten sofern verfügbar»).

Synthetisches Beispiel (Platzhalter gemäss §03 Transformation; Kennungen frei erfunden; JSON nur zur Darstellung, im Code werden die Objekte nicht serialisiert, INV-CAN-09):

```json
{"schema_version":1,"request_id":"req_example","route_id":"route_example_general","system_template":{"template_id":"tpl_example","version":"3","text":"Antworte sachlich und auf Deutsch."},"messages":[{"role":"user","content":"Formuliere eine Nachricht an [PERSON_1] ([EMAIL_1])."}],"max_tokens":500}
```

```json
{"schema_version":1,"content":"Guten Tag [PERSON_1] ...","finish_reason":"stop","usage":{"input_tokens":28,"output_tokens":12}}
```

Daraus entsteht die öffentliche Antwort aus Master §06 mit `usage.total_tokens = 40`. Beide Beispiele wurden als gültiges JSON geprüft (`python3 -c "import json,sys; [json.loads(l) for l in sys.stdin]"`, Ergebnis: ohne Fehler).

## 6. Bewusst ausgeschlossene Felder

| Feld oder Gruppe | Grund | Spezifikationsstelle |
|---|---|---|
| `stream`, `stream_options`, Teilantworten | Antwort wird vollständig gepuffert und geprüft | §02 Schritt 7; §03 Output; §06 Data Plane («`stream: false`») |
| `tools`, `tool_choice`, `functions`, `function_call`, Werkzeugaufrufe in der Antwort | keine Agententools im MVP | Leitplanken (MVP); §02 Schritt 7; §06 Data Plane; T04 |
| `response_format` ausser Text (`json_object`, `json_schema`) | nur Textausgabe; das kanonische Modell führt deshalb gar kein Formatfeld | §06 Data Plane |
| Rollen `system`, `developer` vom Client | nur serverseitig gewählte Systemvorlage (Q4) | §06 Data Plane |
| Rollen `tool`, `function` | folgt aus dem Ausschluss der Werkzeuge | §06 Data Plane |
| Bilder, Audio, Dateien, Content-Part-Listen | nur Text | Leitplanken (MVP); §06 Data Plane |
| URL als Abrufauftrag, Basis-URL, Endpunkt, Region | feste Endpunktkonfiguration, kein Client-URL-Feld, kein automatischer Regionswechsel | §02 Schritte 2 und 6; §06 Data Plane |
| Provider-Schlüssel, Authorization-Header, Gateway-Token | keine Weitergabe von Zugangsdaten | §04 Auth und Schlüssel; §06 Einleitung |
| `temperature`, `top_p`, `n`, `seed`, `stop`, `user`, `metadata`, `logprobs` und weitere | «unbekannte Parameter ablehnen»; texttragende Felder müssten geprüft werden | §06 Data Plane; §02 Schritt 4; `api-vertrag.md` 6.4 |
| Modellkennung, Antwortkennung, `system_fingerprint` des Anbieters in der Antwort | werden öffentlich nie ausgegeben und stehen nicht auf der Audit-Allowlist | §06 `GET /v1/models`; §04 Audit und Fehler; `api-vertrag.md` 6.4 Folgerung 7 |
| Fehlertext, Statuscode, Header des Anbieters | keine rohen Providerfehler; Fehler laufen über Fehlerklassen, nicht über `CanonicalResponse` | §02 Schritt 7; §06 Fehlervertrag |
| Mandant, Akteur, Policy-Version | gehören in Request-Kontext und Audit, nicht in die Provider-Schicht | §04 Audit und Fehler |
| Ausweichroute, Wiederholungszähler | keine Fallbacks, keine automatischen Retries nach unklarem Zustand | Leitplanken; §06 Fehlervertrag; T10 |

## 7. Erweiterungsregel (Vorschlag)

Der Vorschlag gilt für das interne Modell. Er ist unabhängig von der Versionierung des öffentlichen Vertrags (`api-vertrag.md` 6.10).

1. `schema_version` ist eine Ganzzahl. Jede Änderung an Feldliste, Typ, Grenzwert oder Aufzählung erhöht sie um 1. Es gibt keine Unterversionen und keine optionalen Felder «auf Vorrat».
2. Im Produktcode existiert zu jedem Zeitpunkt genau eine Version. Da Privacy Engine und Adapter im selben Prozess und im selben Release laufen, ist keine Abwärtskompatibilität nötig. Die Versionsnummer dient der Nachvollziehbarkeit und der Zuordnung der Konformitätstests.
3. Ein neues Feld wird nur aufgenommen, wenn alle folgenden Punkte im selben Pull Request belegt sind:

| Nr. | Nachweis |
|---|---|
| E1 | Spezifikationsstelle oder genehmigter Architekturentscheid, der das Feld im öffentlichen Vertrag erlaubt |
| E2 | Einstufung **texttragend** oder **nicht texttragend**. Texttragende Felder durchlaufen Analyse, Transformation und Recheck (§02 Schritt 4); INV-CAN-07 wird erweitert. |
| E3 | Typ, Grenzwert, Herkunft (Client, Server, Policy) und Verhalten bei Grenzverletzung |
| E4 | Eintrag in der Fähigkeitsmatrix für jeden Adapter: unterstützt, abgebildet oder nicht unterstützt |
| E5 | Verhalten bei «nicht unterstützt»: Ablehnung vor dem Egress mit Fehler; nie stilles Weglassen und nie Wechsel der Route |
| E6 | Konformitätstest am Fake-Provider, der die Feld-Allowlist der ausgehenden Payload prüft |
| E7 | Pflicht-Review Security |

4. Ein neuer `finish_reason`-Wert ist eine Änderung des öffentlichen Vertrags und folgt dessen Regeln; das kanonische Modell zieht nach, nie voraus.
5. Antwortfelder des Anbieters werden nie «zur Sicherheit» mitgeführt. Ein Feld erscheint in `CanonicalResponse` erst, wenn ein Verbraucher (öffentliche Antwort, Audit-Allowlist, Zählung) benannt ist.
6. Vorgemerkte Kandidaten, heute ausgeschlossen: `temperature`, `top_p` (nicht texttragend, API-ABW-29); `stop` (texttragend); Streaming mit Antwortfilter (eigener Fahrplan in dieser Dokumentreihe).

## 8. Annahmen und Änderungsvorschläge

| ID | Annahme | Begründung |
|---|---|---|
| A-CAN-01 | `CanonicalRequest` ist der Nutzinhalt von `ApprovedEgressPayload`; `CanonicalResponse` präzisiert `ProviderRawResponse` (Name: OP-CAN-01). | Die Architekturvalidierung nennt die Typen, legt ihre Felder aber nicht fest. |
| A-CAN-02 | `max_tokens` ist kanonisch ein Pflichtfeld. Sendet der Client keinen Wert, setzt der Server den Standardwert der Route aus dem Snapshot. | §06 nennt nur die Obergrenze. Der Vertragsentwurf `gateway-v1.yaml` sieht bereits den Routen-Standardwert vor («If omitted, the server applies the route default»). Ohne festen Wert wären Kosten und Antwortgrösse je Anbieter unterschiedlich begrenzt. Höhe des Standardwerts: OP-CAN-02. |
| A-CAN-03 | Obergrenze 131072 Codepoints je `content` nach Transformation (doppelter Wert des öffentlichen Zeichenlimits aus `api-vertrag.md` 6.4). | Platzhalter können länger sein als der ersetzte Text (z. B. zwei Zeichen → `[PERSON_1]`, Faktor 5). Der doppelte Wert ist deshalb keine garantierte Obergrenze: Ein Text aus vielen kurzen Treffern kann ihn überschreiten und wird dann nach INV-CAN-13 gesperrt (fail closed, kein Kürzen). Der Wert ist nicht gemessen. |
| A-CAN-04 | Obergrenze 8192 Codepoints für `system_template.text`. | Die Spezifikation nennt keine Grenze; der Wert ist ein Startwert. |
| A-CAN-05 | Die Systemvorlage ist fester Serverinhalt ohne Einsetzung von Client- oder Mandantenwerten zur Laufzeit. | §06: «serverseitig ausgewählte Systemvorlage». Herkunft und Versionierung sind offen (GAP-ARCH-17). |
| A-CAN-06 | Obergrenze 65536 Codepoints für `CanonicalResponse.content`. | Die Architekturvalidierung verlangt ein hartes Grössenlimit (AE-18), nennt aber keinen Wert. Bei `max_tokens` ≤ 2048 liegt der Wert weit über der erwartbaren Länge. |
| A-CAN-07 | Plausibilitätsgrenze 10 000 000 für Token-Zahlen. | Schutz der Zählung vor fehlerhaften Anbieterwerten; kein fachliches Limit. |
| A-CAN-08 | `created` ist die Serverzeit bei der Serialisierung. | §06 zeigt das Feld nur im Beispiel. Der Zeitstempel des Anbieters wäre eine ungeprüfte Fremdangabe. |
| A-CAN-09 | Bezeichner `input_tokens`/`output_tokens` statt der öffentlichen Namen. | Anbieterneutral; die öffentliche Benennung entsteht erst in der Abbildung (Abschnitt 5). |

Änderungsvorschläge an der Master-Spezifikation: keine. Dieses Dokument präzisiert Master §02 und §06, ohne davon abzuweichen. Die bestehenden Vorschläge API-ABW-15 (letzte Nachricht `user`) und API-ABW-08 (`privacy`) aus `api-vertrag.md` werden vorausgesetzt, nicht neu begründet.

## Offene Punkte

| ID | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-CAN-01 | Namensabgleich mit der Architekturvalidierung: Bleibt `ProviderRawResponse` als Name bestehen? | (a) umbenennen in `CanonicalResponse`; (b) beide Namen, `ProviderRawResponse` als Alias | (a), ein Name je Begriff |
| OP-CAN-02 | Standardwert für `max_tokens`, wenn der Client keinen sendet | (a) fester Wert je Route im Snapshot; (b) Pflichtfeld im öffentlichen Vertrag | (a); (b) würde den Minimalaufruf gängiger Clients brechen (`api-vertrag.md` 6.4, M2) |
| OP-CAN-03 | Grenzwerte A-CAN-03, A-CAN-04, A-CAN-06 sind Startwerte ohne Messung; offen ist auch der öffentliche Fehlercode, wenn ein Text erst nach der Transformation A-CAN-03 überschreitet | nach Local-AI-Spike und ersten Adaptertests festlegen; Fehlercode mit `api-vertrag.md` 6.5 abstimmen | Werte im Snapshot konfigurierbar halten, Obergrenzen im Typ fest |
| OP-CAN-04 | Rollenfolge: Das kanonische Modell erzwingt keine Abwechslung von `user` und `assistant`. Geprüft: Die Messages API von Anthropic fasst aufeinanderfolgende Nachrichten gleicher Rolle selbst zu einer zusammen («Consecutive `user` or `assistant` turns in your request will be combined into a single turn», https://platform.claude.com/docs/en/api/messages, Abruf 15.12.2026). Verhalten der übrigen Anbieter: UNVERIFIZIERT (Modellwissen). | (a) Abwechslung öffentlich verlangen; (b) Adapter lehnt vor dem Egress ab; (c) Adapter fasst Nachrichten zusammen | (b) bis zur Fähigkeitsmatrix; (c) verändert geprüften Text und braucht einen eigenen Entscheid |
| OP-CAN-05 | Soll die Modellkennung aus der Anbieterantwort intern gegen die Route geprüft werden (Erkennung eines stillen Modellwechsels beim Anbieter)? | (a) Prüfung im Adapter ohne Feld im kanonischen Modell; (b) Feld in `CanonicalResponse` und Audit | (a); (b) erst mit Erweiterung der Audit-Allowlist |
| OP-CAN-06 | Antwortkennung des Anbieters für Supportfälle beim Anbieter | (a) nicht führen; (b) flüchtig im Adapter für Metriken; (c) in die Audit-Allowlist aufnehmen | (a) im MVP; (c) wäre ein Änderungsvorschlag an §04 |
| OP-CAN-07 | Zählung und Budget bei `usage = null` (§01 P08, `CounterPort.settle` der Architekturvalidierung) | (a) Reservation aus L4 voll als Verbrauch anrechnen; (b) nichts anrechnen; (c) Schätzung | (a), konservativ und ohne Schätzung; Entscheid im Dokument zur Nutzungs- und Kostenerfassung |
