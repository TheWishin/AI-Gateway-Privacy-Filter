# Datenschutz-Vorschau vor dem Senden (Webchat, S-10)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 User Journey 2 und 3, §06 `POST /api/v1/privacy/preview` und Fehlervertrag, §03 Transformation und Fail closed, P04, P07

## 1. Zweck, Grundlagen, Abgrenzung

Dieses Dokument legt den Bereich «Lokale Vorschau» im Webchat fest: Auslöser, Anzeige je Entscheid, Zustände, Texte, Tastatur, Screenreader, Breiten. Es wiederholt nicht:

| Grundlage | Was dort steht und hier nur verwendet wird |
|---|---|
| `docs/ux/ux-konzept.md` | Screen S-10, Zustand `previewing` (4.2), Fehlerkatalog (4.3), Kategoriennamen (4.4), Hinweistexte (4.5), Chat-Speicher (6.3), UX-103 bis UX-105 |
| `docs/ux/designsystem/komponente-text-vergleich.md` | Komponente `TextComparison`: Datenregeln D1 bis D12, Platzhalter-Grammatik (2.1), Kennzeichnung ohne Farbe (5), zugängliche Namen (6.1), Kontrastnachweis (7), Texte T1 bis T15 |
| `docs/ux/screens/user/chat-ansicht.md` | Eingabebereich B6, Sperre während einer Anfrage (CHAT-R29), Tab-Reihenfolge (CHAT-R41), Kürzel Senden (CHAT-T31) |
| `docs/architecture/api-vertrag.md` 6.6, 6.8 und `packages/contracts/openapi/gateway-v1.yaml` | Vertragsentwurf: Anfrage `{model, text}`, Antwort `{decision, category_counts, transformed_text?}`, `Retry-After` in ganzen Sekunden, `details.reason` |

Nicht Teil dieses Pakets: Sendeablauf, Sperrkarte beim Senden, Antwortansicht, Sitzungsablauf. Regeln heissen `PV-nn`, Texte tragen eine Text-ID `preview.*`. Beispiele sind synthetisch (Charter §11).

## 2. Was der Vertrag hergibt

| Der Client kennt | Der Client kennt nicht |
|---|---|
| den eigenen Entwurf (Arbeitsspeicher des Tabs) | Fundstellen, Offsets, Treffertexte |
| `decision`: allow, pseudonymize, redact, block | Regel, Schwelle, Konfidenz, Grund einer Sperre |
| `category_counts`: Anzahl je Kategorie | welche Stelle zu welcher Kategorie gehört |
| `transformed_text`, nur wenn nicht gesperrt | ob etwas übersehen wurde |

- **PV-01** Angezeigt werden aus der Antwort nur Entscheid, Kategorienzählung und transformierter Text. Die Stellenzahlen der Legende zählt der Client lokal aus den Platzhaltern in `transformed_text` (Komponente 2.1); sie werden getrennt von `category_counts` beschriftet und nicht verrechnet (Komponente A5).
- **PV-02** Im eigenen Text wird nichts markiert (Komponente, offener Punkt 2).
- **PV-03** Die Vorschau löst nie einen Provideraufruf aus und ist kein Sendeweg. Der Vorschaubereich enthält keine Sendeaktion; gesendet wird nur über «Senden» im Eingabebereich, mit vollständiger neuer Prüfung (Komponente D9, UX-104).
- **PV-04** Das Ergebnis liegt nur im Chat-Speicher des Tabs (ux-konzept 6.3) und wird entfernt bei Schliessen, veraltetem Entwurf, Senden, Reload, Abmelden, Organisationswechsel. Nichts davon in URL, `localStorage`, `sessionStorage`, IndexedDB, Attributen oder Konsolenausgaben (Komponente D7).

## 3. Auslöser

- **PV-10** Schaltfläche `preview.trigger` im Eingabebereich links von «Senden», Nebenaktion (umrissen). Sie wird nur gerendert, wenn `GET /api/v1/me` den Scope `privacy:preview` liefert (ux-konzept 3.3, Rollenmatrix Fussnote 3). Darunter steht `preview.trigger_hint`, verknüpft per `aria-describedby`.
- **PV-11** Keine automatische Vorschau beim Tippen, Einfügen oder vor dem Senden (§06: rate-limited; api-vertrag 6.8).
- **PV-12** Leerer Entwurf: keine Anfrage; `preview.input_required` erscheint am Feld, Fokus ins Eingabefeld.
- **PV-13** Während checking und processing ist der Auslöser gesperrt (CHAT-R29, Grund CHAT-T47).
- **PV-14** Die Anfrage enthält `model` (gewählter Alias) und `text` (nur der Entwurf, nicht der Verlauf). Folgen: Abschnitt 7.
- **PV-15** Der Vorschaubereich wird beim ersten Auslösen in das Dokument eingefügt, zwischen Nachrichtenliste (B4) und Eingabebereich (B6). Er ist kein Dialog; der Entwurf bleibt bearbeitbar.

## 4. Aufbau

### 4.1 Wireframe 1280 px, Entscheid `redact`

