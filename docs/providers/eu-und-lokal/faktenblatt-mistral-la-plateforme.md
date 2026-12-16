# Faktenblatt Mistral La Plateforme

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P05/P06, §02 Request Lifecycle Schritte 6 und 7, §03 Output, §06 Data Plane und Fehlervertrag, §09 «Vor Providerfreigabe dokumentieren»; Charter §9 (Mehranbieter-Ziel), §13 (Demo D1); Kompatibilitäts-Checkliste KC-*; Spezifikation des generischen OpenAI-kompatiblen Adapters

## 1. Zweck und Geltung

Das Faktenblatt hält fest, was über Mistral als gehosteten Zielanbieter (API-Plattform des Herstellers, in der aktuellen Dokumentation «Mistral Studio» bzw. «Studio API» genannt) belegt ist. Es beantwortet drei Fragen:

1. Wie weicht die Chat-Schnittstelle von OpenAI Chat Completions ab, und welche Abweichungen treffen unseren Adapter?
2. Genügt der generische OpenAI-kompatible Adapter mit einem Profil, oder braucht es einen eigenen schmalen Adapter?
3. Welche Angaben zu Datenstandort, Aufbewahrung, Training, Vertrag und Unterauftragsbearbeitern liegen vor, und was fehlt vor einer Freigabe (§09)?

| Abgrenzung | Behandlung |
|---|---|
| Mistral-Modelle über Azure, Bedrock, Vertex AI | nicht hier; dort gelten Vertrag und Region des Cloud-Anbieters, UNVERIFIZIERT (Modellwissen) |
| Mistral-Modelle mit offenen Gewichten auf eigener Hardware | nicht hier; gehört zu den lokalen Zielsystemen |
| Demo D1 | Mistral ist ausdrücklich **nicht** Teil von D1 (Charter §13, Zeile «Anbieter») |

Alle Angaben sind Momentaufnahmen der Dokumentation vom Abrufdatum. Es wurde **kein** Aufruf gegen die echte Schnittstelle ausgeführt; alle Verhaltensangaben stammen aus der Dokumentation und sind vor einer Freigabe mit der Kompatibilitäts-Checkliste zu messen.

## 2. Kurzbefund

| Thema | Befund | Quelle |
|---|---|---|
| Endpunkte | Nativ: `POST /v1/chat/completions`. Zusätzlich ein OpenAI-kompatibler Endpunkt `https://api.mistral.ai/openai/v1/chat/completions` im Status **Public Preview** | M1, M2 |
| Regionen | `api.mistral.ai` (global, **keine** Zusage zum Verarbeitungsort), `api.eu.mistral.ai` (Rechenzentren in EU- und EFTA-Ländern), `api.us.mistral.ai` (USA) | M3 |
| Aufbewahrung | Eingaben und Ausgaben der API: Dauer der Erzeugung plus **30 rollende Tage** zur Missbrauchsüberwachung, ausser bei aktivierter Zero Data Retention (ZDR) | M12 |
| ZDR | nur auf Antrag, Entscheid nach Ermessen von Mistral; nur «pay-as-you-go», nur zustandslose Endpunkte | M9, M10 |
| Training | Vertraglich kein Training auf Kundendaten, ausser bei Opt-in/fehlendem Opt-out je Produkt, Feedback, Order Form oder **Labs- und Preview-Modellen** (dort gilt Opt-out und ZDR nicht) | M13 §4.2 |
| Vertrag | Commercial Terms (gültig ab 25.09.2026), DPA (gültig ab 27.07.2026), Privacy Policy (gültig ab 03.09.2026); Vertragspartei Mistral AI, Paris | M12–M14 |
| Empfehlung Adapter | generischer Adapter mit Profil `mistral_native_eu` gegen den **nativen** Endpunkt der EU-Region, mit zwei kleinen Profilerweiterungen (Abschnitt 5) | Abschnitt 5 |
| Reifegrad | nativer Chat-Endpunkt mit GA-Modellen: produktiv; OpenAI-kompatibler Endpunkt: Beta (Public Preview); ZDR für unser Konto: unklar | Abschnitt 7 |

