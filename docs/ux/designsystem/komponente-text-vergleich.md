# Komponente Text-Vergleich für die Datenschutz-Vorschau

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Transformation, §06 Data Plane (`POST /api/v1/privacy/preview`), §07 User Journey 2 bis 4 und UX Acceptance; `docs/ux/ux-konzept.md` 4.2 bis 4.5, 7.1, 8.2, GAP-UX-03, RISK-UX-07

## 1. Zweck und Abgrenzung

Die Komponente `TextComparison` zeigt, wie ein Text vor dem Versand verändert würde: links (oder oben) der eingegebene Text, rechts (oder unten) die Fassung mit Platzhaltern. Sie ist der Inhalt des `PreviewPanel` im Webchat (S-10) und des `SimulationPanel` im Policy-Editor (S-33) aus `ux-konzept.md` 11.2.

Dieses Dokument legt Aufbau, Zustände, Datenregel, Kennzeichnung ohne Farbe, Texte, Zugänglichkeit und Kontraste fest. Zustandsautomat des Webchats, Fehlerkatalog und Kategorienbezeichnungen stehen in `ux-konzept.md` 4.2 bis 4.4 und werden hier nur verwendet.

Probe: `spikes/ui-prototype/components/text-vergleich/index.html` (statisch, ohne Skript, Wegwerfcode).

## 2. Datenregel

Die Vorschau liefert laut §06 nur `decision`, `category_counts` und, bei nicht gesperrtem Ergebnis, `transformed_text`. Treffer-Rohwerte, Fundstellen und Offsets liefert der Server nicht.

| Nr. | Regel | Grundlage |
|---|---|---|
| D1 | Die rechte Spalte und alle Zählungen stützen sich ausschliesslich auf `transformed_text` und `category_counts` der letzten Vorschau-Antwort. Die Komponente verlangt keine weiteren Felder. | §06 Preview |
| D2 | Der Originaltext stammt nur aus dem Eingabefeld derselben Seite (Arbeitsspeicher des Tabs). Er wird nie vom Server zurückgelesen. | §07 User Journey 2 |
| D3 | Platzhalter erkennt die Komponente lokal im `transformed_text` anhand der Grammatik in 2.1. Die Aktion folgt aus der Form: `[TYP_n]` gilt als ersetzt (pseudonymisiert), `[REDACTED]` als geschwärzt (redigiert). | §03 Transformation |
| D4 | Im Originaltext wird nichts markiert. Ohne Fundstellen vom Server wäre jede Markierung eine lokale Schätzung (siehe Offene Punkte, Punkt 2). | §06 «keine Treffer-Rohwerte» |
| D5 | Kein Speichern im Browser: kein `localStorage`, `sessionStorage`, IndexedDB, Cache API, Cookie, keine URL- oder History-Parameter. Original, Ergebnis und Zählungen liegen im RAM-Store von `features/chat` (`ux-konzept.md` 6.3) und werden verworfen bei Schliessen der Vorschau, Bearbeiten des Textes, Senden, «Verlauf leeren», Organisationswechsel, Abmelden und Reload. | §07 User Journey 2 |
| D6 | Text wird escaped ausgegeben: als Textknoten (React-Textkinder bzw. `textContent`). Verboten sind `innerHTML`, `dangerouslySetInnerHTML`, Markdown-Interpretation, automatische Verlinkung von URLs und E-Mail-Adressen. Umbrüche entstehen über `white-space: pre-wrap`, nicht über eingefügte Elemente. | §03 Output, §07 User Journey 4 |
| D7 | Weder Original noch `transformed_text` erscheinen in Attributen (`title`, `aria-label`, `data-*`), in Konsolenausgaben, Fehlerberichten oder Messpunkten. Zugängliche Namen der Platzhalter enthalten nur Typ und Nummer. | Leitplanke «keine Rohtexte in Logs» |
| D8 | Im gesperrten Zustand wird kein transformierter Text gezeigt, auch kein teilweise ersetzter und keiner aus einer früheren Vorschau. Es gibt keine Schaltfläche, die den Text trotzdem sendet. | §06 Preview, §07 User Journey 3 |
| D9 | Die Vorschau löst keinen Versand aus und bietet kein «So senden». Senden prüft immer neu (`ux-konzept.md` 4.2). | §03 «Dry-run nie als externe Bypass-Route» |
| D10 | Fällt die Antwort aus dem erwarteten Rahmen (nicht gesperrt, aber `transformed_text` fehlt; unbekannter Wert in `decision`; `category_counts` kein Objekt aus Ganzzahlen ≥ 0), zeigt die Komponente den Fehlerzustand und keinen Text. | §03 Fail closed |
| D11 | Kopieren des geprüften Textes nur über die Schaltfläche, also auf bewusste Benutzeraktion. Kopiert wird die Zeichenkette aus dem Store, nicht der DOM-Inhalt. Der Originaltext hat keine Kopierschaltfläche. | §07 User Journey 4 |
| D12 | Im Policy-Editor trägt das Eingabefeld die Beschriftung «Nur synthetische Texte» (RISK-UX-07). Die Komponente verhält sich sonst gleich. | §06 Preview |

### 2.1 Platzhalter-Grammatik und Zerlegung

