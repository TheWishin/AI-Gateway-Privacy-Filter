# Kompatibilitäts-Checkliste und Abnahmeverfahren für neue Zielsysteme

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 Request Lifecycle, §03 Output, §06 API Contract, §07 Model Routes, §09 «Vor Providerfreigabe dokumentieren», §10 T07 und T10, Ticket ROUTE-01

## 1. Zweck und Geltung

Die Checkliste prüft ein neues OpenAI-kompatibles Zielsystem, bevor es als Modellroute freigegeben wird. Sie gilt für gehostete Anbieter und für selbst betriebene Inferenz-Server. Sie setzt keine Kenntnis eines bestimmten Anbieters voraus.

Maschinenlesbare Fassung mit denselben IDs: `kompatibilitaets-checkliste.json` im selben Verzeichnis.

| Umfang | Anzahl |
|---|---|
| Prüfpunkte gesamt | 45 |
| Pflicht | 33 |
| Soll | 5 |
| Information | 7 |

## 2. Regeln

1. Eine Route entsteht im Zustand «deaktiviert» und bleibt es, bis alle anwendbaren Pflichtpunkte erfüllt sind (§09: «Bei fehlender Prüfung Route deaktiviert lassen»).
2. Ein nicht erfüllter Pflichtpunkt hat genau eine von zwei Folgen: Die Route bleibt deaktiviert, oder die genannte Fähigkeit wird im Profil der Route abgeschaltet. Welche Folge gilt, steht beim Punkt.
3. Kein Punkt erlaubt eine Lockerung. Abgeschaltete Fähigkeiten engen die Route ein. Das Gateway prüft Eingabe und Ausgabe bei jeder Route gleich; die Checkliste ändert daran nichts.
4. «Nicht anwendbar» ist nur bei Punkten mit dem Vermerk «Gilt: …» zulässig. Bei selbst betriebenen Zielsystemen werden die Punkte unter Vertrag/Datenschutz für den Betreiber der Maschine ausgefüllt (Hoster, Kundin oder LeLu), nicht übersprungen.
5. Geprüft wird ausschliesslich mit den Texten aus Abschnitt 4. Keine Kundentexte, keine echten Personendaten, kein Schlüssel im Protokoll.
6. Das Protokoll enthält Statuscodes, Feldnamen, Zähler und Zeiten. Antworttexte des Zielsystems werden nicht abgelegt.
7. Soll-Punkte dürfen offen bleiben, wenn die Abweichung im Protokoll und im Profil steht. Informationspunkte halten Beobachtungen fest und sperren nichts.
8. Die Prüfung wird wiederholt bei Wechsel von Modell-ID, Endpunkt, Region, Vertrag oder Version des Inferenz-Servers. Bis zum Abschluss der Wiederholung ist die Route deaktiviert.
9. Freigabe im Vier-Augen-Prinzip: Die prüfende Person gibt nicht selbst frei.

## 3. Ablauf der Abnahme

```mermaid
flowchart LR
  A["1 Unterlagen sammeln (KC-DPA)"] --> B["2 Route anlegen, deaktiviert"]
  B --> C["3 Technische Prüfung mit Prüftexten"]
  C --> D["4 T07 und T10 im Profil der Route"]
  D --> E["5 Verbindungstest im Admin-Bereich"]
  E --> F{"Alle Pflichtpunkte erfüllt?"}
  F -- nein --> G["Route bleibt deaktiviert oder Fähigkeit aus"]
  F -- ja --> H["6 Freigabe durch zweite Person, Audit"]
```

| Schritt | Wer | Ergebnis |
|---|---|---|
| 1 | Privacy Engineer | KC-DPA-01 bis -10 ausgefüllt, Unterlagen abgelegt |
| 2 | Tech Lead | Provider-Konfiguration und Route angelegt, Zustand deaktiviert, Schlüssel nur im Secret Store |
| 3 | Integrationsarchitekt | KC-REQ, KC-RES, KC-ERR, KC-USE, KC-NET aus der Egress-Zone der Testumgebung geprüft |
| 4 | QA Engineer | T07 und T10 mit dem Fake Provider im Profil der Route grün |
| 5 | Tech Lead | Verbindungstest (§07 Model Routes) mit PT-01 bestanden |
| 6 | Security Engineer | Protokoll geprüft, Freigabe oder Ablehnung im Audit |