## 3. Abweichungen der Chat-Schnittstelle gegenüber OpenAI Chat Completions

Spalte «Wirkung» bezieht sich auf den generischen Adapter (Allowlist 3.1, Antwortprüfung 5.2/5.3, Fehlerregeln FC-*). «Nativ» meint `/v1/chat/completions`, «Kompatibel» den Endpunkt unter `/openai/v1`.

### 3.1 Anfrage

| Nr. | Punkt | OpenAI | Mistral | Wirkung auf unseren Adapter | Quelle |
|---|---|---|---|---|---|
| A-01 | Pfad und Basis | `/v1/chat/completions` | Nativ `/v1/chat/completions`; Kompatibel `/openai/v1/chat/completions` (Public Preview) | `base_url` = `https://api.eu.mistral.ai/v1`; der Adapter hängt `/chat/completions` an. Unverändert | M1, M2, M3 |
| A-02 | Rollen | `developer`, `system`, `user`, `assistant`, `tool` (u. a.) | Nativ: `system`, `user`, `assistant`, `tool`. Kompatibel nimmt zusätzlich `developer` an | keine; wir senden nur `system` (Position 0, serverseitig), `user`, `assistant` | O1, M1, M2 |
| A-03 | Feld `name` an Nachrichten | wird ausgewertet | Kompatibel: angenommen, aber **nicht** an das Modell weitergegeben | keine; `name` steht nicht in der Allowlist | M2 |
| A-04 | `content` der Anfrage | Zeichenkette oder Liste von Teilen | Zeichenkette oder Liste typisierter Teile (Text, Bild, Dokument, Denkteil u. a.) | keine; wir senden nur Zeichenketten | M1 |
| A-05 | Assistant-Feld `prefix` | nicht vorhanden | `prefix: true` erzwingt, dass die Antwort mit dem Inhalt beginnt | nie gesendet; Verlauf aus dem Client darf kein `prefix` setzen (Eingangsschema lehnt unbekannte Felder ab, §06) | M1 |
| A-06 | Ausgabelimit | `max_completion_tokens`; `max_tokens` gemäss Adapterspezifikation 2.2 als ältere Form | nur `max_tokens`; Prompt plus `max_tokens` darf die Kontextlänge nicht überschreiten | Profil `token_limit_field: max_tokens` | M1; Adapterspezifikation 2.2 |
| A-07 | Zufallsstartwert | `seed` | `random_seed` | nie gesendet | M1 |
| A-08 | Mistral-eigene Felder | – | `safe_prompt` (Standard `false`), `guardrails`, `prompt_mode`, `prediction`, `top_k`, `repetition_penalty`, `prompt_cache_key`, `watermarking` | nie gesendet (Allowlist) | M1 |
| A-09 | Denkaufwand | `reasoning_effort` (modellabhängig) | `reasoning_effort` mit `none` bis `max`; zulässige Werte **je Modell** verschieden (Large 4 nur `low`, `medium`, `high`; Standard `high`) | entscheidend für die Antwortform, siehe R-04 und Abschnitt 5 | M1, M4 |
| A-10 | Dienststufe | `service_tier` | `service_tier`: `auto`, `priority`, `fast`, `standard_only` | nie gesendet | M1 |
| A-11 | Authentisierung | `Authorization: Bearer` | `Authorization: Bearer` mit Mistral-Schlüssel | `auth_scheme: bearer` | M2, M3 |
| A-12 | Modell-IDs | Snapshot-IDs und Aliase | versionierte IDs (z. B. `mistral-small-2603`) und gleitende Aliase (`mistral-small-latest`, `mistral-large-latest`) | nur versionierte IDs zulassen; `-latest` widerspricht «kein stiller Modellwechsel» | M6 |

### 3.2 Antwort