Die Zerlegung erzeugt eine Liste aus Textsegmenten und Marken; daraus entstehen Textknoten und `span`-Elemente. Die Verkettung aller Segmente ergibt wieder exakt `transformed_text`.

```text
\[(REDACTED|[A-Z][A-Z0-9]*(?:_[A-Z][A-Z0-9]*)*_[1-9][0-9]{0,3})\]
```

Annahme A1: Die Grammatik leitet sich aus den Beispielen in §03 ab (`[PERSON_1]`, `[EMAIL_1]`, `[REDACTED]`). §03 und §06 legen die Syntax nicht formal fest; der Vertrag (Track api) muss sie festschreiben.

Annahme A2: Der Server neutralisiert nutzereigene Platzhalter so, dass sie der Grammatik nicht mehr entsprechen (§03: «Kollisionen mit nutzereigenen Platzhaltern erkennen und neutralisieren»). Solange das nicht bestätigt ist, kann eine Marke im rechten Text auch eine Eingabe der Person sein. Die Komponente behauptet deshalb pro Marke nichts über den Originalwert.

Ausgeführt am 15.12.2026 (Python 3, nur Standardbibliothek):

```text
$ python3 -c '
import re
G=re.compile(r"\[(REDACTED|[A-Z][A-Z0-9]*(?:_[A-Z][A-Z0-9]*)*_[1-9][0-9]{0,3})\]")
t="Bitte schreibe an [PERSON_1] ([EMAIL_1]). [PERSON_1] erwartet die Rückzahlung auf das Konto [REDACTED] bis Freitag.\n\nRückfragen an [PERSON_2], Telefon [PHONE_1]."
m=G.findall(t); print("Marken:",len(m),"ersetzt:",sum(x!="REDACTED" for x in m),"geschwärzt:",m.count("REDACTED"),"verschieden:",len(set(m)))
neg=["[person_1]","[PERSON_0]","[PERSON_]","[1]","[Anhang]","[PERSON_1","[REDACTED_1]x[redacted]","<b>[X]</b>","[PERSON_12345]"]
print("Negativfälle:",[(n,G.findall(n)) for n in neg])
segs=[]; i=0
for k in G.finditer(t): segs+=[("text",t[i:k.start()]),("mark",k.group(0))]; i=k.end()
segs.append(("text",t[i:])); print("verlustfrei:","".join(s for _,s in segs)==t,"Segmente:",len(segs))'
Marken: 6 ersetzt: 5 geschwärzt: 1 verschieden: 5
Negativfälle: [('[person_1]', []), ('[PERSON_0]', []), ('[PERSON_]', []), ('[1]', []), ('[Anhang]', []), ('[PERSON_1', []), ('[REDACTED_1]x[redacted]', ['REDACTED_1']), ('<b>[X]</b>', []), ('[PERSON_12345]', [])]
verlustfrei: True Segmente: 13
```

`[REDACTED_1]` wird als nummerierter Platzhalter mit unbekanntem Typ behandelt (Auffangname in 6.1), nicht als Schwärzung.

### 2.2 Zuordnung der Antwort zum Zustand

| Bedingung | Zustand |
|---|---|
| noch keine Anfrage, oder Vorschau geschlossen | leer |
| Anfrage unterwegs | lädt |
| `decision` nicht gesperrt, `transformed_text` vorhanden, Summe `category_counts` > 0 | transformiert |
| `decision` nicht gesperrt, `transformed_text` vorhanden, Summe `category_counts` = 0 | ohne Treffer (keine Marken, auch wenn der Text Klammerausdrücke enthält) |
| `decision` gesperrt | gesperrt |
| HTTP 403 mit `POLICY_BLOCKED` (Rückfall, falls der Vertrag die Sperre doch als Fehler liefert) | gesperrt, ohne Kategorienzeile, sofern `error.details.category_counts` fehlt |
| HTTP-Fehler, Netzfehler, Abbruch durch Zeitlimit, Regel D10 | Fehler |
| Eingabetext seit der Antwort geändert | veraltet (Ergebnis wird verworfen) |

Annahme A3: Die Werte von `decision` sind in §06 nicht aufgezählt. Der Vertragsentwurf (`docs/architecture/api-vertrag.md` 6.1, API-ABW-16) nennt `allow`, `pseudonymize`, `redact`, `block` und liefert die Sperre als HTTP 200 mit `decision: block`. Die Komponente braucht nur die Unterscheidung «gesperrt» gegen «nicht gesperrt»; jeder unbekannte Wert führt nach D10 in den Fehlerzustand.

Annahme A4: `category_counts` wird auch bei gesperrtem Ergebnis geliefert (§07 User Journey 3: «Zeige Kategorien»). §06 lässt das offen. Fehlt das Feld, entfällt im gesperrten Zustand der Satz mit den Kategorien.

Annahme A5: Die Schlüssel von `category_counts` sind die Datenklassen aus §03 (`PERSON`, `CONTACT`, `FINANCIAL` usw.) und zählen Treffer, nicht verschiedene Entitäten. Die Abbildung zu den Platzhaltertypen (`EMAIL`, `PHONE`) ist offen (GAP-A01, GAP-API-05). Die Legende zeigt deshalb zwei getrennt beschriftete Zählungen und rechnet sie nicht gegeneinander auf.

