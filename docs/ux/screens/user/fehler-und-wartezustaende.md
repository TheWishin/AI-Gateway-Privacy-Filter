# Fehler- und Wartezustände bei langsamen oder gestörten Anbietern (S-10)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Fehlervertrag, §03 Fail closed, §02 Request Lifecycle 7, §07 User Journey 3, §07 UX Acceptance, §08 Initiale technische Ziele; Charter §11, §12, §13; UX-104, UX-105, GAP-UX-01; CHAT-R10, CHAT-R21, CHAT-R30 bis CHAT-R37

## 1. Zweck, Grundlage, Kennzeichnung

Dieses Dokument legt alle technischen Fehler- und Wartezustände des Webchats fest, die nicht aus einer Sperre durch die Richtlinie entstehen (403 `POLICY_BLOCKED` gehört dem Schwesterpaket «Anfrage blockiert»).

Grundlage sind `docs/ux/ux-konzept.md` (Zustandsautomat 4.2, Fehlertexte 4.3, Barrierefreiheit 8.2), `docs/ux/screens/user/chat-ansicht.md` (Bereiche B1 bis B6, Wartedarstellung Abschnitt 6) und der Fehlervertrag in `docs/architecture/api-vertrag.md` Abschnitt 6.5 bis 6.7 mit `error.details.provider_dispatched` (kurz `pd`) und `details.reason`. Was dort steht, wird hier nicht wiederholt.

Kennzeichnung: **[S]** Spezifikation, **[K]** aus UX-Konzept oder Chat-Ansicht übernommen, **[V]** Vorschlag dieses Pakets, **Annahme** und **Änderungsvorschlag** wie in Abschnitt 9. Regeln `FW-Rnn`, Prüffälle `T-FW-nn`. Text-IDs sind die Schlüssel der Textkataloge (`docs/ux/texte/fehler.de.json`); Texte der Chat-Ansicht stehen mit ihrer ID `CHAT-Tnn`, neue Chat-Texte erhalten Schlüssel nach dem Muster von `docs/ux/texte/chat.de.json`; neue Schlüssel sind in Abschnitt 8 mit «neu» markiert. Alle Beispiele sind synthetisch.

## 2. Grundregeln

**FW-R01** Die Oberfläche zeigt nie `error.message`, Antwortkörper, Header-Werte (ausser `X-Request-Id` und `Retry-After`), Stacktraces, Anbieternamen aus Fehlern oder Fehlertexte von Anbietern. Sie ordnet allein über HTTP-Status, `error.code`, `details.reason` und `pd` einen Katalogtext zu **[S: §06, §07 UX Acceptance]**.
**FW-R02** Es gibt keinen automatischen Wiederholversuch, keine zweite Anfrage im Hintergrund und keine Ausweichroute auf ein anderes Modell **[S: §06 Fehlervertrag, §03 Fail closed; Charter §9]**. Auch ein Wechsel von offline zu online sendet nichts.
**FW-R03** Nach jedem Fehler steht der gesendete Text unverändert und bearbeitbar im Eingabefeld (`readonly` wird aufgehoben) **[K: CHAT-R21]**. Die fehlgeschlagene Runde geht nicht in den Verlauf, der mit der nächsten Anfrage mitgeht **[K: UX-103]**.
**FW-R04** Jede Fehlerkarte beantwortet in dieser Reihenfolge: was ist passiert (Titel), was bedeutet es (Erklärung plus Versandsatz), was können Sie tun (nächster Schritt), Referenz. Der Versandsatz ist Pflicht und lautet je nach Spalte «Gateway verlassen» in Abschnitt 3 `fehler.dispatch.not_sent`, `fehler.dispatch.maybe_sent` oder der Text der Karte selbst.
**FW-R05** «Gateway verlassen» meint immer den geprüften, transformierten Text, nie das Original. Die Aussage stützt sich ausschliesslich auf `pd`: `false` → nein; `true` → unklar (der Vertrag fasst «übermittelt» und «könnte übermittelt sein» zusammen), ausser die Stufe nach dem Modellaufruf ist eindeutig (Ausgabeprüfung, Auditabschluss) → ja. Fehlt `pd` oder fehlt eine verwertbare Antwort → unklar.
**FW-R06** «Erneut senden» löst immer eine neue vollständige Prüfung aus und sendet den aktuellen Inhalt des Eingabefelds. Bei Versandaussage «nein» sofort; bei «unklar» oder «ja» erst nach dem Dialog `fehler.retry_confirm.*` **[K: UX-105]**.
**FW-R07** Die Oberfläche ändert bei keinem Fehler das gewählte Modell **[K: CHAT-R15]**. Der Hinweis «anderes Modell wählen» ist eine Möglichkeit für die Person, keine Aktion der Oberfläche.

## 3. Zuordnung Fehlercode zu Darstellung

Titel, Erklärung und nächster Schritt sind Text-IDs ohne Präfix `fehler.` (z. B. `provider_error.title`). «Wiederholen» = Schaltfläche «Erneut senden» auf der Karte.

