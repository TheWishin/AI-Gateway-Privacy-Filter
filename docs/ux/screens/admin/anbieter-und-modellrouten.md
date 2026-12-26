# Anbieter und Modelle verbinden (Model Routes)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 «Model Routes» und «UX Acceptance», §05 (`provider_configs`, `model_routes`), §06 (`GET/POST /api/v1/provider-configs`, Fehlervertrag), §09 «Vor Providerfreigabe dokumentieren», §02 Request Lifecycle 6, §01 P05; Charter Abschnitte 9 bis 12

## 1. Zweck und Abgrenzung

Dieses Dokument legt die Bildschirme S-40 (Modellrouten) und S-41 (Anbieter) fest: Aufbau, Felder, Zustände, wörtliche Texte, Tastaturbedienung und Verhalten je Breite. Grundlage ist `docs/ux/ux-konzept.md` (Screen-Inventar 3.1, Rollenmatrix 3.3, Wireframe 5.5, Kriterien 8.2, RISK-UX-07 und RISK-UX-11). Was dort steht, wird hier nicht wiederholt.

Kennzeichnung: **[S]** steht in der Spezifikation, **[A]** ist eine Annahme dieses Dokuments, **[ÄV]** ist ein Änderungsvorschlag gegenüber der Spezifikation.

Zielperson: Tenant owner in einem Treuhandbüro ohne IT-Ausbildung. Zielzeit für «ersten Anbieter verbinden, testen, eine Route aktivieren»: höchstens 15 Minuten, sofern Schlüssel und Vertragsunterlagen bereitliegen (in der Pilotphase zu messen, nicht zugesichert).

## 2. Verbindliche Regeln

1. Der API-Schlüssel eines Anbieters ist write-only. Nach dem Speichern zeigt die Oberfläche nur «hinterlegt am <Datum>». Es gibt kein «Anzeigen», kein «Kopieren», kein «Bearbeiten», nur «Schlüssel ersetzen» [S §06, §07].
2. Eine Route ohne geprüften Vertrag und ohne dokumentierte Region bleibt deaktiviert. Die Schaltfläche «Route aktivieren» ist dann nicht vorhanden; ein Text nennt den fehlenden Schritt [S §09].
3. Region und Aufbewahrung werden nie aus dem Modellnamen abgeleitet oder vorbelegt. Beide Felder starten leer [S §09].
4. Der Verbindungstest sendet ausschliesslich den festen Text aus Abschnitt 6. Es gibt kein Eingabefeld für eigenen Text [S §07, RISK-UX-07].
5. Die Oberfläche zeigt nie rohe Fehlertexte, Statuszeilen oder Antwortinhalte des Anbieters, sondern nur die Texte aus Abschnitt 6.3 [S §06 Fehlervertrag].
6. Es gibt kein freies URL-Feld. Der Endpunkt wird aus einer geprüften Liste gewählt [S §02 Lifecycle 6; `endpoint_ref` gemäss Datenmodell-Entwurf].
7. Kein stiller Wechsel: Eine Route gehört zu genau einem Anbieter und einem Modell. Die Oberfläche bietet keine Ausweichroute, keine Reihenfolge von Ersatzanbietern und keinen automatischen Regionswechsel an [S §02, §08; Charter 9].
8. Jeder Status erscheint als Wort plus Symbol. Farbe ist nur Zusatz [S §07; Charter 12].
9. Beispielschlüssel in Hilfetexten und Dokumentation erscheinen nur mit Auslassung (`<präfix>…`), nie im echten Format [Charter 11].
10. Rechte: Tenant owner darf alles auf diesem Bildschirm. Policy admin, Freigeber und Auditor sehen Listen und Details ohne Aktionen. Andere Rollen sehen den Navigationseintrag nicht. Das Backend erzwingt die Rechte unabhängig von der Oberfläche [S §07; ux-konzept 3.3].

## 3. Aufbau des Bildschirms

Pfad `/routes` (S-40), Seitentitel «Anbieter und Modelle». Zwei Bereiche untereinander, je mit Überschrift der Stufe 2:

| Reihenfolge | Bereich | Hauptaktion |
|---|---|---|
| 1 | Einleitung (ein Absatz, siehe 3.1) | keine |
| 2 | «Anbieter» (Liste 4.1) | «Anbieter verbinden» (gefüllt) |
| 3 | «Modellrouten» (Liste 4.2) | «Route anlegen» (umrissen; gefüllt, sobald mindestens ein Anbieter geprüft ist) |

Detailansichten öffnen als eigene Seite (`/routes/providers/<id>`, `/routes/<id>`), nicht als Überlagerung. Formulare sind eigene Seiten; Dialoge gibt es nur für Bestätigungen (Abschnitt 9.3).

### 3.1 Einleitungstext (wörtlich)

> Hier legen Sie fest, an welche KI-Anbieter Gateway AI Anfragen senden darf. Die Verbindung läuft über die Programmierschnittstelle (API) des Anbieters. Die Web- und Handy-Apps der Anbieter laufen nicht über Gateway AI.
>
> Eine Modellroute ist ein freigegebener Weg zu einem bestimmten Modell. Ihre Mitarbeitenden und Anwendungen sehen nur den Namen der Route.