## 3. Aufbau

Reihenfolge im DOM, zugleich Lese- und Tabreihenfolge:

| Nr. | Teil | Inhalt | Element |
|---|---|---|---|
| 1 | Titel | «Lokale Vorschau» bzw. «Simulation» | Überschrift, eine Stufe unter dem Screen-Titel |
| 2 | Statuszeile | Zustandsmarke als Wort plus ein Satz zum Ergebnis | `role="status"`, dauerhaft im DOM (Abschnitt 6.2) |
| 3 | Legende | je Aktion ein Muster der Marke, Wort, Linienart in Worten, lokale Stellenzahl; darunter «Erkannt nach Kategorie» aus `category_counts` | Gruppe mit Liste |
| 4 | Feld «Ihr Text» | Original, unmarkiert, Zusatz «aus Ihrem Eingabefeld, ohne Markierung» | Gruppe mit Überschrift |
| 5 | Feld «So würde der Text gesendet» | `transformed_text` mit Marken, Zusatz «Stand dieser Vorschau» | Gruppe mit Überschrift, 2px-Rahmen in `brand` |
| 6 | Hinweise | Erkennungsgrenze, erneute Prüfung beim Senden, aufklappbare Platzhalter-Erklärung | Absätze, `details`/`summary` |
| 7 | Aktionen | je Zustand, siehe Abschnitt 4 | Schaltflächen, Nebenaktion umrissen |

Regeln zum Aufbau:

1. Die Legende steht vor den Textfeldern, damit Marken beim ersten Lesen erklärt sind. Sie ist immer sichtbar, nie nur per Tooltip erreichbar.
2. Die Legende zeigt im Zustand «transformiert» stets beide Einträge (Ersetzt, Geschwärzt), auch mit 0 Stellen. So bleibt ihre Form stabil.
3. Kategorien erscheinen mit den Klartextnamen aus `ux-konzept.md` 4.4 und Anzahl, in der Reihenfolge der Tabelle dort; Kategorien mit 0 werden weggelassen.
4. Textfelder: `white-space: pre-wrap`, `overflow-wrap: anywhere`, Zeilenlänge höchstens 75 Zeichen, Zeilenhöhe 1.9 im geprüften Text (Platz für die Rahmen der Marken ohne Überlappung).
5. Ab 24rem Höhe erhält ein Textfeld eine eigene Bildlaufleiste und nur dann `tabindex="0"` (Abschnitt 6.3). Die beiden Felder scrollen unabhängig. Die Probe zeigt diesen Fall nicht.
6. Keine Symbole, keine Animation ausser dem Farbwechsel der Schaltflächen (140 ms, mit `prefers-reduced-motion` abgeschaltet).

### 3.1 Verhalten nach Breite

| Breite | Anordnung | Aktionen | Innenabstand der Karte |
|---|---|---|---|
| 1280 px | Original und geprüfter Text nebeneinander, je die halbe Breite, 16px Abstand | in einer Zeile, linksbündig | 24px |
| 768 px | nebeneinander (Umbruchpunkt: ab 768 px zweispaltig); je Spalte rund 320 px | in einer Zeile, Umbruch erlaubt | 24px |
| 390 px | gestapelt: Legende, Original, geprüfter Text, Hinweise | untereinander, volle Breite, je 48px hoch | 16px |

Unter 768 px bleibt die DOM-Reihenfolge erhalten; es gibt keine Umsortierung per CSS. Der Umbruchpunkt deckt sich mit `ux-konzept.md` Abschnitt 9 (Versionsvergleich unter 768 untereinander). Sitzt die Komponente in einem schmalen Behälter (Seitenleiste), soll die Umsetzung den Umbruch an die Behälterbreite binden; die Probe verwendet eine Abfrage der Fensterbreite. Bei 320 px bricht der Text um; Marken selbst brechen nicht (`white-space: nowrap`), das Feld scrollt nicht horizontal.

## 4. Zustände

| Zustand | Statuszeile (Marke, dann Satz) | Sichtbar | Aktionen | Nicht vorhanden |
|---|---|---|---|---|
| leer | keine Marke; Text T1 | Titel, Text | – (Auslöser «Lokale Vorschau» liegt im Composer) | Legende, Textfelder |
| lädt | Text T2; Karte mit `aria-busy="true"` | Titel, Text | Abbrechen | altes Ergebnis, Legende |
| transformiert | «Geprüft» + T3 | alle Teile 1 bis 7 | Geprüften Text kopieren, Text bearbeiten, Vorschau schliessen | Senden |
| ohne Treffer | «Geprüft, keine Treffer» + T4 | Titel, Status, ein Feld «So würde der Text gesendet», Hinweis T5 | Text bearbeiten, Vorschau schliessen | Legende, zweites Feld, Marken |
| gesperrt | «Gesperrt» + T6 in einem Kasten mit doppelter Linie | Titel, Kasten, Hinweis T8 | Text bearbeiten, Vorschau schliessen | transformierter Text, Kopieren, Senden, «Trotzdem senden» |
| Fehler | «Fehler» + Text nach Code (4.1) in einem Kasten, `role="alert"` | Titel, Kasten, Referenz | Erneut versuchen (nicht bei 401, 403, 413), Referenz kopieren, Vorschau schliessen | Textfelder, altes Ergebnis |
| veraltet | «Veraltet» + T9 | Titel, Status | Vorschau erneut starten, Vorschau schliessen | Legende, Textfelder |

