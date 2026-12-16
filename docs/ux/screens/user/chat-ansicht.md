# Chat-Ansicht mit Modellwahl und Sendeablauf (S-10)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 User Journey 2 und 3, §07 UX Acceptance, §06 Data Plane, §06 `GET /v1/models`, §01 P06; Charter §9, §12, §13; UX-103 bis UX-112, GAP-UX-01, GAP-UX-11

## 1. Zweck und Abgrenzung

Dieses Dokument spezifiziert den Hauptbildschirm des Webchats für Fachmitarbeitende (Screen S-10, Pfad `/chat`): Aufbau, Modellwahl, Eingaberegeln und die Zustandsfolge leer / Eingabe / checking / processing / response.

Grundlage ist `docs/ux/ux-konzept.md` (Zustandsautomat 4.2, Hinweistexte 4.5, Wireframe 5.1, Speicherverbot 6.3, Eingabefeld-Härtung 7.5, Kriterien 8.2). Was dort steht, wird hier nicht wiederholt, sondern für diesen Bildschirm prüfbar gemacht.

Nicht Teil dieses Pakets, hier nur als Ausgang benannt (Schwesterdokumente im selben Verzeichnis): Datenschutz-Vorschau, Zustand «Anfrage blockiert», Antwortansicht mit Zusammenfassung der Ersetzungen und Kopieren, Fehler- und Wartezustände bei langsamen Anbietern, Verhalten beim Neuladen, Sitzungsablauf, Hilfeseite, Anmeldung.

Kennzeichnung: **[S]** Aussage der Spezifikation, **[K]** aus dem UX-Konzept übernommen, **[V]** Vorschlag dieses Pakets, **Annahme** und **Änderungsvorschlag** wie in Abschnitt 11. Regeln tragen die Kennung `CHAT-Rnn`, Texte `CHAT-Tnn`. Alle Beispiele sind synthetisch.

## 2. Aufbau

Skizze bei 1280 px, Zustand «response» mit einer abgeschlossenen Runde. Zeichen wie `(i)` stehen für Symbol plus sichtbaren Text.

```text
+--------------------------------------------------------------------------------------+
| B1 Kopfbereich                                                                       |
| Gateway AI   [Webchat] ...                        demo-org   DE|EN   Hilfe   Konto   |
+--------------------------------------------------------------------------------------+
| B2 Hinweis zum Verlauf (Text chat.device_notice, einklappbar)   [Nutzungshinweise]   |
+--------------------------------------------------------------------------------------+
| B3 Modellleiste                                                                      |
| Modell                                                                               |
| [ approved-general            v ]                                    [Neuer Verlauf] |
| Anbieter: Demo-Anbieter A · Dokumentierte Region: Schweiz                            |
| Externe Route. Der geprüfte Text wird an diesen Anbieter übermittelt.                |
+--------------------------------------------------------------------------------------+
| B4 Nachrichtenliste                                                                  |
| Sie, 14:02                                                                           |
|   Formuliere eine Nachricht an Demo Person, demo@example.test.                       |
| Modell approved-general, 14:02                                                       |
|   Guten Tag [PERSON_1] ...                                                           |
|   (Hinweise und Aktionen je Nachricht: siehe Paket Antwortansicht)                   |
+--------------------------------------------------------------------------------------+
| B5 Statuszeile (nur sichtbar, solange eine Anfrage läuft oder ein Hinweis ansteht)   |
| Lokale Prüfung und Verarbeitung laufen.   Laufzeit: 0:07            [Warten beenden] |
+--------------------------------------------------------------------------------------+
| B6 Eingabebereich                                                                    |
| Ihre Nachricht                                                                       |
| [                                                                                  ] |
| [                                                                                  ] |
| Eingabetaste: neue Zeile. Strg+Eingabe oder Cmd+Eingabe: senden.                     |
| 19 % des Platzes belegt (12.4 von 64 KiB) · Frage 2 von 15                           |
|                                                  [Lokale Vorschau]      [ Senden ]   |
+--------------------------------------------------------------------------------------+
```

| Bereich | Inhalt | Element und Rolle | Regel |
|---|---|---|---|
| B1 Kopfbereich | Produktname, Navigation nach Rolle, aktive Organisation, Sprache, Hilfe, Konto | `header`, darin `nav`; Sprunglinks davor | App-Shell gemäss UX-Konzept 3.2; hier unverändert |
| B2 Hinweis | Verlaufsregel und Endgerät (`chat.device_notice` **[K]**), Verweis auf Nutzungshinweise | `aside` mit Namen «Hinweis zum Verlauf» | beim Laden ausgeklappt; Einklappen gilt nur bis zum Neuladen (UX-106) |
| B3 Modellleiste | Modellwahl, Anbieter, Region, Routenart, «Neuer Verlauf» | `section` mit Namen «Modell» | Abschnitt 4 |
| B4 Nachrichtenliste | abgeschlossene Runden, Sperr- und Fehlerkarten, Leerzustand | `section` mit Namen «Verlauf», darin `ol` | nur abgeschlossene Runden zählen zum Kontext (UX-103) |
| B5 Statuszeile | Wartedarstellung, einmalige Hinweise | `div role="status"` | Abschnitt 6 |
| B6 Eingabebereich | Beschriftung, Textfeld, Zähler, «Lokale Vorschau», «Senden» | `form` mit Namen «Nachricht senden» | Abschnitt 5 |

