# Organisation: Benutzer, Rollen und Einladungen

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §04 (Rollen und Rechte, Auth und Schlüssel, Audit und Fehler), §05 (`identities`, `memberships`, `teams`, `admin_events`), §06 (Control Plane, Fehlervertrag), §07 (Navigation, User Journey 1, UX Acceptance), §01 (P01, P02, Nicht-Ziele)

## 1. Zweck und Abgrenzung

Der Bereich «Organisation» (S-70, Pfad `/organisation`) zeigt, wer zur Organisation gehört, mit welchen Rollen. Die Inhaberin oder der Inhaber lädt dort Personen ein, ändert Rollen, sperrt Zugänge und genehmigt den befristeten Supportzugriff.

Grundlage ist `docs/ux/ux-konzept.md` (Screen-Inventar 3.1, Navigation 3.2, Rollenmatrix 3.3, Barrierefreiheit 8, RISK-UX-12). Dieses Dokument wiederholt das nicht. Kennzeichnung wie dort: **[S]** Spezifikation, **[V]** Vorschlag, **[A]** Annahme.

Abgrenzung:

- Servicekonten und API-Schlüssel stehen in `api-schluessel-und-servicekonten.md`, nicht hier.
- Der Demo-Schnitt D1 (Charter Abschnitt 13) enthält weder OIDC noch Rollenmodell noch Supportzugriff. Im Demo erscheint der Bereich «Organisation» nicht in der Navigation. Dieses Dokument beschreibt das Ziel für das MVP.
- Es gibt keine eigene Passwortverwaltung [S §02 Stack, P01]. Kein Bildschirm dieses Bereichs enthält ein Passwortfeld.

## 2. Rollen: Bezeichnungen und Bedeutung

Rollen sind additiv; eine Person kann mehrere Rollen halten (UX-Konzept 3.3, Threat Model 9.4, Entscheid E-06). Es gibt keine Wildcard-Rolle [S §04].

| Rolle (Spec) | Anzeigename | Was die Rolle darf und was nicht (wörtlicher Hilfetext) |
|---|---|---|
| Tenant owner | Inhaberin oder Inhaber | «Verwaltet Mitglieder, Anbieter und API-Schlüssel und genehmigt den Supportzugriff; ändert keine Richtlinien und sieht das Protokoll nur mit der zusätzlichen Rolle Protokolleinsicht.» |
| Policy admin | Richtlinienverwaltung | «Erstellt Entwürfe von Richtlinien und aktiviert Verschärfungen; eine Lockerung kann sie oder er nicht allein aktivieren.» |
| zweiter berechtigter Freigeber [V als eigene Rolle] | Freigabe | «Prüft Entwürfe anderer Personen und gibt sie frei, auch Lockerungen; eigene Entwürfe kann sie oder er nicht freigeben.» |
| Auditor | Protokolleinsicht | «Sieht das Protokoll mit Metadaten und exportiert es; sieht nie Inhalte von Anfragen und ändert keine Einstellungen.» |
| Member | Mitglied | «Nutzt den Webchat mit den freigegebenen Modellen; sieht keine Verwaltungsbereiche.» |
| Service account | Servicekonto | «Technisches Konto für Ihre eigenen Anwendungen, das nur über einen API-Schlüssel arbeitet; es kann sich nicht an der Oberfläche anmelden.» |
| Supportzugriff | Support von LeLu (befristet) | «Liest nach Ihrer Genehmigung für eine begrenzte Zeit Übersicht, Richtlinien und Protokoll; ändert nichts und sieht keine Inhalte von Anfragen.» |
| Platform operator | – (nicht angezeigt) | Kein Zugang über die Oberfläche des Mandanten [S §04]. |

Einladbar sind nur die Rollen Inhaberin oder Inhaber, Richtlinienverwaltung, Freigabe, Protokolleinsicht und Mitglied. Servicekonto und Supportzugriff entstehen nur über ihre eigenen Abläufe (Abschnitt 6 und `api-schluessel-und-servicekonten.md`).

## 3. Rollenmatrix: Rolle × Navigationsbereich × Aktion

Legende: **S** sehen, **B** bearbeiten (inkl. anlegen, nutzen, löschen), **F** freigeben (aktivieren, genehmigen), **–** Bereich nicht sichtbar. Abgeleitet aus §04 Rollen und Rechte und den Scopes in §06; die Zuordnung Rolle → Scope ist in der Spezifikation nicht festgelegt und folgt dem Vorschlag in Threat Model 9.4 (GAP-SEC-03). Zellen mit [A] sind Annahmen dieses Dokuments.