Zusatzregeln:

1. «Ohne Treffer» zeigt nur den geprüften Text, weil er sich vom Original höchstens durch Normalisierung unterscheidet. Der Hinweis T5 steht direkt darunter und ist nicht einklappbar (§03: «Ein syntaktisch korrektes Ergebnis ohne Treffer beweist keine Anonymität»).
2. «Gesperrt»: `category_counts` nennt keine Aktion je Kategorie. Die Komponente sagt deshalb «Mindestens eine dieser Kategorien ist gesperrt» und kennzeichnet keine einzelne Kategorie (Offene Punkte, Punkt 3).
3. «Lädt»: «Abbrechen» bricht die Anfrage im Browser ab (`AbortController`) und führt nach «leer». Eine Frist für den Abbruch durch die UI ist nicht festgelegt (Annahme A6: der Wert kommt aus der Limit-Konfiguration, GAP-UX-11).
4. Keine automatische Vorschau beim Tippen (`ux-konzept.md` 4.2); deshalb der eigene Zustand «veraltet» statt einer stillen Neuberechnung.
5. «Erneut versuchen» bei 429 ist bis zum Ablauf von `Retry-After` deaktiviert und nennt die Wartezeit im Text.

### 4.1 Fehlertexte der Vorschau

Die Texte folgen dem Katalog in `ux-konzept.md` 4.3; für die Vorschau ändert sich nur der Einstieg («Vorschau nicht möglich» statt «Nicht gesendet»), weil die Vorschau ohnehin nichts sendet.

| Auslöser | Text |
|---|---|
| 503 PRIVACY_UNAVAILABLE | **Vorschau nicht möglich: Die lokale Prüfung ist zurzeit nicht verfügbar.** Ohne Prüfung wird nichts übermittelt, auch nicht beim Senden. Versuchen Sie es später erneut. |
| 429 RATE_LIMITED | **Vorschau nicht möglich: Zu viele Anfragen.** Versuchen Sie es in {Sekunden} Sekunden erneut. |
| 413 PAYLOAD_TOO_LARGE | **Vorschau nicht möglich: Der Text ist zu lang.** Kürzen Sie ihn und starten Sie die Vorschau erneut. |
| 403 FORBIDDEN (Scope fehlt) | **Die Vorschau ist für Sie nicht freigegeben.** Wenden Sie sich an die für Berechtigungen zuständige Person Ihrer Organisation. |
| 401 | Text `error.session` aus `ux-konzept.md` 4.3 |
| keine Antwort | **Keine Verbindung zum Gateway.** Die Vorschau wurde nicht erstellt. Prüfen Sie Ihre Verbindung und versuchen Sie es erneut. |
| Regel D10, unbekannter Code | **Die Vorschau konnte nicht erstellt werden.** Es wird kein Ergebnis angezeigt. Versuchen Sie es erneut. |

Jeder Fehlerkasten endet mit «Referenz: {request_id}», sofern der Server eine liefert. `error.message` des Servers wird nicht angezeigt.

## 5. Kennzeichnung ohne Farbe

Jede Aktion trägt drei voneinander unabhängige Merkmale. Farbe kommt hinzu, ist aber für keines nötig.

| Aktion | Textkennzeichnung | Linienart | Fläche | Wort in Legende und Status |
|---|---|---|---|---|
| pseudonymisiert | Platzhalter mit Typ und Nummer, z. B. `[PERSON_1]` | Rahmen 2px durchgezogen (`brand`) | `accent-soft` | «Ersetzt» |
| redigiert | fester Platzhalter `[REDACTED]` | Rahmen 2px gestrichelt (`text`) | keine | «Geschwärzt» |
| gesperrt | kein Platzhalter, kein Text; Wortmarke «Gesperrt» | Kasten und Marke 4px doppelt (`danger`) | keine | «Gesperrt» |

Änderungsvorschlag K2 (zu `ux-konzept.md` 8.2, dort «Textbezeichnung plus Symbol plus Farbe»): In dieser Komponente übernimmt die Linienart die Rolle des Symbols, weil Symbole im Fliesstext neben Platzhaltern den Zeilenfluss stören. 8.2 sollte «Symbol oder Linienart» zulassen.

Weitere Zustandsmarken unterscheiden sich ebenfalls durch Wort und Linie: «Geprüft» durchgezogen, «Geprüft, keine Treffer» gepunktet, «Veraltet» gestrichelt, «Fehler» durchgezogen 2px mit dem Wort «Fehler».

Nachweis, dass die Probe in Graustufen lesbar bleibt:

1. Strukturell: Die Aktion ergibt sich aus Wortlaut (`[TYP_n]` gegen `[REDACTED]` gegen «Gesperrt») und Linienart (durchgezogen, gestrichelt, doppelt). Beides ist von der Farbwahrnehmung unabhängig. Abschnitt 8 der Probe zeigt denselben Inhalt mit `filter: grayscale(1)`.
2. Rechnerisch: Die relative Leuchtdichte der Linienfarben liegt in beiden Fassungen weit von der Fläche `surface` entfernt (Ausgabe in Abschnitt 7: hell `brand` 0.049, `text` 0.009, `danger` 0.111 gegen `surface` 1.000; dunkel 0.500, 0.861, 0.382 gegen 0.012). Die Linien bleiben also auch ohne Farbton sichtbar. Die Kontrastwerte in Abschnitt 7 hängen nur von der Leuchtdichte ab und gelten damit unverändert für die Graustufenansicht.
3. Die Fläche `accent-soft` allein reicht nicht (1.25:1 hell, 1.39:1 dunkel gegen `surface`); sie ist deshalb nie das einzige Merkmal einer Marke.

Nicht gemessen: Darstellung im Hochkontrastmodus des Betriebssystems (`forced-colors`) und im Druck. Rahmen bleiben dort erwartungsgemäss erhalten, Flächen nicht; das ist mit dem obigen Aufbau verträglich, aber ungeprüft.

## 6. Zugänglichkeit

### 6.1 Platzhalter

Jede Marke ist ein `span` ohne Rolle mit zwei Kindern: einem visuell verborgenen Text mit dem zugänglichen Namen und dem sichtbaren Platzhalter mit `aria-hidden="true"`. Der verborgene Text hat `user-select: none`, damit er beim Markieren mit der Maus nicht mitkopiert wird. Marken sind nicht fokussierbar und keine Links.

| Platzhalter | Zugänglicher Name | Beleg des Typs |
|---|---|---|
| `[PERSON_n]` | Platzhalter für Person n | §03 |
| `[EMAIL_n]` | Platzhalter für E-Mail-Adresse n | §03 |
| `[PHONE_n]` | Platzhalter für Telefonnummer n | Annahme A7 |
| `[ADDRESS_n]` | Platzhalter für Adresse n | Annahme A7 |
| anderer `[TYP_n]` | Platzhalter {TYP} n | Auffangregel |
| `[REDACTED]` | Geschwärzte Angabe | §03 |

Annahme A7: Ausser `PERSON` und `EMAIL` nennt die Spezifikation keine Platzhaltertypen. Die Namenstabelle wird aus dem Vertrag erzeugt, sobald die Typen feststehen.

### 6.2 Ankündigung

1. Die Statuszeile ist ein Element mit `role="status"` (höflich, `aria-atomic="true"`), das ab dem Öffnen der Komponente leer im DOM steht. Der Zustandswechsel ersetzt nur seinen Textinhalt.
2. Angekündigt wird der Satz der Statuszeile, nie der Text selbst. Beispiel: «Geprüft. 5 Stellen ersetzt, 1 Stelle geschwärzt. Es wurde nichts an das gewählte Modell gesendet.»
3. Fehler verwenden `role="alert"`; die Statuszeile wird dabei geleert, damit nichts doppelt angesagt wird. «Gesperrt» ist in der Vorschau ein erwartbares Ergebnis und bleibt `role="status"`: Der Sperrkasten ist die dauerhafte Statuszeile selbst (dasselbe Element erhält Rahmen und Inhalt), kein neu eingefügtes Element, weil neu eingefügte höfliche Live-Regionen oft nicht angesagt werden.
4. Der Fokus bleibt auf dem Auslöser «Lokale Vorschau». Er wird nicht in das Ergebnis versetzt. Wird die Vorschau geschlossen, kehrt der Fokus auf den Auslöser zurück; «Text bearbeiten» setzt ihn in das Eingabefeld.
5. Während «lädt» trägt die Karte `aria-busy="true"`; der Auslöser ist mit `aria-disabled="true"` gesperrt (nicht mit `disabled`, sonst verliert er den Fokus nach Punkt 4) und nennt den Grund im sichtbaren Text.

### 6.3 Lesereihenfolge und Tastatur

| Thema | Festlegung |
|---|---|
| Lesereihenfolge | Titel, Status, Legende, Original, geprüfter Text, Hinweise, Aktionen; identisch mit der visuellen Reihenfolge bei allen Breiten |
| Gruppen | Jedes Textfeld ist eine Gruppe mit Namen aus seiner Überschrift (`aria-labelledby`); die Legende ist eine Gruppe «Legende» |
| Tabfolge | `summary` «Was bedeuten die Platzhalter?», dann die Aktionen in Dokumentreihenfolge; Textfelder nur bei eigener Bildlaufleiste (`tabindex="0"`, Pfeiltasten scrollen) |
| Tasten | Eingabe und Leertaste auf Schaltflächen und `summary`; Escape schliesst die Vorschau nicht, weil sie kein Dialog ist |
| Fokusring | 3px durchgezogen in `focus`, 3px Abstand; nie abgeschnitten (kein `overflow: hidden` auf der Karte) |
| Zielgrössen | Schaltflächen und `summary` mindestens 48px hoch, 8px Abstand |
| Zoom | 200 Prozent und 320 px Breite ohne horizontalen Bildlauf; keine feste Höhe unterhalb der Grenze aus Regel 5 in Abschnitt 3 |
| Sprache | Die Komponente setzt kein `lang` auf den Nutzertext; Richtung über `dir="auto"` je Absatz |