**CHAT-R01** Die Reihenfolge im DOM ist B1 bis B6; die Tab-Reihenfolge folgt ihr ohne `tabindex` grösser 0.
**CHAT-R02** Der Bildschirm enthält genau eine Überschrift der Ebene 1 (CHAT-T02) und den Seitentitel CHAT-T01.
**CHAT-R03** Es gibt auf diesem Bildschirm keine Schaltfläche und keinen Link, der eine Anfrage ohne Prüfung, mit schwächerer Prüfung oder über eine andere Route sendet **[S: §07 User Journey 3]**.

## 3. Zustände

```mermaid
stateDiagram-v2
    [*] --> laden: Bildschirm geöffnet
    laden --> leer: Modellliste erhalten
    laden --> ohne_modell: Liste leer oder nicht ladbar
    ohne_modell --> laden: Liste neu laden
    leer --> eingabe: erstes Zeichen im Textfeld
    eingabe --> leer: Textfeld geleert, Verlauf leer
    eingabe --> checking: Senden (Regeln CHAT-R20 erfüllt)
    checking --> processing: Signal «Versand freigegeben» (nur mit Statuskanal)
    checking --> response: 200 (ohne Statuskanal)
    processing --> response: 200
    response --> eingabe: nächstes Zeichen im Textfeld
    response --> leer: Neuer Verlauf
    checking --> ausgang: blockiert, Fehler oder Warten beendet
    processing --> ausgang: blockiert, Fehler oder Warten beendet
    ausgang --> eingabe: Text steht wieder bearbeitbar im Feld
    note right of ausgang
        Sperrkarte, Fehlerkarte und lange Wartezeiten
        gehören den Schwesterpaketen.
    end note
```

| Zustand | B4 Nachrichtenliste | B5 Statuszeile | B6 Eingabebereich | Fokus nach Eintritt |
|---|---|---|---|---|
| laden | CHAT-T15 | leer | Textfeld bearbeitbar, «Senden» nicht auslösbar | unverändert |
| ohne_modell | CHAT-T12 bis T14 oder CHAT-T16 | leer | Textfeld und beide Schaltflächen nicht auslösbar, Grund als Text CHAT-T13 | unverändert |
| leer | Leerzustand CHAT-T27 bis T29 | leer | bearbeitbar, Zähler bei 0 % | unverändert; kein Autofokus (CHAT-R40) |
| eingabe | Leerzustand oder bisherige Runden | Limit-Hinweise nach Abschnitt 5 | bearbeitbar | unverändert |
| checking / processing | unverändert; der Entwurf erscheint noch nicht in der Liste (CHAT-R21) | Wartedarstellung nach Abschnitt 6 | Textfeld `readonly`, Schaltflächen `aria-disabled="true"` | bleibt, wo er ist |
| response | neue Runde angehängt: Nachricht der Person, darunter Antwort als Ganzes | CHAT-T50 einmal, danach leer | Textfeld geleert und bearbeitbar | bleibt, wo er ist; Liste rollt zum Anfang der neuen Antwort |

**CHAT-R10** Ohne inhaltsfreien Statuskanal erfährt der Browser den Wechsel von checking zu processing nicht (GAP-UX-01). Die Oberfläche zeigt dann für beide Zustände genau eine Anzeige (CHAT-T42). Eine zeitgesteuerte Umschaltung ist verboten. Mit Statuskanal gelten CHAT-T43 und CHAT-T44.
**CHAT-R11** Der Leerzustand nennt den nächsten Schritt (Modell wählen, Nachricht schreiben) und die Grenze der Erkennung. Er enthält keine Beispielkacheln und keine vorformulierten Prompts.
**CHAT-R12** Jeder Zustand ist allein über Text erkennbar; Farbe und Symbol kommen hinzu, ersetzen den Text aber nie.

## 4. Modellwahl

Quelle ist ausschliesslich `GET /v1/models` **[S]**. Angezeigt wird der Alias (`id`), nie eine Modellkennung des Anbieters, nie eine Adresse.

| Fall | Darstellung | Verhalten |
|---|---|---|
| Liste lädt | CHAT-T15 an der Stelle der Auswahl | «Senden» nicht auslösbar |
| Liste nicht ladbar | CHAT-T16, Schaltfläche CHAT-T14 | kein automatischer Wiederholversuch; Zustand ohne_modell |
| kein Modell freigegeben | keine Auswahl; Karte CHAT-T12, T13, Schaltfläche CHAT-T14 | Zustand ohne_modell; der Bildschirm bleibt erreichbar, B2 und Hilfe bleiben nutzbar |
| genau ein Modell | kein Auswahlfeld; Alias als Text mit Beschriftung «Modell» und Zusatz CHAT-T11 | gilt als gewählt; Anbieterzeile wie unten |
| mehrere Modelle | natives `select` mit Beschriftung «Modell»; erste Option CHAT-T05 ohne Wert | keine Vorauswahl; «Senden» erst nach bewusster Wahl auslösbar, Grund als Text CHAT-T06 |