## 4. Listen

### 4.1 Liste «Anbieter»

| Spalte | Inhalt | Hinweis |
|---|---|---|
| Name | frei vergebener Name | Link zur Detailseite |
| Anbieter | «Anthropic (Claude)», «OpenAI», «Google (Gemini)», «Lokaler Inferenzserver» | aus fester Liste |
| Vertrag | «nicht geprüft», «in Prüfung», «geprüft am TT.MM.JJJJ», «entfällt (eigene Instanz)» | Wort plus Symbol |
| Dokumentierte Region | Text oder «nicht dokumentiert» | Spaltentitel mit Zusatz «gemäss Vertrag» |
| Schlüssel | «hinterlegt am TT.MM.JJJJ» oder «nicht hinterlegt» | nie der Schlüssel, auch kein Präfix [A, siehe OP-4] |
| Letzter Test | «erreichbar, 820 ms, 14.12.2026 09:30», «fehlgeschlagen, 14.12.2026 09:30» oder «noch nicht getestet» | |
| Status | siehe 4.3 | Wort plus Symbol |
| Aktionen | «Verbindung testen», «Öffnen» | nur Tenant owner |

### 4.2 Liste «Modellrouten»

| Spalte | Inhalt |
|---|---|
| Name der Route | Alias, z. B. `approved-general` (so erscheint er im Webchat und in der API) |
| Anbieter | Name aus 4.1 |
| Modell | Modellkennung des Anbieters, als Text |
| Erlaubte Datenklassen | Kurzform, z. B. «Person, Kontakt, Finanzdaten (nach Umwandlung)» |
| Limits | «höchstens 2048 Ausgabe-Tokens, 30 Nachrichten, 64 KiB» |
| Status | siehe 4.3 |
| Aktionen | «Öffnen»; in der Detailseite «Route aktivieren» oder «Route deaktivieren» |

Sortierung beider Listen: Status (gestört, aktiv, geprüft, deaktiviert), danach Name. Keine Suche und kein Filter im MVP [A]: erwartet werden weniger als 20 Einträge je Mandant.

### 4.3 Statuswerte (für Anbieter und Routen)

| Status (Wort) | Symbol (Inline-SVG, `currentColor`, `aria-hidden`) | Bedeutung | Abbildung auf Datenmodell-Entwurf [A] |
|---|---|---|---|
| deaktiviert | Kreis mit Querstrich | Es werden keine Anfragen gesendet. Grund steht daneben. | Anbieter `draft`/`disabled`; Route `draft`/`disabled` |
| geprüft | Kreis mit Haken, nicht gefüllt | Vertrag und Region sind dokumentiert, Test bestanden. Noch nicht in Betrieb. | Anbieter `approved` ohne aktive Route; Route `draft` mit erfüllten Voraussetzungen |
| aktiv | gefüllter Kreis mit Haken | Anfragen über diese Route sind erlaubt. | Route `active`; Anbieter `approved` mit mindestens einer aktiven Route |
| gestört | Dreieck mit Ausrufezeichen | Die Route ist freigegeben, aber der letzte Test oder die laufende Überwachung meldet einen Fehler. Anfragen werden abgelehnt, nicht umgeleitet. | abgeleitet, kein gespeicherter Wert (siehe OP-3) |

Begründungstexte neben «deaktiviert» (genau einer, in dieser Rangfolge):

| Bedingung | Text |
|---|---|
| kein Schlüssel hinterlegt | «Schlüssel fehlt» |
| Vertrag nicht «geprüft» | «Vertrag nicht geprüft» |
| Region leer | «Region nicht dokumentiert» |
| noch kein bestandener Test | «Verbindung noch nicht getestet» |
| von Hand abgeschaltet | «von Ihnen deaktiviert am TT.MM.JJJJ» |

Zustandsübergänge einer Route:

```mermaid
stateDiagram-v2
  state "geprüft" as geprueft
  state "gestört" as gestoert
  [*] --> deaktiviert: Route anlegen
  deaktiviert --> geprueft: Vertrag geprüft, Region dokumentiert, Test bestanden
  geprueft --> aktiv: Route aktivieren (Bestätigung)
  aktiv --> gestoert: Test oder Überwachung meldet Fehler
  gestoert --> aktiv: Test bestanden
  aktiv --> deaktiviert: Route deaktivieren
  gestoert --> deaktiviert: Route deaktivieren
  geprueft --> deaktiviert: Vertragsstatus zurückgesetzt oder Schlüssel ersetzt
```

Regel: Nach «Schlüssel ersetzen» gilt der letzte Test als verfallen. Aktive Routen dieses Anbieters wechseln auf «gestört», bis ein neuer Test bestanden ist [A].

## 5. Formulare

Pflichtangaben tragen den Zusatz «(Pflicht)» im Beschriftungstext, freiwillige «(freiwillig)». Kein Sternchen. Hilfetexte stehen dauerhaft unter der Beschriftung und sind über `aria-describedby` verknüpft.

### 5.1 «Anbieter verbinden» (Seite `/routes/providers/new`)