| Nr. | HTTP / Code / `details.reason` / `pd` | Titel | Erklärung | Nächster Schritt | Wiederholen | Gateway verlassen |
|---|---|---|---|---|---|---|
| F01 | 400 `INVALID_REQUEST`, Grund ausser `LIMIT_EXCEEDED` | `invalid_request.title` | `invalid_request.body` | `invalid_request.action` | ja, sofort | nein |
| F02 | 400 `INVALID_REQUEST`, `LIMIT_EXCEEDED` | `payload_too_large.title` | `limit_exceeded.body` (neu) | `payload_too_large.action`, Schaltfläche `CHAT-T22` | nein, erst nach Kürzen oder neuem Verlauf | nein |
| F03 | 401 `UNAUTHENTICATED` | `session_expired.title` | `session_expired.body` | `session_expired.action`, Schaltfläche `common.sign_in` | nein | nein |
| F04 | 403 `FORBIDDEN`, `MODEL_NOT_APPROVED` | `model_not_approved.title` | `model_not_approved.body` | `model_not_approved.action`; Modellliste wird neu geladen **[K: CHAT-R18]** | nein, erst nach Modellwahl | nein |
| F05 | 403 `FORBIDDEN`, `TENANT_SELECTION_REQUIRED` | `tenant_selection_required.title` | `tenant_selection_required.body` | `tenant_selection_required.action` | nein | nein |
| F06 | 403 `FORBIDDEN`, `CSRF_CHECK_FAILED` | `session_changed.title` | `session_changed.body` | `session_changed.action`, Schaltfläche `common.reload` | nein | nein |
| F07 | 403 `FORBIDDEN`, `INSUFFICIENT_SCOPE` | `forbidden.title` | `forbidden.body` | `forbidden.action` | nein | nein |
| F08 | 413 `PAYLOAD_TOO_LARGE` | `payload_too_large.title` | `payload_too_large.body` und `payload_too_large.limit` (neu) | `payload_too_large.action`, Schaltfläche `CHAT-T22` | nein, erst nach Kürzen | nein |
| F09 | 429 `RATE_LIMITED`, `RATE_LIMIT` | `rate_limited.title` | `rate_limited.body` | Wartezeit nach 5.1 | ja, nach Ablauf | nein |
| F10 | 429 `RATE_LIMITED`, `CONCURRENCY_LIMIT` | `concurrency.title` (neu) | `concurrency.body` (neu) | Wartezeit nach 5.1 | ja, nach Ablauf | nein |
| F11 | 429 `RATE_LIMITED`, `BUDGET_EXHAUSTED` | `budget_exhausted.title` | `budget_exhausted.body` | `budget_exhausted.action`; Sperre nach 5.1 | nein | nein |
| F12 | 502 `PROVIDER_ERROR`, `pd=false` | `provider_error.title` | `provider_error.body` und `dispatch.not_sent` | `provider_error.action` | ja, sofort; nach Ablauf eines `Retry-After` | nein |
| F13 | 502 `PROVIDER_ERROR`, `pd=true` (auch `PROVIDER_RATE_LIMITED`) | `provider_error.title` | `provider_error.body` und `dispatch.maybe_sent` | `provider_error.action` | ja, nach Bestätigung | unklar |
| F14 | 503 `PRIVACY_UNAVAILABLE`, `pd=false` | `privacy_unavailable.title` | `privacy_unavailable.body` | `privacy_unavailable.action` | ja, sofort; nach Ablauf eines `Retry-After` | nein |
| F15 | 503 `PRIVACY_UNAVAILABLE`, `pd=true` | `output_check_failed.title` | `output_check_failed.body` | `output_check_failed.action` | ja, nach Bestätigung | ja |
| F16 | 503 `SERVICE_UNAVAILABLE` | `internal.title` | `internal.body` und `dispatch.not_sent` | `internal.action` | ja, sofort; nach Ablauf eines `Retry-After` | nein |
| F17 | 504 `PROVIDER_TIMEOUT`, `pd=false` | `provider_timeout.title` | `provider_timeout.body` und `dispatch.not_sent` | `provider_timeout.action` | ja, sofort | nein |
| F18 | 504 `PROVIDER_TIMEOUT`, `pd=true` | `provider_timeout.title` | `provider_timeout.body` und `dispatch.maybe_sent` | `provider_timeout.action` | ja, nach Bestätigung | unklar |
| F19 | 500 `INTERNAL_ERROR`, `pd=true` (Auditabschluss) | `output_check_failed.title` | `output_check_failed.body` | `output_check_failed.action` | ja, nach Bestätigung | ja |
| F20 | 500 `INTERNAL_ERROR`, `pd=false` oder fehlend | `internal.title` | `internal.body` und bei `pd=false` `dispatch.not_sent`, sonst `dispatch.maybe_sent` | `internal.action` | bei `pd=false` ja, sofort; sonst nach Bestätigung | bei `pd=false` nein, sonst unklar |
| F21 | anderer Status (z. B. 409, 415) oder unbekannter `error.code`, jeweils mit gültigem Fehlerkörper | `generic.title` | `generic.body` und bei `pd=false` `dispatch.not_sent`, sonst `dispatch.maybe_sent` | `generic.action` | bei `pd=false` ja, sofort; sonst nach Bestätigung | bei `pd=false` nein, sonst unklar |
| F22 | Gerät offline beim Senden (`navigator.onLine === false`) | `offline.title` | `offline.body` | `offline.action` | ja, sobald online | nein (nichts gesendet) |
| F23 | Gateway nicht erreichbar: Anfrage scheitert ohne Antwort, oder Antwort ohne gültigen Körper, auch mit Status 200 (z. B. Seite eines Zwischen-Proxys) | `network.title` | `network.body` | `network.action` | ja, nach Bestätigung | unklar |
| F24 | Wartelimit der Oberfläche erreicht (4.3) | `client_timeout.title` | `client_timeout.body` | `client_timeout.action` | ja, nach Bestätigung | unklar |
| F25 | «Warten beenden» gewählt | keine Karte; `CHAT-T49` in B5 **[K: CHAT-R30]** | – | – | ja, nach Bestätigung | unklar |

