# API-Faktenblatt Google Gemini: Endpunkte, Schlüssel, Versionierung, Modellfamilien

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Request Lifecycle (Schritt 6), §04 SSRF / Exfiltration und Secret Exposure, §04 Auth und Schlüssel, §07 Model Routes, §09 Vor Providerfreigabe dokumentieren, §11 ROUTE-01; Charter §9, §13 (D1-07)

Rolle: Integrationsarchitekt für KI-Anbieter-APIs. Abrufdatum aller Quellen: 15.12.2026 (Europe/Zurich). Quellenkürzel `[Qn]` siehe Abschnitt 9. Die früheren Dokumentations-URLs unter `ai.google.dev/gemini-api/docs/…` leiten seit dem Abruf per HTTP 301 auf `aistudio.google.com/docs/…` um; zitiert werden die Zieladressen.

## 1. Zweck und Abgrenzung

Dieses Faktenblatt hält überprüfbare Fakten zur Gemini API fest, die der Gemini-Adapter (D1-07, ROUTE-01) und die Verwaltung der Modellrouten (§07) brauchen. Es entscheidet nichts endgültig; Empfehlungen sind als solche gekennzeichnet.

| Im Dokument | Nicht im Dokument (Verweis) |
|---|---|
| Hosts, Pfade, Kopfzeilen, Versionsmechanismus, Egress-Allowlist | Fehlerformate, Statuscodes, Rate-Limits, Zeitlimits, Wiederholungen: `docs/providers/google-gemini/fehler-limits-wiederholungen.md` (separates Arbeitspaket) |
| Schlüsselarten, Geltungsbereich, Rotation, Widerruf, Ablage | Datenverwendung, Aufbewahrung, Training, Regionen, Vertragsgrundlagen: `docs/providers/google-gemini/datenschutz-faktenblatt.md` (separates Arbeitspaket) |
| Modellfamilien, Kennungen, Aliasverhalten, Abkündigung | Feldabbildung kanonisches Modell ↔ Gemini: `docs/providers/google-gemini/adapter-spezifikation.md` (separates Arbeitspaket) |
| API-Formen (generateContent, Interactions, OpenAI-kompatibel) mit Empfehlung | Kanonisches Modell und Port: `docs/design/providers/kanonisches-anfrage-und-antwortmodell.md`, `docs/design/providers/port-provider-adapter-und-fehlerklassen.md` |

Zwei Google-Produkte werden ausdrücklich getrennt:

| Merkmal | Gemini API (Gemini Developer API, Google AI Studio) | Vertex AI (Google Cloud; in neueren Seiten als «Gemini platform» bzw. «Gemini Enterprise Agent Platform» bezeichnet) |
|---|---|---|
| Host | `generativelanguage.googleapis.com` [Q2][Q4][Q5] | `{service-endpoint}`, z. B. `aiplatform.googleapis.com` für den OpenAI-kompatiblen Pfad [Q10][Q11] |
| Authentisierung | API-Schlüssel (`x-goog-api-key`) [Q3][Q5] | Google-Cloud-Dienstkonten [Q9]; IAM-Berechtigung `aiplatform.endpoints.predict` auf der Modellressource [Q11] |
| Pfadform | `/v1beta/models/{model}:generateContent` [Q5] | `/v1/projects/{project}/locations/{location}/publishers/*/models/*:generateContent` [Q11] |
| Standort | Client ohne Projekt und Standort [Q9]; Regionen nicht in der API wählbar (siehe Datenschutz-Faktenblatt) | Projekt-ID und Standort (`global` oder Region, z. B. `us-central1`) im Pfad [Q9][Q10] |
| Empfehlung des Anbieters | «Most developers should use the Gemini Developer API unless there is a need for specific enterprise controls.» [Q9] | für «enterprise controls» [Q9] |
| Status im Gateway | D1-07: Adapter `google_gemini` | nicht in D1 (Charter §13: «Azure, Bedrock, Vertex … spätere Releases») |

Die Umbenennung von Vertex AI ist aus URL-Pfaden und Seitentiteln abgeleitet, nicht ausdrücklich angekündigt gefunden: **UNVERIFIZIERT (Ableitung aus Dokumentations-URLs)**.

## 2. Endpunkte

### 2.1 Endpunkttabelle (Gemini API)