Zwei Gruppen (`fieldset` mit `legend`): «Verbindung» und «Vertrag und Region». Die zweite Gruppe darf beim ersten Speichern leer bleiben; der Anbieter ist dann «deaktiviert».

| Nr. | Beschriftung | Typ | Pflicht | Validierung | Fehlertext am Feld |
|---|---|---|---|---|---|
| 1 | Anbieter | Optionsgruppe: «Anthropic (Claude)», «OpenAI», «Google (Gemini)», «Lokaler Inferenzserver» | ja | genau eine Auswahl | «Bitte wählen Sie einen Anbieter.» |
| 2 | Name | Text, 1 bis 80 Zeichen | ja | nicht leer; je Mandant eindeutig ohne Beachtung der Gross- und Kleinschreibung (409 vom Server) | «Bitte geben Sie einen Namen ein.» / «Diesen Namen gibt es schon. Bitte wählen Sie einen anderen.» |
| 3 | Endpunkt | Auswahlliste aus geprüften Endpunkten zum gewählten Anbieter | ja | Wert aus Liste | «Bitte wählen Sie einen Endpunkt.» |
| 4 | API-Schlüssel | Passwortfeld, `autocomplete="new-password"`, damit der Browser nicht das gespeicherte Passwort der Konsole einsetzt; kein Einblenden nach dem Speichern | ja, ausser bei «Lokaler Inferenzserver» ohne Schlüssel | nicht leer; keine Leerzeichen am Rand; 20 bis 512 Zeichen [A]; keine Formatprüfung auf Anbieter-Präfix im Browser | «Bitte fügen Sie den API-Schlüssel ein.» / «Der Schlüssel ist zu kurz oder zu lang. Bitte kopieren Sie ihn vollständig aus dem Konto des Anbieters.» |
| 5 | Vertragsstatus | Optionsgruppe: «nicht geprüft» (Vorgabe), «in Prüfung», «geprüft» | ja | bei «geprüft» sind Felder 6 bis 9 Pflicht | «Für «geprüft» fehlen Angaben. Bitte füllen Sie die markierten Felder aus.» |
| 6 | Dokumentierte Region (gemäss Vertrag) | Text, höchstens 64 Zeichen | bei «geprüft» | nicht leer | «Bitte tragen Sie die Region ein, die im Vertrag steht.» |
| 7 | Aufbewahrung beim Anbieter (gemäss Vertrag) | Text, höchstens 120 Zeichen [A] | bei «geprüft» | nicht leer | «Bitte tragen Sie ein, wie lange der Anbieter Anfragen aufbewahrt.» |
| 8 | Verweis auf die Vertragsunterlagen | Text, höchstens 200 Zeichen; Aktenzeichen oder Ablageort, kein Datei-Upload | bei «geprüft» | nicht leer; keine Adresse mit Zugangsdaten | «Bitte geben Sie an, wo die Vertragsunterlagen abgelegt sind.» |
| 9 | Bestätigung der Prüfpunkte | Kontrollkästchen-Gruppe, siehe 5.2 | bei «geprüft» | alle angekreuzt | «Bitte bestätigen Sie alle Prüfpunkte oder wählen Sie «in Prüfung».» |

Hilfetexte (wörtlich):

| Feld | Hilfetext |
|---|---|
| Name | «So erscheint der Anbieter in Ihren Listen, zum Beispiel «Claude Büro».» |
| Endpunkt | «Die Liste enthält nur Adressen, die für Ihre Installation geprüft sind. Fehlt ein Endpunkt, wenden Sie sich an den Betrieb.» |
| API-Schlüssel | «Sie erstellen den Schlüssel im Konto des Anbieters. Er sieht etwa so aus: `<präfix>…`. Gateway AI speichert ihn verschlüsselt und zeigt ihn danach nie wieder an.» |
| Dokumentierte Region | «Tragen Sie ein, was in Ihrem Vertrag steht, zum Beispiel «EU» oder «Schweiz». Gateway AI kann diese Angabe technisch nicht überprüfen.» |
| Aufbewahrung | «Zum Beispiel «30 Tage» oder «keine Aufbewahrung gemäss Zusatzvereinbarung».» |

Hinweiskasten über der Gruppe «Vertrag und Region» (wörtlich, `role="note"`, Symbol «i im Kreis» plus Überschrift):

> **Region und Aufbewahrung stehen im Vertrag, nicht im Modellnamen**
> Aus dem Namen eines Modells lässt sich nicht ablesen, in welchem Land Anfragen verarbeitet werden und wie lange der Anbieter sie aufbewahrt. Massgebend sind Ihr Vertrag und die Einstellungen in Ihrem Konto beim Anbieter. Solange Vertrag und Region nicht dokumentiert sind, bleibt der Anbieter deaktiviert.

Bei «Lokaler Inferenzserver» entfällt die Gruppe «Vertrag und Region» nicht stillschweigend: Vertragsstatus zeigt fest «entfällt (eigene Instanz)», Feld 6 ist Pflicht mit Hilfetext «Standort des Servers, zum Beispiel «Serverraum Büro»». Zusatzhinweis: «Auch für die lokale Route gilt eine eigene freigegebene Policy.» [S §03].