| Nr. | Punkt | OpenAI | Mistral | Wirkung auf unseren Adapter | Quelle |
|---|---|---|---|---|---|
| R-01 | `finish_reason` | `stop`, `length`, `tool_calls`, `content_filter`, `function_call` (veraltet) | `stop`, `length`, `model_length`, `error`, `tool_calls` | `finish_reason_map: {model_length: length}`; `error` → Block (FC-10), wie in der Adapterspezifikation | O1, M1 |
| R-02 | `usage` | optional | Objekt **Pflicht**; Unterfelder mit Standardwert 0 | `usage_expected: true`; Werte 0 bei nicht leerer Antwort als Auffälligkeit zählen (KC-USE-01/-03) | O1, M1 |
| R-03 | Zusatzzähler | `prompt_tokens_details`, `completion_tokens_details` | `prompt_tokens_details` (`cached_tokens`, `audio_tokens`), `prompt_audio_seconds`, `usage.service_tier` | verwerfen; nur drei Grundzähler übernehmen (5.4) | M1 |
| R-04 | Antworttext `message.content` | Zeichenkette oder `null` | Zeichenkette **oder Liste von Teilen**. Bei Denkausgabe: Liste aus `ThinkChunk` (`type: "thinking"`) und `TextChunk`. Mit `reasoning_effort: "none"` (Small 4, Medium 3.5): reine Zeichenkette. Large 4 und GLM 5.3 liefern **immer** eine Liste | generischer Adapter blockt Listen (FC-11). Ohne Gegenmassnahme scheitern Modelle mit Denkausgabe; siehe Abschnitt 5 | M1, M4 |
| R-05 | Feld `prefix` in der Antwortnachricht | nicht vorhanden | im Antwortschema der Assistant-Nachricht aufgeführt | falls als `false` geliefert: nach Regel 5.3 «nicht leer» → Block. Profil `discard_message_fields: [prefix]` (Messung KC-RES-07) | M1 |
| R-06 | `refusal`, `annotations`, `audio` | vorhanden | im nativen Schema nicht aufgeführt | keine Sonderbehandlung | O1, M1 |
| R-07 | Typen im Beispiel | `index`, `created` Ganzzahl | Schema: Ganzzahl; Dokumentationsbeispiel zeigt `"index": "0"` und `"created": "1702256327"` als Zeichenketten | Typprüfung bleibt streng; Abweichung messen (KC-RES-01). Vermutlich Darstellungsfehler der Dokumentation, UNVERIFIZIERT | M1 |
| R-08 | `choices` | Liste, Länge gemäss `n` | Liste; `n` vorhanden | keine; `n` wird nie gesendet, mehr als ein Element → FC-10 | M1 |
| R-09 | Modell im Antwortfeld `model` | gesendete ID oder Snapshot | gesendete ID; bei **ausgemusterten** Modellen beantwortet ggf. das Nachfolgemodell (Abrechnung zum Nachfolgepreis) oder 400 `invalid_model` | stiller Modellwechsel möglich, siehe Abschnitt 5, Regel P-5 | M5 |

### 3.3 Fehler, Nutzung, Limits

| Nr. | Punkt | OpenAI | Mistral | Wirkung auf unseren Adapter | Quelle |
|---|---|---|---|---|---|
| E-01 | Fehlerform | Objekt `error` mit `code`, `type`, `message` | Kompatibel: 401 und manche 500 mit `{"detail": "..."}` statt `error`. Nativ: `{"detail": ...}` für diese Fälle laut M2; Form bei 400/422 UNVERIFIZIERT (Modellwissen) | keine; der Adapter wertet nur den Status aus und verwirft den Rumpf (FC-07, Regel 3) | O2, M2 |
| E-02 | Konto ohne API-Nutzung | 429 `credit_balance_exhausted` | «Free mode» ohne API-Nutzung: HTTP 402, Code 2314 | 402 → FC-07 (502 `PROVIDER_ERROR`); Betriebsmetrik «Konto nicht freigeschaltet» empfohlen | O2, M8 |
| E-03 | Ausgemustertes Modell | 404 `model_not_found` | 400 `invalid_model` oder Weiterleitung an Nachfolger; 403, falls der Tarif den Nachfolger nicht enthält | FC-07; Weiterleitung siehe R-09 | O2, M5 |
| E-04 | Mengenbegrenzung | 429 mit `Retry-After` | Limits je Modell als Tokens pro Minute und Anfragen pro Sekunde, sichtbar im Admin-Bereich; Statuscode und `Retry-After` in der gelesenen Dokumentation nicht genannt, UNVERIFIZIERT (Modellwissen: 429) | FC-06; KC-ERR-06 bleibt offen | M8 |
| E-05 | Ausgabekosten-Steuerung | Ausgabelimit | Ausgabelimit; Ausgabegrenzen je Organisation, Workspace, Nutzer oder Schlüssel einstellbar | Ausgabengrenze je Schlüssel beim Anbieter zusätzlich setzen (zweite Linie zu COST-01) | M8 |
| E-06 | Kontextlänge | modellabhängig | Small 4: 256K; Large 4: 1M; Ministral 3 (14B): 256K Tokens | ohne Wirkung: Eingang ist auf 64 KiB begrenzt (§06) | M6 |
| E-07 | Regionale Einschränkungen | – | Regionale Endpunkte: nur Funktionsaufrufe als Werkzeug, keine Agents, Batch, Files; Modellangebot je Region verschieden | keine; wir nutzen nur zustandslosen Chat ohne Werkzeuge. Modell-ID gegen `GET /v1/models` der EU-Basis prüfen | M3 |

