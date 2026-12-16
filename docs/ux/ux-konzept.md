# UX-Konzept und Frontend-Architektur — Webchat und Admin-Oberfläche

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — UX/Frontend-Architekt · Bezug: Master-Spezifikation v0.2

## 1. Zweck, Abgrenzung, Lesehilfe

Dieses Dokument konkretisiert Master v0.2 §07 (UX / UI Requirements) sowie die browserrelevanten Vorgaben aus §03 Output, §04 Auth und Schlüssel und §06 zu einem UX/UI-Konzept und einer Frontend-Architektur für Webchat und Admin-Oberfläche. Es ist Grundlage für das Spec-Ticket UI-01 und für den Frontend-Teil von ADR-009 (Frontend und Web-Session, siehe `docs/architecture/architekturvalidierung.md`, Abschnitt 11).

Abgrenzung: API-Schema und Fehlervertrag gehören dem Track api (`docs/architecture/api-vertrag.md`, `packages/contracts/openapi/gateway-v1.yaml`), Auth-Protokolldetails dem Track sec (`docs/security/threat-model.md`, Abschnitt 9), Versions- und Lizenzprüfung dem Track stack (`docs/architecture/tech-stack-und-lizenzen.md`). Dieses Dokument nennt dort nur die Anforderung aus Sicht des Browsers.

Kennzeichnung: **[S]** Aussage der Spec (Kurzform «§07 User Journey» steht für «Master v0.2 §07 User Journey»), **[V]** Vorschlag dieses Tracks, **[A]** Annahme. Neue IDs: ergänzende Anforderungen `UX-101` ff. (der Katalog Teil B belegt UX-001 bis UX-062), Tests `T-UX-nn`, Lücken `GAP-UX-nn`, Risiken `RISK-UX-nn`, Tickets `UI-02` ff. (UI-01 bleibt das Spec-Ticket und wird zum Epic). ADR-Kandidaten tragen die vorläufige Kennung `ADR-UX-nn`; die endgültige Nummer vergibt der Chefarchitekt. Alle Beispiele sind synthetisch. Rechtliche Aussagen sind technische Entwürfe, keine Rechtsberatung.

## 2. Leitprinzipien

1. **Die UI ist keine Sicherheitsgrenze.** Sie versteckt unzulässige Aktionen, das Backend erzwingt die Rechte (§07 Navigation). Jede Regel dieses Dokuments, die Sicherheit betrifft, hat ein serverseitiges oder automatisiert geprüftes Gegenstück.
2. **Rohtext lebt im Browser nur im Arbeitsspeicher eines Tabs** (§07 User Journey 2). Es gibt genau ein Modul, das Chat-Inhalte hält; alles andere sieht nur Metadaten.
3. **Ehrliche Oberfläche.** Keine Aussage über vollständige Erkennung, Anonymität oder Rechtskonformität (Leitplanken, §12 Definition of Done). Zustände werden nur angezeigt, wenn der Client sie tatsächlich kennt (Abschnitt 4.2).
4. **Kein Umgehungsweg.** Im Zustand «gesperrt» gibt es keine Aktion, die denselben Inhalt ungeprüft sendet (§07 User Journey 3); Simulation, Vorschau und Verbindungstest öffnen keinen Weg zum externen Modell (§03 Policy-Format: «Dry-run nie als externe Bypass-Route»).
5. **Antworten sind nicht vertrauenswürdig** (§04 Prompt Injection: «Output untrusted»). Sie werden als Text dargestellt, nie interpretiert (§03 Output).
6. **Nur die eigene Origin.** Keine externen Skripte, Schriften, Bilder, Analytics, Session-Replay oder Crash-Reporting (§07 UX Acceptance).
7. **Barrierefreiheit ab dem ersten Screen** (WCAG 2.2 AA als Ziel, §07 UX Acceptance), nicht als Nacharbeit.
8. **Aggregiert statt personenbezogen** in allen Auswertungen (§07 Dashboard, §01 Nicht-Ziele: keine verdeckte Mitarbeitendenüberwachung).

## 3. Informationsarchitektur

### 3.1 Screen-Inventar

| ID | Screen | Pfad [V] | Inhalt | Spec-Bezug | Schnittstelle (Stand OpenAPI-Entwurf) |
|---|---|---|---|---|---|
| S-01 | Anmeldung | `/login` | Start des OIDC-Logins, Abmelde- und Fehlerseite | §07 User Journey 1, §04 Auth | BFF-Routen fehlen (GAP-API-03) |
| S-02 | Organisation wählen | `/select-org` | explizite Auswahl bei mehreren Mitgliedschaften | §07 User Journey 1, §06 Control Plane | `GET /api/v1/me`, `PUT /api/v1/me/tenant` (Vorschlag Track api) |
| S-03 | Nutzungshinweise | `/acceptable-use` | Hinweise zu erlaubter Nutzung, jederzeit erneut aufrufbar | §07 User Journey 1 | offen (GAP-UX-05) |
| S-10 | Webchat | `/chat` | Modellwahl, Eingabe, lokale Vorschau, Verlauf, Zustände | §07 User Journey 2–4 | `GET /v1/models`, `POST /v1/chat/completions`, `POST /api/v1/privacy/preview` |
| S-20 | Dashboard | `/dashboard` | Anfragen, Blockrate, Kategorien, Kosten, Providerstatus, Zeitraum | §07 Admin Screens | `GET /api/v1/usage` (unvollständig, GAP-API-11) |
| S-30 | Policies: Übersicht und Historie | `/policies` | Versionen, aktive Version je Geltungsbereich, Aktivierungen | §07 Admin Screens | `GET /api/v1/policies` |
| S-31 | Policy-Editor (Rule Builder) | `/policies/{id}` | strukturierte Regeln, gesperrte Mindestregeln | §07 Admin Screens, §03 Policy-Format | `POST /api/v1/policies` |
| S-32 | Versionsvergleich und Freigabe | `/policies/{id}/compare/{base}` | Diff, Lockerungskennzeichnung, Aktivierung, Rollback | §07 Admin Screens, §03 Policy-Format | `POST /api/v1/policies/{id}/activate`; Vergleich fehlt (GAP-API-12) |
| S-33 | Simulation | Bereich in S-31/S-32 | Prüfung synthetischer Texte gegen eine Version | §07 Admin Screens, §01 P10 | Policy-Auswahl in der Preview fehlt (GAP-API-15) |
| S-40 | Model Routes | `/routes` | Alias, Provider, Vertragsstatus, Region, Klassen, Limits, Verbindungstest | §07 Admin Screens | fehlt (GAP-API-01) |
| S-41 | Provider-Konfiguration | `/routes/providers` | Anlegen, Secret nur schreibbar | §07 Admin Screens, §06 Control Plane | `GET/POST /api/v1/provider-configs` |
| S-50 | Audit | `/audit` | Tabelle, Filter, Export | §07 Admin Screens | `GET /api/v1/audit/events`; Export fehlt (GAP-API-12) |
| S-60 | API Keys | `/keys` | Servicekonten, Schlüssel, einmalige Anzeige | §07 Admin Screens, §04 Auth und Schlüssel | `/api/v1/service-accounts`, `/api/v1/keys` |
| S-70 | Organisation | `/organisation` | Mitglieder und Rollen, Teams, Einladungen; Limits und Aufbewahrung zur Ansicht [V] | §07 Navigation (Inhalt nicht beschrieben), §04 Rollen, §05 | fehlt (GAP-API-02) |
| S-90 | Systemseiten | `/403`, `/404`, Hilfe | kein Zugriff, nicht gefunden, Sitzungsdialog, Hilfe «Platzhalter» | §07 UX Acceptance | – |

**UX-101 [V]:** Pfade und Query-Parameter enthalten ausschliesslich technische IDs und Filterwerte aus festen Wertemengen, nie Eingabetext (URLs landen in der Browser-History und in Proxy-Logs; §04 Audit und Fehler verbietet Querystrings mit Inhalt serverseitig).

### 3.2 Navigationskonzept

Eine App-Shell für beide Bereiche: Kopfzeile mit Produktname, Organisationsanzeige, Sprachwahl DE/EN, Konto-Menü (Abmelden); Hauptnavigation in der Reihenfolge der Spec (§07 Navigation): Webchat, Dashboard, Policies, Model Routes, Audit, API Keys, Organisation. Ab 1024 px als Seitenleiste, darunter als Menü hinter einer beschrifteten Schaltfläche. Die Navigation wird aus `permissions` der Antwort von `GET /api/v1/me` abgeleitet, nicht aus Rollennamen **[V]**; fehlt eine Berechtigung, wird der Eintrag nicht gerendert. Ein direkter Aufruf einer nicht erlaubten URL zeigt S-90 «Kein Zugriff» ohne Daten zu laden. Wer nur Member ist, sieht keine Seitenleiste, sondern direkt den Webchat. Die Bereichsnamen der Spec sind Arbeitsbegriffe; die deutsche UI verwendet nach Hausstil (Charter §12: deutsche Wörter, wo es sie gibt) **[V]** «Webchat», «Übersicht», «Richtlinien», «Modellrouten», «Protokoll», «API-Schlüssel», «Organisation»; die Wireframes in Abschnitt 5 zeigen noch die Arbeitsbegriffe.

```mermaid
flowchart TD
    A["S-01 Anmeldung über IdP"] --> B{"Mehrere Organisationen?"}
    B -- ja --> C["S-02 Organisation wählen"]
    B -- nein --> D{"Nutzungshinweise in aktueller Fassung bestätigt?"}
    C --> D
    D -- nein --> E["S-03 Nutzungshinweise"]
    E --> F["App-Shell, Navigation gemäss Berechtigungen"]
    D -- ja --> F
    F --> G["S-10 Webchat"]
    F --> H["S-20 Dashboard"]
    F --> I["S-30 Policies"]
    I --> I1["S-31 Editor"]
    I --> I2["S-32 Vergleich und Freigabe"]
    I1 --> I3["S-33 Simulation"]
    F --> J["S-40 Model Routes"]
    J --> J1["S-41 Provider-Konfiguration"]
    F --> K["S-50 Audit"]
    F --> L["S-60 API Keys"]
    F --> M["S-70 Organisation"]
    F --> N["Abmelden, zurück zu S-01"]
```

### 3.3 Rollenmatrix Screen x Rolle

Rollen gemäss §04 Rollen und Rechte. Die Matrix ist die UI-Sicht auf die Scope-Matrix des Tracks sec (`threat-model.md`, Abschnitt 9.4) und folgt deren Vorschlag, dass Rollen additiv vergeben werden (Entscheid E-06 dort). «Freigeber» ist in §04 nur umschrieben («zweiter berechtigter Freigeber») und wird wie im Track sec als eigene Rolle geführt. Legende: **ja** = Ansicht und Aktionen, **lesen** = nur Ansicht, **–** = Eintrag nicht sichtbar.

| Screen | Tenant owner | Policy admin | Freigeber | Auditor | Member | Service account | Platform operator | Support |
|---|---|---|---|---|---|---|---|---|
| S-10 Webchat | – ¹ | – ¹ | – ¹ | – ¹ | ja | – ² | – | – |
| S-10 Lokale Vorschau | – ¹ | – ¹ | – ¹ | – ¹ | ja ³ | – ² | – | – |
| S-20 Dashboard | ja | – ⁴ | – | lesen | – | – | – | lesen ⁵ |
| S-30 Policies: Übersicht | lesen | ja | lesen | lesen | – | – | – | lesen ⁵ |
| S-31 Editor | – | ja | lesen | – | – | – | – | – |
| S-33 Simulation | – | ja | ja | – | – | – | – | – |
| S-32 Vergleich | lesen | ja | ja | lesen | – | – | – | lesen ⁵ |
| S-32 Aktivieren | – | nur ohne Lockerung | ja, nicht für eigene Entwürfe | – | – | – | – | – |
| S-40 Model Routes, S-41 Provider | ja | lesen ⁶ | lesen ⁶ | lesen ⁶ | – | – | – | – |
| S-50 Audit und Export | – ¹ | – | – | ja | – | – | – | lesen ⁵ |
| S-60 API Keys | ja | – | – | – | – | – | – | – |
| S-70 Organisation | ja | – | – | – | – | – | – | – |
| Konto: Sprache, Organisation wechseln, Abmelden | ja | ja | ja | ja | ja | – | – | ja |

¹ Nur mit zusätzlich vergebener Rolle (Member bzw. Auditor). ² Servicekonten nutzen die API, nie die UI (§04 Rollen). ³ Sofern der Mandant die Vorschau für Member erlaubt (OP-API-03). ⁴ Policy admins brauchen für die Abstimmung von Regeln aggregierte Blockraten je Kategorie; im Scope-Vorschlag fehlt das (GAP-UX-09). ⁵ Nur mit zeitlich begrenztem, vom Kunden genehmigtem Grant; die Shell zeigt dann dauerhaft «Supportzugriff aktiv» **[V]** (§04: Supportzugriff zeitlich begrenzt, mit Audit, keine Rohtexte). ⁶ **[V]**, weil Policies auf Routen verweisen und Audit-Einträge Routen nennen. Platform operator hat keinen Zugang über Mandantenrouten (§04: keine Wildcard-Rolle im Kundenpfad); eine Betreiber-Oberfläche ist nicht Teil von §07 (GAP-SEC-05).

## 4. User Journey Webchat

### 4.1 Ablauf

1. **Einstieg** (§07 User Journey 1): Einladung, OIDC-Login beim IdP, bei mehreren Mitgliedschaften S-02, danach S-03. **UX-102 [V]:** Die Nutzungshinweise werden je Fassung einmal bestätigt; die Bestätigung wird als inhaltsfreies Admin-Ereignis protokolliert (Entscheid Abschnitt 15, Punkt 6).
2. **Vorbereiten** (§07 User Journey 2): Modell-Alias wählen (nur Einträge aus `GET /v1/models`), Text eingeben, optional «Lokale Vorschau». Ein dauerhaft sichtbarer, einklappbarer Hinweis nennt die Verlaufsregel und das Endgerät (Text 4.5).
3. **Senden** (§07 User Journey 3): Zustandsautomat 4.2. Solange eine Anfrage läuft, ist Senden gesperrt (eine Anfrage pro Tab).
4. **Ergebnis** (§07 User Journey 4): Antwort als Text mit Kopier-Aktion und Platzhalter-Erklärung, oder Sperr- bzw. Fehlerkarte ohne Rohwerte.
5. **Ende:** «Verlauf leeren», Reload, Tab schliessen, Abmelden oder Rückkehr aus dem Back/Forward-Cache verwerfen den Verlauf (Abschnitt 6.3).