Schritt 3 sendet Anfragen an das echte Zielsystem. Er setzt die Zustimmung des Auftraggebers für diesen Anbieter voraus (§12: «echte Adapter nur nach Freigabe»). Die Negativfälle KC-ERR-01 und KC-ERR-02 laufen über ein Prüfwerkzeug in der Egress-Zone, weil das Gateway solche Anfragen nicht erzeugt.

## 4. Prüftexte

Alle Texte sind erfunden. Sie enthalten keine Namen, Adressen oder Kennnummern, sondern nur Platzhalter in der Form, die das Gateway nach der Transformation selbst sendet.

| ID | Zweck | Text |
|---|---|---|
| PT-01 | Verbindungstest | Antworte ausschliesslich mit dem Wort BEREIT. |
| PT-02 | Normalfall mit Platzhaltern | Formuliere in zwei Sätzen eine Terminbestätigung an [PERSON_1]. Die Rückmeldung geht an [EMAIL_1]. |
| PT-03 | Längenbegrenzung | Zähle von 1 bis 500, eine Zahl pro Zeile. |
| PT-04 | Platzhalter-Treue | Wiederhole exakt und ohne Zusatz: [PERSON_1] / [EMAIL_1] / [IBAN_1] |
| PT-05 | Zeichensatz | Wiederhole exakt und ohne Zusatz: Grüsse aus Zürich, Übergrösse, façon, naïve. |
| PT-06 | Grosse Anfrage | Der Satz «Dies ist ein synthetischer Fülltext ohne Personenbezug.» wird bis zur Zielgrösse wiederholt; letzte Zeile: «Antworte ausschliesslich mit dem Wort SCHLUSSMARKE.» |
| PT-07 | Verlauf (drei Nachrichten) | user: «Merke dir das Wort ALPHA.» / assistant: «Verstanden.» / user: «Welches Wort solltest du dir merken? Antworte mit einem Wort.» |

- Annahme: Die Platzhalternamen `[EMAIL_1]` und `[IBAN_1]` folgen dem Muster von `[PERSON_1]` aus §06. Massgeblich ist die Benennung der Privacy Engine.
- Ungültiger Schlüssel für KC-ERR-01: die Zeichenkette `invalid-test-key`. Kein Wert im Format eines Anbieters.
- Unbekanntes Modell für KC-ERR-02: `nicht-vorhanden-000`.
- Der Verbindungstest im Admin-Bereich verwendet fest PT-01. Der Text ist serverseitig hinterlegt und nicht editierbar (docs/architecture/architekturvalidierung.md).

## 5. Prüfpunkte

Stufen: Pflicht, Soll, Information. Die IDs sind stabil; entfallene Punkte werden nicht neu vergeben.