| Rolle | Webchat | Übersicht | Richtlinien | Anbieter und Modelle | Protokoll | API-Schlüssel | Organisation |
|---|---|---|---|---|---|---|---|
| Inhaberin oder Inhaber | – ¹ | S | S | S B F ² | – ¹ | S B | S B F ³ |
| Richtlinienverwaltung | – ¹ | – ⁴ | S B F ⁵ | S ⁶ | – | – | – |
| Freigabe | – ¹ | – | S F ⁷ | S ⁶ | – | – | – |
| Protokolleinsicht | – ¹ | S | S | S ⁶ | S ⁸ | – | – [A] |
| Mitglied | B | – | – | – | – | – | – |
| Servicekonto | – (nur API) | – | – | – | – | – | – |
| Support von LeLu | – | S ⁹ | S ⁹ | – | S ⁹ | – | – |

¹ Nur mit zusätzlich vergebener Rolle Mitglied bzw. Protokolleinsicht. ² Aktivieren einer Route durch die Inhaberin oder den Inhaber allein, gemäss Empfehlung in `anbieter-und-modellrouten.md` OP-1 (offen; Threat Model 9.5 Regel 6 schlägt für neue Routen eine zweite Freigabe vor). ³ F = Supportzugriff genehmigen und beenden. ⁴ GAP-UX-09. ⁵ F nur ohne Lockerung. ⁶ [V] nur lesend, weil Richtlinien und Protokoll auf Routen verweisen. ⁷ Nicht für eigene Entwürfe. ⁸ inkl. Export. ⁹ Nur während eines genehmigten, nicht abgelaufenen Supportzugriffs, nur lesend [A: §04 nennt keinen Umfang].

Aktionen innerhalb von «Organisation»:

| Aktion | Inhaberin oder Inhaber | alle übrigen Rollen |
|---|---|---|
| Mitgliederliste und Einladungen sehen | ja | nein [A] |
| Eigene Rollen sehen | ja | ja, im Konto-Menü unter «Meine Rollen» (aus `GET /api/v1/me`) |
| Person einladen, Einladung erneut senden oder zurückziehen | ja | nein |
| Rollen anderer Personen ändern | ja, mit Regeln R-1 bis R-4 | nein |
| Eigene Rollen erweitern | nein (R-2) | nein |
| Person sperren, entsperren, entfernen | ja, mit Regel R-1 | nein |
| Supportzugriff genehmigen, beenden | ja | nein |

Die Oberfläche blendet nicht erlaubte Aktionen aus; der Server erzwingt jede Regel unabhängig davon [S §07].

## 4. Aufbau des Bereichs

Kopf: Überschrift H1 «Organisation», darunter der Name der Organisation als Text. Unternavigation als Links mit eigenen Pfaden (`aria-current="page"`, keine ARIA-Tabs): «Mitglieder» (`/organisation/members`), «Einladungen» (`/organisation/invitations`), «Supportzugriff» (`/organisation/support`). Hauptaktion rechts neben der Überschrift: «Person einladen».

Liste «Mitglieder» (Tabelle mit `caption` «Mitglieder der Organisation»):

| Spalte | Inhalt |
|---|---|
| Name | Anzeigename aus dem Login der Organisation; fehlt er, die E-Mail-Adresse |
| E-Mail-Adresse | aus dem Login der Organisation |
| Rollen | Anzeigenamen, durch Komma getrennt |
| Status | «Aktiv» oder «Gesperrt» als Wort, mit Symbol |
| Aktionen | «Rollen ändern», «Sperren» bzw. «Entsperren», «Entfernen» |

Bewusst nicht angezeigt: letzte Anmeldung, Anzahl Anfragen, Nutzungszeiten [V, §01 Nicht-Ziele: keine verdeckte Mitarbeitendenüberwachung, keine individuellen Rankings]. Die eigene Zeile trägt den Zusatz «(Sie)».

Liste «Einladungen»: E-Mail-Adresse, vorgesehene Rollen, «Gültig bis TT.MM.JJJJ» oder «Abgelaufen am TT.MM.JJJJ», Aktionen «Erneut senden», «Zurückziehen».

Teams (§05 `teams`, `team_members`): Die Spezifikation nennt keinen Zweck in der Oberfläche. Der Bereich zeigt Teams erst, wenn der Zweck entschieden ist (OP-4).

## 5. Einladung und Zustände

### 5.1 Formular «Person einladen» (Seite `/organisation/invitations/new`)

| Nr. | Beschriftung (wörtlich) | Typ | Hilfetext (wörtlich) |
|---|---|---|---|
| 1 | «E-Mail-Adresse (Pflichtfeld)» | Textfeld, `type="email"`, `autocomplete="off"` | «An diese Adresse senden wir die Einladung. Die Person meldet sich später mit dem Login Ihrer Organisation an, das zu dieser Adresse gehört.» |
| 2 | «Rollen (mindestens eine)» | Gruppe von Kontrollkästchen (`fieldset`/`legend`), «Mitglied» vorausgewählt | Je Kästchen der Hilfetext aus Abschnitt 2 |

Hinweis über der Schaltfläche (nicht wegklickbar): «Gateway AI vergibt kein Passwort. Die Person meldet sich mit dem bestehenden Login Ihrer Organisation an.» Schaltflächen: «Einladung senden» (Hauptaktion), «Abbrechen».

