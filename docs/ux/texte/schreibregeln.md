# Schreibregeln und Schlüsselschema für die Texte von Gateway AI

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 (Navigation, User Journey, UX Acceptance), §06 Fehlervertrag, §12 Definition of Done; UX-Konzept Abschnitte 3 bis 5 und 9 (UX-004, UX-005, T-UX-18); Team-Charter Abschnitt 12

## 1. Zweck und Geltung

Dieses Dokument legt fest, wie Texte für Gateway AI geschrieben und in den Textkatalogen abgelegt werden. Es gilt für die Oberfläche (Webchat und Verwaltung), für Systemmeldungen und E-Mails der Anwendung sowie sinngemäss für Website- und Kundentexte. Es übernimmt den LeLu-Hausstil (Charter Abschnitt 12, `DESIGN-GRUNDSAETZE.md`) und die Vorgaben aus `docs/ux/ux-konzept.md` und verfeinert sie; es ersetzt sie nicht. Verbindliche Begriffe stehen künftig in `glossar.md` im selben Verzeichnis; die Datei entsteht in einem eigenen Arbeitspaket und liegt noch nicht vor. Bis dahin gelten die Begriffe aus UX-Konzept 4.4 und aus diesem Dokument. Bei Widerspruch gilt: Sicherheitsvorgaben der Spezifikation, dann Charter, dann dieses Dokument.

Regeln tragen die Kennung `SR-nn`. Kennzeichnung: **[S]** Aussage der Spezifikation oder des Charters, **[V]** Festlegung dieses Dokuments, **[A]** Annahme.

## 2. Grundregeln

| Nr. | Regel | Quelle |
|---|---|---|
| SR-01 | Jeder Text sagt zuerst, was passiert ist oder was die Person tun kann. Erklärungen folgen danach. | [S] Charter 12 |
| SR-02 | Kurze Sätze, ein Gedanke pro Satz. Richtwert: höchstens 20 Wörter je Satz, höchstens 3 Sätze je Meldung. | [V] |
| SR-03 | Deutsch: Schweizer Hochdeutsch, «ss» statt scharfem S (Eszett), Umlaute normal, konsequent Sie/Ihr. Kein Du, kein «man», kein «wir» für das System. | [S] Charter 12 |
| SR-04 | Aktiv und konkret schreiben. Das Verb nennt die Handlung («Kürzen Sie den Text»), nicht den Vorgang («Eine Kürzung ist erforderlich»). | [V] |
| SR-05 | Keine Emojis und keine Piktogramm-Zeichen, auch nicht in Schaltflächen, Titeln, Listen oder E-Mails. Erlaubt sind die einfachen Pfeile ← ↑ → ↓ sowie © und ®. | [S] Charter 12 |
| SR-06 | Kein Ausrufezeichen. Dringlichkeit entsteht durch den Inhalt und die Stellung des Textes, nicht durch Satzzeichen oder Grossschreibung ganzer Wörter. | [S] Charter 12 |
| SR-07 | Deutsche Wörter, wo es sie gibt. Zulässige Fachwörter: API, Gateway, Token, Prompt, Login. Weitere Ausnahmen nur über das Glossar. | [S] Charter 12 |
| SR-08 | Ein Begriff für eine Sache. Wer «Richtlinie» schreibt, schreibt nicht an anderer Stelle «Regelwerk» oder «Policy». Massgeblich ist `glossar.md`. | [V] |
| SR-09 | Technische Kennungen (BLOCK, CH_ID, HTTP-Status, Fehlercodes) erscheinen nicht im Fliesstext für Mitarbeitende. Sie stehen höchstens ergänzend in Verwaltungsansichten und Exporten. Klartextnamen liefert der Katalog `begriffe`. | [V], UX-Konzept 4.4 |
| SR-10 | Kein Text enthält Rohwerte: keine Eingaben, keine Treffertexte, keine Fehlertexte von Anbietern, keine internen Details. Gezeigt werden Kategorien mit Anzahl und die Referenz der Anfrage. | [S] §07 User Journey 3, §06 Fehlervertrag |
| SR-11 | Nichts versprechen, was die Spezifikation nicht deckt. Aussagen zur Funktionsweise sind nachprüfbar und nennen die Grenze («Die Erkennung ist nicht lückenlos»). | [S] Charter 3 und 12 |
| SR-12 | Offen sagen, was abgedeckt ist: Geprüft werden nur Anfragen, die über das Gateway laufen. Die eigenen Apps der Anbieter sind nicht abgedeckt. | [S] Charter 9, §01 |
| SR-13 | Kein Text erklärt, wie sich eine Sperre umgehen lässt, und keine Schaltfläche bietet es an. | [S] §07 User Journey 3 |
| SR-14 | Anbieter-, Modell- und Personennamen stehen nie fest im Text, sondern als Platzhalter. Beispiele sind synthetisch (E-Mail nur mit reservierten Domains, keine Schlüssel im echten Format). | [S] Charter 11 |
| SR-15 | Zahlen, Fristen und Beträge konkret und formatiert (Abschnitt 8). Keine Angaben wie «in Kürze» oder «einige», wenn ein Wert bekannt ist. | [S] Charter 12 |
| SR-16 | Höflich ohne Umweg: «Bitte» höchstens einmal je Meldung, kein «leider», kein «Ups», keine Entschuldigungsformeln, keine Schuldzuweisung. | [S] Charter 12 |
| SR-17 | Keine internen Entwurfsnotizen, Ticketnummern oder Platzhaltertexte («Lorem ipsum», «TODO») in Katalogen. | [S] Design-Grundsätze |
| SR-18 | Information nie nur über Farbe oder Symbol. Jeder Zustand hat einen Text, der auch vorgelesen verständlich ist. | [S] Charter 12 |