### 3.4 Modelle und Listenpreise (öffentliche Angaben des Anbieters)

| Modell-ID | Status | Kontext | Eingabe / Ausgabe je 1 Mio. Tokens | Quelle |
|---|---|---|---|---|
| `mistral-small-2603` (Small 4) | GA | 256K | USD 0.15 / USD 0.60 | M6, M7 |
| `mistral-large-4-0` (Large 4) | GA | 1M | USD 0.70 / USD 2.10 | M6, M7 |
| `ministral-14b-2512` (Ministral 3 14B) | GA | 256K | USD 0.20 / USD 0.20 | M6, M7 |
| `mistral-medium-3-5` (Medium 3.5) | Deprecated | 256K | nicht mehr aufgeführt | M6 |

Regionale Endpunkte kosten das 1.1-fache des Listenpreises (M3). Eigene Preis- und Kostenkalkulation gehört nicht ins Repository (Charter §4).

## 4. Datenschutz und Vertrag (Sachstand, rechtliche Prüfung erforderlich)

### 4.1 Datenstandort

| Punkt | Sachstand | Quelle |
|---|---|---|
| Globaler Endpunkt | «Mistral does not commit to a specific inference location» | M3 |
| EU-Endpunkt | `api.eu.mistral.ai`, «multiple data centers in EU and EFTA countries». Ob die Schweiz dazugehört, ist nicht genannt | M3 |
| Steuerungsdaten | Kontokonfiguration, Schlüssel, Abrechnung, Zugriffsverwaltung, Nutzungsanalysen und weitere Betriebsmetadaten können **ausserhalb** der gewählten Region verarbeitet werden | M3 |
| Aufbewahrung zur Missbrauchsüberwachung | Speicherort der 30-Tage-Kopie bei Nutzung des EU-Endpunkts nicht genannt. UNVERIFIZIERT | – |
| Nachweis | Mistral empfiehlt, je regionaler Anfrage Hostname, Modell-ID, Zeit und Antwort-ID zu protokollieren | M3 |
| Unterauftragsbearbeiter ausserhalb EU | Privacy Policy: Auswahl von EU-Anbietern bevorzugt, «in exceptional cases» Nicht-EU-Anbieter mit Standardvertragsklauseln (Art. 46 DSGVO) | M12 §7 |

### 4.2 Aufbewahrung, Training, Löschung