**CHAT-R13** Unter der Auswahl stehen dauerhaft drei Textzeilen zum gewählten Modell: CHAT-T07 (Anbieter und dokumentierte Region), CHAT-T54 (Region ist eine Vertragsangabe) und CHAT-T08 oder CHAT-T09 (Routenart). Sie sind über `aria-describedby` mit der Auswahl verbunden. Fehlen die Angaben in der Schnittstelle, steht dort CHAT-T10; die Oberfläche leitet Anbieter oder Region nie aus dem Alias ab.
**CHAT-R14** Die Optionen im Auswahlfeld lauten «{Alias}, {Anbieter}, {Region}». So ist der Unterschied schon vor der Wahl lesbar und vorlesbar.
**CHAT-R15** Kein stiller Wechsel (Charter §9): Die Oberfläche ändert das gewählte Modell nie selbst. Das gilt auch nach einem Fehler, nach einem Zeitüberschreiten und wenn ein Modell aus der Liste verschwindet. Im letzten Fall wird die Auswahl leer, CHAT-T17 erscheint in B5 und am Feld, «Senden» ist nicht auslösbar.
**CHAT-R16** Wechselt die Person das Modell, während der Verlauf mindestens eine abgeschlossene Runde enthält, öffnet sich der Dialog CHAT-T18 bis T21. Der bisherige Verlauf geht nicht an einen anderen Anbieter oder in eine andere Region. Bestätigt die Person, beginnt ein leerer Verlauf mit dem neuen Modell; der Entwurf im Textfeld bleibt. Lehnt sie ab, bleibt die Auswahl beim bisherigen Modell. **[V]**
**CHAT-R17** Während checking und processing ist die Auswahl nicht änderbar (`aria-disabled="true"`, Grund CHAT-T47).
**CHAT-R18** Die Modellliste wird beim Öffnen des Bildschirms, über CHAT-T14 und nach einer Antwort mit `MODEL_NOT_APPROVED` geladen. Sie wird nicht im Browser gespeichert (UX-106) und nicht über den Abfrage-Cache gehalten, der Abmelden überdauert.
**CHAT-R19** «Neuer Verlauf» (CHAT-T22) verlangt bei nicht leerem Verlauf die Bestätigung CHAT-T23 bis T26. Bei leerem Verlauf ist die Schaltfläche nicht auslösbar.

### 4.1 Demo D1 (Charter §13)

**CHAT-R60** Im Demo D1 zeigt B2 zusätzlich CHAT-T55; der Hinweis lässt sich nicht einklappen.
**CHAT-R61** Der Demo-Anbieter ohne Netzwerk ist ein gewöhnlicher Alias der Liste. Seine Anbieterzeile lautet CHAT-T56, die Routenart CHAT-T09. Er ist nicht vorausgewählt (CHAT-R15 gilt unverändert).
**CHAT-R62** Echte Anbieter (OpenAI, Anthropic, Google Gemini) erscheinen nur, wenn die Organisation sie mit eigenem Schlüssel verbunden und freigegeben hat; ihre Zeilen folgen CHAT-R13.

## 5. Eingaberegeln

**CHAT-R20** «Senden» wird nur ausgelöst, wenn alle Bedingungen erfüllt sind: Modell gewählt; Text enthält mindestens ein Zeichen, das kein Leerraum ist; keine Anfrage läuft; Grössenlimit und Nachrichtenlimit eingehalten. Ist eine Bedingung verletzt, bleibt die Schaltfläche fokussierbar (`aria-disabled="true"`), und der Grund steht als Text am Feld (CHAT-T06, T35, T37, T38, T47).
**CHAT-R21** Beim Senden bleibt der Text im Textfeld stehen (`readonly`). Erst mit der Antwort wandert er als Nachricht in die Liste, und das Feld wird geleert. Bei Blockierung, Fehler oder beendetem Warten ist der Text wieder bearbeitbar **[K]**.
**CHAT-R22** Jede Anfrage trägt `stream: false` und `max_tokens` gleich dem Startlimit 2048 oder dem tieferen Limit der Route **[S: §06]**. Die Oberfläche bietet im MVP keine Einstellung dafür. Annahme A2.
**CHAT-R23** Der Sendeauftrag entsteht nur im Ereignis der Schaltfläche oder des Tastenkürzels; pro Tab läuft höchstens eine Anfrage (UX-104).

### 5.1 Grössenzähler (64 KiB)

**CHAT-R24** Das Limit aus §06 gilt für die ganze Anfrage, nicht für eine Nachricht (GAP-UX-11). Der Zähler misst deshalb die Bytes des JSON-Körpers, der tatsächlich gesendet würde (Verlauf plus Entwurf, UTF-8, gemessen mit `TextEncoder`), gegen 65'536 Bytes oder den tieferen Wert der Route. Umlaute und andere Zeichen ausserhalb von ASCII belegen mehr als ein Byte; ein reiner Zeichenzähler wäre falsch.
**CHAT-R25** Anzeige als Text CHAT-T32: ganze Prozent, abgerundet, dazu KiB mit einer Nachkommastelle, aufgerundet. Der Zähler ist dauerhaft sichtbar und wird höchstens alle 300 ms neu gerechnet.