## 3. Verbotene Wörter, Floskeln und Werbeaussagen

### 3.1 Werbeaussagen (in jedem Text verboten)

| Verboten | Stattdessen zulässig |
|---|---|
| «100% anonym», «anonymisiert» als Zusage | «Erkannte Personendaten werden vor dem Versand durch Platzhalter ersetzt.» |
| «DSGVO-zertifiziert», «zertifiziert», Hinweise auf Zertifikate | keine Aussage; Zertifizierungen werden nicht behauptet |
| «alle KI-Nutzung geschützt», «vollständig geschützt» | «Geprüft werden Anfragen, die über dieses Gateway laufen.» |
| «garantiert sicher», «garantiert» | «Ohne erfolgreiche Prüfung wird nichts übermittelt.» |
| «rechtssicher» | keine Aussage; rechtliche Prüfung bleibt Sache der Organisation |
| «datenschutzkonform» ohne Einschränkung | Beschreibung der Funktion mit Grenze: «Die Erkennung ist nicht lückenlos.» |
| Marktführerschaft, Vergleiche ohne Beleg | weglassen |

Englische Entsprechungen sind ebenso verboten: "100% anonymous", "certified", "guaranteed", "fully protected", "compliant" ohne Einschränkung, "legally safe".

### 3.2 Floskeln und Stilfiguren

| Verboten | Grund |
|---|---|
| «In der heutigen digitalen Welt», «Tauchen Sie ein», «Wir freuen uns, Ihnen … präsentieren zu dürfen» | Einstieg ohne Inhalt |
| «revolutionär», «nahtlos», «mühelos», «ganzheitlich», «Game-Changer», «auf das nächste Level», «entfesseln»; «innovativ» ohne Beleg | Werbewort ohne prüfbare Aussage |
| Dauerfigur «nicht nur …, sondern auch …» | bläht auf; die zwei Aussagen einzeln nennen |
| Dreierketten aus Adjektiven («schnell, sicher, einfach») | keine prüfbare Aussage |
| rhetorische Frage als Einstieg | die Antwort direkt schreiben |
| Ausrufezeichen, Gedankenstrich-Kaskaden | SR-06; Sätze trennen |
| leere Schlusssätze («Zusammenfassend lässt sich sagen …») | wiederholt nur |
| «Ups», «Oh nein», «leider», «Etwas ist schiefgelaufen» | sagt nicht, was passiert ist |
| «einfach», «nur», «schnell» als Füllwort vor einer Handlung | wertet; bei Misserfolg wirkt es als Vorwurf |

Englisch gilt sinngemäss: kein "seamless", "effortless", "revolutionary", "unlock", "Oops", "Something went wrong", kein "simply" oder "just" vor einer Handlung.

## 4. Fehlermeldungen und Zustände

**SR-20 [S]** Jede Fehler- und Sperrmeldung beantwortet drei Fragen in dieser Reihenfolge:

1. **Was ist passiert?** Titel als vollständige Aussage, bei Anfragen mit dem Versandstand vorab («Nicht gesendet: …», «Antwort zurückgehalten: …»).
2. **Was bedeutet es?** Folge für die Person und ihre Daten («Es wurde nichts an das Modell übermittelt.»).
3. **Was kann die Person jetzt tun?** Genau eine empfohlene Handlung, höchstens eine zweite als Ausweg.

Im Katalog sind das drei Schlüssel: `.title`, `.body`, `.action` (Abschnitt 7).

| Nr. | Regel |
|---|---|
| SR-21 | Der Versandstand wird immer genannt, wenn eine Anfrage betroffen ist: nichts übermittelt, bereits übermittelt oder unbekannt. Unbekanntes wird als unbekannt bezeichnet (UX-Konzept 4.3). |
| SR-22 | Keine Schuldzuweisung. Nicht «Sie haben … falsch eingegeben», sondern den Zustand und die Korrektur nennen. |
| SR-23 | Die Oberfläche zeigt eigene Katalogtexte je Fehlercode, nie `error.message` des Servers und nie Texte des Anbieters (UX-Konzept 4.3). |
| SR-24 | Jede Fehler- und Sperrkarte endet mit der Referenz `{request_id}` und der Aktion «Kopieren». Die Referenz enthält keine Inhalte. |
| SR-25 | Wartezeiten und Limits als Zahl über Platzhalter, nie als «später» oder «bald», wenn der Wert vorliegt. Steht die Zahl im Satz, ist der Text ein Mehrzahlpaar mit `{count}` (SR-57), damit kein «1 Sekunden» entsteht: `…retry_in_one` = «Versuchen Sie es in {count} Sekunde erneut.», `…retry_in_other` = «… in {count} Sekunden erneut.». |
| SR-26 | Leerzustand: sagt, dass noch nichts vorhanden ist, und nennt den ersten Schritt. Wer nur lesen darf, bekommt keinen Schritt angeboten, den die Rolle nicht erlaubt. |
| SR-27 | Ladezustand: ein Satz im Präsens («Die Daten werden geladen.»). Dauert es spürbar länger, folgt ein Hinweis mit Handlung. Keine Auslassungspunkte als Animationsersatz im Text. |
| SR-28 | 404 und «Kein Zugriff»: sagen, dass nichts verändert und nichts geladen wurde, und führen zur Startseite. Ein 404 verrät nicht, ob eine fremde Ressource existiert (§06: 404 für fremde Ressourcen). |
| SR-29 | Feldfehler stehen am Feld und in einer Zusammenfassung; der Text nennt die Korrektur. Eingaben bleiben erhalten, und der Text sagt das. |