| Nr. | Zweck | Host | Pfad | Methode | Pflichtkopfzeilen | API-Version | Beleg |
|---|---|---|---|---|---|---|---|
| E1 | Text erzeugen, nicht streamend (nativ) | `generativelanguage.googleapis.com` | `/v1beta/models/{model}:generateContent` | POST | `x-goog-api-key: <Schlüssel>`, `Content-Type: application/json` | Pfadsegment `v1beta` | [Q5]; Kopfzeile laut REST-Beispiel [Q3] |
| E2 | Text erzeugen, streamend (nativ) | wie E1 | `/v1beta/models/{model}:streamGenerateContent` | POST | wie E1 | Pfadsegment | [Q5]; im Gateway verboten (§06, kein Streaming) |
| E3 | Interactions API (neue Schnittstelle) | wie E1 | `/v1beta/interactions` (`interactions.create`) | POST | wie E1 | Pfadsegment; laut [Q2] Kernfunktionen auf `v1` GA | [Q2][Q7] |
| E4 | OpenAI-kompatibel, Chat Completions | wie E1 | `/v1beta/openai/chat/completions` | POST | `Authorization: Bearer <Schlüssel>`, `Content-Type: application/json` | im Basis-Pfad fest `v1beta` | [Q4]; Pfadendung `chat/completions` ergibt sich aus der Basis-URL und dem OpenAI-Client: **UNVERIFIZIERT (Modellwissen)** |
| E5 | Modell abfragen | wie E1 | `/v1beta/models/{model}` | GET | `x-goog-api-key` | Pfadsegment | [Q8] |
| E6 | Modelle auflisten | wie E1 | `/v1beta/models` | GET | `x-goog-api-key` | Pfadsegment | [Q8] |

Fakten zum Versionsmechanismus [Q2]:

1. Die Version ist ein Pfadsegment direkt nach dem Host (`v1`, `v1beta`). Es gibt keine Versions-Kopfzeile.
2. `v1` ist stabil: «Features in the stable version are fully supported over the lifetime of the major version.» Brechende Änderungen erzeugen eine neue Hauptversion; die alte wird nach «a reasonable period» abgekündigt.
3. `v1beta` enthält Funktionen in Entwicklung, die sich ändern können; keine Lebensdauerzusage.
4. Aktuelle SDKs verwenden standardmässig `v1`; die CLI `gemini-api` standardmässig `v1beta`.
5. `v1alpha` wird auf der Versionsseite nicht beschrieben.

Die Referenz für generateContent nennt nur den Pfad mit `v1beta` [Q5]. Ob generateContent für Basismodelle auch unter `v1` erreichbar ist, ist in der abgerufenen Referenz nicht belegt; ein `v1`-Pfad für getunte Modelle stammt nur aus einem Suchergebnis und ist auf der aktuellen Referenz nicht auffindbar. Beides: **UNVERIFIZIERT (Modellwissen)**.

### 2.2 Abgeleitete Egress-Allowlist

| Nr. | Host | Port | Protokoll | Gilt für | Status |
|---|---|---|---|---|---|
| EG-1 | `generativelanguage.googleapis.com` | 443 | HTTPS (TLS 1.2+, bevorzugt 1.3, §04) | E1, E5 (E3, E4 nur nach Entscheid in Abschnitt 6) | D1 |
| EG-2 | `aiplatform.googleapis.com` und regionale Endpunkte | 443 | HTTPS | Vertex AI | nicht D1; regionale Hostform `{region}-aiplatform.googleapis.com` **UNVERIFIZIERT (Modellwissen)** |
| EG-3 | Token-Endpunkt für Dienstkonto-Zugriffstokens | 443 | HTTPS | nur Vertex AI | nicht D1; Host **UNVERIFIZIERT (Modellwissen)** |

Regeln für den Adapter (Umsetzung von §02 Schritt 6 und §04 SSRF):

