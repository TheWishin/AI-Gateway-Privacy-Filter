# Komponente Schaltflächen und Links

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 Navigation, User Journey 3 und 4, Admin Screens, UX Acceptance; §04 Rollen und Rechte; `docs/ux/ux-konzept.md` 4.2, 7.5, 8.2, 11.2 (Button, IconButton), UX-104, UX-105, RISK-UX-03, RISK-UX-11; `docs/ux/texte/schreibregeln.md` SR-30 bis SR-33; `tokens-und-kontrastnachweis.md` U5, U6, Ä1

## 1. Zweck und Abgrenzung

Dieses Dokument legt die Komponenten `Button`, `IconButton` und `TextLink` für Webchat und Verwaltung fest: Varianten, Token je Zustand, Masse, Wahl zwischen Schaltfläche und Link, Lade- und Sperrzustände, Beschriftungen und Kontraste. Zustandsautomat des Webchats, Fehlerkatalog und Rollenmatrix stehen in `ux-konzept.md` und werden hier nur verwendet. Dialogaufbau und Bestätigungstexte gehören zum Paket «Dialog und Bestätigung»; hier steht nur, welche Schaltflächen darin vorkommen.

Probe: `spikes/ui-prototype/components/schaltflaechen-und-links/index.html` (statisch, ohne Skript, Wegwerfcode).

## 2. Varianten

| Variante | Zweck | Höchstens | Beispiele |
|---|---|---|---|
| Primär | die eine Hauptaktion der Ansicht | 1 pro Ansicht | «Senden», «Schlüssel erstellen», «Version aktivieren» |
| Sekundär | gleichwertige Nebenaktion, Auslöser einer heiklen Aktion | beliebig, Richtwert 3 pro Aktionsleiste | «Vorschau anzeigen», «Text bearbeiten», «Widerrufen» in einer Tabellenzeile |
| Zurückhaltend | Abbruch, Schliessen, seltene Aktion | beliebig | «Abbrechen», «Verlauf leeren» |
| Kritisch | Bestätigung einer nicht umkehrbaren Aktion, nur im Bestätigungsdialog | 1 pro Dialog, ersetzt dort die primäre | «Endgültig widerrufen» |
| Nur Symbol | wiederkehrende Aktion in dichter Umgebung, wenn ein sichtbares Wort keinen Platz hat | beliebig | Kopieren in Tabellenzeilen, Menü öffnen, Dialog schliessen |

Regeln:

1. **Eine Primäre pro Ansicht.** Eine Ansicht ist eine Seite oder ein offener Dialog. Ein Dialog hat seine eigene Primäre (oder Kritische); die Seite dahinter zählt nicht mit.
2. Kritisch erscheint nie direkt auf einer Seite. Der Auslöser in der Liste ist sekundär, die Bestätigung im Dialog ist kritisch (SR-33).
3. Nur Symbol ist erlaubt, wenn das Symbol eine bekannte Funktion trägt (Kopieren, Schliessen, Menü). Jede andere Aktion hat ein sichtbares Wort.
4. In Aktionsleisten von Formularen und Dialogen steht die Hauptaktion zuerst (links, beim Stapeln oben), «Abbrechen» danach. DOM-Reihenfolge gleich sichtbarer Reihenfolge, kein `row-reverse`. Ausnahme: Im Eingabebereich des Webchats steht «Senden» am Ende der Zeile nach dem Eingabefeld, weil es den Ablauf Eingabe → Senden abschliesst.
5. Unter 768px Breite stapeln Aktionsleisten mit mehr als zwei Schaltflächen und nehmen die volle Breite ein.

## 3. Token je Zustand

Rand immer `--gw-border-control` (2px). Übergänge nur für `background-color`, `border-color`, `color` mit `--gw-motion-fast` (120 ms); keine Verschiebung, keine Skalierung. Token mit Stern sind neu und als Änderungsvorschlag Ä1 in Abschnitt 9 aufgeführt.