| Auslastung | Anzeige | Senden | Ansage |
|---|---|---|---|
| unter 80 % | CHAT-T32 in `text-muted` | auslösbar | keine |
| 80 % bis 100 % | CHAT-T32 und CHAT-T34 | auslösbar | CHAT-T34 einmal beim Überschreiten |
| über 100 % | CHAT-T32 und CHAT-T35 in `danger` mit Symbol, Feld `aria-invalid="true"` | nicht auslösbar | CHAT-T35 einmal beim Überschreiten |

**CHAT-R26** Die Eingabe wird nie abgeschnitten und nie mit `maxlength` begrenzt; eingefügter Text bleibt vollständig erhalten, auch wenn er das Limit überschreitet. Ältere Nachrichten werden nie stillschweigend weggelassen (UX-103).
**CHAT-R27** Der Zähler ist eine Schätzung des Browsers; verbindlich ist die Antwort des Gateways. Lehnt es mit 413 ab, gilt das Fehlerpaket (`error.too_large`).

### 5.2 Nachrichtenzähler (30 Nachrichten)

**CHAT-R28** Eine Anfrage enthält alle abgeschlossenen Runden (je zwei Nachrichten) und die neue Nachricht. Bei N erlaubten Nachrichten sind das höchstens (N+1)/2 Fragen (abgerundet) je Verlauf, beim Startlimit 30 also 15: die 15. Anfrage enthält 29 Nachrichten, eine 16. enthielte 31. Angezeigt wird CHAT-T33.

| Stand | Anzeige | Senden |
|---|---|---|
| Fragen 1 bis 14 | CHAT-T33 | auslösbar |
| Frage 15 (letzte) | CHAT-T33 und CHAT-T36 | auslösbar |
| 15 Runden abgeschlossen | CHAT-T37 mit Schaltfläche CHAT-T22 | nicht auslösbar |

### 5.3 Laufende Anfrage

**CHAT-R29** Während checking und processing sind Textfeld (`readonly`), Modellwahl, «Lokale Vorschau», «Senden» und «Neuer Verlauf» gesperrt; der Grund steht als CHAT-T47 am Feld. Lesen, Markieren und Kopieren bisheriger Nachrichten bleiben möglich.
**CHAT-R30** Die einzige Aktion in B5 heisst «Warten beenden» (CHAT-T48), nicht «Abbrechen». Sie beendet nur das Warten im Browser. Danach erscheint CHAT-T49; die Oberfläche behauptet weder, die Anfrage sei zurückgeholt, noch, sie sei nicht verrechnet. Die Taste Esc löst diese Aktion nicht aus. Änderungsvorschlag ÄV-CHAT-02.
**CHAT-R31** Es gibt keinen automatischen Wiederholversuch und keine zweite Anfrage im Hintergrund **[S: §06 Fehlervertrag]**.

## 6. Wartedarstellung ohne Streaming

Im MVP wird nicht gestreamt **[S: §01 P06, §06]**. Die Antwort erscheint als Ganzes, nachdem der Ergebnisfilter sie geprüft hat.

**CHAT-R32** B5 zeigt: Zustandstext (CHAT-T42, oder T43 und T44 mit Statuskanal), die gemessene Laufzeit CHAT-T45, den Satz CHAT-T46 und die Aktion CHAT-T48.
**CHAT-R33** Verboten sind: Fortschrittsbalken, Prozentwerte, Restzeiten, wechselnde Schrittmeldungen ohne Signal des Servers, simuliertes Tippen, zeichenweises Einblenden der Antwort, Platzhalterzeilen in Form einer Antwort.
**CHAT-R34** Aktivitätszeichen ist allein die gemessene Laufzeit (CHAT-T45, sekundengenau). Davor steht ein ruhender Punkt von 8px in `brand`, `aria-hidden="true"`. Es gibt keine dauernde Animation (Hausstil: keine dauernde Dekoration); B5 blendet beim Erscheinen in 160 ms ein.
**CHAT-R35** Bei `prefers-reduced-motion: reduce` erscheint B5 ohne Einblenden, die Laufzeit wird nur alle 10 Sekunden neu gesetzt, und die Liste rollt ohne Animation (`scroll-behavior: auto`). Zustandstext und Aktion bleiben gleich.
**CHAT-R36** Live-Region: B5 ist `role="status"` mit `aria-atomic="true"` und besteht schon vor dem ersten Senden im DOM. Angesagt wird genau einmal je Wechsel: Beginn (CHAT-T42 oder T43), mit Statuskanal der Übergang (CHAT-T44), Ende (CHAT-T50). Die Laufzeit steht ausserhalb der Region oder ist `aria-hidden="true"`; sie wird nie fortlaufend vorgelesen.
**CHAT-R37** Nach 20 Sekunden erscheint einmal CHAT-T53 in der Region (Annahme A4). Alles Weitere zu langen Wartezeiten und Zeitüberschreitungen regelt das Paket zu Fehler- und Wartezuständen.
**CHAT-R38** Mit der Antwort wird der Antworttext nicht in die Live-Region geschrieben und nicht automatisch fokussiert **[K]**. Die Region meldet nur CHAT-T50; die Person springt mit der Überschriften-Navigation zur neuen Nachricht.

## 7. Texttabelle

Deutsche Fassung. Platzhalter in geschweiften Klammern füllt die Oberfläche. Kein Text enthält Rohwerte aus Eingaben. Im Katalog liegen die Texte unter dem Präfix `chat.` (Schreibregeln §7.3); die Text-ID bleibt als stabiler Verweis, die Zuordnung zum Schlüssel legt der Katalog fest.