```text
+------------------------------------------------------------------------------------------+
| Lokale Vorschau                                                    [Vorschau schliessen] |
| Geprüft · 2 Stellen ersetzt, 1 Stelle geschwärzt. Es wurde nichts an das gewählte        |
| Modell gesendet.                                                                         |
| Geprüft für Modell approved-general.                                                     |
+------------------------------------------------------------------------------------------+
| Legende                                                                                  |
|  |[X_1]|  Ersetzt durch einen nummerierten Platzhalter, durchgezogener Rahmen: 2 Stellen |
|  :[...]:  Geschwärzt, gestrichelter Rahmen: 1 Stelle                                     |
|  Erkannt nach Kategorie: Finanzangaben (z. B. IBAN, Kartennummer): 1,                    |
|  Kontaktangaben: 1, Personennamen: 1                                                     |
+--------------------------------------------+---------------------------------------------+
| Ihr Text – aus Ihrem Eingabefeld,          | So würde der Text gesendet – Stand dieser   |
| ohne Markierung                            | Vorschau                                    |
| Bitte schreibe an Demo Person              | Bitte schreibe an |[PERSON_1]|              |
| (demo@example.test). Die Rückzahlung geht  | (|[EMAIL_1]|). Die Rückzahlung geht auf     |
| auf CH90 0099 9000 0123 4567 8.            | :[REDACTED]:.                               |
+--------------------------------------------+---------------------------------------------+
| Die Erkennung ist nicht lückenlos. Prüfen Sie den Text im Feld «So würde der Text        |
| gesendet» selbst, bevor Sie senden.                                                      |
| Die Originalwerte werden nicht gespeichert und nicht wieder eingesetzt. Auch in der      |
| Antwort des Modells bleiben die Platzhalter stehen; ersetzen Sie sie bei Bedarf selbst.  |
| Beim Senden wird der Text erneut geprüft. Das Ergebnis kann von dieser Vorschau          |
| abweichen.                                                                               |
| > Was bedeuten die Platzhalter?                                                          |
+------------------------------------------------------------------------------------------+
| [Text bearbeiten]   [Entwurf verwerfen]                                                  |
+------------------------------------------------------------------------------------------+
```

`|[PERSON_1]|` steht für den durchgezogenen 2px-Rahmen, `:[REDACTED]:` für den gestrichelten (Komponente 5). Die IBAN ist erfunden und rechnerisch gültig (MOD-97 nachgerechnet am 15.12.2026, Rest 1; dieselbe wie in der Komponentenprobe).

### 4.2 Bereiche

Bereiche des Vorschaubereichs heissen `V1` bis `V5`; `B4` und `B6` bezeichnen die Bereiche aus `chat-ansicht.md` (Nachrichtenliste, Eingabebereich).

| Nr. | Bereich | Inhalt | Regel |
|---|---|---|---|
| V1 | Kopf | `preview.title`, Statuszeile (Zustandswort plus Satz), `preview.scope_line`, `preview.close` | **PV-20** Das Ergebnis steht als Wort und Satz, nie nur als Farbe oder Symbol |
| V2 | Legende | `preview.legend_replaced`, `preview.legend_redacted`, `preview.legend_categories` | **PV-21** Kategorien mit Namen aus ux-konzept 4.4 und Zahl als Ziffer, Reihenfolge wie dort, Kategorien mit 0 entfallen; unbekannter Schlüssel zählt als `preview.cat_other`, nie als roher Schlüssel |
| V3 | Gegenüberstellung | links `preview.col_own`, rechts `preview.col_sent` | **PV-22** reiner Text, Zeilenumbrüche erhalten, kein HTML, keine automatischen Links (§07 User Journey 4) |
| V4 | Feste Hinweise | `preview.limit`, `preview.no_restore`, `preview.recheck`; aufklappbar `preview.placeholders_summary` mit `preview.placeholders` und `preview.pseudonymized_note` | **PV-23** Die festen Hinweise je Entscheid (Abschnitt 5: bei pseudonymize und redact `preview.limit`, `preview.no_restore`, `preview.recheck`; bei allow `preview.no_hits_limit` bzw. `preview.limit` und `preview.recheck`; bei block `preview.blocked_note`) stehen sichtbar, nicht einklappbar, nicht wegklickbar |
| V5 | Aktionen | je Entscheid (Abschnitt 5) | Nebenaktionen umrissen; Sendeaktion gibt es hier nicht (PV-03) |

- **PV-24** Abweichung von Komponente D11: Im Webchat gibt es keine Schaltfläche «Geprüften Text kopieren». Begründung: Eine kopierte Fassung wirkt bereinigt und wird leicht in andere Dienste übertragen; die Erkennung ist nicht lückenlos. Markieren und Kopieren von Hand bleibt möglich. In der Simulation des Policy-Editors (S-33, nur synthetische Texte) bleibt die Schaltfläche. Abstimmung: OP-PV-05.
- **PV-25** Platzhalter werden nach Komponente 2.1 erkannt und nach Komponente 5 gekennzeichnet: Wortlaut (`[TYP_n]` gegen `[REDACTED]`), Linienart (durchgezogen `--gw-border-control` in `brand` mit Fläche `accent-soft`, gestrichelt in `text` ohne Fläche) und zugänglicher Name (Komponente 6.1). Farbe ist nie das einzige Merkmal. Platzhalter brechen nicht im Namen um, sind keine Links und haben keinen Tooltip.

## 5. Entscheidungstabelle