## 5. Bausteine der Oberfläche

| Nr. | Baustein | Regel | Beispiel |
|---|---|---|---|
| SR-30 | Schaltfläche | Verb oder Verb mit Objekt, höchstens drei Wörter, ohne Punkt. Die Beschriftung nennt die Folge, nicht «OK» oder «Ja». | «Schlüssel erstellen», «Endgültig löschen» |
| SR-31 | Standardschaltflächen | Für wiederkehrende Aktionen immer die Texte aus `allgemein.button.*`: Speichern, Abbrechen, Zurück, Löschen, Bestätigen, Schliessen, Weiter. | `allgemein.button.save` |
| SR-32 | Seitentitel | Substantiv oder kurze Wortgruppe, ohne Punkt, Satzschreibung. | «Richtlinien» |
| SR-33 | Bestätigungsdialog | Titel als Frage mit dem Namen des Gegenstands. Text nennt die Folge und ob sie umkehrbar ist. Die Hauptschaltfläche wiederholt das Verb des Titels; daneben steht «Abbrechen». | «{name} löschen?» → «Endgültig löschen» |
| SR-34 | Erfolgsmeldung | Ein Satz im Perfekt oder Zustandspassiv mit Gegenstand. Kein Lob, kein «Erfolgreich». | «Die Änderungen sind gespeichert.» |
| SR-35 | Feldbeschriftung | Dauerhaft sichtbar, Substantiv, ohne Doppelpunkt im Katalogtext. Hilfetext als eigener Schlüssel. Ein Platzhaltertext im Feld ersetzt nie die Beschriftung. | «Bezeichnung» |
| SR-36 | Hinweistext | Erst die Tatsache, dann die Folge für die Person. Höchstens drei Sätze; längere Erklärungen gehören auf eine Hilfeseite. | `chat.device_notice` im UX-Konzept 4.5 |
| SR-37 | Link | Der Linktext nennt das Ziel. Kein «hier», kein «mehr». | «Nutzungshinweise lesen» |
| SR-38 | Zugänglicher Name | Bedienelemente ohne sichtbaren Text (nur Symbol) erhalten einen eigenen Schlüssel mit vollständiger Bezeichnung. | `allgemein.nav.menu.open` |

Satzzeichen: Ganze Sätze enden mit Punkt. Schaltflächen, Titel, Feldbeschriftungen, Tabellenköpfe und Navigationseinträge haben keinen Punkt. Anführungszeichen im Deutschen sind Guillemets («…»), im Englischen doppelte Anführungszeichen. Platzhalter der Privacy Engine wie `[PERSON_1]` werden unverändert und nie übersetzt gezeigt.

## 6. Beispiele: so nicht / so

Alle Beispiele stammen aus dem Produktkontext und sind synthetisch. Die Spalte «so nicht» zeigt Texte, die in keinem Katalog stehen dürfen; wo ein Ausrufezeichen oder Emoji gemeint ist, steht es in Worten.