Offen bleibt die Prüfung mit echten Screenreadern (NVDA, VoiceOver): Die Probe ist nur strukturell geprüft, nicht vorgelesen worden.

## 7. Kontraste

Berechnet nach WCAG 2.x (relative Leuchtdichte, Verhältnis `(L1 + 0.05) / (L2 + 0.05)`), ausgeführt am 15.12.2026:

```text
$ python3 - <<'E'
T={'page':('#F6F5F0','#0D1411'),'surface':('#FFFFFF','#151F1A'),'text':('#101915','#E8F1EC'),'text-muted':('#4A554F','#A5B5AD'),'brand':('#1F4633','#7ECBA8'),'accent-soft':('#DCE9DF','#223B2D'),'line':('#D8DFD9','#34473B'),'field-border':('#767F7A','#8D9E94'),'danger':('#B3271E','#F08A7C'),'focus':('#B3271E','#B4F5DC')}
def L(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a,b):
    a,b=sorted((L(a),L(b)),reverse=True); return (a+0.05)/(b+0.05)
P=[('text','surface',4.5),('text','accent-soft',4.5),('text','page',4.5),('text-muted','surface',4.5),('text-muted','page',4.5),('text-muted','accent-soft',4.5),('danger','surface',4.5),('danger','page',4.5),('danger','accent-soft',4.5),('brand','surface',3),('brand','accent-soft',3),('brand','page',3),('text-muted','surface',3),('field-border','surface',3),('field-border','page',3),('field-border','accent-soft',3),('focus','surface',3),('focus','page',3),('focus','accent-soft',3),('line','surface',3),('accent-soft','surface',3),('focus','danger',3)]
for f,b,m in P:
    r=[cr(T[f][i],T[b][i]) for i in (0,1)]
    print(f"{f:12} on {b:11} min {m:<3} hell {r[0]:5.2f} {'ok ' if r[0]>=m else 'ZU TIEF'} dunkel {r[1]:5.2f} {'ok' if r[1]>=m else 'ZU TIEF'}")
print('Graustufen (relative Leuchtdichte L, hell/dunkel):')
for k in ('surface','accent-soft','brand','text-muted','danger','text'):
    print(f"  {k:11} {L(T[k][0]):.3f} {L(T[k][1]):.3f}")
E
text         on surface     min 4.5 hell 17.92 ok  dunkel 14.66 ok
text         on accent-soft min 4.5 hell 14.31 ok  dunkel 10.53 ok
text         on page        min 4.5 hell 16.42 ok  dunkel 16.20 ok
text-muted   on surface     min 4.5 hell  7.77 ok  dunkel  7.90 ok
text-muted   on page        min 4.5 hell  7.12 ok  dunkel  8.72 ok
text-muted   on accent-soft min 4.5 hell  6.20 ok  dunkel  5.67 ok
danger       on surface     min 4.5 hell  6.51 ok  dunkel  6.95 ok
danger       on page        min 4.5 hell  5.96 ok  dunkel  7.67 ok
danger       on accent-soft min 4.5 hell  5.20 ok  dunkel  4.98 ok
brand        on surface     min 3   hell 10.59 ok  dunkel  8.85 ok
brand        on accent-soft min 3   hell  8.46 ok  dunkel  6.35 ok
brand        on page        min 3   hell  9.71 ok  dunkel  9.77 ok
text-muted   on surface     min 3   hell  7.77 ok  dunkel  7.90 ok
field-border on surface     min 3   hell  4.13 ok  dunkel  6.00 ok
field-border on page        min 3   hell  3.78 ok  dunkel  6.62 ok
field-border on accent-soft min 3   hell  3.30 ok  dunkel  4.30 ok
focus        on surface     min 3   hell  6.51 ok  dunkel 13.71 ok
focus        on page        min 3   hell  5.96 ok  dunkel 15.14 ok
focus        on accent-soft min 3   hell  5.20 ok  dunkel  9.84 ok
line         on surface     min 3   hell  1.36 ZU TIEF dunkel  1.70 ZU TIEF
accent-soft  on surface     min 3   hell  1.25 ZU TIEF dunkel  1.39 ZU TIEF
focus        on danger      min 3   hell  1.00 ZU TIEF dunkel  1.97 ZU TIEF
Graustufen (relative Leuchtdichte L, hell/dunkel):
  surface     1.000 0.012
  accent-soft 0.788 0.037
  brand       0.049 0.500
  text-muted  0.085 0.441
  danger      0.111 0.382
  text        0.009 0.861
```

Verwendung in der Komponente und Folgerungen:

| Farbpaar | Verwendung | Ergebnis |
|---|---|---|
| `text` auf `accent-soft`, `text` auf `surface` | Platzhaltertext in beiden Marken, Fliesstext | erfüllt 4.5:1 |
| `brand` auf `surface` und auf `accent-soft` | Rahmen der Marke «Ersetzt», Rahmen des Ergebnisfelds | erfüllt 3:1 |
| `text` auf `surface` | gestrichelter Rahmen der Marke «Geschwärzt» | erfüllt 3:1 |
| `danger` auf `surface` | Wort «Gesperrt», «Fehler», doppelte Linie | erfüllt 4.5:1 und 3:1 |
| `text-muted` auf `surface` | Zusatzzeilen, Kategorienzeile | erfüllt 4.5:1 |
| `field-border` auf `surface` | Aussenrahmen von Karte und Originalfeld | erfüllt 3:1 |
| `focus` auf `surface`, `page`, `accent-soft` | Fokusring | erfüllt 3:1 |
| `line` auf `surface` | nur Trennlinien der Legende (dekorativ, keine Bediengrenze) | unter 3:1, zulässig, weil nicht informationstragend |
| `accent-soft` auf `surface` | Fläche der Marke «Ersetzt» | unter 3:1; Marke stützt sich deshalb auf den Rahmen |
| `focus` auf `danger` | Fokusring neben einer Linie in `danger` | hell 1.00:1, dunkel 1.97:1 |

