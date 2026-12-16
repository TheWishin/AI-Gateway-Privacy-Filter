# API-Faktenblatt OpenAI: Endpunkte, Authentisierung, Versionierung, Modellfamilien

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle Schritt 6, §04 SSRF/Exfiltration und Secret Exposure, §04 Auth und Schlüssel, §05 `provider_configs`/`model_routes`, §07 Model Routes, §11 ROUTE-01; P05, T07, T12

Rolle: Integrationsarchitekt für KI-Anbieter-APIs. Abrufdatum aller Quellen: 15.12.2026 (Zürich, entspricht 14.12.2026 UTC). Quellenkürzel `[Qn]` siehe Abschnitt 8. Die früheren Adressen unter `platform.openai.com/docs/…` leiten auf `developers.openai.com` weiter.

## 1. Zweck und Abgrenzung

Dieses Faktenblatt hält überprüfbare Fakten zur OpenAI-API fest, die der Direktadapter `openai` (ROUTE-01) und die Verwaltung der Modellrouten (§07) brauchen. Es trifft keine Entscheide ausser Empfehlungen; die Feldabbildung steht in der Adapter-Spezifikation.

| Im Dokument | Nicht im Dokument (Verweis) |
|---|---|
| Hosts, Pfade, Kopfzeilen, Egress-Allowlist | Feldabbildung Anfrage/Antwort: `docs/providers/openai/adapter-spezifikation.md` |
| Schlüsselarten, Geltungsbereich, Rotation, Widerruf | Fehlerformate, Zeitlimits, Rate-Limits: `docs/providers/openai/fehler-limits-wiederholungen.md` |
| Versionierung, Abkündigungspraxis | Aufbewahrung, Training, Regionen rechtlich: `docs/providers/openai/datenschutz-faktenblatt.md` |
| Modellfamilien, Kennungen, Aliasverhalten | Azure OpenAI: `docs/providers/azure-openai/faktenblatt-regionen-und-modelle.md` |
| Chat Completions gegenüber Responses, alternative API-Formen | Generischer OpenAI-kompatibler Adapter: `docs/providers/eu-und-lokal/openai-kompatibler-adapter-spezifikation.md` |

Preise und Tarifaufschläge werden bewusst nicht genannt (Charter §4).

## 2. Endpunkte und Egress

### 2.1 Endpunkte

| Zweck | Host | Pfad | Methode | Pflichtkopfzeilen | API-Versionsmechanismus | Im Adapter | Beleg |
|---|---|---|---|---|---|---|---|
| Textgenerierung | `api.openai.com` oder Regionalhost (2.2) | `/v1/chat/completions` | POST | `Authorization: Bearer …`, `Content-Type: application/json` | Version im Pfad (`v1`); keine Versionskopfzeile in der Anfrage | ja | [Q1], [Q2] |
| Textgenerierung (Alternative) | wie oben | `/v1/responses` | POST | wie oben | wie oben | nein (Abschnitt 6) | [Q4], [Q5] |
| Modellliste | wie oben | `/v1/models` | GET | `Authorization: Bearer …` | wie oben | nein im MVP, siehe OP-OAI-F04 | [Q2] (Beispielaufruf) |
| Verwaltung (Schlüssel, Projekte) | `api.openai.com` | Admin-API, Pfade gemäss [Q10] | diverse | Admin-Schlüssel | wie oben | nein, nie aus dem Gateway | [Q7], [Q10] |
| Tokenaustausch Workload Identity Federation (X.509) | `mtls.auth.openai.com` | `/oauth/token` | POST | Client-Zertifikat (mTLS) | – | nein im MVP | [Q12] |
| Tokenaustausch Workload Identity Federation (OIDC, SPIFFE) | auf der Leitseite nicht angegeben | gemäss Referenz [Q11] | – | – | – | nein im MVP | [Q11] |

Optionale Kopfzeilen der Anfrage [Q2]:

| Kopfzeile | Bedeutung laut Anbieter | Nutzung im Gateway |
|---|---|---|
| `OpenAI-Organization` | wählt die Organisation, der die Nutzung zugerechnet wird | nur aus `provider_configs`, nie vom Client |
| `OpenAI-Project` | wählt das Projekt, dem die Nutzung zugerechnet wird | nur aus `provider_configs`, nie vom Client |
| `X-Client-Request-Id` | eigene Korrelationskennung, ASCII, höchstens 512 Zeichen, sonst Status 400; wird nicht automatisch gesetzt | offen (OP-OAI-04 der Adapter-Spezifikation) |