Wählt die einladende Person Richtlinienverwaltung und Freigabe zusammen, erscheint der Hinweis: «Diese Person kann Entwürfe erstellen und Entwürfe anderer freigeben. Eigene Entwürfe kann sie nicht freigeben.»

### 5.2 Ablauf

```mermaid
sequenceDiagram
    participant O as Inhaberin/Inhaber
    participant G as Gateway AI
    participant P as Eingeladene Person
    participant I as Login der Organisation (OIDC)
    O->>G: E-Mail-Adresse und Rollen
    G->>G: Einladung «ausstehend», Einladungscode einmalig, befristet
    G-->>P: Einladungs-E-Mail mit Link
    P->>G: Link öffnen: Seite «Einladung annehmen»
    P->>I: «Mit dem Login Ihrer Organisation anmelden» (Code + PKCE)
    I-->>G: bestätigte Identität (Issuer, Subject, E-Mail)
    G->>G: Prüfen: Code gültig, Issuer erwartet, E-Mail stimmt überein
    G-->>P: Mitgliedschaft «aktiv» angelegt, weiter zu Nutzungshinweisen (S-03)
```

Regeln zum Ablauf:

1. Der Einladungscode ist zufällig, einmal verwendbar und 7 Tage gültig [A]. Gespeichert wird nur ein Digest, wie bei API-Schlüsseln [V, §04 Auth und Schlüssel].
2. Die Einladung wird in der authentifizierten Sitzung eingelöst und ist an Mandant und erwarteten Issuer gebunden (Threat Model 9.1 Nr. 9). Zusätzlich muss die vom Login als bestätigt gemeldete E-Mail-Adresse mit der eingeladenen übereinstimmen [V, GAP-SEC-17]. Die E-Mail ist nur diese Zusatzprüfung, nie der Schlüssel der Identität. Ob der Login eine bestätigte E-Mail liefert, hängt vom Identitätsdienst ab (ADR-002, OP-2).
3. Erst bei der Annahme entsteht die Mitgliedschaft für das Paar (Issuer, Subject) aus `identities`; vorher ist keine Identität bekannt. Mandant und Rollen kommen ausschliesslich aus der Mitgliedschaft, nie aus dem Browser [S P02].
4. «Erneut senden» erzeugt einen neuen Code und macht den alten ungültig. «Zurückziehen» macht den Code sofort ungültig.
5. Ausnahme von UX-101: Der Einladungscode steht im Pfad des E-Mail-Links. Beim ersten Aufruf übernimmt der Server ihn in die Vor-Login-Sitzung und leitet auf `/invite` ohne Code um; Referrer-Policy `no-referrer` (Threat Model 9.3) [V].

### 5.3 Zustände einer Mitgliedschaft

```mermaid
stateDiagram-v2
    [*] --> ausstehend: Einladung gesendet
    ausstehend --> aktiv: Einladung angenommen
    ausstehend --> [*]: zurückgezogen oder abgelaufen und gelöscht
    aktiv --> gesperrt: Sperren
    gesperrt --> aktiv: Entsperren
    aktiv --> [*]: Entfernen
    gesperrt --> [*]: Entfernen
```

| Zustand | Datenfeld [V] | Anzeige | Wirkung |
|---|---|---|---|
| ausstehend | `invitations.status = pending` (noch keine Mitgliedschaft, da die Identität erst bei der Annahme bekannt ist) | «Gültig bis TT.MM.JJJJ» bzw. «Abgelaufen am TT.MM.JJJJ» | kein Zugang |
| aktiv | `memberships.status = active` | «Aktiv» | Zugang gemäss Rollen |
| gesperrt | `memberships.status = suspended` | «Gesperrt seit TT.MM.JJJJ» | kein Zugang, Rollen bleiben gespeichert |

Abgelaufene Einladungen bleiben 30 Tage sichtbar und werden danach gelöscht [A].

### 5.4 Einladungs-E-Mail (wörtlich, synthetisches Beispiel)

Absender: `Gateway AI <no-reply@gateway.example.test>` · Antwortadresse: Adresse der einladenden Person, hier `anna.muster@example.test`

Betreff: «Einladung zu Gateway AI: Beispiel Treuhand AG»

> Guten Tag
>
> Anna Muster hat Sie eingeladen, Gateway AI für die Organisation «Beispiel Treuhand AG» zu nutzen. Vorgesehene Rolle: Mitglied. Sie nutzen damit den Webchat mit den freigegebenen Modellen.
>
> So nehmen Sie die Einladung an:
> 1. Öffnen Sie den folgenden Link: https://gateway.example.test/invite/…
> 2. Melden Sie sich mit dem Login Ihrer Organisation an, mit dem Sie auch andere Firmenanwendungen nutzen. Ein separates Passwort für Gateway AI gibt es nicht.
>
> Die Einladung gilt bis 21.12.2026 und für die Adresse marco.beispiel@example.test.
>
> Gateway AI prüft Texte vor dem Versand an ein KI-Modell und ersetzt erkannte Personendaten durch Platzhalter. Die Erkennung ist nicht lückenlos.
>
> Haben Sie diese Einladung nicht erwartet, können Sie diese E-Mail ignorieren. Ohne Ihre Anmeldung entsteht kein Zugang.

