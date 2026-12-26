# Komponenten Formularfelder, Auswahl, Kontrollkästchen und Schalter

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §06 Data Plane (Limits) und Control Plane (`provider-configs`, Secret write-only), §07 Admin Screens und UX Acceptance; Charter Abschnitt 12; `docs/ux/ux-konzept.md` 7.5, 8.2, 11.2; `tokens-und-kontrastnachweis.md`; `screens/user/chat-ansicht.md` 5.1; `screens/admin/anbieter-und-modellrouten.md` 5.1

## 1. Zweck und Abgrenzung

Dieses Dokument legt die Eingabe-Bausteine aus `ux-konzept.md` 11.2 fest: `TextField`, `TextArea` mit Zähler, `SecretField`, `Select`, `Checkbox`, `RadioGroup`, `Switch` und `FormErrorSummary`. Es regelt Aufbau, Zustände mit Token, Tastatur, Fehlerbehandlung und Kontraste. Token-Werte stehen in `tokens.css`. Limits und Texte der Chat-Eingabe stehen in `chat-ansicht.md` (CHAT-R24 bis CHAT-R27, CHAT-T30 bis CHAT-T38) und werden hier nur verwendet.

Proben (statisch, ohne Skript, Wegwerfcode):

| Probe | Inhalt |
|---|---|
| `spikes/ui-prototype/components/formularfelder/index.html` | Textfeld, Chat-Eingabe, Geheimnisfeld, Formular «Anbieter verbinden» mit Fehlerzusammenfassung |
| `spikes/ui-prototype/components/auswahl-kontrollkaestchen-schalter/index.html` | Auswahlliste, Kontrollkästchen, Optionsfelder, Schalter, Formular «Neuer API-Schlüssel» mit Fehlerzusammenfassung |

Kennzeichnung: **[S]** Spezifikation oder Charter, **[V]** Festlegung dieses Dokuments, **[A]** Annahme.

## 2. Bausteine und Einsatzorte

| Baustein | Natives Element | Einsatz (Master v0.2 §07) |
|---|---|---|
| `TextField` | `input type="text"`, `type="date"` | API Keys (Bezeichnung, Gültig bis), Model Routes (Name, Region, Vertragsverweis), Policy Editor (eigene Begriffe), Audit-Filter |
| `TextArea` | `textarea` | Webchat-Eingabe, Simulation im Policy Editor (nur synthetische Texte) |
| `SecretField` | `input type="password"` | Model Routes: API-Schlüssel eines Anbieters |
| `Select` | `select` | Modellwahl im Webchat, Organisation, Aktion je Datenklasse im Policy Editor, Endpunkt in Model Routes, Audit-Filter |
| `Checkbox` | `input type="checkbox"` | Scopes und Modelle eines API-Schlüssels, Sprachen der Richtlinie, Bestätigungen |
| `RadioGroup` | `fieldset` mit `input type="radio"` | Anbieter, Vertragsstatus, Gültigkeitsdauer |
| `Switch` | `input type="checkbox" role="switch"` | Ansichtseinstellungen (Abschnitt 7) |
| `FormErrorSummary` | `div` mit Überschrift und Liste von Verweisen | jedes Formular mit Absenden |

Regel **F-01 [V]:** Native Elemente zuerst. Eigene Darstellung nur per CSS (`appearance: none`), nie durch Nachbau aus `div` und ARIA. Wird nach ADR-UX-03 eine Primitiv-Bibliothek verwendet, muss sie dieselben nativen Elemente rendern.

## 3. Aufbauregel

Reihenfolge im DOM und auf dem Bildschirm: **Beschriftung → Hilfetext → Feld → Fehlermeldung**.

```html
<div class="field">
  <label for="key-name">Bezeichnung <span class="req">(Pflichtfeld)</span></label>
  <p class="hint" id="key-name-hint">Buchstaben, Ziffern, Bindestrich und Unterstrich, höchstens 80 Zeichen.</p>
  <input id="key-name" type="text" required autocomplete="off"
         aria-invalid="true" aria-describedby="key-name-hint key-name-error">
  <p class="error" id="key-name-error"><svg aria-hidden="true" focusable="false">…</svg>
    <span><span class="vh">Fehler: </span>Geben Sie eine Bezeichnung ein.</span></p>
</div>
```