Antwortkopfzeilen [Q2]: `x-request-id` (Kennung für Supportfälle; der Anbieter empfiehlt, sie zu protokollieren), `openai-version` (REST-Version, derzeit `2020-10-01`), `openai-processing-ms`. Ob `x-request-id` als Audit-Metadatum gespeichert wird, ist offen (OP-OAI-05 der Adapter-Spezifikation).

### 2.2 Regionalhosts

Projekte mit Datenstandort nutzen einen Regionalhost [Q6]. Auszug der für Schweizer Kundschaft relevanten Einträge:

| Region | Host | Regionale Speicherung | Regionale Verarbeitung | Zugang |
|---|---|---|---|---|
| Global (Standard) | `api.openai.com` | nein | nein | Standard |
| Europa (EWR und Schweiz) | `eu.api.openai.com` | ja | ja | für berechtigte Organisationen; Berechtigung über den Vertrieb |
| USA | `us.api.openai.com` | ja | ja | für berechtigte Organisationen; Berechtigung über den Vertrieb |

Weitere Regionalhosts (`au.`, `ca.`, `jp.`, `in.`, `sg.`, `kr.`, `gb.`, `ae.`) sind in [Q6] gelistet; sie sind für das MVP nicht vorgesehen.

Fakten zur Bindung [Q6]:

1. Die Region wird beim Anlegen eines Projekts gewählt und ist danach nicht änderbar.
2. Bei einem regional gebundenen Projekt wird dessen Schlüssel mit dem Regionalhost verwendet; für eine Anfrage an ein EU-Projekt braucht es einen Schlüssel aus diesem EU-Projekt. Ausnahme: Ein globales Projekt kann bei der Erstellung «per-request data residency» aktivieren; dann gehen einzelne Anfragen mit dem Schlüssel dieses globalen Projekts an den Regionalhost. Für das Gateway gilt trotzdem E3: Der Host steht fest in der Route.
3. Chat Completions wird in der EU regional verarbeitet. `store=true` ist für Chat Completions ausserhalb der USA nicht zulässig.
4. Der Datenstandort erfasst nur Kundeninhalte, keine Systemdaten. Rechtliche Würdigung im Datenschutz-Faktenblatt; rechtliche Prüfung erforderlich.
5. Was geschieht, wenn eine Anfrage für ein regional gebundenes Projekt an `api.openai.com` geht, beschreibt [Q6] nicht (Vertragstest, OP-OAI-07 der Adapter-Spezifikation).

### 2.3 Abgeleitete Egress-Allowlist

| Nr. | Regel |
|---|---|
| E1 | Je `provider_configs`-Eintrag genau ein Host: `api.openai.com` oder `eu.api.openai.com` (weitere Regionalhosts nur per Änderung der Allowlist mit Review). Port 443, Schema `https`. |
| E2 | Pfad im Code fest: `/v1/chat/completions`. `/v1/responses` und alle Verwaltungspfade sind für den Datenebenen-Adapter gesperrt. |
| E3 | Kein automatischer Wechsel zwischen globalem Host und Regionalhost (§02 Schritt 6 «kein automatischer Regionswechsel»). |
| E4 | Keine Redirects, keine Proxy-Einstellungen aus Umgebungsvariablen (Regeln R2, R3 der Adapter-Spezifikation). |
| E5 | Netzwerkregel auf Ebene Infrastruktur: ausgehend nur TCP 443 zu den in E1 freigegebenen Namen; DNS-Auflösung über den betrieblichen Resolver. Feste IP-Adressen veröffentlicht der Anbieter in den abgerufenen Quellen nicht; eine IP-basierte Allowlist ist daher nicht belegbar: UNVERIFIZIERT (Modellwissen), ob der Anbieter IP-Bereiche publiziert. |
| E6 | Workload Identity Federation (Abschnitt 3.4) braucht zusätzliche Hosts für den Tokenaustausch. Belegt ist nur der X.509-Host `mtls.auth.openai.com` [Q12]; die Hosts für OIDC und SPIFFE sind nicht belegt. Alle bleiben ausserhalb der Allowlist, bis ein ADR die Methode freigibt. |