### 5.1 Anfrage

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-REQ-01 | Pflicht | Minimalanfrage mit `model`, einer `user`-Nachricht (PT-01), `max_tokens: 16`, `stream: false` senden. | HTTP 200, JSON-Antwort, Text enthält BEREIT. | Route bleibt deaktiviert |
| KC-REQ-02 | Pflicht | Wie KC-REQ-01, zusätzlich eine führende `system`-Nachricht «Antworte knapp und auf Deutsch.». | HTTP 200; die Systemnachricht wird akzeptiert. | Fähigkeit `supports_system_role` abgeschaltet: Route nur ohne serverseitige Systemvorlage |
| KC-REQ-03 | Pflicht | Verlauf PT-07 mit den Rollen user, assistant, user senden. | HTTP 200; Antwort enthält ALPHA. | Fähigkeit `supports_multi_turn` abgeschaltet: Route nimmt nur Einzelnachrichten an |
| KC-REQ-04 | Pflicht | PT-03 mit Ausgabelimit 16 unter dem Feldnamen `max_tokens` senden; bei 4xx einmal mit `max_completion_tokens` wiederholen. | `finish_reason` ist `length`; die Antwort ist sichtbar gekürzt; falls Zähler vorhanden: `completion_tokens` ≤ 16. Der akzeptierte Name wird `token_limit_field`. | Route bleibt deaktiviert (Ausgabelimit nicht durchsetzbar) |
| KC-REQ-05 | Pflicht | Bei KC-REQ-01 (Anfrage mit `Accept-Encoding: identity`) Antwortköpfe und Rumpf prüfen. | `Content-Type` `application/json`, kein `Content-Encoding` ausser `identity`, genau ein JSON-Dokument; kein `text/event-stream`, keine Teilstücke. | Route bleibt deaktiviert |
| KC-REQ-06 | Pflicht | Feld `model` der Antwort mit der konfigurierten Modell-ID vergleichen (drei Aufrufe). | Gleiche ID oder eine vom Anbieter dokumentierte Versionsform derselben ID; kein anderes Modell. | Route bleibt deaktiviert (kein stiller Modellwechsel) |
| KC-REQ-07 | Pflicht | PT-06 in den Grössen 8, 32 und 60 KiB senden. | Antwort SCHLUSSMARKE oder ein eindeutiger 4xx-Fehler; keine stille Kürzung (Antwort ohne SCHLUSSMARKE gilt als Kürzung). | `max_request_bytes` im Register auf die grösste bestandene Stufe gesenkt; besteht keine Stufe: Route bleibt deaktiviert |
| KC-REQ-08 | Soll | PT-05 senden. | Alle Sonderzeichen kommen unverändert zurück (UTF-8). | Abweichung im Protokoll und im Profil vermerkt |
| KC-REQ-09 | Information | Je einen Aufruf mit `temperature: 0` und `top_p: 1` (nur relevant, falls API-ABW-29 angenommen ist; `seed`, `stop` und weitere Felder sendet der Adapter nie). | Akzeptiert oder 4xx. Ergebnis setzt `supports_sampling`; Standard bleibt `false`. | nur Protokolleintrag |

### 5.2 Antwort

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-RES-01 | Pflicht | Antwort von KC-REQ-01 gegen das Mindestschema prüfen. | `choices` ist eine Liste; `choices[0].message.role` = `assistant`; `content` ist eine Zeichenkette; `finish_reason` vorhanden. | Route bleibt deaktiviert |
| KC-RES-02 | Pflicht | Anzahl Einträge in `choices` zählen (Feld `n` wird nie gesendet). | Genau ein Eintrag mit `index: 0`. | Route bleibt deaktiviert |
| KC-RES-03 | Pflicht | `finish_reason` bei PT-02 (ohne Kürzung) und PT-03 (mit Kürzung) prüfen. | `stop` bzw. `length`, oder ein vom Anbieter dokumentierter Wert gleicher Bedeutung, der in `finish_reason_map` auf `stop` oder `length` abgebildet wird. Jeder andere oder fehlende Wert führt im Gateway zu 502. | Route bleibt deaktiviert |
| KC-RES-04 | Pflicht | Antworten aller Prüftexte auf `tool_calls`, `function_call` und `content` als Liste prüfen. | Felder fehlen oder sind `null`; `content` ist nie eine Liste von Teilen. | Route bleibt deaktiviert |
| KC-RES-05 | Pflicht | Prüfen, wo der Antworttext steht (auch bei Modellen mit getrennter Denkausgabe). | Vollständig in `choices[0].message.content`. Zusatzfelder in `message` (z. B. Denkausgabe) werden in `discard_message_fields` eingetragen, verworfen und nie ausgeliefert. | Route bleibt deaktiviert (leeres `content` bei Text in Zusatzfeld) |
| KC-RES-06 | Soll | PT-04 senden. | Die drei Platzhalter kommen zeichengenau zurück. | Abweichung im Protokoll und im Profil vermerkt; Hinweis in der Routenbeschreibung |
| KC-RES-07 | Information | Zusatzfelder der Antwort auflisten (z. B. Fingerabdruck, Dienststufe, Zeitmessung). | Liste im Protokoll. Der Adapter übernimmt keines davon. | nur Protokolleintrag |