Schaltflächen am Ende, in dieser Reihenfolge: «Speichern und Verbindung testen» (gefüllt), «Nur speichern» (umrissen), «Abbrechen» (Textlink zurück zur Liste). Beim Verlassen mit ungespeicherten Angaben fragt ein Dialog nach (9.3).

### 5.2 Prüfpunkte vor der Freigabe (Feld 9, aus §09)

Legende: «Ich bestätige, dass folgende Punkte für diesen Anbieter dokumentiert sind:»

1. «Vertrag und Bedingungen zur Auftragsbearbeitung»
2. «Unterauftragsbearbeiter»
3. «Länder, in denen Anfragen verarbeitet werden und aus denen der Support zugreift»
4. «Aufbewahrung von Anfragen und Missbrauchsprotokollen»
5. «Einstellungen zu Training und Rückmeldungen»
6. «Löschmöglichkeiten»
7. «Grundlage für die Bekanntgabe ins Ausland, falls zutreffend»

Text darunter: «Gateway AI prüft diese Unterlagen nicht. Die Bestätigung wird mit Datum und Ihrer Rolle protokolliert. Dies ist keine Rechtsberatung.»

### 5.3 «Schlüssel ersetzen» (Seite `/routes/providers/<id>/secret`)

| Beschriftung | Pflicht | Validierung | Fehlertext |
|---|---|---|---|
| Neuer API-Schlüssel | ja | wie 5.1 Nr. 4 | wie 5.1 Nr. 4 |

Einleitung: «Der bisherige Schlüssel wird überschrieben und lässt sich nicht zurückholen. Aktive Routen dieses Anbieters gelten als gestört, bis ein neuer Verbindungstest bestanden ist.» Schaltflächen: «Schlüssel ersetzen und testen» (gefüllt), «Abbrechen». Es gibt kein Formular «Schlüssel bearbeiten». Name, Vertragsstatus und Region lassen sich getrennt über «Angaben ändern» anpassen; das Schlüsselfeld ist dort nicht enthalten.

### 5.4 «Route anlegen» (Seite `/routes/new`)

| Nr. | Beschriftung | Typ | Pflicht | Validierung | Fehlertext am Feld |
|---|---|---|---|---|---|
| 1 | Anbieter | Auswahlliste der verbundenen Anbieter mit Status in Worten | ja | Wert aus Liste | «Bitte wählen Sie einen Anbieter.» |
| 2 | Modell | Text, 1 bis 200 Zeichen | ja | nicht leer | «Bitte geben Sie die Modellkennung des Anbieters ein.» |
| 3 | Name der Route | Text, 2 bis 63 Zeichen | ja | nur Kleinbuchstaben, Ziffern, Punkt, Bindestrich, Unterstrich; beginnt mit Buchstabe oder Ziffer; je Mandant eindeutig | «Erlaubt sind Kleinbuchstaben, Ziffern, Punkt, Bindestrich und Unterstrich.» / «Diesen Namen gibt es schon. Bitte wählen Sie einen anderen.» |
| 4 | Erlaubte Datenklassen | Kontrollkästchen je Klasse mit deutscher Bezeichnung gemäss ux-konzept 4.4 | ja | mindestens eine; gesperrte Klassen nicht wählbar | «Bitte wählen Sie mindestens eine Datenklasse.» |
| 5 | Höchstzahl Ausgabe-Tokens je Anfrage | Zahl | ja | ganze Zahl 1 bis 2048 | «Bitte geben Sie eine ganze Zahl von 1 bis 2048 ein.» |

Hilfetexte: Modell: «Die genaue Kennung finden Sie in der Dokumentation des Anbieters. Der Modellname sagt nichts über Region oder Aufbewahrung aus.» Name der Route: «Diesen Namen sehen Ihre Mitarbeitenden im Webchat und Ihre Anwendungen in der API, zum Beispiel `approved-general`.»

Feld 4: Klassen, die die Plattform für externe Routen sperrt (Geheimnisse, besonders schützenswerte Daten, behördliche Identifikatoren [S §03 Standardregeln]), erscheinen angezeigt, nicht ankreuzbar, mit dem Text «Plattform-Mindestregel, nicht änderbar». Die Zuordnung, welche Klassen gesperrt sind, liefert der Server [A, OP-5]. Text unter der Gruppe: «Eine erlaubte Klasse wird nicht im Original gesendet. Es gilt die Umwandlung der aktiven Policy. Umgewandelte Daten können weiterhin Personendaten sein.»

Feste Limits «30 Nachrichten» und «64 KiB» [S §06] werden als Text gezeigt, nicht als Feld. Schaltflächen: «Route speichern» (gefüllt), «Abbrechen». Eine neue Route ist immer «deaktiviert» oder «geprüft», nie sofort «aktiv».

## 6. Verbindungstest

### 6.1 Ablauf

