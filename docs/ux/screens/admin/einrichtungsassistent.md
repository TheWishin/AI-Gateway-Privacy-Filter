# Einrichtungsassistent für den ersten Mandanten

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 (User Journey, Admin Screens, UX Acceptance), §01 (P01, P05, P08, Metrik «Zeit bis erste geschützte Anfrage»), §09 (Vor Providerfreigabe dokumentieren), §04 (Rollen und Rechte, Auth und Schlüssel, Grenzen), §06 (Control Plane, Fehlervertrag)

## 1. Zweck und Abgrenzung

Der Einrichtungsassistent führt eine Person ohne IT-Ausbildung (Beispiel: Büroleitung eines Treuhandbüros mit der Rolle Tenant owner) vom ersten Login bis zur ersten geschützten Testanfrage. Er ist eine geführte Reihenfolge über bestehende Funktionen und besitzt keine eigenen Rechte, keine eigenen Regeln und keinen eigenen Datenbestand.

Grundlage ist `docs/ux/ux-konzept.md` (Screen-Inventar, Rollenmatrix, App-Shell, Barrierefreiheit, Speicherverbot im Browser). Dieses Dokument wiederholt das nicht. Details der Einzelbildschirme stehen in den Nachbardokumenten dieses Verzeichnisses und werden nur referenziert:

| Thema | Dokument |
|---|---|
| Anbieter, Modellrouten, Providerprüfung, Verbindungstest | `anbieter-und-modellrouten.md` |
| Richtlinien (Policies), Entitätstypen | `policies-liste-und-editor.md`, `entitaetstypen-katalog.md` |
| Einladungen, Rollen | `benutzer-und-rollen.md` |
| API-Schlüssel für eigene Anwendungen | `api-schluessel-und-servicekonten.md` |
| Protokoll, Nutzung, Kosten, Systemstatus | `audit-ansicht.md`, `dashboard-nutzung-kosten-status.md` |

Kennzeichnung wie im UX-Konzept: **[S]** Aussage der Spezifikation, **[V]** Vorschlag, **[A]** Annahme. Vorgeschlagene Screen-ID: **S-05 Einrichtungsassistent**, Pfad `/setup` **[V]** (im Inventar des UX-Konzepts frei).

## 2. Verbindliche Regeln

1. **Keine Abkürzung.** Der Assistent ruft dieselben Schnittstellen auf wie die Einzelbildschirme. Er kann nichts, was dort nicht erlaubt ist. Es gibt keine Schaltfläche, die eine Prüfung überspringt, und keinen «Expertenmodus».
2. **Providerprüfung vor Aktivierung [S §09].** Eine Modellroute wird erst aktiv, wenn die Angaben zur Providerprüfung vollständig vorliegen. Fehlt eine Angabe, bleibt die Route deaktiviert. Der Assistent lässt sich dann speichern und verlassen, aber nicht als «eingerichtet» abschliessen.
3. **Plattform-Mindestregeln sind nicht editierbar [S §07].** Schritt 4 zeigt die Standard-Richtlinie nur an. Der Assistent enthält kein Bedienelement, das eine Aktion lockert. Änderungen laufen über den Policy-Editor mit getrennter Freigabe.
4. **Kein Rohtext [S Leitplanken].** Kein Schritt nimmt einen frei formulierten Prüftext entgegen. Die Testanfrage verwendet ausschliesslich das fest hinterlegte synthetische Beispiel aus Abschnitt 7. Gespeichert werden nur Konfigurationsdaten und Audit-Metadaten.
5. **Kein Browser-Speicher.** Kein `localStorage`, `sessionStorage` oder IndexedDB (UX-Konzept, Abschnitt 6.4). Der Fortschritt wird aus dem Serverzustand abgeleitet (Abschnitt 5).
6. **Geheimnisse nur schreibbar [S §04, §06].** Der API-Schlüssel des Anbieters wird nach dem Speichern nie wieder angezeigt, auch nicht bei Zurück-Navigation oder Wiederaufnahme.
7. **Die Oberfläche ist keine Sicherheitsgrenze.** Jede Regel hier hat ein serverseitiges Gegenstück; der Assistent zeigt nur, was `GET /api/v1/me` erlaubt.
8. **Ehrliche Grenzen.** Der Hinweistext aus Abschnitt 6 steht in Schritt 1, in Schritt 5 und auf dem Abschlussbildschirm. Er ist nicht wegklickbar.

## 3. Voraussetzungen und Start

| Nr. | Voraussetzung | Kennzeichnung |
|---|---|---|
| V1 | LeLu hat den Mandanten angelegt und eine Person als Tenant owner eingeladen. Die Person hat sich per OIDC angemeldet (P01) und die Nutzungshinweise bestätigt (S-01 bis S-03). | [A] |
| V2 | Der Assistent startet automatisch nach dem ersten Login eines Tenant owner, solange der Mandant nicht als eingerichtet gilt. Danach ist er unter «Organisation» als «Einrichtung fortsetzen» erreichbar, bis alle Pflichtschritte erfüllt sind. | [V] |
| V3 | Die Person hält bereit: den API-Schlüssel des Anbieters und die Vertragsunterlagen des Anbieters (Auftragsbearbeitung, Region, Aufbewahrung). Ohne diese Unterlagen ist das Zeitziel nicht erreichbar; Schritt 1 sagt das vorab. | [A] |
| V4 | Im kleinen Büro hält dieselbe Person mehrere Rollen (Rollen sind additiv, UX-Konzept 3.3). Für Schritt 4 braucht sie das Recht, die unveränderte Standard-Richtlinie zu aktivieren. Welche Berechtigung das ist, ist offen (OP-1). | [A] |

Andere Rollen sehen den Assistenten nicht. Ein direkter Aufruf von `/setup` ohne Berechtigung zeigt den Zustand «Kein Zugriff» (Abschnitt 9).