| Nr. | Regel |
|---|---|
| F-02 | Jedes Feld hat ein `label` mit `for`/`id`. Die Beschriftung ist dauerhaft sichtbar und steht über dem Feld **[S: Charter 12]**. |
| F-03 | Kein `placeholder`, auch nicht als Formatbeispiel. Formate stehen im Hilfetext. Beide Proben enthalten kein `placeholder`-Attribut. |
| F-04 | `aria-describedby` nennt zuerst den Hilfetext, dann die Fehlermeldung. Ohne Fehler fehlt die Fehler-ID; das leere Element wird nicht gerendert. |
| F-05 | `aria-invalid="true"` nur bei einem bestehenden Fehler, sonst Attribut weglassen. |
| F-06 | Pflichtfeld: Text «(Pflichtfeld)» in der Beschriftung (Katalog `allgemein.form.required`) plus Attribut `required`. Freiwillige Felder tragen «(optional)», wenn im selben Formular Pflichtfelder stehen. Kein Stern, keine Farbe als einziges Merkmal. |
| F-07 | Das Formular trägt `novalidate`. Die Browser-Sprechblasen werden nicht verwendet; `required` bleibt für die Semantik. |
| F-08 | Gruppen (Kontrollkästchen, Optionsfelder) stehen in `fieldset` mit `legend`. Hilfetext und Fehler der Gruppe stehen innerhalb des `fieldset` und sind über `aria-describedby` am `fieldset` verknüpft. |
| F-09 | Breite folgt dem erwarteten Inhalt, höchstens 40rem. Felder füllen auf 390px die Zeile. |

## 4. Validierung und Fehlermeldungen

| Nr. | Regel |
|---|---|
| F-10 | Geprüft wird beim Absenden. Danach prüft ein Feld beim Verlassen (`blur`) erneut und entfernt seinen Fehler, sobald der Wert gültig ist. Keine Prüfung bei jedem Tastendruck; Ausnahme ist der Grössenzähler der Chat-Eingabe (CHAT-R25). |
| F-11 | Eingaben bleiben bei Fehlern erhalten **[S: Hausstil]**. Ausnahme Geheimnisfeld (Abschnitt 9). |
| F-12 | Text einer Fehlermeldung: was fehlt oder falsch ist und was die Person tun soll, ein bis zwei Sätze, Sie-Form, kein Ausrufezeichen, kein «leider». Der Wert selbst wird höchstens als einzelnes unzulässiges Zeichen genannt, nie ganz. |
| F-13 | Fehlermeldung: Symbol (Inline-SVG, `currentColor`, `aria-hidden`) plus Text in `danger`, 14px, Gewicht 600. Für Screenreader beginnt sie mit dem versteckten Wort «Fehler:». |
| F-14 | Serverfehler (`400 INVALID_REQUEST` mit Feldbezug, `409` bei Namenskonflikt, `PLATFORM_MINIMUM_VIOLATION`) werden auf das Feld abgebildet. Fehler ohne Feldbezug erscheinen nur in der Zusammenfassung, ohne Verweis. Keine Rohtexte des Servers **[S: §06 Fehlervertrag]**. |
| F-15 | Freitextfelder, die in Exporten erscheinen (Bezeichnung, Name, Alias), erlauben nur Buchstaben, Ziffern, Leerzeichen, Bindestrich und Unterstrich und beginnen nicht mit `=`, `+`, `-`, `@` (RISK-UX-08). |

## 5. Fehlerzusammenfassung