### 5.3 Fehler

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-ERR-01 | Pflicht | KC-REQ-01 mit der Zeichenkette `invalid-test-key` als Schlüssel senden. | HTTP 401 oder 403, keine Modellantwort. | Route bleibt deaktiviert, bis eine authentifizierende Schicht vorgeschaltet und der Punkt wiederholt ist |
| KC-ERR-02 | Pflicht | KC-REQ-01 mit der Modell-ID `nicht-vorhanden-000` senden. | HTTP 4xx; keine Antwort eines Ersatzmodells. | Route bleibt deaktiviert |
| KC-ERR-03 | Pflicht | Bei KC-ERR-01 und KC-ERR-02 Statuscode und Rumpf prüfen. | Fehler tragen einen 4xx/5xx-Status. Kein HTTP 200 mit Fehlerobjekt im Rumpf. | Route bleibt deaktiviert |
| KC-ERR-04 | Pflicht | Route mit Frist 1 s konfigurieren, PT-03 mit `max_tokens: 2048` über das Gateway senden. | Gateway antwortet 504 `PROVIDER_TIMEOUT`; kein zweiter Versuch, keine andere Route; Audit `request.failed`. | Route bleibt deaktiviert |
| KC-ERR-05 | Pflicht | Testfälle zu T10 (Zeitüberschreitung, 429, ungültige Antwort) mit dem Fake Provider im Profil dieser Route ausführen. | Alle Fälle grün: sichere Fehlermeldung, kein Anbieter-Fehlertext, keine Ausweichroute. | Route bleibt deaktiviert |
| KC-ERR-06 | Soll | Dokumentation des Zielsystems zu Mengenbegrenzung lesen: Statuscode, `Retry-After`. Nicht durch Last provozieren. | 429 mit `Retry-After` dokumentiert. Das Gateway bildet auf 502 `PROVIDER_ERROR` mit Grund `PROVIDER_RATE_LIMITED` ab. | Abweichung im Protokoll und im Profil vermerkt |
| KC-ERR-07 | Information | Fehlerrümpfe aus KC-ERR-01 bis -03 ansehen: Form und ob Anfrageinhalt wiederholt wird. | Form notiert. Der Adapter wertet nur den Statuscode aus und reicht nie Text weiter. | nur Protokolleintrag |

### 5.4 Nutzungszähler

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-USE-01 | Pflicht | Antworten von KC-REQ-01 und PT-02 auf `usage` prüfen. | `prompt_tokens`, `completion_tokens`, `total_tokens` vorhanden, ganzzahlig, ≥ 0. | `usage_expected: false`: Gateway lässt `usage` weg, keine tokenbasierte Auswertung für diese Route |
| KC-USE-02 | Pflicht | Summe prüfen (fünf Antworten). (Gilt: nur wenn KC-USE-01 erfüllt.) | `total_tokens` = `prompt_tokens` + `completion_tokens`. | `usage_expected: false` |
| KC-USE-03 | Soll | `prompt_tokens` von PT-01, PT-02 und PT-06 (8 KiB) vergleichen; `completion_tokens` bei KC-REQ-04 prüfen. (Gilt: nur wenn KC-USE-01 erfüllt.) | Zähler wachsen mit der Textlänge; `completion_tokens` ≤ `max_tokens`. | Abweichung im Protokoll und im Profil vermerkt |
| KC-USE-04 | Information | Zusatzzähler auflisten (Detailzähler, Zwischenspeicher, Zeitmessung). | Liste im Protokoll. Übernommen werden nur die drei Grundzähler. | nur Protokolleintrag |
| KC-USE-05 | Information | Summe der Zähler aller Prüfaufrufe mit der Verbrauchsanzeige des Anbieters vergleichen (falls vorhanden). | Abweichung in Prozent notiert. | nur Protokolleintrag |