| Punkt | Sachstand | Quelle |
|---|---|---|
| Standard-Aufbewahrung API | Eingabe und Ausgabe «for the period necessary to generate the Output and then for thirty (30) rolling days to monitor abuse (unless zero data retention is activated)» | M12 §5 |
| Ausnahmen | Agents API: bis zur Kündigung des Kontos; Fine-Tuning: bis zur Löschung durch den Kunden | M12 §5 |
| ZDR | Kein Speichern oder Protokollieren von Ein- und Ausgaben unterstützter zustandsloser Anfragen über die Erzeugung hinaus. Gilt für Chat; nicht für Labs- und Public-Preview-Modelle, Agents, Batch, Files, Conversations | M9 |
| ZDR beantragen | Antrag über Support mit Begründung; «We review each request and may approve or deny it»; danach sichtbar in den Admin-Einstellungen | M9 |
| ZDR und Tarif | «available only with pay-as-you-go and only for stateless API calls» | M10 |
| Training, Vertrag | Kein Training auf Kundendaten oder Ausgaben, ausser: Opt-in bzw. fehlendes Opt-out je Produkt, Feedback, Order Form, **Labs- oder Preview-Modelle** | M13 §4.2 |
| Training, Rolle | DPA: Mistral verarbeitet als **Verantwortlicher** für Training (ausser bei Opt-out), für Feedback samt zugehöriger Ein- und Ausgabe und für Missbrauchsüberwachung (ausser bei ZDR) | M14 §2.3 |
| Training, Tarife | «Free mode»: Mistral kann Ein- und Ausgaben zum Training nutzen, Opt-out jederzeit möglich. «Pay-as-you-go»: Kunde hat «full control» und kann jederzeit widersprechen; ob Training dort standardmässig aus ist, sagt die Quelle nicht eindeutig | M11 |
| ZDR und Training | getrennte Einstellungen; Opt-out ist auch ohne ZDR möglich | M9 |
| Löschung nach Vertragsende | Daten sind 30 Tage nach Ende des Zugangs nicht mehr zugänglich | M14 §10 |

### 4.3 Tarifstufen

| Tarif | API-Nutzung | Training | ZDR | Quelle |
|---|---|---|---|---|
| Free mode | nein (402, Code 2314) | möglich, Opt-out | nein | M8, M10, M11 |
| Pro / Team | ja (inkl. Monatskontingent) | Regel für API in M11 nicht gesondert genannt, UNVERIFIZIERT | laut M10 nur mit pay-as-you-go | M8 |
| Pay-as-you-go (Prepaid-Guthaben, laut M8 «kein separater Plan») | ja | Opt-out | auf Antrag | M8, M10, M11 |
| Enterprise | ja | Vibe Enterprise standardmässig ausgeschlossen; für API nicht belegt | auf Antrag (UNVERIFIZIERT) | M11, M8 |

Widerspruch zum Festhalten: M8 beschreibt «pay-as-you-go» als Erweiterung jedes Plans, M10 bindet ZDR an «pay-as-you-go». Welche Kontokonfiguration ZDR zulässt, muss Mistral schriftlich bestätigen (OP-M3).

### 4.4 Vertragsgrundlagen und Unterauftragsbearbeiter

| Punkt | Sachstand | Quelle |
|---|---|---|
| Vertragsdokumente | Commercial Terms of Service (Effective 25.09.2026), Data Processing Addendum (Effective 27.07.2026), Privacy Policy (Effective 03.09.2026) | M12–M14 |
| Änderungen der Terms | wesentliche Änderungen 30 Tage nach Mitteilung wirksam, sicherheits- oder rechtlich bedingte sofort | M13 §13 |
| Anwendbares Datenschutzrecht im DPA | nennt DSGVO und CCPA; das Schweizer DSG ist **nicht** genannt. Abschnitt 12 regelt nur CCPA | M14 §1, §12 |
| Auslandtransfer im DPA | Transfers in Länder mit EU-Angemessenheit und auf Basis geeigneter Garantien oder SCC; SCC Modul 4 nur für Kunden in einem «Restricted Country» (ausserhalb EWR ohne EU-Angemessenheit) | M14 §8 |
| Unterauftragsbearbeiter | allgemeine Genehmigung; aktuelle Liste im Trust Center; E-Mail-Benachrichtigung bei Abonnement; Widerspruch binnen **10 Tagen**, bei Nichteinigung Kündigungsrecht von Mistral | M14 §7, M16 |
| Liste selbst | Seite `trust.mistral.ai/subprocessors` wird per Skript geladen und konnte nicht gelesen werden. Inhalt UNVERIFIZIERT; Sekundärquellen nennen Google Cloud als Inferenz-Hoster (nicht geprüft) | M15 |
| TOM | Verweis auf das Trust Center (DPA Exhibit 2), nicht eingesehen | M14 |