| Nr. | So nicht | So | Verletzte Regel |
|---|---|---|---|
| B-01 | Ups, da ist etwas schiefgelaufen (mit Ausrufezeichen) | Die Daten konnten nicht geladen werden. Es wurde nichts verändert. Versuchen Sie es erneut. | SR-06, SR-16, SR-20 |
| B-02 | Ihre Anfrage wurde aus Sicherheitsgründen abgelehnt. | Nicht gesendet: Ihre Organisation sperrt diese Art von Inhalt. Es wurde nichts an das Modell übermittelt. Entfernen oder verallgemeinern Sie die betroffenen Angaben. | SR-20, SR-21 |
| B-03 | Fehler 503: PRIVACY_UNAVAILABLE | Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar. Ohne Prüfung wird nichts übermittelt. Versuchen Sie es später erneut. | SR-09, SR-20 |
| B-04 | Ihre Daten sind bei uns 100% anonym und garantiert sicher. | Erkannte Personendaten werden vor dem Versand durch Platzhalter ersetzt. Die Erkennung ist nicht lückenlos. | SR-11, Abschnitt 3.1 |
| B-05 | Gateway AI schützt Ihre gesamte KI-Nutzung. | Gateway AI prüft nur Anfragen, die über dieses Gateway laufen. Die eigenen Apps der Anbieter sind nicht abgedeckt. | SR-12 |
| B-06 | Sie haben eine ungültige AHV-Nummer eingegeben. | Im Text wurde erkannt: Behördliche Identifikatoren 1. Entfernen Sie die Angabe und senden Sie den Text erneut. | SR-10, SR-22 |
| B-07 | Es wurden möglicherweise einige sensible Elemente gefunden. | Vor dem Versand ersetzt: Personennamen 2, Kontaktangaben 1. | SR-15 |
| B-08 | Zu viele Anfragen. Bitte versuchen Sie es später noch einmal. | Zu viele Anfragen. Es wurde nichts übermittelt. Versuchen Sie es in {count} Sekunden erneut. (Mehrzahlpaar, Form `_other`) | SR-21, SR-25 |
| B-09 | Schlüssel wurde erfolgreich generiert (mit Häkchen-Symbol) | Schlüssel erstellt. Dieser Schlüssel wird nur jetzt angezeigt. Er lässt sich später nicht mehr abrufen. | SR-05, SR-34 |
| B-10 | Sind Sie sicher? Ja / Nein | «{name}» löschen? Der Eintrag wird endgültig gelöscht. Das lässt sich nicht rückgängig machen. Schaltflächen: «Endgültig löschen», «Abbrechen» | SR-30, SR-33 |
| B-11 | Keine Daten. | Hier gibt es noch keine Einträge. Sobald ein Eintrag angelegt ist, erscheint er in dieser Liste. Schaltfläche: «Ersten Eintrag anlegen» | SR-26 |
| B-12 | Lädt … | Die Daten werden geladen. | SR-27 |
| B-13 | 404 – Hier gibt es nichts zu sehen. | Seite nicht gefunden. Diese Seite gibt es nicht, oder sie ist für Ihr Konto nicht sichtbar. Es wurde nichts verändert. Schaltfläche: «Zur Startseite» | SR-28 |
| B-14 | Nahtlose Integration mit allen führenden KI-Anbietern, schnell, sicher und einfach. | Anfragen laufen über die API der Anbieter, die Ihre Organisation freigegeben hat. Anbieter und Region wechseln nie ohne Ihre Freigabe. | Abschnitt 3.2, SR-11 |
| B-15 | Die Policy wurde nicht nur gespeichert, sondern auch zur Freigabe vorgelegt. | Version {version} ist gespeichert. Aktiv wird sie erst mit der Freigabe. | Abschnitt 3.2, SR-08 |
| B-16 | Klicken Sie hier für weitere Informationen. | Nutzungshinweise lesen | SR-37 |
| B-17 | Trotzdem senden | (keine solche Schaltfläche) «Text bearbeiten» | SR-13 |
| B-18 | Die Aktion PSEUDONYMIZE wurde auf 2 Entitäten vom Typ PERSON angewendet. | Vor dem Versand ersetzt: Personennamen 2. Auch ersetzte Texte können Rückschlüsse auf Personen zulassen. | SR-09, SR-11 |
| B-19 | Die Verbindung zu claude-prod-eu ist fehlgeschlagen: upstream connect error | Das Modell hat keine verwertbare Antwort geliefert. Ihre geprüfte Anfrage wurde möglicherweise bereits übermittelt. Referenz: {request_id} | SR-10, SR-14, SR-21, SR-23 |
| B-20 | Bitte füllen Sie bitte alle Pflichtfelder korrekt aus. | 2 Angaben fehlen oder sind ungültig. Ihre Eingaben sind erhalten geblieben. Korrigieren Sie die markierten Felder und speichern Sie erneut. | SR-16, SR-29 |

## 7. Schlüsselschema der Textkataloge

### 7.1 Dateien

| Nr. | Regel |
|---|---|
| SR-40 | Ein Katalog je Bereich und Sprache: `<bereich>.de.json` und `<bereich>.en.json` in `docs/ux/texte/`. Die Dateien sind Entwürfe; ins Bundle (`apps/web`) gelangen sie erst nach dem Phasentor. |
| SR-41 | Jede Datei ist gültiges JSON in UTF-8 ohne BOM: ein flaches Objekt Schlüssel → Text. Keine Verschachtelung, keine Arrays, keine Zahlen, keine leeren Texte, keine Kommentare. |
| SR-42 | Texte enthalten kein HTML und kein Markdown. Hervorhebung und Zeilenumbruch entstehen im Layout; braucht ein Text zwei Absätze, sind es zwei Schlüssel. |
| SR-43 | Ein Schlüssel ist ein vollständiger Text. Sätze werden nie aus Teilschlüsseln zusammengesetzt, weil die Wortstellung je Sprache abweicht. |

### 7.2 Aufbau der Schlüssel

Form: `bereich.gruppe.element`, bei Bedarf mit einem vierten Segment für Variante oder Zustand (`bereich.gruppe.element.variante`).