| Nr. | Regel |
|---|---|
| F-16 | Ort: oberhalb des Formulars, unter dem Seitentitel, innerhalb des Inhaltsbereichs (nie im Kopf, U3 im Kontrastnachweis). |
| F-17 | Überschrift (Ebene 2 im Produkt; in den Proben Ebene 4 wegen der Probengliederung): «{count} Angabe fehlt oder ist ungültig» bzw. «{count} Angaben fehlen oder sind ungültig». Darunter `allgemein.form.error_summary.body`. |
| F-18 | Liste in Feldreihenfolge. Jeder Eintrag ist ein Verweis `href="#<feld-id>"` mit Text «<Beschriftung>: <Fehlermeldung>». Bei Gruppen zeigt der Verweis auf das erste Element der Gruppe. |
| F-19 | Fokus nach erfolglosem Absenden: Der Container erhält `tabindex="-1"` und `aria-labelledby` auf die Überschrift und wird per `focus()` fokussiert; die Seite scrollt ihn ins Bild. Kein `role="alert"` zusätzlich, sonst doppelte Ansage. |
| F-20 | Klick oder Eingabetaste auf einen Verweis: Skript ruft `focus()` am Feld auf und scrollt so, dass die Beschriftung sichtbar ist (`scroll-margin-top` mindestens Höhe fester Kopfleisten plus 16px). Ohne Skript (Probe) springt nur der Anker. |
| F-21 | Der Seitentitel (`<title>`) erhält vorne «Fehler: ». Nach erfolgreichem Absenden verschwinden Zusammenfassung und Präfix. |
| F-22 | Die Zusammenfassung wird nur beim Absenden neu aufgebaut, nicht bei jedem `blur`. Behobene Einträge bleiben bis zum nächsten Absenden stehen, damit sich die Liste nicht unter dem Fokus verschiebt. |
| F-23 | Gestaltung: Fläche `surface`, Rand 2px `danger`, links 8px `danger`, Text `text`, Verweise `text` unterstrichen (2px), Zielfläche 44px hoch. |

## 6. Zustandstabellen

Gemeinsame Token: Höhe `--gw-size-control-min` (48px), Rand `--gw-border-control` (2px), Radius `--gw-radius-control`, Fokus `--gw-focus-width` und `--gw-focus-offset` (3px/3px), Übergang `--gw-motion-fast`. Hover und Fokus sind in den Proben mit `.is-hover`/`.is-focus` nachgestellt; im Produkt gelten `:hover` und `:focus-visible`.

### 6.1 Einzeiliges Textfeld und Geheimnisfeld

| Zustand | Fläche | Rand | Text | Weiteres Merkmal |
|---|---|---|---|---|
| Ruhe | `surface` | 2px `field-border` | `text` | – |
| Hover | `surface` | 2px `text` | `text` | – |
| Fokus | `surface` | 2px `field-border` | `text` | Ring 3px `focus`, Abstand 3px |
| Ausgefüllt | `surface` | 2px `field-border` | `text` | Wert sichtbar (Geheimnisfeld: maskiert) |
| Deaktiviert | `page` | 2px gestrichelt `field-border` | `text-muted` | Grund als Hilfetext; nicht fokussierbar |
| Schreibgeschützt | `accent-soft` | 2px `field-border` | `text` | Hilfetext «Schreibgeschützt …»; fokussierbar, markierbar |
| Fehler | `surface` | 2px `danger` | `text` | Fehlermeldung mit Symbol, `aria-invalid` |
| Mit Hilfetext | wie Ruhe | wie Ruhe | Hilfetext `text-muted`, 14px | `aria-describedby` |

Beschriftung: `text`, Gewicht 600; «(Pflichtfeld)» in `text-muted`, Gewicht 400.

### 6.2 Mehrzeiliges Feld (Chat-Eingabe)

Wie 6.1, zusätzlich Mindesthöhe 144px, `resize: vertical`, Zähler als Text unter dem Feld.

| Zustand | Abweichung von 6.1 |
|---|---|
| Ruhe, ausgefüllt unter 80 % | Zähler CHAT-T32 in `text-muted` |
| 80 % bis 100 % | zusätzlich CHAT-T34 als Hilfetext, verknüpft |
| Fehler über 100 % | Rand `danger`, CHAT-T35 als Fehlermeldung, `aria-invalid` (CHAT-R25) |
| Schreibgeschützt | während `checking`/`processing`: `readonly`, Fläche `accent-soft`, Hinweis «Wird geprüft …». `readonly` statt `disabled`, damit der Fokus im Feld bleibt |
| Deaktiviert | nur wenn kein Modell freigegeben ist; Grund als Text |

### 6.3 Auswahlliste