| Text-ID | Ort | Text |
|---|---|---|
| CHAT-T01 | Seitentitel | Webchat – Gateway AI |
| CHAT-T02 | Überschrift 1 | Webchat |
| CHAT-T03 | Sprunglink | Zum Eingabefeld springen |
| CHAT-T04 | B3, Beschriftung | Modell |
| CHAT-T05 | B3, erste Option | Modell wählen |
| CHAT-T06 | B3 und B6, Hinweis | Wählen Sie ein Modell. Erst danach können Sie senden. |
| CHAT-T07 | B3, Anbieterzeile | Anbieter: {Anbieter} · Dokumentierte Region: {Region} |
| CHAT-T08 | B3, Routenart extern | Externe Route. Der geprüfte Text wird an diesen Anbieter übermittelt. |
| CHAT-T09 | B3, Routenart lokal | Lokale Route. Der geprüfte Text wird nicht an einen externen Anbieter übermittelt. |
| CHAT-T10 | B3, Angaben fehlen | Anbieter und Region werden für dieses Modell nicht angezeigt. Fragen Sie die zuständige Person Ihrer Organisation, bevor Sie senden. |
| CHAT-T11 | B3, genau ein Modell | Für Sie ist ein Modell freigegeben. |
| CHAT-T12 | B4, kein Modell, Titel | Für Sie ist kein Modell freigegeben |
| CHAT-T13 | B4, kein Modell, Text | Ohne freigegebenes Modell können Sie keine Nachricht senden. Wenden Sie sich an die Person, die in Ihrer Organisation Modelle freigibt. |
| CHAT-T14 | Schaltfläche | Liste neu laden |
| CHAT-T15 | B3, Liste lädt | Freigegebene Modelle werden geladen. |
| CHAT-T16 | B4, Liste nicht ladbar | Die Liste der Modelle konnte nicht geladen werden. Es wurde nichts übermittelt. Laden Sie die Liste neu. |
| CHAT-T17 | B3 und B5, Modell entfallen | Das Modell {Alias} ist für Sie nicht mehr freigegeben. Es wurde kein anderes Modell gewählt. Wählen Sie ein Modell aus der Liste. |
| CHAT-T18 | Dialog Modellwechsel, Titel | Modell wechseln |
| CHAT-T19 | Dialog Modellwechsel, Text | Der bisherige Verlauf wurde mit {Alias alt} geführt ({Anbieter alt}, {Region alt}). Er wird nicht an {Alias neu} ({Anbieter neu}, {Region neu}) weitergegeben. Mit dem Wechsel beginnt ein leerer Verlauf. Ihr Entwurf im Eingabefeld bleibt erhalten. |
| CHAT-T20 | Dialog, Hauptaktion | Wechseln und neuen Verlauf beginnen |
| CHAT-T21 | Dialog, Nebenaktion | Beim bisherigen Modell bleiben |
| CHAT-T22 | B3, Schaltfläche | Neuer Verlauf |
| CHAT-T23 | Dialog Neuer Verlauf, Titel | Neuen Verlauf beginnen |
| CHAT-T24 | Dialog Neuer Verlauf, Text | Der bisherige Verlauf wird aus diesem Browser-Tab entfernt und lässt sich nicht wiederherstellen. Kopieren Sie vorher, was Sie noch brauchen. |
| CHAT-T25 | Dialog, Hauptaktion | Verlauf entfernen |
| CHAT-T26 | Dialog, Nebenaktion | Zurück zum Verlauf |
| CHAT-T27 | B4, Leerzustand, Titel | Noch keine Nachricht |
| CHAT-T28 | B4, Leerzustand, Text | Wählen Sie oben ein Modell und schreiben Sie Ihre Nachricht in das Feld unten. Vor dem Versand prüft Gateway AI den Text und ersetzt erkannte Personendaten durch Platzhalter. Die Erkennung ist nicht lückenlos. Prüfen Sie Ihren Text vor dem Senden selbst. |
| CHAT-T29 | B4, Leerzustand, Link | Was passiert mit meinen Daten |
| CHAT-T30 | B6, Beschriftung | Ihre Nachricht |
| CHAT-T31 | B6, Bedienhinweis | Eingabetaste: neue Zeile. Strg+Eingabe oder Cmd+Eingabe: senden. |
| CHAT-T32 | B6, Grössenzähler | {Prozent} % des Platzes belegt ({Ist} von {Max} KiB, Verlauf und Entwurf zusammen) |
| CHAT-T33 | B6, Nachrichtenzähler | Frage {n} von {max} in diesem Verlauf |
| CHAT-T34 | B6, ab 80 % | Der Platz für diese Anfrage ist bald aufgebraucht. Kürzen Sie den Text oder beginnen Sie einen neuen Verlauf. |
| CHAT-T35 | B6, über 100 % | Der Text ist zu lang für eine Anfrage. Kürzen Sie ihn um mindestens {Über} KiB oder beginnen Sie einen neuen Verlauf. Es wurde nichts übermittelt. |
| CHAT-T36 | B6, letzte Frage | Das ist die letzte Frage in diesem Verlauf. Danach beginnen Sie einen neuen Verlauf. |
| CHAT-T37 | B6, Limit erreicht | Dieser Verlauf hat die höchste Zahl an Nachrichten erreicht. Beginnen Sie einen neuen Verlauf, um weiterzuschreiben. |
| CHAT-T38 | B6, leere Eingabe | Schreiben Sie zuerst eine Nachricht. |
| CHAT-T39 | B6, Nebenaktion | Lokale Vorschau |
| CHAT-T40 | B6, Hauptaktion | Senden |
| CHAT-T41 | B4, Name der Liste | Verlauf |
| CHAT-T42 | B5, ohne Statuskanal | Lokale Prüfung und Verarbeitung laufen. |
| CHAT-T43 | B5, checking mit Statuskanal | Lokale Prüfung läuft. Es wurde noch nichts übermittelt. |
| CHAT-T44 | B5, processing mit Statuskanal | Geprüfte Anfrage übermittelt. Das Modell {Alias} erstellt die Antwort. |
| CHAT-T45 | B5, Laufzeit | Laufzeit: {Minuten}:{Sekunden} |
| CHAT-T46 | B5, Erklärung | Die Antwort erscheint als Ganzes, sobald sie vollständig vorliegt und geprüft ist. |
| CHAT-T47 | B6, Sperrgrund | Eine Anfrage läuft. Bis zur Antwort können Sie nichts Weiteres senden und das Modell nicht wechseln. |
| CHAT-T48 | B5, Aktion | Warten beenden |
| CHAT-T49 | B5, nach beendetem Warten | Sie warten nicht mehr auf die Antwort. Ob Ihre Anfrage bereits übermittelt wurde, ist nicht bekannt. Eine übermittelte Anfrage lässt sich nicht zurückholen und kann Kosten verursachen. Ihr Text steht weiterhin im Eingabefeld. |
| CHAT-T50 | B5, Ansage | Antwort erhalten. |
| CHAT-T51 | B4, Kopf der eigenen Nachricht | Sie, {Uhrzeit} |
| CHAT-T52 | B4, Kopf der Antwort | Modell {Alias}, {Uhrzeit} |
| CHAT-T53 | B5, nach 20 Sekunden | Die Anfrage läuft noch. Sie müssen nichts tun. |
| CHAT-T54 | B3, Zusatz zur Region | Die Region stammt aus dem Vertrag mit dem Anbieter. Gateway AI kann sie technisch nicht überprüfen. |
| CHAT-T55 | B2, nur Demo D1 | Demo. Verwenden Sie nur erfundene Testdaten. Die Erkennung ist nicht lückenlos. |
| CHAT-T56 | B3, Demo-Anbieter | Anbieter: Demo-Anbieter (Simulation auf diesem Gerät, ohne Netzwerk) |

