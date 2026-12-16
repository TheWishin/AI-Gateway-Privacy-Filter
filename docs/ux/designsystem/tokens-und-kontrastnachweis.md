# Designsystem: Tokens und Kontrastnachweis

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 UX Acceptance; UX-Konzept Abschnitte 8.2, 8.3 (T-UX-17), 11.1; GAP-UX-12; Backlog UI-05

## 1. Zweck und Abgrenzung

Dieses Dokument beschreibt die Token-Datei des Designsystems und weist die Kontraste aller vorgesehenen Farbpaare rechnerisch nach. Es baut auf `docs/ux/ux-konzept.md` auf und legt die dort offenen Werte fest (Abschnitt 11.1, GAP-UX-12).

| Datei | Inhalt | Rolle |
|---|---|---|
| `docs/ux/designsystem/tokens.css` | CSS Custom Properties, hell und dunkel | einzige massgebliche Quelle der Werte |
| `spikes/ui-prototype/components/tokens/contrast_check.py` | Prüfskript, nur Python-Standardbibliothek | Referenzprüfer für T-UX-17, kein Produktcode |
| `spikes/ui-prototype/components/tokens/index.html` | statische Probe mit eingebetteter Kopie der Werte | Sichtprüfung bei 1280 / 768 / 390 px |

Nicht Teil dieses Pakets: Komponentenregeln, Umbruchpunkte, Tastaturabläufe. Die übrigen Komponentenproben betten die Werte selbst ein; sie ändern `tokens.css` nicht.

## 2. Benennungsschema

Form: `--gw-<gruppe>-<rolle>[-<variante>]`

1. Das Präfix `gw` trennt die Token von Variablen einer späteren Komponentenbibliothek in `apps/web`.
2. Farben heissen nach ihrer Aufgabe (`page`, `brand`, `danger`), nie nach dem Farbton. Ein Name wie `green-700` ist nicht zulässig.
3. Eine Fläche und ihr Text bilden ein Paar: `brand` mit `on-brand`, `header` mit `on-header`, `danger` mit `on-danger`. Sie werden immer gemeinsam gesetzt.
4. Komponenten verwenden ausschliesslich Token. Hex-Werte ausserhalb von `tokens.css` sind in `apps/web` ein Lint-Befund (Vorschlag für UI-05).
5. Neue Token entstehen nur mit Kontrastnachweis und einem Eintrag in Abschnitt 5.

| Gruppe | Beispiel | Bedeutung |
|---|---|---|
| `color` | `--gw-color-text-muted` | Farbrolle, wechselt mit dem Farbschema |
| `font` | `--gw-font-sans` | Schriftfamilie (Systemschrift) |
| `text` | `--gw-text-base` | Schriftgrösse in `rem` |
| `leading` | `--gw-leading-ui` | Zeilenhöhe |
| `weight` | `--gw-weight-bold` | Schriftgewicht |
| `space` | `--gw-space-4` | Abstand; die Zahl ist das Vielfache von 4px |
| `radius` | `--gw-radius-control` | Eckenradius |
| `size` | `--gw-size-control-min` | Mindesthöhen, Containerbreite, Zeilenlänge |
| `border` | `--gw-border-control` | Linienstärke |
| `focus` | `--gw-focus-width` | Masse des Fokusrings |
| `motion` | `--gw-motion-fast` | Dauer und Verlauf von Übergängen |

Zuordnung zum Hausstil: `--gw-color-page` entspricht der Rolle `--page` der LeLu-Gestaltungsgrundsätze, die übrigen Farbrollen analog.

## 3. Farbschema und Umschaltung

| Nr. | Regel |
|---|---|
| 1 | Hell ist der Grundzustand (`:root`). |
| 2 | Dunkel gilt bei `prefers-color-scheme: dark`, solange `:root` nicht `data-theme="light"` trägt. |
| 3 | `data-theme="light"` oder `data-theme="dark"` erzwingt ein Schema. Das Attribut wirkt auf `:root` und auf jeden Container, damit Proben beide Schemata nebeneinander zeigen können. |
| 4 | Die dunklen Werte stehen zweimal in der Datei (Medienabfrage und Attribut). Das Prüfskript bricht ab, wenn die beiden Kopien abweichen. |
| 5 | `color-scheme` wird mitgesetzt, damit Bildlaufleisten und Formularelemente des Browsers zum Schema passen. |
| 6 | Annahme: Die Wahl des Schemas wird im MVP nicht im Browser gespeichert (UX-Konzept 6.4, Speicherverbot). Ohne serverseitige Einstellung folgt die Oberfläche dem Betriebssystem. |

## 4. Token-Übersicht

### 4.1 Farben

Die ersten zwölf Rollen stammen aus Charter Abschnitt 12. Die letzten drei stammen aus den LeLu-Gestaltungsgrundsätzen; ohne sie gäbe es auf den Flächen `header` und `danger` kein geprüftes Textpaar (siehe U1 und U3).