| Zustand | Fläche | Rand | Text, Pfeil | Weiteres Merkmal |
|---|---|---|---|---|
| Ruhe | `surface` | 2px `field-border` | `text` | Pfeil aus CSS-Rändern in `text` (kein Bild) |
| Hover | `surface` | 2px `text` | `text` | – |
| Fokus | `surface` | 2px `field-border` | `text` | Ring 3px `focus` |
| Ausgewählt | `surface` | 2px `field-border` | `text` | erste Option «Modell wählen» ohne Wert, solange keine Vorgabe existiert |
| Deaktiviert | `page` | gestrichelt `field-border` | `text-muted` | Grund als Hilfetext |
| Schreibgeschützt | – | – | `text` | als Text (`dl`) statt Liste; `select` kennt kein `readonly` |
| Fehler | `surface` | 2px `danger` | `text` | Fehlermeldung, `aria-invalid` |
| Mit Hilfetext | wie Ruhe | wie Ruhe | Hilfetext `text-muted` | – |

### 6.4 Kontrollkästchen, Optionsfelder, Schalter

Kästchen 24 × 24px (Radius 4px), Optionsfeld 24px rund, Schalter 52 × 32px. Die ganze Zeile ist `label` und mindestens 48px hoch.

| Zustand | Kontrollkästchen | Optionsfeld | Schalter |
|---|---|---|---|
| Ruhe | Fläche `surface`, Rand `field-border` | wie Kästchen | Spur `surface`, Rand `field-border`, Knopf `field-border` links, Text «Aus» |
| Hover | Rand `text` | Rand `text` | Rand `text` |
| Fokus | Ring 3px `focus` um das Kästchen | Ring um das Optionsfeld | Ring um die Spur |
| Ausgewählt | Fläche und Rand `brand`, Haken `on-brand` | Rand `brand`, Punkt 12px `brand` | Spur `brand`, Knopf `on-brand` rechts, Text «Ein» |
| Deaktiviert | Fläche `page`, Rand gestrichelt, Haken `text-muted`, Zeilentext `text-muted`, Grund als Text | gleich | Spur `page`, gestrichelt, Knopf `text-muted` |
| Schreibgeschützt | als Text, z. B. «sperren. Plattform-Mindestregel, nicht änderbar.» (`ux-konzept.md` 8.2) | als Text | als Text «Ein» oder «Aus» |
| Fehler | Rand `danger` an jedem Kästchen der Gruppe, Meldung am Ende der Gruppe | `fieldset role="radiogroup" aria-invalid="true"`, Ränder `danger` | nicht vorgesehen (Abschnitt 7); misslingt die Änderung, springt er zurück, Meldung daneben |
| Mit Hilfetext | Hilfetext unter der Zeile bzw. unter der `legend` | unter der `legend` | unter der Zeile |

`aria-invalid` steht bei Kontrollkästchen an jedem Element, bei Optionsfeldern am `fieldset` mit `role="radiogroup"` (ARIA 1.2 sieht `aria-invalid` für `radio` nicht vor).

## 7. Schalter oder Kontrollkästchen

| Frage | Schalter | Kontrollkästchen |
|---|---|---|
| Wirkt die Änderung sofort, ohne Absenden? | ja | nein, Wirkung erst mit «Speichern» |
| Steht das Element in einem Formular mit Absenden? | nie | ja |
| Ist die Einstellung sicherheits- oder richtlinienrelevant (Route aktiv, Regel, Scope)? | nie; dafür Schaltfläche mit Bestätigung | ja, im Formular mit Vergleich und Freigabe |
| Mehrfachauswahl aus einer Liste? | nein | ja |
| Bestätigung («Ich habe … abgelegt»)? | nein | ja |

Regel **F-24 [V]:** Schalter nur für sofort wirksame, folgenlose Ansichtseinstellungen innerhalb der Sitzung, z. B. «Unveränderte Zeilen ausblenden» im Versionsvergleich. Der Zustand steht neben der Spur als Text «Ein»/«Aus» (`aria-hidden`, da `role="switch"` ihn bereits vermittelt). Die Einstellung wird nicht im Browser gespeichert (UX-106).

## 8. Tastaturbedienung