Regeln: Text- und einfache HTML-Fassung, keine externen Bilder, keine Zählpixel, keine Weiterleitungslinks; der Link enthält nur den Einladungscode [V, §07 UX Acceptance].

### 5.5 Seite «Einladung annehmen» (`/invite/…`, ohne Anmeldung erreichbar)

Überschrift: «Einladung zu Beispiel Treuhand AG». Text: «Sie wurden mit der Rolle Mitglied eingeladen. Melden Sie sich mit dem Login Ihrer Organisation an, um die Einladung anzunehmen.» Schaltfläche: «Mit dem Login Ihrer Organisation anmelden». Keine Eingabefelder. Die Seite zeigt nur Organisationsname, Rollen und Ablaufdatum; die eingeladene Adresse erscheint teilweise verdeckt («m…@example.test») [V].

## 6. Supportzugriff

| Nr. | Festlegung |
|---|---|
| SZ-1 | Der Support von LeLu stellt eine Anfrage mit Ticketnummer, gewünschtem Umfang (Übersicht, Richtlinien, Protokoll; nur lesen) und Dauer [A: §04 nennt Genehmigung, Befristung und Audit, keinen Ablauf]. |
| SZ-2 | Jede Inhaberin und jeder Inhaber erhält eine E-Mail und sieht die Anfrage unter «Supportzugriff» mit: Ticketnummer, Umfang, beantragter Dauer, Zeitpunkt der Anfrage. |
| SZ-3 | Genehmigen: Kontrollkästchen «Umfang» (wie beantragt vorausgewählt, nur abwählbar) und Auswahl «Dauer» (Optionsfelder «4 Stunden», «1 Arbeitstag (8 Stunden)», «3 Tage»; angeboten werden nur Werte bis zur beantragten Dauer; Höchstdauer 3 Tage [A]). Schaltflächen «Für {Dauer} genehmigen», «Ablehnen». Umfang und Dauer können nur verkleinert werden. |
| SZ-4 | Ein aktiver Zugriff ist in der Kopfzeile für alle Personen mit Verwaltungsrollen sichtbar: «Supportzugriff aktiv bis 16.12.2026, 17:00» mit Link «Details» (dauerhaft, nicht schliessbar, UX-Konzept 3.3 Fussnote 5). |
| SZ-5 | «Supportzugriff jetzt beenden» ist jederzeit möglich und wirkt sofort wie R-3. Nach Ablauf endet der Zugriff automatisch, ohne Verlängerung; eine neue Anfrage braucht eine neue Genehmigung. |
| SZ-6 | Anfrage, Genehmigung, Ablehnung, Beendigung und jeder Lesezugriff des Supports werden protokolliert [S §04] und sind in «Protokoll» für die Protokolleinsicht sichtbar. Weil die Inhaberin oder der Inhaber das Protokoll ohne Zusatzrolle nicht sieht (E-06), zeigt «Supportzugriff» zusätzlich einen Verlauf mit Zeitpunkt, Bereich und Ticketnummer [V, Threat Model 9.6: für den Mandanten sichtbar]. |

Hinweistext auf der Genehmigungsseite (wörtlich, nicht wegklickbar):

> «Keine Rohtexte: Gateway AI speichert keine Inhalte von Anfragen und Antworten. Auch der Support kann sie deshalb nicht einsehen. Er sieht nur die Bereiche, die Sie genehmigen. Im Protokoll sind das Metadaten wie Zeitpunkt, Entscheidung, Richtlinienversion und Anzahl erkannter Kategorien, in der Übersicht Zahlen, in den Richtlinien die Regeln einschliesslich Ihrer eigenen Begriffe. Er kann nichts ändern. Jeder Zugriff wird protokolliert.»

Zustände: «Keine Anfrage» (Text: «Zurzeit hat der Support keinen Zugriff und keine offene Anfrage.»), «Angefragt», «Aktiv bis …», «Abgelaufen am …», «Beendet am … durch {Name}», «Abgelehnt».

## 7. Schutzregeln