Beispielwerte für die Abnahme (synthetisch): Alias `approved-general`, Anbieter «Demo-Anbieter A», Region «Schweiz»; Alias `approved-local`, Anbieter «Lokales Modell», Region «Schweiz»; Organisation `demo-org`; Eingabe «Formuliere eine Nachricht an Demo Person, demo@example.test.»

## 8. Tastaturbedienung

**CHAT-R40** Beim Öffnen steht der Fokus am Dokumentanfang; kein Autofokus. Erster Sprunglink führt zum Inhalt (App-Shell), zweiter ist CHAT-T03 und setzt den Fokus in das Textfeld.
**CHAT-R41** Tab-Reihenfolge: Sprunglinks → B1 (Navigation, Organisation, Sprache, Hilfe, Konto) → B2 (Nutzungshinweise, Einklappen) → B3 (Modellwahl, Neuer Verlauf) → B4 (Aktionen je Nachricht in Lesereihenfolge) → B5 («Warten beenden», nur während einer Anfrage) → B6 (Textfeld, Lokale Vorschau, Senden).

| Taste | Ort | Wirkung |
|---|---|---|
| Eingabetaste | Textfeld | neue Zeile; sendet nie **[K]** |
| Strg+Eingabe, Cmd+Eingabe | Textfeld | wie «Senden», mit denselben Regeln CHAT-R20 |
| Eingabetaste, Leertaste | Schaltflächen | lösen aus |
| Pfeiltasten, Buchstaben | Modellwahl | natives Verhalten von `select`; die Wahl gilt erst mit dem `change`-Ereignis |
| Esc | Dialoge | schliesst ohne Änderung; Fokus zurück zum Auslöser |
| Esc | sonst | keine Wirkung, auch nicht während einer Anfrage (CHAT-R30) |

**CHAT-R42** Es gibt keine Tastenkürzel aus einem einzelnen Zeichen (WCAG 2.2, 2.1.4).
**CHAT-R43** Fokus nach Zustandswechsel: Senden → Fokus bleibt auf dem auslösenden Element, das dafür nicht entfernt und nicht mit `disabled` gesperrt wird. Antwort → Fokus bleibt. Dialog «Modell wechseln» abgelehnt oder bestätigt → Fokus auf der Modellwahl. «Neuer Verlauf» bestätigt → Fokus im Textfeld. «Liste neu laden» → Fokus bleibt auf der Schaltfläche; fällt sie weg, geht er auf die Modellwahl.
**CHAT-R44** Feste Bereiche (B1, B6) verdecken nie das fokussierte Element; `scroll-padding` entspricht ihrer Höhe.