| `decision` | Statuszeile (V1) | Textdarstellung (V3) | Kategorienzählung (V2) | Feste Hinweise (V4) | Senden | Text bearbeiten | Verwerfen |
|---|---|---|---|---|---|---|---|
| allow, Zählung leer | `preview.status_no_hits` + `preview.no_hits` | nur rechte Spalte «So würde der Text gesendet»; `preview.no_hits_limit` direkt darunter | entfällt | `preview.recheck` | über «Senden» im Eingabebereich | ja | `preview.close`, `preview.discard` |
| allow, Zählung nicht leer | `preview.status_checked` + `preview.allow_counts` | nur rechte Spalte, ohne `preview.no_hits_limit` | im Satz `preview.allow_counts` | `preview.limit`, `preview.recheck` | über «Senden» im Eingabebereich | ja | `preview.close`, `preview.discard` |
| pseudonymize | `preview.status_checked` + `preview.transformed` | beide Spalten, Platzhalter gekennzeichnet | Legende V2 | `preview.limit`, `preview.no_restore`, `preview.recheck` | über «Senden» im Eingabebereich | ja | `preview.close`, `preview.discard` |
| redact | `preview.status_checked` + `preview.transformed` | beide Spalten; `[REDACTED]` und gegebenenfalls nummerierte Platzhalter | Legende V2 | wie pseudonymize | über «Senden» im Eingabebereich | ja | `preview.close`, `preview.discard` |
| block | `preview.status_blocked` + `preview.blocked` (ohne Zählung: `preview.blocked_no_counts`) | **keine**: weder Entwurf noch transformierter Text | im Satz `preview.blocked` | `preview.blocked_note` | im Vorschaubereich nicht angeboten; «Senden» im Eingabebereich bleibt (PV-32) | ja | `preview.close`, `preview.discard` |

- **PV-30** Bei block wird ein trotzdem geliefertes `transformed_text` ungelesen verworfen (Komponente D8). Fehlt bei nicht gesperrtem Ergebnis `transformed_text` oder ist `decision` unbekannt: Fehlerzustand mit `preview.err_generic` (Komponente D10).
- **PV-31** Bei block nennt kein Text einen Grund über die Kategorien hinaus und keine Stelle (Komponente 4, Zusatzregel 2).
- **PV-32** Kein «Trotzdem senden», keine Ausnahme-Aktion (§07 User Journey 3). «Senden» im Eingabebereich bleibt bedienbar: Die Vorschau ist keine Entscheidstelle, das Gateway sperrt beim Senden selbst (Alternative: OP-PV-03).
- **PV-33** Text bearbeiten: Fokus ins Eingabefeld, Schreibmarke am Ende; das Ergebnis bleibt bis zur ersten Änderung stehen. Vorschau schliessen: entfernt den Bereich, Entwurf bleibt. Entwurf verwerfen: Rückfrage an Ort und Stelle (`preview.discard_confirm`, `preview.discard_no`, `preview.discard_yes`), danach Entwurf und Vorschau leer, Meldung `preview.discarded`.
- **PV-34** **Annahme:** allow mit nicht leerer Zählung kommt vor, wenn die Richtlinie eine Kategorie zulässt. Dann sagen `preview.status_no_hits` und `preview.no_hits` («keine Angaben erkannt») nicht die Wahrheit; sie werden durch `preview.status_checked` und `preview.allow_counts` ersetzt, und statt `preview.no_hits_limit` («Das heisst nicht, dass …») steht `preview.limit`.

## 6. Zustände

```mermaid
stateDiagram-v2
    [*] --> geschlossen
    geschlossen --> laedt: Lokale Vorschau
    laedt --> ergebnis: 200
    laedt --> fehler: 4xx, 5xx, keine Antwort, Zeitlimit
    laedt --> leer: Abbrechen
    laedt --> veraltet: Entwurf oder Modell geändert
    ergebnis --> veraltet: Entwurf oder Modell geändert
    leer --> laedt: Lokale Vorschau
    veraltet --> laedt: Vorschau erneut starten
    fehler --> laedt: Erneut versuchen
    ergebnis --> geschlossen: Schliessen, Verwerfen, Senden
    veraltet --> geschlossen: Schliessen, Verwerfen, Senden
    fehler --> geschlossen: Schliessen
    leer --> geschlossen: Schliessen
```

| Zustand | Anzeige | Nächster Schritt |
|---|---|---|
| leer | `preview.empty` | Auslöser im Eingabebereich; `preview.close` |
| lädt | `preview.loading`, Bereich mit `aria-busy="true"`; ab 10 Sekunden zusätzlich `preview.loading_long`; kein Fortschrittsbalken | `preview.cancel`; Entwurf bleibt bearbeitbar |
| Ergebnis | Abschnitte 4 und 5 | Aktionen gemäss Abschnitt 5 |
| veraltet | `preview.status_stale` + `preview.stale` bzw. `preview.stale_model`; **PV-40** V2 bis V4 werden sofort entfernt, nicht ausgegraut | `preview.restart`, `preview.close`; keine automatische Neuberechnung |
| Fehler 503 `PRIVACY_UNAVAILABLE` | `preview.status_error` + `preview.err_unavailable` | `preview.retry` von Hand; `preview.close` |
| Fehler 429 `RATE_LIMITED` | `preview.err_rate` (bzw. `preview.err_rate_one`, `preview.err_rate_minutes`, `preview.err_rate_unknown`) + `preview.send_still_possible`; bei `BUDGET_EXHAUSTED` nur `preview.err_budget` (PV-44) | warten; Auslöser und `preview.retry` bis Ablauf `aria-disabled="true"`; danach `preview.rate_ready` |
| Fehler 403, `details.reason: INSUFFICIENT_SCOPE` | `preview.err_scope` + `preview.send_still_possible` | `preview.close`; **PV-41** danach lädt der Client `GET /api/v1/me` neu und entfernt den Auslöser, wenn der Scope fehlt; kein «Erneut versuchen» |
| Fehler 413 `PAYLOAD_TOO_LARGE` | `preview.err_too_large` | Entwurf kürzen, `preview.restart` |
| Fehler Netz oder Zeitlimit | `preview.err_network` | `preview.retry`, `preview.close` |
| übrige Fehler (400, 500, unbekannter Code, anderer 403-Grund, PV-30) | `preview.err_generic` | `preview.close` |
| Fehler 401 | `preview.err_session` (= `error.session`, ux-konzept 4.3) | Ablauf im Paket Sitzungsablauf |