**FW-R08** F01 bis F21 tragen die Referenz aus `error.request_id`, ersatzweise aus dem Header `X-Request-Id`. F22 bis F25 haben in der Regel keine; dann gelten `offline.reference`, `network.reference` oder `client_timeout.reference` mit Uhrzeit (`common.time`, neu). Liefert bei F23 eine Antwort trotzdem `X-Request-Id`, wird sie gezeigt.
**FW-R09** F14 und F16 sagen nie, die Prüfung habe «nichts gefunden» oder der Text sei «sicher»; sie sagen nur, dass ohne Prüfung nichts übermittelt wurde **[S: §03 Fail closed]**.

## 4. Wartezustände checking und processing

Im MVP wird nicht gestreamt **[S: §01 P06]**; das Messziel für die lokale Prüfung ist p95 ≤ 5 s zusätzliche Latenz bei 2 KiB Text und geringer Parallelität, ohne Modellzeit **[S: §08]**; längere Texte bis 64 KiB und Last können deutlich länger dauern. Ohne inhaltsfreien Statuskanal sind checking und processing im Browser nicht unterscheidbar **[K: GAP-UX-01, CHAT-R10]**.

### 4.1 Zeitschwellen

Alle Schwellen sind **Annahmen** (A-FW1), gemessen ab dem Auslösen von «Senden» mit einer monotonen Uhr (`performance.now()`), nicht aus Serverangaben.

| Laufzeit | Ohne Statuskanal (MVP, Demo D1) | Mit Statuskanal: checking | Mit Statuskanal: processing | Ansage |
|---|---|---|---|---|
| 0 s | `CHAT-T42` | `CHAT-T43` | – | ja, einmal |
| Übergang | – | – | `CHAT-T44` | ja, einmal |
| 8 s | unverändert | `chat.status.check_slow.body` (neu) | – | ja, einmal |
| 20 s | `CHAT-T53` **[K: CHAT-R37]** | unverändert | unverändert | ja, einmal |
| 45 s | `chat.status.slow.body` (neu) | `chat.status.slow.body` | `chat.status.model_slow.body` (neu) | ja, einmal |
| 90 s | `chat.status.limit_notice.body` (neu) | wie links | wie links | nein, nur sichtbar |
| 120 s | Wartelimit: Übergang zu F24 | wie links | wie links | über Fehlerkarte |

**FW-R10** Ein neuer Schwellentext ersetzt den vorherigen Zustandstext in B5; `CHAT-T46` und `CHAT-T48` bleiben stehen. Ohne Statuskanal höchstens vier Ansagen je Anfrage (Beginn, 20 s, 45 s, Ende oder Fehler), dazu höchstens einmal `offline.during_wait` (FW-R15). Mit Statuskanal: Beginn, Übergang, 8 s (nur in checking), 45 s, Ende oder Fehler; CHAT-T53 bei 20 s entfällt, weil der Zustandstext dann genauer ist (Änderungsvorschlag ÄV-FW-04 zu CHAT-R37).
**FW-R11** Kein Scheinfortschritt: keine Fortschrittsbalken, Prozente, Restzeiten, geschätzten Wartezeiten oder Schrittmeldungen ohne Serversignal **[K: CHAT-R33]**. Die einzige Bewegungsangabe ist die gemessene Laufzeit `CHAT-T45`.
**FW-R12** Die Laufzeit liegt ausserhalb der Live-Region und wird nie fortlaufend vorgelesen **[K: CHAT-R36]**. Wer mit dem Screenreader die Statuszeile liest, hört den aktuellen Zustandstext und die Laufzeit.
**FW-R13** Der Text bei 45 s nennt die Wahlmöglichkeit «weiter warten oder Warten beenden» und den Kostenhinweis; er empfiehlt nicht, neu zu senden.

### 4.2 Statuszeile während des Wartens

**FW-R14** Während des Wartens gelten CHAT-R29 bis CHAT-R36 unverändert (Eingabe `readonly`, eine Aktion «Warten beenden», Esc ohne Wirkung).
**FW-R15** Wechselt der Browser während des Wartens auf offline (`offline`-Ereignis), wartet die Oberfläche weiter und ergänzt B5 einmal um `offline.during_wait` (neu, Ansage einmal). Endet die Anfrage mit Netzfehler, gilt F23.

### 4.3 Wartelimit der Oberfläche

**FW-R16** Die Oberfläche bricht die Verbindung nach 120 s ab (**Annahme** A-FW2: Frist des Gateways für den Anbieteraufruf plus Puffer, damit 504 normalerweise vorher eintrifft). Danach gilt F24. Ein danach eintreffendes Ergebnis wird verworfen und nicht angezeigt.

## 5. Sonderfälle

### 5.1 Wartezeit bei 429 und bei `Retry-After` auf 502/503

**FW-R17** Wert: `Retry-After` in ganzen Sekunden **[S: §06; K: api-vertrag 6.6]**. Ab Eintreffen läuft ein Countdown; «Senden» und «Erneut senden» sind bis Ablauf `aria-disabled="true"` und bleiben fokussierbar. Der Grund steht am Feld als `rate_limited.countdown` (neu) und ist über `aria-describedby` verknüpft.
**FW-R18** Anzeige: bis 900 s als Minuten:Sekunden (`{duration}`), jede Sekunde aktualisiert; über 900 s als Uhrzeit oder Datum mit Uhrzeit (`rate_limited.until`, neu), ohne laufenden Countdown (**Annahme** A-FW3). Bei `BUDGET_EXHAUSTED` immer die Form mit Datum.
**FW-R19** Fehlt `Retry-After` oder ist der Wert ungültig, steht `rate_limited.no_value` (neu), und die Sperre dauert 30 s (**Annahme** A-FW4; reine Robustheitsregel der Oberfläche, der Vertrag verlangt den Header bei 429 immer).
**FW-R20** Bei Ablauf entfällt die Sperre, `rate_limited.ready` (neu) wird einmal angesagt, nichts wird gesendet, der Fokus bleibt. Neuladen der Seite setzt den Countdown zurück, weil nichts im Browser gespeichert wird **[K: UX-106]**; das Gateway setzt das Limit weiter durch.
**FW-R21** Im Text `rate_limited.action` wird `{seconds}` nicht verwendet; der Countdown ersetzt ihn (Änderungsvorschlag ÄV-FW-01).