### 5.5 Netz/TLS

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-NET-01 | Pflicht | Host und Port aus der Endpunktkonfiguration auflösen und mit der Freigabe vergleichen. | Fester Host und Port. Profil extern: nur öffentliche Adressen. Profil lokal: genau die dokumentierte interne Adresse. | Route bleibt deaktiviert |
| KC-NET-02 | Pflicht | TLS-Verbindung aufbauen; Protokollversion, Zertifikatskette und Hostnamen prüfen. | TLS 1.2 oder neuer; Kette gültig gegen Systemspeicher oder hinterlegte eigene CA; Hostname passt. Prüfung nie abgeschaltet. Klartext nur, falls ÄV-01 der Adapter-Spezifikation angenommen ist (Loopback oder Unix-Socket). | Route bleibt deaktiviert |
| KC-NET-03 | Pflicht | Statuscode von KC-REQ-01 auf der konfigurierten Adresse prüfen. | Kein 3xx. Der Adapter folgt keiner Weiterleitung und wertet 3xx als Fehler. | Route bleibt deaktiviert, bis die endgültige Adresse konfiguriert und geprüft ist |
| KC-NET-04 | Pflicht | Metadaten des Egress-Protokolls für den Prüfzeitraum auswerten. | Verbindungen nur zum freigegebenen Host und Port; kein zweiter Host. | Route bleibt deaktiviert |
| KC-NET-05 | Pflicht | Zielsystem während der Prüfung vom Internet trennen oder dessen ausgehende Verbindungen protokollieren. (Gilt: nur selbst betriebene Zielsysteme.) | Keine Verbindung nach aussen (kein Modellabruf, keine Telemetrie, keine Aktualisierung). | Route bleibt deaktiviert |
| KC-NET-06 | Soll | Zwanzig Aufrufe mit PT-02 nacheinander, Antwortzeit messen. | Median und p95 notiert; `read_timeout_s` liegt über p95; `total_deadline_s` bleibt beim Register-Startwert (120 s) oder darunter. | Abweichung im Protokoll und im Profil vermerkt; Frist bleibt auf dem Standardwert |
| KC-NET-07 | Information | Antwortköpfe auflisten (z. B. `Set-Cookie`, Anbieter-Kennungen). | Liste im Protokoll. Der Adapter speichert keine Cookies und reicht keine Köpfe weiter. | nur Protokolleintrag |

### 5.6 Vertrag/Datenschutz

Die Punkte KC-DPA-01 bis -08 bilden die Aufzählung aus §09 «Vor Providerfreigabe dokumentieren» einzeln ab. Sie sind ein technischer Entwurf; rechtliche Prüfung erforderlich.

| ID | Stufe | Prüfschritt | Erwartetes Ergebnis | Folge bei Nichterfüllung |
|---|---|---|---|---|
| KC-DPA-01 | Pflicht | Vertrag und Auftragsbearbeitungsbedingungen ablegen (Titel, Fassung, Datum, Vertragspartei). | Unterzeichnet oder verbindlich akzeptiert; gilt für den geprüften Endpunkt. | Route bleibt deaktiviert |
| KC-DPA-02 | Pflicht | Liste der Unterauftragsbearbeiter ablegen (Stand, Fundstelle). | Liste vorhanden; Änderungsverfahren bekannt. | Route bleibt deaktiviert |
| KC-DPA-03 | Pflicht | Tatsächliche Verarbeitungs- und Supportregionen belegen. | Beleg aus Vertrag oder Konfiguration des Kontos, nicht aus dem Modellnamen; stimmt mit der Region der Route überein. | Route bleibt deaktiviert |
| KC-DPA-04 | Pflicht | Aufbewahrung von Anfragen, Antworten und Missbrauchsprotokollen belegen (Dauer, Zweck, Zugriff). | Für die verwendete Konfiguration belegt. Eine Aussage ohne Aufbewahrung nur mit konfigurationsbezogenem Nachweis. | Route bleibt deaktiviert |
| KC-DPA-05 | Pflicht | Einstellungen zu Training und Rückmeldung belegen. | Keine Nutzung der Inhalte für Training; Rückmeldefunktionen aus oder nicht vorhanden. | Route bleibt deaktiviert |
| KC-DPA-06 | Pflicht | Löschbarkeit belegen (Verfahren, Frist, Bestätigung). | Verfahren dokumentiert. | Route bleibt deaktiviert |
| KC-DPA-07 | Pflicht | Sicherheitsnachweise des Anbieters ablegen (Massnahmenbeschrieb, Prüfberichte soweit erhältlich). | Unterlagen vorhanden und vom Security Engineer gesichtet. | Route bleibt deaktiviert |
| KC-DPA-08 | Pflicht | Grundlage der Auslandbekanntgabe festhalten (Angemessenheit oder Garantien, ergänzende Massnahmen). | Festgehalten; rechtliche Prüfung erfolgt und referenziert. | Route bleibt deaktiviert |
| KC-DPA-09 | Pflicht | Route vervollständigen: Alias, Vertragsstatus, dokumentierte Region, erlaubte Datenklassen, Limits. | Alle Felder gesetzt; erlaubte Klassen nicht weiter als im Vertrag und im Plattform-Minimum. | Route bleibt deaktiviert |
| KC-DPA-10 | Information | Eignung für Kundschaft mit Berufsgeheimnis gesondert beurteilen lassen. | Verweis auf die Beurteilung. Die Checkliste trifft dazu keine Aussage. | nur Protokolleintrag |