### 4.2 Zustandsautomat

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> previewing: Lokale Vorschau
    previewing --> idle: Vorschau oder Fehler angezeigt
    idle --> checking: Senden
    checking --> processing: Signal Versand freigegeben (nur mit Statuskanal)
    checking --> response: 200 (ohne Statuskanal)
    checking --> blocked: 403 POLICY_BLOCKED, Stufe Eingabe (ohne Statuskanal auch Stufe Antwort)
    checking --> error: Fehler oder Netzfehler (ohne Statuskanal auch nach Versand)
    processing --> response: 200
    processing --> blocked: 403 POLICY_BLOCKED, Stufe Antwort
    processing --> error: Fehler nach Versand
    checking --> cancelled: Abbrechen
    processing --> cancelled: Abbrechen
    cancelled --> idle: Hinweis angezeigt
    response --> idle: Antwort im Verlauf
    blocked --> idle: Text bearbeiten
    error --> idle: Schliessen
    error --> checking: Erneut senden, neue Prüfung
    idle --> [*]: Reload, Tab schliessen, Abmelden
```

**Befund (GAP-UX-01):** §07 verlangt die Zustände checking und processing, §06 schreibt aber einen einzigen synchronen Aufruf ohne Streaming vor. Der Browser erfährt den Übergang von der lokalen Prüfung zur Modellverarbeitung nicht. **Empfehlung [V] für den MVP:** Der Client führt beide Zustände, zeigt sie ohne Statuskanal aber als *eine* ehrliche Anzeige «Lokale Prüfung und Verarbeitung laufen» mit Laufzeit; eine zeitgesteuerte Umschaltung auf «Verarbeitung» wäre eine erfundene Aussage. Ein inhaltsfreier Statuskanal ist eine spätere Option (Abschnitt 15, Punkt 3; ADR-UX-02).

| Zustand | Anzeige | Verfügbare Aktionen | Bewusst nicht vorhanden |
|---|---|---|---|
| idle | Eingabefeld, Zeichenzähler gegen das Limit, Modellwahl | Senden, Lokale Vorschau, Verlauf leeren | automatische Vorschau beim Tippen (Lastschutz, §06: rate-limited) |
| previewing | Entscheidung, Kategorien, transformierter Text sofern nicht gesperrt (§06 Preview) | Schliessen, Text bearbeiten | «So senden» aus der Vorschau: Senden prüft immer neu |
| checking / processing | Statuszeile mit Laufzeit, Eingabe gesperrt | Abbrechen | zweite parallele Anfrage |
| response | Antworttext, Hinweis auf Transformation mit Kategorien, Platzhalter-Erklärung | Kopieren, neue Nachricht | Wiederherstellung der Originale (§07 User Journey 4) |
| blocked | Sperrkarte: Grund, Kategorien, Request-ID; Text bleibt im Eingabefeld | Text bearbeiten, Hinweise lesen, Request-ID kopieren | «Trotzdem senden», Ausnahme anfordern mit Textanhang, Vorschlag einer anderen Route |
| error | Fehlerkarte: verständlicher Text, Request-ID, Hinweis ob bereits versendet | Erneut senden (löst neue Prüfung aus), Schliessen | automatischer Retry (§06 Fehlervertrag) |
| cancelled | Hinweis «Anzeige abgebrochen; eine bereits versendete Anfrage lässt sich nicht zurückholen» (§03 Fail closed) | neue Nachricht | – |

Regeln dazu: **UX-103 [V]** In den Verlauf, der mit der nächsten Anfrage mitgesendet wird, gehen nur abgeschlossene Runden (Nutzernachricht plus angezeigte Antwort). Gesperrte oder fehlgeschlagene Runden erscheinen als Karte, aber nicht im Kontext; sonst würde jede Folgeanfrage erneut gesperrt, weil der ganze Verlauf geprüft wird (§06 Data Plane; GAP-B05). Nähert sich der Verlauf den Limits aus §06 (30 Nachrichten, 64 KiB), bietet die UI «Neuen Verlauf beginnen» an; ältere Nachrichten werden nie stillschweigend weggelassen. **UX-104 [V]** Senden wird ausschliesslich in einem Ereignis-Handler ausgelöst, nie in einem Effekt; pro Tab läuft höchstens eine Anfrage (verhindert Doppelversand und damit Doppelabrechnung, §06 Fehlervertrag). **UX-105 [V]** «Erneut senden» nach einem Fehler mit `details.provider_dispatched = true` (Vorschlag Track api), nach `error.network` und nach «Abbrechen» (in beiden Fällen ist der Versandstatus unbekannt) verlangt eine Bestätigung mit dem Hinweis auf mögliche Doppelabrechnung.

### 4.3 UI-Texte für Sperr- und Fehlerzustände (DE und EN)

Die UI verzweigt ausschliesslich über `error.code`, `details.reason` und `details.stage` und zeigt eigene Katalogtexte; `error.message` des Servers wird nicht angezeigt **[V]** (beantwortet OP-API-06 aus Sicht der UI: serverseitige Sprachaushandlung ist für die Web-UI nicht nötig). `reason` und `stage` sind Vorschläge des Tracks api; ohne sie bleibt nur die generische Zeile je Code. Kein Text enthält Rohwerte, Treffertexte oder Provider-Fehlertexte (§07 User Journey 3, §06 Fehlervertrag). Jede Karte endet mit «Referenz: {request_id}» und der Aktion «Kopieren».

| Schlüssel | Auslöser | Deutsch | English |
|---|---|---|---|
| `blocked.rule` | 403 POLICY_BLOCKED, POLICY_RULE, Eingabe | **Nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt.** Die lokale Prüfung hat erkannt: {Kategorien}. Es wurde nichts an das Modell übermittelt. Entfernen oder verallgemeinern Sie die betroffenen Angaben und senden Sie den Text erneut. | **Not sent: your organisation blocks this type of content.** The local check detected: {categories}. Nothing was transmitted to the model. Remove or generalise the affected details and send the text again. |
| `blocked.language` | UNSUPPORTED_LANGUAGE | **Nicht gesendet: Die Sprache des Textes wird für dieses Modell nicht unterstützt.** Unterstützt werden: {Sprachen}. Es wurde nichts übermittelt. Formulieren Sie den Text in einer unterstützten Sprache. | **Not sent: the language of this text is not supported for this model.** Supported: {languages}. Nothing was transmitted. Write the text in a supported language. |
| `blocked.not_analyzable` | NOT_ANALYZABLE | **Nicht gesendet: Der Text enthält Zeichen, die sich nicht prüfen lassen.** Unsichtbare oder ungewöhnliche Zeichen können Inhalte verbergen. Es wurde nichts an das Modell übermittelt. Entfernen Sie diese Zeichen, zum Beispiel indem Sie eingefügte Abschnitte neu eintippen, und senden Sie den Text erneut. (D1: einziger Auslöser sind Zeichen, ADR-015 N2; kommen kodierte Abschnitte oder die Länge als Auslöser dazu, wird der Text erweitert.) | **Not sent: the text contains characters that cannot be checked.** Invisible or unusual characters can hide content. Nothing was transmitted to the model. Remove these characters, for example by retyping pasted sections, and send the text again. |
| `blocked.no_policy` | NO_ACTIVE_POLICY | **Nicht gesendet: Für dieses Modell ist keine Richtlinie aktiv.** Wenden Sie sich an die für Richtlinien zuständige Person Ihrer Organisation. | **Not sent: no policy is active for this model.** Please contact the person responsible for policies in your organisation. |
| `blocked.output` | 403 POLICY_BLOCKED, Stufe Antwort | **Antwort zurückgehalten: Die Antwort des Modells enthielt Inhalte, die Ihre Organisation sperrt.** Ihre geprüfte Anfrage wurde an das Modell gesendet; das lässt sich nicht rückgängig machen. Erkannt in der Antwort: {Kategorien}. Sie können die Anfrage anders formulieren und erneut senden; dabei entstehen erneut Kosten. | **Response withheld: the model's response contained content your organisation blocks.** Your checked request was sent to the model; this cannot be undone. Detected in the response: {categories}. You can rephrase the request and send it again; this causes costs again. |
| `error.privacy_unavailable` | 503 PRIVACY_UNAVAILABLE, nicht versendet | **Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar.** Ohne Prüfung wird nichts übermittelt. Versuchen Sie es später erneut. | **Not sent: the local check is currently unavailable.** Nothing is transmitted without a check. Please try again later. |
| `error.output_check_failed` | 503 PRIVACY_UNAVAILABLE oder 500, bereits versendet | **Antwort zurückgehalten: Der Vorgang konnte nicht ordnungsgemäss abgeschlossen werden.** Ihre geprüfte Anfrage wurde bereits übermittelt. Die Antwort wird nicht angezeigt. Erneutes Senden löst eine neue Prüfung aus und kann zusätzliche Kosten verursachen. | **Response withheld: the request could not be completed properly.** Your checked request has already been transmitted. The response is not shown. Sending again triggers a new check and can cause additional costs. |
| `error.provider` | 502 PROVIDER_ERROR | **Das Modell hat keine verwertbare Antwort geliefert.** {Versandhinweis} | **The model did not return a usable response.** {dispatch note} |
| `error.provider_timeout` | 504 PROVIDER_TIMEOUT | **Das Modell hat nicht rechtzeitig geantwortet.** {Versandhinweis} | **The model did not respond in time.** {dispatch note} |
| `error.rate_limited` | 429 RATE_LIMITED, RATE_LIMIT oder CONCURRENCY_LIMIT | **Zu viele Anfragen.** Bitte versuchen Sie es in {Sekunden} Sekunden erneut. Es wurde nichts übermittelt. | **Too many requests.** Please try again in {seconds} seconds. Nothing was transmitted. |
| `error.budget` | 429 RATE_LIMITED, BUDGET_EXHAUSTED | **Das Nutzungsbudget Ihrer Organisation ist ausgeschöpft.** Es wurde nichts übermittelt. Wenden Sie sich an die für das Budget zuständige Person Ihrer Organisation. | **Your organisation's usage budget is exhausted.** Nothing was transmitted. Please contact the person responsible for the budget in your organisation. |
| `error.too_large` | 413 PAYLOAD_TOO_LARGE oder 400 mit LIMIT_EXCEEDED | **Der Text ist zu lang.** Kürzen Sie ihn oder beginnen Sie einen neuen Verlauf. | **The text is too long.** Shorten it or start a new conversation. |
| `error.model_not_approved` | 403 FORBIDDEN, MODEL_NOT_APPROVED | **Dieses Modell ist für Sie nicht freigegeben.** Wählen Sie ein anderes Modell aus der Liste. | **This model is not approved for you.** Choose another model from the list. |
| `error.session` | 401, oder 403 CSRF_CHECK_FAILED nach Organisationswechsel | **Ihre Sitzung ist nicht mehr gültig.** Ihr Entwurf bleibt sichtbar, bis Sie sich neu anmelden; danach ist der Verlauf gelöscht. | **Your session is no longer valid.** Your draft stays visible until you sign in again; after that the conversation is gone. |
| `error.network` | keine Antwort vom Gateway | **Keine Verbindung zum Gateway.** Ob Ihre Anfrage angekommen ist, ist nicht bekannt. Prüfen Sie Ihre Verbindung; erneutes Senden kann zusätzliche Kosten verursachen. | **No connection to the gateway.** It is not known whether your request arrived. Check your connection; sending again can cause additional costs. |
| `error.generic` | unbekannter Code | **Die Anfrage konnte nicht verarbeitet werden.** Versuchen Sie es erneut. Bleibt der Fehler bestehen, nennen Sie die Referenz der zuständigen Stelle Ihrer Organisation. | **The request could not be processed.** Please try again. If the error persists, give the reference to the responsible contact in your organisation. |

`{Versandhinweis}` lautet je nach `provider_dispatched`: «Es wurde nichts übermittelt.» / "Nothing was transmitted." bzw. «Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Erneutes Senden kann zusätzliche Kosten verursachen.» / "Your checked request may already have been transmitted. Sending it again can cause additional costs."

### 4.4 Kategorienbezeichnungen

Kategorien werden mit Klartextnamen und Anzahl gezeigt, nie mit Fundstelle oder Wert. Die Datenklassen folgen §03 (Datenklassen und Standardregeln); die Abbildung zu den Entitäten des Policy-Formats ist offen (GAP-A01, GAP-API-05).

| Klasse (§03) | Deutsch | English |
|---|---|---|
| SECRET | Zugangsdaten und Schlüssel | Credentials and keys |
| HIGH_RISK | Besonders schützenswerte Angaben | Highly sensitive information |
| CH_ID | Behördliche Identifikatoren (z. B. AHV-Nummer) | Official identifiers (e.g. Swiss AHV number) |
| FINANCIAL | Finanzangaben (z. B. IBAN, Kartennummer) | Financial details (e.g. IBAN, card number) |
| CONTACT | Kontaktangaben | Contact details |
| PERSON | Personennamen | Personal names |
| CONFIDENTIAL | Vertrauliche Geschäftsinformationen | Confidential business information |
| UNKNOWN | Nicht einordenbarer Inhalt | Unclassifiable content |

### 4.5 Hinweistexte: Endgerät, Transformation, Platzhalter

| Schlüssel | Deutsch | English |
|---|---|---|
| `chat.device_notice` | Der Verlauf liegt nur im Arbeitsspeicher dieses Browser-Tabs; Neuladen, Schliessen oder Abmelden löscht ihn. Originaltexte können trotzdem auf Ihrem Gerät vorhanden sein, zum Beispiel in der Zwischenablage, in Ursprungsdateien oder in Browser-Erweiterungen. | The conversation is kept only in this browser tab's memory; reloading, closing or signing out deletes it. Original texts may still exist on your device, for example in the clipboard, in source files or in browser extensions. |
| `chat.transformed` | Vor dem Versand ersetzt oder geschwärzt: {Kategorien mit Anzahl}. Die Erkennung ist nicht vollständig; prüfen Sie Ihren Text vor dem Senden selbst. | Replaced or redacted before sending: {categories with counts}. Detection is not complete; check your text yourself before sending. |
| `chat.placeholders` | Angaben in eckigen Klammern wie `[PERSON_1]` oder `[REDACTED]` sind Platzhalter. Das Modell hat an diesen Stellen nicht den Originalwert erhalten. Gleiche Nummer bedeutet gleiche Angabe innerhalb einer Anfrage. Die Originalwerte werden nicht gespeichert und nicht automatisch wieder eingesetzt; ersetzen Sie die Platzhalter bei Bedarf selbst. | Items in square brackets such as `[PERSON_1]` or `[REDACTED]` are placeholders. The model did not receive the original value at these positions. The same number means the same item within one request. Original values are not stored and are not reinserted automatically; replace the placeholders yourself where needed. |
| `chat.pseudonymized_note` | Auch ersetzte Texte können Rückschlüsse auf Personen zulassen. | Even replaced text can still allow conclusions about individuals. |

Grundlage: §07 User Journey 2 und 4, §03 Transformation, Leitplanke «Pseudonymisierte Daten können personenbezogen bleiben». Platzhalter werden im Antworttext typografisch hervorgehoben (eigenes Textelement mit erklärendem zugänglichem Namen, kein Link). Ob zusätzlich die tatsächlich gesendete Fassung der eigenen Nachricht gezeigt wird, ist offen (GAP-UX-03, Abschnitt 15, Punkt 4).

## 5. Wireframes der Kern-Screens

Skizzen in Desktop-Breite; alle Inhalte synthetisch. Zeichen wie `[!]`, `(i)` und `[Schloss]` stehen für Symbol plus sichtbaren Text.

### 5.1 Webchat (S-10)

```text
+------------------------------------------------------------------------------------------+
| Gateway AI  [Webchat] Dashboard Policies Routes Audit Keys Org    demo-org  DE|EN  Konto |
+------------------------------------------------------------------------------------------+
| (i) Der Verlauf liegt nur im Arbeitsspeicher dieses Tabs. Originaltexte können auf       |
|     Ihrem Gerät vorhanden sein.          [Nutzungshinweise]  [Hinweis einklappen]        |
+------------------------------------------------------------------------------------------+
| Modell: [ approved-general        v ]   externe, freigegebene Route     [Verlauf leeren] |
+------------------------------------------------------------------------------------------+
| Sie, 14:02                                                                               |
|   Formuliere eine Nachricht an Demo Person, demo@example.test.                           |
|   (i) Vor dem Versand ersetzt: Personennamen 1, Kontaktangaben 1    [Was bedeutet das?]  |
|                                                                                          |
| Modell approved-general, 14:02                                               [Kopieren]  |
|   Guten Tag [PERSON_1]                                                                   |
|   vielen Dank für Ihre Nachricht ...                                                     |
|   (i) Enthält Platzhalter. Originalwerte werden nicht wieder eingesetzt.                 |
|                                                                                          |
| [!] Nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt.                       |
|     Die lokale Prüfung hat erkannt: Behördliche Identifikatoren 1.                       |
|     Es wurde nichts an das Modell übermittelt.                                           |
|     Referenz: req_example [Kopieren]            [Text bearbeiten]  [Hinweise lesen]      |
+------------------------------------------------------------------------------------------+
| Status: Lokale Prüfung und Verarbeitung laufen ... 0:07                     [Abbrechen]  |
+------------------------------------------------------------------------------------------+
| Ihre Nachricht                                                                           |
| [                                                                                      ] |
| [                                                                                      ] |
| 0 von {Limit} Zeichen      [Lokale Vorschau]                                 [ Senden ]  |
+------------------------------------------------------------------------------------------+
```

### 5.2 Policy-Editor mit Versionsvergleich (S-31, S-32, S-33)

Die gezeigten Mindestregeln sind Beispiele; der Inhalt des Plattform-Minimums ist offen (GAP-A07).

```text
+------------------------------------------------------------------------------------------+
| Policies > Entwurf v8, Basis: aktive Version v7                       Status: Entwurf    |
| Geltungsbereich: Route external-approved         Erstellt: 14.12.2026 10:15, Akteur a-17 |
+------------------------------------------------------------------------------------------+
| [!] LOCKERUNG: Diese Version lockert 2 Einstellungen gegenüber v7.                       |
|     Die Aktivierung braucht die Freigabe einer zweiten berechtigten Person.              |
+------------------------------------------------------------------------------------------+
| Regel                  | v7 (aktiv)       | v8 (Entwurf)              | Änderung         |
|------------------------+------------------+---------------------------+------------------|
| SECRET       [Schloss] | sperren          | sperren                   | Mindestregel     |
| CH_ID        [Schloss] | sperren          | sperren                   | Mindestregel     |
| HIGH_RISK    [Schloss] | sperren          | sperren                   | Mindestregel     |
| FINANCIAL              | schwärzen        | [ sperren             v ] | verschärft       |
| CONTACT                | pseudonymisieren | [ pseudonymisieren    v ] | unverändert      |
| PERSON                 | pseudonymisieren | [ erlauben            v ] | GELOCKERT        |
| CONFIDENTIAL           | sperren          | [ sperren             v ] | unverändert      |
| Unsicheres Ergebnis    | sperren          | sperren                   | Mindestregel     |
| Sprachen               | de, en           | [x] de  [x] en  [x] fr    | GELOCKERT (+ fr) |
| [+ Regel hinzufügen]        [ ] Unveränderte Zeilen ausblenden                           |
+------------------------------------------------------------------------------------------+
| Simulation: nur synthetische Texte, kein Versand an ein Modell, keine Speicherung        |
| [ Bitte schreibe an Demo Person (demo@example.test).                                   ] |
| [Simulieren]   v7: pseudonymisieren, Personennamen 1, Kontaktangaben 1                   |
|                v8: pseudonymisieren, Kontaktangaben 1                                    |
|                    Bitte schreibe an Demo Person ([EMAIL_1]).                            |
+------------------------------------------------------------------------------------------+
| [Verwerfen]  [Als Version speichern]  [Freigabe anfordern]                               |
| Aktivieren ist für Sie gesperrt: Sie haben diesen Entwurf erstellt.                      |
+------------------------------------------------------------------------------------------+
```

### 5.3 Audit-Tabelle (S-50)

```text
+------------------------------------------------------------------------------------------+
| Audit                                                 Zeiten in Ortszeit (Europe/Zurich) |
| Von [14.12.2026 00:00]  Bis [14.12.2026 23:59]  Entscheidung [alle v]  Route [alle v]    |
| Request-ID [                    ]  [Filter anwenden]  [Zurücksetzen]       [Exportieren] |
+------------------------------------------------------------------------------------------+
| Zeit (absteigend)   | Entscheidung    | Route            | Policy | Request-ID           |
|---------------------+-----------------+------------------+--------+----------------------|
| 14.12.2026 14:02:11 | pseudonymisiert | approved-general | v7     | req_example_0003     |
|   Kategorien: Personennamen 1, Kontaktangaben 1     Status: ok        Latenz: 2'140 ms   |
| 14.12.2026 14:01:40 | gesperrt        | approved-general | v7     | req_example_0002     |
|   Kategorien: Behördliche Identifikatoren 1         Status: gesperrt  Latenz: 380 ms     |
| 14.12.2026 13:58:02 | erlaubt         | local-general    | v3     | req_example_0001     |
|   Kategorien: keine                                 Status: ok        Latenz: 1'905 ms   |
+------------------------------------------------------------------------------------------+
| 3 Einträge geladen                                                   [Weitere 50 laden]  |
| Diese Ansicht enthält keine Texte aus Anfragen oder Antworten. Jeder Zugriff und jeder   |
| Export wird protokolliert.                                                               |
+------------------------------------------------------------------------------------------+
```

§06 nennt als Filter nur Zeit, Action und Route. Der Filter Request-ID ist ein Vorschlag **[V]** (Supportfall «Referenz aus der Sperrkarte»; der Index `(tenant_id, request_id)` aus §05 trägt ihn) und muss vom Track api in den Vertrag aufgenommen werden.

### 5.4 API-Key-Erstellung mit einmaliger Anzeige (S-60)

```text
Schritt 1: Formular
+------------------------------------------------------------------------------------------+
| API Keys > Servicekonto demo-app > Neuer Schlüssel                                       |
| Berechtigungen und Modelle sind am Servicekonto festgelegt (nicht je Schlüssel):         |
|   chat:invoke, models:read · Modelle: approved-general             [Servicekonto ändern] |
| Gültig für       [ 90 ] Tage   Pflichtfeld, 1 bis 365 Tage                               |
| [Abbrechen]                                                       [Schlüssel erstellen]  |
+------------------------------------------------------------------------------------------+