| Nr. | Regel | Durchsetzung |
|---|---|---|
| R-1 | Die letzte aktive Inhaberin bzw. der letzte aktive Inhaber kann nicht entfernt, gesperrt oder herabgestuft werden, auch nicht durch sich selbst. | Server prüft in derselben Transaktion mit Sperre auf den Mitgliedschaften des Mandanten, damit zwei gleichzeitige Herabstufungen nicht beide gelingen [V]. UI: Aktion fehlt in dieser Zeile; Text «Sie sind die einzige Inhaberin oder der einzige Inhaber. Ernennen Sie zuerst eine weitere Person zur Inhaberin oder zum Inhaber.» |
| R-2 | Niemand erweitert die eigenen Rollen. Das gilt auch für die Inhaberin oder den Inhaber (etwa die Rolle Protokolleinsicht, E-06). Eigene Rollen ablegen ist erlaubt, ausser R-1 greift. | Server vergleicht Akteur und Ziel-Identität. UI: im Dialog «Rollen ändern» der eigenen Zeile sind nicht gehaltene Rollen nicht wählbar, mit Text «Eigene Rollen kann nur eine andere Inhaberin oder ein anderer Inhaber erweitern.» |
| R-3 | Sperren und Entfernen wirken sofort: alle Sitzungen der Person in diesem Mandanten werden serverseitig beendet; die nächste Anfrage erhält 401. Eine bereits an den Anbieter gesendete Anfrage lässt sich nicht zurückholen [S §03 Fail closed]. | Serverseitige Sitzungen (Threat Model E-09), Mitgliedschaft und Rollen werden bei jeder Anfrage geprüft, kein Rechte-Cache [V, analog Threat Model 9.2]. Prüfpunkt: Die erste Anfrage nach der Bestätigung wird abgewiesen. |
| R-4 | Die Vergabe der Rollen Richtlinienverwaltung, Freigabe und Protokolleinsicht wird allen Inhaberinnen und Inhabern per E-Mail gemeldet; ebenso Vergabe, Entzug, Sperre und Entfernen der Rolle Inhaberin oder Inhaber [V]. | Threat Model 9.4 und 9.5 Regel 9 (Rollenvergabe ist nur detektiv absicherbar, auch gegen eine zweite Identität derselben Person). |
| R-5 | Jede Änderung (Einladung, Rollen, Sperre, Entfernen, Supportzugriff) erzeugt ein `admin_events`-Eintrag mit Akteur, Aktion, Ziel-ID und Rollen vorher/nachher; keine E-Mail-Adressen im Eintrag [V, §04 Audit]. | append-only Schreibrolle [S §05]. |
| R-6 | Gleichzeitige Änderungen: `If-Match` mit Version; die zweite Änderung scheitert mit F-08 [S §06]. | 412 gemäss API-ABW-01. |
| R-7 | Entfernen löscht nur die Mitgliedschaft, nicht die globale Identität. Eine erneute Einladung ist möglich. API-Schlüssel gehören Servicekonten, nicht Personen, und bleiben gültig; der Dialog empfiehlt, Schlüssel zu ersetzen, welche die Person kannte. | GAP-SEC-17, RISK-SEC-26 |
| R-8 | Eine Sperre im Login der Organisation beendet den Zugang spätestens bei Ablauf der Sitzung. Für sofortige Wirkung sperrt die Inhaberin oder der Inhaber zusätzlich hier. | GAP-SEC-17, ADR-002 |

Dialog «Rollen ändern» zeigt vorher und nachher nebeneinander (RISK-UX-12): «Bisher: Mitglied. Neu: Mitglied, Freigabe.» Schaltflächen «Rollen speichern», «Abbrechen».

Dialog «Person sperren?»: «{Name} wird sofort abgemeldet und kann Gateway AI nicht mehr nutzen. Die Rollen bleiben gespeichert. Sie können die Sperre jederzeit aufheben.» Schaltflächen «Sperren», «Abbrechen» (erhält den Fokus).

Dialog «Person entfernen?»: «{Name} verliert sofort den Zugang zu dieser Organisation. Einträge im Protokoll bleiben gemäss Aufbewahrungsfrist erhalten. API-Schlüssel der Servicekonten bleiben gültig. Kannte die Person solche Schlüssel, ersetzen Sie diese unter API-Schlüssel.» Schaltflächen «Entfernen», «Abbrechen» (erhält den Fokus).

## 8. Zustände der Ansicht