| Token | hell | dunkel | Verwendung |
|---|---|---|---|
| `--gw-color-page` | #F6F5F0 | #0D1411 | Seitenhintergrund |
| `--gw-color-surface` | #FFFFFF | #151F1A | Karten, Dialoge, Felder |
| `--gw-color-text` | #101915 | #E8F1EC | Lauftext, Titel, Feldinhalt |
| `--gw-color-text-muted` | #4A554F | #A5B5AD | Hilfetexte, Metadaten |
| `--gw-color-brand` | #1F4633 | #7ECBA8 | Hauptaktion, Links, aktiver Zustand |
| `--gw-color-on-brand` | #FFFFFF | #0D1411 | Text auf `brand` |
| `--gw-color-header` | #12271D | #0A120F | Seitenkopf und Fuss |
| `--gw-color-accent-soft` | #DCE9DF | #223B2D | Hervorhebung, nie als einziges Merkmal |
| `--gw-color-line` | #D8DFD9 | #34473B | dekorative Trennlinie |
| `--gw-color-field-border` | #767F7A | #8D9E94 | Rand von Feldern und Auswahlelementen |
| `--gw-color-danger` | #B3271E | #F08A7C | Fehlertext, Fehlerrand, heikle Aktion |
| `--gw-color-focus` | #B3271E | #B4F5DC | Fokusring auf `page`, `surface`, `accent-soft` |
| `--gw-color-on-header` | #E8F1EC | #E8F1EC | Text auf `header` |
| `--gw-color-on-danger` | #FFFFFF | #0D1411 | Text auf `danger` |
| `--gw-color-focus-on-header` | #B4F5DC | #B4F5DC | Fokusring auf `header` |

### 4.2 Schrift, Abstände, Form, Bewegung

| Gruppe | Token und Werte |
|---|---|
| Schrift | `--gw-font-sans`: `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`; `--gw-font-mono`: Systemschrift mit fester Breite für Request-IDs und Schlüssel |
| Grössen | `sm` 14px, `base` 16px, `read` 17px, `lead` 20px, `h3` 24px, `h2` 32px, `h1` 48px; alle in `rem` |
| Zeilenhöhe | `tight` 1.2 (Titel), `ui` 1.5 (Bedienung), `read` 1.7 (Lesetext) |
| Gewicht | `regular` 400, `medium` 600, `bold` 700 |
| Abstände | `--gw-space-1` 4px, `-2` 8px, `-3` 12px, `-4` 16px, `-5` 20px, `-6` 24px, `-8` 32px, `-12` 48px, `-16` 64px, `-24` 96px |
| Radien | `--gw-radius-control` 10px, `--gw-radius-card` 20px |
| Höhen | `--gw-size-control-min` 48px (Schaltflächen, Felder), `--gw-size-control-compact-min` 44px (kleine Verwaltungsaktionen) |
| Breiten | `--gw-size-container-max` 1200px, `--gw-size-measure` 70ch |
| Linien | `--gw-border-hairline` 1px (dekorativ), `--gw-border-control` 2px (Feldrand, umrissene Schaltfläche) |
| Fokus | `--gw-focus-width` 3px, `--gw-focus-offset` 3px, durchgezogene Linie |
| Bewegung | `--gw-motion-fast` 120 ms, `--gw-motion-base` 160 ms, `--gw-motion-slow` 200 ms; bei `prefers-reduced-motion: reduce` alle 0.01 ms |

Die Datei enthält kein `@import`, kein `@font-face` und kein `url()`. Das Prüfskript meldet jedes dieser Konstrukte als Fehler (Master v0.2 §07: keine externen Fonts).

Hinweis zur Bewegung: `tokens.css` verkürzt nur die Dauern. Die abschliessende Regel, die Scrollen auf `auto` stellt und Animationen stoppt, gehört in das Grundstylesheet der Anwendung; die Probe zeigt sie.

## 5. Erlaubte Paarungen