Hinweise für die rechtliche Prüfung (keine Rechtsberatung):

1. Mistral ist für Training (ohne Opt-out), Feedback und Missbrauchsüberwachung (ohne ZDR) selbst Verantwortlicher. Für Kundschaft mit Berufsgeheimnis ist das gesondert zu beurteilen (KC-DPA-10).
2. Die Bekanntgabe Schweiz → EU/EFTA stützt sich voraussichtlich auf die Angemessenheitsliste des Bundesrats; UNVERIFIZIERT (Modellwissen). Die Abdeckung durch ein DPA ohne Nennung des DSG ist zu prüfen.
3. Die 30-Tage-Aufbewahrung beim Anbieter ist vor jeder Aussage zu «keine Speicherung» in Kundendokumenten offen zu nennen (§09: Zero-Retention nur mit konfigurationsbezogenem Nachweis).

## 5. Empfehlung: generischer Adapter mit Profil

Empfehlung (kein Beschluss): **Generischer OpenAI-kompatibler Adapter mit dem Profil `mistral_native_eu`**, Ziel `https://api.eu.mistral.ai/v1`, nativer Endpunkt. Kein eigener Adapter, solange nur Modelle mit Zeichenketten-Antwort freigegeben werden.

### 5.1 Begründung

| Kriterium | Generischer Adapter mit Profil | Eigener schmaler Adapter |
|---|---|---|
| Anfrage | alle von uns gesendeten Felder (`model`, `messages`, `max_tokens`, `stream`) sind nativ identisch (A-01 bis A-06) | kein Mehrwert |
| Antwort mit Zeichenkette | Schema identisch bis auf R-01, R-02, R-05; abgedeckt durch `finish_reason_map`, `usage_expected`, `discard_message_fields` | kein Mehrwert |
| Antwort als Teil-Liste (R-04) | wird geblockt (FC-11): sicher, aber Large 4 und GLM 5.3 sind damit nicht nutzbar | kann `TextChunk` übernehmen und `ThinkChunk` verwerfen |
| Fehler (E-01) | Adapter liest nur Status; Rumpfform egal | kein Mehrwert |
| Region | regionaler Host nur im Register | gleich |
| Wartung, Prüfaufwand | eine Implementierung, ein Testsatz | zweite Implementierung mit eigener Fail-closed-Matrix |

Warum nativ statt kompatibel: Der kompatible Endpunkt ist Public Preview mit änderbaren Parametern und Fehlern (M2). Er ist nur für den globalen Host dokumentiert, der keinen Verarbeitungsort zusagt (M3). Ob `api.eu.mistral.ai/openai/v1` existiert, ist UNVERIFIZIERT.

### 5.2 Profil `mistral_native_eu`

| Schlüssel | Wert | Grund |
|---|---|---|
| `base_url` | `https://api.eu.mistral.ai/v1` | Region EU/EFTA (M3); global ist nicht freigabefähig |
| `auth_scheme` | `bearer` | M2 |
| `token_limit_field` | `max_tokens` | A-06 |
| `finish_reason_map` | `{model_length: length}` | R-01 |
| `usage_expected` | `true` | R-02 |
| `discard_message_fields` | `[prefix]` (nur falls KC-RES-07 das Feld zeigt) | R-05 |
| `supports_system_role` | `true` (zu messen, KC-REQ-02) | A-02 |
| `max_output_tokens` | ≤ 2048 | §06 |

### 5.3 Zusätzliche Regeln (Änderungsvorschläge zur Adapterspezifikation)