- **PV-42** Trifft eine Antwort nach einer Änderung von Entwurf oder Modell ein, wird sie verworfen; angezeigt wird «veraltet».
- **PV-43** «Abbrechen» beendet nur das Warten im Browser; kein Text behauptet, die Prüfung sei serverseitig gestoppt worden.
- **PV-44** Wartezeit bei 429 aus `Retry-After` (ganze Sekunden, api-vertrag 6.6). Bei 1 Sekunde `preview.err_rate_one`, bis 119 Sekunden `preview.err_rate`, ab 120 Sekunden `preview.err_rate_minutes` mit aufgerundeten Minuten. `Retry-After: 0` gilt als 1 Sekunde. Nicht lesbarer Wert: `preview.err_rate_unknown`, Sperre 60 Sekunden (**Annahme**). Bei `details.reason: BUDGET_EXHAUSTED` (api-vertrag 6.6) erscheint `preview.err_budget` ohne `preview.send_still_possible` und ohne Wartezeit, weil dann auch das Senden scheitern kann. Der sichtbare Wert zählt nicht sekündlich herunter; nach Ablauf erscheint `preview.rate_ready`.
- **PV-45** Verzweigt wird nur über `error.code` und `details.reason`; `error.message` wird nie angezeigt. Jede Fehleranzeige mit `request_id` endet mit `preview.ref` und `preview.ref_copy`.
- **PV-46** Kein Fehlertext sagt etwas über den Inhalt des Entwurfs. `preview.err_unavailable` sagt, dass ohne Prüfung auch beim Senden nichts übermittelt wird (§03 Fail closed).
- **PV-47** **Annahme:** Zeitlimit im Browser 30 Sekunden; der Wert kommt nach dem Local-AI-Benchmark aus der Limit-Konfiguration (Komponente A6, GAP-UX-11).

## 7. Vorschau und späteres Senden

Die Vorschau ist eine Momentaufnahme; beim Senden prüft das Gateway neu.

| Ursache einer Abweichung | Grundlage | Für die Person erkennbar |
|---|---|---|
| Entwurf oder Modell geändert | PV-40 | ja, Zustand «veraltet» |
| andere Policy-Version inzwischen aktiv | §03 Policy-Format, T09 | nur mit Option B in OP-PV-01 |
| beim Senden wird der ganze Verlauf geprüft, in der Vorschau nur der Entwurf; Nummern können sich verschieben, eine Sperre kann aus einer früheren Nachricht stammen | §06 Data Plane, PV-14 | nein; abgedeckt durch `preview.recheck` |
| lokales Modell liefert für denselben Text nicht zwingend dasselbe Ergebnis (**Annahme**, im Local-AI-Spike zu messen) | §03 Lokaler KI-Classifier | nein; abgedeckt durch `preview.recheck` |
| Prüfung beim Senden nicht verfügbar | §03 Fail closed | ja, Fehlerkarte im Chat |

- **PV-50** `preview.recheck` steht bei jedem nicht gesperrten Ergebnis und ist nicht ausblendbar.
- **PV-51** Kein Vorschautext verwendet «sicher», «geschützt», «anonym», «garantiert» oder «freigegeben» als Aussage über den Entwurf.
- **PV-52** Beim Senden wird die Vorschau geschlossen; danach gilt allein die Anzeige des Chats. Zwei Darstellungen desselben Texts mit unterschiedlichem Ergebnis stehen nie nebeneinander.

## 8. Texttabelle

Sie-Form, Schweizer Rechtschreibung, keine Ausrufezeichen, keine Emojis. Quelle **K** = wörtlich aus `komponente-text-vergleich.md` (Nummer in Klammern), **S** = neu in diesem Paket. Variablen in geschweiften Klammern; Einzahl und Mehrzahl ausgeschrieben, zum Beispiel «1 Stelle», «1 Sekunde» (Komponente 8, Regel 3). Englische Fassung: OP-PV-06.