Massstab: 4.5:1 für Text (WCAG 2.2, 1.4.3), 3:1 für notwendige Grenzen und den Fokusring (1.4.11). 2.4.7 verlangt nur einen sichtbaren Fokus; die 3:1 für den Ring folgen aus 1.4.11 und dem Hausstil. Der Rechenweg in Abschnitt 7 entspricht der Definition «relative luminance» im Glossar von WCAG 2.2 (https://www.w3.org/TR/WCAG22/, abgerufen 15.12.2026). Verhältnisse sind auf zwei Stellen abgerundet, damit ein Wert knapp unter der Schwelle nie als erfüllt erscheint.

| Vordergrund | erlaubt auf | Mindestwert | kleinster gemessener Wert |
|---|---|---|---|
| `text` | `page`, `surface`, `accent-soft` | 4.5:1 | 10.52 (dunkel, `accent-soft`) |
| `text-muted` | `page`, `surface`, `accent-soft` | 4.5:1 | 5.66 (dunkel, `accent-soft`) |
| `brand` als Text oder Rand | `page`, `surface`, `accent-soft` | 4.5:1 | 6.34 (dunkel, `accent-soft`) |
| `on-brand` | nur `brand` | 4.5:1 | 9.77 (dunkel) |
| `danger` als Text oder Rand | `page`, `surface` | 4.5:1 | 5.96 (hell, `page`) |
| `on-danger` | nur `danger` | 4.5:1 | 6.51 (hell) |
| `on-header` | nur `header` | 4.5:1 | 13.66 (hell) |
| `focus` | `page`, `surface`, `accent-soft` | 3:1 | 5.19 (hell, `accent-soft`) |
| `focus-on-header` | nur `header` | 3:1 | 12.77 (hell) |
| `field-border` | `page`, `surface`, `accent-soft` | 3:1 | 3.29 (hell, `accent-soft`) |
| `line` | überall, nur als Dekoration | keiner | 1.08 (hell, `accent-soft`) |

Jede hier nicht genannte Kombination gilt als nicht freigegeben. Das Skript erzwingt die Tabelle: Fällt eine freigegebene Paarung unter ihren Mindestwert, endet es mit Rückgabewert 1.

## 6. Unterschreitungen und Verwendungsregeln

Die Werte des Charters bleiben unverändert. Jede Unterschreitung ist als Regel (R) gelöst oder als Änderungsvorschlag (Ä) gemeldet.

| Nr. | Befund | Messwert | Folge |
|---|---|---|---|
| U1 | `focus` (hell) auf `header` | 2.41, verlangt 3:1 | R: Im Kopf und Fuss gilt `focus-on-header` (12.77 hell, 15.39 dunkel). |
| U2 | `line` auf `page`, `surface`, `accent-soft`, beide Schemata; im dunklen Schema auch auf `header` | 1.08 bis 1.90 | R: `line` ist Dekoration. Wo eine Grenze nötig ist, um ein Bedienelement oder einen Zustand zu erkennen, gilt `field-border` oder `brand`. |
| U3 | `text`, `text-muted`, `brand`, `danger` (hell) auf `header` | 1.13 bis 2.41 | R: Auf `header` steht ausschliesslich `on-header`. Fehlermeldungen erscheinen nicht im Kopf, sondern im Inhaltsbereich. |
| U4 | `on-brand` auf `page`, `surface`, `accent-soft`, `header` | 1.00 bis 1.53 (hell auf `header` 15.74) | R: `on-brand` steht nur auf `brand`. Der hohe Wert auf `header` im hellen Schema ist kein Freibrief; im dunklen Schema fällt dieselbe Paarung auf 1.01. |
| U5 | `focus` gegen die Farbe des fokussierten Elements: `brand` 1.62 / 1.54, `danger` 1.00 / 1.97, `field-border` 1.57 / 2.28 | unter 3:1 | R: Der Ring liegt immer 3px ausserhalb des Elements und grenzt damit beidseitig an die Fläche, nicht an das Element. `outline-offset` 0 oder negativ ist nicht zulässig. Elemente, die den Ring abschneiden (`overflow: hidden`), erhalten genügend Innenabstand. |
| U6 | `focus` und `danger` sind im hellen Schema dieselbe Farbe (#B3271E) | 1.00 | R: Ein Fehlerzustand zeigt immer Text am Feld. Der Fokusring unterscheidet sich durch 3px Abstand und 3px Breite vom 2px-Fehlerrand. Ä1 siehe unten. |
| U7 | `surface` gegen `page` | 1.09 / 1.10 | R: Die Füllung allein macht eine Karte nicht erkennbar. Gruppierung entsteht durch Titel und Abstand. Dialoge und Menüs über Inhalt erhalten zusätzlich einen Rand in `field-border`. |
| U8 | `accent-soft` gegen `surface` und `page` | 1.14 bis 1.53 | R: Auswahl, aktive Zeile und Hervorhebung im Text-Vergleich tragen immer ein zweites Merkmal: Wort, Präfix, Unterstreichung oder Rand in `brand`. |
| U9 | `header` gegen `page` im dunklen Schema (#0A120F / #0D1411) | 1.01 | R: Der Kopf wird im dunklen Schema über Position, Abstand und Inhalt erkannt, nicht über die Fläche. Eine Trennlinie in `line` ist zulässig, zählt aber nicht als Grenze. |
| U10 | `danger` auf `accent-soft` | 5.19 / 4.98 | Erfüllt, Reserve im dunklen Schema 0.48. Nicht freigegeben, solange keine Komponente die Paarung braucht. |
| U11 | `field-border` auf `accent-soft` (hell) | 3.29 | Erfüllt, Reserve 0.29. Der Rand darf dort nicht halbtransparent oder dünner als 1px sein. |

**Ä1 (Änderungsvorschlag, nicht umgesetzt):** Im hellen Schema ein eigener Fokuswert, der sich von `danger` unterscheidet, zum Beispiel `brand` #1F4633 (10.59 auf `surface`, 9.70 auf `page`, 8.45 auf `accent-soft`). Begründung: Ein roter Ring um ein fehlerfreies Feld kann als Fehler gelesen werden. Das betrifft den Hausstil insgesamt und braucht den Entscheid des Owners LeLu KLG.

**Ä2 (Änderungsvorschlag an das UX-Konzept):** Abschnitt 11.1 nennt 44px Mindesthöhe. Charter Abschnitt 12 verlangt 48px für Schaltflächen und Felder. `tokens.css` setzt 48px und führt 44px nur für kleine Verwaltungsaktionen. Das UX-Konzept ist beim nächsten Stand anzugleichen.

## 7. Prüfskript

Rechenweg nach WCAG 2.x: Jeder sRGB-Kanal wird linearisiert (`c / 12.92` bis 0.04045, sonst `((c + 0.055) / 1.055) ^ 2.4`), die relative Leuchtdichte ist `0.2126 R + 0.7152 G + 0.0722 B`, das Verhältnis `(L1 + 0.05) / (L2 + 0.05)` mit der helleren Farbe als `L1`.

| Nr. | Prüfung | Fehlerfall |
|---|---|---|
| 1 | Farbwerte in `tokens.css` stimmen mit der Charter-Tabelle überein, je Schema | Rückgabewert 1 |
| 2 | Die beiden dunklen Kopien sind identisch | Rückgabewert 1 |
| 3 | Kein `@import`, `@font-face`, `url()` | Rückgabewert 1 |
| 4 | Selbsttest der Formel: Schwarz auf Weiss 21:1, Weiss auf Weiss 1:1, #777777 auf Weiss 4.47 | Abbruch |
| 5 | Alle 21 freigegebenen Paarungen aus Abschnitt 5 erreichen ihren Mindestwert, hell und dunkel (`brand` als Rand ist durch die 4.5:1-Zeilen abgedeckt) | Rückgabewert 1 |
| 6 | Mit `--probe`: eingebettete Werte der Probe gleichen `tokens.css`; jede Zahl und jedes Urteil der Kontrasttabellen sowie die beiden Kontrastangaben jedes Farbfelds gleichen der Rechnung; jedes Farbfeld ist vorhanden | Rückgabewert 1 |

Ausgeführt im Wurzelverzeichnis des Repositorys mit Python 3.13.18, ohne Fremdpakete. Rückgabewert 0. Gegenprobe: Ein absichtlich falscher Farbfeldwert (16.42 statt 16.41) in einer Kopie der Probe führt zu «1 error(s) -> NOT OK».

```
python3 -B spikes/ui-prototype/components/tokens/contrast_check.py --probe spikes/ui-prototype/components/tokens/index.html
```

Vollständige Ausgabe:

```
Gateway AI token contrast check (WCAG 2.x relative luminance)
Source: tokens.css
Tokens: 15 light, 15 dark, 0 deviation(s) from the charter table

Matrix light (ratio verdict; threshold per row)
foreground      min  page          surface       accent-soft   header
---------------------------------------------------------------------
text            4.5  16.41 pass    17.91 pass    14.30 pass     1.13 FAIL
text-muted      4.5   7.11 pass     7.76 pass     6.20 pass     2.02 FAIL
brand           4.5   9.70 pass    10.59 pass     8.45 pass     1.48 FAIL
on-brand        4.5   1.09 FAIL     1.00 FAIL     1.25 FAIL    15.74 pass
danger          4.5   5.96 pass     6.51 pass     5.19 pass     2.41 FAIL
focus           3.0   5.96 pass     6.51 pass     5.19 pass     2.41 FAIL
field-border    3.0   3.78 pass     4.12 pass     3.29 pass     3.81 pass
line            3.0   1.24 FAIL     1.35 FAIL     1.08 FAIL    11.60 pass

Matrix dark (ratio verdict; threshold per row)
foreground      min  page          surface       accent-soft   header
---------------------------------------------------------------------
text            4.5  16.19 pass    14.66 pass    10.52 pass    16.47 pass
text-muted      4.5   8.72 pass     7.89 pass     5.66 pass     8.86 pass
brand           4.5   9.77 pass     8.84 pass     6.34 pass     9.93 pass
on-brand        4.5   1.00 FAIL     1.10 FAIL     1.53 FAIL     1.01 FAIL
danger          4.5   7.67 pass     6.94 pass     4.98 pass     7.80 pass
focus           3.0  15.13 pass    13.70 pass     9.83 pass    15.39 pass
field-border    3.0   6.62 pass     5.99 pass     4.30 pass     6.73 pass
line            3.0   1.87 FAIL     1.69 FAIL     1.21 FAIL     1.90 FAIL

Approved pairings (enforced)
foreground       background      min  light         dark
--------------------------------------------------------
text             page            4.5  16.41 pass    16.19 pass
text             surface         4.5  17.91 pass    14.66 pass
text             accent-soft     4.5  14.30 pass    10.52 pass
text-muted       page            4.5   7.11 pass     8.72 pass
text-muted       surface         4.5   7.76 pass     7.89 pass
text-muted       accent-soft     4.5   6.20 pass     5.66 pass
brand            page            4.5   9.70 pass     9.77 pass
brand            surface         4.5  10.59 pass     8.84 pass
brand            accent-soft     4.5   8.45 pass     6.34 pass
on-brand         brand           4.5  10.59 pass     9.77 pass
danger           page            4.5   5.96 pass     7.67 pass
danger           surface         4.5   6.51 pass     6.94 pass
on-danger        danger          4.5   6.51 pass     7.67 pass
on-header        header          4.5  13.66 pass    16.47 pass
focus            page            3.0   5.96 pass    15.13 pass
focus            surface         3.0   6.51 pass    13.70 pass
focus            accent-soft     3.0   5.19 pass     9.83 pass
focus-on-header  header          3.0  12.77 pass    15.39 pass
field-border     page            3.0   3.78 pass     6.62 pass
field-border     surface         3.0   4.12 pass     5.99 pass
field-border     accent-soft     3.0   3.29 pass     4.30 pass

Further pairs (information only)
foreground       background      min  light         dark
--------------------------------------------------------
danger           accent-soft     4.5   5.19 pass     4.98 pass
focus            brand           3.0   1.62 FAIL     1.54 FAIL
focus            danger          3.0   1.00 FAIL     1.97 FAIL
focus            field-border    3.0   1.57 FAIL     2.28 FAIL
focus-on-header  brand           3.0   8.59 pass     1.54 FAIL
surface          page            3.0   1.09 FAIL     1.10 FAIL
accent-soft      surface         3.0   1.25 FAIL     1.39 FAIL
accent-soft      page            3.0   1.14 FAIL     1.53 FAIL
line             header          3.0  11.60 pass     1.90 FAIL

Probe index.html: 74 contrast rows and 30 swatches (with ratios) checked, 0 problem(s)

Result: 21 approved pairings x 2 themes, 0 failure(s), 0 error(s) -> OK
```

Lesehilfe: `pass` heisst Mindestwert erreicht, `FAIL` heisst nicht erreicht. `FAIL` in der Matrix ist kein Fehler des Skripts, sondern der Grund für die Regeln U1 bis U4. Erzwungen wird nur der Block «Approved pairings».

## 8. Token-Probe

`spikes/ui-prototype/components/tokens/index.html` ist eine einzelne Datei ohne Skript und ohne externe Ressourcen.

| Inhalt | Umsetzung |
|---|---|
| Farbfelder | je Schema 15 Felder mit Rollenname, Token-Name, Hex-Wert und Kontrast zu `page` und `surface` als Text |
| Kontrasttabelle | 8 Vordergründe auf 4 Flächen je Schema, Zahl und Urteil «erfüllt» oder «nicht erfüllt» als Text; dazu fünf Paarungen ausserhalb der vier Flächen (vier freigegebene, `danger` auf `accent-soft` als «nicht freigegeben» gekennzeichnet) |
| Beide Schemata | nebeneinander über `data-theme` am Abschnitt, unabhängig von der Einstellung des Geräts |
| Fokus | Schaltflächen, Feld mit dauerhafter Beschriftung und ein Verweis im Kopf zum Durchgehen mit der Tabulatortaste |
| Schrift, Abstände, Radien, Höhen, Bewegung | je eine Liste mit Token-Name und Wert |

Geprüft durch das Skript: 74 Kontrastangaben und 30 Farbfelder samt ihren 60 Kontrastangaben, 0 Abweichungen. Nicht geprüft: die Darstellung in Browsern. Die Sichtprüfung bei 1280 / 768 / 390 px, hell und dunkel, steht aus (kein Browser in der Arbeitsumgebung).

## 9. Übernahme in apps/web

1. `tokens.css` wird nach dem Phasentor unverändert übernommen und als erstes Stylesheet geladen.
2. `contrast_check.py` wird zu T-UX-17: Aufruf in der CI als Merge-Gate, Eingabe ist die übernommene Datei.
3. Die Liste der freigegebenen Paarungen (Abschnitt 5) wird bei jeder neuen Komponente geprüft; eine neue Paarung braucht eine Zeile im Skript.
4. Die Probe bleibt unter `spikes/` und wird nicht ausgeliefert.

## 10. Desktop-Look (D1-15)

Die Admin-Konsole folgt seit D1-15 den Konventionen von macOS und Windows statt den Website-Regeln dieses Dokuments. Die 48-px-Bedienelemente, die Radien 10/20 px, die beige Seitenfläche und die grünen Markenflächen gelten für die Konsole nicht. Die Markenfarbe `--gw-color-brand` (#1F4633) erscheint nur noch im kleinen quadratischen App-Zeichen.

**Auswahl des Looks.** `apps/web/src/look.ts` setzt vor dem ersten Rendern `data-look` am Wurzelelement: `mac` auf Apple-Plattformen (macOS, iPadOS, iOS), sonst `windows`. Erkennung über `navigator.userAgentData.platform`, ersatzweise `navigator.platform` und `userAgent`. `?look=mac` oder `?look=windows` übersteuert die Erkennung und wird im localStorage-Schlüssel `gw-look` gemerkt, `?look=auto` löscht ihn. Gespeichert wird nur der Name des Looks, nie Inhalt. Das ist eine Darstellungseinstellung und ändert die Annahme in Abschnitt 3, Regel 6 nicht: Hell oder dunkel folgt weiterhin dem Betriebssystem (`prefers-color-scheme`, Übersteuerung mit `data-theme`).

**Masse.** Schrift 13/11/15/13 px (macOS: Text, klein, Titel, Abschnitt) und 14/12/20/14 px (Windows), Gewichte 400 und 600, Systemschriften ohne Webfont. Bedienelemente 28 px (macOS) und 32 px (Windows) hoch, Zeilen 32 und 36 px, Radien 6/10 px (macOS) und 4/8 px (Windows). Jedes Ziel ist mindestens 24 px gross (WCAG 2.2, 2.5.8); die Konsole verwendet bewusst die Desktop-Grössen statt der 48-px-Regel der Website. Schatten nur auf Dialogen und dem Anmeldefenster, nicht auf Inhalt.

**Aufbau.** Werkzeugleiste mit dem Seitentitel links (die einzige Überschrift erster Ebene) und den Aktionen der Seite rechts, zum Beispiel «Verlauf leeren», «Schlüssel erstellen», «Als neue Version speichern» oder der Filter des Protokolls. Unten in der Seitenleiste stehen «Über Gateway AI» und «Abmelden», Anmeldung und Rollen stehen in der Statusleiste. Inhalte sind gruppierte Einstellungen: Bezeichnung links, Bedienelement rechts, Haarlinien zwischen den Zeilen, höchstens eine kurze Zusatzzeile. Längere Erklärungen stehen hinter «Details anzeigen». Ausnahme: «Speichern» je Anbieter bleibt in der Gruppe des Anbieters, weil die Seite mehrere unabhängige Formulare hat und eine Schaltfläche in der Werkzeugleiste nicht eindeutig wäre. Aus demselben Grund steht «Schlüssel erstellen» nur bei genau einem Servicekonto in der Werkzeugleiste.

**Hersteller.** Das Anmeldefenster zeigt am unteren Rand klein und zentriert die Zeile «Gateway AI von LeLu KLG · lelu.one · Impressum · Datenschutz» (Sekundärtext, Links in `accent-text`); in schmalen Fenstern steht der Hersteller auf einer eigenen Zeile über den Links. In der Konsole öffnet «Über Gateway AI» unten in der Seitenleiste einen kleinen Dialog mit App-Zeichen, derselben Herstellerzeile und denselben Links; der Fokus beginnt auf «Schliessen». Die Links führen auf https://lelu.one/, https://lelu.one/impressum und https://lelu.one/datenschutz. Sie öffnen ein neues Fenster ohne Opener und ohne Referrer (`target="_blank"`, `rel="noopener noreferrer"`, `referrerpolicy="no-referrer"`) und tragen nie Werte aus Sitzung, Adresszeile oder Eingaben. Von lelu.one lädt die Konsole nichts, weder Symbole noch Schriften noch Bilder; die Content-Security-Policy bleibt unverändert. Die Produktseite /gateway-ai ist noch nicht öffentlich und deshalb nicht verlinkt.

**Dialoge.** macOS: Blatt (Sheet) direkt unter der Werkzeugleiste, Abdunklung 8 % (hell) und 24 % (dunkel). Windows: zentrierter Dialog mit Fussleiste wie ContentDialog, Abdunklung 30 % (hell) und 50 % (dunkel). Nach dem Schliessen kehrt der Fokus zum auslösenden Element zurück, ersatzweise zum Hauptbereich.

**Fokus.** macOS: 3-px-Ring in der Akzentfarbe. Windows: doppelter Ring, aussen 2 px (#000000 hell, #FFFFFF dunkel), innen 1 px in der Gegenfarbe; Schaltflächen behalten den inneren Ring. Textfelder unter Windows zeigen den Fokus wie WinUI mit einer 2-px-Unterkante in der Akzentfarbe statt des Doppelrings. Dazu tragen sie einen transparenten 2-px-Umriss, der im Modus «Erzwungene Farben» (Kontrastdesigns) in der Systemfarbe sichtbar wird.

**Status.** Status steht als Wort hinter einem 8-px-Punkt (Zeile «Entscheidung» mit «Geschwärzt»). Grün, Orange und Rot erscheinen nur als Punkt, Symbol oder Text. Unter Windows haben die Infoleisten wie die InfoBar einen hellen beziehungsweise gedämpften Hintergrund je Schweregrad. Unter macOS sind Infoleisten und Demo-Leiste neutral (Fläche `group` mit Haarlinie), den Schweregrad trägt das farbige Symbol. Die macOS-Werte für `info-fill`, `success-fill`, `warning-fill`, `danger-surface` und die zugehörigen Rahmen sind deshalb entfernt.

**Messung.** Gemessen am gebauten Frontend in Chromium: Die Werte stammen aus den berechneten Token des Wurzelelements je Look und Schema, nicht aus dem Quelltext. Alle Farben sind deckend; nur die Abdunklung hinter Dialogen (`--gw-color-backdrop`) ist halbtransparent und trägt keinen Text. Kein Paar liegt unter dem Soll.

| Verwendung | Vordergrund auf Hintergrund (Token `--gw-color-…`) | Soll | macOS hell | macOS dunkel | Windows hell | Windows dunkel |
|---|---|---|---|---|---|---|
| Text | `text` auf `window` | 4,5:1 | 14,25 | 15,31 | 15,52 | 16,29 |
| Text | `text` auf `sidebar` | 4,5:1 | 13,74 | 15,31 | 15,52 | 16,29 |
| Text (Seitenleiste Hover) | `text` auf `nav-hover` | 4,5:1 | 12,27 | 12,47 | 14,32 | 13,77 |
| Text | `text` auf `toolbar` | 4,5:1 | 16,83 | 13,54 | 16,36 | 14,94 |
| Text | `text` auf `content` | 4,5:1 | 16,83 | 13,54 | 16,36 | 14,94 |
| Text (auch Infoleisten macOS) | `text` auf `group` | 4,5:1 | 15,46 | 12,12 | 17,22 | 14,16 |
| Text | `text` auf `control` | 4,5:1 | 16,83 | 7,41 | 16,65 | 13,77 |
| Text | `text` auf `field` | 4,5:1 | 16,83 | 15,14 | 17,22 | 13,77 |
| Text | `text` auf `row-hover` | 4,5:1 | 15,08 | 13,18 | 15,80 | 12,82 |
| Text (Platzhalter) | `text` auf `token` | 4,5:1 | 13,78 | 10,42 | 14,45 | 11,37 |
| Text (Platzhalter) | `text` auf `token-redacted` | 4,5:1 | 11,85 | 8,38 | 11,85 | 9,15 |
| Text (Infoleiste) | `text` auf `info-fill` | 4,5:1 | entfällt | entfällt | 15,94 | 14,16 |
| Text (Demo-Leiste) | `text` auf `warning-fill` | 4,5:1 | entfällt | entfällt | 15,65 | 11,92 |
| Text (Infoleiste) | `text` auf `success-fill` | 4,5:1 | entfällt | entfällt | 15,06 | 11,31 |
| Text (Fehlerleiste) | `text` auf `danger-surface` | 4,5:1 | entfällt | entfällt | 14,59 | 13,43 |
| Sekundärtext | `text-secondary` auf `window` | 4,5:1 | 5,07 | 5,81 | 5,93 | 10,46 |
| Sekundärtext | `text-secondary` auf `sidebar` | 4,5:1 | 4,89 | 5,81 | 5,93 | 10,46 |
| Sekundärtext (Werkzeugleiste) | `text-secondary` auf `toolbar` | 4,5:1 | 5,99 | 5,13 | 6,25 | 9,59 |
| Sekundärtext | `text-secondary` auf `content` | 4,5:1 | 5,99 | 5,13 | 6,25 | 9,59 |
| Sekundärtext | `text-secondary` auf `group` | 4,5:1 | 5,50 | 4,60 | 6,58 | 9,09 |
| Sekundärtext (Zeile Hover) | `text-secondary` auf `row-hover` | 4,5:1 | 5,37 | 5,00 | 6,04 | 8,23 |
| Sekundärtext | `text-secondary` auf `info-fill` | 4,5:1 | entfällt | entfällt | 6,09 | 9,09 |
| Sekundärtext | `text-secondary` auf `danger-surface` | 4,5:1 | entfällt | entfällt | 5,58 | 8,62 |
| Link | `accent-text` auf `content` | 4,5:1 | 5,57 | 5,21 | 5,99 | 8,30 |
| Link (auch Infoleisten macOS) | `accent-text` auf `group` | 4,5:1 | 5,11 | 4,66 | 6,31 | 7,87 |
| Link (Fusszeile Anmeldefenster) | `accent-text` auf `window` | 4,5:1 | 4,71 | 5,89 | 5,68 | 9,06 |
| Link (Infoleiste) | `accent-text` auf `info-fill` | 4,5:1 | entfällt | entfällt | 5,84 | 7,87 |
| Link (Infoleiste) | `accent-text` auf `success-fill` | 4,5:1 | entfällt | entfällt | 5,52 | 6,29 |
| Link (Infoleiste) | `accent-text` auf `warning-fill` | 4,5:1 | entfällt | entfällt | 5,73 | 6,63 |
| Link (Fehlerleiste) | `accent-text` auf `danger-surface` | 4,5:1 | entfällt | entfällt | 5,34 | 7,46 |
| Primärschaltfläche | `on-accent` auf `accent-fill` | 4,5:1 | 5,57 | 4,70 | 6,31 | 11,67 |
| Primärschaltfläche (Hover) | `on-accent` auf `accent-fill-hover` | 4,5:1 | 6,64 | 5,31 | 5,22 | 9,54 |
| Auswahl Seitenleiste | `on-nav-selected` auf `nav-selected` | 4,5:1 | 5,57 | 4,70 | 14,32 | 13,77 |
| Bestätigung Widerrufen | `on-danger-fill` auf `danger-fill` | 4,5:1 | 5,38 | 5,38 | 5,66 | 5,66 |
| Text Gesperrt | `danger` auf `content` | 4,5:1 | 5,38 | 5,23 | 5,38 | 7,36 |
| Text Gesperrt | `danger` auf `group` | 4,5:1 | 4,94 | 4,68 | 5,66 | 6,97 |
| Text Gesperrt (Zeile Hover) | `danger` auf `row-hover` | 4,5:1 | 4,83 | 5,09 | 5,19 | 6,32 |
| Text Widerrufen | `danger-on-control` auf `control` | 4,5:1 | 5,38 | 5,26 | 5,47 | 6,78 |
| Text Widerrufen (Hover) | `danger-on-control` auf `control-hover` | 4,5:1 | 5,16 | 4,72 | 5,24 | 6,32 |
| Fehlertext | `danger` auf `danger-surface` | 4,5:1 | entfällt | entfällt | 4,79 | 6,61 |
| Statuspunkt, Symbol | `success` auf `group` | 3,0:1 | 4,90 | 6,53 | 5,44 | 6,98 |
| Statuspunkt, Symbol Demo-Leiste macOS | `warning` auf `group` | 3,0:1 | 4,77 | 6,42 | 5,25 | 10,73 |
| Statuspunkt, Symbol | `danger` auf `group` | 3,0:1 | 4,94 | 4,68 | 5,66 | 6,97 |
| Symbol Infoleiste macOS | `accent` auf `group` | 3,0:1 | 5,11 | 3,62 | 6,31 | 7,87 |
| Statuspunkt (Zeile Hover) | `success` auf `row-hover` | 3,0:1 | 4,78 | 7,10 | 4,99 | 6,32 |
| Statuspunkt (Zeile Hover) | `warning` auf `row-hover` | 3,0:1 | 4,66 | 6,98 | 4,82 | 9,71 |
| Symbol Anmeldehinweis | `success` auf `content` | 3,0:1 | 5,33 | 7,29 | 5,17 | 7,36 |
| Symbol Anmeldehinweis | `warning` auf `content` | 3,0:1 | 5,20 | 7,17 | 4,99 | 11,32 |
| Symbol Demo-Leiste | `warning` auf `warning-fill` | 3,0:1 | entfällt | entfällt | 4,77 | 9,03 |
| Symbol Infoleiste | `accent` auf `info-fill` | 3,0:1 | entfällt | entfällt | 5,84 | 7,87 |
| Symbol Infoleiste | `success` auf `success-fill` | 3,0:1 | entfällt | entfällt | 4,76 | 5,57 |
| Symbol Fehlerleiste | `danger` auf `danger-surface` | 3,0:1 | entfällt | entfällt | 4,79 | 6,61 |
| Feldgrenze | `field-border-bottom` auf `field` | 3,0:1 | 3,44 | 5,06 | 3,64 | 4,89 |
| Feldgrenze | `field-border-bottom` auf `group` | 3,0:1 | 3,16 | 4,05 | 3,64 | 5,03 |
| Fokus Feld (Unterkante) | `accent` auf `field` | 3,0:1 | entfällt | entfällt | 6,31 | 7,66 |
| Fokusrahmen | `focus` auf `content` | 3,0:1 | 5,57 | 4,04 | 19,95 | 14,94 |
| Fokusrahmen | `focus` auf `group` | 3,0:1 | 5,11 | 3,62 | 21,00 | 14,16 |
| Fokusrahmen | `focus` auf `window` | 3,0:1 | 4,71 | 4,57 | 18,93 | 16,29 |
| Fokusrahmen | `focus` auf `sidebar` | 3,0:1 | 4,54 | 4,57 | 18,93 | 16,29 |
| Fokusrahmen | `focus` auf `toolbar` | 3,0:1 | 5,57 | 4,04 | 19,95 | 14,94 |
| Fokusring aussen gegen innen | `focus` auf `focus-inner` | 3,0:1 | entfällt | entfällt | 21,00 | 21,00 |
| Auswahlmarke | `nav-indicator` auf `nav-selected` | 3,0:1 | entfällt | entfällt | 5,24 | 7,66 |
| Grenze Primärschaltfläche | `accent-fill` auf `content` | 3,0:1 | 5,57 | 3,14 | 5,99 | 8,30 |

Bemerkungen:

1. «entfällt»: Das Paar kommt in diesem Look nicht vor. Infoleisten und Demo-Leiste liegen unter macOS auf `group`, dafür gelten die Zeilen mit `group`. macOS hat keine Auswahlmarke neben dem Navigationseintrag (die Auswahl ist eine gefüllte Zeile mit weisser Schrift), daher ist `nav-indicator` dort transparent. Textfelder zeigen den Fokus unter macOS mit dem Fokusring (Zeilen «Fokusrahmen»); Unterkante und Doppelring gibt es nur unter Windows.
2. Rahmen von Sekundärschaltflächen und Gruppenkästen erreichen 3:1 nicht (zum Beispiel Windows hell #E5E5E5 auf #FBFBFB). Das entspricht den Systemvorlagen. Schaltflächen sind durch ihre Beschriftung erkennbar, Gruppen durch Titel und Inhalt; WCAG 1.4.11 verlangt die Kontur deshalb nicht. Eingabefelder haben eine Grenze mit mindestens 3:1 (`field-border-bottom`).
3. Deaktivierte Bedienelemente (`text-disabled`) sind nach WCAG 1.4.3 ausgenommen; der Grund steht immer als Text daneben.
4. Unter macOS dunkel hat die Schrift von «Widerrufen» ein eigenes Token `--gw-color-danger-on-control` (#FFC2BD), weil das Rot #FF6961 auf der hellgrauen Schaltfläche 4,5:1 nicht erreicht.
5. Unter macOS dunkel ist `row-hover` #2A2A2A statt #333333. Mit #333333 erreichten Sekundärtext (4,40:1) und das Rot von «Gesperrt» (4,48:1) in der Zeile unter dem Mauszeiger 4,5:1 nicht.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Fokusfarbe im hellen Schema gleicht `danger` (U6, Ä1) | (a) belassen, Regel U6; (b) eigener Wert, zum Beispiel `brand` | (a) für die Konzeptionsphase; (b) dem Owner LeLu KLG vorlegen |
| 2 | Freigabe der Hausstil-Werte im öffentlichen Repository (UX-Konzept Abschnitt 15, Punkt 10) | (a) bestätigt durch Charter Abschnitt 12; (b) Werte auslagern | (a) vom Owner ausdrücklich bestätigen lassen; die Werte stehen mit diesem Paket im Repository |
| 3 | Mindesthöhe 44px im UX-Konzept gegen 48px im Charter (Ä2) | UX-Konzept angleichen | angleichen |
| 4 | Benennung in den übrigen Proben | (a) alle Proben verwenden `--gw-…`; (b) Proben mit Hausstil-Namen (`--page`) | (a); Abgleich bei der Zusammenführung der Proben |
| 5 | Sichtprüfung der Probe in Browsern und Messung zusammengesetzter Farben (Hover, deaktiviert, halbtransparent) | vor dem Phasentor nachholen | mit T-UX-15 verbinden; halbtransparente Farben erst nach Messung zulassen |
| 6 | Speicherung der Schemawahl | (a) nur Betriebssystem; (b) serverseitig je Identität | (a) im MVP, (b) zusammen mit der Sprachwahl (UX-Konzept Abschnitt 15, Punkt 13) |
| 7 | Statusanzeigen (erlaubt, pseudonymisiert, geschwärzt, gesperrt, Fehler; Master v0.2 §07, UX-Konzept 8.2) haben keine eigenen Farbtoken | (a) mit den vorhandenen Rollen `brand`, `text-muted`, `danger` plus Wort und Symbol; (b) eigene Statusfarben | (a); neue Farbtöne nur mit Kontrastnachweis nach Abschnitt 2, Regel 5 (Annahme: die Komponentenprobe für Hinweisbanner und Statusmeldungen legt die Zuordnung fest) |