1. Auslöser: «Verbindung testen» in Liste, Detailseite oder als Teil von «Speichern und Verbindung testen».
2. Über der Schaltfläche steht dauerhaft: «Der Test sendet einen festen, erfundenen Satz an den Anbieter. Eigener Text ist nicht möglich. Der Anbieter kann den Test verrechnen.»
3. Der feste Testtext wird als nicht editierbarer Text gezeigt (kein Eingabefeld): «Dies ist ein Verbindungstest. Bitte antworten Sie mit dem Wort Bereit.» [A, Wortlaut]
4. Während des Tests: Schaltfläche trägt «Test läuft …», ist nicht erneut auslösbar (`aria-disabled="true"`), Statusmeldung «Verbindung wird getestet. Das dauert höchstens 30 Sekunden.» [A, Zeitgrenze] in einer Live-Region (`role="status"`). Der Fokus bleibt auf der Schaltfläche.
5. Ergebnis erscheint direkt unter der Schaltfläche und wird einmal über die Live-Region gemeldet. Angezeigt werden nur: Ergebnis in Worten, Antwortzeit in Millisekunden, Zeitpunkt, Kennung der Prüfung (Request-ID mit «Kopieren»). Der Antworttext des Modells wird nicht angezeigt.
6. Der Test durchläuft dieselbe Prüfkette wie jede Anfrage und wird als Admin-Ereignis ohne Inhalt protokolliert [A].

### 6.2 Ergebnis bei Erfolg

> **Verbindung erreichbar** (Symbol Kreis mit Haken)
> Der Anbieter hat in 820 ms geantwortet. Geprüft am 14.12.2026 um 09:30 Uhr.

Folgetext je nach Lage: «Als Nächstes: Dokumentieren Sie Vertrag und Region.» mit Link «Angaben ändern», oder «Als Nächstes: Legen Sie eine Route an.» mit Link «Route anlegen».

### 6.3 Fehlerfälle (Muster: was ist passiert, was bedeutet es, was können Sie tun)

Jede Meldung hat die Überschrift «Verbindungstest fehlgeschlagen» mit Symbol Dreieck mit Ausrufezeichen, darunter die drei Sätze und die Kennung der Prüfung. Die internen Codes sind Vorschläge [A]; der Server liefert nur den Code, nie den Text des Anbieters.

| Code [A] | Was ist passiert | Was bedeutet es | Was können Sie tun |
|---|---|---|---|
| `TEST_AUTH_REJECTED` | «Der Anbieter hat den Schlüssel nicht angenommen.» | «Der Schlüssel ist falsch, abgelaufen oder wurde widerrufen.» | «Erstellen Sie im Konto des Anbieters einen neuen Schlüssel und wählen Sie «Schlüssel ersetzen».» |
| `TEST_MODEL_UNAVAILABLE` | «Der Anbieter kennt das angegebene Modell nicht oder gibt es für Ihr Konto nicht frei.» | «Über diese Route kommen keine Antworten.» | «Prüfen Sie die Modellkennung in der Route und die Freigaben in Ihrem Konto beim Anbieter.» |
| `TEST_QUOTA` | «Der Anbieter hat die Anfrage wegen eines Limits abgelehnt.» | «Ihr Kontingent oder Guthaben beim Anbieter ist ausgeschöpft, oder es kamen zu viele Anfragen in kurzer Zeit.» | «Prüfen Sie Guthaben und Limits im Konto des Anbieters. Testen Sie in einigen Minuten erneut.» |
| `TEST_TIMEOUT` | «Der Anbieter hat nicht innerhalb von 30 Sekunden geantwortet.» | «Die Verbindung ist zurzeit nicht verlässlich.» | «Testen Sie in einigen Minuten erneut. Bleibt der Fehler, sehen Sie auf der Statusseite des Anbieters nach.» |
| `TEST_UNREACHABLE` | «Gateway AI konnte den Anbieter nicht erreichen.» | «Die Adresse ist nicht erreichbar oder der ausgehende Zugriff ist für diesen Endpunkt nicht freigegeben.» | «Wenden Sie sich mit der Kennung der Prüfung an den Betrieb.» |
| `TEST_BAD_RESPONSE` | «Der Anbieter hat in einer Form geantwortet, die Gateway AI nicht verarbeiten kann.» | «Die Route lässt sich so nicht nutzen.» | «Prüfen Sie, ob Anbieter und Endpunkt zusammenpassen. Wenden Sie sich sonst mit der Kennung der Prüfung an den Betrieb.» |
| `TEST_CHECK_UNAVAILABLE` | «Die lokale Prüfung von Gateway AI war nicht verfügbar. Es wurde nichts an den Anbieter gesendet.» | «Solange die Prüfung fehlt, sendet Gateway AI keine Anfragen.» | «Testen Sie in einigen Minuten erneut. Bleibt der Fehler, wenden Sie sich an den Betrieb.» |
| `TEST_NO_SECRET` | «Für diesen Anbieter ist kein Schlüssel hinterlegt.» | «Ohne Schlüssel ist kein Test möglich.» | «Wählen Sie «Schlüssel ersetzen» und fügen Sie den Schlüssel ein.» |

Ein fehlgeschlagener Test ändert keine Angaben und löscht keinen Schlüssel. Es gibt keine automatische Wiederholung [S §06].