### 5.2 Zu lang (413 und 400 `LIMIT_EXCEEDED`)

**FW-R22** F08 (413) nennt das konkrete Limit und die gesendete Grösse: `{max_kib}` ist bei 413 immer die Plattformgrenze 64 KiB (65'536 Bytes); tiefere Limits einer Route ergeben 400 `LIMIT_EXCEEDED` **[S: §06; K: api-vertrag 4.4]**. `{actual_kib}` sind die tatsächlich gesendeten Bytes in KiB mit einer Nachkommastelle, aufgerundet (65'537 Bytes ergeben 64.1). Bei F02 ist nicht erkennbar, welches Limit greift; die Karte nennt deshalb keine Zahl (Offene Punkte, Punkt 6).
**FW-R23** Die Schaltfläche «Neuer Verlauf» der Karte öffnet den Bestätigungsdialog der Chat-Ansicht (CHAT-R19); der Entwurf bleibt im Feld.

### 5.3 Doppelabrechnung bei 502 und 504

**FW-R24** Bei Versandaussage «unklar» oder «ja» (F13, F15, F18, F19, F20 und F21 ohne `pd=false`, F23 bis F25) enthält die Karte einen Satz zu möglichen Zusatzkosten (`dispatch.maybe_sent`, `output_check_failed.action`, `network.action`, `client_timeout.action` oder CHAT-T49); `dispatch.unknown` allein nennt keine Kosten und wird deshalb nicht verwendet. «Erneut senden» öffnet den Dialog `retry_confirm.*`, der die mögliche Doppelabrechnung benennt **[S: §06 «mögliche Doppelabrechnung bei Client-Retry»]**.
**FW-R25** Im Dialog liegt der Fokus beim Öffnen auf `retry_confirm.cancel`; Esc und Abbrechen schliessen ohne Senden, Fokus zurück auf «Erneut senden» **[K: CHAT-R43]**.

### 5.4 Offline und Gateway nicht erreichbar

**FW-R26** Offline ist ein eigener Zustand, auch ohne Sendeversuch: Beim `offline`-Ereignis erscheint `offline.title` mit `offline.send_reason` (neu) in B5, «Senden» ist `aria-disabled`. Beim `online`-Ereignis erscheint einmal `offline.restored` (neu); es wird nichts gesendet.
**FW-R27** `navigator.onLine === true` gilt nicht als Beweis für Erreichbarkeit. Scheitert die Anfrage ohne Antwort, gilt F23, nicht F22.
**FW-R28** Antworten ohne gültigen Fehlerkörper werden nie als Text angezeigt, auch nicht gekürzt (FW-R01).

### 5.5 Referenz kopieren

**FW-R29** Die Referenz steht als Text in `--gw-font-mono`, `--gw-text-sm`, mit `translate="no"`, und ist markierbar. Daneben die Schaltfläche `common.copy_reference`; sie schreibt nur die Request-ID in die Zwischenablage, im Klick- oder Tastatur-Handler **[S: §07 User Journey 4; K: UX-Konzept 7.4]**. Bestätigung `common.reference_copied` über die Statuszeile. Darunter `common.support_note`.
**FW-R30** Ohne Referenz entfällt die Schaltfläche; die Uhrzeit (`common.time`) wird als Text gezeigt.

## 6. Bildschirmelemente: Tastatur, Screenreader, Breiten, Farben

Elemente: E1 Statuszeile im Wartezustand (B5), E2 Fehlerkarte (am Ende von B4, direkt über B5), E3 Sperrhinweis am Feld (429, offline), E4 Dialog «Nachricht erneut senden».

### 6.1 Tastatur

**FW-R31** Tab-Reihenfolge der Fehlerkarte: `common.copy_reference` → `common.close` → Hauptaktion (`common.retry`, `common.sign_in`, `common.reload` oder `CHAT-T22`). Da E2 am Ende von B4 steht, erreicht Umschalt+Tab aus dem Textfeld zuerst die Hauptaktion.
**FW-R32** Fokus nach Zustandswechsel: Fehler → Fokus bleibt auf dem auslösenden Element (Schaltfläche «Senden» oder Textfeld bei Strg+Eingabe); er wird nie in die Karte gezogen. «Schliessen» → Fokus ins Textfeld. «Erneut senden» → Fokus bleibt auf der Schaltfläche bis zum Ergebnis; entfällt die Karte, geht er auf «Senden». Ablauf der 429-Sperre → Fokus bleibt.
**FW-R33** Tastenkürzel: Strg+Eingabe oder Cmd+Eingabe sendet nach denselben Regeln wie «Senden», auch während einer 429-Sperre nicht. Esc schliesst nur E4. Keine Kürzel aus einem Zeichen **[K: CHAT-R42]**.

### 6.2 Screenreader

| Element | Rolle und Name | Ansage |
|---|---|---|
| E1 | `role="status"`, `aria-atomic="true"`, besteht vor dem ersten Senden **[K]** | nur Schwellentexte nach 4.1 |
| E2 | `section` mit Name `card.label` (neu), Titel als Überschrift Ebene 2 | Titel und Versandsatz einmal über eine vorab bestehende Region `role="alert"`; Erklärung, Schritt und Referenz werden nicht vorgelesen, bis die Person sie ansteuert |
| E3 | Text mit `id`, über `aria-describedby` an Textfeld und «Senden» | Beginn der Sperre über die Fehlerkarte (E2) oder bei offline über E1, Ende einmal (`rate_limited.ready`, `offline.restored`); Countdown nie |
| E4 | `dialog`, modal, Name `retry_confirm.title`, Beschreibung `retry_confirm.body` | beim Öffnen durch den Dialog selbst |