## 4. Schrittfolge

Zeitbudget: **Annahme**, nicht gemessen. Summe 15 Minuten einschliesslich Abschluss, sofern V3 erfüllt ist. Die Annahme wird im Benutzbarkeitstest mit mindestens fünf Personen ohne IT-Ausbildung geprüft (OP-6).

| Nr. | Schritt (Überschrift H1) | Ziel | Pflichtfelder | Validierung | Zeitbudget [A] |
|---|---|---|---|---|---|
| 1 | Bevor Sie beginnen | Person kennt Ablauf, benötigte Unterlagen und Grenzen des Produkts | Kontrollkästchen «Ich habe die Grenzen gelesen.» | Kästchen gesetzt; sonst Fehler F-01 | 1 min |
| 2 | Ihre Organisation | Stammdaten des Mandanten bestätigen | Name der Organisation; Kontakt für Datenschutzfragen (E-Mail); Sprache der Oberfläche | Name 2 bis 120 Zeichen; E-Mail syntaktisch gültig; Sprache aus {Deutsch, English} | 1 min |
| 3 | Anbieter verbinden | Einen Anbieter hinterlegen, Verbindung testen, Providerprüfung erfassen, eine Modellroute anlegen und bestätigt aktivieren | 3.1: Anbieter, Name, Endpunkt, API-Schlüssel; 3.2: Vertragsstatus, bei «geprüft» Region, Aufbewahrung, Verweis auf Unterlagen, 7 Prüfpunkte; 3.3: Modell, Name der Route, erlaubte Datenklassen, Höchstzahl Ausgabe-Tokens | Feldregeln wie `anbieter-und-modellrouten.md` 5.1, 5.2, 5.4 (u. a. Schlüssel 20 bis 512 Zeichen ohne Leerzeichen am Rand); Verbindungstest bestanden. Vertrag nicht «geprüft»: Angaben werden gespeichert, Route bleibt deaktiviert (Fall Z-3b) | 6 min |
| 4 | Standard-Richtlinie bestätigen | Person versteht, was gesperrt, geschwärzt und ersetzt wird; Standard-Richtlinie wird für die Route aktiv | Kontrollkästchen «Ich habe die Standard-Richtlinie gelesen.» | Kästchen gesetzt; Server bestätigt Aktivierung der unveränderten Plattformvorlage | 2 min |
| 5 | Testanfrage senden | Erste geschützte Anfrage über das Gateway mit dem festen Beispieltext | keine Eingabe; Schaltfläche «Testanfrage senden» | Server meldet Entscheidung und Antwort; Route aktiv und Richtlinie aktiv, sonst Variante 5b | 2 min |
| 6 | Weitere Personen einladen | Kolleginnen und Kollegen erhalten Zugang zum Webchat; Hinweis auf zweite Person für Freigaben | keine (Schritt ist überspringbar); je Einladung E-Mail und Rolle | E-Mail syntaktisch gültig, nicht doppelt; Rolle aus erlaubter Liste; höchstens 20 Einladungen pro Durchgang [A] | 2 min |
| – | Einrichtung abgeschlossen | Stand, nächste Schritte, Verweise | keine | – | 1 min |
| | | | | **Summe** | **15 min [A]** |

Schritt 6 ist als einziger überspringbar: Er betrifft keine Schutzfunktion. Schritte 1 bis 5 sind Pflicht und nur in dieser Reihenfolge erstmalig durchlaufbar.

### 4.1 Schritt 1: Bevor Sie beginnen

- Einleitung: «Sie richten Gateway AI in sechs Schritten ein. Planen Sie etwa 15 Minuten ein.»
- Liste «Das brauchen Sie»: «Den API-Schlüssel Ihres KI-Anbieters.» · «Die Vertragsunterlagen des Anbieters: Auftragsbearbeitung, Ort der Verarbeitung, Aufbewahrungsdauer.» · Hilfetext: «Fehlen Ihnen die Unterlagen, können Sie trotzdem beginnen. Der Anbieter bleibt dann deaktiviert, bis die Angaben vollständig sind.»
- Hinweiskasten «Grenzen» mit dem Text aus Abschnitt 6.
- Kontrollkästchen: «Ich habe die Grenzen gelesen.» · Hauptaktion: «Einrichtung beginnen».

### 4.2 Schritt 2: Ihre Organisation

| Beschriftung | Typ | Hilfetext | Fehlermeldung am Feld |
|---|---|---|---|
| Name der Organisation | Text, Pflicht | «So erscheint Ihre Organisation in der Oberfläche und in Einladungen.» | F-02 |
| Kontakt für Datenschutzfragen (E-Mail) | E-Mail, Pflicht | «An diese Adresse senden wir Meldungen zu Störungen und Sicherheitsvorfällen.» | F-03 |
| Sprache der Oberfläche | Auswahl, Pflicht, vorbelegt «Deutsch» | «Gilt für neue Mitglieder. Jede Person kann die Sprache für sich ändern.» | – |

Nur zur Ansicht, nicht änderbar: «Limits für Anfragen und Kosten: Es gelten die Vorgabewerte Ihres Vertrags. Sie sehen und ändern sie später unter Nutzung und Kosten.» (P08; Werte offen, OP-5). Hauptaktion: «Speichern und weiter».

### 4.3 Schritt 3: Anbieter verbinden

Der Schritt verwendet unverändert die Formulare aus `anbieter-und-modellrouten.md`; Feldnamen, Pflichtregeln, Fehlertexte am Feld, Statuswerte, Verbindungstest und Aktivierung sind dort massgeblich und werden hier nicht wiederholt. Der Assistent zeigt die drei Teile nacheinander auf einer Seite, jeder mit eigener Überschrift H2 und eigener Speicheraktion:

| Teil | Inhalt (Verweis) | Vorbelegung im Assistenten [V] | Aktion |
|---|---|---|---|
| 3.1 Verbindung | Formular 5.1, Felder 1 bis 4 | Name «{Anbieter} Büro»; Endpunkt, wenn die Liste genau einen Eintrag hat | «Speichern und Verbindung testen» |
| 3.2 Vertrag und Region | Formular 5.1, Felder 5 bis 9, Prüfpunkte 5.2, Hinweiskasten 5.1 | keine: Region und Aufbewahrung starten leer [S §09] | «Angaben speichern» |
| 3.3 Modellroute | Formular 5.4 | Name der Route `approved-general`; Modell, wenn der Betrieb für den Endpunkt ein Standardmodell hinterlegt hat (OP-9); Datenklassen und Tokens mit den Vorgabewerten aus 5.4 | «Route speichern», danach «Route aktivieren» mit dem Bestätigungsdialog aus Abschnitt 7 dort |

Zusätzlicher Hilfetext über 3.2: «Fehlen Ihnen Unterlagen, wählen Sie ‹in Prüfung›. Sie können trotzdem weitergehen. Der Anbieter bleibt dann deaktiviert.» Der Schlüssel lässt sich vor dem Speichern über die Schaltfläche «Anzeigen» einblenden, danach nie mehr (Regel 6).

Entscheidungstabelle für den Schritt:

| Fall | Bedingung | Ergebnis | Meldung (Statuszeile mit Wort und Symbol) |
|---|---|---|---|
| Z-3a | Verbindungstest bestanden, Vertragsstatus «geprüft» mit allen Pflichtangaben, Route gespeichert und im Dialog bestätigt | Route «aktiv»; «Weiter» führt zu Schritt 4 | «Die Route ‹{Route}› ist jetzt aktiv.» |
| Z-3b | Vertragsstatus «nicht geprüft» oder «in Prüfung» | Angaben und Schlüssel werden gespeichert; Route bleibt «deaktiviert», «Route aktivieren» ist nicht vorhanden; Schritt 4 möglich, Schritt 5 nur als Variante 5b | «Deaktiviert. Vertrag nicht geprüft. Über diesen Anbieter wird nichts versendet, bis die Angaben vollständig sind.» |
| Z-3c | Verbindungstest fehlgeschlagen | Nichts wird aktiviert; Angaben bleiben erhalten; Person bleibt im Schritt | Meldungen aus `anbieter-und-modellrouten.md` 6.3 |

Der Assistent bietet keine Aktivierung ohne Dialog und keine Route ohne bestandenen Test an. Ob die Angaben der Providerprüfung von einer zweiten Person bestätigt werden müssen, ist offen (OP-2).

### 4.4 Schritt 4: Standard-Richtlinie bestätigen

Einleitung: «Die Standard-Richtlinie legt fest, was vor dem Versand an den Anbieter mit erkannten Angaben geschieht. Sie können sie später im Bereich Richtlinien anpassen. Lockerungen brauchen die Freigabe einer zweiten Person.»

Tabelle zur Ansicht (Werte aus Master v0.2 §03, Standardregeln externe Route; Aktion immer als Wort):

| Art der Angabe | Beispiele | Was geschieht |
|---|---|---|
| Zugangsdaten | Passwörter, API-Token, private Schlüssel | Anfrage wird gesperrt |
| Besonders heikle Angaben | Gesundheit, Sozialhilfe, Strafdaten | Anfrage wird gesperrt |
| Behördliche Kennnummern | AHV-Nummer | Anfrage wird gesperrt |
| Vertrauliche Begriffe Ihrer Organisation | Projektcodes, eigene Begriffe | Anfrage wird gesperrt |
| Nicht einordenbarer Inhalt | Text, den die Prüfung keiner Art zuordnen kann | Anfrage wird gesperrt |
| Finanzangaben | IBAN, Kartennummern | Angabe wird geschwärzt |
| Kontaktangaben | E-Mail, Telefon, Adresse | Angabe wird durch Platzhalter ersetzt |
| Personennamen | Vor- und Nachname | Angabe wird durch Platzhalter ersetzt |

Zeilen, die der Server als Plattform-Mindestregel kennzeichnet, tragen den Zusatz «Mindestregel der Plattform: lässt sich nicht lockern.» Welche Zeilen das sind, legt der Policy Compiler fest (OP-3); die Oberfläche setzt den Zusatz nie selbst. Die Zeile «Nicht einordenbarer Inhalt» entspricht §03 UNKNOWN; eine Freigabe für Anwendungsfälle mit geringem Risiko ist im Assistenten nicht vorgesehen. Hinweis: «Auch ersetzte Texte können Rückschlüsse auf Personen zulassen.» Kontrollkästchen: «Ich habe die Standard-Richtlinie gelesen.» Hauptaktion: «Richtlinie aktivieren und weiter». Textaktion: «Was bedeuten Platzhalter?» (öffnet Hilfeseite S-90 in derselben Ansicht als Dialog).

### 4.5 Schritt 5: Testanfrage senden