| Element | Tab | Leertaste | Pfeiltasten | Eingabetaste |
|---|---|---|---|---|
| Textfeld | ein Halt | Zeichen | Cursor | sendet das Formular ab (nativ) |
| Chat-Eingabe | ein Halt | Zeichen | Cursor | neue Zeile; Strg/Cmd+Eingabe sendet (CHAT-T31) |
| Auswahlliste | ein Halt | öffnet die Liste | wählen; geschlossen wechselt der Wert je nach Betriebssystem sofort | öffnet bzw. übernimmt |
| Kontrollkästchen | jedes Kästchen ein Halt | umschalten | keine Wirkung | keine Wirkung |
| Optionsgruppe | ein Halt für die Gruppe (gewählte oder erste Option) | wählt die fokussierte Option | bewegen und wählen zugleich | keine Wirkung |
| Schalter | ein Halt | umschalten | keine Wirkung | keine Wirkung (nativ) |
| Verweis in der Zusammenfassung | ein Halt | – | – | springt zum Feld |

Regel **F-25 [V]:** Weil Pfeiltasten in Auswahllisten und Optionsgruppen den Wert sofort ändern, löst eine Wertänderung nie eine Aktion aus (WCAG 3.2.2). Der Organisationswechsel braucht die Schaltfläche «Organisation wechseln».

## 9. Geheimnisfelder

| Nr. | Regel |
|---|---|
| F-26 | `type="password"`, `autocomplete="new-password"`, `spellcheck="false"`, `autocapitalize="off"`. Nicht `autocomplete="off"`: Damit setzt Chrome das gespeicherte Passwort der Konsole von selbst ein (offener Punkt 2). Im selben Formular steht ein verstecktes Feld mit `autocomplete="username"` und dem Namen des Anbieters. Speichert jemand den Schlüssel im Browser, entsteht so ein eigener Eintrag, und das gespeicherte Passwort der Konsole bleibt. Einfügen aus Zwischenablage und Passwortverwalter bleibt erlaubt (WCAG 3.3.8). |
| F-27 | Nur schreiben **[S: §06 Control Plane, §07 Model Routes]**: Nach dem Speichern gibt es kein Feld und keinen Wert, auch keine Punkte als Platzhalter und kein Präfix. Gezeigt wird «Hinterlegt am TT.MM.JJJJ. Der Schlüssel wird nicht angezeigt.» und die Schaltfläche «Schlüssel ersetzen». |
| F-28 | Kein «Anzeigen», kein «Kopieren» des Schlüssels eines Anbieters. |
| F-29 | Nach jedem fehlgeschlagenen Speichern ist das Feld leer und trägt den Fehler «Fügen Sie den Schlüssel erneut ein. Er wurde nicht gespeichert und aus dem Feld entfernt.» (übernommen aus `anbieter-und-modellrouten.md`; Abweichung von F-11 aus Sicherheitsgründen). |
| F-30 | Der Wert lebt nur im DOM-Feld bis zum Absenden; keine Kopie im Store, im Query-Cache, in Attributen oder Konsolenausgaben. Nach erfolgreichem Speichern wird das Formular entfernt. |
| F-31 | Hilfetexte zeigen Schlüssel nur mit Auslassung (`<präfix>…`) **[S: Charter 11]**. |
| F-32 | Die einmalige Anzeige von Gateway-API-Schlüsseln ist kein Geheimnisfeld, sondern `OneTimeSecretDialog` (eigenes Paket). |

## 10. Chat-Eingabefeld

| Nr. | Regel |
|---|---|
| F-33 | Limit gemäss §06: ganze Anfrage höchstens 64 KiB, höchstens 30 Nachrichten. Anzeige als Text gemäss CHAT-R24/R25 (Prozent und KiB, Verlauf und Entwurf zusammen) und CHAT-T33 (Fragen). Kein reiner Zeichenzähler. |
| F-34 | Kein `maxlength`, nie abschneiden (CHAT-R26). Über 100 % ist Senden nicht auslösbar (`aria-disabled`, Grund als Text). |
| F-35 | Ansage nur beim Überschreiten von 80 % und 100 %, je einmal, über die Statuszeile (CHAT-R45). |
| F-36 | Kein Speichern im Browser: kein Entwurf in `localStorage`, `sessionStorage`, IndexedDB, URL oder `history.state`; kein Wiederherstellen nach Reload (UX-106, UX-112). |
| F-37 | `autocomplete="off"`, `spellcheck="false"`, `autocorrect="off"`, `autocapitalize="off"`, `writingsuggestions="false"`, `translate="no"` mit Klasse `notranslate` (UX-112). Kein `name`-Attribut, kein natives `form`-Absenden. |