Für das Demo D1 (Charter §13) gilt: Standard ist der Demo-Anbieter ohne Netzwerk. Die Allowlist E1 wird erst wirksam, wenn ein Kunde einen eigenen Schlüssel hinterlegt.

## 3. Schlüssel und Authentisierung

### 3.1 Verfahren

Die API nutzt HTTP-Bearer-Authentisierung: `Authorization: Bearer <Schlüssel oder Zugriffstoken>` [Q2]. Zulässig sind Standard-API-Schlüssel, Admin-API-Schlüssel (nur für Verwaltungsendpunkte) und kurzlebige Zugriffstoken aus Workload Identity Federation [Q2]. Der Widerruf eines Schlüssels wirkt laut Anbieter «within a few seconds» [Q2].

### 3.2 Schlüsselarten und Geltungsbereich

| Art | Geltungsbereich | Vorgesehener Zweck laut Anbieter | Eignung für das Gateway | Beleg |
|---|---|---|---|---|
| Projekt-Schlüssel eines Benutzers | ein Projekt; handelt mit den Rechten seines Besitzers | eigene Entwicklung | nein: an eine Person gebunden, nicht als dauerhafte Identität einer Anwendung gedacht | [Q7] |
| Schlüssel eines Dienstkontos (Service Account) | ein Projekt; Dienstkonto gehört zum Projekt | eingesetzte Anwendungen, geplante Jobs, CI | ja, empfohlen | [Q7], [Q8] |
| Admin-API-Schlüssel | Organisation | Verwaltung über die Admin-API | nein, nie im Gateway hinterlegen | [Q2], [Q7] |
| Zugriffstoken aus Workload Identity Federation | zugeordnetes Prinzipal | Aufruf ohne gespeicherten Langzeitschlüssel | später prüfen (OP-OAI-F03) | [Q2], [Q11] |
| Älterer Benutzerschlüssel («legacy user API key») | in [Q2] nur erwähnt | – | nein | [Q2] |

Berechtigungsstufen eines Schlüssels [Q9]: «All» (Standard, volle Rechte), «Restricted» (gewählte Bereiche je Ressource oder Endpunkt), «Read only». Bereiche können Rechte nur einschränken, nie über die Rechte des Besitzers hinaus erweitern [Q7].

Weitere Steuerungen in der Anbieterkonsole: Projekte begrenzen die nutzbaren Modelle («Model usage») und haben eigene Rate- und Ausgabenlimits, optional mit harter Grenze [Q9]. Administratoren können die erlaubten Schlüsselarten einschränken, zum Beispiel nur Dienstkonto-Schlüssel; das gilt nur für neu erstellte Schlüssel [Q3].

**Format:** Schlüssel beginnen mit einem kurzen Anbieterpräfix, gefolgt von einer Typkennung und einer langen Zufallsfolge (Darstellung hier nur als `<präfix>…`). Die genauen Präfixe sind in den abgerufenen Quellen nicht dokumentiert: UNVERIFIZIERT (Modellwissen). Für den Secret-Scanner (§03 Detektion) sind die Präfixe aus einer belegten Quelle nachzutragen (OP-OAI-F05).

### 3.3 Rotation, Widerruf, Ablage