- Einleitung: «Wir senden einen vorgegebenen Beispieltext über Gateway AI an Ihren Anbieter. Der Text ist erfunden und enthält keine echten Angaben. Einen eigenen Text können Sie hier nicht eingeben.»
- Bereich «Beispieltext» (nicht editierbar, als `<pre>`-ähnlicher Textblock mit Beschriftung), Inhalt siehe Abschnitt 7.
- Hauptaktion: «Testanfrage senden». Während des Vorgangs deaktiviert, Statuszeile «Lokale Prüfung und Verarbeitung laufen …» mit Laufzeit. Eine Umschaltung zwischen «wird geprüft» und «wird gesendet» gibt es nicht, weil der Browser den Übergang nicht kennt (UX-Konzept 4.2, GAP-UX-01).
- Technischer Weg: eigene Testschnittstelle mit fester Text-ID und Berechtigung des Tenant owner, die dieselbe Prüfkette wie jede Anfrage durchläuft (OP-4). `POST /v1/chat/completions` scheidet aus, weil der Tenant owner ohne Rolle Member keinen Zugang zum Webchat hat (UX-Konzept 3.3).
- Ergebnis bei Erfolg, in dieser Reihenfolge: Statuszeile «Gesendet. Die Anfrage wurde geprüft und verändert an den Anbieter übermittelt.» · Liste «Vor dem Versand verändert: Personennamen: 1 ersetzt. Kontaktangaben: 2 ersetzt. Finanzangaben: 1 geschwärzt.» (Kategorien gemäss UX-Konzept 4.4, Zahlen aus der Serverantwort) · Bereich «So hat der Anbieter den Text erhalten» (gesendete Fassung aus der Antwort der Testschnittstelle, Abschnitt 7) · Bereich «Antwort des Modells» (reiner Text, kein HTML, keine Links) · Hinweistext aus Abschnitt 6. Hauptaktion: «Weiter».
- **Variante 5b (Route deaktiviert, Fall Z-3b):** Die Schaltfläche heisst «Nur lokal prüfen». Es wird nichts an einen Anbieter gesendet. Statuszeile: «Lokal geprüft, nicht gesendet. Der Anbieter ist deaktiviert, weil die Prüfung unvollständig ist.» Die Liste der Veränderungen und die veränderte Fassung werden gezeigt, eine Modellantwort nicht. Die Einrichtung gilt danach als «unvollständig» (Abschnitt 8). Technische Grundlage ist dieselbe Testschnittstelle im Modus ohne Provideraufruf, gleichwertig zu `POST /api/v1/privacy/preview` (OP-4).
- Die Anzeige der gesendeten Fassung ist hier unkritisch, weil der Ausgangstext eine feste Ressource der Anwendung ist und keine Eingabe **[V]**. Die Fassung muss vom Server stammen, der versendet hat; eine getrennte Vorschau könnte abweichen (GAP-UX-03). Liefert die Testschnittstelle sie nicht, entfällt der Bereich.
- Die Testanfrage erzeugt einen normalen Audit-Eintrag mit Metadaten (§04 Allowlist). Antwort und gesendete Fassung liegen nur im Arbeitsspeicher der Ansicht und verschwinden beim Verlassen des Schritts.
- Wiederholung nur durch bewusste Aktion «Erneut senden»; keine automatische Wiederholung (§06). Hilfetext: «Jede Testanfrage wird von Ihrem Anbieter verrechnet.»

### 4.6 Schritt 6: Weitere Personen einladen

- Einleitung: «Laden Sie die Personen ein, die den Webchat nutzen sollen. Sie können diesen Schritt überspringen und später unter Organisation nachholen.»
- Wiederholbare Zeile: «E-Mail-Adresse» (Pflicht je Zeile) und «Rolle» (Auswahl, vorbelegt «Mitglied: nutzt den Webchat»). Weitere Rollen gemäss `benutzer-und-rollen.md`. Schaltfläche «Weitere Person hinzufügen», je Zeile «Zeile entfernen».
- Hinweis: «Für Lockerungen der Richtlinie braucht es zwei Personen: eine erstellt den Entwurf, eine andere gibt ihn frei. Laden Sie dafür mindestens eine zweite Person mit der Rolle Freigabe ein.»
- Hauptaktion: «Einladungen senden und abschliessen». Nebenaktion: «Überspringen».
- Leerzustand (keine Zeile ausgefüllt): Hauptaktion deaktiviert mit sichtbarem Text «Tragen Sie mindestens eine E-Mail-Adresse ein oder wählen Sie Überspringen.»

## 5. Navigation, Abbruch und Wiederaufnahme

| Nr. | Regel |
|---|---|
| N-1 | Fortschrittsanzeige oben: geordnete Liste «Schritt 3 von 6: Anbieter verbinden». Jeder Schritt trägt einen Status als Wort: «erledigt», «aktuell», «offen», «unvollständig». |
| N-2 | «Zurück» ist ab Schritt 2 immer vorhanden und verliert keine gespeicherten Angaben. Erledigte Schritte sind über die Fortschrittsanzeige direkt anwählbar; offene Schritte nicht. |
| N-3 | Jeder Schritt speichert beim Klick auf die Hauptaktion serverseitig. Nicht gespeicherte Eingaben eines Schritts gehen bei «Zurück» oder Abbruch verloren; davor erscheint der Dialog D-1. |
| N-4 | Der Fortschritt wird aus dem tatsächlichen Zustand abgeleitet: Organisation gespeichert, Anbieterkonfiguration vorhanden, Route aktiv oder deaktiviert, Richtlinie aktiv, Zeitpunkt der letzten erfolgreichen Testanfrage, Einladungen vorhanden oder Schritt übersprungen. Es gibt keinen separaten Entwurfsspeicher mit Feldinhalten **[V]**. |
| N-5 | Das Feld «API-Schlüssel des Anbieters» ist bei Rückkehr leer. Daneben steht «Ein Schlüssel ist hinterlegt (seit TT.MM.JJJJ).» mit der Aktion «Schlüssel ersetzen». |
| N-6 | Ändert die Person in Schritt 3 nachträglich Anbieter, Schlüssel oder Angaben der Providerprüfung, gelten Schritt 3 und Schritt 5 wieder als offen. Wird ein Punkt der Prüfung auf «Nicht dokumentiert» gesetzt, deaktiviert der Server die Route sofort. |
| N-7 | «Einrichtung später fortsetzen» (Textaktion in jedem Schritt) führt zur Organisation. Dort und im Dashboard steht bis zum Abschluss das Banner B-1. |
| N-8 | Wiederaufnahme öffnet den ersten Schritt, der nicht «erledigt» ist. Der Hinweis aus Schritt 1 wird nicht erneut abgefragt, bleibt aber über die Fortschrittsanzeige lesbar. |
| N-9 | Läuft die Sitzung ab, erscheint der Sitzungsdialog der App-Shell (S-90). Nach erneutem Login gilt N-8. Nicht gespeicherte Eingaben sind verloren; der Dialog sagt das. |
| N-10 | Bearbeiten zwei Personen gleichzeitig, gewinnt die erste Speicherung; die zweite erhält F-10 (Version/If-Match, §06). |
| N-11 | Browser-Zurück verhält sich wie «Zurück». Pfade enthalten nur die Schrittnummer (`/setup/3`), nie Eingaben (UX-101). |