Änderungsvorschlag K1 (zum Hausstil-Token, nicht zur Spezifikation): In der hellen Fassung sind `focus` und `danger` derselbe Wert (`#B3271E`). Ein Fokusring direkt an einer `danger`-Linie ist dort nicht unterscheidbar. Regel für diese Komponente: Kein fokussierbares Element trägt selbst einen Rahmen oder eine Fläche in `danger`; Schaltflächen stehen ausserhalb des Sperr- und Fehlerkastens und sind in `brand` umrissen. So grenzt der Ring immer an `surface` (6.51:1 hell, 13.71:1 dunkel). Für das Designsystem insgesamt sollte das Token-Paket prüfen, ob Fehlerfelder einen zweifarbigen Ring brauchen.

Gemessen wurden die Token-Paare, nicht die gerenderte Probe in einem Browser.

## 8. Texte (Deutsch)

Englische Fassungen folgen mit dem Textkatalog (`ux-konzept.md` 4.3 bis 4.5); Schlüssel sind Vorschläge.

| Nr. | Schlüssel | Text |
|---|---|---|
| T1 | `preview.empty` | Noch keine Vorschau. Geben Sie einen Text ein und wählen Sie «Lokale Vorschau». Der Text wird geprüft, aber nicht an das gewählte Modell gesendet. |
| T2 | `preview.loading` | Die lokale Prüfung läuft. Es wird nichts an das gewählte Modell gesendet. |
| T3 | `preview.transformed` | {n} Stellen ersetzt, {m} Stellen geschwärzt. Es wurde nichts an das gewählte Modell gesendet. |
| T4 | `preview.no_hits` | Die lokale Prüfung hat keine Angaben erkannt, die ersetzt oder geschwärzt würden. |
| T5 | `preview.no_hits_limit` | Das heisst nicht, dass der Text keine Personendaten enthält. Die Erkennung ist nicht lückenlos. Prüfen Sie den Text selbst, bevor Sie senden. |
| T6 | `preview.blocked` | Dieser Text würde nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt. Die lokale Prüfung hat erkannt: {Kategorien mit Anzahl}. Mindestens eine dieser Kategorien ist gesperrt. Es wurde nichts an das gewählte Modell gesendet. Entfernen oder verallgemeinern Sie die betroffenen Angaben und starten Sie die Vorschau erneut. |
| T7 | `preview.limit` | Die Erkennung ist nicht lückenlos. Prüfen Sie den Text im Feld «So würde der Text gesendet» selbst, bevor Sie senden. |
| T8 | `preview.blocked_note` | Ein gesperrter Text wird nicht in veränderter Form angezeigt. Die Erkennung ist nicht lückenlos. |
| T9 | `preview.stale` | Sie haben den Text seit der Vorschau geändert. Das frühere Ergebnis wird nicht mehr angezeigt. |
| T10 | `preview.recheck` | Beim Senden wird der Text erneut geprüft. Das Ergebnis kann von dieser Vorschau abweichen. |
| T11 | `preview.placeholders` | Angaben in eckigen Klammern wie [PERSON_1] oder [REDACTED] sind Platzhalter. Das Modell erhält an diesen Stellen nicht den Originalwert. Gleiche Nummer bedeutet gleiche Angabe innerhalb einer Anfrage. |
| T12 | `preview.no_restore` | Die Originalwerte werden nicht gespeichert und nicht wieder eingesetzt. Auch in der Antwort des Modells bleiben die Platzhalter stehen; ersetzen Sie sie bei Bedarf selbst. |
| T13 | `preview.pseudonymized_note` | Auch ein Text mit Platzhaltern kann Rückschlüsse auf Personen zulassen. |
| T14 | Legende | **Ersetzt** durch einen nummerierten Platzhalter, durchgezogener Rahmen: {n} Stellen · **Geschwärzt**, gestrichelter Rahmen: {m} Stellen · **Erkannt nach Kategorie:** {Kategorien mit Anzahl} |
| T15 | Feldtitel | Ihr Text – aus Ihrem Eingabefeld, ohne Markierung · So würde der Text gesendet – Stand dieser Vorschau |

Regeln zu den Texten:

1. Hinweise nennen das Feld beim Namen, nie seine Lage («rechts», «unten»): Lagewörter stimmen nicht bei jeder Breite und helfen Screenreader-Nutzenden nicht (WCAG 1.3.3). T7 ist deshalb für alle Breiten gleich.
2. «Das gewählte Modell» statt «ein Modell»: Die lokale Prüfung kann selbst ein lokales Modell verwenden (Master v0.2 §03); die Aussage betrifft nur das im Webchat bzw. in der Simulation gewählte Modell.
3. Einzahl und Mehrzahl werden ausgeschrieben («1 Stelle», «2 Stellen»), nicht mit Klammerformen.
4. Kein Text verwendet «anonym», «sicher», «geschützt» oder «datenschutzkonform» als Zusage. Geprüft gegen die Liste verbotener Aussagen im Charter, Abschnitt 12; kein Ausrufezeichen, Sie-Form durchgehend.
5. T11 bis T13 entsprechen inhaltlich `chat.placeholders` und `chat.pseudonymized_note` aus `ux-konzept.md` 4.5, im Präsens, weil in der Vorschau noch nichts gesendet wurde.

## 9. Probe und Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Abschnitte der Probe | 1 leer, 2 lädt, 3 transformiert, 4 ohne Treffer, 5 gesperrt, 6 Fehler, 7 veraltet, 8 Graustufen, 9 hell und dunkel mit festen Token-Sätzen |
| Fremdbezüge (`src`, `href`, `url(`, `@import`, `script`, `img`, `link`, `http`) | per Textsuche: keine Fundstelle |
| Zeichen aus den gesperrten Unicode-Bereichen, Eszett, Ausrufezeichen im Text | per Skript: keine |
| HTML-Struktur | mit `html.parser` geprüft: alle Elemente geschlossen, keine doppelten `id`, alle `aria-labelledby` aufgelöst |
| Synthetische Inhalte | Namen «Demo Person», «Test Kundin»; `demo@example.test`; Telefon `044 000 00 00`; IBAN `CH90 0099 9000 0123 4567 8` (MOD-97 nachgerechnet, Rest 1, Clearing-Nummer frei erfunden) |
| Sichtprüfung im Browser bei 1280, 768, 390 px | am 15.12.2026 mit Chrome headless (`--screenshot`, `file://`, Fensterbreite 1280, 768, 390; 390 zusätzlich `--force-dark-mode`): 1280 und 768 zweispaltig, 390 gestapelt, kein horizontaler Bildlauf, Marken brechen nicht, Linienarten in Abschnitt 8 unterscheidbar. Befund: Eine öffnende Klammer vor einer Marke kann am Zeilenende allein stehen («(» / «[EMAIL_1])»); kosmetisch, kein Informationsverlust. Bildschirmfotos nur lokal, nicht im Repository |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Platzhalter-Syntax, Typenliste und Neutralisierung nutzereigener Platzhalter sind nicht im Vertrag festgelegt (A1, A2, A7) | (a) Grammatik aus 2.1 in OpenAPI übernehmen; (b) Server liefert zusätzlich eine Liste der vergebenen Platzhalter ohne Werte | (a) als Mindestlösung, (b) prüfen (Track api): macht die lokale Erkennung überflüssig und schliesst Verwechslungen aus |
| 2 | Markierung der ersetzten Stellen im Original | (a) keine Markierung (dieses Konzept); (b) lokaler Abgleich im Browser anhand der Textstücke zwischen den Platzhaltern, nur bei eindeutiger Zuordnung | (a) für den MVP. (b) erst nach Prüfung durch Track sec und privacy: hebt Rohwerte am Bildschirm hervor und kann bei Normalisierung falsch zuordnen |
| 3 | Im gesperrten Zustand ist nicht erkennbar, welche Kategorie sperrt; unklar, ob `category_counts` dann geliefert wird (A4) | (a) allgemeiner Satz wie T6; (b) Aktion je Kategorie in der Antwort (Erweiterung von §06, Änderungsvorschlag an Track api) | (b), ohne Fundstellen und ohne Werte; bis dahin (a) |
| 4 | Bedeutung und Schlüssel von `category_counts` (Klasse oder Entität, Treffer oder verschiedene Angaben; A5) | – | mit GAP-A01 und GAP-API-05 klären; danach die zwei Zählungen der Legende zusammenführen |
| 5 | Wortlaut der Erkennungsgrenze: hier «nicht lückenlos» (Charter Abschnitt 12), in `ux-konzept.md` 4.5 «nicht vollständig» | – | Änderungsvorschlag: `chat.transformed` auf «nicht lückenlos» angleichen; LEG-01 prüft den Wortlaut |
| 6 | Token `focus` gleich `danger` in der hellen Fassung (K1) | (a) Regel dieser Komponente; (b) zweifarbiger Ring im Designsystem | (a) hier, (b) im Token-Paket entscheiden |
| 7 | Nicht geprüft: Screenreader-Ausgabe, `forced-colors`, Zoom 200 Prozent, Frist für den Abbruch im Zustand «lädt» (A6) | – | in UI-07 als Abnahmeschritte aufnehmen |
| 8 | Statusanzeigen mit Linienart statt Symbol (K2) und Wortlaut «das gewählte Modell» statt «ein Modell» weichen von `ux-konzept.md` 8.2 bzw. RISK-UX-07 und 5.2 ab | (a) Abweichung nur in dieser Komponente; (b) `ux-konzept.md` angleichen | (b): 8.2 um «oder Linienart» ergänzen; Texte, die «nichts an ein Modell» sagen, auf das gewählte Modell eingrenzen |