1. R-EG-1: Der Host ist fest im Code bzw. in der signierten Konfiguration hinterlegt; kein Feld der Clientanfrage und keine Routenkonfiguration kann ihn ändern.
2. R-EG-2: HTTP-Weiterleitungen werden nicht verfolgt (`follow_redirects=False`); eine 3xx-Antwort gilt als Fehler.
3. R-EG-3: Der Pfad wird aus einer festen Vorlage gebaut; `{model}` stammt ausschliesslich aus der freigegebenen Route und wird gegen das Muster `^(?!.*\.\.)[a-z0-9][a-z0-9.\-]{1,62}$` geprüft (Annahme: genügt für alle Kennungen in Abschnitt 4; verhindert `/`, `:` und `..` im Pfad). Geprüft mit `python3` (Modul `re`): `gemini-3.8-flash`, `gemini-2.5-flash-preview-09-2025` angenommen; `a..`, `g/../x`, `models:x` abgelehnt. Ohne die Vorausschau `(?!.*\.\.)` würde `a..` angenommen.
4. R-EG-4: Der Schlüssel wird nie als Query-Parameter gesendet (der Anbieter dokumentiert die Kopfzeile [Q3]; ein Query-Parameter `key=` ist **UNVERIFIZIERT (Modellwissen)** und würde gegen §04 «keine Querystrings» in Logs verstossen).
5. R-EG-5: Die API-Version ist pro Adapterversion fest gepinnt (D1: `v1beta` für E1/E5) und wird nicht zur Laufzeit gewählt.

## 3. Schlüssel

### 3.1 Schlüsselarten

| Art | Eigenschaft | Geltungsbereich | Beleg |
|---|---|---|---|
| Standard-Schlüssel (standard key) | ordnet Anfragen einem Projekt für Abrechnung und Kontingent zu, identifiziert aber nicht den Aufrufer | Google-Cloud-Projekt | [Q3] |
| Autorisierungs-Schlüssel (auth key) | an ein Dienstkonto gebunden; Anfragen laufen unter dessen Identität; standardmässig auf die Generative Language API beschränkt | Google-Cloud-Projekt, Dienstkonto | [Q3] |
| Dienstkonto / OAuth-Zugriffstoken | Vertex AI; Zugriffstoken mit Scope `cloud-platform` als Bearer-Wert im OpenAI-kompatiblen Vertex-Beispiel | Projekt, IAM | [Q9][Q10] |
| Kurzlebige Tokens (ephemeral tokens) | in der Referenz nur für Live-API-Sitzungen (BidiGenerateContent) erwähnt | Sitzung | [Q5]; für das Gateway nicht relevant |

Geltende Regeln und Stichtage [Q3]:

1. Seit 28.05.2026 werden neu in AI Studio erstellte Schlüssel automatisch als Autorisierungs-Schlüssel angelegt.
2. «The Gemini API rejects requests from unrestricted standard keys.» Die Seite nennt dafür kein Datum.
3. Seit 07.05.2026 sperrt die API unbeschränkte Schlüssel, die längere Zeit ruhten.
4. In der Cloud Console erstellte Schlüssel müssen an ein Dienstkonto gebunden werden («Creating a Gemini API key requires binding it to a service account»).

Geltungsbereich: Jeder Schlüssel ist einem Google-Cloud-Projekt zugeordnet («Every Gemini API key is associated with a Google Cloud project»); Abrechnung, Mitwirkende und Berechtigungen hängen am Projekt [Q3]. Rate-Limits gelten pro Projekt, nicht pro Schlüssel; zusätzliche Schlüssel im selben Projekt erhöhen das Kontingent folglich nicht (Ableitung aus [Q12]). Die Stufe (Free, Tier 1 bis 3) hängt am Rechnungskonto [Q12]. Eine Ebene «Organisation» oder «Arbeitsbereich» für Schlüssel wie bei anderen Anbietern ist nicht dokumentiert; die Entsprechung ist das Projekt.

### 3.2 Bezahlte und unbezahlte Nutzung

| Merkmal | Free Tier | Paid Tier | Beleg |
|---|---|---|---|
| Voraussetzung | aktives Projekt oder Testphase | Abrechnung eingerichtet (Prepay-Guthaben oder verknüpftes Rechnungskonto) | [Q12] |
| Inhalte zur Produktverbesserung verwendet | «Content used to improve our products» | «Content not used to improve our products» | [Q13] |
| Modellzugang | eingeschränkt; u. a. Gemini 4 Carbon, Gemini 4 Neon und `gemini-3.1-pro-preview` ohne Free Tier | «Access to Google's most advanced models»; dass alle Modelle enthalten sind, sagt die Seite nicht | [Q13] |
| Aufbewahrung Interactions API (Standard `store`) | 1 Tag | 55 Tage; in AI Studio Löschmarkierung nach 7, 14, 28 oder 55 Tagen einstellbar | [Q7] |