Dialog D-1, Titel: «Eingaben verwerfen?» · Text: «Die Angaben dieses Schritts sind noch nicht gespeichert. Wenn Sie den Schritt verlassen, gehen sie verloren.» · Schaltflächen: «Im Schritt bleiben» (Hauptaktion, erhält den Fokus), «Verwerfen und verlassen».

Banner B-1: «Die Einrichtung ist noch nicht abgeschlossen. Offen: {Liste der offenen Schritte}.» · Aktion: «Einrichtung fortsetzen».

## 6. Hinweistext zu den Grenzen (wörtlich)

Überschrift: «Grenzen»

1. «Gateway AI prüft nur, was über Gateway AI läuft: den Webchat dieser Oberfläche und Anwendungen, die Sie über die API anbinden.»
2. «Die Apps und Webseiten der KI-Anbieter selbst sind nicht abgedeckt. Wer dort direkt Texte eingibt, umgeht die Prüfung. Regeln Sie das in Ihrer Organisation.»
3. «Die Erkennung ist nicht lückenlos. Angaben können unerkannt bleiben, besonders in frei formulierten Schilderungen. Prüfen Sie Ihre Texte vor dem Senden selbst.»
4. «Auch ersetzte Texte können Rückschlüsse auf Personen zulassen.»
5. «Gateway AI ersetzt keine rechtliche Prüfung und ist nicht zertifiziert.»

Grundlage: §01 Problem und Nicht-Ziele, §04 Grenzen, Leitplanken, Charter Abschnitt 9 (Abdeckungsmodell). Der Text enthält keine Aussage zu Vollständigkeit, Zertifizierung oder Rechtskonformität.

## 7. Synthetisches Beispiel der Testanfrage

Fester Bestandteil der Anwendung, nicht editierbar, in beiden Oberflächensprachen identisch aufgebaut. Alle Angaben sind erfunden; die IBAN ist rechnerisch gültig (Prüfung unten), die Bankenkennung `00000` ist nicht vergeben **[A]**. Das Beispiel enthält bewusst keine Angabe einer gesperrten Klasse, damit die Anfrage mit der Standard-Richtlinie durchläuft.

Ausgangstext:

```text
Bitte fasse diese Notiz in einem Satz zusammen: Frau Martina Beispiel hat am Montag
angerufen. Sie ist unter martina.beispiel@example.test oder 044 123 45 67 erreichbar
und wünscht die Rückzahlung auf das Konto CH35 0000 0123 4567 8901 2.
```

Gesendete Fassung (erwartet, mit Standard-Richtlinie):

```text
Bitte fasse diese Notiz in einem Satz zusammen: Frau [PERSON_1] hat am Montag
angerufen. Sie ist unter [EMAIL_1] oder [PHONE_1] erreichbar
und wünscht die Rückzahlung auf das Konto [REDACTED].
```

Die genauen Platzhalternamen legt die Policy Engine fest (§03 Transformation); die Oberfläche zeigt, was der Server liefert. Nachrechnung der IBAN (Python-Standardbibliothek, ausgeführt am 15.12.2026):

```text
$ python3 -c "i='CH3500000123456789012';r=i[4:]+i[:4];print(int(''.join(str(int(c,36)) for c in r))%97)"
1
```

Ergebnis 1 bedeutet: Prüfziffer nach ISO 7064 Mod 97-10 korrekt. Weicht die Entscheidung des Servers vom erwarteten Ergebnis ab (zum Beispiel «gesperrt»), zeigt Schritt 5 die Meldung F-09 und keinen Erfolg.

## 8. Abschlussbildschirm

Überschrift bei vollständiger Einrichtung: «Einrichtung abgeschlossen». Bei Variante 5b oder offenem Pflichtschritt: «Einrichtung unvollständig» mit Liste der offenen Punkte und der Hauptaktion «Offene Punkte klären» (führt zu Schritt 3). Der Zustand «abgeschlossen» setzt voraus: Route aktiv, Richtlinie aktiv, Testanfrage an den Anbieter erfolgreich.

Zusammenfassung (Definitionsliste, Status immer als Wort): «Organisation: {Name}» · «Anbieter: {Bezeichnung}, aktiv, dokumentierte Region {Region} (gemäss Vertrag, technisch nicht überprüft)» · «Richtlinie: Standard-Richtlinie, Version {n}, aktiv» · «Testanfrage: gesendet am TT.MM.JJJJ, HH:MM» · «Einladungen: {n} versendet» oder «Einladungen: keine».

Bereich «Nächste Schritte» (nummerierte Liste von Links, keine Kacheln):