| Nr. | Regel für das Gateway | Grundlage |
|---|---|---|
| K1 | Pro Kunde und Region ein eigenes Projekt beim Anbieter, darin ein Dienstkonto mit eigenem Schlüssel. Staging und Produktion in getrennten Projekten. | [Q3], [Q7]; §08 Environments |
| K2 | Berechtigungsstufe «Restricted» mit dem kleinsten Bereich, der `POST /v1/chat/completions` erlaubt. Welche Bereichsnamen genau nötig sind und ob [Q9] die Stufen auch für Dienstkonto-Schlüssel vorsieht: UNVERIFIZIERT (Modellwissen), im Vertragstest bestätigen. | [Q9]; §04 Least Privilege |
| K3 | Im Projekt nur die freigegebenen Modelle zulassen («Model usage») und eine harte Ausgabengrenze setzen (die Durchsetzung ist laut Anbieter nicht sofort wirksam; wo verfügbar zusätzlich eine Monatsgrenze je Schlüssel, Ablehnung mit Status 429). Doppelte Sicherung zur Modell-Allowlist des Gateways. | [Q9]; §04 DoS/Kosten |
| K4 | Ablaufdatum bei jedem Schlüssel setzen; der Anbieter empfiehlt dies ausdrücklich. Höchstlebensdauer auf Organisations- oder Projektebene erzwingen, falls verfügbar. | [Q3] |
| K5 | Rotation in vier Schritten: Ersatzschlüssel ausstellen, im Secret Store hinterlegen und Route umstellen, Verbindungstest mit synthetischem Text, alten Schlüssel widerrufen. Die Identität des Dienstkontos bleibt dabei gleich. | [Q7]; §04 Secret Exposure, T12 |
| K6 | Widerruf sofort bei Verdacht, beim Offboarding eines Kunden und bei Stilllegung einer Route. Der Anbieter nennt eine Wirkung innert weniger Sekunden; das Gateway sperrt die Route zusätzlich lokal, ohne darauf zu warten. | [Q2]; §04 Incident Response |
| K7 | Ablage nur im Secret Store, referenziert über `provider_configs.secret_ref`; schreibbar, nie wieder lesbar über die Control Plane. Der Anbieter zeigt den vollen Wert nur bei der Erstellung. | [Q7]; §05, §06 Control Plane |
| K8 | Schlüssel nie in Logs, Fehlertexten, Images, Browser-Code oder Antworten. | [Q7]; Leitplanke 3 |
| K9 | Kein Admin-API-Schlüssel im Gateway. Rotation erfolgt durch eine berechtigte Person in der Anbieterkonsole oder über ein getrenntes Werkzeug ausserhalb der Datenebene. | [Q7]; §04 Rollen |

Im Demo D1 erfasst der Demo-Administrator den Schlüssel des Kunden über die Oberfläche «Anbieter verbinden»; K7 und K8 gelten unverändert.

### 3.4 Workload Identity Federation

Eine Workload legt eine Identität ihres eigenen Anbieters vor (OIDC-JWT, SPIFFE JWT-SVID oder X.509-Zertifikat) und erhält ein kurzlebiges Zugriffstoken; ein Erneuerungstoken gibt es nicht [Q11], [Q12]. Beim X.509-Verfahren beträgt die Lebensdauer höchstens eine Stunde, und der Anbieter prüft keine Sperrlisten (CRL/OCSP) [Q12]. Das passt zu §04 «kurzlebige Credentials», setzt aber eine Identität beim Hoster des Gateways voraus. Die Leitseite nennt Endpunkt und Hosts des Tokenaustauschs nicht [Q11]; für X.509 dokumentiert [Q12] `POST https://mtls.auth.openai.com/oauth/token`. Bewertung: nicht im MVP, Prüfung nach Hosting-Entscheid (ADR-004, ADR-007).

## 4. Versionierung und Abkündigung

| Thema | Fakt | Beleg |
|---|---|---|
| REST-Version | Hauptversion im Pfad, derzeit `v1`. Antwortkopfzeile `openai-version`, derzeit `2020-10-01`. Keine Versionskopfzeile in der Anfrage. | [Q2] |
| Stabilität | Der Anbieter vermeidet Breaking Changes innerhalb einer Hauptversion «whenever reasonably possible». Die Zusage umfasst REST-API, eigene Client-Bibliotheken (SemVer) und Modellfamilien. | [Q2] |
| Modellverhalten | «Model prompting behavior between snapshots is subject to change.» Empfehlung des Anbieters: fixierte Modellversionen und eigene Evaluationen. | [Q2] |
| Lebenszyklus | Modelle sind Active, Deprecated oder Shutdown. Ein abgekündigtes Modell funktioniert bis zum Abschaltdatum. | [Q13] |
| Fristen | Allgemein verfügbare Modelle mindestens 6 Monate Vorlauf; spezialisierte Varianten und Bildmodelle mindestens 3 Monate; Vorschaumodelle (Name enthält `preview`) teils deutlich kürzer, etwa 2 Wochen. | [Q13] |
| Benachrichtigung | Betroffene Kunden per E-Mail und in der Dokumentation. | [Q13] |
| Endpunkte | Abkündigungen betreffen auch Endpunkte: Assistants API abgeschaltet am 26.08.2026 (Ersatz Responses und Conversations API). Für Chat Completions ist keine Abkündigung gelistet. | [Q13] |
| Beispiel anstehend | `gpt-4o` (inkl. Snapshots `2024-08-06`, `2024-11-20`), `gpt-4o-mini`, `gpt-4.1` (inkl. `gpt-4.1-2025-04-14`) und `gpt-4.1-mini`: Abschaltung 14.01.2027, genannter Ersatz `gpt-6-luna`. | [Q13] |