| Text-ID | Ort | Quelle | Text |
|---|---|---|---|
| `preview.trigger` | Schaltfläche Chat-B6 | S (= CHAT-T39) | Lokale Vorschau |
| `preview.trigger_hint` | Hilfetext unter dem Auslöser | S | Zeigt, was vor dem Versand ersetzt würde. Es wird nichts an das gewählte Modell gesendet. Tastenkürzel: Strg+Umschalt+Eingabe oder Cmd+Umschalt+Eingabe. |
| `preview.input_required` | Hinweis am Eingabefeld | S | Geben Sie zuerst einen Text ein. |
| `preview.title` | Überschrift V1 | K (3) | Lokale Vorschau |
| `preview.close` | Schaltfläche V1 | K (4) | Vorschau schliessen |
| `preview.scope_line` | V1, unter der Statuszeile | S | Geprüft für Modell {Alias}. |
| `preview.empty` | Zustand leer | K (T1) | Noch keine Vorschau. Geben Sie einen Text ein und wählen Sie «Lokale Vorschau». Der Text wird geprüft, aber nicht an das gewählte Modell gesendet. |
| `preview.loading` | Zustand lädt | K (T2) | Die lokale Prüfung läuft. Es wird nichts an das gewählte Modell gesendet. |
| `preview.loading_long` | lädt, ab 10 Sekunden | S | Die Prüfung dauert länger als üblich. Sie können warten oder abbrechen. |
| `preview.cancel` | Schaltfläche lädt | K (4) | Abbrechen |
| `preview.cancelled` | Statusmeldung | S | Die Vorschau wurde abgebrochen. Es wurde nichts an das gewählte Modell gesendet. |
| `preview.status_checked` | Zustandswort | K (5) | Geprüft |
| `preview.status_no_hits` | Zustandswort | K (5) | Geprüft, keine Treffer |
| `preview.status_blocked` | Zustandswort | K (5) | Gesperrt |
| `preview.status_stale` | Zustandswort | K (5) | Veraltet |
| `preview.status_error` | Zustandswort | K (5) | Fehler |
| `preview.transformed` | Statuszeile | K (T3) | {n} Stellen ersetzt, {m} Stellen geschwärzt. Es wurde nichts an das gewählte Modell gesendet. |
| `preview.no_hits` | Statuszeile | K (T4) | Die lokale Prüfung hat keine Angaben erkannt, die ersetzt oder geschwärzt würden. |
| `preview.no_hits_limit` | unter der Fassung | K (T5) | Das heisst nicht, dass der Text keine Personendaten enthält. Die Erkennung ist nicht lückenlos. Prüfen Sie den Text selbst, bevor Sie senden. |
| `preview.allow_counts` | Statuszeile | S | Die lokale Prüfung hat Angaben erkannt, die nach der Richtlinie Ihrer Organisation unverändert gesendet würden: {Kategorien mit Anzahl}. |
| `preview.legend_replaced` | Legende | K (T14) | Ersetzt durch einen nummerierten Platzhalter, durchgezogener Rahmen: {n} Stellen |
| `preview.legend_redacted` | Legende | K (T14) | Geschwärzt, gestrichelter Rahmen: {m} Stellen |
| `preview.legend_categories` | Legende | K (T14) | Erkannt nach Kategorie: {Kategorien mit Anzahl} |
| `preview.cat_other` | Kategorie ohne bekannten Namen | S | Weitere Angaben |
| `preview.col_own` | Spaltentitel links | K (T15) | Ihr Text – aus Ihrem Eingabefeld, ohne Markierung |
| `preview.col_sent` | Spaltentitel rechts | K (T15) | So würde der Text gesendet – Stand dieser Vorschau |
| `preview.limit` | fester Hinweis, alle Breiten (Komponente 8, Regel 1: keine Lagewörter) | K (T7) | Die Erkennung ist nicht lückenlos. Prüfen Sie den Text im Feld «So würde der Text gesendet» selbst, bevor Sie senden. |
| `preview.no_restore` | fester Hinweis | K (T12) | Die Originalwerte werden nicht gespeichert und nicht wieder eingesetzt. Auch in der Antwort des Modells bleiben die Platzhalter stehen; ersetzen Sie sie bei Bedarf selbst. |
| `preview.recheck` | fester Hinweis | K (T10) | Beim Senden wird der Text erneut geprüft. Das Ergebnis kann von dieser Vorschau abweichen. |
| `preview.placeholders_summary` | aufklappbar | K (6.3) | Was bedeuten die Platzhalter? |
| `preview.placeholders` | aufgeklappt | K (T11) | Angaben in eckigen Klammern wie [PERSON_1] oder [REDACTED] sind Platzhalter. Das Modell erhält an diesen Stellen nicht den Originalwert. Gleiche Nummer bedeutet gleiche Angabe innerhalb einer Anfrage. |
| `preview.pseudonymized_note` | aufgeklappt | K (T13) | Auch ersetzte Texte können Rückschlüsse auf Personen zulassen. |
| `preview.blocked` | Statuszeile bei block | K (T6) | Dieser Text würde nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt. Die lokale Prüfung hat erkannt: {Kategorien mit Anzahl}. Mindestens eine dieser Kategorien ist gesperrt. Es wurde nichts an das gewählte Modell gesendet. Entfernen oder verallgemeinern Sie die betroffenen Angaben und starten Sie die Vorschau erneut. |
| `preview.blocked_no_counts` | block ohne Zählung | S | Dieser Text würde nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt. Die Prüfung nennt keine Kategorie. Es wurde nichts an das gewählte Modell gesendet. Ändern Sie den Text und starten Sie die Vorschau erneut. |
| `preview.blocked_note` | Hinweis bei block | K (T8) | Ein gesperrter Text wird nicht in veränderter Form angezeigt. Die Erkennung ist nicht lückenlos. |
| `preview.edit` | Aktion V5 | K (4) | Text bearbeiten |
| `preview.discard` | Aktion V5 | S | Entwurf verwerfen |
| `preview.discard_confirm` | Rückfrage V5 | S | Wenn Sie den Entwurf löschen, lässt er sich nicht wiederherstellen. |
| `preview.discard_yes` | Schaltfläche Rückfrage | S | Entwurf löschen |
| `preview.discard_no` | Schaltfläche Rückfrage | S | Entwurf behalten |
| `preview.discarded` | Statusmeldung | S | Der Entwurf wurde gelöscht. |
| `preview.stale` | Zustand veraltet | K (T9) | Sie haben den Text seit der Vorschau geändert. Das frühere Ergebnis wird nicht mehr angezeigt. |
| `preview.stale_model` | veraltet nach Modellwechsel | S | Sie haben das Modell seit der Vorschau gewechselt. Das frühere Ergebnis wird nicht mehr angezeigt. |
| `preview.restart` | Schaltfläche veraltet, 413 | K (4) | Vorschau erneut starten |
| `preview.err_unavailable` | Fehler 503 | K (4.1) | Vorschau nicht möglich: Die lokale Prüfung ist zurzeit nicht verfügbar. Ohne Prüfung wird nichts übermittelt. Das gilt auch für das Senden. Versuchen Sie es später erneut. |
| `preview.err_rate` | Fehler 429 | K (4.1) | Vorschau nicht möglich: Zu viele Anfragen. Versuchen Sie es in {Sekunden} Sekunden erneut. |
| `preview.err_rate_one` | Fehler 429, Wartezeit 1 Sekunde | S | Vorschau nicht möglich: Zu viele Anfragen. Versuchen Sie es in 1 Sekunde erneut. |
| `preview.err_rate_minutes` | Fehler 429, ab 120 Sekunden | S | Vorschau nicht möglich: Zu viele Anfragen. Versuchen Sie es in {Minuten} Minuten erneut. |
| `preview.err_rate_unknown` | Fehler 429 ohne lesbare Wartezeit | S | Vorschau nicht möglich: Zu viele Anfragen. Versuchen Sie es in einer Minute erneut. |
| `preview.err_budget` | Fehler 429, `BUDGET_EXHAUSTED` | S | Vorschau nicht möglich: Das Nutzungsbudget Ihrer Organisation ist ausgeschöpft. Wenden Sie sich an die für das Budget zuständige Person Ihrer Organisation. |
| `preview.rate_ready` | Statusmeldung nach Ablauf | S | Sie können die Vorschau wieder starten. |
| `preview.send_still_possible` | Zusatz bei 429 und 403 | S | Senden ist weiterhin möglich. Ihr Text wird dabei geprüft. |
| `preview.err_scope` | Fehler 403 Scope | K (4.1) | Die Vorschau ist für Sie nicht freigegeben. Wenden Sie sich an die für Berechtigungen zuständige Person Ihrer Organisation. |
| `preview.err_too_large` | Fehler 413 | K (4.1) | Vorschau nicht möglich: Der Text ist zu lang. Kürzen Sie ihn und starten Sie die Vorschau erneut. |
| `preview.err_network` | keine Antwort, Zeitlimit | K (4.1) | Keine Verbindung zum Gateway. Die Vorschau wurde nicht erstellt. Prüfen Sie Ihre Verbindung und versuchen Sie es erneut. |
| `preview.err_generic` | übrige Fehler | K (4.1) | Die Vorschau konnte nicht erstellt werden. Es wird kein Ergebnis angezeigt. |
| `preview.err_session` | Fehler 401 | ux-konzept 4.3 `error.session` | Ihre Sitzung ist nicht mehr gültig. Ihr Entwurf bleibt sichtbar, bis Sie sich neu anmelden; danach ist der Verlauf gelöscht. |
| `preview.retry` | Schaltfläche Fehler | K (4) | Erneut versuchen |
| `preview.ref` | Fehlerfuss | K (4.1) | Referenz: {request_id} |
| `preview.ref_copy` | Schaltfläche Fehlerfuss | K (4) | Referenz kopieren |
| `preview.policy_changed` | Hinweis nach dem Senden, nur Option B in OP-PV-01 | S | Seit Ihrer Vorschau gilt eine andere Fassung der Richtlinie Ihrer Organisation. Das Ergebnis beim Senden kann deshalb von der Vorschau abweichen. |