| Nr. | Linktext | Erklärung | Ziel |
|---|---|---|---|
| 1 | «Webchat öffnen» | «Stellen Sie die erste eigene Anfrage.» Nur sichtbar mit Rolle Mitglied; sonst Text: «Für den Webchat brauchen Sie zusätzlich die Rolle Mitglied. Sie vergeben sie unter Organisation.» | S-10 |
| 2 | «Personen und Rollen verwalten» | «Laden Sie weitere Personen ein und bestimmen Sie eine zweite Person für Freigaben.» | S-70, `benutzer-und-rollen.md` |
| 3 | «Richtlinie ansehen und anpassen» | «Ergänzen Sie eigene vertrauliche Begriffe, zum Beispiel Projektnamen.» | S-30, `policies-liste-und-editor.md`, `eigene-begriffe-und-ausnahmen.md` |
| 4 | «Anbieter und Modelle verwalten» | «Fügen Sie weitere Anbieter hinzu oder ersetzen Sie einen Schlüssel.» | S-40, `anbieter-und-modellrouten.md` |
| 5 | «Protokoll ansehen» | «Hier finden Sie Ihre Testanfrage. Das Protokoll enthält nur Metadaten, keine Texte.» | S-50, `audit-ansicht.md` |
| 6 | «Nutzung und Kosten ansehen» | «Prüfen Sie Limits und Verbrauch.» | S-20, `dashboard-nutzung-kosten-status.md` |
| 7 | «API-Schlüssel für eigene Anwendungen erstellen» | «Nur nötig, wenn Sie eine eigene Anwendung anbinden.» | S-60, `api-schluessel-und-servicekonten.md` |

Darunter der Hinweistext aus Abschnitt 6 und der Satz: «Informieren Sie Ihre Mitarbeitenden, dass KI-Anfragen mit Kundendaten nur über Gateway AI gestellt werden.» Hauptaktion: «Zur Übersicht».

## 9. Zustände und Meldungen

### 9.1 Zustände der Ansicht

| Zustand | Anzeige | Nächster Schritt für die Person |
|---|---|---|
| Leer (erster Aufruf) | Schritt 1 mit Liste «Das brauchen Sie» | «Einrichtung beginnen» |
| Lädt (Schrittwechsel, Speichern) | Hauptaktion deaktiviert, Text «Wird gespeichert …»; Bereich mit `aria-busy`; nach 10 Sekunden Zusatz «Das dauert länger als üblich. Sie können warten oder die Seite neu laden. Gespeicherte Schritte bleiben erhalten.» | warten oder neu laden |
| Lädt (Testanfrage) | «Wird geprüft …», dann «Wird gesendet …» als Text in einer Live-Region | warten; kein Abbruch nach Versand |
| Fehler beim Laden des Assistenten | «Die Einrichtung konnte nicht geladen werden. Ihre gespeicherten Schritte sind nicht betroffen. Laden Sie die Seite neu. Besteht der Fehler weiter, melden Sie dem Support die Kennung {request_id}.» | «Seite neu laden» |
| Fehlende Berechtigung | Überschrift «Kein Zugriff» · «Die Einrichtung kann nur eine Person mit der Rolle Inhaberin oder Inhaber der Organisation durchführen. Wenden Sie sich an {Kontakt der Organisation}.» Es werden keine Daten geladen. | «Zum Webchat» oder «Abmelden» |
| Bereits eingerichtet | «Diese Organisation ist eingerichtet.» mit Zusammenfassung aus Abschnitt 8 | Links aus «Nächste Schritte» |

### 9.2 Fehlermeldungen (was ist passiert, was bedeutet es, was können Sie tun)

| ID | Auslöser | Text |
|---|---|---|
| F-01 | Kästchen in Schritt 1 oder 4 nicht gesetzt | «Die Bestätigung fehlt. Ohne sie können wir nicht fortfahren. Lesen Sie den Abschnitt und setzen Sie das Häkchen.» |
| F-02 | Name leer oder zu lang | «Der Name der Organisation fehlt oder ist länger als 120 Zeichen. Er wird in Einladungen angezeigt. Geben Sie einen Namen mit 2 bis 120 Zeichen ein.» |
| F-03 | E-Mail ungültig | «Diese E-Mail-Adresse ist unvollständig. Wir können an sie keine Meldungen senden. Prüfen Sie die Schreibweise, zum Beispiel name@example.test.» |
| F-04 | Schlüssel leer oder mit Leerzeichen | «Der API-Schlüssel fehlt oder enthält Leerzeichen. So kann keine Verbindung aufgebaut werden. Kopieren Sie den Schlüssel erneut aus dem Konto Ihres Anbieters.» |
| F-05 | Anbieter lehnt Schlüssel ab | «Der Anbieter hat den Schlüssel abgelehnt. Es wurde nichts aktiviert. Prüfen Sie im Konto des Anbieters, ob der Schlüssel gültig ist, und fügen Sie ihn erneut ein.» |
| F-06 | 502 PROVIDER_ERROR, 504 PROVIDER_TIMEOUT | «Der Anbieter hat nicht oder mit einem Fehler geantwortet. Es wurde nichts aktiviert und Ihre Angaben bleiben erhalten. Versuchen Sie es in einigen Minuten erneut. Kennung: {request_id}.» |
| F-07 | Prüfpunkt der Providerprüfung nicht beantwortet | «Zu {n} Punkten der Prüfung fehlt eine Angabe. Der Schritt lässt sich so nicht speichern. Wählen Sie bei jedem Punkt eine Antwort; "Weiss ich nicht" ist zulässig.» |
| F-08 | 503 PRIVACY_UNAVAILABLE bei Testanfrage | «Die Prüfung der Anfrage ist zurzeit nicht verfügbar. Aus Sicherheitsgründen wurde nichts an den Anbieter gesendet. Versuchen Sie es später erneut. Kennung: {request_id}.» |
| F-09 | Testanfrage gesperrt (POLICY_BLOCKED) oder Ergebnis weicht vom erwarteten ab | «Die Testanfrage wurde anders behandelt als erwartet: {Entscheidung als Wort}. Die Einrichtung gilt damit nicht als geprüft. Senden Sie die Testanfrage erneut. Bleibt es dabei, melden Sie dem Support die Kennung {request_id}.» |
| F-10 | Versionskonflikt (If-Match) | «Eine andere Person hat diese Angaben inzwischen geändert. Ihre Änderung wurde nicht gespeichert. Laden Sie den Schritt neu und prüfen Sie den aktuellen Stand.» |
| F-11 | 429 RATE_LIMITED | «Es wurden in kurzer Zeit zu viele Anfragen gestellt. Die letzte Aktion wurde nicht ausgeführt. Warten Sie {Sekunden} Sekunden und versuchen Sie es erneut.» |
| F-12 | Einladung: Adresse doppelt oder bereits Mitglied | «Diese Person ist bereits eingeladen oder Mitglied. Es wurde keine zweite Einladung versendet. Entfernen Sie die Zeile oder ändern Sie die Adresse.» |
| F-13 | Einladungen teilweise fehlgeschlagen | «{n} von {m} Einladungen konnten nicht versendet werden. Die übrigen sind unterwegs. Die betroffenen Zeilen sind markiert; senden Sie diese erneut oder holen Sie es unter Organisation nach.» |
| F-14 | Aktivierung der Richtlinie abgelehnt (fehlende Berechtigung) | «Ihnen fehlt das Recht, die Richtlinie zu aktivieren. Ohne aktive Richtlinie wird keine Anfrage versendet. Bitten Sie eine Person mit der Rolle Freigabe, diesen Schritt abzuschliessen.» |