Folgerungen:

1. Die Pfadversion `v1` ändert sich selten; Verhaltensänderungen kommen über Modellwechsel. Die Versionierung des Gateways setzt deshalb bei der Modellkennung an, nicht bei der API-Version.
2. Die Mindestfrist von 6 Monaten erlaubt einen geplanten Routenwechsel mit Neufreigabe. Vorschaumodelle werden nicht als Route freigegeben (Regel M3).
3. Abkündigungen werden betrieblich beobachtet (Seite [Q13] und E-Mail an das Anbieterkonto); ein Runbook-Eintrag ist nötig (OP-OAI-F02).

## 5. Modellfamilien

### 5.1 Übersicht (Auszug, Textmodelle)

Werte aus den Modellseiten [Q14] bis [Q20]. «Gepinnt» heisst: eine datierte Snapshot-Kennung ist dokumentiert. Fehlt sie, ist die Kennung laut Modellseite zugleich der einzige Snapshot; ob sich das Modell dahinter ändern kann, ist nicht belegt.

| Modell | Kennung(en) | Gepinnte Kennung | Gleitend | Kontext | Max. Eingabe | Max. Ausgabe | Chat Completions | Hinweis | Beleg |
|---|---|---|---|---|---|---|---|---|---|
| GPT-6.3 Astra | `gpt-6.3-astra` | keine datierte Kennung gelistet | nein (laut Seite) | 1'050'000 | 922'000 | 128'000 | ja | auf der Seite `chat-latest` als Wahl für den Produktiveinsatz genannt; Denk-Tokens | [Q14], [Q19] |
| GPT-6.2 Sol | `gpt-6.2-sol` | keine datierte Kennung gelistet | nein | 1'050'000 | 922'000 | 128'000 | ja | `reasoning_effort: none` wird abgelehnt | [Q15] |
| GPT-6 Luna | `gpt-6-luna` | Kennung = einziger Snapshot | nein | 1'050'000 | 922'000 | 128'000 | ja | Tool-Aufrufe in Chat Completions nur mit `reasoning_effort: none`; einziges Modell mit regionaler Verarbeitung in AU/JP/IN | [Q16], [Q6] |
| GPT-5.6 Sol | `gpt-5.6-sol` | keine datierte Kennung gelistet | Alias `gpt-5.6` zeigt darauf | 1'050'000 | 922'000 | 128'000 | ja | – | [Q17] |
| GPT-5.5 | `gpt-5.5` | `gpt-5.5-2026-04-23` | `gpt-5.5` (Standard-Snapshot) | 1'050'000 | nicht separat angegeben | 128'000 | ja | – | [Q18] |
| GPT-5.4 | `gpt-5.4` | `gpt-5.4-2026-03-05` | `gpt-5.4` (Standard-Snapshot) | 1'050'000 | nicht angegeben | 128'000 | ja | – | [Q20] |
| GPT-4.1 | `gpt-4.1` | `gpt-4.1-2025-04-14` | `gpt-4.1` | 1'047'576 | nicht angegeben | 32'768 | ja | abgekündigt, Abschaltung 14.01.2027, Ersatz `gpt-6-luna` | [Q21], [Q13] |
| Chat-Alias | `chat-latest` | keine | ja: «underlying model snapshot will be regularly updated» | 400'000 | 272'000 | 128'000 | ja | Anbieter rät für Produktion ab | [Q19] |
| GPT-4o | `gpt-4o`, `gpt-4o-mini` | datierte Snapshots vorhanden | ja | nicht abgerufen | – | – | – | abgekündigt, Abschaltung 14.01.2027, Ersatz `gpt-6-luna` | [Q13] |