Folgerung (Empfehlung): Das Gateway verbindet nur Schlüssel aus Projekten mit aktiver Abrechnung. Eine technische Prüfung, ob ein Schlüssel zu einem bezahlten Projekt gehört, ist in den abgerufenen Quellen nicht dokumentiert; der Nachweis muss organisatorisch beim Verbinden erfolgen (Bestätigung durch den Kunden). Bewertung der Datenverwendung: siehe Datenschutz-Faktenblatt; rechtliche Prüfung erforderlich.

### 3.3 Format, Rotation, Widerruf, Ablage

| Thema | Fakt / Regel | Beleg |
|---|---|---|
| Format | vom Anbieter nicht beschrieben. Standard-Schlüssel sind nach Modellwissen Google-API-Schlüssel mit festem Präfix (`AIza…`) und fester Länge; Format der Autorisierungs-Schlüssel unbekannt | [Q3]; Präfix **UNVERIFIZIERT (Modellwissen)** |
| Übergabe | Kopfzeile `x-goog-api-key` (nativ), `Authorization: Bearer` (OpenAI-kompatibel) | [Q3][Q4] |
| Beschränkungen | Herkunftsbeschränkung (IP, Website, App); Beschränkung auf die Gemini API | [Q3] |
| Rotation | kein eigener Abschnitt beim Anbieter; aus den Hinweisen zu Migration und Schlüsselleck: neuen Schlüssel erstellen und prüfen, alten erst danach deaktivieren oder löschen («Do not delete the old key until the new key is fully active») | [Q3] |
| Widerruf | Deaktivieren oder Löschen in AI Studio bzw. Cloud Console; Wirkungsdauer bis zur Ablehnung nicht dokumentiert | [Q3]; Wirkungsdauer **UNVERIFIZIERT** |
| Ablage | Anbieter empfiehlt für Produktion einen Secret Store (z. B. Secret Manager), nie in die Versionsverwaltung, Lesen aus Umgebungsvariablen statt Konfigurationsdateien | [Q3] |

Regeln für das Gateway (Bezug §04 Secret Exposure, `docs/design/providers/anbieter-schluesselverwaltung.md`):

1. R-KEY-1: Der Kundenschlüssel liegt verschlüsselt im Secret Store; entschlüsselt wird nur in der Provider-Schicht für genau einen Aufruf nach dem Egress-Gate (S-04 dort).
2. R-KEY-2: Die Formprüfung beim Anlegen prüft nur Länge und erlaubte Zeichen (Annahme: `[A-Za-z0-9_\-]`, 20 bis 200 Zeichen), kein Präfix, weil das Format der Autorisierungs-Schlüssel nicht dokumentiert ist.
3. R-KEY-3: Rotation im Gateway folgt der Anbieterreihenfolge: neue Version `pending` → Verbindungstest → `active`; die alte Version wird erst danach `retired`. Der Widerruf beim Anbieter ist Aufgabe des Kunden; die Oberfläche weist darauf hin.
4. R-KEY-4: Der Schlüssel erscheint nie in Logs, Fehlern, Audit oder URL; Schlüsselformate sind Teil der Secret-Erkennung im Ausgangs- und Antwortpfad (§03).
5. R-KEY-5: Empfehlung an Kunden: eigenes Projekt nur für das Gateway, Autorisierungs-Schlüssel, Beschränkung auf die Gemini API und auf die Egress-IP des Gateways.

## 4. Modellfamilien

### 4.1 Kennungsarten [Q1]

| Art | Beschreibung laut Anbieter | Beispiel | Gepinnt? |
|---|---|---|---|
| Stable | «Points to a specific stable model. Stable models usually don't change.» | `gemini-3.6-flash` | weitgehend; siehe Hinweis Umleitung |
| Preview | produktiv nutzbar, meist kostenpflichtig, engere Limits, Abkündigung mit mindestens zwei Wochen Vorlauf | `gemini-2.5-flash-preview-09-2025` | ja (datiert), aber kurzlebig |
| Latest | «Points to the latest release for a specific model variation»; Wechsel mit zwei Wochen Vorankündigung per E-Mail | `gemini-flash-latest` | nein, gleitend |
| Experimental | nicht für Produktion, strengere Limits, Verfügbarkeit kann sich ändern | – | nein |

Wichtig für das Gateway: Abgekündigte Kennungen werden vom Anbieter teilweise automatisch auf ein anderes Modell umgeleitet («requests auto-route»), z. B. `gemini-2.5-pro` → `gemini-3.8-flash`, `gemini-4-argon` → `gemini-4-carbon` [Q1][Q14]. Damit kann auch eine «stabile» Kennung ohne Zutun des Gateways ein anderes Modell erreichen. Das widerspricht dem Grundsatz «kein stiller Wechsel» (Charter §9) und muss im Adapter erkannt werden (Abschnitt 4.3, R-MOD-4).