| Variante | Ruhe | Hover | Fokus (`:focus-visible`) | gedrückt | lädt | deaktiviert |
|---|---|---|---|---|---|---|
| Primär | Fläche und Rand `brand`, Text `on-brand` | Fläche und Rand `brand-hover`* | wie Ruhe plus Ring | Fläche und Rand `brand-active`* | wie Ruhe, Ladebeschriftung, Ladesymbol, Zeiger `progress` | Fläche transparent, Text `text-muted`, Rand `field-border` gestrichelt |
| Sekundär | Fläche transparent, Rand und Text `brand` | Fläche `accent-soft` | wie Ruhe plus Ring | Fläche `accent-soft`, innerer Zusatzrand 1px `brand` | wie Ruhe, Ladebeschriftung, Ladesymbol | wie Primär |
| Zurückhaltend | Fläche und Rand transparent, Text `brand` | Fläche `accent-soft` | wie Ruhe plus Ring | Fläche `accent-soft`, innerer Rand 2px `brand` | wie Ruhe, Ladebeschriftung, Ladesymbol | wie Primär |
| Kritisch | Fläche und Rand `danger`, Text `on-danger` | Fläche und Rand `danger-hover`* | wie Ruhe plus Ring | Fläche und Rand `danger-active`* | wie Ruhe, Ladebeschriftung, Ladesymbol | wie Primär |
| Nur Symbol | Stil von Sekundär oder Zurückhaltend, Symbol `currentColor` | wie Grundstil | wie Ruhe plus Ring | wie Grundstil | Symbol durch Ladesymbol ersetzt, Name bleibt | wie Primär |