## 11. Kontraste

Rechenweg nach WCAG 2.2 (relative Leuchtdichte), Verhältnisse auf zwei Stellen abgerundet, Werte aus Charter 12. Ausgeführt mit Python 3 ohne Fremdpakete (Skript im privaten Arbeitsbereich, Inhalt hier vollständig):

```python
T={"light":dict(page="#F6F5F0",surface="#FFFFFF",text="#101915",muted="#4A554F",brand="#1F4633",onbrand="#FFFFFF",soft="#DCE9DF",fb="#767F7A",danger="#B3271E",focus="#B3271E"),
   "dark":dict(page="#0D1411",surface="#151F1A",text="#E8F1EC",muted="#A5B5AD",brand="#7ECBA8",onbrand="#0D1411",soft="#223B2D",fb="#8D9E94",danger="#F08A7C",focus="#B4F5DC")}
def L(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def r(a,b):
    a,b=sorted((L(a),L(b)),reverse=True); return int((a+0.05)/(b+0.05)*100)/100
P=[("fb","surface",3),("fb","page",3),("fb","soft",3),("text","surface",4.5),("text","soft",4.5),("muted","surface",4.5),("muted","page",4.5),
   ("danger","surface",4.5),("danger","page",4.5),("focus","surface",3),("focus","page",3),("text","page",3),
   ("brand","surface",3),("brand","page",3),("onbrand","brand",4.5),("fb","danger",3),("focus","danger",3),("page","surface",3)]
# for each pair: print ratio light and dark, "ok" if >= min else "UNTER"
```

Befehl: `python3 -I k.py`. Selbsttest im Skript: Schwarz auf Weiss 21.0, #777777 auf Weiss 4.47. Ergebnis (`fb` = `field-border`, `soft` = `accent-soft`, `muted` = `text-muted`):

```
Vordergrund Fläche      min    hell       dunkel
fb          surface       3    4.12 ok       5.99 ok
fb          page          3    3.78 ok       6.62 ok
fb          soft          3    3.29 ok       4.30 ok
text        surface     4.5   17.91 ok      14.66 ok
text        soft        4.5   14.30 ok      10.52 ok
muted       surface     4.5    7.76 ok       7.89 ok
muted       page        4.5    7.11 ok       8.72 ok
danger      surface     4.5    6.51 ok       6.94 ok
danger      page        4.5    5.96 ok       7.67 ok
focus       surface       3    6.51 ok      13.70 ok
focus       page          3    5.96 ok      15.13 ok
text        page          3   16.41 ok      16.19 ok
brand       surface       3   10.59 ok       8.84 ok
brand       page          3    9.70 ok       9.77 ok
onbrand     brand       4.5   10.59 ok       9.77 ok
fb          danger        3    1.57 UNTER    1.15 UNTER
focus       danger        3    1.00 UNTER    1.97 UNTER
page        surface       3    1.09 UNTER    1.10 UNTER
```

| Verwendung | Paar | Ergebnis |
|---|---|---|
| Feldrand Ruhe auf Karte und Grund | `field-border` auf `surface`/`page` | erfüllt 3:1, kleinste Reserve 0.78 (hell, `page`) |
| Feldinhalt, Hover-Rand | `text` auf `surface`, `page` | erfüllt |
| Schreibgeschützt | `text` und `field-border` auf `accent-soft` | erfüllt; Rand-Reserve 0.29 (hell), Rand nie dünner als 2px |
| Hilfetext, deaktivierter Text | `text-muted` auf `surface`/`page` | erfüllt 4.5:1 (deaktiviert wäre nach WCAG 1.4.3 ausgenommen, wird trotzdem eingehalten) |
| Fehlertext und Fehlerrand | `danger` auf `surface`/`page` | erfüllt 4.5:1 |
| Fokusring | `focus` auf `surface`/`page` | erfüllt 3:1 |
| Ausgewählt, Schalter Ein | `brand` auf `surface`/`page`, `on-brand` auf `brand` | erfüllt |