## 7. Aktivieren und Deaktivieren

| Aktion | Voraussetzung | Bestätigung (Dialogtitel, Text, Schaltflächen) |
|---|---|---|
| Route aktivieren | Anbieter: Vertrag «geprüft» oder «entfällt», Region dokumentiert, Schlüssel hinterlegt (falls nötig), letzter Test bestanden | «Route aktivieren?» · «Ab sofort darf Gateway AI Anfragen über «<Route>» an «<Anbieter>» senden. Dokumentierte Region gemäss Vertrag: <Region>. Diese Angabe ist technisch nicht überprüft.» · «Route aktivieren» / «Abbrechen» |
| Route deaktivieren | keine | «Route deaktivieren?» · «Anfragen über «<Route>» werden ab sofort abgelehnt. Es gibt keine automatische Ausweichroute.» · «Route deaktivieren» / «Abbrechen» |
| Anbieter deaktivieren | keine | «Anbieter deaktivieren?» · «Alle <n> Routen dieses Anbieters werden deaktiviert. Der Schlüssel bleibt hinterlegt.» · «Anbieter deaktivieren» / «Abbrechen» |

Fehlt eine Voraussetzung, steht an der Stelle der Schaltfläche: «Diese Route lässt sich noch nicht aktivieren. Es fehlt: <Begründung aus 4.3>.» mit Link zum fehlenden Schritt. Nach jeder Aktion erscheint eine Statusmeldung («Die Route «<Route>» ist jetzt aktiv.») und der Fokus liegt auf der Seitenüberschrift der Detailseite. Löschen von Anbietern oder Routen ist nicht Teil des MVP [A]: Audit-Einträge verweisen auf Routen.

## 8. Zustände

| Zustand | Anzeige (wörtlich) | Nächster Schritt |
|---|---|---|
| Leer, Anbieter | Überschrift «Noch kein Anbieter verbunden». Text: «Verbinden Sie zuerst einen Anbieter. Sie brauchen dafür einen API-Schlüssel aus Ihrem Konto beim Anbieter und Ihre Vertragsunterlagen.» | Schaltfläche «Anbieter verbinden» |
| Leer, Routen (Anbieter vorhanden) | Überschrift «Noch keine Route angelegt». Text: «Ohne Route kann niemand ein Modell nutzen.» | Schaltfläche «Route anlegen» |
| Leer, Routen (kein Anbieter) | Text: «Routen legen Sie an, sobald ein Anbieter verbunden ist.» | Link «Anbieter verbinden» |
| Lädt | Tabellenkopf sichtbar, darunter «Anbieter und Routen werden geladen.» als `role="status"`; reservierte Höhe, keine Animation ausser dezentem Platzhalter, bei `prefers-reduced-motion` statisch | nach 10 Sekunden zusätzlich «Das dauert länger als üblich.» mit «Erneut laden» |
| Fehler beim Laden | Überschrift «Die Liste konnte nicht geladen werden». Text: «Gateway AI hat keine Antwort vom Server erhalten. Ihre Einstellungen sind unverändert.» Kennung der Anfrage | Schaltfläche «Erneut laden»; Text «Bleibt der Fehler, wenden Sie sich an den Betrieb.» |
| Fehler beim Speichern (Server) | Zusammenfassung oben: «Die Angaben wurden nicht gespeichert. Der Server hat die Anfrage nicht verarbeitet. Ihre Eingaben sind noch da. Den API-Schlüssel müssen Sie erneut einfügen.» | «Erneut speichern» |
| Zwischenzeitlich geändert (412) | «Jemand hat diesen Eintrag inzwischen geändert. Ihre Änderung wurde nicht gespeichert.» | «Aktuellen Stand laden» |
| Fehlende Berechtigung, nur Lesen | Hinweis unter dem Seitentitel: «Sie können Anbieter und Routen ansehen, aber nicht ändern. Änderungen nimmt die Inhaberin oder der Inhaber des Mandanten vor.» Aktionsschaltflächen fehlen | keine Aktion nötig |
| Fehlende Berechtigung, kein Zugriff (Direktaufruf) | Überschrift «Kein Zugriff». Text: «Für diese Seite fehlt Ihnen die Berechtigung. Es wurden keine Daten geladen.» | Link «Zur Startseite»; Text «Wenden Sie sich an die Inhaberin oder den Inhaber des Mandanten.» |
| Sitzung abgelaufen | gemäss ux-konzept 7.4 (UX-111) | «Neu anmelden» |
| Eintrag nicht gefunden (404, auch fremder Mandant) | Überschrift «Eintrag nicht gefunden». Text: «Diesen Anbieter oder diese Route gibt es nicht oder nicht mehr.» | Link «Zurück zur Liste» |

Regel zum Schlüsselfeld: Nach jedem fehlgeschlagenen Speichern ist das Passwortfeld leer und trägt den Feldhinweis «Bitte fügen Sie den Schlüssel erneut ein.» Der Schlüssel wird nie im Browser zwischengespeichert.

## 9. Bedienung und Barrierefreiheit (Ziel WCAG 2.2 AA)

### 9.1 Tab-Reihenfolge