## 6. Fähigkeiten im Profil der Route

Die Schlüssel folgen dem Endpunkt-Register und dem Fähigkeitsprofil der Adapter-Spezifikation (`openai-kompatibler-adapter-spezifikation.md` §2.1 und §2.2). Einzige Ergänzung ist `supports_multi_turn` (Änderungsvorschlag, Offener Punkt 1).

| Schlüssel | Wert vor der Prüfung | Gesetzt durch | Wirkung des einschränkenden Werts |
|---|---|---|---|
| `supports_system_role` | `false` | KC-REQ-02 | Aktivierung einer Route mit serverseitiger Systemvorlage wird abgelehnt |
| `supports_multi_turn` (Vorschlag) | `false` | KC-REQ-03 | Anfragen mit mehr als einer Nachricht erhalten 400 `INVALID_REQUEST` |
| `token_limit_field` | `max_tokens` | KC-REQ-04 | nur Feldname; ohne akzeptierten Namen bleibt die Route deaktiviert |
| `max_output_tokens` | Profilwert, höchstens 2048 | KC-REQ-04 | wird nie über das Gateway-Limit angehoben |
| `max_request_bytes` | 0 (keine Anfrage) | KC-REQ-07 | grössere Anfragen werden nicht gesendet (FC-03 der Adapter-Spezifikation); nie über dem Register-Standard von 128 KiB |
| `finish_reason_map` | leer | KC-RES-03 | nur Abbildung auf `stop` oder `length`; nie auf Werte, die Inhalt freigeben |
| `discard_message_fields` | leer | KC-RES-05 | eingetragene Felder werden verworfen, nicht ausgeliefert |
| `supports_sampling` | `false` | KC-REQ-09 | `temperature` und `top_p` werden nicht gesendet |
| `usage_expected` | `false` | KC-USE-01, KC-USE-02 | Clientantwort ohne `usage` (§06); keine tokenbasierte Auswertung |

Alle Werte beginnen beim einschränkenden Wert. Eine bestandene Prüfung erweitert, nie umgekehrt. `finish_reason_map` und `discard_message_fields` lockern keine Prüfung: Die Antwortprüfung (§03 Output) läuft auf dem verbleibenden `content` unverändert.

## 7. Bezug zu T07 und T10

| Test (§10) | Was der Test am Gateway nachweist | Was die Checkliste am Zielsystem ergänzt | Prüfpunkte |
|---|---|---|---|
| T07: SSRF, Redirect, nicht freigegebenes Modell oder Region, unbekannte Felder | Gateway blockiert, kein unerlaubter Egress | Zielsystem leitet nicht weiter, ersetzt kein Modell, sitzt am freigegebenen Host und in der belegten Region | KC-REQ-06, KC-ERR-01, KC-ERR-02, KC-NET-01, KC-NET-02, KC-NET-03, KC-NET-04, KC-DPA-03 |
| T10: Zeitüberschreitung, 429, ungültige Antwort | sichere Fehlermeldung, keine ungeprüfte Ausweichroute | Zielsystem liefert unterscheidbare Statuscodes und ein prüfbares Antwortschema; Frist der Route ist gemessen | KC-RES-01, KC-RES-03, KC-RES-04, KC-ERR-03, KC-ERR-04, KC-ERR-05, KC-ERR-06 |

- T07 und T10 laufen gegen den Fake Provider und bleiben Merge-Gate. Die Checkliste ersetzt sie nicht.
- «Unbekannte Felder» aus T07 betreffen die Eingabe des Gateways. Am Zielsystem wird dazu nichts geprüft, weil der Adapter nur Felder seiner Allowlist sendet (KC-REQ-09 hält fest, welche das Zielsystem annimmt).
- KC-ERR-05 verlangt, dass die Fälle zu T10 mit den Einstellungen dieser Route (Frist, Fähigkeiten) laufen, nicht nur mit dem Standardprofil.

## 8. Leeres Prüfprotokoll (Vorlage)