| Zustand | Anzeige (wörtlich) | Nächster Schritt |
|---|---|---|
| Leer, Mitglieder | Überschrift «Sie sind bisher allein in dieser Organisation». Text: «Laden Sie Personen ein, die den Webchat nutzen oder Richtlinien betreuen sollen.» | Schaltfläche «Person einladen» |
| Leer, Einladungen | «Es gibt keine offenen Einladungen.» | Link «Person einladen» |
| Lädt | Tabellenkopf sichtbar, darunter «Mitglieder werden geladen.» als `role="status"`; Höhe reserviert, bei `prefers-reduced-motion` statisch | nach 10 Sekunden zusätzlich «Das dauert länger als üblich.» mit «Erneut laden» |
| Fehler beim Laden | Überschrift «Die Mitgliederliste konnte nicht geladen werden». Text: «Gateway AI hat vom Server keine Antwort erhalten. Mitglieder und Rollen sind unverändert. Laden Sie die Liste erneut. Bleibt der Fehler, melden Sie dem Support die Kennung {request_id}.» | «Erneut laden» |
| Fehlende Berechtigung (Direktaufruf) | Überschrift «Kein Zugriff». Text: «Diesen Bereich sieht nur die Inhaberin oder der Inhaber der Organisation. Es wurden keine Daten geladen. Ihre eigenen Rollen sehen Sie im Konto-Menü unter ‹Meine Rollen›.» | Link «Zur Startseite» |
| Leer, Supportzugriff | «Zurzeit hat der Support keinen Zugriff und keine offene Anfrage.» (Abschnitt 6) | kein Handlungsbedarf; Link «Was der Support sehen darf» zum Hinweis «Keine Rohtexte» |
| Lädt und Fehler in «Einladungen» und «Supportzugriff» | wie bei den Mitgliedern, mit «Einladungen werden geladen.» bzw. «Supportzugriff wird geladen.» und angepasster Überschrift | «Erneut laden» |
| Rechte während der Sitzung entzogen (403) | «Ihre Rollen wurden geändert. Diese Aktion ist für Sie nicht mehr möglich. Laden Sie die Seite neu, um mit Ihren aktuellen Rechten weiterzuarbeiten.» | Schaltfläche «Neu laden» |
| Eintrag nicht gefunden (404, auch fremder Mandant) | «Diese Person oder Einladung gibt es nicht oder nicht mehr. Die Mitgliederliste zeigt den aktuellen Stand.» | Link «Zur Mitgliederliste» |

## 9. Fehlermeldungen (was ist passiert, was bedeutet es, was können Sie tun)

| ID | Auslöser | Text |
|---|---|---|
| F-01 | E-Mail leer oder ungültig | «Die E-Mail-Adresse fehlt oder ist unvollständig. Ohne gültige Adresse kann keine Einladung versendet werden. Prüfen Sie die Schreibweise, zum Beispiel name@example.test.» |
| F-02 | keine Rolle gewählt | «Es ist keine Rolle ausgewählt. Ohne Rolle hätte die Person keinen Zugang. Wählen Sie mindestens eine Rolle.» |
| F-03 | Adresse bereits Mitglied oder eingeladen | «Diese Person ist bereits Mitglied oder eingeladen. Es wurde keine zweite Einladung versendet. Ändern Sie bei Bedarf die Rollen in der Mitgliederliste.» |
| F-04 | R-1 verletzt | «Die letzte Inhaberin oder der letzte Inhaber kann nicht entfernt, gesperrt oder herabgestuft werden. Sonst könnte niemand mehr die Organisation verwalten. Ernennen Sie zuerst eine weitere Person zur Inhaberin oder zum Inhaber.» |
| F-05 | R-2 verletzt | «Eigene Rollen können Sie nicht erweitern. Das verhindert, dass sich jemand selbst mehr Rechte gibt. Bitten Sie eine andere Inhaberin oder einen anderen Inhaber.» |
| F-06 | Versand der E-Mail fehlgeschlagen | «Die Einladung ist gespeichert, aber die E-Mail konnte nicht versendet werden. Die Person weiss noch nichts davon. Wählen Sie in der Liste ‹Einladungen› die Aktion ‹Erneut senden›.» |
| F-07 | 429 RATE_LIMITED | «Es wurden in kurzer Zeit zu viele Einladungen gesendet. Die letzte wurde nicht versendet. Warten Sie {Sekunden} Sekunden und versuchen Sie es erneut.» |
| F-08 | 412 Versionskonflikt | «Eine andere Person hat diesen Eintrag inzwischen geändert. Ihre Änderung wurde nicht gespeichert. Laden Sie die Liste neu und prüfen Sie den aktuellen Stand.» |
| F-09 | Annahme: Code abgelaufen, ersetzt oder zurückgezogen | «Diese Einladung ist nicht mehr gültig. Mit diesem Link entsteht kein Zugang. Bitten Sie die Person, die Sie eingeladen hat, um eine neue Einladung.» |
| F-10 | Annahme: E-Mail des Logins passt nicht | «Sie sind mit einem anderen Konto angemeldet als dem, für das die Einladung gilt. Die Einladung wurde nicht angenommen. Melden Sie sich ab und mit dem Konto der eingeladenen Adresse wieder an.» Schaltfläche «Abmelden und neu anmelden» |
| F-11 | Anmeldung einer gesperrten Person | «Ihr Zugang zu dieser Organisation ist gesperrt. Sie können Gateway AI für diese Organisation zurzeit nicht nutzen. Wenden Sie sich an die Inhaberin oder den Inhaber Ihrer Organisation.» |
| F-12 | Login der Organisation nicht erreichbar | «Der Login Ihrer Organisation antwortet nicht. Die Anmeldung ist deshalb nicht möglich. Versuchen Sie es in einigen Minuten erneut. Die Einladung bleibt bis zum Ablaufdatum gültig.» |
| F-13 | 503 oder 500 beim Speichern (500 `INTERNAL_ERROR` nur Vorschlag API-ABW-01, nicht in §06) | «Die Änderung wurde nicht gespeichert. Der Server hat die Anfrage nicht verarbeitet. Ihre Eingaben bleiben erhalten. Versuchen Sie es erneut. Kennung: {request_id}.» |