## 9. Screenreader

| Element | Rolle und Name | Regel |
|---|---|---|
| Modellwahl | `select` mit `label` «Modell»; bei genau einem Modell Text mit sichtbarer Beschriftung | CHAT-T07 bis T10 über `aria-describedby` |
| Nachrichtenliste | `ol`; je Runde zwei `li` mit Überschrift der Ebene 2 (CHAT-T51, CHAT-T52) | Reihenfolge wie sichtbar; Verlauf und Eingabe tragen `translate="no"` (UX-112) |
| Leerzustand | Überschrift der Ebene 2 (CHAT-T27) und Absatz | kein `role="alert"` |
| Statuszeile | `role="status"`, `aria-atomic="true"` | CHAT-R36; Sperr- und Fehlerkarten nutzen `role="alert"` (Schwesterpakete) |
| Textfeld | `textarea` mit `label` CHAT-T30 | `aria-describedby` auf Bedienhinweis, Zähler und aktuellen Limit-Hinweis; `aria-invalid` nur über 100 % |
| Gesperrte Bedienelemente | `aria-disabled="true"`, weiter fokussierbar | der Grund ist als Text verknüpft, nie nur über das Aussehen erkennbar |
| Dialoge | `dialog` mit Titel als Name, modal | Fokus beim Öffnen auf der Nebenaktion (CHAT-T21, CHAT-T26) |

**CHAT-R45** Die Zähler werden beim Tippen nicht angesagt. Angesagt wird nur das Überschreiten einer Schwelle nach 5.1 und 5.2, je Schwelle einmal, über die Statuszeile.
**CHAT-R46** Das Dokument trägt `lang` der Oberflächensprache; Nachrichten und Antworten tragen keine eigene Sprachauszeichnung **[K]**.

## 10. Breiten, Farbschema, Masse

| Regel | 1280 px | 768 px | 390 px |
|---|---|---|---|
| Seitenrand | 32px | 32px | 20px |
| Inhalt | zentriert, höchstens 1200px; Nachrichtentext höchstens 75 Zeichen je Zeile | volle Breite abzüglich Rand | volle Breite abzüglich Rand |
| B1 | Navigation ausgeschrieben | Navigation als Menü **[K]** | Navigation als Menü; Organisation im Menü |
| B3 | Auswahl und «Neuer Verlauf» in einer Zeile, Zusatzzeilen darunter | wie 1280 | gestapelt: Beschriftung, Auswahl in voller Breite, Zusatzzeilen, «Neuer Verlauf» in voller Breite |
| B5 | eine Zeile | eine Zeile, Aktion rechts | Text umbricht, «Warten beenden» darunter in voller Breite |
| B6 | Textfeld 3 Zeilen, wächst bis 40 % der Fensterhöhe, danach rollt es intern | wie 1280 | Textfeld 3 Zeilen, wächst bis 30 % der Fensterhöhe; Zähler untereinander; Schaltflächen nebeneinander, «Senden» rechts |
| B6 Lage | am unteren Rand haftend (`sticky`) | wie 1280 | im Fluss, nicht haftend, damit die Bildschirmtastatur das Feld nicht verdeckt |

**CHAT-R50** Bei 320 px Breite und bei 200 % Zoom entsteht kein waagrechtes Rollen; lange Wörter und Aliase umbrechen (`overflow-wrap: anywhere`).
**CHAT-R51** Schaltflächen und Felder sind mindestens 48px hoch, Schrift in Bedienelementen und Textfeld mindestens 16px, Zusatztexte mindestens 14px. Abstände nur aus dem 4px-Raster (`--space-*`). Radius 10px für Bedienelemente, 20px für Karten.
**CHAT-R52** Farben nur aus den Hausstil-Tokens, hell und dunkel über `prefers-color-scheme`:

| Element | Fläche | Text oder Linie |
|---|---|---|
| Seite, B4 Hintergrund | `page` | `text` |
| B1 | `header` | `on-header`, Fokus `focus-on-header` |
| B2, B5 | `accent-soft` | `text` |
| Nachrichten, B3, B6, Dialoge | `surface` | `text`; Kopfzeilen und Zähler `text-muted`; Trennlinien `line` |
| Auswahl, Textfeld | `surface` | Rand `field-border`, 1px; bei Fehler Rand und Text `danger` plus Symbol |
| «Senden» | `brand` | `on-brand` |
| «Lokale Vorschau», «Neuer Verlauf», «Warten beenden» | `surface` | Rand und Text `brand` |
| gesperrte Schaltfläche | `surface` | Rand `field-border`, Text `text-muted`, dazu der Grund als Text |
| Fokusring | – | `focus`, 3px durchgezogen, 3px Abstand |

Nachgerechnete Kontraste der verwendeten Paare (WCAG-Formel, `python3`, nur Standardbibliothek; hell | dunkel): `text` auf `accent-soft` 14.31 | 10.53; `text-muted` auf `surface` 7.77 | 7.90; `text-muted` auf `accent-soft` 6.20 | 5.67; `on-brand` auf `brand` 10.59 | 9.77; `brand` auf `surface` 10.59 | 8.85; `danger` auf `surface` 6.51 | 6.95; `field-border` auf `surface` 4.13 | 6.00; `focus` auf `surface` 6.51 | 13.71; `focus` auf `accent-soft` 5.20 | 9.84; `text` auf `page` 16.42 | 16.20; `on-header` auf `header` 13.66 | 16.47; `focus-on-header` auf `header` 12.77 | 15.40. Alle Textpaare liegen über 4.5:1, Ränder und Fokus über 3:1.