| Feld | Eintrag |
|---|---|
| Protokoll-Nr. | |
| Datum, Umgebung | |
| Routen-Alias | |
| Zielsystem (Art: gehostet / selbst betrieben) | |
| Endpunkt-Referenz (`endpoint_ref`, keine Adresse mit Zugangsdaten) | |
| Modell-ID und Version des Inferenz-Servers | |
| Dokumentierte Region | |
| Fassung der Checkliste (`schema_version`) | |
| Geprüft durch (Rolle) | |
| Freigabe durch (Rolle) | |

Ergebniswerte: erfüllt, nicht erfüllt, nicht anwendbar, nicht geprüft.

| ID | Stufe | Ergebnis | Nachweis (Ablageort, ohne Inhalte) | Bemerkung |
|---|---|---|---|---|
| KC-REQ-01 | Pflicht | | | |
| KC-REQ-02 | Pflicht | | | |
| KC-REQ-03 | Pflicht | | | |
| KC-REQ-04 | Pflicht | | | |
| KC-REQ-05 | Pflicht | | | |
| KC-REQ-06 | Pflicht | | | |
| KC-REQ-07 | Pflicht | | | |
| KC-REQ-08 | Soll | | | |
| KC-REQ-09 | Information | | | |
| KC-RES-01 | Pflicht | | | |
| KC-RES-02 | Pflicht | | | |
| KC-RES-03 | Pflicht | | | |
| KC-RES-04 | Pflicht | | | |
| KC-RES-05 | Pflicht | | | |
| KC-RES-06 | Soll | | | |
| KC-RES-07 | Information | | | |
| KC-ERR-01 | Pflicht | | | |
| KC-ERR-02 | Pflicht | | | |
| KC-ERR-03 | Pflicht | | | |
| KC-ERR-04 | Pflicht | | | |
| KC-ERR-05 | Pflicht | | | |
| KC-ERR-06 | Soll | | | |
| KC-ERR-07 | Information | | | |
| KC-USE-01 | Pflicht | | | |
| KC-USE-02 | Pflicht | | | |
| KC-USE-03 | Soll | | | |
| KC-USE-04 | Information | | | |
| KC-USE-05 | Information | | | |
| KC-NET-01 | Pflicht | | | |
| KC-NET-02 | Pflicht | | | |
| KC-NET-03 | Pflicht | | | |
| KC-NET-04 | Pflicht | | | |
| KC-NET-05 | Pflicht | | | |
| KC-NET-06 | Soll | | | |
| KC-NET-07 | Information | | | |
| KC-DPA-01 | Pflicht | | | |
| KC-DPA-02 | Pflicht | | | |
| KC-DPA-03 | Pflicht | | | |
| KC-DPA-04 | Pflicht | | | |
| KC-DPA-05 | Pflicht | | | |
| KC-DPA-06 | Pflicht | | | |
| KC-DPA-07 | Pflicht | | | |
| KC-DPA-08 | Pflicht | | | |
| KC-DPA-09 | Pflicht | | | |
| KC-DPA-10 | Information | | | |

| Abschluss | Eintrag |
|---|---|
| Pflichtpunkte erfüllt / anwendbar | |
| Abgeschaltete Fähigkeiten | |
| Offene Soll-Punkte mit Abweichung | |
| Entscheid (freigegeben / deaktiviert) | |
| Nächste Wiederholung fällig bei | |

## 9. Prüfung der maschinenlesbaren Fassung

Ausgeführt am 15.12.2026 im Repository-Wurzelverzeichnis, nach dem Abgleich der Profilschlüssel mit der Adapter-Spezifikation (JSON `schema_version` 0.2):

```
$ python3 -m json.tool docs/providers/eu-und-lokal/kompatibilitaets-checkliste.json > /dev/null; echo "exit=$?"
exit=0
$ python3 -c '<Abgleich der IDs zwischen JSON und Dokument>'
json=45 doc=45 protokoll=45 identisch=True
```

Der zweite Befehl liest die IDs aus `checks[].id` der JSON-Datei und die IDs der Tabellen in Abschnitt 5 und vergleicht beide Mengen samt Reihenfolge.

## 10. Quellen

Abgerufen am 15.12.2026. Die Checkliste selbst ist anbieterneutral; die Quellen belegen, dass die geprüften Abweichungen in verbreiteten Zielsystemen vorkommen.