Unterschreitungen und Folgen:

| Nr. | Befund | Folge |
|---|---|---|
| K1 | Fehlerrand unterscheidet sich vom Ruherand nur durch Farbe (1.57 / 1.15) | R: Fehler immer mit Text und Symbol am Feld und in der Zusammenfassung (F-13, F-16); der Rand ist nie das einzige Merkmal. |
| K2 | Fokusring im hellen Schema hat dieselbe Farbe wie `danger` (1.00) | R: Ring liegt 3px ausserhalb, Fehler tragen Text. **Änderungsvorschlag:** Ä1 aus `tokens-und-kontrastnachweis.md` (heller Fokus in `brand`) unterstützen; ein roter Ring um fehlerfreie Felder wirkt in Formularen besonders wie ein Fehler. Entscheid Owner LeLu KLG. |
| K3 | Deaktivierte Fläche `page` auf Karte `surface` kaum unterscheidbar (1.09 / 1.10) | R: deaktiviert = gestrichelter Rand plus Grund als Text; die Fläche ist kein Merkmal. |

## 12. Proben und Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Statische Prüfung mit Python-Standardbibliothek (eindeutige IDs, jede `for`/`aria-describedby`/`aria-labelledby`/Anker-Referenz vorhanden, jedes Feld beschriftet, kein `placeholder`, keine externen Ressourcen oder Skripte, keine Zeichen aus gesperrten Emoji-Bereichen, kein Eszett, kein Ausrufezeichen) | `formularfelder`: 108 IDs, 82 Referenzen, 40 Bedienelemente, 0 Befunde. `auswahl-kontrollkaestchen-schalter`: 134 IDs, 136 Referenzen, 96 Bedienelemente, 0 Befunde |
| Darstellung in Chrome headless, 1280px, hell und dunkel (Bildschirmfoto, Sichtprüfung) | alle Zustände unterscheidbar; ein Darstellungsfehler am Schalterknopf wurde gefunden und behoben |
| 768 / 390px, Screenreader, echter Tastaturdurchgang | nicht durchgeführt (offen, Punkt 4) |

Beide Proben zeigen helles und dunkles Schema nebeneinander über `data-theme`, verwenden die Token-Namen aus `tokens.css` und folgen sonst `prefers-color-scheme`. Bewegung 120ms, bei `prefers-reduced-motion` 0.01ms.

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Fokusfarbe hell gleich `danger` (K2) | (a) belassen; (b) `brand` | (b), Entscheid Owner LeLu KLG |
| 2 | Ob ein Browser das gespeicherte Passwort der Konsole von selbst in ein Schlüsselfeld einsetzt. Gemessen in Chrome 158 (Testversion, Linux): mit `autocomplete="off"` ja, mit `autocomplete="new-password"` nein. Ebenfalls dort gemessen: Mit dem versteckten Benutzernamen bietet Chrome für den Schlüssel einen eigenen Eintrag an, statt das Passwort der Konsole zu ersetzen (F-26). In Edge, Firefox und Safari nicht gemessen. Nicht entschieden ist, ob ein Browser anbieten darf, einen eingegebenen Schlüssel zu speichern | (a) `new-password` belassen; (b) Feld ohne `type="password"` | (a); in den drei übrigen Browsern messen, bevor F-26 als erfüllt gilt |
| 3 | Bildschirmleser-Ansage von `aria-describedby` an `fieldset` (Gruppenfehler) ist je Kombination unterschiedlich: UNVERIFIZIERT (Modellwissen) | (a) nur am `fieldset`; (b) zusätzlich am ersten Element | (a), im manuellen Audit (`ux-konzept.md` 8.3) prüfen |
| 4 | Sichtprüfung 768 / 390px, Zoom 200 %, erzwungene Farben, Tastatur- und Screenreader-Durchgang der Proben | vor Phasentor oder mit T-UX-15/16 | mit T-UX-15/16 |
| 5 | Primitiv-Bibliothek (ADR-UX-03) muss native Elemente rendern (F-01) | Prüfpunkt in UI-03 aufnehmen | aufnehmen |