**FW-R34** Gleichzeitig wird höchstens eine Ansage ausgelöst; trifft ein Fehler ein, ersetzt die `alert`-Ansage eine noch ausstehende Statusansage. Nach dem Schliessen von E2 wird nichts angesagt.

### 6.3 Breiten

| Regel | 1280 px | 768 px | 390 px |
|---|---|---|---|
| E1 | eine Zeile, «Warten beenden» rechts **[K]** | wie 1280 | Text umbricht, Aktion darunter in voller Breite **[K]** |
| E2 | Breite wie Nachrichten (höchstens 75 Zeichen je Zeile); Aktionen in einer Zeile, Hauptaktion rechts | wie 1280 | Aktionen in DOM-Reihenfolge gestapelt in voller Breite, Hauptaktion unten (keine Umordnung per CSS, damit Fokus- und Lesereihenfolge übereinstimmen); Referenz bricht um (`overflow-wrap: anywhere`) |
| E3 | unter dem Textfeld, links | wie 1280 | unter dem Textfeld, volle Breite |
| E4 | höchstens `--gw-size-measure` (70ch) breit, zentriert | wie 1280 | volle Breite abzüglich `--gw-space-5` (20px) Rand, Schaltflächen in DOM-Reihenfolge gestapelt, Nebenaktion oben |

**FW-R35** Bei 320 px und 200 % Zoom kein waagrechtes Rollen; Bedienelemente mindestens 48px hoch (`--gw-size-control-min`), Abstände nur `--gw-space-*`, Radius `--gw-radius-card` für E2 und E4, `--gw-radius-control` für Schaltflächen.

### 6.4 Farben hell und dunkel

Nur Hausstil-Tokens; Schema über `prefers-color-scheme`. Alle Paare sind in der Chat-Ansicht Abschnitt 10 nachgerechnet (Text über 4.5:1, Ränder und Fokus über 3:1).

| Element | Fläche | Text, Rand, Symbol |
|---|---|---|
| E1 | `accent-soft` | `text`; Laufzeit `text-muted` |
| E2 | `surface` | Titel und Text `text`; linker Rand `--gw-border-control` (2px) und Warnsymbol (Inline-SVG, `currentColor`, `aria-hidden`) in `danger`; Referenz `text-muted`; Trennlinie `line` |
| E3 | Seite | `text-muted`; bei offline zusätzlich Symbol in `danger`, Text bleibt `text` |
| E4 | `surface` | `text`; Hauptaktion `brand` mit `on-brand`, Nebenaktion Rand und Text `brand` |
| Fokus | – | `focus`, 3px, Abstand 3px (`--gw-focus-width`, `--gw-focus-offset`) |

**FW-R36** Die Art des Fehlers ist allein über den Titel erkennbar; Farbe und Symbol ergänzen nur **[S: Charter §12]**. Einblenden von E2 und E4 in `--gw-motion-base`, bei `prefers-reduced-motion` ohne Übergang.

## 7. Prüffälle

Mit Fake Provider und synthetischem Text («Formuliere eine Nachricht an Demo Person, demo@example.test.»), je bei 1280 / 768 / 390 px, hell und dunkel, nur Tastatur und mit Screenreader.

| ID | Auslöser | Erwartung |
|---|---|---|
| T-FW-01 | jeder Code F01 bis F21 | Katalogtext laut Tabelle; kein Wort aus `error.message` oder Anbieterfehler sichtbar oder im DOM |
| T-FW-02 | 504 `pd=true`, dann «Erneut senden» | Dialog erscheint; ohne Bestätigung genau 0 weitere Anfragen am Fake Provider |
| T-FW-03 | 502 und 504 mit `pd=true`, ohne weitere Bedienung | über 5 Minuten genau eine Anfrage am Fake Provider; Text steht im Feld |
| T-FW-04 | 429, `Retry-After: 42` | Countdown 0:42, «Senden» und Strg+Eingabe ohne Wirkung bis 0:00; zwei Ansagen insgesamt |
| T-FW-05 | Gateway antwortet auf 70 KiB mit 413 (lokale Sperre CHAT-R20 im Test umgangen) | Karte nennt 64 KiB und die gesendete Grösse |
| T-FW-06 | Fake Provider antwortet nach 50 s | Ansagen bei 0, 20 und 45 s und «Antwort erhalten»; keine weitere |
| T-FW-07 | Fake Provider antwortet nie | F24 nach 120 s; spätere Antwort wird nicht angezeigt |
| T-FW-08 | Netz im Browser trennen, Senden | F22 ohne Anfrage; nach Wiederverbindung keine automatische Anfrage |
| T-FW-09 | Proxy liefert HTML-Seite mit 502 | F23; kein Inhalt der HTML-Seite sichtbar |
| T-FW-10 | «Referenz kopieren» | Zwischenablage enthält genau die Request-ID |

## 8. Texttabelle

Deutsche Fassung, Sie-Form, Schweizer Rechtschreibung. Platzhalter in geschweiften Klammern füllt die Oberfläche; kein Text enthält Eingaben oder Anbieterangaben aus Fehlern. Bestehende Schlüssel sind wörtlich aus `fehler.de.json` beziehungsweise der Chat-Ansicht übernommen; Status «geändert» weicht bewusst vom Katalog ab (Abschnitt 9).