### 4.2 Textmodelle (Auswahl für Chat Completions ohne Streaming und Tools)

| Kennung | Art | Kontext (Token) | Ausgabe max. (Token) | Free Tier | Abkündigung | Beleg |
|---|---|---|---|---|---|---|
| `gemini-4-carbon` | Stable | 1'048'576 (gemeinsam für Ein- und Ausgabe) | 65'536 synchron; bis 1'048'576 mit «long decode» | nein | kein Datum angekündigt | [Q1][Q14][Q15] |
| `gemini-4-neon` | Stable | 1'048'576 (gemeinsam) | 65'536 synchron; bis 1'048'576 mit «long decode» | nein | kein Datum | [Q1][Q14][Q16] |
| `gemini-4-hydrogen` | Stable | 1'048'576 (gemeinsam) | 65'536 synchron; bis 1'048'576 mit «long decode» | ja | kein Datum | [Q1][Q14][Q17] |
| `gemini-4-argon` | abgekündigt | – | – | nein | Abschaltung 15.12.2026; Umleitung auf `gemini-4-carbon` | [Q14] |
| `gemini-3.8-flash` | Stable | 1'048'576 Eingabe | 65'536 | ja | kein Datum | [Q14][Q18] |
| `gemini-3.6-flash` | Stable (Vorgängergeneration) | 1'048'576 Eingabe | 65'536 | ja | kein Datum | [Q14][Q19] |
| `gemini-3.5-flash-lite` | Stable | 1'048'576 Eingabe | 65'536 | ja | kein Datum | [Q14][Q20] |
| `gemini-3.1-flash-lite` | Stable | nicht abgerufen | nicht abgerufen | ja | frühestens 07.05.2027; Nachfolger `gemini-3.5-flash-lite` | [Q14] |
| `gemini-3.1-pro-preview` | Preview | nicht abgerufen | nicht abgerufen | nein | kein Datum | [Q14] |
| `gemini-3-flash-preview` | Preview | nicht abgerufen | nicht abgerufen | ja | kein Datum; Nachfolger `gemini-3.6-flash` | [Q14] |
| `gemini-2.5-flash-lite` | Stable | nicht abgerufen | nicht abgerufen | ja | kein Datum; Zugang nur bei früherer 2.5-Nutzung | [Q1][Q14] |
| `gemini-2.5-pro`, `gemini-2.5-flash` | abgekündigt | – | – | – | 01.12.2026; Umleitung auf `gemini-3.8-flash` bzw. `gemini-3.5-flash-lite` | [Q14] |
| `gemini-3.7-flash`, `gemini-3.5-flash` | abgekündigt, nicht mehr in AI Studio | – | – | – | Endpunkt bleibt, Umleitung auf `gemini-3.8-flash` bzw. `gemini-3.6-flash` | [Q14] |

Hinweise:

1. Die Abschaltdaten sind laut Anbieter «the earliest possible dates»; das genaue Datum wird vorab mitgeteilt. Eine feste Vorlaufzeit für Stable-Modelle nennt die Seite nicht [Q14].
2. «Long decode» ist für das Gateway nicht relevant: §06 begrenzt `max_tokens`; der Adapter setzt immer ein explizites Ausgabelimit.
3. Laut OpenAI-Kompatibilitätsseite lässt sich das Denken («reasoning») bei Gemini-3- und Gemini-4-Modellen nicht abschalten [Q4]. Denk-Token fallen damit immer an; ihre Abbildung auf `usage` regelt die Adapter-Spezifikation. Ob dies auch für generateContent gilt: **UNVERIFIZIERT**.
4. Modellkennungen aus Beispielen der Anbieterdokumentation sind teils widersprüchlich (z. B. `gemini-3-pro-image-preview` neben `gemini-3-pro-image`) [Q1][Q4]; massgeblich ist die Antwort von E5/E6 zum Zeitpunkt der Routenfreigabe.
5. Die Modellressource liefert `name`, `baseModelId`, `version`, `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods` [Q8].

### 4.3 Empfehlung für die Modellrouten (§07)