| Nr. | Regel | Beispiel |
|---|---|---|
| SR-44 | Klein, Punkt-getrennt, je Segment snake_case aus `a–z`, `0–9`, `_`. Drei oder vier Segmente. | `chat.send.button` |
| SR-45 | Erstes Segment = Bereich der Datei (Bindestrich im Dateinamen wird zum Unterstrich). Kein Schlüssel steht in einer fremden Datei. | `api_schluessel.create.title` in `api-schluessel.*.json` |
| SR-46 | Ab dem zweiten Segment englische Bezeichner. Die Gruppe benennt den Ort oder Gegenstand (`nav`, `button`, `confirm`, `empty`), das Element die Rolle des Textes. | `allgemein.empty.filter.title` |
| SR-47 | Der Schlüssel beschreibt die Funktion, nicht den Wortlaut und nicht das Aussehen. | `allgemein.button.save`, nicht `allgemein.button.speichern_gruen` |
| SR-48 | Feste Endungen für die Rolle: `title`, `body`, `action`, `label`, `hint`, `description`, `button`, `placeholder` (nur als Eingabebeispiel, nie als Beschriftung). Fehler und Sperren verwenden immer `title`/`body`/`action` (SR-20). | `fehler.rate_limited.body` |
| SR-49 | Schlüssel sind stabil. Ändert sich nur der Wortlaut, bleibt der Schlüssel. Ändert sich die Bedeutung, entsteht ein neuer Schlüssel und der alte wird in beiden Sprachen entfernt. | – |
| SR-50 | Keine Dubletten: Texte, die überall gleich sind, stehen nur in `allgemein` und werden von dort verwendet. | «Abbrechen» nur als `allgemein.button.cancel` |

### 7.3 Bereiche und Dateinamen

Die zwölf Fachbereiche und die zwei bereichsübergreifenden Kataloge:

| Nr. | Bereich | Dateien | Schlüsselpräfix | Inhalt | Screen (UX-Konzept 3.1) |
|---|---|---|---|---|---|
| 1 | Anmeldung | `anmeldung.de.json`, `anmeldung.en.json` | `anmeldung.` | Anmelden, Abmelden, Sitzung, fehlende Berechtigung | S-01, S-02 |
| 2 | Einrichtung | `einrichtung.*.json` | `einrichtung.` | erste Inbetriebnahme einer Organisation | S-03, S-70 |
| 3 | Chat | `chat.*.json` | `chat.` | Modellwahl, Eingabe, Zustände, Hinweise | S-10 |
| 4 | Vorschau | `vorschau.*.json` | `vorschau.` | lokale Vorschau ohne Versand | S-10 |
| 5 | Blockierung | `blockierung.*.json` | `blockierung.` | Sperrkarten je Grund | S-10 |
| 6 | Fehler | `fehler.*.json` | `fehler.` | Texte je Fehlercode (§06), Netz- und Sitzungsfehler | alle |
| 7 | Policies | `policies.*.json` | `policies.` | Richtlinien, Versionen, Freigabe | S-30 bis S-33 |
| 8 | Anbieter | `anbieter.*.json` | `anbieter.` | Modellrouten und Anbieter | S-40, S-41 |
| 9 | Benutzer | `benutzer.*.json` | `benutzer.` | Mitglieder, Einladungen, Rollen | S-70 |
| 10 | API-Schlüssel | `api-schluessel.*.json` | `api_schluessel.` | Erstellen, einmalige Anzeige, Rotation, Widerruf | S-60 |
| 11 | Audit | `audit.*.json` | `audit.` | Ereignistabelle, Filter, Export | S-50 |
| 12 | Nutzung | `nutzung.*.json` | `nutzung.` | Dashboard mit aggregierten Werten | S-20 |
| – | Allgemein | `allgemein.*.json` | `allgemein.` | Navigation, Standardschaltflächen, Bestätigungen, Lade-, Leer- und 404-Zustände, Sprachumschaltung | App-Shell, S-90 |
| – | Begriffe | `begriffe.*.json` | `begriffe.` | Alltagsnamen der Aktionen und Datenklassen | alle |

Gruppen im Katalog `allgemein`: `app`, `nav`, `language`, `button`, `confirm`, `notice`, `loading`, `empty`, `not_found`, `forbidden`, `form`, `list`, `value`, `time`, `reference`.

Navigation gemäss §07 in fester Reihenfolge:

| Spezifikation §07 | Schlüssel | Deutsch | English |
|---|---|---|---|
| Webchat | `allgemein.nav.main.webchat` | Chat | Chat |
| Dashboard | `allgemein.nav.main.dashboard` | Übersicht | Dashboard |
| Policies | `allgemein.nav.main.policies` | Richtlinien | Policies |
| Model Routes | `allgemein.nav.main.model_routes` | Modellrouten | Model routes |
| Audit | `allgemein.nav.main.audit` | Protokoll | Audit log |
| API Keys | `allgemein.nav.main.api_keys` | API-Schlüssel | API keys |
| Organisation | `allgemein.nav.main.organisation` | Organisation | Organisation |

**SR-39 [V]:** Die Schlüssel folgen den Namen aus §07 und bleiben stabil; die deutschen Anzeigetexte folgen SR-07 (deutsche Wörter, wo es sie gibt) und den Bildschirmkonzepten unter `docs/ux/screens/` («Protokoll», «Übersicht»). Die Demo D1 (Charter Abschnitt 13) zeigt zusätzlich `allgemein.app.demo_label` und `allgemein.app.demo_notice` in der Kopfzeile jeder Ansicht.