Zugängliche Namen der Platzhalter («Platzhalter für Person n» usw.) stehen in Komponente 6.1 und werden nicht dupliziert.

## 9. Tastatur und Fokus

| Regel | Prüfbar als |
|---|---|
| **PV-60** Tab-Reihenfolge folgt der DOM-Reihenfolge: Chat-B4 Nachrichtenliste → Vorschaubereich (`preview.close` → linke Spalte, nur wenn scrollbar → rechte Spalte, nur wenn scrollbar → `preview.placeholders_summary` → Aktionen V5 in Dokumentreihenfolge; im Fehlerzustand `preview.retry`, `preview.ref_copy`) → Chat-B5 («Warten beenden», nur während einer Anfrage) → Chat-B6 (Textfeld, `preview.trigger`, Senden), ergänzend zu CHAT-R41 | Tab-Durchlauf ohne Maus; kein `tabindex` grösser 0 |
| **PV-61** Strg+Umschalt+Eingabe bzw. Cmd+Umschalt+Eingabe im Textfeld löst die Vorschau aus; Strg+Eingabe sendet (CHAT-T31). Keine Kürzel aus einem einzelnen Zeichen (WCAG 2.1.4). Die Tastentabelle in `chat-ansicht.md` nennt das Kürzel noch nicht (OP-PV-08) | Kürzel wirkt nur mit Fokus im Textfeld; Kürzel steht sichtbar in `preview.trigger_hint` |
| **PV-62** Esc schliesst die Vorschau nicht (kein Dialog, Komponente 6.3); Esc schliesst nur die offene Rückfrage «Entwurf verwerfen» | Fokus danach auf `preview.discard` |
| **PV-63** Nach dem Auslösen und bei jedem Wechsel zu Ergebnis, Fehler oder leer bleibt der Fokus, wo er ist; der Wechsel wird über die Statuszeile angekündigt (Komponente 6.2, Regel 4). Verschwindet das fokussierte Element mit dem Wechsel (`preview.cancel`, `preview.retry`, `preview.restart`), geht der Fokus auf `preview.trigger`, nie auf den Seitenanfang | Fokus vor und nach dem Ergebnis identisch; nach «Abbrechen» und «Erneut versuchen» auf dem Auslöser |
| **PV-64** Wechsel zu «veraltet» bewegt den Fokus nie | Fokus bleibt im Textfeld |
| **PV-65** Text bearbeiten: Fokus ins Textfeld, Schreibmarke am Ende. Vorschau schliessen: Fokus auf `preview.trigger`, nach 403 (Auslöser entfernt, PV-41) ins Textfeld. Entwurf löschen: Fokus ins leere Textfeld. Entwurf verwerfen: Fokus auf `preview.discard_no`. Senden: gemäss `chat-ansicht.md` | je Aktion ein Testfall |
| **PV-66** Gesperrte Schaltflächen (PV-13, 429) bleiben fokussierbar (`aria-disabled="true"`, nicht `disabled`) und nennen den Grund im verknüpften Text | Fokus erreichbar, Aktivierung ohne Wirkung |
| **PV-67** Fokusring `--gw-focus-width` in `focus`, Abstand `--gw-focus-offset`; nicht durch scrollbare Spalten oder die Karte abgeschnitten (kein `overflow: hidden` auf der Karte) | Sichtprüfung hell und dunkel; Kontrast gemäss Komponente 7 |