1. R-MOD-1: Im Gateway werden ausschliesslich Stable-Kennungen hinter Gateway-Aliases geführt (z. B. Alias `gemini-schnell` → `gemini-3.8-flash`). Clients sehen nur den Alias (§06 `GET /v1/models`).
2. R-MOD-2: Keine `-latest`-, Preview- oder Experimental-Kennungen in freigegebenen Routen; Ausnahme nur per dokumentiertem Entscheid des Auftraggebers.
3. R-MOD-3: Bei der Routenfreigabe ruft der Verbindungstest E5 auf und speichert `baseModelId`, `version`, `inputTokenLimit`, `outputTokenLimit` als Routenmetadaten (`version` ist laut [Q8] nur die Hauptversionsnummer, z. B. «1.0», und taugt nicht als Pin); das Gateway-Limit für `max_tokens` liegt höchstens beim gemeldeten `outputTokenLimit`.
4. R-MOD-4: Gegen stille Umleitung: Der Adapter vergleicht die vom Anbieter gemeldete Modellversion der Antwort (generateContent-Antwortfeld `modelVersion`, «The model version used to generate the response» [Q5]) mit der erwarteten Kennung. Ob `modelVersion` bei einer Umleitung das Zielmodell nennt, ist nicht dokumentiert: **UNVERIFIZIERT**; vor Umsetzung mit einer umgeleiteten Kennung testen. Abweichung → Antwort nicht freigeben, Fehlerklasse der Adapter-Spezifikation, Alarm. Genaue Regel: Adapter-Spezifikation.
5. R-MOD-5: Modelle mit angekündigtem Abschaltdatum werden nicht neu freigegeben; bestehende Routen zeigen das Datum in der Oberfläche «Modellrouten» und werden vor dem Datum deaktiviert oder per neuer Aktivierung umgestellt (§07 «Rollback als neue Aktivierung» sinngemäss).
6. R-MOD-6: Vorschlag D1-Standardroute: `gemini-3.8-flash` (Stable, Free Tier vorhanden, kein Abschaltdatum). Annahme; Freigabe durch Auftraggeber.

## 5. Kopfzeilen und Payload-Grundsätze (nur Fakten mit Relevanz für die Allowlist)

| Thema | Fakt | Beleg |
|---|---|---|
| Authentisierung nativ | `x-goog-api-key` im REST-Beispiel; «To use the Gemini API, you must authenticate your requests.» | [Q3] |
| Antwortform generateContent | eine vollständige Antwort (`GenerateContentResponse` mit `candidates`, `usageMetadata`, `modelVersion`, `responseId`) | [Q5]; «erst nach Ende der Generierung» **UNVERIFIZIERT (Modellwissen)** |
| Stop-Sequenzen | höchstens 5 | [Q5]; in der abgerufenen Referenz nur im `generationConfig` der Token-Konfiguration für Live-Sitzungen belegt, für generateContent **UNVERIFIZIERT** |
| Ausgabelimit | `maxOutputTokens` («maximum number of tokens to include in a response candidate») | [Q5]; Fundstelle wie Stop-Sequenzen, für generateContent **UNVERIFIZIERT** |
| Systemanweisung | Feld `systemInstruction` neben `contents` | [Q5]; Platz im generateContent-Request **UNVERIFIZIERT (Modellwissen)** |

Weitere Felder und die vollständige Abbildung: Adapter-Spezifikation. Felder, die Werkzeuge, Suche (`tools`, Grounding), Cache (`cachedContent`) oder Dateien aktivieren, sendet der Adapter nie (§06, §04 Excessive Agency).

## 6. API-Formen und Entscheidungsvorlage

### 6.1 Vergleich