Fokusring für alle Varianten: `outline: var(--gw-focus-width) solid var(--gw-color-focus); outline-offset: var(--gw-focus-offset)`; auf `header` gilt `focus-on-header`. Der Ring grenzt dank 3px Abstand an die Umgebungsfläche, nicht an die Schaltfläche (U5). Im hellen Schema hat die kritische Schaltfläche dieselbe Farbe wie der Ring (#B3271E, U6); die 3px Lücke in `surface` trennt beide.

Der transparente Rand der zurückhaltenden Variante bleibt bestehen: Im Modus `forced-colors` wird er sichtbar und macht die Schaltfläche erkennbar.

## 4. Masse und Form

| Eigenschaft | Wert | Token |
|---|---|---|
| Mindesthöhe, auch Nur Symbol | 48px | `--gw-size-control-min` |
| Mindestbreite | 48px; Nur Symbol 48 × 48px | `--gw-size-control-min` |
| Innenabstand waagrecht | 20px; Nur Symbol 0 | `--gw-space-5` |
| Abstand zwischen Schaltflächen | 12px, gestapelt ebenfalls 12px | `--gw-space-3` |
| Radius | 10px | `--gw-radius-control` |
| Schrift | 16px, Gewicht 600, Zeilenhöhe 1.5; Beschriftung bricht um, keine feste Höhe | `--gw-text-base`, `--gw-weight-medium`, `--gw-leading-ui` |
| Symbol | Inline-SVG 20 × 20px, `currentColor`, `aria-hidden="true"`, `focusable="false"` | – |
| Eigenständiger Link | Trefffläche mindestens 48px hoch (`inline-flex`, `min-height`) | `--gw-size-control-min` |

Die kompakte Höhe 44px (`--gw-size-control-compact-min`) wird für Schaltflächen nicht verwendet. Damit ist WCAG 2.2 SC 2.5.8 (mindestens 24 × 24 CSS-Pixel) mit Reserve erfüllt.

## 5. Schaltfläche oder Link

| Frage | Ergebnis | Element |
|---|---|---|
| Ändert die Aktion Daten, löst sie einen Request mit Wirkung aus oder ändert sie den Zustand der Seite (Vorschau öffnen, Kopieren, Dialog öffnen)? | Schaltfläche | `<button type="button">` oder `type="submit"` im Formular |
| Führt die Aktion zu einer anderen Adresse (eigene URL, Zurück zur Liste, Detailansicht)? | Link | `<a href>` |
| Navigation, die als Hauptaktion auffallen soll («Zum Webchat» auf der leeren Übersicht) | Link im Aussehen der primären Schaltfläche; zählt als Primäre der Ansicht | `<a href class="btn btn--primary">` |

Regeln:

1. Kein `<a>` ohne `href`, kein `href="#"`, kein `<div>` oder `<span>` mit Klick-Handler.
2. Links sind ohne Farbe erkennbar: immer unterstrichen (`text-decoration-thickness: 1px`, `text-underline-offset: 0.15em`), beim Hover 2px. `brand` gegen umgebenden `text` erreicht nur 1.69 (hell) bzw. 1.65 (dunkel); die Unterstreichung ist deshalb Pflicht, nicht Gestaltung.
3. Besuchte Links behalten die Farbe `brand` (Annahme: Die Oberfläche hat keine Lesepfade, bei denen «besucht» hilft).
4. Links öffnen kein neues Fenster (`target="_blank"` nicht verwendet). Im Webchat werden URLs aus Antworten nicht verlinkt (`ux-konzept.md` 7.1). Ausnahme: Die Links auf die Website des Herstellers (lelu.one) in der Fusszeile des Anmeldefensters und im Dialog «Über Gateway AI» öffnen ein neues Fenster, immer mit `rel="noopener noreferrer"` und `referrerpolicy="no-referrer"` und mit dem Hinweis «Öffnet in einem neuen Fenster.» (`tokens-und-kontrastnachweis.md`, Abschnitt 10). Der Server sendet dazu `X-DNS-Prefetch-Control: off`.
5. Im Kopf: Text `on-header`, Ring `focus-on-header`.
6. Linktext nennt das Ziel («Protokoll öffnen», «Zur Schlüsselliste»), nie «hier» oder «mehr».
7. «Abmelden» ist eine Schaltfläche, kein Link: Die Aktion beendet die Sitzung über `POST /bff/auth/logout` mit CSRF-Token (`ux-konzept.md` 6.1, F3). Im Kopf oder Konto-Menü erscheint sie zurückhaltend mit Text und Rand beim Hover in `on-header`, Ring `focus-on-header`.

## 6. Ladezustand

Gilt für jede Schaltfläche, die einen Request auslöst: «Senden», «Vorschau anzeigen», «Schlüssel erstellen», «Endgültig widerrufen», «Version aktivieren».

1. **Kein Doppelabsenden.** Der Klick-Handler setzt den Zustand `loading` synchron, bevor der Request startet, und ignoriert jede weitere Aktivierung, solange er läuft (Prüfung im Handler, nicht über CSS `pointer-events`). Im Webchat zusätzlich höchstens eine Anfrage pro Tab (UX-104).
2. **Bleibt fokussierbar.** Markierung mit `aria-disabled="true"`, nicht mit dem Attribut `disabled`; der Fokus verlässt die Schaltfläche nicht.
3. **Kündigt sich per Text an.** Die sichtbare Beschriftung wechselt auf die Ladebeschriftung (Abschnitt 8). Eine getrennte Live-Region (`role="status"`, ausserhalb der Schaltfläche) meldet den Fortschritt in Worten, im Webchat ohne Statuskanal als eine gemeinsame Anzeige «Lokale Prüfung und Verarbeitung laufen.» (`chat.status.checking_processing.body`; getrennte Meldungen für Prüfung und Verarbeitung wären ohne Statuskanal erfunden, `ux-konzept.md` 4.2, GAP-UX-01). Ein Spinner allein ist nicht zulässig.
4. **Stabile Breite.** Ruhe- und Ladebeschriftung liegen im selben Rasterfeld; die Schaltfläche springt nicht.
5. **Ladesymbol.** Inline-SVG-Ring, eine Umdrehung pro 1000 ms, nur solange geladen wird. Annahme: Die Bewegungsgrenze 120 bis 200 ms gilt für Übergänge, nicht für eine funktionale Fortschrittsanzeige. Bei `prefers-reduced-motion: reduce` steht der Ring still; die Bedeutung trägt der Text.
6. **Warten beenden.** Im Webchat steht während des Ladens eine zurückhaltende Schaltfläche zum Abbrechen; ihr Katalogtext lautet «Warten beenden» (`chat.status.stop.button`), weil eine bereits übermittelte Anfrage nicht zurückgeholt wird (SR-30: die Beschriftung nennt die Folge). Danach ist der Versandstatus unbekannt; erneutes Senden verlangt eine Bestätigung (UX-105).
7. **Ende.** Bei Erfolg oder Fehler kehrt die Beschriftung zurück; das Ergebnis meldet die Statusregion bzw. die Sperr- oder Fehlerkarte. Der Fokus bleibt, ausser der Ablauf legt ein Ziel fest (zum Beispiel nach «Text bearbeiten» im Eingabefeld).

## 7. Deaktiviert, ausgeblendet, nicht vorhanden

Die Oberfläche versteckt Unzulässiges, das Backend erzwingt die Rechte (§07 Navigation). Kein Zustand einer Schaltfläche ist eine Sicherheitskontrolle; jeder Request wird serverseitig geprüft, eine Ablehnung (403) zeigt den Text aus dem Fehlerkatalog.

| Nr. | Lage | Darstellung | Beispiel |
|---|---|---|---|
| H1 | Der Person fehlt die Berechtigung (`permissions` aus `GET /api/v1/me`) | ausgeblendet: Element wird nicht gerendert, kein Platzhalter, kein Hinweis auf die Aktion | Member sieht kein «Schlüssel erstellen» |
| H2 | Die Aktion widerspricht einer Sicherheitsinvariante | gibt es nicht, in keinem Zustand und keiner Rolle | «Trotzdem senden», «So senden» aus der Vorschau, Ausnahme mit Textanhang |
| D1 | Berechtigt, aber eine Voraussetzung am Gegenstand fehlt | sichtbar deaktiviert mit `aria-disabled="true"`, Begründung als sichtbarer Text daneben, verbunden über `aria-describedby`, bleibt fokussierbar | «Route aktivieren» bei ungeprüfter Route (RISK-UX-11): «Erst nach erfolgreichem Verbindungstest möglich.» |
| D2 | Berechtigt, Freigabe durch dieselbe Person ausgeschlossen | ausgeblendet, an seiner Stelle ein Satz mit Begründung (RISK-UX-03) | eigener Entwurf: «Ihren eigenen Entwurf kann eine andere berechtigte Person aktivieren.» |
| D3 | Eingabe fehlt oder ist ungültig | Schaltfläche bleibt aktiv; nach Aktivierung Fehler am Feld und in der Zusammenfassung | «Senden» bei leerem Feld: «Geben Sie einen Text ein.» |
| D4 | Ein Request läuft | Ladezustand (Abschnitt 6) | «Senden» während «Text wird geprüft.» |

Regeln:

1. **Kein Muster für «trotzdem senden».** Auch nicht deaktiviert, ausgegraut, hinter einem Menü, als Link oder als Bestätigungsdialog. Eine sichtbare, gesperrte Umgehung würde nahelegen, dass es sie gibt (§07 User Journey 3; `ux-konzept.md` 2, Leitprinzip 4, und 4.2).
2. In der Sperrkarte stehen nur «Text bearbeiten» (sekundär), «Hinweise lesen» (Link) und «Referenz kopieren» (Nur Symbol oder sekundär). Die Primäre der Seite bleibt «Senden» im Eingabebereich.
3. Deaktiviert ohne sichtbare Begründung ist nicht zulässig.
4. Das Attribut `disabled` wird nicht verwendet: Es nimmt die Schaltfläche aus der Tab-Reihenfolge, und die Begründung wäre per Tastatur nicht erreichbar.
5. Deaktiviert ist an drei Merkmalen erkennbar: gestrichelter Rand, keine Füllung, Begründungstext. Die Farbe allein trägt die Information nicht.

## 8. Beschriftungen

Verb zuerst oder Verb mit Objekt, höchstens drei Wörter, kein Punkt, keine Ausrufezeichen (SR-30). Schlüssel nach Namensschema aus `schreibregeln.md`; Aktionen, die überall gleich lauten, liegen in `allgemein.button.*` (SR-31, SR-50).

| Aktion | Beschriftung | Ladebeschriftung | Statusmeldung danach | Variante | Schlüssel (Vorschlag) |
|---|---|---|---|---|---|
| Senden | Senden | Wird gesendet | über die Karten aus `ux-konzept.md` 4.3 | Primär | `chat.button.send` |
| Vorschau anzeigen | Vorschau anzeigen | Vorschau wird erstellt | «Vorschau erstellt. Es wurde nichts gesendet.» | Sekundär | `vorschau.button.show` |
| Kopieren | Kopieren | – | «Kopiert.» | Sekundär oder Nur Symbol | `allgemein.button.copy` |
| Schlüssel erstellen | Schlüssel erstellen | Wird erstellt | Dialog mit einmaliger Anzeige | Primär | `api_schluessel.button.create` |
| Widerrufen (Auslöser) | Widerrufen | – | öffnet Bestätigungsdialog | Sekundär | `api_schluessel.button.revoke` |
| Widerrufen (Bestätigung) | Endgültig widerrufen | Wird widerrufen | «Schlüssel widerrufen. Anfragen mit diesem Schlüssel werden ab sofort abgelehnt.» | Kritisch | `api_schluessel.button.revoke_confirm` |
| Aktivieren | Version aktivieren | Wird aktiviert | «Version {n} ist aktiv.» | Primär | `richtlinie.button.activate` |
| Abbrechen | Abbrechen | – | – | Zurückhaltend | `allgemein.button.cancel` (vorhanden) |

Regeln:

1. **Zugänglicher Name gleich sichtbarer Text** (WCAG 2.5.3). Gibt es mehrere gleich beschriftete Schaltflächen in einer Ansicht, steht das Objekt sichtbar dabei («Referenz kopieren», «Antwort kopieren») oder der Kontext wird über `aria-describedby` ergänzt; ein abweichendes `aria-label` ist nicht zulässig.
2. **Nur Symbol** erhält `aria-label` mit Verb und Objekt («Antwort kopieren», «Dialog schliessen», «Menü öffnen»). Kein `title`-Attribut als Ersatz; keine Rohtexte im Namen (`komponente-text-vergleich.md` D7).
3. **Kopieren** schreibt nur im Klick- oder Tastatur-Handler in die Zwischenablage (§07 User Journey 4, `ux-konzept.md` 7.5). Die Rückmeldung «Kopiert.» erscheint in der Statusregion; die Beschriftung der Schaltfläche ändert sich nicht.
4. Nicht zulässig: «OK», «Ja», «Nein», «Hier klicken», «Mehr», «Los», «Jetzt …», «Trotzdem senden», «Bestätigen» ohne Objekt in heiklen Dialogen.
5. Ladebeschriftungen im Passiv mit «wird», ohne Auslassungspunkte; die Statusregion trägt den ausführlichen Satz.

**Änderungsvorschlag Ä2:** Die Wireframes in `ux-konzept.md` 5 zeigen «Lokale Vorschau». Nach SR-30 (Verb zuerst) lautet die Beschriftung «Vorschau anzeigen»; das Wort «lokal» gehört in den Hilfetext darunter («Die Prüfung läuft im Gateway. Es wird nichts an das Modell gesendet.»).

## 9. Kontraste

Rechenweg nach WCAG 2.2 (relative Leuchtdichte, Verhältnis `(L1 + 0.05) / (L2 + 0.05)`), abgerundet auf zwei Stellen, Selbsttest der Formel im Skript. Massstab: Text 4.5:1 (1.4.3), Grenzen und Fokusring 3:1 (1.4.11). Die Charter-Werte sind unverändert; die vier Token mit Stern sind Vorschläge (Ä1).

Befehl (am 15.12.2026 ausgeführt; das Skript liegt nur im Arbeitsbereich des Teams und ist hier vollständig wiedergegeben):

```text
python3 -I kontrast.py
```

```python
import math
def lum(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a,b):
    la,lb=sorted((lum(a),lum(b)),reverse=True)
    return math.floor((la+0.05)/(lb+0.05)*100)/100
assert cr('#000000','#FFFFFF')==21.0 and cr('#777777','#FFFFFF')==4.47
# T: Charter-Werte je Schema plus brand_hover, brand_active, danger_hover, danger_active (Tabelle Ä1)
# P: Liste (Vordergrund, Hintergrund, Mindestwert, Bezeichnung); Ausgabe je Schema und Paar
```

Ergebnis (Auszug der Ausgabe, alle 23 Paare je Schema):

| Paar | Verwendung | hell | dunkel | Mindestwert | Befund |
|---|---|---|---|---|---|
| `on-brand` / `brand` | Primär Ruhe, Text | 10.59 | 9.77 | 4.5 | erfüllt |
| `on-brand` / `brand-hover`* | Primär Hover, Text | 12.86 | 11.48 | 4.5 | erfüllt |
| `on-brand` / `brand-active`* | Primär gedrückt, Text | 16.32 | 13.41 | 4.5 | erfüllt |
| `brand` / `page` | Primär, Fläche gegen Seite | 9.70 | 9.77 | 3 | erfüllt |
| `brand` / `surface` | Sekundär, Zurückhaltend, Link | 10.59 | 8.84 | 4.5 | erfüllt |
| `brand` / `page` | Sekundär, Zurückhaltend, Link | 9.70 | 9.77 | 4.5 | erfüllt |
| `brand` / `accent-soft` | Hover und gedrückt Sekundär, Zurückhaltend | 8.45 | 6.34 | 4.5 | erfüllt |
| `on-danger` / `danger` | Kritisch Ruhe, Text | 6.51 | 7.67 | 4.5 | erfüllt |
| `on-danger` / `danger-hover`* | Kritisch Hover, Text | 8.57 | 9.42 | 4.5 | erfüllt |
| `on-danger` / `danger-active`* | Kritisch gedrückt, Text | 11.00 | 11.48 | 4.5 | erfüllt |
| `danger` / `surface` | Kritisch, Fläche gegen Dialog | 6.51 | 6.94 | 3 | erfüllt |
| `danger` / `page` | Kritisch, Fläche gegen Seite | 5.96 | 7.67 | 3 | erfüllt |
| `focus` / `page` | Fokusring | 5.96 | 15.13 | 3 | erfüllt |
| `focus` / `surface` | Fokusring | 6.51 | 13.70 | 3 | erfüllt |
| `focus` / `accent-soft` | Fokusring | 5.19 | 9.83 | 3 | erfüllt |
| `focus-on-header` / `header` | Fokusring im Kopf | 12.77 | 15.39 | 3 | erfüllt |
| `focus` / `brand` | Ring gegen Primäre | 1.62 | 1.54 | 3 | unterschritten, siehe K1 |
| `focus` / `danger` | Ring gegen Kritische | 1.00 | 1.97 | 3 | unterschritten, siehe K1 |
| `text-muted` / `surface` | Deaktiviert, Text | 7.76 | 7.89 | 4.5 | erfüllt |
| `text-muted` / `page` | Deaktiviert, Text | 7.11 | 8.72 | 4.5 | erfüllt |
| `field-border` / `surface` | Deaktiviert, Strichrand | 4.12 | 5.99 | 3 | erfüllt |
| `field-border` / `page` | Deaktiviert, Strichrand | 3.78 | 6.62 | 3 | erfüllt |
| `text` / `brand` | Link gegen Umgebungstext | 1.69 | 1.65 | 3 | unterschritten, siehe K2 |

Letzte Zeile des Laufs: `Unterschreitungen: 6` (die drei unterschrittenen Paare je Schema).

| Nr. | Unterschreitung | Lösung |
|---|---|---|
| K1 | Ring gegen Schaltflächenfarbe | Regel U5 aus dem Token-Paket: `outline-offset` 3px, der Ring grenzt an `page` oder `surface` (mindestens 5.19). `outline-offset` 0 oder negativ ist nicht zulässig. |
| K2 | Linkfarbe gegen Umgebungstext | Unterstreichung Pflicht (Abschnitt 5, Regel 2); WCAG 1.4.1 ist damit ohne Farbunterschied erfüllt. |

**Änderungsvorschlag Ä1 (neue Token für `tokens.css`):** Die Charter kennt keine Werte für Hover und gedrückt. Vorschlag, gemessen wie oben:

| Token | hell | dunkel | Herleitung |
|---|---|---|---|
| `--gw-color-brand-hover` | #173828 | #9AD8BC | `brand` eine Stufe dunkler (hell) bzw. heller (dunkel) |
| `--gw-color-brand-active` | #0F2419 | #B6E5CF | zweite Stufe |
| `--gw-color-danger-hover` | #931F18 | #F4A497 | `danger` eine Stufe |
| `--gw-color-danger-active` | #76180F | #F8BDB3 | zweite Stufe |

Begründung: Ohne eigene Werte müssten Komponenten Farben mischen (`color-mix`, Deckkraft); das verletzt Regel 4 des Benennungsschemas und wäre nicht nachgemessen. Die Token-Datei bleibt im Besitz des Token-Pakets; die Probe führt die Werte nur lokal. Hover ist keine Pflichtanzeige nach WCAG; die Werte verbessern die Rückmeldung für Maus und Zeigegerät.

## 10. Tastatur und Zugänglichkeit

| Element | Verhalten | WCAG 2.2 |
|---|---|---|
| Schaltfläche | Enter und Leertaste lösen aus (natives `<button>`); im Ladezustand ohne Wirkung | 2.1.1, 4.1.2 |
| Link | Enter löst aus | 2.1.1 |
| Fokus | immer sichtbar, nie abgeschnitten (`overflow: hidden` am Elternelement nur mit Innenabstand ≥ 6px), nicht von festen Leisten verdeckt | 2.4.7, 2.4.11 |
| Ladezustand | Fokus bleibt, Text in der Statusregion | 4.1.3 |
| Deaktiviert | fokussierbar, Begründung über `aria-describedby` | 4.1.2, 3.3.2 |
| Nur Symbol | `aria-label` mit Verb und Objekt, 48 × 48px | 1.1.1, 2.5.8 |
| Bewegung | Übergänge 120 ms; bei `prefers-reduced-motion: reduce` 0.01 ms, Ladering steht still | 2.3.3 (Ziel), Hausstil |

## 11. Probe und Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Abschnitte der Probe | 1 Varianten und Zustände hell, 2 dasselbe dunkel, 3 Ladezustand mit Statusregion, 4 Deaktiviert und ausgeblendet, 5 Sperrkarte ohne Umgehung, 6 Bestätigungsdialog (statisch), 7 Links im Text, eigenständig und im Kopf, 8 echte Schaltflächen zur Tastaturprüfung |
| Fremdbezüge (`src=`, `url(`, `@import`, `<script`, `<img`, `<link`, `http`) | per Skript: keine Fundstelle |
| Zeichen aus den gesperrten Unicode-Bereichen, Eszett, Ausrufezeichen im sichtbaren Text | per Skript: keine |
| HTML-Struktur | mit `html.parser` geprüft: keine doppelten `id`, alle `aria-describedby` und `aria-labelledby` aufgelöst |
| Token-Werte der Probe gegen Charter Abschnitt 12 | per Skript verglichen: alle 15 Farbrollen je Schema gleich |
| Synthetische Inhalte | Schlüsselname «Demo-Integration», Referenz `req_example`, keine Schlüsselwerte |
| Sichtprüfung bei 1280, 768, 390 px | nicht durchgeführt; Abnahmeschritt in UI-05 |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Neue Token für Hover und gedrückt (Ä1) | (a) übernehmen; (b) Hover nur mit Rand- oder Unterstreichungswechsel ohne neue Farbe | (a); Entscheid im Token-Paket, danach `tokens.css` und `contrast_check.py` ergänzen |
| 2 | Ring im hellen Schema gleich `danger` (U6, Token-Ä1) | (a) Regel K1; (b) eigener Fokuswert | Entscheid Owner LeLu KLG; betrifft den Hausstil insgesamt |
| 3 | Beschriftung «Lokale Vorschau» gegen «Vorschau anzeigen» (Ä2) und Grösse Symbol-Schaltflächen 44px (`ux-konzept.md` 11.1) gegen 48px hier | – | `ux-konzept.md` angleichen |
| 4 | Dauerrotation des Laderings gegen Bewegungsgrenze 120 bis 200 ms (Annahme in Abschnitt 6) | (a) Rotation mit Stopp bei reduzierter Bewegung; (b) nur Text ohne Symbol | (a); Bestätigung durch Hausstil-Verantwortliche |
| 5 | Nicht geprüft: Screenreader-Ausgabe, `forced-colors`, Zoom 200 Prozent, Sichtprüfung der Probe | – | in UI-05 und UI-07 als Abnahmeschritte |