Schritt 2: modaler Dialog, erscheint genau einmal
+------------------------------------------------------------------------------------------+
| Schlüssel erstellt                                                                       |
| [!] Dieser Schlüssel wird nur jetzt angezeigt. Er lässt sich später nicht mehr abrufen.  |
|                                                                                          |
|     gwk_exmpl001_*******************************************    [Anzeigen]   [Kopieren]  |
|                                                                                          |
|     Präfix zur Wiedererkennung: gwk_exmpl001                  Gültig bis: 14.03.2027     |
|     Hinweis: Die Zwischenablage kann von anderen Programmen gelesen werden.              |
|                                                                                          |
|     [ ] Ich habe den Schlüssel an einem sicheren Ort abgelegt.                           |
|                                                   [Schliessen] (aktiv erst nach Häkchen) |
+------------------------------------------------------------------------------------------+
```

Schlüsselformat und Laufzeit folgen dem API-Vertrag (`gwk_<8 Zeichen>_<43 Zeichen>`, `expires_in_days` 1 bis 365, API-ABW-21); Scopes und Modell-Allowlist gehören nach §04 und §05 zum Servicekonto. Der Schlüssel ist standardmässig verdeckt (RISK-UX-10); die Skizze zeigt bewusst kein vollständiges Schlüsselformat (Charter: Formate nur mit Auslassung).

### 5.5 Model Routes (S-40)

```text
+------------------------------------------------------------------------------------------+
| Model Routes                                                             [Route anlegen] |
+------------------------------------------------------------------------------------------+
| Alias            | Provider        | Vertrag       | Dokumentierte Region | Status       |
|------------------+-----------------+---------------+----------------------+--------------|
| approved-general | demo-provider   | geprüft       | EU (gemäss Vertrag)  | aktiv        |
| local-general    | lokale Inferenz | entfällt      | eigene Instanz       | aktiv        |
| draft-route      | demo-provider-2 | NICHT GEPRÜFT | nicht dokumentiert   | deaktiviert  |
+------------------------------------------------------------------------------------------+
| Detail approved-general                                                                  |
|   Erlaubte Klassen: PERSON, CONTACT    Limits: max_tokens 2048, 30 Nachrichten, 64 KiB   |
|   Aktive Policy: v7                                                                      |
|   Region: Angabe gemäss Vertragsdokumentation, technisch nicht überprüft.                |
|   Secret: hinterlegt am 01.12.2026, wird nie angezeigt                [Secret ersetzen]  |
|   Verbindungstest: sendet einen festen synthetischen Text, kein eigener Text möglich.    |
|   [Verbindung testen]    Letzter Test 14.12.2026 09:30: erreichbar, 820 ms               |
|   [Route deaktivieren]                                                                   |
+------------------------------------------------------------------------------------------+
```

«Erlaubte Klassen» bildet `model_routes.data_class_limit` (§05) ab. Ob das Feld eine Menge von Klassen oder eine Obergrenze in einer Rangfolge ist, legt die Spec nicht fest (die Datenklassen in §03 haben keine Rangfolge); die Skizze zeigt eine Liste **[A]**.

## 6. Frontend-Architektur

### 6.1 Bewertung: Vite-SPA mit BFF-Session im Gateway gegen Next.js

§02 Stack-Vorschlag nennt «TypeScript/React (z.B. Next.js ohne persistente Chat-Serverlogs)»; Charter H5 stellt eine statische Vite-SPA mit BFF-Muster dagegen. Variante C ist zur Vollständigkeit aufgeführt.

| Kriterium | A: Vite-SPA + BFF im Gateway | B: Next.js mit Server-Laufzeit | C: Next.js als statischer Export |
|---|---|---|---|
| Keine persistenten Chat-Serverlogs (§02, Leitplanken) | Rohtext erreicht genau eine Server-Laufzeit (Gateway), deren Logging-Verbot ohnehin technisch durchgesetzt und per Canary geprüft werden muss (T08; noch nicht umgesetzt) | Zweite Laufzeit (Node), die Chat-Requests entgegennimmt oder rendert: eigene Logging-, Fehler- und Telemetriepfade, die zusätzlich in T08 aufgenommen werden müssten | wie A, aber mit grösserem Build-Werkzeug |
| Angriffsfläche | Statische Dateien plus die ohnehin nötige Gateway-API; kein serverseitiges JavaScript | Zusätzlicher öffentlich erreichbarer Server mit eigener Session-, Routing- und Cache-Logik; laut Track stack deutlich mehr Sicherheitsmeldungen als das reine Build-Werkzeug (`tech-stack-und-lizenzen.md`, Abschnitt 4.3) | wie A |
| CSP | Strikte statische CSP ohne Nonce möglich: Der Produktions-Build enthält keine Inline-Skripte und keine Inline-Styles (eigene Messung M-UX-1; Auflage `build.assetsInlineLimit: 0`, Q-15) | Nonce-basierte CSP verlangt dynamisches Rendern jeder Seite (Next.js-Doku, Q-10); die Hash-Alternative über Subresource Integrity ist laut Doku experimentell (Q-10) | Kein Nonce möglich, da statische Seiten zur Build-Zeit entstehen (Q-10); ob der Export Inline-Skripte enthält: UNVERIFIZIERT (Modellwissen), im Spike zu prüfen |
| Betrieb | Ein Artefakt mehr (statische Dateien am Ingress), keine zusätzliche Laufzeit, kein zusätzliches Patch-Fenster | Zusätzlicher Dienst mit Health, Skalierung, Updates; Telemetrie des Frameworks ist Opt-out und muss abgeschaltet werden (Q-09) | wie A |
| On-Prem und Offline (§08 Variante B, T15) | Statische Dateien im selben Container-Bundle; keine Laufzeit-Abhängigkeit nach aussen | Weitere Laufzeit im Bundle, weiterer Egress-Prüfpunkt | wie A; Proxy-, Header- und Server-Funktionen des Frameworks entfallen im Export (Q-11) |
| Nutzen von Server-Rendering | – (authentisierte Anwendung, keine öffentlichen Inhalte) | gering: kein SEO-Bedarf, Daten kommen ohnehin aus der Gateway-API | – |

**Empfehlung [V]:** Variante A; H5 und D-STK-10 werden aus Frontend-Sicht bestätigt. Variante C bringt gegenüber A keinen Vorteil, Variante B fügt einen zweiten Ort mit Rohtext hinzu. Auflagen aus Frontend-Sicht für ADR-009:

- **F1** SPA und BFF unter derselben Origin, kein CORS; die SPA spricht ausschliesslich relative URLs an.
- **F2** Eine Regel für die Cookie-Annahme. `architekturvalidierung.md` (H5, Auflage 1) akzeptiert das Session-Cookie nur unter `/bff/*`; der OpenAPI-Entwurf akzeptiert es direkt auf `/v1/*` und `/api/v1/*`. Das ist ein Widerspruch zwischen zwei Tracks (GAP-UX-02). Frontend-Sicht: Ein Präfix `/bff` mit identischen Schemas genügt (der generierte Client erhält nur eine andere Basis-URL) und macht «Cookie auf `/v1` wird abgelehnt» testbar.
- **F3** BFF-Routen **[V]**, vom Track api in den Vertrag aufzunehmen (GAP-API-03): `GET /bff/auth/login`, `GET /bff/auth/callback`, `POST /bff/auth/logout`, `GET /bff/session` (liefert CSRF-Token und Ablaufzeiten der Sitzung).
- **F4** Das HTML-Dokument enthält keine Inline-Skripte und keine zur Laufzeit injizierte Konfiguration; Laufzeitwerte kommen aus `GET /bff/session` und `GET /api/v1/me`.
- **F5** E2E- und Header-Tests laufen gegen den Produktions-Build hinter dem echten Ingress, nie gegen den Entwicklungsserver (dessen CSP zwangsläufig lockerer ist).

### 6.2 Bausteine

```mermaid
flowchart LR
    subgraph Browser["Browser-Tab (eine Origin)"]
        SH["app: Shell, Router, Berechtigungen"]
        CH["features/chat: Zustandsautomat, Verlauf im RAM"]
        AD["features/admin: Policies, Routes, Audit, Keys, Organisation"]
        DS["ui: Designsystem, Komponenten"]
        I18["i18n: Kataloge DE und EN"]
        API["api: generierter Client, CSRF, Fehlerabbildung"]
        SH --> CH
        SH --> AD
        CH --> DS
        AD --> DS
        CH --> API
        AD --> API
        SH --> I18
    end
    API -->|"HTTPS, Session-Cookie, CSRF-Header"| ING["Ingress: statische Dateien, Sicherheits-Header"]
    ING --> BFF["Gateway: BFF-Routen, Data Plane, Control Plane"]
```

Struktur unter `apps/web` (§12 Monorepo) **[V]**: `src/app` (Shell, Routen, Guards), `src/features/chat`, `src/features/admin/*`, `src/ui`, `src/i18n`, `src/api` (generiert aus `packages/contracts`, in CI auf Drift geprüft), `e2e` (Playwright). Importregeln per Lint: `features/chat` ist das einzige Modul, das Nachrichteninhalte hält; `src/api` kennt keine UI; `features/admin` importiert nichts aus `features/chat`.

Werkzeuge (Versionen und Lizenzen siehe Abschnitt 14 und Track stack): React 19, TypeScript 6.0.x (Antwort auf D-STK-08: einverstanden, bis Lint und Generator TypeScript 7 zulassen), Vite 8, react-router im deklarativen Modus (`BrowserRouter`) ohne `createBrowserRouter`, ohne `<ScrollRestoration>` und ohne View Transitions, weil diese Teile sessionStorage lesen oder beschreiben (Q-16), TanStack Query nur für Metadaten der Admin-Screens, Vitest und Testing Library, Playwright mit axe-core.

### 6.3 State-Management

| Zustand | Inhalt | Ort | Lebensdauer |
|---|---|---|---|
| Chat-Verlauf und Entwurf | Rohtext, Antworten, Vorschau-Ergebnis | ein modul-lokaler Store in `features/chat` (reiner JavaScript-Speicher, keine Persistenz-Middleware) | bis Reload, Tab schliessen, Abmelden, «Verlauf leeren», Organisationswechsel oder Rückkehr aus dem Back/Forward-Cache |
| Einmal-Geheimnisse | neu erstellter API-Key, eingegebenes Provider-Secret | lokaler Zustand der Dialog-Komponente | bis der Dialog schliesst |
| Server-Metadaten | Policies, Audit-Seiten, Usage, Routen | TanStack Query, nur im RAM, ohne Persister | kurze Verweildauer, nach Abmelden geleert |
| Sitzung | Berechtigungen, aktive Organisation, CSRF-Token, Ablaufzeiten | RAM (Antworten von `/bff/session`, `/api/v1/me`) | bis Reload |
| UI-Einstellungen | Sprache, eingeklappter Hinweis | RAM; Sprache zusätzlich serverseitig **[V]** (GAP-UX-07) | Sitzung |

Regeln: **UX-106** Kein Zustand wird in localStorage, sessionStorage, IndexedDB, Cache Storage, Origin Private File System, in Cookies aus JavaScript oder in `history.state` geschrieben (Ausnahme: der Router legt dort nur seinen eigenen Navigationsschlüssel ab; Navigation mit `state` ist verboten); es wird kein Service Worker registriert (§07 User Journey 2 nennt localStorage und IndexedDB; die übrigen Ablagen sind sinngemäss ergänzt, vgl. Bemerkung zu UX-013 im Katalog). Das Verbot gilt ausnahmslos, auch für harmlose Einstellungen: «nichts im Storage» ist als leere Menge prüfbar, «nichts Heikles im Storage» nicht. **UX-107** Chat-Antworten und Einmal-Geheimnisse laufen nicht über den Query-Cache, sondern über direkte Aufrufe mit lokalem Zustand. **UX-108** Bei `pageshow` mit `persisted = true` (Rückkehr aus dem Back/Forward-Cache, Q-06) wird der Chat-Store geleert und die Sitzung neu geprüft. **UX-109** Kein Store hängt an `window`; `console`-Ausgaben mit Inhalten sind per Lint verboten.

### 6.4 Technische Durchsetzung und Prüfung des Speicherverbots

Drei Schichten; keine allein genügt.

**Schicht 1 — statisch (Lint, Abhängigkeiten, Bundle).** ESLint-Kernregeln, als Fehler und Merge-Gate. Auszug (Konfiguration **[V]**):

```js
// apps/web/eslint.config.js (excerpt)
const bannedGlobals = ["localStorage", "sessionStorage", "indexedDB", "caches", "cookieStore",
  "openDatabase", "BroadcastChannel", "SharedWorker"];
export default [{
  rules: {
    "no-restricted-globals": ["error", ...bannedGlobals],
    "no-restricted-properties": ["error",
      ...bannedGlobals.flatMap((name) => ["window", "globalThis", "self"].map((object) => ({ object, property: name }))),
      { object: "navigator", property: "serviceWorker" },
      { object: "navigator", property: "storage" },
      { object: "navigator", property: "sendBeacon" },
      { object: "document", property: "cookie" },
      { object: "document", property: "write" },
      { object: "history", property: "pushState", message: "Use the router; never put content into history state." }],
    "no-restricted-syntax": ["error",
      { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: "HTML rendering is forbidden." },
      { selector: "MemberExpression[property.name=/^(innerHTML|outerHTML|insertAdjacentHTML|srcdoc)$/]", message: "HTML sinks are forbidden." }],
    "no-restricted-imports": ["error", { patterns: ["zustand/middleware", "*persist*", "idb", "idb-keyval",
      "localforage", "dexie", "workbox-*", "i18next-browser-languagedetector", "i18next-http-backend",
      "@sentry/*", "react-markdown", "marked", "dompurify"] }],
    "no-console": "error", "no-eval": "error", "no-implied-eval": "error", "no-new-func": "error",
  },
}];
```

Dazu: `eslint-plugin-react-hooks` (Hook-Regeln als Fehler) und `eslint-plugin-no-unsanitized`. Lint sieht nur eigenen Code. Deshalb zusätzlich (a) eine Sperrliste für Abhängigkeiten im Lockfile (Analytics, Session-Replay, Fehlerreporting, Persistenz-Plugins) und (b) ein **Bundle-Scan** in CI: Das Produktions-Bundle wird nach Storage-, Service-Worker-, Beacon- und HTML-Sink-Bezeichnern durchsucht; jeder Fund in Fremdcode braucht einen begründeten, geprüften Eintrag in einer Ausnahmeliste (T-UX-02). Ausgangslage laut Messung M-UX-2: Das Bundle aus React allein enthält keinen Storage-, Service-Worker- oder Beacon-Bezeichner; `innerHTML` kommt nur in den React-internen Pfaden für `dangerouslySetInnerHTML` und für das Erzeugen von `script`-Elementen vor (beides wird nicht verwendet). react-router enthält dagegen `sessionStorage`-Zugriffe (Q-16); ob sie im deklarativen Modus durch Tree-Shaking aus dem Bundle fallen, ist nicht gemessen **[A]** und wird im Spike UI-03 mit dem Bundle-Scan geprüft. T-UX-02 schlägt bereits beim lesenden Zugriff von `createBrowserRouter` an.

**Schicht 2 — Laufzeit.** CSP ohne externe Quellen (Abschnitt 7.3): `connect-src 'self'` verhindert Abfluss an Dritte auch aus Fremdcode, `worker-src 'none'` verhindert Service Worker, `require-trusted-types-for 'script'` mit `trusted-types 'none'` macht HTML-Senken in unterstützenden Browsern unbenutzbar (Q-07). Abmelden antwortet mit `Clear-Site-Data: "cache", "storage"` (Q-08) **[V]**.

**Schicht 3 — Tests im echten Browser (Playwright, Merge-Gate).** Die Canary-Journey sendet einen synthetischen, hochentropischen Marker durch alle Pfade: Vorschau, erfolgreiche Antwort, Eingabe-Sperre, Antwort-Sperre, Fehler, Kopieren, Verlauf leeren, Organisationswechsel, Abmelden.

| Test | Prüfung | Bezug |
|---|---|---|
| T-UX-01 | Nach der Canary-Journey sind localStorage, sessionStorage, IndexedDB, Cache Storage und OPFS **leer**, es gibt keine Service-Worker-Registrierung; als Cookie existiert nur das Session-Cookie (HttpOnly, ohne Marker). Abfrage über `storageState` mit `indexedDB` und `opfs` (Q-12) sowie direkt im Seitenkontext | T08, UX-013, UX-106 |
| T-UX-02 | Ein Init-Skript protokolliert jeden Aufruf von Storage-, Cache-, Cookie-, Beacon- und Service-Worker-APIs; erwartet werden null Aufrufe (erfasst auch «schreiben und wieder löschen»). Ergänzend Bundle-Scan | UX-106 |
| T-UX-03 | Persistenter Browser-Kontext: nach Journey und Schliessen wird das Profilverzeichnis auf der Platte nach dem Marker durchsucht (UTF-8 und UTF-16). Grenze: komprimierte Ablagen werden so nicht sicher erfasst; deshalb zusätzlich T-UX-01/02 | T08, §07 UX Acceptance |
| T-UX-04 | Netzwerkmitschnitt: alle Requests gehen an die eigene Origin; der Marker erscheint nur im Body der Chat- und Preview-Requests, nie in URL, Query oder Header | UX-054, UX-101 |
| T-UX-05 | Reload, Zurück/Vorwärts, Abmelden: kein Marker im DOM; nach Abmelden zeigt «Zurück» keine Inhalte | UX-015, UX-108 |
| T-UX-06 | Header-Vertrag: CSP exakt wie festgelegt, `no-store` auf HTML und allen API-Antworten, Cookie-Attribute, Einbettung in einen fremden Frame scheitert | UX-057 bis UX-060 |
| T-UX-07 | Aktive Inhalte: Fake-Provider-Antworten mit HTML, Skript, Markdown-Bild, Link, Referenzdefinition für `[PERSON_1]`, Bidi-Steuerzeichen erscheinen als Text; kein zusätzlicher Request, kein Dialog, keine CSP-Verletzung | T13, T-SEC-11, UX-021 bis UX-024 |
| T-UX-08 | Die Journey läuft durch einen zwischengeschalteten Caching-Proxy; weder Proxy noch Browser-HTTP-Cache liefern Inhalte aus dem Cache | UX-061 |
| T-UX-09 | Zwischenablage wird nur nach Klick oder Tastaturauslösung der Kopier-Aktion beschrieben; kein Lesezugriff | UX-022 |
| T-UX-10 | Zustandsändernder Request ohne CSRF-Token wird abgelehnt; nach Organisationswechsel in Tab A scheitert Senden in Tab B und die UI zeigt `error.session` | UX-059, RISK-API-06 |
| T-UX-11 | Ein provozierter Renderfehler mit Marker im Verlauf erzeugt keinen ausgehenden Request und keine Konsolenausgabe mit Marker | UX-056 |
| T-UX-12 | Im Zustand blocked existiert keine Aktion, die einen Chat-Request auslöst; geprüft über den Accessibility-Baum und den Netzwerkmitschnitt | UX-020 |
| T-UX-13 | Je Rolle entspricht die sichtbare Navigation der Matrix 3.3; direkte URL eines fremden Screens zeigt «Kein Zugriff» und lädt keine Daten | UX-002, T06 |
| T-UX-14 | Einmalige Anzeige: nach Schliessen des Dialogs ist der Schlüssel weder im DOM noch in einem Client-Cache noch über die API abrufbar | UX-047, UX-107 |

T-UX-01 bis T-UX-07 konkretisieren T-SEC-11 des Threat Models und den Browser-Teil von T08. Sie laufen in Chromium und Firefox, T-UX-01, -04, -05, -07 zusätzlich in WebKit **[A]**.

### 6.5 API-Client und Fehlerbehandlung

Der Client wird aus dem OpenAPI-Vertrag generiert (§02 Stack-Vorschlag); Werkzeugwahl beim Track stack. Ein einziger Wrapper setzt für jeden Aufruf `credentials: "same-origin"`, `cache: "no-store"`, `redirect: "error"`, `referrerPolicy: "no-referrer"` und bei zustandsändernden oder rohtexttragenden Aufrufen den Header `X-CSRF-Token`. Er bildet Fehler über `code` und `details.reason` auf Katalogschlüssel ab (4.3), wiederholt Chat-Aufrufe nie automatisch und protokolliert nichts. Eine Fehlergrenze (Error Boundary) zeigt bei Renderfehlern eine generische Meldung mit «Neu laden»; es gibt im MVP kein Client-Fehlerreporting, auch kein inhaltsfreies (GAP-UX-08).

## 7. Sicherheit im Browser

### 7.1 Darstellung von Antworten: Text, kein HTML, kein Markdown

- **Escaping [S]:** «UI escaped Text, kein ausführbares HTML» (§03 Output), «kein HTML-Rendering» (§07 User Journey 4). Umsetzung: Antworten werden ausschliesslich als Textknoten über JSX ausgegeben (`white-space: pre-wrap`); `dangerouslySetInnerHTML` und DOM-HTML-Senken sind per Lint und Trusted Types gesperrt (6.4).
- **Markdown: nein im MVP [V]** (ADR-UX-01; deckt sich mit E-07 des Threat Models). Begründung: (1) Markdown-Bilder und -Links sind ein Exfiltrationskanal für eine manipulierte Modellantwort (RISK-SEC-14) und widersprechen «keine externen Bilder, kein automatisches Link-Prefetch». (2) Die Platzhalter-Syntax `[PERSON_1]` ist in Markdown zugleich eine Link-Referenz: Eine Antwort, die eine passende Referenzdefinition enthält, würde den Platzhalter in einen Link auf eine fremde Adresse verwandeln (nachgestellt mit einem verbreiteten Parser, Messung M-UX-3; Fixture in T-UX-07). (3) Jeder Parser ist zusätzliche Lieferkette und Angriffsfläche in genau dem Pfad, der nicht vertrauenswürdige Inhalte verarbeitet. (4) §03 und §07 verlangen escapeten Text. Preis: Listen, Hervorhebungen und Codeblöcke erscheinen als Rohzeichen. Milderung ohne Interpretation: serverseitige Systemvorlage (§06) mit der Anweisung, in reinem Text zu antworten **[V]**. Ein späterer, selbst geschriebener Formatierer für eine kleine feste Teilmenge (Absätze, Listen, Codeblöcke; keine Links, Bilder, HTML) ist nach eigenem Security-Review denkbar.
- **URLs [V]:** URLs in Antworten und Eingaben bleiben Text und werden nicht verlinkt; damit entfallen `javascript:`-Schemata, Referrer und Prefetch. **Steuerzeichen [V]:** Bidi- und unsichtbare Steuerzeichen in Antworten werden sichtbar ersetzt (z. B. als «[U+202E]»), damit Text nicht optisch umgestellt werden kann (LT-07 im Threat Model).

### 7.2 Keine externen Ressourcen, keine Fremdanalyse

Keine externen Bilder, Schriften, Skripte, Stylesheets, kein Prefetch (§07 User Journey 4, UX Acceptance). Umsetzung: Systemschriften statt Webfonts, Symbole als gebündelte SVG, kein `<link rel="prefetch|preconnect|dns-prefetch">`, `X-DNS-Prefetch-Control: off`, CSP `default-src 'none'`. Keine Third-Party-Analytics, kein Session-Replay, kein Crash-Reporting (§07 UX Acceptance): Sperrliste für Abhängigkeiten, `connect-src 'self'`, Netzwerk-Assertion T-UX-04. Produktmetriken (§01 Kommerzielle Hypothese) stammen ausschliesslich aus serverseitigen Metadaten.

### 7.3 Antwort-Header

Gesetzt von der Komponente, die HTML und API ausliefert (H5, Auflage 5); geprüft in T-UX-06. Abgleich der Werte mit `threat-model.md`, Abschnitt 9.3.

| Header | Wert [V] | Zweck, Bezug |
|---|---|---|
| `Content-Security-Policy` | `default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; worker-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types 'none'` | keine externen Quellen, keine Inline-Skripte und -Styles (§07 UX Acceptance). `worker-src` ausdrücklich, weil es sonst auf `script-src` zurückfällt (Q-07). Trusted Types sind erst seit 2026 in allen grossen Browsern verfügbar (Q-07) und daher zweite Verteidigungslinie |
| `X-Frame-Options` | `DENY` | Clickjacking-Schutz für ältere Browser, zusätzlich zu `frame-ancestors 'none'` |
| `Cache-Control` | `no-store` für HTML und alle API-Antworten (§06); gehashte Skript- und Style-Dateien dürfen `public, max-age=31536000, immutable` tragen | sie enthalten keine Nutzdaten; präzisiert die Bemerkung zu UX-058 |
| `Referrer-Policy` | `no-referrer` | keine Pfade an Dritte |
| `X-Content-Type-Options` | `nosniff` | keine Typ-Umdeutung |
| `Cross-Origin-Opener-Policy`, `Cross-Origin-Resource-Policy` | `same-origin` | Isolation gegen fremde Fenster und Einbettung |
| `Permissions-Policy` | Kamera, Mikrofon, Standort, Zahlung, USB und Lesen der Zwischenablage gesperrt | Funktionsumfang minimieren; genaue Direktiven: UNVERIFIZIERT (Modellwissen), im Spike gegen die Zielbrowser prüfen |
| `Clear-Site-Data` | `"cache", "storage"` in der Antwort auf Abmelden | Q-08 |

HSTS und TLS-Parameter gehören dem Track infra. `style-src 'self'` verbietet `style`-Attribute im Markup; per Skript gesetzte Einzel-Eigenschaften bleiben erlaubt (Q-07). React setzt Styles im geprüften Bundle über Einzel-Eigenschaften (M-UX-2, statischer Befund); ob Anwendung und UI-Bibliothek zur Laufzeit ohne `'unsafe-inline'` auskommen, weist der Spike UI-03 im Browser nach.

### 7.4 Sitzung, Cookies, CSRF aus Sicht des Browsers

- **Keine Tokens im Browser [S]** (§04 Auth: «OIDC Code + PKCE, keine Tokens im localStorage»). Im BFF-Muster sieht JavaScript weder ID- noch Access-Token; die SPA kennt nur das CSRF-Token im RAM.
- **Cookie [V, Abgleich Track sec]:** `__Host-gw_session`, `Secure`, `HttpOnly`, `Path=/`, ohne `Domain` (Präfix-Regeln Q-13). Aus Frontend-Sicht ist `SameSite=Strict` für das Session-Cookie möglich, weil die statische Shell ohne Cookie lädt und alle folgenden Aufrufe von derselben Site ausgehen; nur das kurzlebige Cookie des Login-Vorgangs braucht `Lax`, damit es beim Rücksprung vom IdP mitgesendet wird (Q-13). Der Threat-Model-Entwurf (Abschnitt 9.3) nennt `Lax`, für die Admin-UI nach Möglichkeit `Strict`; da Webchat und Admin-UI dieselbe Sitzung nutzen, genügt aus Frontend-Sicht `Strict` für beide. Entscheid beim Track sec.
- **CSRF [S: §04, §07]:** Synchronizer-Token **[V]**: `GET /bff/session` liefert ein an die Sitzung gebundenes Token; die SPA hält es im RAM und sendet es als `X-CSRF-Token`. Kein Double-Submit-Cookie, weil die SPA dafür `document.cookie` lesen müsste (in 6.4 gesperrt). Serverseitig zusätzlich Prüfung von `Origin` bzw. `Sec-Fetch-Site` (Threat Model 9.3, Q-14). **UX-110:** Das Token wird beim Organisationswechsel ungültig (Sitzungsrotation gemäss API-Entwurf); so scheitert ein Senden aus einem zweiten Tab, der noch die alte Organisation anzeigt, statt unter fremder Policy zu laufen (RISK-API-06, T-UX-10).
- **Sitzungsablauf:** Vorschlag des Tracks sec: 30 Minuten Inaktivität, 8 Stunden absolut. **UX-111 [V]:** Die UI warnt mindestens zwei Minuten vor Ablauf in einem Dialog mit «Sitzung verlängern» (WCAG 2.2, Erfolgskriterium 2.2.1 Timing Adjustable). Läuft die Sitzung dennoch ab, bleibt der Entwurf sichtbar, bis die Person «Neu anmelden» wählt; die Anmeldung ist eine volle Navigation und löscht den Verlauf (Text `error.session`). Die absolute Laufzeit lässt sich nicht verlängern; die Warnung davor nennt deshalb nur «Entwurf jetzt kopieren oder abschliessen». Ob das für 2.2.1 genügt, wird im manuellen Audit (8.3) bewertet **[A]**.

### 7.5 Kopieren und Eingabefeld

- **Copy nur auf bewusste Aktion [S]** (§07 User Journey 4): `navigator.clipboard.writeText` ausschliesslich im Klick- oder Tastatur-Handler der Kopier-Schaltfläche; kein automatisches Kopieren, kein Lesen der Zwischenablage, keine Manipulation von `copy`-Ereignissen. Rückmeldung «Kopiert» als Statusmeldung. Die UI verspricht kein nachträgliches Leeren der Zwischenablage.
- **Eingabefeld-Härtung [V] (UX-112):** `autocomplete="off"` (verhindert das Ablegen von Formulardaten in der Sitzungs-History, Q-05), `spellcheck="false"` (Browser können den Feldinhalt zur Rechtschreibprüfung an Dritte senden, Q-05; Entscheid Abschnitt 15, Punkt 5), `translate="no"` auf Verlauf und Eingabe gegen browsereigene Seitenübersetzung über Fremddienste. Kein Entwurfsspeicher, kein Wiederherstellen nach Absturz. D1: Die ganze Konsole trägt `translate="no"` und `<meta name="google" content="notranslate">`, weil sie nur Deutsch anbietet (Sprachwahl offen, GAP-UX-07); der Browser bietet deshalb auch für die Bedienelemente keine Übersetzung an. Eingabe, Verlauf, Vorschau und die eigenen Begriffe der Richtlinie tragen den Schutz zusätzlich selbst (`translate="no"`, Klasse `notranslate`), damit er auch ohne die Angabe am Dokument gilt. Eingabefeld und Begriffsfeld tragen ausserdem `writingsuggestions="false"` gegen die Schreibvorschläge des Browsers.

### 7.6 Restrisiken auf dem Endgerät (RISK-UX-01)

Nicht durch die Anwendung beherrschbar und deshalb im Hinweistext 4.5 und in den Nutzungshinweisen genannt: Browser-Erweiterungen mit Seitenzugriff, Zwischenablage-Verlauf und geräteübergreifende Zwischenablage des Betriebssystems, Bildschirmfotos und Bildschirmfreigabe, Entwicklerwerkzeuge, Auslagerungsdateien und Speicherabbilder, vom Nutzer wieder eingeschaltete Rechtschreib- oder Übersetzungsdienste, Schreibhilfen und KI-Assistenten von Browser oder Betriebssystem, die Feldinhalte oder den Seiteninhalt lesen (`writingsuggestions="false"` schaltet nur die Schreibvorschläge des Browsers ab, soweit er das Attribut kennt), kompromittierte Geräte (§02 Trust Boundaries: Client ist ein eigener Vertrauensbereich).

## 8. Barrierefreiheit

### 8.1 Ziel

WCAG 2.2 Stufe AA als Ziel (§07 UX Acceptance); Bezugsfassung: W3C Recommendation vom 12.12.2024 (Q-01). Vorschlag zur Verbindlichkeit (Bemerkung zu UX-051): automatisierte Prüfung ohne Befund der Stufen A und AA als Merge-Gate, dokumentiertes manuelles Audit mit Abweichungsliste vor dem Release Candidate. Eine Konformitätsaussage nach aussen erfolgt nur auf Basis eines Audits (keine Zertifizierungsbehauptungen, §04 Grenzen). Der IdP-Login liegt ausserhalb der Anwendung; 3.3.8 Accessible Authentication ist Auswahlkriterium für den IdP (ADR-002).

### 8.2 Kriterien für die Kernkomponenten

| Komponente | Konkrete Anforderung | WCAG 2.2 |
|---|---|---|
| App-Shell, Navigation | Sprunglink zum Inhalt, Landmarken, `aria-current` am aktiven Eintrag, Seitentitel je Screen, `lang` gemäss UI-Sprache, Hilfe immer an derselben Stelle | 2.4.1, 1.3.1, 2.4.2, 3.1.1, 3.2.6 |
| Eingabefeld Webchat | sichtbare, dauerhafte Beschriftung; Enter fügt Zeilenumbruch ein, Senden über Schaltfläche oder Strg/Cmd+Enter **[V]**; Zeichenzähler als Text, Warnung vor Erreichen des Limits über `aria-describedby` | 1.3.1, 2.1.1, 3.3.2, 4.1.2 |
| Statuswechsel checking / processing | eine höfliche Live-Region (`role="status"`), die den Wechsel einmal meldet («Lokale Prüfung und Verarbeitung laufen», «Antwort erhalten»); die Laufzeit wird nicht fortlaufend vorgelesen; Fokus bleibt, wo er ist | 4.1.3 |
| Sperr- und Fehlerkarte | `role="alert"`; Titel als Überschrift; Symbol plus Text, nie nur Farbe; Request-ID als Text mit Kopier-Schaltfläche; nach «Text bearbeiten» liegt der Fokus im Eingabefeld | 4.1.3, 1.4.1, 3.3.1, 3.3.3, 2.4.3 |
| Verlauf | geordnete Liste von Nachrichten mit Absender und Zeit als Überschrift oder Gruppenname; neue Antwort wird nicht automatisch fokussiert; Platzhalter haben einen zugänglichen Namen («Platzhalter Person 1») | 1.3.1, 2.4.6, 4.1.2 |
| Kopier- und Symbol-Schaltflächen | zugänglicher Name, Zielfläche mindestens 24 x 24 CSS-Pixel, Projektziel 44 x 44 **[V]** | 4.1.2, 2.5.8 |
| Fokus | immer sichtbar, mindestens 3 px breit und 3:1 Kontrast zur Umgebung **[V]**; fixierte Kopf- und Eingabebereiche dürfen das fokussierte Element nicht verdecken (`scroll-padding`) | 2.4.7, 2.4.11, 1.4.11 |
| Statusanzeigen (erlaubt, pseudonymisiert, geschwärzt, gesperrt, Fehler) | Textbezeichnung plus Symbol plus Farbe; Text 4.5:1, Symbole und Rahmen 3:1, in hellem und dunklem Schema gemessen | 1.4.1, 1.4.3, 1.4.11 |
| Dialoge (Schlüsselanzeige, Freigabe, Export, Sitzungsablauf) | benannter modaler Dialog, Fokus beim Öffnen im Dialog und beim Schliessen zurück am Auslöser, Esc schliesst; Ausnahme Schlüsselanzeige: Esc führt zur Rückfrage statt zum Verlust | 2.1.2, 2.4.3, 4.1.2, 3.3.4 |
| Rule Builder | je Regel eine Gruppe mit Legende; native Auswahl- und Optionsfelder; keine Bedienung nur per Ziehen (Reihenfolge ist fachlich bedeutungslos, da die Priorität fest ist, §03 Policy-Format); gesperrte Mindestregeln als Text «Plattform-Mindestregel, nicht änderbar», nicht nur ausgegraut | 1.3.1, 2.5.7, 1.4.1, 4.1.2 |
| Versionsvergleich | Tabelle mit Spaltenköpfen; Änderung als Wort («gelockert», «verschärft», «neu», «entfernt», «unverändert»), nicht nur farblich | 1.3.1, 1.4.1 |
| Audit-Tabelle | echte Tabelle mit Beschriftung und Kopfzellen; Sortierzustand über `aria-sort`; «Weitere laden» statt endlosem Scrollen, Ergebnis als Statusmeldung; unter 768 px Kartenansicht je Eintrag | 1.3.1, 4.1.3, 1.4.10 |
| Formulare (Keys, Routen, Einladungen) | Beschriftung, Pflichtangabe als Text, Fehler am Feld und als Zusammenfassung mit Sprungzielen, Eingaben bleiben erhalten, Bestätigung vor unumkehrbaren Aktionen (Widerruf, Aktivierung) | 3.3.1, 3.3.2, 3.3.3, 3.3.4 |
| Dashboard | jede Grafik hat eine gleichwertige Datentabelle; Kennzahlen als Text | 1.1.1, 1.4.1 |
| Allgemein | Umbruch ohne horizontales Scrollen bei 320 CSS-Pixel Breite (Tabellen ausgenommen), Zoom 200 %, Textabstände, `prefers-reduced-motion`, erzwungene Farben | 1.4.10, 1.4.4, 1.4.12 |

### 8.3 Teststrategie

- **Automatisiert, Merge-Gate:** axe-core über `@axe-core/playwright` mit den Tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa` (Q-03) auf jedem Screen, in jedem Zustand des Webchats (idle, laufend, Antwort, gesperrt, Fehler, offene Dialoge), in beiden Sprachen und beiden Farbschemata (**T-UX-15**). Tastatur-Journeys ohne Zeigegerät für Webchat, Policy-Freigabe, Schlüsselerstellung und Audit-Export (**T-UX-16**). Komponententests fragen Elemente über Rolle und Namen ab. Ein Skript rechnet die Kontraste aller Farbpaare der Design-Tokens nach (**T-UX-17**).
- **A11y-Lint:** `eslint-plugin-jsx-a11y` deklariert nur ESLint bis Version 9 und hat seit 26.10.2024 kein Release (Q-04; Befund B-02 des Tracks stack). Antwort auf D-STK-09: einverstanden mit «ESLint 10 ohne A11y-Plugin, axe als Gate»; eine Lint-Alternative wird in UI-03 mitgeprüft.
- **Manuell, je Release Candidate und vor Pilot:** Screenreader-Durchgang der Kern-Journeys mit zwei Kombinationen **[A]** (NVDA mit Firefox, VoiceOver mit Safari), reine Tastaturbedienung, Zoom 200 % und 400 %, erzwungene Farben, reduzierte Bewegung. Ergebnis als Protokoll mit Abweichungsliste im Repo. Automatisierte Prüfungen erkennen nicht alle Verstösse (Q-03); das manuelle Audit ist deshalb nicht ersetzbar.

## 9. Sprache, Formate, responsives Verhalten

- **Sprachen:** Deutsch und Englisch zum Start, französische UI später (§07 Navigation); die Erkennungssprachen sind davon unabhängig. Alle Texte liegen in typisierten Katalogen im Bundle (kein Nachladen über Netz-Backends, kein Sprachdetektor mit Storage-Zugriff, siehe Sperrliste 6.4). Bibliothek: i18next mit react-i18next (Track stack); eine dritte Sprache ist ein weiterer Katalog ohne Komponentenänderung (UX-005).
- **Sprachwahl:** erste Wahl aus den Browser-Sprachen (Deutsch bei `de*`, sonst Englisch), Umschalter in der Kopfzeile; Persistenz nur serverseitig (GAP-UX-07). `lang` am Dokument folgt der UI-Sprache. Nutzertexte und Antworten tragen keine Sprachauszeichnung, da ihre Sprache nicht verlässlich bekannt ist.
- **Deutsche Texte:** Schweizer Rechtschreibung, Anrede «Sie», kurze handlungsorientierte Sätze. **T-UX-18** prüft in CI: gleiche Schlüsselmenge in allen Katalogen (UX-004), kein scharfes S im deutschen Katalog, keine verbotenen Aussagen (Liste aus §12 Definition of Done und Charter: «anonym», «zertifiziert», «garantiert», «vollständig geschützt» und ihre englischen Entsprechungen) ohne geprüfte Ausnahme.
- **Formate:** `Intl` mit Locale `de-CH` für die deutsche und `en-CH` für die englische UI **[V]**. Gemessen (Node 22.23.5, ICU 78.3): Zahl `1'234'567.89`, Betrag `CHF 1'234.50`, Datum mit Uhrzeit `14.12.2026, 14:05:09` bzw. `14 Dec 2026, 14:05:09`. `dateStyle: "short"` liefert in `de-CH` ein zweistelliges Jahr (`14.12.26`); das Format wird deshalb mit expliziten Feldern auf vierstelliges Jahr festgelegt. Das Tausendertrennzeichen kann je Browser-Version ein anderes Apostroph-Zeichen sein; Tests vergleichen deshalb gegen `Intl` und nicht gegen feste Zeichenketten. Zeiten werden in der Zeitzone des Browsers mit Angabe der Zone gezeigt; Exporte tragen UTC im ISO-8601-Format (§05: UTC timestamps). Beträge aus `estimated_cost_minor` und `currency` (§05) werden als «geschätzt» beschriftet.
- **Responsiv (§07 UX Acceptance):** Prüfbreiten 390, 768 und 1280 CSS-Pixel sowie 320 für den Umbruch **[V]** (Bemerkung zu UX-052). Webchat: voller Funktionsumfang ab 320. Admin: Navigation als Menü unter 1024; Tabellen als Karten unter 768; Versionsvergleich unter 768 untereinander statt nebeneinander. Keine Funktion ist auf einer Breite unerreichbar.
- **Unterstützte Browser [A]:** jeweils aktuelle und vorherige Hauptversion von Chrome, Edge, Firefox (inklusive ESR) und Safari; Entscheid Abschnitt 15, Punkt 9.

## 10. Admin-UX-Risiken

| ID | Risiko | Gegenmassnahme in der UI | Serverseitiges Gegenstück | Bezug |
|---|---|---|---|---|
| RISK-UX-02 | Eine Lockerung wird übersehen oder falsch verstanden (z. B. «höherer Schwellenwert» wirkt wie strenger, ist aber lockerer) | Die Einstufung «gelockert / verschärft / nicht vergleichbar» kommt vom Server und wird je Zeile als Wort plus als Banner mit Anzahl gezeigt; «nicht vergleichbar» gilt als Lockerung; Schwellen werden als benannte Stufen mit Erklärtext statt als freie Zahl angeboten **[V]**, solange ihre Bedeutung offen ist (GAP-A03) | deterministische Lockerungsdefinition (Threat Model 9.5), INV-32 | §03 Policy-Format, GAP-A08 |
| RISK-UX-03 | Vier-Augen-Prinzip wird formal erfüllt, aber die zweite Person sieht nicht, was sie freigibt | Freigabeansicht zeigt den Diff gegen die **jetzt** aktive Version, Digest, Autor (pseudonym) und Geltungsbereich; hat sich die aktive Version seit der Anforderung geändert, wird das angezeigt und die Freigabe neu berechnet; eigene Entwürfe sind nicht freigebbar (Schaltfläche fehlt, Text erklärt warum) | `policy:approve`, Autor ungleich Freigeber, `If-Match` (§06) | §04 Rollen, T09 |
| RISK-UX-04 | Diff ist unvollständig (globale Felder wie Sprachen, `uncertain`, `output_mode` fehlen) oder nur farblich | Struktureller Diff je Regel und je globalem Feld, unabhängig von Reihenfolge; Änderungsart als Wort; unveränderte Zeilen ausblendbar, nie die geänderten | Vergleichsendpunkt (GAP-API-12) | §07 Admin Screens |
| RISK-UX-05 | Plattform-Mindestregeln wirken editierbar oder werden unbemerkt unterschritten | Mindestregeln stehen gesperrt und beschriftet in derselben Tabelle; Auswahlfelder bieten nur Werte an, die das Minimum einhalten; Serverfehler `PLATFORM_MINIMUM_VIOLATION` wird am betroffenen Feld erklärt | Clamp und Ablehnung im Policy Compiler | §03 Policy-Format, §07, GAP-A07 |
| RISK-UX-06 | Rollback wird als harmlos verstanden, ist aber eine Lockerung | Rollback heisst «Frühere Version erneut aktivieren» und durchläuft denselben Vergleich und dieselbe Freigabe | Rollback als neue Aktivierung (§07), T-SEC-18 | GAP-B11 |
| RISK-UX-07 | Simulation oder Verbindungstest wird zum Kanal für echte Texte | Simulation ist als «nur synthetische Texte» beschriftet, sendet nie an ein Modell und hat keine «Senden»-Aktion; der Verbindungstest verwendet einen festen, nicht editierbaren Text und zeigt nur Erreichbarkeit und Latenz | Preview ohne Provideraufruf (§06); Test-Endpunkt fehlt (GAP-API-01) | §03, §07 |
| RISK-UX-08 | CSV-Export führt in Tabellenprogrammen Formeln aus | Export wird serverseitig erzeugt; UI bietet zusätzlich JSON Lines für maschinelle Weiterverarbeitung; Exportdialog nennt Zeitraum, Filter, Zeilenzahl und «enthält keine Texte» | Neutralisierung: alle Felder in Anführungszeichen, Felder mit führendem `=`, `+`, `-`, `@`, Tabulator, Wagenrücklauf oder Zeilenumbruch (auch Vollbreite-Varianten) erhalten ein Präfix (Q-02); zusätzlich Zeichenvorrat frei benannter Felder (Alias, Kontoname) bei der Eingabe einschränken; Test mit Formel-Fixtures (**T-UX-19**) | §07 Admin Screens, UX-044 |
| RISK-UX-09 | Dashboard oder Audit werden zum Leistungs- oder Verhaltensprofil einzelner Personen | Dashboard ohne Dimension «Person», kleinste Zeiteinheit Tag, Team-Aufschlüsselung nur ab Mindestgruppengrösse **[V]** (GAP-UX-06); Audit-Tabelle zeigt die Spalten aus §07 und standardmässig keinen Akteur, bietet weder Sortierung noch Gruppierung nach Akteur; neutrale Beschriftung («Anteil gesperrter Anfragen», nicht «Verstösse») | Usage-API ohne Personenbezug; Audit-Zugriff wird protokolliert (§04) | §07 Dashboard, §01 Nicht-Ziele, GAP-A19, GAP-B26 |
| RISK-UX-10 | Einmal angezeigter Schlüssel geht verloren oder wird mitgelesen | Schlüssel standardmässig verdeckt mit «Anzeigen»; Schliessen erst nach Bestätigung; Hinweis auf Zwischenablage; nach Verlust führt die UI zu «Rotieren» | nur Präfix und Digest gespeichert (§04) | §07 Admin Screens |
| RISK-UX-11 | Angaben zu Region und Vertrag einer Route werden als technische Garantie gelesen | Beschriftung «dokumentierte Region (gemäss Vertrag, technisch nicht überprüft)»; ungeprüfte Routen sind sichtbar deaktiviert | Route ohne Prüfung bleibt deaktiviert (§09) | §07, §08 Varianten, §09 |
| RISK-UX-12 | Rechteänderungen in «Organisation» führen zu Selbstausschluss oder zu stiller Rechteausweitung | Bestätigung mit Vorher/Nachher der Rollen; der letzte Tenant owner kann sich nicht entfernen; Rollen, die sich für das Vier-Augen-Prinzip ausschliessen, werden gekennzeichnet | Autorisierung und Audit jeder Mutation (§06) | §04 Rollen, GAP-API-02 |

## 11. UI-Bibliothek, Designsystem, Komponenten

### 11.1 Empfehlung

Anforderungen: zugängliche, ungestylte Primitive; lokal gebündelt ohne externe Ressourcen; lauffähig unter der CSP aus 7.3; DE/EN (später FR) für eingebaute Texte; überschaubare Lieferkette. Versionen und Lizenzen laut npm-Registry (Abschnitt 14); die Lizenzbewertung liegt beim Track stack.

| Kandidat | Version, Lizenz | Bewertung |
|---|---|---|
| React Aria Components | 1.23.0, Apache-2.0 | breite Abdeckung inklusive Tabelle, Dialog, Auswahl, Datumsfelder; eingebaute Übersetzungen für 36 Sprachräume, darunter Deutsch, Englisch, Französisch und Italienisch (Q-15; `de-CH` ist nicht eigens aufgeführt, Rückfall auf Deutsch zu prüfen); 8 direkte Abhängigkeiten |
| Base UI (`@base-ui/react`) | 1.9.0, MIT | ungestylte Primitive, 5 direkte Abhängigkeiten; jüngeres Projekt (erstes stabiles Release laut Track stack 12/2025) |
| Radix UI (`radix-ui`) | 1.8.4, MIT | verbreitet; 55 direkte Abhängigkeiten; ob Dialog-Komponenten zur Laufzeit `<style>`-Elemente einfügen und damit an `style-src 'self'` scheitern: UNVERIFIZIERT (Modellwissen) |
| Headless UI | 2.2.10, MIT | kleiner Komponentenumfang (keine Tabelle, keine Datumsfelder) |

**Empfehlung [V] (ADR-UX-03):** React Aria Components als Primitive, eigenes schlankes Designsystem darüber. Styling mit statischem CSS (CSS-Module und Custom Properties), kein CSS-in-JS zur Laufzeit. Schrift: Systemschriften, keine Webfonts. Symbole: kleine Auswahl als SVG im Bundle. Keine Diagrammbibliothek im MVP: Kennzahlen, Tabellen und einfache Balken aus eigenem SVG/CSS. Vorbehalt: Der Spike UI-03 muss zeigen, dass die Bibliothek unter der Ziel-CSP (inklusive Trusted Types) ohne Ausnahme läuft, keinen Request an fremde Hosts auslöst und der Bundle-Scan sauber ist; sonst Base UI als Ersatz.

Design-Tokens: Farbrollen (Grund, Fläche, Text, Marke, Fehler, Fokus) für helles und dunkles Schema nach `prefers-color-scheme`, 4-px-Raster, Schaltflächen und Felder mindestens 48 px hoch, kleine Verwaltungsaktionen (Symbol-Schaltflächen) mindestens 44 x 44 px, Fokusring 3 px. Die Oberfläche folgt verbindlich dem Hausstil des Auftraggebers (Charter §9 und §12); die Werte sind inzwischen in `docs/ux/designsystem/tokens.css` festgelegt und in `docs/ux/designsystem/tokens-und-kontrastnachweis.md` nachgerechnet. Offen bleibt nur die Freigabe dieser Veröffentlichung durch den Owner (Abschnitt 15, Punkt 10).

### 11.2 Komponentenliste

| Gruppe | Komponenten | Verwendung |
|---|---|---|
| Struktur | AppShell, NavList, SkipLink, PageHeader, OrgIndicator, LanguageSwitch, AccountMenu | alle Screens |
| Rückmeldung | StatusBadge (fünf Entscheidungen), InlineNotice, AlertCard (gesperrt, Fehler), StatusRegion (Live-Region), ProgressLine mit Laufzeit, EmptyState, ErrorBoundaryView | Webchat, Admin |
| Eingabe | Button, IconButton, TextField, TextArea mit Zähler, Select, Checkbox, RadioGroup, DateTimeRangeField, SecretField (nur schreibbar), FormErrorSummary | alle Formulare |
| Überlagerung | Dialog, ConfirmDialog, OneTimeSecretDialog, SessionExpiryDialog, Tooltip (nicht für wesentliche Information) | Keys, Freigabe, Export |
| Daten | DataTable mit Karten-Variante, CursorPager («Weitere laden»), FilterBar, KeyValueList, CopyableId, KpiTile, BarList mit Datentabelle | Audit, Dashboard, Routes |
| Fachlich | ChatTranscript, ChatMessage, PlaceholderToken, CategoryList, DeviceNotice, Composer, PreviewPanel, RuleTable, RuleRow (editierbar, gesperrt), PolicyDiffTable, LooseningBanner, ApprovalPanel, SimulationPanel, RouteTestPanel | Webchat, Policies, Routes |

## 12. Lücken und Widersprüche der Spec aus UX-Sicht

| ID | Befund | Spec-Stellen | Vorschlag |
|---|---|---|---|
| GAP-UX-01 | Zustände checking und processing sind bei einem synchronen Aufruf ohne Streaming im Browser nicht unterscheidbar | §07 User Journey 3, §06 Data Plane, §03 Output | MVP: kombinierte, ehrliche Anzeige; Statuskanal als Option (ADR-UX-02) |
| GAP-UX-02 | Für cookie-authentisierte Aufrufe existieren zwei unvereinbare Entwürfe (nur `/bff/*` gegenüber direkt auf `/v1` und `/api/v1`); §06 kennt nur Bearer | §04 Auth, §06, §07 UX Acceptance | in ADR-009 entscheiden; Frontend-Empfehlung Präfix `/bff` mit identischen Schemas |
| GAP-UX-03 | «Platzhalter erklären» ohne Zuordnung: Die Chat-Antwort enthält keine transformierte Fassung der eigenen Nachricht, nur die Vorschau; Vorschau und Versand können sich unterscheiden | §07 User Journey 4, §06 Data Plane und Preview, §03 Transformation | optionales Feld mit der gesendeten Fassung der letzten Nutzernachricht in der BFF-Antwort prüfen (Punkt 4) |
| GAP-UX-04 | Umgang mit gesperrten Nachrichten im clientseitigen Verlauf und Verhalten bei Mehrturn-Gesprächen ist nicht beschrieben | §06 («Alle Texte inkl. Verlauf werden geprüft»), §07 User Journey 2–3 | UX-103; Mehrturn gemäss ADR-019 |
| GAP-UX-05 | Nutzungshinweise: Inhalt, Fassung, Bestätigungspflicht und Protokollierung fehlen; kein Endpunkt | §07 User Journey 1, §09 Kundendokumentation (Acceptable Use) | UX-102; Text je Mandant pflegbar |
| GAP-UX-06 | «Nur aggregierte Werte» ohne Mindestgruppengrösse, ohne Aussage zu Team-Aufschlüsselung und zur Sichtbarkeit des pseudonymen Akteurs im Audit | §07 Dashboard und Audit, §04 Audit, §05 `teams` | Mindestgruppengrösse festlegen; Akteur im Audit standardmässig nicht zeigen |
| GAP-UX-07 | Sprachwahl-Mechanismus und Speicherort der Einstellung fehlen; Browser-Storage ist ausgeschlossen | §07 Navigation, §07 User Journey 2 | serverseitige Einstellung je Identität oder Sitzung |
| GAP-UX-08 | «Kein Chat-Crash-Reporting»: offen, ob inhaltsfreie Fehlerzähler der UI zulässig sind | §07 UX Acceptance, Leitplanke Telemetrie | MVP ohne jedes Client-Reporting; später nur serverseitiger Zähler ohne Freitext |
| GAP-UX-09 | Policy admin hat laut Scope-Vorschlag keinen Zugriff auf aggregierte Blockraten, braucht sie aber zur Abstimmung der Regeln; ein Rückkanal für Fehlblockaden fehlt | §04 Rollen, §07 Dashboard, §01 Metriken («falsch positive Entscheidungen») | aggregierte Privacy-Kennzahlen für `policy:read`; inhaltsfreie Meldung «Fehlblockade» mit Request-ID (Punkt 11) |
| GAP-UX-10 | Verhalten bei Sitzungsablauf im Webchat (Verlust des Entwurfs, Warnung, Verlängerung) ist nicht beschrieben | §04 Auth, §07 User Journey 2 | UX-111 |
| GAP-UX-11 | Eingabelimit in der UI nicht darstellbar: §06 nennt 64 KiB Payload und 30 Nachrichten, aber kein Zeichen- oder Tokenlimit je Nachricht | §06 Data Plane, §02 Request Lifecycle 2 | Limit über `GET /v1/models` oder `/api/v1/me` ausliefern (vgl. GAP-API-18) |
| GAP-UX-12 | «Responsive», «klare Fokuszustände», «kontrastreich» und unterstützte Browser sind nicht quantifiziert | §07 UX Acceptance | Werte aus Abschnitt 8.2 und 9 übernehmen |
| GAP-UX-13 | Schutz vor Abfluss durch Browser-Funktionen (Rechtschreibprüfung über Fremddienste, Seitenübersetzung, Formular-Wiederherstellung) fehlt | §07 User Journey 2, UX Acceptance | UX-112 |

## 13. ADR-Kandidaten

| Kennung | Thema | Empfehlung |
|---|---|---|
| ADR-009 (bestehend) | Frontend und Web-Session | Vite-SPA + BFF mit Auflagen F1–F5 (6.1), Speicherverbot und Durchsetzung (6.3, 6.4), CSRF-Token über `/bff/session` (7.4) |
| ADR-UX-01 | Darstellung von Modellantworten | reiner Text im MVP, kein Markdown (7.1) |
| ADR-UX-02 | Fortschrittsanzeige ohne Streaming | kombinierte Anzeige im MVP (4.2) |
| ADR-UX-03 | UI-Bibliothek und Designsystem | React Aria Components, statisches CSS, nach Spike UI-03 (11.1) |

## 14. Geprüfte Drittprodukt-Fakten

Abrufdatum aller Quellen: 14.12.2026.

| Nr. | Aussage | Quelle |
|---|---|---|
| Q-01 | WCAG 2.2 ist W3C Recommendation in der Fassung vom 12.12.2024; 2.4.11 Focus Not Obscured (Minimum), 2.5.7, 2.5.8 (24 x 24 CSS-Pixel), 3.3.8 und 4.1.3 sind Stufe AA, 2.2.1 Stufe A, 2.4.13 Focus Appearance Stufe AAA | https://www.w3.org/TR/WCAG22/ |
| Q-02 | Formelauslösende Zeichen `=`, `+`, `-`, `@`, Tab, CR, LF sowie Vollbreite-Varianten; Präfix mit Hochkomma ist in Excel nach Speichern und erneutem Öffnen nicht verlässlich, ein Tabulator-Präfix im quotierten Feld (für Felder mit führendem `=`, `+`, `-`, `@`) gilt als Excel-fest, verändert aber die Daten | https://owasp.org/www-community/attacks/CSV_Injection (leitet weiter auf https://community.owasp.org/attacks/CSV_Injection) |
| Q-03 | axe-core kennt den Tag `wcag22aa`; `@axe-core/playwright` stellt `AxeBuilder` bereit; automatisierte Tests erkennen nicht alle WCAG-Verstösse | https://raw.githubusercontent.com/dequelabs/axe-core/develop/doc/API.md · https://playwright.dev/docs/accessibility-testing |
| Q-04 | Versionen und Lizenzen: react 19.3.1 (MIT), vite 8.4.3 (MIT), next 16.5.1 (MIT), typescript `latest` 7.0.2 (Apache-2.0), react-router 8.5.4 (MIT), @tanstack/react-query 5.108.7 (MIT), i18next 27.2.12 und react-i18next 18.0.3 (MIT), @playwright/test 1.66.0 (Apache-2.0), axe-core und @axe-core/playwright 4.14.1 (MPL-2.0), eslint 10.17.0 (MIT), eslint-plugin-react-hooks 7.1.1 (MIT), eslint-plugin-no-unsanitized 4.1.5 (MPL-2.0), react-aria-components 1.23.0 (Apache-2.0), @base-ui/react 1.9.0 (MIT), radix-ui 1.8.4 (MIT), @headlessui/react 2.2.10 (MIT). Peer-Bereiche: eslint-plugin-jsx-a11y 6.10.2 nur ESLint bis 9 (veröffentlicht 26.10.2024); typescript-eslint 8.76.0 nur TypeScript unter 6.1.0 | `https://registry.npmjs.org/<paket>/latest` |
| Q-05 | `autocomplete="off"` verhindert das Ablegen von Formulardaten in der Sitzungs-History; der Inhalt eines Feldes mit Rechtschreibprüfung kann an Dritte gesendet werden, Empfehlung `spellcheck="false"` für sensible Felder | https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Turning_off_form_autocompletion · https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/spellcheck |
| Q-06 | `pageshow` mit `persisted = true` zeigt eine Wiederherstellung aus dem Back/Forward-Cache an; Seiten mit `Cache-Control: no-store` waren bisher davon ausgeschlossen, für Chrome ist eine Änderung in Arbeit | https://web.dev/articles/bfcache |
| Q-07 | `worker-src` gilt für Worker, SharedWorker und ServiceWorker und fällt ohne eigene Angabe über `child-src` und `script-src` zurück; `style-src` blockiert Inline-`style`-Attribute und `cssText`, nicht aber einzeln per Skript gesetzte Style-Eigenschaften; `require-trusted-types-for 'script'` ist seit Februar 2026 in den aktuellen Browsern verfügbar («Baseline 2026, newly available»); `trusted-types 'none'` verbietet das Anlegen von Policies | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy (Unterseiten `worker-src`, `style-src`, `require-trusted-types-for`, `trusted-types`) |
| Q-08 | `Clear-Site-Data` mit `"cache"` und `"storage"`; `"storage"` umfasst localStorage, sessionStorage, IndexedDB und Service-Worker-Registrierungen | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data |
| Q-09 | Next.js erhebt standardmässig anonyme Telemetrie; Abschalten über `NEXT_TELEMETRY_DISABLED=1` | https://nextjs.org/telemetry |
| Q-10 | Next.js: Nonces verlangen dynamisches Rendern; statische Seiten können keinen Nonce erhalten; eine Hash-basierte CSP über Subresource Integrity ist als experimentelle Funktion dokumentiert | https://nextjs.org/docs/app/guides/content-security-policy |
| Q-11 | Next.js Static Export unterstützt unter anderem keine Header, Redirects, Rewrites, Proxy, Server Actions und keine Route Handler, die auf den Request angewiesen sind | https://nextjs.org/docs/app/guides/static-exports |
| Q-12 | Playwright `storageState` kann IndexedDB (ab 1.51) und OPFS (ab 1.63) einschliessen | https://playwright.dev/docs/api/class-browsercontext |
| Q-13 | Cookie-Präfix `__Host-` verlangt `Secure`, kein `Domain`, `Path=/`; `SameSite=Strict` sendet das Cookie nur bei Requests, die von derselben Site ausgehen, `Lax` zusätzlich bei Top-Level-Navigationen von fremden Sites | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie |
| Q-14 | Empfohlene CSRF-Muster: Synchronizer-Token für zustandsbehaftete Anwendungen, eigener Request-Header für API-getriebene Seiten, Fetch-Metadata- und Origin-Prüfung als Ergänzung | https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html |
| Q-15 | Vite inlined kleine Assets standardmässig als Data-URI (abschaltbar mit `build.assetsInlineLimit: 0`) und bietet `html.cspNonce`; React Aria listet 36 unterstützte Sprachräume, darunter `de-DE`, `en-GB`, `en-US`, `fr-FR` und `it-IT`; zum Rückfall für nicht aufgeführte Sprachräume wie `de-CH` macht die Seite keine Aussage | https://vite.dev/guide/features · https://react-spectrum.adobe.com/react-aria/internationalization.html (leitet weiter auf https://react-aria.adobe.com/quality#internationalization) |
| Q-16 | react-router 8.5.4 (Quelltext im npm-Paket): `<ScrollRestoration>` speichert Scrollpositionen in sessionStorage (Schlüssel `react-router-scroll-positions`); der Datenmodus (`createRouter`, Basis von `createBrowserRouter`) liest beim Start im Browser sessionStorage (`remix-router-transitions`) und schreibt bei `pagehide`, sobald View Transitions angewendet wurden; `BrowserRouter` nutzt nur `createBrowserHistory` ohne Storage-Zugriff | https://registry.npmjs.org/react-router/-/react-router-8.5.4.tgz (`dist/production/lib/dom/lib.js`, `dist/production/lib/router/router.js`) |

Eigene Messungen (Wegwerf-Prüfungen ausserhalb des Repos, 14.12.2026):

- **M-UX-1:** Minimalprojekt mit Vite 8.4.3, `@vitejs/plugin-react` 6.3.1, React 19.3.1, `build.assetsInlineLimit: 0`: Die erzeugte `index.html` enthält ausschliesslich ein externes Modul-Skript und ein externes Stylesheet, keine Inline-Skripte oder -Styles.
- **M-UX-2:** Zeichenkettensuche im erzeugten Bundle (nur React und react-dom): 0 Vorkommen von `localStorage`, `sessionStorage`, `indexedDB`, `serviceWorker`, `sendBeacon`, `cssText`, `document.cookie`, `eval(`; 5 Vorkommen von `innerHTML` (Pfade `dangerouslySetInnerHTML` und Erzeugen von `script`-Elementen); Styles über `setProperty`. Statischer Befund, kein Laufzeittest unter CSP.
- **M-UX-3:** Der Parser `marked` 16.4.2 wandelt `[PERSON_1]` bei vorhandener Referenzdefinition in einen Link auf die dort genannte Adresse und rendert ein Markdown-Bild als `img` mit fremder Quelle (synthetische Adressen unter `example.test`).
- **M-UX-4:** Formatierung mit `Intl` unter Node 22.23.5 (ICU 78.3), Werte siehe Abschnitt 9.
- **M-UX-5:** Die drei Mermaid-Diagramme dieses Dokuments wurden in ihrer ersten Fassung mit dem Parser von Mermaid 12.4.1 ohne Fehler eingelesen. Die spätere Ergänzung der Übergänge im Zustandsdiagramm 4.2 ist nur manuell gegen die Syntax geprüft.

**UNVERIFIZIERT (Modellwissen), im Spike UI-03 zu prüfen:** Die Kandidatenbibliotheken laufen im Browser unter `style-src 'self'` und `trusted-types 'none'` ohne Ausnahme; Radix-Dialoge fügen `<style>`-Elemente ein; ein Next.js-Export enthält Inline-Skripte; genaue `Permissions-Policy`-Direktiven je Browser; Wirkung von `translate="no"` auf alle Browser-Übersetzer; Verhalten des Back/Forward-Cache bei `no-store` in den Zielbrowsern; in Schweizer Excel-Installationen ist das Semikolon das übliche CSV-Trennzeichen.

## 15. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Frontend-Basis | (a) Vite-SPA + BFF im Gateway; (b) Next.js mit Server-Laufzeit; (c) Next.js als statischer Export | (a): kein zweiter Ort mit Rohtext, strikte statische CSP, kein zusätzlicher Dienst (6.1) |
| 2 | Darstellung der Antworten | (a) reiner Text; (b) kleine, selbst implementierte Formatierung ohne Links und Bilder; (c) Markdown-Bibliothek | (a) im MVP; (b) frühestens nach Pilot-Rückmeldung und eigenem Review; (c) nicht |
| 3 | Anzeige checking / processing | (a) eine kombinierte Anzeige mit Laufzeit; (b) inhaltsfreier Statuskanal (Abfrage oder Ereignisse), der «Versand freigegeben» meldet; (c) zeitgesteuerte Umschaltung | (a); (b) erst bei gemessenem Bedarf (Wartezeiten im Pilot); (c) nicht, da nicht wahrheitsgemäss |
| 4 | Zuordnung der Platzhalter | (a) nur allgemeine Erklärung; (b) zusätzlich die tatsächlich gesendete Fassung der eigenen Nachricht anzeigen (Antwortfeld nötig, keine Speicherung); (c) Rückersetzung im Browser | (b) prüfen lassen (Tracks api, sec, privacy): erhöht Nachvollziehbarkeit ohne Reidentifikation; (c) ist im MVP ausgeschlossen (§01 P07) |
| 5 | Rechtschreibprüfung im Eingabefeld | (a) aus; (b) an; (c) je Mandant einstellbar | (a): Browser können Feldinhalte an Dritte senden (Q-05); (c) als spätere Option |
| 6 | Nutzungshinweise | (a) nur anzeigen; (b) einmalige Bestätigung je Fassung, als Metadaten-Ereignis protokolliert; (c) Bestätigung bei jeder Anmeldung | (b) |
| 7 | Aggregation in Dashboard und Audit | Mindestgruppengrösse für Team-Auswertungen (z. B. 5 oder 10); Akteur-Referenz im Audit: (a) nie in der UI, (b) nur über begründete, protokollierte Einzelabfrage, (c) immer sichtbar | Team-Auswertung im MVP weglassen; Akteur (b), nach Prüfung durch Privacy/Recht (GAP-A19, GAP-B26) |
| 8 | Verbindlichkeit WCAG 2.2 AA | (a) reines Ziel; (b) automatisierte Prüfung als Merge-Gate plus manuelles Audit vor Release Candidate; (c) externes Audit vor Pilot | (b); (c) vor allgemeiner Verfügbarkeit |
| 9 | Unterstützte Browser und Breiten | (a) aktuelle und vorherige Hauptversion von Chrome, Edge, Firefox inkl. ESR, Safari; 320 bis 1280 CSS-Pixel; (b) enger (nur Chromium); (c) weiter | (a) |
| 10 | Veröffentlichung der Hausstil-Werte (der Hausstil selbst ist laut Charter §9 und §12 verbindlich) | (a) Farbwerte im öffentlichen Repo, wie bereits in `docs/ux/designsystem/tokens.css` geschehen; (b) Werte ausserhalb des Repos, im Repo nur Rollennamen | (a), sofern der Owner die Veröffentlichung bestätigt; sonst müssen `tokens.css` und die Prototypen unter `spikes/ui-prototype/` angepasst werden |
| 11 | Rückmeldung «Fehlblockade» | (a) keine; (b) Schaltfläche in der Sperrkarte, die nur Request-ID und Kategorie meldet, nie Text | (b) als Should: einziger Weg, die Metrik «falsch positive Entscheidungen» (§01) ohne Rohtexte zu erheben |
| 12 | Exportformat | (a) CSV mit Komma; (b) CSV mit Semikolon und Tabulator-Präfix für Tabellenprogramme plus JSON Lines für Maschinen; (c) nur JSON Lines | (b) |
| 13 | Speicherung der UI-Sprache | (a) je Sitzung; (b) je Identität serverseitig | (b), kleiner Aufwand, kein Browser-Storage |

Weitere Entscheide mit UX-Wirkung liegen bei anderen Tracks und werden hier nur referenziert: Mehrturn-Verhalten (ADR-019), Vorschau für Member (OP-API-03), Mandanten mit nur einer Admin-Person (E-04), `SameSite`-Wert (Track sec).

## 16. Auswirkungen auf das Backlog

UI-01 (§11) wird zum Epic. Grössen: S bis 2 Tage, M bis 1 Woche, L bis 2 Wochen (Schätzung des Tracks, vor Discovery).

| Ticket | Inhalt | Abhängig von | Grösse | Phase | Done |
|---|---|---|---|---|---|
| UI-02 | Klickbare Demo (§11 S0): Webchat-Zustände, Policy-Vergleich, Schlüsselanzeige mit Fake-Daten | – | M | S0 | Demo deckt die Wireframes aus Abschnitt 5 ab; Rückmeldungen aus Interviews dokumentiert |
| UI-03 | Spike unter `spikes/`: UI-Bibliothek unter Ziel-CSP inkl. Trusted Types, Netzwerk- und Bundle-Scan, A11y-Lint-Alternative | – | S | S0 | Bericht mit Messwerten; ADR-UX-03 entscheidbar; UNVERIFIZIERT-Liste aus Abschnitt 14 geklärt |
| UI-04 | Skeleton `apps/web`: Vite, TypeScript 6.0.x, Lint-Verbote (6.4), Vitest, Playwright, Bundle-Scan, Abhängigkeits-Sperrliste als CI-Gates | SEC-01, UI-03 | M | S1 | Negativbeispiele zu jeder Verbotsregel lassen die CI fehlschlagen |
| UI-05 | Designsystem: Tokens, Basiskomponenten (11.2), Kontrastprüfung T-UX-17 | UI-03 | M | S3–S4 | axe ohne Befund je Komponente; Kontrastskript grün |
| UI-06 | App-Shell: Login über BFF, Sitzung und CSRF, Organisationswahl, Nutzungshinweise, rollenabhängige Navigation, Sitzungsablauf | IAM-01, ARCH-11, API-09 | M | S4 | T-UX-10, T-UX-13 |
| UI-07 | Webchat: Zustandsautomat, Verlauf im RAM, Vorschau, Sperr- und Fehlerkarten, Platzhalter, Kopieren | API-01, PRIV-02, PRIV-03 (gegen Fake Provider) | L | S4 | T-UX-05, -07, -09, -11, -12; Texte 4.3 bis 4.5 in DE und EN |
| UI-08 | Browser-Leak-Suite T-UX-01 bis -04, -06, -08 als Merge-Gate, Chromium und Firefox | UI-07, OPS-01 (Ingress-Header) | M | S4 | Suite grün; bewusst eingebauter Verstoss wird erkannt |
| UI-09 | Policies: Übersicht, Rule Builder, Vergleich, Simulation, Freigabe, Historie | POL-01, Vergleichs- und Simulations-Endpunkte | L | S4 | T09 über die UI; RISK-UX-02 bis -07 je mit Test |
| UI-10 | Model Routes und Provider-Konfiguration, Verbindungstest | ROUTE-01, API-12 | M | S4 | kein Secret nach Erstellung im DOM oder Netzwerk |
| UI-11 | Audit-Tabelle, Filter, Exportdialog | AUD-01, Export-Endpunkt | M | S4 | T-UX-19; keine Akteur-Spalte ohne Entscheid Punkt 7 |
| UI-12 | Servicekonten und API Keys, einmalige Anzeige | IAM-01 | S | S4 | T-UX-14 |
| UI-13 | Dashboard | COST-01, Aggregate (GAP-API-11) | M | S4 | nur aggregierte Felder; Datentabelle je Grafik |
| UI-14 | Organisation: Mitglieder, Rollen, Einladungen, Teams | Entscheid OP-API-10, IdP-ADR | M | S4 oder später | RISK-UX-12 mit Tests |
| UI-15 | Kataloge DE/EN, Formatierung, CI-Prüfung T-UX-18 | UI-04 | S | S4 | keine fehlenden Schlüssel; Formatbeispiele aus Abschnitt 9 |
| UI-16 | Barrierefreiheit: axe-Gate T-UX-15, Tastatur-Journeys T-UX-16, manuelles Audit | UI-05 bis UI-13 | M | S4–S5 | Protokoll mit Abweichungsliste im Repo |

Auswirkungen auf bestehende Tickets: **UI-01** erhält die Auflagen «RAM-only mit Leak-Suite als Gate», «reiner Text ohne Markdown», «axe-Gate». **API-01** und der Vertrag: BFF-Routen (F3), ein einheitlicher Cookie-Pfad (GAP-UX-02), Limits für die UI (GAP-UX-11), Vergleichs-, Simulations-, Export- und Routen-Endpunkte (GAP-API-01, -12, -15). **OPS-01**: Antwort-Header aus 7.3 am Ingress und ein Caching-Proxy in der E2E-Umgebung (T-UX-08). **QA-01**: T08 wird für den Browser durch T-UX-01 bis T-UX-08 konkretisiert. **LEG-01**: Wortlaut der Nutzungshinweise und der Hinweistexte 4.5 prüfen. Die Reihenfolge in §11 (UI erst in S4) bleibt möglich, wenn UI-02 bis UI-04 vorgezogen werden; sonst fehlt die in S0 verlangte klickbare Demo.

### 16.1 Bezug zum Demo-Schnitt D1 (Charter §13)

Der Auftraggeber hat nach Erstellung dieses Konzepts den Demo-Schnitt D1 festgelegt (lauffähiges Demo am 15.12.2026, nur synthetische Daten, kein Produktivsystem). D1 hat Vorrang vor der Release-Planung oben; dieses Konzept bleibt die Zielarchitektur. Abweichungen und Übernahmen aus UX-Sicht **[V]**, Entscheid beim Chefarchitekten:

| Thema | Konzept (Ziel MVP) | D1 | Folge für die D1-Oberfläche |
|---|---|---|---|
| Auslieferung | statische Dateien am Ingress (6.1, 6.2) | ein FastAPI-Prozess liefert API und gebaute UI aus | FastAPI setzt die Header aus 7.3 selbst; T-UX-06 läuft gegen diese Auslieferung (F5 sinngemäss) |
| Anmeldung | OIDC über BFF, S-01 bis S-03 | lokaler Demo-Administrator, Passwort aus Konfiguration, Session-Cookie, CSRF-Schutz | S-01 als Passwortformular mit dauerhafter Beschriftung; S-02 entfällt (ein Mandant); Cookie- und CSRF-Regeln aus 7.4 gelten unverändert; Cookie-Pfadregel (GAP-UX-02) muss für D1 entschieden sein |
| Rollen | Matrix 3.3 | ein Administrator mit allen Bereichen | Navigation zeigt alle D1-Bereiche; Rollenmatrix und T-UX-13 entfallen in D1 |
| Screens | S-01 bis S-90 | Ausprobieren, Übersicht, Richtlinie, Anbieter, API-Schlüssel, Protokoll, Anmeldung | Ausprobieren = S-10 mit Vorschau «Das geht an den Anbieter» (S-33-Logik ohne Versionswahl); Übersicht = S-20; Richtlinie = S-30/S-31 mit Versionierung, ohne Freigabe-Workflow; Anbieter = S-40/S-41; API-Schlüssel = S-60; Protokoll = S-50 |
| Vier-Augen-Prinzip | S-32, RISK-UX-03 | nicht in D1 | Lockerungen werden trotzdem als Wort gekennzeichnet (RISK-UX-02); die Oberfläche sagt sichtbar, dass die Freigabe durch eine zweite Person im Demo fehlt |
| Sprache | DE und EN | nur Deutsch | Texte trotzdem über den Katalog (UX-004 später erfüllbar); EN-Spalten aus 4.3 bis 4.5 bleiben Vorrat |
| Ehrlichkeit | Leitprinzip 3 | Kennzeichnung «Demo» und «Erkennung nicht lückenlos» | dauerhaft sichtbar in der Kopfzeile bzw. im Webchat; Namensheuristik ohne lokales Modell sichtbar als solche gekennzeichnet; Demo-Anbieter ohne Netzwerk als Standard und als solcher beschriftet |
| Unverzichtbar auch in D1 | – | – | reiner Text ohne Markdown (7.1), Speicherverbot (6.3) mit T-UX-01, keine externen Ressourcen und CSP (7.2, 7.3) mit T-UX-04 und T-UX-06, Aktive-Inhalte-Test T-UX-07, kein Umgehungsweg T-UX-12, einmalige Schlüsselanzeige T-UX-14, Hausstil §12 |