**CHAT-R53** Übergänge (Farbwechsel, Einblenden von B5) dauern 120 bis 160 ms; bei reduzierter Bewegung entfallen sie.
**CHAT-R54** Abnahme bei 1280 px hell und dunkel, 768 px hell, 390 px hell und dunkel, jeweils in den Zuständen leer, eingabe über 80 %, eingabe über 100 %, checking, response, ohne_modell, sowie mit reduzierter Bewegung und nur mit Tastatur. Gehört zu T-UX-15 und T-UX-16 des UX-Konzepts.

## 11. Annahmen und Änderungsvorschläge

| Kennung | Art | Inhalt | Begründung |
|---|---|---|---|
| A1 | Annahme | Die wirksamen Limits (Bytes, Nachrichten, `max_tokens`) erhält die Oberfläche vom Gateway; bis dahin gelten die Startlimits aus §06 als feste Werte. | GAP-UX-11, GAP-API-18 |
| A2 | Annahme | Der Webchat sendet `max_tokens` immer mit dem höchsten erlaubten Wert; eine gekürzte Antwort kennzeichnet die Antwortansicht. | §06 nennt nur die Obergrenze |
| A3 | Annahme | Routenart «lokal» bedeutet den lokalen, OpenAI-kompatiblen Inferenzserver aus §01 P05. CHAT-T09 gilt nur, wenn die Route so dokumentiert ist. | Text darf nichts versprechen, was die Route nicht deckt |
| A4 | Annahme | Schwelle 20 Sekunden für CHAT-T53. | Messwerte aus dem Pilot fehlen |
| ÄV-CHAT-01 | Änderungsvorschlag zum API-Vertrag | `GET /v1/models` liefert je Alias zusätzlich `provider_label` (Anzeigename des Anbieters) und `region_claim` (aus der Anbieterkonfiguration, §05 `provider_configs`). Kein Geheimnis, keine Adresse, keine Modellkennung des Anbieters. | §06 verlangt «kein Secret/echter Endpoint». Der Entwurf `gateway-v1.yaml` hat `route_kind` bereits als Vorschlag (API-ABW-27), setzt `owned_by` aber konstant auf `gateway`. Ohne die zwei Felder ist der Hinweis auf Anbieter und Region (Charter §9) nicht erfüllbar; es bleibt CHAT-T10. |
| ÄV-CHAT-02 | Änderungsvorschlag zum UX-Konzept 4.2 | Die Aktion während einer Anfrage heisst «Warten beenden» statt «Abbrechen». | «Abbrechen» legt nahe, der Versand lasse sich zurücknehmen. Der Zustand `cancelled` des Konzepts bleibt, nur die Beschriftung ändert. |
| ÄV-CHAT-03 | Änderungsvorschlag zum UX-Konzept 5.1 | Eine Schaltfläche «Neuer Verlauf» ersetzt «Verlauf leeren» und «Neuen Verlauf beginnen». | Ein Begriff für eine Handlung; deckt auch die Limit-Hinweise ab. |

Keine Abweichung von der Master-Spezifikation.

## Offene Punkte

1. **Verlauf beim Modellwechsel (CHAT-R16).** Optionen: (a) Wechsel beginnt immer einen leeren Verlauf; (b) Verlauf darf nach ausdrücklicher Bestätigung an das neue Modell mitgehen; (c) Wechsel nur bei leerem Verlauf. Empfehlung (a): kein Inhalt gelangt unbemerkt zu einem anderen Anbieter oder in eine andere Region. Abhängig vom Entscheid zum Mehrturn-Verhalten (ADR-019).
2. **Vorauswahl bei mehreren Modellen.** Optionen: (a) keine Vorauswahl; (b) von der Organisation festgelegtes Standardmodell, das die Schnittstelle kennzeichnet. Empfehlung (a) für den Piloten; (b) erspart nach jedem Neuladen einen Schritt und braucht ein weiteres Feld.
3. **ÄV-CHAT-01** ist vom Teilbereich API zu entscheiden. Bis dahin ist der Abnahmepunkt «Hinweis auf Anbieter und Region» nur mit dem Ersatztext CHAT-T10 erfüllt.
4. **Statuskanal (GAP-UX-01).** Solange er fehlt, sind CHAT-T43 und CHAT-T44 ungenutzt und CHAT-T49 kann nicht sagen, ob bereits übermittelt wurde.
5. **Englische Fassung** der Texte CHAT-T01 bis T56 fehlt; sie folgt mit denselben Text-IDs im Katalog (§07: Deutsch und Englisch zum Start).
6. **Überschneidung:** Dialog «Neuen Verlauf beginnen» (CHAT-T23 bis T26) berührt das Paket zum Verhalten ohne gespeicherten Verlauf; bei Abweichung gilt jenes Paket, die Text-IDs hier bleiben stabil.