| Text-ID | Ort | Text | Status |
|---|---|---|---|
| `fehler.invalid_request.title` | E2 Titel | Die Anfrage ist nicht gültig. | besteht |
| `fehler.invalid_request.body` | E2 | Das Gateway hat die Anfrage abgelehnt, weil Aufbau oder Angaben nicht dem erwarteten Format entsprechen. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.invalid_request.action` | E2 | Prüfen Sie Ihre Eingabe und senden Sie sie erneut. Bleibt die Meldung bestehen, laden Sie die Seite neu. | besteht |
| `fehler.limit_exceeded.body` | E2 | Die Anfrage überschreitet ein Limit, das für dieses Modell gilt, zum Beispiel für die Zahl der Nachrichten oder die Grösse. Es wurde nichts an das Modell übermittelt. | neu |
| `fehler.session_expired.title` | E2 Titel | Ihre Sitzung ist nicht mehr gültig. | besteht |
| `fehler.session_expired.body` | E2 | Ihr Entwurf bleibt sichtbar, bis Sie sich neu anmelden. Danach ist der Verlauf gelöscht. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.session_expired.action` | E2 | Kopieren Sie Ihren Entwurf bei Bedarf und melden Sie sich neu an. | besteht |
| `fehler.model_not_approved.title` | E2 Titel | Dieses Modell ist für Sie nicht freigegeben. | besteht |
| `fehler.model_not_approved.body` | E2 | Ihre Organisation hat dieses Modell für Ihr Konto nicht freigegeben. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.model_not_approved.action` | E2 | Wählen Sie ein anderes Modell aus der Liste. | besteht |
| `fehler.tenant_selection_required.title` | E2 Titel | Es ist keine Organisation ausgewählt. | besteht |
| `fehler.tenant_selection_required.body` | E2 | Ihr Konto gehört zu mehreren Organisationen. Ohne Auswahl führt das Gateway keine Aktion aus. | besteht |
| `fehler.tenant_selection_required.action` | E2 | Wählen Sie die Organisation, in der Sie arbeiten möchten. | besteht |
| `fehler.session_changed.title` | E2 Titel | Die Organisation wurde in einem anderen Tab gewechselt. | besteht |
| `fehler.session_changed.body` | E2 | Dieser Tab zeigt noch die frühere Organisation. Deshalb wurde die Anfrage nicht angenommen. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.session_changed.action` | E2 | Laden Sie die Seite neu. Der Verlauf dieses Tabs wird dabei gelöscht. | besteht |
| `fehler.forbidden.title` | E2 Titel | Für diese Aktion fehlt die Berechtigung. | besteht |
| `fehler.forbidden.body` | E2 | Ihre Rolle in dieser Organisation erlaubt diese Aktion nicht. Es wurde nichts geändert und nichts übermittelt. | besteht |
| `fehler.forbidden.action` | E2 | Wenden Sie sich an die Person, die in Ihrer Organisation die Zugriffsrechte verwaltet. | besteht |
| `fehler.payload_too_large.title` | E2 Titel | Der Text ist zu lang. | besteht |
| `fehler.payload_too_large.body` | E2 | Text und Verlauf überschreiten zusammen die zulässige Grösse. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.payload_too_large.limit` | E2 | Erlaubt sind höchstens {max_kib} KiB für Verlauf und Entwurf zusammen. Diese Anfrage umfasste {actual_kib} KiB. | neu |
| `fehler.payload_too_large.action` | E2 | Kürzen Sie den Text oder beginnen Sie einen neuen Verlauf. | besteht |
| `fehler.rate_limited.title` | E2 Titel | Zu viele Anfragen in kurzer Zeit. | besteht |
| `fehler.rate_limited.body` | E2 | Das Anfragelimit ist erreicht. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.rate_limited.countdown` | E2, E3 | Senden ist wieder möglich in {duration}. | neu |
| `fehler.rate_limited.until` | E2, E3 | Senden ist wieder möglich ab {date}, {time}. | neu |
| `fehler.rate_limited.no_value` | E2, E3 | Warten Sie einen Moment und senden Sie dann erneut. | neu |
| `fehler.rate_limited.ready` | E3, Ansage | Sie können wieder senden. | neu |
| `fehler.concurrency.title` | E2 Titel | Es laufen bereits zu viele Anfragen gleichzeitig. | neu |
| `fehler.concurrency.body` | E2 | Möglicherweise läuft eine Anfrage in einem anderen Tab. Es wurde nichts an das Modell übermittelt. | neu |
| `fehler.budget_exhausted.title` | E2 Titel | Das Nutzungsbudget Ihrer Organisation ist ausgeschöpft. | besteht |
| `fehler.budget_exhausted.body` | E2 | Bis zum Beginn der nächsten Abrechnungsperiode nimmt das Gateway keine Anfragen an. Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.budget_exhausted.action` | E2 | Wenden Sie sich an die Person, die in Ihrer Organisation das Budget verwaltet. | besteht |
| `fehler.provider_error.title` | E2 Titel | Das Modell hat keine verwertbare Antwort geliefert. | besteht |
| `fehler.provider_error.body` | E2 | Beim Modellanbieter ist ein Fehler aufgetreten. Es wird keine Antwort angezeigt. | besteht |
| `fehler.provider_error.action` | E2 | Senden Sie die Nachricht erneut oder wählen Sie ein anderes Modell aus der Liste. | besteht |
| `fehler.privacy_unavailable.title` | E2 Titel | Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar. | besteht |
| `fehler.privacy_unavailable.body` | E2 | Ohne abgeschlossene Prüfung gibt das Gateway nichts weiter. Ihre Anfrage wurde deshalb nicht an das Modell übermittelt. | besteht |
| `fehler.privacy_unavailable.action` | E2 | Versuchen Sie es später erneut. Bleibt die Meldung bestehen, geben Sie dem Support die Referenz an. | besteht |
| `fehler.output_check_failed.title` | E2 Titel | Antwort zurückgehalten: Der Vorgang konnte nicht abgeschlossen werden. | besteht |
| `fehler.output_check_failed.body` | E2 | Ihre geprüfte Anfrage wurde bereits an das Modell übermittelt. Das lässt sich nicht rückgängig machen. Die Antwort wird nicht angezeigt. | besteht |
| `fehler.output_check_failed.action` | E2 | Senden Sie die Nachricht nur bei Bedarf erneut. Das kann zusätzliche Kosten verursachen. Erscheint die Meldung wiederholt, geben Sie dem Support die Referenz an. | besteht |
| `fehler.provider_timeout.title` | E2 Titel | Das Modell hat nicht rechtzeitig geantwortet. | besteht |
| `fehler.provider_timeout.body` | E2 | Die Wartezeit für die Antwort des Modellanbieters ist abgelaufen. Es wird keine Antwort angezeigt. | besteht |
| `fehler.provider_timeout.action` | E2 | Senden Sie die Nachricht erneut oder wählen Sie ein anderes Modell aus der Liste. | besteht |
| `fehler.internal.title` | E2 Titel | Die Anfrage konnte nicht verarbeitet werden. | besteht |
| `fehler.internal.body` | E2 | Im Gateway ist ein unerwarteter Fehler aufgetreten. | besteht |
| `fehler.internal.action` | E2 | Versuchen Sie es erneut. Bleibt die Meldung bestehen, geben Sie dem Support die Referenz an. | besteht |
| `fehler.generic.title` | E2 Titel | Die Anfrage konnte nicht verarbeitet werden. | besteht |
| `fehler.generic.body` | E2 | Das Gateway hat einen Fehler gemeldet, den diese Oberfläche nicht kennt. | besteht |
| `fehler.generic.action` | E2 | Versuchen Sie es erneut. Bleibt die Meldung bestehen, geben Sie dem Support die Referenz an. | besteht |
| `fehler.offline.title` | E2 Titel, E3 | Ihr Gerät ist offline. | besteht |
| `fehler.offline.body` | E2 | Ohne Netzwerkverbindung wird nichts gesendet. Ihr Text bleibt im Eingabefeld. | besteht |
| `fehler.offline.action` | E2 | Stellen Sie die Verbindung wieder her und senden Sie die Nachricht dann. | besteht |
| `fehler.offline.reference` | E2 | Es liegt keine Referenz vor, weil keine Anfrage gesendet wurde. | besteht |
| `fehler.offline.send_reason` | E3 | Senden ist erst wieder möglich, wenn Ihr Gerät verbunden ist. | neu |
| `fehler.offline.during_wait` | E1 | Ihr Gerät hat die Netzwerkverbindung verloren. Die Oberfläche wartet weiter auf die Antwort. | neu |
| `fehler.offline.restored` | E3, Ansage | Die Verbindung ist wieder hergestellt. Ihr Text wurde nicht gesendet. | neu |
| `fehler.network.title` | E2 Titel | Keine Verbindung zum Gateway. | besteht |
| `fehler.network.body` | E2 | Das Gateway hat nicht geantwortet. Ob Ihre Anfrage angekommen ist, ist nicht bekannt. | besteht |
| `fehler.network.action` | E2 | Prüfen Sie Ihre Netzwerkverbindung und senden Sie die Nachricht erneut. Erneutes Senden kann zusätzliche Kosten verursachen. | besteht |
| `fehler.network.reference` | E2 | Es liegt keine Referenz vor, weil keine Antwort des Gateways eingegangen ist. Nennen Sie dem Support die Uhrzeit. | besteht |
| `fehler.client_timeout.title` | E2 Titel | Die Antwort des Gateways ist ausgeblieben. | besteht |
| `fehler.client_timeout.body` | E2 | Die Oberfläche hat das Warten beendet. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. | besteht |
| `fehler.client_timeout.action` | E2 | Senden Sie die Nachricht bei Bedarf erneut. Erneutes Senden kann zusätzliche Kosten verursachen. | besteht |
| `fehler.client_timeout.reference` | E2 | Es liegt keine Referenz vor, weil keine Antwort des Gateways eingegangen ist. Nennen Sie dem Support die Uhrzeit. | besteht |
| `fehler.{code}.reference` | E2, für F01 bis F21 | Referenz für den Support: {request_id} | besteht |
| `fehler.common.time` | E2 ohne Referenz | Zeitpunkt des Fehlers: {time} | neu |
| `fehler.dispatch.not_sent` | E2 Versandsatz | Es wurde nichts an das Modell übermittelt. | besteht |
| `fehler.dispatch.maybe_sent` | E2 Versandsatz | Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Erneutes Senden kann zusätzliche Kosten verursachen. | besteht |
| `fehler.dispatch.unknown` | im Webchat nicht verwendet (FW-R24) | Ob Ihre Anfrage bereits an das Modell übermittelt wurde, ist nicht bekannt. | besteht |
| `fehler.retry_confirm.title` | E4 Titel | Nachricht erneut senden | besteht |
| `fehler.retry_confirm.body` | E4 | Die vorherige Anfrage wurde möglicherweise bereits übermittelt. Erneutes Senden löst eine neue Prüfung aus und kann doppelt abgerechnet werden. | geändert (ÄV-FW-03) |
| `fehler.retry_confirm.confirm` | E4 Hauptaktion | Erneut senden | besteht |
| `fehler.retry_confirm.cancel` | E4 Nebenaktion | Abbrechen | besteht |
| `fehler.common.retry` | E2 Hauptaktion | Erneut senden | besteht |
| `fehler.common.close` | E2 | Schliessen | besteht |
| `fehler.common.sign_in` | E2 Hauptaktion | Neu anmelden | besteht |
| `fehler.common.reload` | E2 Hauptaktion | Neu laden | besteht |
| `fehler.common.copy_reference` | E2 | Referenz kopieren | besteht |
| `fehler.common.reference_copied` | E1, Ansage | Referenz kopiert. | besteht |
| `fehler.common.support_note` | E2 | Die Referenz enthält keine Inhalte Ihrer Nachricht. Geben Sie dem Support nur diese Referenz an, nicht den Text. | besteht |
| `fehler.card.label` | E2 Name | Fehlermeldung | neu |
| `CHAT-T22` | E2 Hauptaktion | Neuer Verlauf | besteht (Chat-Ansicht) |
| `chat.status.check_slow.body` | E1 | Die lokale Prüfung dauert länger als üblich. Es wurde noch nichts übermittelt. | neu |
| `chat.status.slow.body` | E1 | Die Anfrage dauert ungewöhnlich lange. Sie können weiter warten oder das Warten beenden. Eine bereits übermittelte Anfrage kann Kosten verursachen. | neu |
| `chat.status.model_slow.body` | E1 | Das Modell {model} braucht länger als üblich. Ihre geprüfte Anfrage ist bereits übermittelt. | neu |
| `chat.status.limit_notice.body` | E1 | Liegt bei Laufzeit {limit} keine Antwort vor, beendet die Oberfläche das Warten. | neu |

Weiter verwendet, Wortlaut in der Chat-Ansicht: `CHAT-T42` bis `CHAT-T50`, `CHAT-T53`.

## 9. Annahmen und Änderungsvorschläge

| Kennung | Art | Inhalt | Begründung |
|---|---|---|---|
| A-FW1 | Annahme | Schwellen 8 s (lokale Prüfung über dem Messziel 5 s aus §08), 20 s (CHAT-R37), 45 s, 90 s | Pilotmesswerte fehlen; nach Messung anpassen |
| A-FW2 | Annahme | Wartelimit der Oberfläche 120 s; es muss über der Summe aus Frist der lokalen Prüfung und Frist des Gateways für den Anbieteraufruf liegen | Frist ist im API-Vertrag offen (Track perf/ops) |
| A-FW3 | Annahme | Countdown bis 900 s, darüber Uhrzeit | ein Countdown über Stunden ist nicht hilfreich |
| A-FW4 | Annahme | Ersatzsperre 30 s, wenn `Retry-After` fehlt | Vertrag verlangt den Header; Fallback nur zur Robustheit |
| A-FW5 | Annahme | `CSRF_CHECK_FAILED` im Webchat entsteht meist durch Organisations- oder Sitzungswechsel in einem anderen Tab | Zuordnung zu `session_changed` |
| ÄV-FW-01 | Änderungsvorschlag zum Textkatalog | `fehler.rate_limited.action` («in {seconds} Sekunden») wird im Webchat durch `rate_limited.countdown` ersetzt; der Schlüssel bleibt für die Verwaltung | ein statischer Sekundenwert veraltet sofort |
| ÄV-FW-02 | Änderungsvorschlag zum Textkatalog | Neue Schlüssel aus Abschnitt 8 (Status «neu») in `fehler.de.json` (Präfix `fehler.`) und `chat.de.json` (Präfix `chat.`) aufnehmen, englische Fassung ergänzen | Texttabelle ist Quelle für den Katalog |
| ÄV-FW-03 | Änderungsvorschlag zum Textkatalog | `fehler.retry_confirm.body` sagt «kann doppelt abgerechnet werden» statt «kann zusätzliche Kosten verursachen» | §06 verlangt, die mögliche Doppelabrechnung bei Client-Retry zu benennen; der Dialog ist die Stelle vor dem erneuten Versand |
| ÄV-FW-04 | Änderungsvorschlag zur Chat-Ansicht | CHAT-R37 (CHAT-T53 nach 20 s) gilt nur ohne Statuskanal | mit Statuskanal ersetzt CHAT-T53 sonst den genaueren Zustandstext |

Keine Abweichung von der Master-Spezifikation; ÄV-FW-01 bis ÄV-FW-04 betreffen nur nachgeordnete Konzeptdokumente und Kataloge.

## Offene Punkte

1. **Frist des Gateways für den Anbieteraufruf.** Bestimmt A-FW2. Optionen: (a) Anbieterfrist 90 s, Frist der lokalen Prüfung höchstens 20 s, Oberfläche 120 s; (b) Frist je Route, Oberfläche liest sie aus der Modellliste. Empfehlung (a) für Demo D1, (b) für den Piloten.
2. **Statuskanal (GAP-UX-01).** Ohne ihn bleiben `chat.status.check_slow.body` und `chat.status.model_slow.body` ungenutzt, und F25 kann nur «unklar» sagen.
3. **`pd=true` bei 502 unterscheiden.** Der Vertrag fasst «übermittelt» und «könnte übermittelt sein» zusammen. Option: zusätzlicher Wert `provider_dispatched: "unknown"`. Empfehlung: im MVP beim Boolean bleiben und «unklar» anzeigen.
4. **Schwellen nach Messung** aus dem Local-AI-Spike und dem Piloten festlegen (A-FW1).
5. **Englische Fassung** der neuen Texte fehlt (ÄV-FW-02).
6. **Wirksame Limits für die Oberfläche (GAP-UX-11).** Ohne sie kann F02 (400 `LIMIT_EXCEEDED`) kein konkretes Limit nennen. Empfehlung: Gateway liefert die Limits je Route mit der Modellliste; bis dahin generischer Text.