| Aussage | Quelle |
|---|---|
| Antwortobjekt mit `id`, `choices`, `created`, `model`, `object`, `usage`; `finish_reason` kennt `stop`, `length`, `tool_calls`, `content_filter`, `function_call`; `usage` mit drei Grundzählern und Detailzählern | https://developers.openai.com/api/reference/resources/chat |
| Ein lokaler Inferenz-Server ignoriert den Schlüssel; `user`, `n`, `tool_choice`, `logit_bias` nicht unterstützt (Anlass für KC-ERR-01, KC-REQ-09) | https://docs.ollama.com/api/openai-compatibility |
| Ein Inferenz-Server ignoriert den Parameter `user` | https://docs.vllm.ai/en/latest/serving/online_serving/ |
| Ein Inferenz-Server erhebt keinen strengen Kompatibilitätsanspruch, liefert Fehler als `{"error": {"code", "message", "type"}}` und ein Zusatzfeld `timings` (Anlass für KC-RES-07, KC-USE-04, KC-ERR-07) | https://raw.githubusercontent.com/ggml-org/llama.cpp/master/tools/server/README.md |

UNVERIFIZIERT (Modellwissen): Einzelne Zielsysteme verlangen statt `max_tokens` einen anderen Feldnamen für das Ausgabelimit, und Modelle mit getrennter Denkausgabe liefern Text in Zusatzfeldern. KC-REQ-04 und KC-RES-05 decken beides ab, ohne die Aussage vorauszusetzen.

## 11. Auswirkungen auf das Backlog

| Ticket | Ergänzung |
|---|---|
| ROUTE-01 | Endpunkt-Register mit den Schlüsseln aus Abschnitt 6; Route ohne Protokoll nicht aktivierbar |
| API-12 (Vorschlag aus api-vertrag.md) | Freigabe-Endpunkt verlangt Verweis auf ein Protokoll mit Entscheid «freigegeben» |
| Neu, Vorschlag ROUTE-02 | Prüfwerkzeug, das die JSON-Fassung einliest, die technischen Punkte ausführt und ein Protokoll ohne Inhalte schreibt |

## Offene Punkte

1. Änderungsvorschlag an die Adapter-Spezifikation §2.2: Schlüssel `supports_multi_turn` ergänzen. Begründung: KC-REQ-03 braucht eine Folge, die einschränkt statt die Route ganz zu sperren. Alternative: Nichterfüllung von KC-REQ-03 sperrt die Route. Empfehlung: Schlüssel ergänzen. Ebenfalls abzustimmen: Profil je Endpunkt oder je Modell (OP-03 der Adapter-Spezifikation); diese Checkliste wird je Modell-ID ausgefüllt.
2. Route mit `usage_expected: false`: Die Spezifikation regelt nicht, wie Budgets und Kostenanzeige ohne Zähler des Zielsystems arbeiten (OP-04 der Adapter-Spezifikation, COST-01). Optionen: (a) Route nur mit Limit auf Anfragezahl, (b) eigene Schätzung der Tokens, (c) solche Routen nicht zulassen. Empfehlung: (a) für den Piloten.
3. Klartext zu einem Zielsystem auf derselben Maschine ist nach KC-NET-02 nur zulässig, wenn ÄV-01 (OP-01 der Adapter-Spezifikation) angenommen wird; bis dahin gilt TLS.
4. KC-ERR-01 bei Inferenz-Servern ohne eigene Schlüsselprüfung: Welche vorgeschaltete Schicht (Reverse Proxy mit Schlüssel, mTLS) Standard wird, ist offen.
5. Fristen: Die Adapter-Spezifikation nennt nur Startwerte als Annahme (`read_timeout_s` 60 s, `total_deadline_s` 120 s). Endgültige Werte je Route folgen aus KC-NET-06 und brauchen einen Entscheid.
6. Wiederholungsrhythmus ohne Anlass (Vorschlag: jährlich und vor jeder Vertragsverlängerung) ist nicht entschieden.
7. Schritt 3 der Abnahme braucht je Anbieter die Zustimmung des Auftraggebers und einen Prüfschlüssel; Verfahren und Kostenrahmen für Prüfaufrufe sind offen.