| Kriterium | A: generateContent (nativ) | B: Interactions API | C: OpenAI-kompatibel (`/v1beta/openai/`) |
|---|---|---|---|
| Status | «considered legacy», «remains fully supported»; neue Modelle und Funktionen ausserhalb der Kern-Modellfamilie erscheinen auf der Interactions API [Q7] | GA seit Juni 2026, empfohlen für neue Projekte [Q7] | «still in beta» [Q4] |
| Version | `v1beta` laut Referenz [Q5] | `v1` (Kernfunktionen GA) und `v1beta` [Q2] | fest `v1beta` [Q4] |
| Zustand beim Anbieter | zustandslos; Verlauf je Aufruf vollständig | standardmässig gespeichert; `store=false` für zustandslosen Betrieb [Q7] | zustandslos (Chat Completions) **UNVERIFIZIERT (Modellwissen)** |
| Aufbewahrung durch die Schnittstelle | keine Interaction-Speicherung; übrige Aufbewahrung siehe Datenschutz-Faktenblatt | 55 Tage (Paid) bzw. 1 Tag (Free), wenn `store` nicht `false` [Q7] | siehe Datenschutz-Faktenblatt |
| Passung zum kanonischen Modell | Umformung `messages` → `contents`/`systemInstruction` nötig | Umformung nötig; Zustandsfelder müssen verboten werden | nahe 1:1 zum Gateway-Vertrag |
| Dokumentierte Einschränkungen | – | `store=false` verhindert `previous_interaction_id` und Hintergrundausführung [Q7] | Parameter ausserhalb der Liste werden bei Bildern «silently ignored» [Q4]; `reasoning_effort: "none"` nur für 2.5-Modelle [Q4]; `reasoning_effort` und `thinking_level`/`thinking_budget` nicht gleichzeitig [Q4]; Datei-Upload/-Download für Batch nicht unterstützt [Q4]; Beispiele in der Doku inkonsistent [Q4] |
| Prüffläche im Antwortpfad | Gemini-Antwortschema (Kandidaten, Teile) | grösseres Schema (Interaktionsobjekte) | OpenAI-Schema; Wiederverwendung des Prüfcodes aus `eu-und-lokal/openai-kompatibler-adapter-spezifikation.md` |

### 6.2 Empfehlung

| Option | Bewertung |
|---|---|
| **A generateContent nativ (Empfehlung für D1)** | Stabil unterstützt, zustandslos ohne Opt-out-Pflicht, Fehler eines vergessenen `store=false` ausgeschlossen. Nachteil: «legacy»; neue Modelle könnten künftig nur über B erscheinen. |
| B Interactions API mit erzwungenem `store=false` | Ziel für spätere Releases, sobald ein neues Modell nur dort verfügbar ist. Setzt eine harte Regel voraus: `store` immer `false`, `previous_interaction_id` nie gesendet; Test am Fake-Provider. |
| C OpenAI-kompatibel | Für D1 und MVP nicht empfohlen: Beta-Status, fest auf `v1beta`, dokumentiertes stilles Ignorieren von Parametern widerspricht §02 Schritt 2 «Nicht unterstützte Felder ablehnen», §06 «unbekannte Parameter ablehnen» und Regel E5 des kanonischen Modells. Geeignet höchstens als Rückfallebene nach eigenem Entscheid (kein automatischer Fallback, Leitplanke 2). |

Begründung in einem Satz: A minimiert anbieterseitige Speicherung und stilles Verhalten bei vertretbarem Umformungsaufwand; der Wechsel zu B wird als Backlog-Punkt geführt.

## 7. Bezug zu Spezifikation und Tests

| Spezifikation | Umsetzung in diesem Faktenblatt |
|---|---|
| §02 Schritt 6 (fester Endpunkt, Egress nur zu Host/Port) | Abschnitt 2.2, R-EG-1 bis R-EG-5 |
| §04 SSRF / Exfiltration | R-EG-2 (keine Weiterleitungen), R-EG-3 (Pfadvalidierung) |
| §04 Secret Exposure, Auth und Schlüssel | Abschnitt 3, R-KEY-1 bis R-KEY-5 |
| §07 Model Routes (Alias, Limits, Verbindungstest) | Abschnitt 4.3 |
| §09 Vor Providerfreigabe dokumentieren | Abschnitt 3.2 (Verweis Datenschutz-Faktenblatt) |
| T07, T10 (Tests zu ROUTE-01 laut §11) | Testfälle aus R-EG-*, R-MOD-4 in der Adapter-Spezifikation |

## 8. Auswirkungen auf das Backlog

1. D1-07 / ROUTE-01: Gemini-Adapter auf Basis Option A, Host `generativelanguage.googleapis.com:443`, Version `v1beta` gepinnt.
2. ROUTE-01: Verbindungstest ruft E5 auf und speichert Modellmetadaten (R-MOD-3).
3. ROUTE-01: Prüfung der Modellversion in der Antwort (R-MOD-4), Testfall mit Fake-Provider, der eine abweichende Version meldet.
4. UI-01: Abschaltdatum je Route anzeigen (R-MOD-5); Hinweis «Schlüssel aus Projekt mit aktiver Abrechnung verwenden».
5. Neuer Backlog-Punkt nach D1: Bewertung Migration auf Interactions API mit `store=false` (Option B).