| ID | Regel | Begründung |
|---|---|---|
| P-1 | Nur Modelle mit Status GA. Labs- und Public-Preview-Modelle sind nicht freigabefähig | Training trotz Opt-out und ZDR (M13 §4.2), stille Aktualisierungen (M5) |
| P-2 | Nur versionierte Modell-IDs, nie `-latest` | A-12, kein stiller Modellwechsel (Charter §9) |
| P-3 | ÄV-M1: Profilschlüssel `fixed_request_fields` mit Allowlist je Profil; für Mistral nur `reasoning_effort: "none"` und nur für Modelle, die `none` dokumentiert unterstützen (Small 4) | ohne den Wert ist die Antwortform von Small 4 nicht belegt (R-04); Standardwert UNVERIFIZIERT |
| P-4 | Modelle, die immer eine Teil-Liste liefern (Large 4, GLM 5.3), bleiben gesperrt. Werden sie benötigt: ÄV-M2 eigener schmaler Adapter oder Profilschlüssel `content_chunks: text_only` (nur `TextChunk` übernehmen, `ThinkChunk` verwerfen, alles andere Block) | Denkausgabe darf das Gateway nicht verlassen (Adapterspezifikation AN-04) |
| P-5 | ÄV-M3: Profilschlüssel `require_model_match: true`; weicht `model` der Antwort von der konfigurierten ID ab, Block (FC-10) und Alarm | Weiterleitung ausgemusterter Modelle an Nachfolger (R-09, M5); heute verwirft der Adapter `model` ungeprüft |
| P-6 | Ausgabengrenze je Schlüssel beim Anbieter setzen | E-05, zweite Linie zu Quoten |

## 6. Prüfplan vor Freigabe (Auszug Kompatibilitäts-Checkliste)

| Punkt | Mistral-spezifische Erwartung | Abweichung zu |
|---|---|---|
| KC-REQ-02 | Systemnachricht an Position 0 akzeptiert | A-02 |
| KC-REQ-04 | `max_tokens` akzeptiert; `finish_reason` `length` oder `model_length` | A-06, R-01 |
| KC-REQ-06 | `model` = gesendete versionierte ID | R-09 |
| KC-RES-01 | `index`, `created` als Ganzzahl | R-07 |
| KC-RES-04/-05 | `content` Zeichenkette mit `reasoning_effort: "none"` (Small 4) | R-04 |
| KC-RES-07 | Zusatzfelder notieren, insbesondere `prefix` | R-05 |
| KC-ERR-01 | 401 mit `{"detail": …}` | E-01 |
| KC-USE-01/-02 | `usage` immer vorhanden, Summe stimmt | R-02 |
| KC-NET-01 | Host `api.eu.mistral.ai`, kein Aufruf an `api.mistral.ai` | Abschnitt 4.1 |
| KC-DPA-01 bis -08 | Abschnitt 4 als Ausgangslage; Lücken siehe Offene Punkte | – |

## 7. Reifegrad

| Komponente | Einstufung | Begründung |
|---|---|---|
| Nativer Chat-Endpunkt mit GA-Modellen | produktiv | GA: keine stillen Aktualisierungen, 6 Monate Ankündigung vor Ausmusterung (M5) |
| Regionaler EU-Endpunkt | produktiv laut Dokumentation, mit Einschränkungen | als «optional service» dokumentiert, Steuerungsdaten nicht regional, Modellangebot je Region verschieden (M3) |
| OpenAI-kompatibler Endpunkt | Beta | ausdrücklich Public Preview (M2) |
| ZDR für unser Konto | unklar | Antrag mit Ermessensentscheid (M9) |
| Vertragliche Abdeckung Schweiz | unklar | DSG im DPA nicht genannt (M14); rechtliche Prüfung erforderlich |
| Gesamt für eine Pilotroute | nicht freigabefähig, bis OP-M1 bis OP-M4 erledigt sind | §09: «Bei fehlender Prüfung Route deaktiviert lassen» |

## 8. Quellen

Abruf aller Quellen am 14.12.2026. Die Dokumentationsseiten wurden teils über die maschinenlesbaren Fassungen unter `https://docs.mistral.ai/llms/…/llms.txt` gelesen.