Meldungen enthalten keine internen Details und keine fremden E-Mail-Adressen; die selbst eingegebene Adresse steht nur am Feld [S §06 Fehlervertrag].

## 10. Verhalten bei 1280, 768 und 390 px

| Element | 1280 px | 768 px | 390 px |
|---|---|---|---|
| Navigation | Seitenleiste | Menü hinter beschrifteter Schaltfläche (UX-Konzept 3.2) | Menü |
| Unternavigation | waagrechte Linkreihe unter H1 | gleich, darf umbrechen | senkrechte Liste unter H1, jeder Link 48 px hoch |
| Mitgliederliste | Tabelle mit allen Spalten | Tabelle ohne Spalte E-Mail-Adresse (steht im Dialog und als zweite Zeile unter dem Namen) | je Person eine Karte: Name als Überschrift, Status als Wort darunter, Rollen und E-Mail als Paare «Beschriftung: Wert», Aktionen untereinander in voller Breite |
| «Person einladen» | rechts neben H1 | rechts neben H1 | unter H1, volle Breite |
| Formular | einspaltig, höchstens 640 px | einspaltig | einspaltig, Seitenrand 20 px, Schaltflächen untereinander, Hauptaktion zuerst |
| Dialoge | mittig, höchstens 560 px | mittig | volle Breite mit 20 px Rand |
| Banner Supportzugriff | in der Kopfzeile, eine Zeile | eine Zeile, bricht um | unter der Kopfzeile, volle Breite, nie verdeckt |

Kein horizontales Scrollen ausser in Tabellen ab 768 px; Umbruch bei 320 px und Zoom 200 % gemäss UX-Konzept 8.2. Abnahme 1280 px hell und dunkel, 768 px hell, 390 px hell und dunkel.

## 11. Tastaturbedienung und Barrierefreiheit (Ziel WCAG 2.2 AA)

Tab-Reihenfolge (keine positiven `tabindex`-Werte):

1. Liste: Sprunglink «Zum Inhalt», Kopfzeile inkl. Banner Supportzugriff, Navigation, Unternavigation, «Person einladen», Tabelle zeilenweise (Aktionen in der Reihenfolge «Rollen ändern», «Sperren», «Entfernen»).
2. Formular: Fehlerzusammenfassung (falls vorhanden), E-Mail-Adresse, Rollen-Kästchen in Tabellenreihenfolge, «Einladung senden», «Abbrechen».
3. Supportzugriff: Angaben der Anfrage (Text), Hinweis «Keine Rohtexte», Kontrollkästchen «Umfang», Optionsgruppe «Dauer», «Für {Dauer} genehmigen», «Ablehnen» bzw. «Supportzugriff jetzt beenden».

| Ereignis | Fokus danach |
|---|---|
| Seite oder Unterbereich geöffnet | H1 (`tabindex="-1"`); Seitentitel «Mitglieder – Organisation – Gateway AI» |
| Absenden mit Fehlern | Fehlerzusammenfassung «Bitte prüfen Sie diese Angaben ({n}):» mit Sprunglinks |
| Einladung gesendet | H1 der Liste Einladungen; Statusmeldung «Einladung an {Adresse} gesendet.» |
| Dialog geöffnet | «Abbrechen» bei Sperren und Entfernen, sonst erstes Feld |
| Dialog geschlossen | auslösende Schaltfläche; nach Entfernen die Überschrift der Liste |

| Nr. | Festlegung | WCAG 2.2 |
|---|---|---|
| A-1 | Beschriftungen dauerhaft sichtbar über dem Feld, kein Platzhaltertext als Beschriftung; Rollen als `fieldset` mit `legend` | 3.3.2, 1.3.1 |
| A-2 | Fehler am Feld (Text mit Symbol, `aria-invalid`, `aria-describedby`) und in der Zusammenfassung; Eingaben bleiben erhalten | 3.3.1, 3.3.3 |
| A-3 | Status, Rollen und Supportzugriff immer als Wort; Symbole nur Inline-SVG mit `currentColor` und `aria-hidden` | 1.4.1, 1.1.1 |
| A-4 | Dialoge modal mit Titel als Namen, Fokus bleibt im Dialog, Esc schliesst ohne Wirkung, Bestätigungsschaltfläche nennt die Handlung | 2.1.2, 2.4.3 |
| A-5 | Bestätigung vor Sperren, Entfernen, Rollenänderung und Genehmigung des Supportzugriffs | 3.3.4 |
| A-6 | Statusmeldungen in `role="status"`, Fehler beim Speichern in `role="alert"` | 4.1.3 |
| A-7 | Kontrast Text 4.5:1, Bediengrenzen und Fokusring 3:1, Fokusring 3 px mit 3 px Abstand, nicht von der Kopfzeile verdeckt | 1.4.3, 1.4.11, 2.4.7, 2.4.11 |
| A-8 | Schaltflächen und Felder mindestens 48 px hoch, auch die Aktionen in Tabellenzeilen (Hausstil), 8 px Abstand | 2.5.8 |
| A-9 | Anmeldung ohne Abtippen oder Merken: keine Passwortfelder, Login beim Identitätsdienst | 3.3.8 |
| A-10 | Tabelle mit `caption` und Kopfzellen; Kartenansicht als Definitionsliste | 1.3.1, 1.4.10 |