## 9. Quellen (Abruf 15.12.2026)

| Kürzel | Titel | URL |
|---|---|---|
| Q1 | Gemini models | https://aistudio.google.com/docs/models |
| Q2 | API versions | https://aistudio.google.com/api-reference/api-versions |
| Q3 | Using Gemini API keys | https://aistudio.google.com/docs/api-key |
| Q4 | OpenAI compatibility | https://aistudio.google.com/docs/openai |
| Q5 | Generate content (API-Referenz) | https://aistudio.google.com/api-reference/generate-content |
| Q6 | entfallen: die frühere Adresse https://ai.google.dev/api/generate-content leitet per HTTP 301 auf Q5 um; Aussagen, die nur aus dem Suchergebnis stammten, sind als unverifiziert markiert | – |
| Q7 | Interactions API | https://aistudio.google.com/docs/interactions |
| Q8 | Models (API-Referenz) | https://aistudio.google.com/api-reference/models |
| Q9 | Migrate to Cloud (Gemini Developer API vs. Gemini platform) | https://aistudio.google.com/docs/migrate-to-cloud |
| Q10 | Vertex AI Gemini model reference | https://docs.cloud.google.com/vertex-ai/generative-ai/docs/model-reference/gemini |
| Q11 | Vertex AI REST: projects.locations.publishers.models.generateContent | https://docs.cloud.google.com/vertex-ai/docs/reference/rest/v1/projects.locations.publishers.models/generateContent |
| Q12 | Rate limits | https://aistudio.google.com/docs/rate-limits |
| Q13 | Pricing (nur Tier-Merkmale, keine Preise übernommen) | https://aistudio.google.com/docs/pricing |
| Q14 | Deprecations | https://aistudio.google.com/docs/deprecations |
| Q15 | Gemini 4 Carbon | https://aistudio.google.com/docs/models/gemini-4-carbon |
| Q16 | Gemini 4 Neon | https://aistudio.google.com/docs/models/gemini-4-neon |
| Q17 | Gemini 4 Hydrogen | https://aistudio.google.com/docs/models/gemini-4-hydrogen |
| Q18 | Gemini 3.8 Flash | https://aistudio.google.com/docs/models/gemini-3.8-flash |
| Q19 | Gemini 3.6 Flash | https://aistudio.google.com/docs/models/gemini-3.6-flash |
| Q20 | Gemini 3.5 Flash-Lite | https://aistudio.google.com/docs/models/gemini-3.5-flash-lite |

Die Seiten wurden mit einem Abrufwerkzeug gelesen, das Inhalte zusammenfasst; wörtliche Zitate sind aus dieser Zusammenfassung übernommen. Vor der Umsetzung sind E1, E5 und das Verhalten von `modelVersion` bei Umleitung gegen die Live-API zu prüfen. Prüfung durch unabhängigen Prüfer am 15.12.2026: zentrale Aussagen zu Q1 bis Q5, Q7 bis Q20 erneut abgerufen und korrigiert, wo nötig.

## 10. Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-G1 | API-Form des Gemini-Adapters | A generateContent; B Interactions mit `store=false`; C OpenAI-kompatibel | A für D1; B als Folgepunkt |
| OP-G2 | generateContent unter `v1` für Basismodelle nicht belegt | `v1beta` pinnen; `v1` nach Prüfung | `v1beta` pinnen, Wechsel per Adapter-Release |
| OP-G3 | Stille Umleitung abgekündigter Kennungen | Versionsprüfung in der Antwort (R-MOD-4); nur organisatorische Überwachung der Abkündigungsseite | beides; Feld `modelVersion` ist belegt [Q5], sein Verhalten bei Umleitung vor Umsetzung testen |
| OP-G4 | Nachweis «bezahltes Projekt» beim Verbinden eines Kundenschlüssels technisch nicht prüfbar | Kundenbestätigung im Dialog; vertragliche Pflicht | beides; rechtliche Prüfung erforderlich |
| OP-G5 | Vertex AI (Hosts, regionale Endpunkte, Token-Endpunkt) | eigenes Faktenblatt vor Aufnahme | eigenes Faktenblatt nach D1 |
| OP-G6 | D1-Standardmodell | `gemini-3.8-flash`; `gemini-4-hydrogen` | `gemini-3.8-flash`, Entscheid Auftraggeber |