## 10. Screenreader

| Regel | Umsetzung |
|---|---|
| **PV-70** Bereich | `<section aria-labelledby>` mit Überschrift eine Stufe unter dem Seitentitel; kein `role="dialog"`, keine Fokusfalle |
| **PV-71** Statuszeile | `role="status"`, `aria-atomic="true"`, dauerhaft im DOM, solange der Bereich besteht; beim Einfügen des Bereichs (PV-15) zunächst leer, der erste Text folgt erst danach (Komponente 6.2, Regel 1); angekündigt werden Zustandswort und Satz, einmal je Wechsel, inklusive «Gesperrt» (Komponente 6.2) |
| **PV-72** Fehler | `role="alert"` für `preview.err_*` samt Zustandswort «Fehler»; die Statuszeile wird dabei geleert, damit nichts doppelt angesagt wird (Komponente 6.2, Regel 3); die Wartezeit bei 429 ist Teil des einmal angesagten Satzes |
| **PV-73** Kein Inhalt in Live-Regionen | Entwurf und Fassung werden nie über `status` oder `alert` vorgelesen |
| **PV-74** Meldungen ohne sichtbaren Bereich | `preview.cancelled`, `preview.discarded`, `preview.rate_ready` gehen über dieselbe Statusregion |
| **PV-75** Gegenüberstellung | zwei Gruppen mit `aria-labelledby` auf den Spaltentitel; scrollbare Spalte zusätzlich `tabindex="0"` |
| **PV-76** Platzhalter | `span` ohne Rolle mit verborgenem zugänglichem Namen und sichtbarem Platzhalter `aria-hidden="true"`; der verborgene Text mit `user-select: none` (Komponente 6.1) |
| **PV-77** Legende und Kategorien | Gruppe «Legende» mit `<ul>`; jede Zeile ein zusammenhängender Text |
| **PV-78** Platzhalter-Erklärung | `details`/`summary`; Inhalt folgt direkt im Dokument |
| **PV-79** Rückfrage | Gruppe an Ort und Stelle in V5 mit `preview.discard_confirm` als Name |

## 11. Breiten, hell und dunkel

Masse nur aus den Hausstil-Tokens (`docs/ux/designsystem/tokens.css`): Karte `surface`, `--gw-radius-card`, Schaltflächen mindestens `--gw-size-control-min`, Text mindestens 16px mit `--gw-leading-ui`, Hilfetexte mindestens 14px in `text-muted`, Trennlinien `line` mit `--gw-border-hairline`.

| Regel | 1280 px | 768 px | 390 px |
|---|---|---|---|
| **PV-80** Gegenüberstellung | zwei Spalten, je halbe Breite, Abstand `--gw-space-4` | zwei Spalten (Umbruchpunkt 768 px, Komponente 3.1) | gestapelt: Legende, Ihr Text, Fassung, Hinweise; Hinweistexte unverändert (keine Lagewörter) |
| **PV-81** Höhe | ab 24rem eigene Bildlaufleiste je Spalte | wie 1280 | wie 1280 |
| **PV-82** Aktionen V5 | eine Zeile, linksbündig, Abstand `--gw-space-2` | eine Zeile, Umbruch erlaubt | untereinander, volle Breite |
| **PV-83** Kopf | Titel links, Schliessen rechts | wie 1280 | Schliessen unter dem Titel, volle Breite |
| **PV-84** Innenabstand Karte | `--gw-space-6` | `--gw-space-6` | `--gw-space-4` |