Die Reihenfolge folgt dem Dokument, ohne positive `tabindex`-Werte.

1. Liste: Sprunglink, Navigation, Seitentitel (nicht fokussierbar), «Anbieter verbinden», Tabelle Anbieter zeilenweise (Name-Link, «Verbindung testen», «Öffnen»), «Route anlegen», Tabelle Routen zeilenweise.
2. Formular 5.1: Fehlerzusammenfassung (nur wenn vorhanden), Felder 1 bis 9 in Tabellenreihenfolge, «Speichern und Verbindung testen», «Nur speichern», «Abbrechen».
3. Optionsgruppen: Tab führt in die Gruppe, Pfeiltasten wechseln die Auswahl. Kontrollkästchen: je ein Tab-Halt, Leertaste schaltet um.
4. Alle Aktionen sind echte Schaltflächen oder Links; Enter und Leertaste lösen Schaltflächen aus. Keine Aktion nur per Zeigen oder Ziehen.

### 9.2 Fokusführung

| Ereignis | Fokus danach |
|---|---|
| Seite geöffnet | Seitenüberschrift (`tabindex="-1"`), Seitentitel im Dokument gesetzt |
| Absenden mit Fehlern | Fehlerzusammenfassung (`role="alert"`, Überschrift «Bitte korrigieren Sie <n> Angaben»); jeder Eintrag ist ein Link zum Feld |
| Speichern erfolgreich | Seitenüberschrift der Detailseite; Statusmeldung «Der Anbieter «<Name>» wurde gespeichert.» |
| Test gestartet und beendet | bleibt auf «Verbindung testen»; Ergebnis über Live-Region |
| Dialog geschlossen | auslösende Schaltfläche; existiert sie nicht mehr, die Seitenüberschrift |

### 9.3 Dialoge

Dialoge gibt es nur für die Bestätigungen aus Abschnitt 7 und für «Ungespeicherte Angaben verwerfen?» (Text: «Ihre Eingaben auf dieser Seite gehen verloren.» Schaltflächen «Verwerfen» / «Weiter bearbeiten»). Jeder Dialog ist modal, hat einen Titel als zugänglichen Namen, hält den Fokus im Dialog, schliesst mit Esc ohne Wirkung und setzt den ersten Fokus auf «Abbrechen» beziehungsweise «Weiter bearbeiten». Die bestätigende Schaltfläche nennt die Handlung, nie nur «OK».

### 9.4 Prüfpunkte

| Nr. | Anforderung | WCAG 2.2 |
|---|---|---|
| A1 | Jedes Feld hat eine dauerhaft sichtbare Beschriftung über dem Feld; kein Platzhaltertext als Beschriftung | 3.3.2, 1.3.1 |
| A2 | Fehler stehen am Feld (Text mit Symbol, verknüpft über `aria-describedby`, Feld mit `aria-invalid="true"`) und in der Zusammenfassung; Eingaben bleiben erhalten, ausser dem Schlüssel | 3.3.1, 3.3.3 |
| A3 | Status, Vertragsstatus und Testergebnis als Wort plus Symbol; Symbole sind `aria-hidden`, die Bedeutung steht im Text | 1.4.1, 1.1.1 |
| A4 | Text 4.5:1, Symbole, Feldränder und Fokusring 3:1, in hellem und dunklem Schema gemessen; Fokusring 3 px mit 3 px Abstand | 1.4.3, 1.4.11, 2.4.7 |
| A5 | Schaltflächen und Felder mindestens 48 px hoch, Aktionen in Tabellenzeilen mindestens 44 px, 8 px Abstand | 2.5.8 |
| A6 | Listen sind echte Tabellen mit `caption` und Kopfzellen; unter 768 px Karten mit Beschriftung je Wert als Definitionsliste | 1.3.1, 1.4.10 |
| A7 | Bestätigung vor Aktivieren, Deaktivieren und Ersetzen des Schlüssels | 3.3.4 |
| A8 | Statusmeldungen über Live-Regionen, ohne Fokuswechsel; fixierte Kopfzeile verdeckt den Fokus nicht | 4.1.3, 2.4.11 |
| A9 | Schlüsselfeld erlaubt Einfügen aus der Zwischenablage und aus Passwortverwaltern | 3.3.8 |
| A10 | Hilfe und Hinweiskasten stehen auf jeder Seite an derselben Stelle | 3.2.6 |

## 10. Verhalten je Breite

| Element | 1280 px | 768 px | 390 px |
|---|---|---|---|
| Navigation | seitlich, dauerhaft | als Menü (unter 1024 px gemäss ux-konzept 9) | als Menü |
| Listen | Tabellen mit allen Spalten | Tabelle Anbieter ohne Spalte «Letzter Test» (steht in der Detailseite); Tabelle Routen ohne «Limits» | je Eintrag eine Karte: Name als Überschrift, Status direkt darunter, übrige Werte als Paare «Beschriftung: Wert», Aktionen untereinander in voller Breite |
| Hauptaktion | rechts neben der Bereichsüberschrift | rechts neben der Bereichsüberschrift | unter der Bereichsüberschrift, volle Breite |
| Formulare | einspaltig, höchstens 640 px breit | einspaltig | einspaltig, Seitenrand 20 px; Schaltflächen untereinander, Hauptaktion zuerst |
| Hinweiskasten | über der Feldgruppe, volle Formularbreite | gleich | gleich, nie eingeklappt |
| Dialoge | mittig, höchstens 560 px | mittig | volle Breite mit 20 px Rand, Schaltflächen untereinander |
| Testergebnis | unter der Schaltfläche | gleich | gleich; Kennung der Prüfung bricht um |