## 12. Fehlende Control-Plane-Endpunkte (Änderungsvorschlag)

§06 enthält keine Endpunkte für Mitglieder, Einladungen, Teams und Supportzugriff (bereits GAP-API-02, GAP-SEC-05; Entscheid OP-API-10 Option C offen). Die folgenden Pfade und Scopes sind **Änderungsvorschläge**, nicht Bestandteil der Spezifikation.

| Nr. | Methode und Pfad [V] | Scope [V] | Zweck |
|---|---|---|---|
| E-1 | `GET /api/v1/members` | `members:read` | Mitgliederliste mit Rollen, Status, Version; Cursor |
| E-2 | `PATCH /api/v1/members/{id}` mit `If-Match` | `members:manage` | Rollen ändern; erzwingt R-1, R-2 |
| E-3 | `POST /api/v1/members/{id}/suspend`, `.../reactivate` | `members:manage` | Sperren und Entsperren; beendet Sitzungen (R-3) |
| E-4 | `DELETE /api/v1/members/{id}` | `members:manage` | Mitgliedschaft entfernen |
| E-5 | `GET/POST /api/v1/invitations`, `DELETE /api/v1/invitations/{id}`, `POST /api/v1/invitations/{id}/resend` | `members:manage` | Einladungen verwalten |
| E-6 | `GET /bff/invitations/{code}` und Annahme im OIDC-Rücksprung | ohne Anmeldung bzw. Sitzung | Seite «Einladung annehmen», Bindung an Identität (GAP-API-03) |
| E-7 | `GET /api/v1/support-grants`, `POST /api/v1/support-grants/{id}/approve`, `.../reject`, `.../revoke` | `support:approve` | Supportzugriff genehmigen und beenden |
| E-8 | Anlage der Anfrage durch LeLu | Plattform-Ebene | in §06 nicht vorhanden (GAP-SEC-05) |

Datenmodell (§05), ebenfalls Änderungsvorschlag: `memberships` braucht `roles` als Menge statt `role`, `version`, `suspended_at` und wird erst bei der Annahme angelegt; neue Tabellen `invitations` (tenant_id, id, email, roles, code_digest, expires_at, invited_by, status) und `support_grants` (tenant_id, id, ticket_ref, scope, requested_at, approved_by, expires_at, revoked_at). `identities` enthält weder Anzeigename noch E-Mail; für die Liste in Abschnitt 4 sind beide nötig (Datenminimierung prüfen).

## Offene Punkte

| Nr. | Punkt | Optionen und Empfehlung |
|---|---|---|
| OP-1 | Endpunkte und Datenmodell aus Abschnitt 12 fehlen in §05/§06. | Option C von OP-API-10 für den MVP; Track api ergänzt den Vertrag mit Cross-Tenant-Tests je Pfad. |
| OP-2 | Bindung der Einladung an die Identität hängt davon ab, ob der Identitätsdienst eine bestätigte E-Mail liefert (ADR-002, GAP-SEC-17). | (a) Abgleich der bestätigten E-Mail; (b) Code allein genügt. Empfehlung (a); ohne bestätigte E-Mail keine Annahme. |
| OP-3 | Umfang, Höchstdauer und Ablauf des Supportzugriffs sind in §04 nicht festgelegt; Annahmen: nur lesen, höchstens 3 Tage. | Entscheid Owner LeLu KLG mit Track privacy; Aufnahme in Vertrag und Kundendokumentation (§09 «Supportzugriff»). |
| OP-4 | Zweck von Teams (§05) in der Oberfläche unklar (Freigabe von Routen je Team, Auswertung je Team?). | Bis zum Entscheid keine Teams in der Oberfläche; Mindestgruppengrösse bei Auswertungen je Team (GAP-UX-06). |
| OP-5 | Gültigkeit der Einladung (7 Tage) und Aufbewahrung abgelaufener Einladungen (30 Tage) sind Annahmen; die sofortige Wirkung der Sperre (R-3) setzt serverseitige Sitzungen ohne Rechte-Cache voraus (E-09 offen); englische Texte fehlen (§07). | Mit Track sec bestätigen; EN-Texte im Textkatalog nach Freigabe der deutschen Fassung. |