Weitere Kennungen der Familien GPT-6.x (`gpt-6.2-astra`, `gpt-6.1-terra`, `gpt-6.1-sol`, `gpt-6-astra`, `gpt-6-sol`) und GPT-5.x stehen in der Gesamtliste [Q22]; ihre Detailwerte wurden nicht einzeln abgerufen. Die o-Serie, GPT-5.0 und alle `*-chat-latest`-Varianten der Familie 5.x sind laut [Q22] abgeschaltet. Offene Gewichtsmodelle (`gpt-oss-120b`, `gpt-oss-20b`) laufen nicht über diesen Adapter, sondern über den generischen OpenAI-kompatiblen Adapter.

Beobachtung: Die neueren Familien (GPT-6.x, GPT-5.6) listen keine datierten Snapshots mehr, während ältere (GPT-5.4, GPT-5.5, GPT-4.1) sie führen. Ob eine undatierte Kennung wie `gpt-6.3-astra` über ihre Lebensdauer unverändert bleibt, sagt die Dokumentation nicht ausdrücklich: UNVERIFIZIERT (Modellwissen). Siehe OP-OAI-F01.

### 5.2 Folgerungen für Kontext- und Ausgabegrenzen

1. Die Startlimits des Gateways (§06: `max_tokens` ≤ 2048, Payload ≤ 64 KiB) liegen weit unter den Anbietergrenzen. Engpass ist das Gateway, nicht der Anbieter.
2. Alle gelisteten GPT-6.x- und GPT-5.x-Modelle nutzen Denk-Tokens; diese zählen zu `max_completion_tokens` (R10, OP-OAI-02 der Adapter-Spezifikation).

### 5.3 Regeln für Modellrouten

| Nr. | Regel |
|---|---|
| M1 | Empfehlung: `model_routes.model_id` enthält nur gepinnte Kennungen. Gepinnt ist eine datierte Snapshot-Kennung, oder, wo keine existiert, eine Kennung, die die Modellseite als einzigen Snapshot führt. |
| M2 | Gleitende Kennungen sind als `model_id` verboten: `chat-latest`, alle `*-latest`, Familienaliase wie `gpt-5.6` und Standard-Snapshot-Namen wie `gpt-5.5`, wenn ein datierter Snapshot existiert. |
| M3 | Keine Vorschaumodelle (`preview` im Namen) und keine abgekündigten Modelle als neue Route. |
| M4 | Kunden sehen nur Gateway-Aliase (`approved-general`); der Alias ist der stabile Vertrag, die Anbieterkennung bleibt intern (§06 `GET /v1/models`). |
| M5 | Ein Wechsel der `model_id` hinter einem Alias ist eine neue, freigegebene Routenversion mit Verbindungstest und Audit-Eintrag, nie eine automatische Umstellung. |
| M6 | Beim Start prüft der Adapter die Kennung nur gegen die eigene Konfiguration, nicht gegen `GET /v1/models` des Anbieters (kein zusätzlicher Egress-Pfad im MVP). |
| M7 | Die Modellfreigabe im Anbieterprojekt (K3) wird mit der Routenliste abgeglichen; Abweichung blockiert die Route. |

## 6. Chat Completions, Responses und alternative API-Formen

### 6.1 Unterschiede

| Kriterium | Chat Completions | Responses | Beleg |
|---|---|---|---|
| Status | «remains supported», keine Abkündigung gelistet | «recommended for all new projects» | [Q4], [Q13] |
| Zustand | Aufrufer sendet den ganzen Verlauf | Verkettung über gespeicherte Antworten möglich | [Q4] |
| Speicherung | «stored by default for new accounts»; mit `store: false` abschaltbar | «stored by default»; mit `store: false` abschaltbar | [Q4] |
| Gehostete Werkzeuge | nicht nativ nutzbar | Websuche, Dateisuche, Code Interpreter, entfernte MCP-Server | [Q4] |
| Modellabhängigkeit | einzelne neue Modelle unterstützen Tool-Aufrufe nur in Responses | volle Funktion | [Q4], [Q16] |
| Ausgabeform | `choices[].message` | Liste typisierter Elemente | [Q1], [Q5] |

### 6.2 Alternative API-Formen bei OpenAI