Meldungen enthalten nie Fehlertexte des Anbieters, Schlüsselteile oder Feldinhalte ausser der selbst eingegebenen E-Mail-Adresse am Feld (§06 Fehlervertrag, §07 UX Acceptance).

## 10. Verhalten bei 1280, 768 und 390 px

| Breite | Aufbau |
|---|---|
| 1280 px | App-Shell ohne Hauptnavigation des Verwaltungsbereichs, solange der Assistent offen ist; Kopfzeile bleibt. Zwei Spalten: links Fortschrittsanzeige als senkrechte Liste (240 px), rechts Inhalt mit höchstens 720 px Breite. Tabellen in Schritt 4 und Abschnitt 8 als Tabellen. Schaltflächen rechts unten in der Reihenfolge «Zurück», Hauptaktion. |
| 768 px | Eine Spalte. Fortschrittsanzeige waagrecht über dem Inhalt als Text «Schritt 3 von 6: Anbieter verbinden» mit aufklappbarer Liste aller Schritte. Tabellen bleiben Tabellen; die Providerprüfung bricht je Punkt auf zwei Zeilen um (Frage, darunter Optionsfelder). |
| 390 px | Eine Spalte, Seitenrand 20 px. Fortschritt nur als Textzeile mit aufklappbarer Liste. Tabellen aus Schritt 4 und «Nächste Schritte» als Liste von Blöcken (Beschriftung über Wert). Optionsfelder untereinander. Schaltflächen in voller Breite, Hauptaktion zuerst, «Zurück» darunter. Der Beispieltext bricht um, kein waagrechtes Scrollen. |

Für alle Breiten: Felder und Schaltflächen mindestens 48 px hoch, Text mindestens 16 px, Inhalt bis 320 px Breite und 200 % Zoom ohne waagrechtes Scrollen (WCAG 1.4.10), hell und dunkel gemäss Hausstil-Tokens.

## 11. Tastaturbedienung und Barrierefreiheit (WCAG 2.2 AA)

| Nr. | Festlegung | Kriterium |
|---|---|---|
| A-1 | Tab-Reihenfolge folgt dem Dokument: Sprunglink «Zum Inhalt», Kopfzeile, Fortschrittsanzeige, Überschrift, Fehlerzusammenfassung (falls vorhanden), Felder von oben nach unten, «Einrichtung später fortsetzen», «Zurück», Hauptaktion. Kein positives `tabindex`. | 2.4.3 |
| A-2 | Nach jedem Schrittwechsel liegt der Fokus auf der Überschrift H1 des neuen Schritts (`tabindex="-1"`); der Seitentitel lautet «Schritt n von 6: {Titel} – Einrichtung – Gateway AI». | 2.4.2, 2.4.3 |
| A-3 | Fortschrittsanzeige ist ein `nav` mit Namen «Fortschritt der Einrichtung» und geordneter Liste; der aktuelle Schritt trägt `aria-current="step"`; Status steht als Text, nicht nur als Farbe oder Symbol. | 1.3.1, 1.4.1 |
| A-4 | Jede Beschriftung ist dauerhaft sichtbar und mit dem Feld verknüpft; Platzhaltertext wird nicht verwendet. Pflichtfelder tragen das Wort «Pflichtfeld» in der Beschriftung. Hilfetexte sind per `aria-describedby` angebunden. | 3.3.2, 1.3.1 |
| A-5 | Fehler erscheinen am Feld (Text unter dem Feld, `aria-invalid`, Symbol plus Wort «Fehler») und zusätzlich in einer Zusammenfassung oberhalb des Formulars mit Überschrift «Bitte prüfen Sie {n} Angaben» und Sprunglinks zu den Feldern. Nach dem Absenden liegt der Fokus auf der Zusammenfassung. Eingaben bleiben erhalten, ausgenommen der API-Schlüssel nach erfolgreichem Speichern. | 3.3.1, 3.3.3 |
| A-6 | Statusmeldungen (gespeichert, wird geprüft, gesendet, deaktiviert) stehen in einer Live-Region (`role="status"`); Fehler der Testanfrage in `role="alert"`. | 4.1.3 |
| A-7 | Information nie nur über Farbe: aktiv, deaktiviert, gesperrt, geschwärzt, ersetzt stehen immer als Wort; Symbole sind Inline-SVG mit `currentColor` und `aria-hidden`. | 1.4.1, 1.4.11 |
| A-8 | Dialoge (D-1, Hilfe «Platzhalter», Sitzungsdialog): benannter Titel, Fokus beim Öffnen auf der sicheren Aktion bzw. dem Titel, Fokus bleibt im Dialog, Esc schliesst ohne Datenverlust (bei D-1 gleichbedeutend mit «Im Schritt bleiben»), Fokus kehrt zum auslösenden Element zurück. | 2.1.2, 2.4.3 |
| A-9 | Optionsgruppen der Providerprüfung sind je ein `fieldset` mit `legend`; Pfeiltasten wechseln innerhalb der Gruppe, Tab zur nächsten Gruppe. Kontrollkästchen mit Leertaste. Enter in einem Textfeld löst die Hauptaktion des Schritts aus, nie die Testanfrage. | 2.1.1, 1.3.1 |
| A-10 | «Anzeigen» am Schlüsselfeld ist eine Schaltfläche mit `aria-pressed`; Einfügen aus der Zwischenablage ist erlaubt; `autocomplete="new-password"` (F-26), keine Rechtschreibprüfung. Keine Aufgabe verlangt Abtippen oder Merken von Zeichenfolgen. | 3.3.8, 1.3.5 |
| A-11 | Fokusring 3 px mit 3 px Abstand, Kontrast mindestens 3:1; feste Kopfzeile verdeckt den Fokus nicht. Zielgrössen mindestens 44 × 44 px. | 2.4.7, 2.4.11, 2.5.8 |
| A-12 | Kein Zeitlimit innerhalb des Assistenten ausser der Sitzung; der Sitzungsdialog warnt vor Ablauf und erlaubt Verlängerung. Bewegung höchstens 200 ms, `prefers-reduced-motion` wird beachtet. | 2.2.1, 2.3.3 |
| A-13 | Bereits gemachte Angaben werden bei Wiederaufnahme vorbelegt, ausgenommen Geheimnisse. | 3.3.7 |