Auf keiner Breite fehlt eine Funktion. Kein horizontales Scrollen ausser in Tabellen ab 768 px. Zoom 200 % und Umbruch bei 320 px gemäss ux-konzept 8.2. Abnahme bei 1280 px hell und dunkel, 768 px hell, 390 px hell und dunkel.

## 11. Änderungsvorschläge und Abhängigkeiten

| ID | Gegenstand | Begründung | Folge |
|---|---|---|---|
| ÄV-1 | P05 nennt für das MVP zwei Adapter (OpenAI-kompatibel extern, OpenAI-kompatibel lokal). Dieses Formular bietet vier Anbieter an, davon Anthropic und Google mit eigener Schnittstelle. | Charter Abschnitt 9 verlangt Anthropic, OpenAI, Google und weitere über schmale Adapter je Anbieter. | P05 und `adapter_type` (CHECK im Datenmodell-Entwurf) erweitern. Bis zum Entscheid zeigt die Auswahl nur Anbieter, deren Adapter in der Installation vorhanden ist; andere erscheinen nicht (kein ausgegrauter Eintrag ohne Erklärung). |
| ÄV-2 | §06 kennt nur `GET/POST /api/v1/provider-configs`. Es fehlen Endpunkte für Routen, Verbindungstest, Schlüssel ersetzen, Statuswechsel und die Liste geprüfter Endpunkte. | Ohne sie sind 5.3, 5.4, 6 und 7 nicht umsetzbar (bereits GAP-API-01 im API-Vertrag). | API-Vertrag ergänzen; Fehlercodes aus 6.3 dort festlegen. |
| ÄV-3 | §05 `provider_configs` hat kein Feld für Vertragsstatus, Aufbewahrung und Prüfpunkte; `model_routes` kein Feld für Limits. | §07 verlangt «Vertragsstatus» und «Limits» als Bildschirminhalt, §09 die Dokumentation vor Freigabe. | Datenmodell um `contract_status`, `retention_claim`, `checklist_confirmed_at`, `max_output_tokens` ergänzen (Namen als Vorschlag). |

## Offene Punkte

| ID | Frage | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Wer darf eine Route aktivieren: der Tenant owner allein oder erst nach Freigabe durch eine zweite Person? §04 verlangt die zweite Person nur für Lockerungen von Policies. | a) Tenant owner allein; b) zweite Freigabe wie bei Policies | a) für den Pilot, mit Admin-Ereignis; b) prüfen, sobald Mandanten mehr als eine berechtigte Person haben |
| OP-2 | Woher kommt die Liste geprüfter Endpunkte, besonders für den lokalen Inferenzserver bei Installation beim Kunden? | a) Betrieb pflegt Register; b) Tenant owner erfasst Adresse mit Prüfung gegen Sperrliste | a); b) widerspricht §02 Lifecycle 6 ohne zusätzliche Schutzmassnahmen |
| OP-3 | Quelle des Status «gestört»: nur letzter Test von Hand oder zusätzlich laufende Überwachung (§08 Providerstatus)? | a) nur Test; b) Test plus Überwachung | b), sobald die Kennzahl vorliegt; bis dahin a) mit Zeitstempel |
| OP-4 | Soll nach dem Speichern ein kurzer Wiedererkennungsteil des Schlüssels (letzte vier Zeichen) gezeigt werden? §07 sagt «keine Secret-Anzeige nach Erstellung». | a) nichts anzeigen; b) letzte vier Zeichen | a), entspricht dem Wortlaut der Spezifikation |
| OP-5 | Bedeutung von «erlaubte Klassen» je Route gegenüber den Regeln der Policy und Rangfolge der Klassen (im Datenmodell-Entwurf bereits als offen vermerkt). | a) Route begrenzt, Policy entscheidet innerhalb; b) nur Policy | a); Wortlaut der Hilfetexte in 5.4 nach Entscheid prüfen |
| OP-6 | Durchläuft der Verbindungstest die volle Prüfkette und verursacht er Kosten, die in «Nutzung und Kosten» erscheinen? | a) ja, als eigene Zeile «Verbindungstests»; b) nicht ausgewiesen | a) |
| OP-7 | Englische Fassung aller Texte dieses Dokuments (§07: Deutsch und Englisch zum Start) fehlt. | nach Freigabe der deutschen Texte übersetzen | im Textkatalog nachziehen |
| OP-8 | Wortlaut zu Vertrag, Region und Prüfpunkten (5.1, 5.2) ist ein technischer Entwurf. | rechtliche Prüfung erforderlich | vor Pilot prüfen lassen |