- **PV-85** Kein waagrechtes Scrollen der Seite; lange Zeichenfolgen brechen um, Platzhalter bleiben ganz. DOM-Reihenfolge bei allen Breiten gleich.
- **PV-86** 200 % Zoom und 320 CSS-Pixel: Verhalten wie 390 px, ohne Verlust von Inhalt oder Aktion.
- **PV-87** Hell und dunkel folgen `prefers-color-scheme`; Fläche und Textfarbe immer als Paar. Fehler mit Zustandswort «Fehler» und Rahmen `--gw-border-control` in `danger`; `danger` trägt nie allein die Bedeutung. Gesperrt mit doppelter Linie nach Komponente 5.
- **PV-88** Ein- und Ausblenden höchstens `--gw-motion-slow`; mit `prefers-reduced-motion: reduce` ohne Bewegung.
- **PV-89** Abnahme je Zustand (leer, lädt, allow ohne und mit Zählung, pseudonymize, redact, block, veraltet, 503, 429, 403, 413) bei 1280, 768 und 390 px, jeweils hell und dunkel (Charter §12; über die Hausstil-Mindestabnahme mit 768 nur hell hinaus), jeweils mit Tastatur, mit einem Entwurf von 2 Zeichen und einem an der Längengrenze.

## 12. Änderungsvorschläge und Annahmen

| Kennung | Art | Inhalt | Begründung |
|---|---|---|---|
| ÄV-PV-01 | Änderungsvorschlag | `X-Policy-Version` auch auf der Preview-Antwort verbindlich machen (§06 nennt für die Preview keine Header; im OpenAPI-Entwurf enthalten) | Voraussetzung für Option B in OP-PV-01 |
| ÄV-PV-02 | Änderungsvorschlag | §06 klarstellen: Die Vorschau im Webchat ist der «explizit erlaubte» Fall der lokalen Low-Risk-Textvorschau und wird je Mandant über den Scope gesteuert | sonst ist der Auslöser im Webchat nicht spezifikationsgedeckt (OP-API-03) |
| AN-PV-01 | Annahme | `details.reason: INSUFFICIENT_SCOPE` und `Retry-After` wie im Vertragsentwurf | Entwurf, nicht Master v0.2 |
| AN-PV-02 | Annahme | Vorschau-Limit getrennt vom Chat-Limit; nur dann stimmt `preview.send_still_possible` bei 429 | Werte legt COST-01 fest |
| AN-PV-03 | Annahme | allow mit nicht leerer Zählung ist möglich (PV-34) | §06 lässt es offen |
| AN-PV-04 | Annahme | Zeitlimit 30 Sekunden, Hinweis ab 10 Sekunden; Sperre 60 Sekunden bei unlesbarem `Retry-After` | Benchmark steht aus |

## Offene Punkte

| Kennung | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-PV-01 | Wie erklärt die Oberfläche einen Unterschied zwischen Vorschau und Entscheid beim Senden (geänderte Policy-Version, Verlauf, nicht deterministisches Modell)? | A: nur fester Hinweis `preview.recheck`. B: zusätzlich merkt sich der Client `X-Policy-Version` der letzten Vorschau und zeigt nach dem Senden `preview.policy_changed`, wenn die Version der Sendeantwort abweicht. C: zusätzlich Vergleich der Zählungen | A für Demo D1 und MVP; B, sobald ÄV-PV-01 angenommen ist. C nicht: wegen der Verlaufsprüfung oft unterschiedlich, ohne dass sich etwas geändert hat |
| OP-PV-02 | Soll die Vorschau den Verlauf mitprüfen? | A: nur Entwurf (Vertragsentwurf). B: `messages` wie beim Senden | A; B vergrössert Orakel-Fläche und Last. Entscheid beim Track api |
| OP-PV-03 | «Senden» nach einer Vorschau mit block sperren, bis der Entwurf geändert wird? | A: nicht sperren (PV-32). B: sperren mit Hinweis | A; eine Sperre im Browser wäre eine zweite, schwächere Entscheidstelle |
| OP-PV-04 | Platzhalter-Grammatik, Typenliste und Neutralisierung nutzereigener Platzhalter fehlen im Vertrag | wie Komponente, offener Punkt 1 | vor Umsetzung klären; bis dahin Grammatik aus Komponente 2.1 |
| OP-PV-05 | Kopierschaltfläche für die Fassung (PV-24 weicht von Komponente D11 ab) | A: im Webchat keine, in S-33 ja. B: überall wie Komponente | A; Komponente D11 um die Ausnahme für S-33 ergänzen (Track ux-system) |
| OP-PV-06 | Englische Fassung der Texte aus Abschnitt 8 | mit dem Textkatalog, gleiche Text-IDs | vor Abnahme; Prüfung auf verbotene Aussagen auch in EN |
| OP-PV-07 | Grenzwerte des Vorschau-Limits und Standard für Mitglieder (Vorschau an oder aus) | COST-01, OP-API-03 | Texte sind von den Werten unabhängig |
| OP-PV-08 | Kürzel Strg/Cmd+Umschalt+Eingabe (PV-61) fehlt in der Tastentabelle von `chat-ansicht.md` | A: dort ergänzen. B: kein Kürzel, nur Schaltfläche | A; Abstimmung mit dem Bearbeiter von `chat-ansicht.md` |