| Form | Beschreibung | Einschränkung für das Gateway | Bewertung |
|---|---|---|---|
| Chat Completions | De-facto-Referenz der «OpenAI-kompatiblen» Schnittstellen anderer Anbieter; entspricht dem kanonischen Gateway-Modell (§06) | keine Werkzeuge, kein Streaming nötig | gewählt |
| Responses | neuere, zustandsfähige Schnittstelle | Speicherstandard an, mehr Elementtypen, gehostete Werkzeuge; grössere Prüffläche | später als zweiter Adapter (OP-OAI-01 der Adapter-Spezifikation) |
| Batch (`POST /v1/batches`; auf Modellseiten als `v1/batch` geführt) | asynchrone Stapelverarbeitung mit Zeitfenster `24h` [Q23], von den genannten Modellen unterstützt [Q14] | Ergebnisse liegen zeitversetzt beim Anbieter bereit; widerspricht dem synchronen Lifecycle (§02 Schritt 7) | nicht im MVP |
| Realtime | Sprach- und Echtzeitverbindungen | Streaming, Audio | ausgeschlossen (§06) |
| Azure OpenAI | gleiche Modelle über einen anderen Anbieter mit eigener Vertragsbasis | eigener Adapter und eigenes Faktenblatt | nicht im Demo D1 |

### 6.3 Empfehlung (Entscheidungsvorlage)

| Option | Vorteil | Nachteil |
|---|---|---|
| A: nativer Adapter `openai` auf `/v1/chat/completions` | feste Hosts und Pfade, gezielte Regeln (`store: false`, `max_completion_tokens`, `developer`-Rolle), eigene Fehlerabbildung | eigener Code je Anbieter |
| B: generischer OpenAI-kompatibler Adapter mit Profil «openai» | ein Codepfad für viele Anbieter | Anbieterbesonderheiten (Speicherstandard, Denk-Tokens, Regionalhost) nur über Profilschalter; Risiko unbemerkter Abweichungen |
| C: Responses API | Anbieterempfehlung, künftige Funktionen | Speicherung standardmässig an, mehr Antworttypen, kein Nutzen ohne Werkzeuge |

Empfehlung: Option A. Bei OpenAI ist die native Schnittstelle zugleich das Original der Kompatibilitätsschicht; der Unterschied zu B liegt nur in der Anbieterlogik. Option A ist mit der Adapter-Spezifikation und Arbeitshypothese H7 konsistent. Option C erst nach einer Abkündigung von Chat Completions oder wenn ein freigegebenes Modell dort keine Textgenerierung mehr anbietet.

## 7. Annahmen

| ID | Inhalt |
|---|---|
| A-F1 | Für Schweizer Kundschaft ist `eu.api.openai.com` der bevorzugte Host, sofern die Organisation dafür berechtigt ist; sonst `api.openai.com` mit ausgewiesener Verarbeitung ausserhalb der Region. Rechtliche Prüfung erforderlich. |
| A-F2 | Das Gateway nutzt BYOK: Projekt und Dienstkonto gehören dem Kunden (§01 Kommerzielle Hypothese «BYOK»). |
| A-F3 | Die Modellseiten geben den Stand am Abrufdatum wieder; Werte ändern sich ohne Versionshinweis. Vor jeder Routenfreigabe neu prüfen. |

## 8. Quellen

Alle abgerufen am 15.12.2026.