### 7.4 Platzhalter

| Nr. | Regel | Beispiel |
|---|---|---|
| SR-51 | Platzhalter stehen in einfachen geschweiften Klammern, Name englisch in snake_case: `{count}`, `{name}`, `{request_id}`. Geschweifte Klammern haben keine andere Verwendung. | `Referenz: {request_id}` |
| SR-52 | Feste Namen: `{count}` Anzahl (steuert die Mehrzahl), `{max}` Obergrenze, `{name}` Bezeichnung eines Eintrags, `{request_id}`, `{seconds}` (nur hinter einer Beschriftung, im Satz gilt `{count}` nach SR-25), `{date}`, `{datetime}`, `{amount}` (Betrag mit Währung), `{percent}`, `{provider}`, `{model}`, `{region}`, `{organisation}`, `{language}`, `{version}`, `{column}` (Spaltenname), `{timezone}` (Name der Zeitzone). Neue Namen werden hier ergänzt. | – |
| SR-53 | Der Code setzt fertig formatierte Werte ein (Abschnitt 8). Im Text steht keine Einheit doppelt und keine Formatangabe. | `{amount}` ergibt «CHF 1'234.50» |
| SR-54 | Platzhalter enthalten nie Eingabetext, Treffertext oder Fehlertext eines Anbieters (SR-10). Werte werden als Text eingesetzt, nie als HTML. | – |
| SR-55 | Der Satz muss mit jedem zulässigen Wert grammatisch stimmen. Platzhalter nicht am Satzanfang, wenn der Wert klein geschrieben sein kann, und nicht in einer Stellung, die im Deutschen eine Beugung verlangt. | «Sprache: {language}» statt «auf {language}e Sprache» |
| SR-56 | Eckige Klammern sind den Platzhaltern der Privacy Engine vorbehalten (`[PERSON_1]`); sie sind Anzeigetext und kein Katalog-Platzhalter. | – |

### 7.5 Einzahl und Mehrzahl

| Nr. | Regel | Beispiel |
|---|---|---|
| SR-57 | Hängt der Wortlaut von einer Anzahl ab, gibt es je Form einen Schlüssel mit der Endung `_one` oder `_other` am letzten Segment. Der Platzhalter heisst immer `{count}`. | `allgemein.list.count_one` = «{count} Eintrag», `allgemein.list.count_other` = «{count} Einträge» |
| SR-58 | Beide Formen sind vollständige Texte. Keine Klammerlösungen wie «Eintrag(e)» und kein «1 Einträge». | – |
| SR-59 | Null ist ein Leerzustand mit eigenem Schlüssel (`…empty…`), keine dritte Mehrzahlform. | `allgemein.empty.list.title` |
| SR-60 | Wo es geht, die Mehrzahl vermeiden: Wert hinter die Beschriftung stellen. | «Kategorien: {count}» |
| SR-61 | Französisch und Italienisch kennen eine weitere Form (`_many`, für runde Millionenwerte wie 1000000). Diese Schlüssel dürfen nur dort zusätzlich vorkommen; der Schlüsselvergleich behandelt `_many` als zulässige Ergänzung zu einem vorhandenen `_other`. Im Französischen fällt auch 0 unter `_one`. Gemessen mit `Intl.PluralRules` (Node 22.23.5, ICU 78.3): `fr` und `it` liefern `one`, `many`, `other`; `de` und `en` liefern `one`, `other`. | [V] |