| Nr. | Quelle |
|---|---|
| M1 | Mistral, API-Referenz Chat: https://docs.mistral.ai/api/endpoint/chat |
| M2 | Mistral, Chat completions, Abschnitt «OpenAI compatibility»: https://docs.mistral.ai/inference/conversations/chat-completion |
| M3 | Mistral, Regional inference: https://docs.mistral.ai/inference/regional-inference |
| M4 | Mistral, Reasoning: https://docs.mistral.ai/inference/conversations/reasoning |
| M5 | Mistral, Model lifecycle policy: https://docs.mistral.ai/inference/model-lifecycle |
| M6 | Mistral, Models und Modellkarten (Small 4, Large 4, Medium 3.5, Ministral 3 14B): https://docs.mistral.ai/models |
| M7 | Mistral, Pricing: https://docs.mistral.ai/inference/pricing |
| M8 | Mistral, Usage and rate limits: https://docs.mistral.ai/admin/billing-usage/usage-limits |
| M9 | Mistral, Zero data retention: https://docs.mistral.ai/admin/monitor-comply/zero-data-retention |
| M10 | Mistral Help Center, «Can I activate Zero Data Retention (ZDR)?»: https://help.mistral.ai/en/articles/347612-can-i-activate-zero-data-retention-zdr |
| M11 | Mistral Help Center, «Do you use my user data to train …?»: https://help.mistral.ai/en/articles/323757-do-you-use-my-user-data-to-train-your-artificial-intelligence-models |
| M12 | Mistral, Privacy Policy (Effective 03.09.2026): https://legal.mistral.ai/terms/privacy-policy |
| M13 | Mistral, Commercial Terms of Service (Effective 25.09.2026): https://legal.mistral.ai/terms/commercial-terms-of-service |
| M14 | Mistral, Data Processing Addendum (Effective 27.07.2026): https://legal.mistral.ai/terms/data-processing-addendum |
| M15 | Mistral Trust Center, Subprocessors (nicht maschinell lesbar): https://trust.mistral.ai/subprocessors |
| M16 | Mistral Help Center, «Who are your subprocessors …?»: https://help.mistral.ai/en/articles/455208-who-are-your-subprocessors-and-how-can-i-stay-updated-on-changes |
| O1 | OpenAI, API-Referenz Chat: https://developers.openai.com/api/reference/resources/chat |
| O2 | OpenAI, Error codes: https://platform.openai.com/docs/guides/error-codes |

Nicht ausgeführt: Aufruf gegen die echte Schnittstelle, Einsicht in Trust Center (Unterauftragsbearbeiter, TOM, Prüfberichte). Die Seite M1 ist lang und wurde gezielt nach Feldern und Antwortschema ausgewertet.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-M1 | Liste der Unterauftragsbearbeiter und Speicherort der 30-Tage-Kopie bei EU-Endpunkt | A: Trust Center manuell einsehen und ablegen. B: schriftliche Bestätigung von Mistral | A sofort, B vor Pilot (Privacy Engineer) |
| OP-M2 | ZDR beantragen? | A: ZDR beantragen und Bestätigung ablegen. B: ohne ZDR, 30 Tage Aufbewahrung offen dokumentieren | A; bis zum Entscheid gilt B in jeder Kundendokumentation |
| OP-M3 | Welcher Tarif erfüllt Opt-out und ZDR gemeinsam? | schriftliche Klärung mit Mistral | vor Kontoeröffnung |
| OP-M4 | DSG-Abdeckung des DPA und Einordnung Berufsgeheimnis | rechtliche Prüfung | Owner LeLu KLG beauftragt die Prüfung; rechtliche Prüfung erforderlich |
| OP-M5 | Annahme der Änderungsvorschläge ÄV-M1 (`fixed_request_fields`) und ÄV-M3 (`require_model_match`) | A: annehmen. B: Mistral nur ohne Denkmodelle und ohne Modellabgleich | A; Entscheid im Architektur-Review |
| OP-M6 | Large 4 nutzbar machen (ÄV-M2) | A: eigener schmaler Adapter. B: Profilschlüssel `content_chunks: text_only`. C: nicht anbieten | C für den Piloten; B prüfen, wenn Bedarf belegt ist |
| OP-M7 | Antwort-ID des Anbieters protokollieren, wie Mistral für den Regionsnachweis empfiehlt (M3)? | A: nein (heutige Audit-Allowlist). B: als Metadatum aufnehmen | Entscheid Security und Privacy Engineer; Änderung der Audit-Allowlist nur per ADR |