| Kürzel | URL | Verwendet für |
|---|---|---|
| Q1 | https://developers.openai.com/api/reference/resources/chat | Pfad, Felder Chat Completions (über Adapter-Spezifikation) |
| Q2 | https://developers.openai.com/api/reference/overview | Bearer, Schlüssel- und Tokenarten, Widerruf, Kopfzeilen, `openai-version`, Stabilität, Snapshots |
| Q3 | https://developers.openai.com/api/docs/guides/production-best-practices | Ablaufdatum, Höchstlebensdauer, Einschränkung der Schlüsselarten, getrennte Projekte |
| Q4 | https://developers.openai.com/api/docs/guides/migrate-to-responses | Status Chat Completions, Speicherstandard, Werkzeuge |
| Q5 | https://developers.openai.com/api/reference/resources/responses | Ausgabeform Responses (über Adapter-Spezifikation) |
| Q6 | https://developers.openai.com/api/docs/guides/data-residency | Regionalhosts, Projektbindung, `store`-Einschränkung |
| Q7 | https://developers.openai.com/api/docs/guides/api-keys | Schlüsselarten, Rotation, Widerruf, Ablage |
| Q8 | https://developers.openai.com/api/docs/guides/terraform/service-accounts | Dienstkonten (nur Suchtreffer, Seite nicht einzeln abgerufen) |
| Q9 | https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform | Berechtigungsstufen, Modellfreigabe je Projekt, Limits |
| Q10 | https://developers.openai.com/api/reference/python/resources/admin | Admin-API (nur Suchtreffer) |
| Q11 | https://developers.openai.com/api/docs/guides/workload-identity-federation | Workload Identity Federation |
| Q12 | https://developers.openai.com/api/docs/guides/workload-identity-federation/x509 | Tokenlebensdauer, keine CRL/OCSP-Prüfung, Host und Pfad des X.509-Tokenaustauschs |
| Q13 | https://developers.openai.com/api/docs/deprecations | Abkündigungspraxis und -liste |
| Q14 | https://developers.openai.com/api/docs/models/gpt-6.3-astra | Modellwerte |
| Q15 | https://developers.openai.com/api/docs/models/gpt-6.2-sol | Modellwerte |
| Q16 | https://developers.openai.com/api/docs/models/gpt-6-luna | Modellwerte, Snapshot-Erläuterung |
| Q17 | https://developers.openai.com/api/docs/models/gpt-5.6-sol | Modellwerte, Alias `gpt-5.6` |
| Q18 | https://developers.openai.com/api/docs/models/gpt-5.5 | Modellwerte, datierter Snapshot |
| Q19 | https://developers.openai.com/api/docs/models/chat-latest | gleitender Alias, Produktionsempfehlung |
| Q20 | https://developers.openai.com/api/docs/models/gpt-5.4 | Modellwerte, datierter Snapshot |
| Q21 | https://developers.openai.com/api/docs/models/gpt-4.1 | Modellwerte, Abkündigung |
| Q22 | https://developers.openai.com/api/docs/models/all | Gesamtliste, Status |
| Q23 | https://developers.openai.com/api/reference/resources/batches | Pfad und Zeitfenster der Batch-API |

Die Werte wurden über ein Abrufwerkzeug mit Zusammenfassung gelesen, nicht gegen die Live-API geprüft (kein Schlüssel in der Konzeptionsphase). Aussagen zu Regionen und Speicherung sind technischer Sachstand, keine rechtliche Würdigung: rechtliche Prüfung erforderlich.

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-OAI-F01 | Neuere Modelle (GPT-6.x, GPT-5.6) haben keine datierten Snapshots. Ist die undatierte Kennung stabil? | (a) Als gepinnt behandeln, wenn die Modellseite sie als einzigen Snapshot führt (M1). (b) Nur Modelle mit datiertem Snapshot freigeben. | (a), mit Vertragstest bei jeder Freigabe und Beobachtung der Modellseite; Rückfrage beim Anbieter-Support. |
| OP-OAI-F02 | Wer beobachtet Abkündigungen? | (a) Runbook mit monatlicher Prüfung von [Q13]. (b) zusätzlich E-Mail-Verteiler des Anbieterkontos. | (a) und (b); Runbook-Eintrag «Modellroute ersetzen». |
| OP-OAI-F03 | Workload Identity Federation statt Langzeitschlüssel? | (a) Nein im MVP. (b) Nach Hosting-Entscheid prüfen. | (a) jetzt, (b) mit ADR-004/ADR-007. |
| OP-OAI-F04 | `GET /v1/models` des Anbieters für den Verbindungstest nutzen? | (a) Nein, nur synthetischer Chat-Aufruf. (b) Zusätzlicher Pfad in der Allowlist. | (a), hält die Allowlist bei einem Pfad. |
| OP-OAI-F05 | Schlüsselpräfixe für den Secret-Scanner belegen. | Offizielle Quelle oder Secret-Scanning-Partnerdokumentation suchen. | Vor PRIV-01 nachtragen; bis dahin generische Entropieregel. |
| OP-OAI-F06 | Genaue Bereiche für einen «Restricted»-Schlüssel (K2). | Im Vertragstest ermitteln. | Teil der Abnahme ROUTE-01. |