Die Endungen entsprechen den Mehrzahlkategorien, die i18next über `Intl.PluralRules` anhand der Option `count` auswählt (UX-Konzept Abschnitt 9 nennt i18next als Bibliothek; Quelle: https://www.i18next.com/translation-function/plurals, Abruf 14.12.2026). i18next verwendet standardmässig doppelte geschweifte Klammern; die Optionen `interpolation.prefix` und `interpolation.suffix` stellen auf einfache Klammern um (Quelle: https://www.i18next.com/translation-function/interpolation, Abruf 14.12.2026). Entscheid siehe Offene Punkte.

## 8. Zahlen, Datum, Zeit, Beträge

Formatiert wird im Code mit `Intl`, Locale `de-CH` für Deutsch und `en-CH` für Englisch (UX-Konzept Abschnitt 9). Im Katalog stehen dafür nur Platzhalter.

| Nr. | Gegenstand | Deutsch | English | Regel |
|---|---|---|---|---|
| SR-62 | Zahl | 1'234'567.89 | 1'234'567.89 | Apostroph als Tausendertrennzeichen, Punkt als Dezimalzeichen |
| SR-63 | Betrag | CHF 1'234.50 | CHF 1'234.50 | Währung vor dem Betrag, zwei Dezimalstellen; geschätzte Kosten tragen das Wort «geschätzt» (`allgemein.value.estimated`) |
| SR-64 | Datum | 14.12.2026 | 14 Dec 2026 | Jahr immer vierstellig |
| SR-65 | Datum mit Zeit | 14.12.2026, 14:05 | 14 Dec 2026, 14:05 | 24-Stunden-Zeit; Sekunden nur in Audit-Ansichten |
| SR-66 | Zeitzone | Zeiten in Ortszeit (Europe/Zurich) | Times in local time (Europe/Zurich) | Zeitzone des Browsers, über `{timezone}` einmal je Ansicht genannt (UX-Konzept Abschnitt 9); Exporte in UTC nach ISO 8601 |
| SR-67 | Dauer und Fristen | in 30 Sekunden, gültig bis 14.03.2027 | in 30 seconds, valid until 14 Mar 2027 | absolutes Datum für Fristen, keine Angabe wie «in 3 Monaten» ohne Datum |
| SR-68 | Prozent | 12.5% | 12.5% | über `{percent}` formatiert; `de-CH` setzt kein Leerzeichen vor % (gemessen, siehe unten) |
| SR-69 | Zahlwörter | – | – | Zahlen in der Oberfläche immer als Ziffern, auch 1 bis 12 |

Die Werte in SR-62 bis SR-68 wurden mit `Intl` unter Node 22.23.5 (ICU 78.3) nachgemessen (Dezember 2026). Feste Beispielwerte in Hinweistexten folgen diesen Formaten. Tests vergleichen gegen `Intl` und nicht gegen feste Zeichenketten, weil das Apostroph-Zeichen je Browser abweichen kann (UX-Konzept Abschnitt 9).

## 9. Sprachen: Deutsch, Englisch, später Französisch und Italienisch

| Nr. | Regel |
|---|---|
| SR-70 | Deutsch und Englisch haben exakt dieselbe Schlüsselmenge und je Schlüssel dieselben Platzhalternamen (UX-004). Die Reihenfolge der Platzhalter im Satz darf abweichen. |
| SR-71 | Deutsch ist die Ausgangssprache. Englisch wird sinngleich geschrieben, nicht Wort für Wort übersetzt; Aussagen und Grenzen sind in beiden Sprachen gleich stark. |
| SR-72 | Englisch: britische Schreibweise wie im UX-Konzept ("organisation"), Satzschreibung für Titel und Schaltflächen ("Delete permanently"), "sign in" und "sign out", keine Kurzformen wie "can't", kein Ausrufezeichen. |
| SR-73 | Namen der Sprachen stehen in der Sprachwahl in der jeweils eigenen Sprache («Deutsch», «English») und sind in allen Katalogen gleich. |
| SR-74 | Texte dürfen in der Länge wachsen. Layouts rechnen mit 40 Prozent mehr Zeichen als im Deutschen oder Englischen; kein Text wird im Katalog gekürzt, damit er passt. |
| SR-75 | Französisch und Italienisch sind weitere Dateien (`<bereich>.fr.json`, `<bereich>.it.json`) mit denselben Schlüsseln, ohne Änderung an Komponenten (UX-005). Anrede «vous» und «Lei». Schweizer Formen: Guillemets mit Abstand im Französischen. Zahlen und Beträge formatiert `Intl` mit `fr-CH` und `it-CH`; sie weichen von Abschnitt 8 ab (gemessen: `fr-CH` Dezimalkomma und Währung nach dem Betrag, `it-CH` Betrag ohne Tausendertrennzeichen bei vier Stellen). Die Formate werden vor Einführung der Sprache festgelegt. |
| SR-76 | Eine Sprache wird erst angeboten, wenn alle Kataloge vollständig sind. Kein stiller Rückfall auf Deutsch für einzelne Texte in der ausgelieferten Oberfläche. |
| SR-77 | Die Sprache der Oberfläche ist unabhängig von den Sprachen, die die Erkennung unterstützt (§07 Navigation). Texte behaupten keinen Zusammenhang. |

## 10. Prüfung

Jeder Katalog wird vor der Abgabe maschinell geprüft: gültiges flaches JSON, Schlüsselform und Präfix, gleiche Schlüssel und Platzhalter in DE und EN, kein Eszett, kein Ausrufezeichen, keine Zeichen aus den gesperrten Unicode-Bereichen der Design-Grundsätze, vollständige Mehrzahlpaare. Referenzprüfer (nur Python-Standardbibliothek), ausgeführt im Verzeichnis `docs/ux/texte/`:

```bash
python3 - allgemein <<'EOF'
import json, re, sys
area = sys.argv[1]; prefix = area.replace("-", "_") + "."
KEY = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z0-9][a-z0-9_]*){2,3}$")
PH = re.compile(r"\{([a-z][a-z0-9_]*)\}")
BAD = [(0x2300, 0x23FF), (0x25A0, 0x25FF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0x1F000, 0x10FFFF)]
cat, err = {}, []
for lang in ("de", "en"):
    with open(f"{area}.{lang}.json", encoding="utf-8") as f:
        cat[lang] = json.load(f)
    for k, v in cat[lang].items():
        if not isinstance(v, str) or not v.strip(): err.append((lang, k, "kein Text")); continue
        if not KEY.match(k) or not k.startswith(prefix): err.append((lang, k, "Schlüsselform"))
        if "\u00df" in v or "\u1e9e" in v or "\u0021" in v: err.append((lang, k, "Eszett oder Ausrufezeichen"))
        if any(a <= ord(c) <= b for c in v for a, b in BAD) or "\ufe0f" in v or "\u200d" in v: err.append((lang, k, "Piktogramm"))
        if "{" in PH.sub("", v) or "}" in PH.sub("", v): err.append((lang, k, "Platzhalterform"))
        if k.endswith("_one") and k[:-4] + "_other" not in cat[lang]: err.append((lang, k, "Mehrzahl fehlt"))
for k in sorted(set(cat["de"]) ^ set(cat["en"])): err.append(("de/en", k, "Schlüssel nur einseitig"))
for k in set(cat["de"]) & set(cat["en"]):
    if not sorted(PH.findall(cat["de"][k])) == sorted(PH.findall(cat["en"][k])): err.append(("de/en", k, "Platzhalter ungleich"))
print(f"{area}: de={len(cat['de'])} en={len(cat['en'])} Schlüssel, Fehler={len(err)}")
for e in err: print(" ", *e)
sys.exit(1 if err else 0)
EOF
```

Ergebnis für den Katalog `allgemein` (Dezember 2026): `allgemein: de=115 en=115 Schlüssel, Fehler=0`, Rückgabewert 0. Für andere Bereiche wird der Dateibereich als Argument übergeben (zum Beispiel `api-schluessel`).

Nicht maschinell prüfbar und deshalb Teil der Durchsicht durch eine zweite Person: Sie-Form, Verständlichkeit, Begriffstreue zum Glossar, Regel SR-20, verbotene Floskeln im Sinnzusammenhang. Die Wortliste aus Abschnitt 3.1 wird zusätzlich von T-UX-18 in der CI geprüft (UX-Konzept Abschnitt 9).

## 11. Auswirkungen auf das Backlog

- T-UX-18 um die Prüfungen aus Abschnitt 10 erweitern (Platzhaltergleichheit, Mehrzahlpaare, gesperrte Unicode-Bereiche, Ausrufezeichen) und auf alle Kataloge anwenden.
- Der Referenzprüfer wird nach dem Phasentor als Skript ins Repository übernommen (Pull Request mit Review); bis dahin gilt der Befehl in diesem Dokument.
- Die Kataloge werden bei der Übernahme nach `apps/web` typisiert, damit ein unbekannter Schlüssel den Build scheitern lässt (UX-Konzept Abschnitt 9).

## Offene Punkte

1. **Deutsche Navigationsnamen.** §07 nennt die Einträge englisch. Dieses Dokument setzt im Deutschen «Chat», «Übersicht», «Richtlinien», «Modellrouten», «Protokoll», «API-Schlüssel» und «Organisation» (SR-07, SR-39). Die Demo D1 (Charter 13) nennt die Ansichten «Ausprobieren», «Richtlinie» und «Anbieter». Option A: Navigation wie hier, «Ausprobieren» nur als Seitentitel im Chat (Empfehlung). Option B: Navigation der Demo wörtlich übernehmen; dann ändern sich nur die Texte, nicht die Schlüssel. Abgleich mit `glossar.md` nötig.
2. **Platzhalterschreibweise und Bibliothek.** Einfache Klammern `{count}` sind festgelegt. Option A: i18next mit `interpolation.prefix` `{` und `interpolation.suffix` `}` einstellen (Empfehlung, Konfiguration laut Dokumentation vorhanden, 7.5). Option B: Kataloge beim Build auf doppelte Klammern umschreiben. Entscheid im Frontend-Entwurf.
3. **Mehrzahl in Französisch und Italienisch.** Die Zusatzform `_many` (SR-61) weicht von der strikten Schlüsselgleichheit ab. Empfehlung: Ausnahme im Prüfer zulassen, sobald FR oder IT entsteht; bis dahin gilt strikte Gleichheit.
4. **Speicherung der Sprachwahl.** Der Text `allgemein.language.switch.not_saved` setzt voraus, dass die Sprache serverseitig gespeichert wird (GAP-UX-07 im UX-Konzept ist offen). Entfällt die Speicherung, entfällt der Schlüssel.
5. **Startseite je Rolle.** Die Schaltfläche «Zur Startseite» (404, Kein Zugriff) führt zum ersten erlaubten Navigationseintrag. Das Ziel je Rolle ist im UX-Konzept nicht ausdrücklich festgelegt.
6. **Supporthinweis.** `allgemein.app.support_access_active` nennt keine Ablaufzeit, weil die Schnittstelle dafür fehlt. Sobald ein Ablaufzeitpunkt verfügbar ist, soll er im Text stehen (SR-15).
7. **Überschneidung mit dem Katalog `fehler`.** `allgemein.loading.failed.*` ist der Rückfalltext für fehlgeschlagenes Laden einer Ansicht. Liegt ein Fehlercode vor, gilt der Text aus `fehler`. Abgleich bei der Zusammenführung der Kataloge.
8. **Wartezeit im Katalog `fehler`.** `fehler.rate_limited.action` setzt «{seconds} Sekunden» ohne Mehrzahlpaar und ergibt bei einer Sekunde «1 Sekunden». Nach SR-25 ist dort ein Paar `_one`/`_other` mit `{count}` nötig; die Anpassung gehört in das Arbeitspaket des Katalogs `fehler`.