Prüfung gemäss UX-Konzept 8.3 (automatisiert plus manuell mit Tastatur und Screenreader) bei 1280, 768 und 390 px, hell und dunkel.

## 12. Messung «Zeit bis erste geschützte Anfrage»

Start: erster Aufruf von Schritt 1 durch den Mandanten. Ende: erste erfolgreiche Testanfrage an den Anbieter (nicht Variante 5b). Erfasst werden je Mandant die Zeitpunkte der Schrittabschlüsse, keine Feldinhalte und keine Auswertung je Person (§01: keine individuellen Rankings). Unterbrechungen werden als Kalenderzeit und als Summe der aktiven Schrittdauern ausgewiesen **[V]**.

## Offene Punkte

| Nr. | Punkt | Optionen und Empfehlung |
|---|---|---|
| OP-1 | Wer darf in Schritt 4 die unveränderte Standard-Richtlinie aktivieren? Laut Rollenmatrix (UX-Konzept 3.3) hat der Tenant owner kein Aktivierungsrecht. | (a) eigene Berechtigung «Plattformvorlage aktivieren» für Tenant owner; (b) Erstinhaber erhält bei Mandantenanlage zusätzlich Policy admin; (c) Plattform aktiviert die Vorlage bei Mandantenanlage, Schritt 4 ist reine Kenntnisnahme. Empfehlung (c), weil kein neuer Rechteweg entsteht. Entscheid Track sec. |
| OP-2 | Reicht die Selbstdeklaration einer Person für die Providerprüfung (§09), oder braucht es eine zweite Person bzw. eine Vorprüfung durch LeLu je Anbieter? Rechtliche Prüfung erforderlich. | Empfehlung: LeLu liefert je Anbieter eine vorgeprüfte Dokumentation als Vorschlag, der Mandant bestätigt je Punkt selbst. |
| OP-3 | Welche Standardregeln sind Plattform-Mindestregeln (GAP-A07)? Der Text in Schritt 4 hängt davon ab. | Kennzeichnung kommt vom Server; Text erst nach Entscheid fixieren. |
| OP-4 | Schnittstellen fehlen: Einrichtungsstatus, Organisation ändern, Einladungen (GAP-API-02), Routen und Verbindungstest (GAP-API-01), Testanfrage mit fester Text-ID statt Text im Request. | Änderungsvorschlag an Track api: `GET /api/v1/setup-status` (abgeleitet, nur lesend) und Testanfrage über Text-ID, damit der Client keinen Text senden kann. |
| OP-5 | Vorgabewerte für Raten- und Budgetlimits (P08) und ob der Assistent sie abfragt. | Empfehlung: nur anzeigen, Vorgabe aus Vertrag; Änderung im Einzelbildschirm. |
| OP-6 | Zeitbudget 15 Minuten ist Annahme. | Benutzbarkeitstest mit klickbarer Demo (§01 Discovery), fünf Personen ohne IT-Ausbildung; Budget je Schritt danach anpassen. |
| OP-7 | Anzeigenamen der Bereiche und Rollen auf Deutsch («Richtlinien», «Protokoll», «Mitglied», «Freigabe», «Inhaberin oder Inhaber») weichen von den Spezifikationsbegriffen (Policies, Audit, Member) ab; englische Texte fehlen. | Gemeinsames Glossar für alle Dokumente dieses Verzeichnisses; EN-Texte in einem Folgepaket. |
| OP-8 | Welche Anbieter im MVP auswählbar sind (P05: zwei Adapter; Charter Abschnitt 9: mehrere Anbieter). | Wird in `anbieter-und-modellrouten.md` als Änderungsvorschlag geführt; der Assistent zeigt nur freigeschaltete Anbieter. |
