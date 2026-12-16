# Anmeldung, Organisationswahl und Nutzungshinweise (S-01, S-02, S-03)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §07 User Journey 1, §07 UX Acceptance, §01 P01 und P02, §02 Stack-Vorschlag (OIDC), §04 Auth und Schlüssel, §06 Control Plane (Tenant-Auswahl); Charter §9, §11, §12, §13; UX-101, UX-102, UX-110, UX-111, GAP-UX-05

## 1. Zweck, Grundlage, Kennzeichnung

Dieses Dokument spezifiziert den Einstieg für Endnutzerinnen und Endnutzer: Anmeldeseite (S-01, `/login`), Rückkehr vom Identitätsanbieter, Organisationswahl (S-02, `/select-org`) und Nutzungshinweise (S-03, `/acceptable-use`) sowie die Fehlerfälle beim Anmelden.

Grundlage ist `docs/ux/ux-konzept.md` (Screen-Inventar 3.1, Navigationsfluss 3.2, UX-102, Sitzung und CSRF 7.4, Speicherverbot UX-106, Kriterien 8.2). Was dort steht, wird hier nicht wiederholt. Schnittstellen nach `docs/architecture/api-vertrag.md` 6.9 (`PUT /api/v1/me/tenant`, `TENANT_SELECTION_REQUIRED`) und BFF-Routen nach UX-Konzept 6.1 F3 (`/bff/auth/login`, `/bff/auth/callback`, `/bff/auth/logout`, `/bff/session`). Einladungsbindung nach `docs/security/threat-model.md` Abschnitt 9, Punkt 9.

Kennzeichnung: **[S]** Spezifikation, **[K]** aus dem UX-Konzept, **[V]** Vorschlag dieses Pakets, **Annahme** und **Änderungsvorschlag** wie in Abschnitt 11. Regeln `EIN-Rnn`, Texte `EIN-Tnn`, Fehlerfälle `EIN-Fn`. Alle Beispiele sind synthetisch (Organisationen «Muster Treuhand AG», «Beispiel Logistik GmbH»).

## 2. Ablauf

```mermaid
flowchart TD
    A["Einladung per E-Mail, Link mit Einladungstoken"] --> B["S-01 Anmeldeseite"]
    B -->|"Anmelden"| C["Identitätsanbieter der Organisation"]
    C -->|"abgebrochen"| F1["S-01 mit Fehler EIN-F1"]
    C -->|"nicht erreichbar"| F3["S-01 mit Fehler EIN-F3"]
    C -->|"Rückkehr mit Code"| D["Rückkehr: Gateway prüft Antwort und erstellt Sitzung"]
    D -->|"Vorgang abgelaufen oder ungültig"| F5["S-01 mit Fehler EIN-F5"]
    D -->|"Sitzung nicht erstellt"| F4["S-01 mit Fehler EIN-F4"]
    D --> E{"Aktive Mitgliedschaften"}
    E -->|"keine"| F2["S-01 mit Fehler EIN-F2"]
    E -->|"genau eine"| H{"Hinweise in aktueller Fassung bestätigt"}
    E -->|"mehrere"| G["S-02 Organisation wählen"]
    G -->|"Auswahl serverseitig abgelehnt"| G
    G --> H
    H -->|"nein"| I["S-03 Nutzungshinweise"]
    H -->|"ja"| J["S-10 Chat"]
    I -->|"bestätigt"| J
    I -->|"Abmelden"| B
    D -->|"Einladung ungültig"| F6["S-01 mit Fehler EIN-F6"]
    F1 & F2 & F3 & F4 & F5 & F6 -->|"Erneut anmelden"| B
```

**EIN-R01 [V]** Der Rücksprung vom Identitätsanbieter endet serverseitig (BFF) und leitet auf genau ein Ziel weiter: `/select-org`, `/acceptable-use`, `/chat` oder `/login?error=<Wert>`. Erlaubte Werte für `error`: `cancelled`, `not_authorized`, `idp_unavailable`, `session_failed`, `expired`, `invitation_invalid` (UX-101: nur feste Wertemengen in der URL). Unbekannte Werte zeigen EIN-F4.
**EIN-R02 [S]** Code, Token, Claims und `state` erscheinen nie in einer Adresse, die die Oberfläche anzeigt, und nie im Browserspeicher (§04: keine Tokens im localStorage; UX-106). Die Adresse nach der Weiterleitung enthält keine Parameter des Identitätsanbieters.
**EIN-R03 [V]** Nach erfolgreicher Anmeldung bringt die Oberfläche die Person nur zum Chat (`/chat`), nie zu einer aus der Adresse übernommenen Rücksprungadresse. Das verhindert offene Weiterleitungen und Inhalte in der URL.

## 3. S-01 Anmeldeseite

Skizze bei 1280 px, Grundzustand.

```text
+------------------------------------------------------------------------------+
| B1 Kopf: Gateway AI                                         Sprache DE|EN     |
+------------------------------------------------------------------------------+
|              +------------------------------------------------+              |
|              | B2 Karte                                       |              |
|              | Anmelden bei Gateway AI                (H1)    |              |
|              | [Fehlerbox EIN-Fn, nur im Fehlerfall]          |              |
|              | Sie melden sich mit dem Konto Ihrer            |              |
|              | Organisation an. Ihr Passwort geben Sie nur    |              |
|              | beim Anmeldedienst Ihrer Organisation ein.     |              |
|              | [ Mit dem Konto Ihrer Organisation anmelden ]  |              |
|              |                                                |              |
|              | Was Gateway AI tut                     (H2)    |              |
|              | EIN-T06 / EIN-T07 / EIN-T08                    |              |
|              +------------------------------------------------+              |
|                                                                              |
|  B3 Fusszeile: Gateway AI von LeLu KLG · lelu.one · Impressum · Datenschutz  |
+------------------------------------------------------------------------------+
```

**EIN-R10 [S]** Kein Feld für Benutzername, E-Mail oder Passwort und kein Auswahlfeld für einen Identitätsanbieter (§02: keine selbst entwickelte Passwortauthentisierung; §01 P01).
**EIN-R11 [V]** Genau eine gefüllte Schaltfläche (EIN-T04). Sie ist ein Link auf `/bff/auth/login` (volle Navigation, kein `fetch`), damit der Ablauf ohne JavaScript-Zustand funktioniert.
**EIN-R12 [V]** Kam die Person über eine Einladung, trägt die Schaltfläche das Einladungstoken als Parameter an `/bff/auth/login` weiter; die Seite zeigt zusätzlich EIN-T05. Die Seite nennt vor der Anmeldung keinen Organisationsnamen aus dem Token (keine Auskunft an Unangemeldete).
**EIN-R13 [V]** Der Abschnitt «Was Gateway AI tut» ist immer sichtbar, auch im Fehlerfall, und enthält keine Werbeaussage (Charter §12). EIN-T08 entspricht `allgemein.app.coverage_note` im Katalog.
**EIN-R14 [V]** Wer mit gültiger Sitzung `/login` aufruft, wird zu `/chat` weitergeleitet. Nach dem Abmelden zeigt S-01 EIN-T09 als Statushinweis.
**EIN-R15 [V]** Während der Weiterleitung zum Identitätsanbieter zeigt die Schaltfläche nach Aktivierung EIN-T10 und bleibt fokussierbar (`aria-disabled="true"`), damit ein Doppelklick keinen zweiten Vorgang startet.
**EIN-R16 [V]** Am unteren Rand der Seite steht klein und zentriert die Fusszeile B3: «Gateway AI von LeLu KLG» und die Links «lelu.one» (`https://lelu.one/`), «Impressum» (`https://lelu.one/impressum`) und «Datenschutz» (`https://lelu.one/datenschutz`). Die Links öffnen ein neues Fenster ohne Opener und ohne Referrer (`rel="noopener noreferrer"`, `referrerpolicy="no-referrer"`), haben feste Adressen ohne Werte aus Sitzung, Adresszeile oder Eingaben und laden nichts von lelu.one nach. In D1 umgesetzt, zusammen mit dem Dialog «Über Gateway AI» in der Seitenleiste (`docs/ux/designsystem/tokens-und-kontrastnachweis.md`, Abschnitt 10).

## 4. Rückkehr vom Identitätsanbieter

**EIN-R20 [V]** Die Rückkehr hat keine eigene Seite der Oberfläche. Dauert die serverseitige Prüfung länger als 1 Sekunde, liefert das Gateway eine schlichte Zwischenseite ohne Skript mit EIN-T11; nach 15 Sekunden ohne Ergebnis zeigt sie EIN-F4. **Annahme:** Schwellen 1 und 15 Sekunden, ohne Messwerte.
**EIN-R21 [K]** Das Gateway prüft Issuer, Audience, Signatur, Ablauf und `state` (§04 Auth-Angriff; Threat Model 9). Welche Prüfung fehlschlug, erfährt die Person nicht; sie sieht EIN-F4 oder EIN-F5.
**EIN-R22 [K]** Eine Einladung wird erst nach erfolgreicher Anmeldung eingelöst und an Issuer und Subject der Identität gebunden, nie an die E-Mail-Adresse (Threat Model 9, Punkt 9).

## 5. S-02 Organisationswahl

### 5.1 Verhalten nach Anzahl aktiver Mitgliedschaften

| Aktive Mitgliedschaften | Verhalten | Regel |
|---|---|---|
| keine | Keine Sitzung mit Organisation; Weiterleitung auf S-01 mit EIN-F2. Die Identitätssitzung wird beendet. | §06: Tenant aus validierter Membership |
| genau eine | S-02 entfällt. Das Gateway bindet die Organisation serverseitig an die Sitzung; weiter zu S-03 oder S-10. Die Organisation steht danach dauerhaft im Kopf (`allgemein.app.organisation_label`). | api-vertrag 6.9 |
| mehrere | S-02 erscheint. Keine Vorauswahl, kein zuletzt genutzter Wert (kein Browserspeicher, UX-106). | §06: nur explizite Auswahl mit serverseitiger Prüfung |

### 5.2 Aufbau und Regeln

Karte mit H1 EIN-T20, Text EIN-T21, Gruppe `fieldset` mit `legend` EIN-T22 und je Organisation einem Radioknopf (Anzeigename, darunter in `text-muted` die Rolle, z. B. «Muster Treuhand AG», «Rolle: Mitglied»), primäre Schaltfläche EIN-T23, Textaktion EIN-T24 (Abmelden). Sortierung alphabetisch nach Anzeigename.

**EIN-R30 [S]** Die Auswahl sendet `PUT /api/v1/me/tenant` mit der technischen ID. Erst die Serverantwort gilt; die Oberfläche setzt die Organisation nie selbst.
**EIN-R31 [V]** «Weiter» ohne Auswahl zeigt EIN-T25 am Feld und in einer Fehlerzusammenfassung über der Gruppe; Fokus auf die Zusammenfassung.
**EIN-R32 [V]** Lehnt der Server die Auswahl ab (Mitgliedschaft inzwischen inaktiv, 403 oder 404), lädt S-02 die Liste über `GET /api/v1/me` neu und zeigt EIN-T26. Ist danach keine Mitgliedschaft übrig, gilt EIN-F2.
**EIN-R33 [V]** Ab 8 Organisationen erscheint über der Gruppe ein Suchfeld mit dauerhafter Beschriftung EIN-T27, das die Liste nur clientseitig filtert. **Annahme:** Schwelle 8.

### 5.3 Späterer Wechsel der Organisation

**EIN-R35 [V]** Auslöser ist der Eintrag «Organisation wechseln» im Kontomenü (`allgemein.nav.account.switch_organisation`); er erscheint nur bei mehr als einer aktiven Mitgliedschaft.
**EIN-R36 [V]** Enthält der Chat einen Verlauf oder einen Entwurf, öffnet sich vorher der modale Dialog EIN-T30 bis EIN-T33. Fokus beim Öffnen auf der Nebenaktion EIN-T33; Esc wirkt wie EIN-T33. Ist der Chat leer, führt der Eintrag direkt zu S-02.
**EIN-R37 [K]** Mit Bestätigung löscht die Oberfläche Verlauf und Entwurf sofort, danach S-02 im Wechselmodus: zusätzlich Textaktion EIN-T34 zurück zum Chat der bisherigen Organisation (dann leer).
**EIN-R38 [K]** Nach erfolgreichem Wechsel rotiert das Gateway die Sitzung; das CSRF-Token wird neu geholt (UX-110). Andere offene Tabs scheitern beim nächsten Senden mit `error.session`.
**EIN-R39 [V]** Nach dem Wechsel prüft das Gateway die Bestätigung der Nutzungshinweise für die neue Organisation (S-03 falls nötig). Im Chat erscheint einmal EIN-T35 als Statushinweis.

## 6. S-03 Nutzungshinweise

### 6.1 Wortlaut

H1 EIN-T40. Der Text EIN-T41 bis EIN-T46 umfasst 92 Wörter (gezählt mit `python3 -c` über die sechs Texte, nur Standardbibliothek, Trennung an Leerzeichen; ohne Überschrift, ohne den nur für Screenreader bestimmten Satz EIN-T47 und ohne Bestätigung; Ergebnis `92`):

> Gateway AI prüft Ihre Texte, bevor sie an ein KI-Modell gehen. Erkannte Personendaten werden durch Platzhalter ersetzt oder geschwärzt, oder die Anfrage wird gesperrt. Die Regeln legt Ihre Organisation fest.
>
> - Geben Sie keine besonders schützenswerten Daten ein, zum Beispiel zu Gesundheit, Sozialhilfe oder Strafverfahren.
> - Die Erkennung ist nicht lückenlos. Prüfen Sie Ihren Text vor dem Senden selbst.
> - Auch ersetzte Texte können Rückschlüsse auf Personen zulassen.
> - Geprüft wird nur, was Sie über dieses Gateway senden. Die eigenen Apps der KI-Anbieter sind nicht abgedeckt.
> - Der Verlauf wird nicht gespeichert. Neuladen oder Abmelden löscht ihn.

Darunter Checkbox EIN-T48, primäre Schaltfläche EIN-T49, Textaktion EIN-T24 (Abmelden). Fassungskennung EIN-T50 in `text-muted` am Ende.

### 6.2 Regeln

**EIN-R40 [S]** Grundlage der Inhalte: §07 User Journey 1, §03 Datenklassen (HIGH_RISK), Leitplanken «kein Versprechen vollständiger Erkennung» und «pseudonymisierte Daten können personenbezogen bleiben», §01 «kontrolliert nur den Verkehr, der durch das Gateway läuft», §07 User Journey 2 (kein Verlauf).
**EIN-R41 [V]** EIN-T49 ohne gesetzte Checkbox zeigt EIN-T51 am Feld und in einer Fehlerzusammenfassung; Fokus auf die Zusammenfassung. Die Schaltfläche ist nie mit `disabled` gesperrt.
**EIN-R42 [V]** Bis zur Bestätigung sind nur S-03, Abmelden und die Sprachwahl erreichbar; jeder andere Pfad leitet auf S-03 um.
**EIN-R43 [V]** Über das Kontomenü (`allgemein.nav.account.usage_notes`) und den Hinweis im Chat ist S-03 jederzeit als Lesefassung erreichbar: gleicher Text, statt Checkbox und EIN-T49 die Zeile EIN-T52 und die Textaktion EIN-T53.
**EIN-R44 Annahme:** Die serverseitige Speicherung der Bestätigung ist offen (GAP-UX-05; UX-Konzept 15, Punkt 6 empfiehlt einmal je Fassung, protokolliert als inhaltsfreies Ereignis). Bis zum Entscheid wird S-03 **nach jeder Anmeldung und nach jedem Organisationswechsel** angezeigt, weil die Oberfläche keinen Browserspeicher nutzt (UX-106) und eine Bestätigung sonst nicht erinnert werden kann. Mit Entscheid für «einmal je Fassung» erscheint S-03 nur noch bei neuer Fassung oder neuer Organisation.
**EIN-R45 Annahme:** Organisationseigene Ergänzungen (GAP-UX-05: Text je Mandant pflegbar) erscheinen unter dem Wortlaut als eigener Abschnitt mit H2 EIN-T54 und dürfen den Wortlaut nicht ersetzen.

## 7. Fehlerfälle beim Anmelden

Alle Fehler erscheinen auf S-01 in einer Fehlerbox über dem Einleitungstext (Titel H2, Text, nächster Schritt). Keine Fehlercodes des Identitätsanbieters, keine Issuer- oder Hostnamen, keine Stacktraces (§07 UX Acceptance: Fehlertexte ohne interne Details).

| Fall | `error` | Auslöser | Titel / Text | Nächster Schritt |
|---|---|---|---|---|
| EIN-F1 | `cancelled` | Abbruch oder Ablehnung beim Identitätsanbieter | EIN-T60 / EIN-T61 | EIN-T04 erneut |
| EIN-F2 | `not_authorized` | keine aktive Mitgliedschaft, nicht eingeladen oder Konto in Gateway AI deaktiviert | EIN-T62 / EIN-T63 | Kontakt zur zuständigen Person; EIN-T67 (Abmelden beim Identitätsanbieter, falls anderes Konto) |
| EIN-F3 | `idp_unavailable` | Anmeldedienst antwortet nicht oder fehlerhaft | EIN-T64 / EIN-T65 | später erneut; Referenz |
| EIN-F4 | `session_failed` | Prüfung fehlgeschlagen, Sitzung nicht erstellt, unbekannter Wert | EIN-T68 / EIN-T69 | erneut; Referenz |
| EIN-F5 | `expired` | Anmeldevorgang abgelaufen, doppelt verwendet, Zurück-Taste | EIN-T70 / EIN-T71 | EIN-T04 erneut |
| EIN-F6 | `invitation_invalid` | Einladung abgelaufen, bereits verwendet oder widerrufen | EIN-T72 / EIN-T73 | neue Einladung anfordern |

**EIN-R50 [V]** EIN-F2 unterscheidet nicht zwischen «nie eingeladen» und «deaktiviert»; die Ursache sieht nur der Tenant owner im Admin-Bereich. So gibt die Seite keine Auskunft über bestehende Konten.
**EIN-R51 [V]** EIN-F3 und EIN-F4 zeigen EIN-T66 mit der `request_id` des Gateways und der Aktion «Kopieren» (`allgemein.button.copy`). Die Referenz ist das einzige technische Detail.
**EIN-R52 [V]** Ein Fehler beendet immer den angefangenen Anmeldevorgang. «Erneut anmelden» startet einen neuen Vorgang mit neuem `state`.

## 8. Texttabelle

Deutsche Fassung; Sie-Form, Schweizer Rechtschreibung, ohne Ausrufezeichen. Platzhalter in geschweiften Klammern füllt die Oberfläche. Katalogpräfix `einstieg.` (Zuordnung legt der Katalog fest, Schreibregeln §7.3). Bestehende Katalogtexte werden nur referenziert.

| Text-ID | Ort | Text |
|---|---|---|
| EIN-T01 | S-01 Seitentitel | Anmelden – Gateway AI |
| EIN-T02 | S-01 H1 | Anmelden bei Gateway AI |
| EIN-T03 | S-01 Einleitung | Sie melden sich mit dem Konto Ihrer Organisation an. Ihr Passwort geben Sie nur beim Anmeldedienst Ihrer Organisation ein. |
| EIN-T04 | S-01 Schaltfläche | Mit dem Konto Ihrer Organisation anmelden |
| EIN-T05 | S-01 Einladung | Melden Sie sich an, um Ihre Einladung anzunehmen. |
| EIN-T06 | S-01 H2 | Was Gateway AI tut |
| EIN-T07 | S-01 Absatz | Gateway AI prüft Ihre Texte, bevor sie an ein KI-Modell gehen, und ersetzt erkannte Personendaten durch Platzhalter. Die Erkennung ist nicht lückenlos. |
| EIN-T08 | S-01 Absatz | Gateway AI prüft nur Anfragen, die über dieses Gateway laufen. Die eigenen Apps der Anbieter sind nicht abgedeckt. |
| EIN-T09 | S-01 nach Abmelden | Sie sind abgemeldet. Der Verlauf ist gelöscht. |
| EIN-T10 | S-01 Schaltfläche aktiv | Weiterleitung zum Anmeldedienst … |
| EIN-T11 | Zwischenseite | Die Anmeldung wird abgeschlossen. |
| EIN-T20 | S-02 H1 und Seitentitel-Teil | Organisation wählen |
| EIN-T21 | S-02 Einleitung | Sie sind Mitglied mehrerer Organisationen. Es gelten jeweils die Regeln und Modelle der gewählten Organisation. |
| EIN-T22 | S-02 Gruppenbeschriftung | Mit welcher Organisation möchten Sie arbeiten? |
| EIN-T23 | S-02 Schaltfläche | Weiter |
| EIN-T24 | S-02, S-03 Textaktion | Abmelden |
| EIN-T25 | S-02 Feldfehler | Wählen Sie eine Organisation. |
| EIN-T26 | S-02 Hinweis | Ihre Mitgliedschaft bei dieser Organisation ist nicht mehr aktiv. Die Liste wurde aktualisiert. Wählen Sie eine andere Organisation. |
| EIN-T27 | S-02 Suchfeld | Organisation suchen |
| EIN-T28 | S-02 Rolle | Rolle: {Rolle} |
| EIN-T29 | S-02 Suche ohne Treffer | Keine Organisation mit diesem Namen. Ändern Sie den Suchbegriff. |
| EIN-T30 | Dialog Titel | Organisation wechseln? |
| EIN-T31 | Dialog Text | Beim Wechsel werden der Verlauf und Ihr Entwurf gelöscht. Sie lassen sich nicht wiederherstellen. Kopieren Sie vorher, was Sie behalten möchten. |
| EIN-T32 | Dialog Hauptaktion | Verlauf löschen und wechseln |
| EIN-T33 | Dialog Nebenaktion | Abbrechen |
| EIN-T34 | S-02 Wechselmodus | Zurück zum Chat |
| EIN-T35 | Chat Statushinweis | Sie arbeiten jetzt in der Organisation {Organisation}. Der Verlauf ist leer. |
| EIN-T40 | S-03 H1 | Hinweise zur Nutzung |
| EIN-T41 | S-03 Absatz | Gateway AI prüft Ihre Texte, bevor sie an ein KI-Modell gehen. Erkannte Personendaten werden durch Platzhalter ersetzt oder geschwärzt, oder die Anfrage wird gesperrt. Die Regeln legt Ihre Organisation fest. |
| EIN-T42 | S-03 Liste | Geben Sie keine besonders schützenswerten Daten ein, zum Beispiel zu Gesundheit, Sozialhilfe oder Strafverfahren. |
| EIN-T43 | S-03 Liste | Die Erkennung ist nicht lückenlos. Prüfen Sie Ihren Text vor dem Senden selbst. |
| EIN-T44 | S-03 Liste | Auch ersetzte Texte können Rückschlüsse auf Personen zulassen. |
| EIN-T45 | S-03 Liste | Geprüft wird nur, was Sie über dieses Gateway senden. Die eigenen Apps der KI-Anbieter sind nicht abgedeckt. |
| EIN-T46 | S-03 Liste | Der Verlauf wird nicht gespeichert. Neuladen oder Abmelden löscht ihn. |
| EIN-T47 | S-03 Listeneinleitung (nur für Screenreader) | Bitte beachten Sie: |
| EIN-T48 | S-03 Checkbox | Ich habe die Hinweise gelesen und halte mich daran. |
| EIN-T49 | S-03 Schaltfläche | Weiter zum Chat |
| EIN-T50 | S-03 Fassung | Fassung {Fassung} vom {Datum} |
| EIN-T51 | S-03 Feldfehler | Bestätigen Sie, dass Sie die Hinweise gelesen haben. |
| EIN-T52 | S-03 Lesefassung | Sie haben diese Hinweise bestätigt. |
| EIN-T53 | S-03 Lesefassung | Zurück zum Chat |
| EIN-T54 | S-03 H2 | Ergänzende Regeln Ihrer Organisation |
| EIN-T55 | Fehlerzusammenfassung Titel | Bitte prüfen Sie Ihre Angaben |
| EIN-T60 | EIN-F1 Titel | Anmeldung abgebrochen |
| EIN-T61 | EIN-F1 Text | Die Anmeldung wurde beim Anmeldedienst Ihrer Organisation abgebrochen. Sie sind nicht angemeldet. Sie können die Anmeldung erneut starten. |
| EIN-T62 | EIN-F2 Titel | Kein Zugang zu Gateway AI |
| EIN-T63 | EIN-F2 Text | Ihr Konto ist angemeldet, hat aber keinen aktiven Zugang zu Gateway AI. Entweder liegt keine Einladung vor oder der Zugang wurde beendet. Wenden Sie sich an die Person, die Gateway AI in Ihrer Organisation verwaltet. |
| EIN-T64 | EIN-F3 Titel | Anmeldedienst nicht erreichbar |
| EIN-T65 | EIN-F3 Text | Der Anmeldedienst Ihrer Organisation antwortet zurzeit nicht. Sie sind nicht angemeldet. Versuchen Sie es in einigen Minuten erneut. Bleibt der Fehler bestehen, geben Sie der zuständigen Person die Referenz an. |
| EIN-T66 | EIN-F3, EIN-F4 | Referenz: {request_id} |
| EIN-T67 | EIN-F2 Textaktion | Mit einem anderen Konto anmelden |
| EIN-T68 | EIN-F4 Titel | Anmeldung nicht abgeschlossen |
| EIN-T69 | EIN-F4 Text | Ihre Anmeldung konnte nicht abgeschlossen werden. Sie sind nicht angemeldet. Starten Sie die Anmeldung erneut. Bleibt der Fehler bestehen, geben Sie der zuständigen Person die Referenz an. |
| EIN-T70 | EIN-F5 Titel | Anmeldevorgang abgelaufen |
| EIN-T71 | EIN-F5 Text | Der Anmeldevorgang ist abgelaufen oder wurde bereits verwendet. Sie sind nicht angemeldet. Starten Sie die Anmeldung erneut. |
| EIN-T72 | EIN-F6 Titel | Einladung nicht mehr gültig |
| EIN-T73 | EIN-F6 Text | Diese Einladung ist abgelaufen, wurde bereits verwendet oder zurückgezogen. Bitten Sie die Person, die Sie eingeladen hat, um eine neue Einladung. |
| EIN-T74 | Fehlerbox Schaltfläche | Erneut anmelden |

**EIN-R55 [V]** EIN-T67 führt über `/bff/auth/logout` mit Abmeldung beim Identitätsanbieter zurück zu S-01, sofern der Anbieter das unterstützt; sonst entfällt die Aktion. **Annahme:** Unterstützung von RP-initiiertem Logout hängt vom IdP-Entscheid (ADR-002) ab.

## 9. Tastaturbedienung

**EIN-R60** Kein Tastenkürzel aus einem einzelnen Zeichen; auf S-01 bis S-03 keine eigenen Tastenkürzel. Eingabetaste und Leertaste lösen Schaltflächen aus, Leertaste setzt die Checkbox, Pfeiltasten wechseln innerhalb der Radiogruppe (natives Verhalten).
**EIN-R61** Tab-Reihenfolge S-01: Sprunglink «Zum Inhalt springen» → Sprachwahl → (Fehlerbox: «Erneut anmelden», EIN-T67, «Kopieren») → EIN-T04. Im Fehlerfall ersetzt «Erneut anmelden» EIN-T04, es bleibt bei einer gefüllten Schaltfläche.
**EIN-R62** Tab-Reihenfolge S-02: Sprunglink → Sprachwahl → (Fehlerzusammenfassung, Link zum Feld) → Suchfeld (falls vorhanden) → Radiogruppe (ein Tabstopp) → EIN-T23 → EIN-T34 (Wechselmodus) → EIN-T24.
**EIN-R63** Tab-Reihenfolge S-03: Sprunglink → Sprachwahl → (Fehlerzusammenfassung) → Checkbox → EIN-T49 → EIN-T24. Lesefassung: → EIN-T53.
**EIN-R64** Fokus nach Zustandswechsel: Seitenwechsel innerhalb der Oberfläche setzt den Fokus auf die H1 (`tabindex="-1"`). S-01 mit Fehler: Fokus auf die Überschrift der Fehlerbox. Fehlerzusammenfassung erscheint: Fokus auf sie; ihr Link setzt den Fokus ins Feld. Dialog EIN-T30: Fokus auf EIN-T33, beim Schliessen zurück auf «Organisation wechseln» bzw. den Menüauslöser.
**EIN-R65** Der Fokusring wird von keinem Kopf verdeckt; `scroll-padding-top` entspricht der Höhe von B1.

## 10. Screenreader

| Element | Rolle und Name | Regel |
|---|---|---|
| Seitentitel | `title` je Seite: EIN-T01, «Organisation wählen – Gateway AI», «Hinweise zur Nutzung – Gateway AI» | wechselt bei jedem Seitenwechsel |
| Hauptbereich | `main` mit H1 | genau eine H1 je Seite |
| EIN-T04 | Link mit Rolle `link`, Name = sichtbarer Text | kein abweichendes `aria-label` |
| Fehlerbox S-01 | `section` mit `aria-labelledby` auf ihre H2 | kein `role="alert"` beim Seitenaufbau; die Ansage erfolgt über den Fokus (EIN-R64) |
| EIN-T09, EIN-T11, EIN-T35 | `role="status"` | einmal angesagt, nicht wiederholt |
| Radiogruppe | `fieldset` mit `legend` EIN-T22; Rolle als `aria-describedby` je Option | Anzahl der Optionen sagt der Screenreader nativ an |
| Fehlerzusammenfassung | `role="alert"` mit Überschrift EIN-T55 und Links zu den Feldern | Feld erhält `aria-invalid="true"` und `aria-describedby` auf den Feldfehler |
| Suchfeld | `input type="search"` mit `label` EIN-T27 | Trefferzahl über `role="status"` erst 500 ms nach der letzten Eingabe |
| Dialog | `dialog` modal, Name EIN-T30, Beschreibung EIN-T31 | Hintergrund inert |
| Liste S-03 | `ul`; EIN-T47 als visuell verborgener Einleitungssatz | Listenpunkte ohne Schriftglyphen (CSS-Formen) |
| Referenz | Text mit «Kopieren»-Schaltfläche, Name «Referenz kopieren» | Erfolg über `allgemein.notice.copied` in `role="status"` |

**EIN-R66** Das Dokument trägt `lang` der Oberflächensprache; Organisationsnamen erhalten keine eigene Sprachauszeichnung.

## 11. Breiten, hell und dunkel

| Regel | 1280 px | 768 px | 390 px |
|---|---|---|---|
| Seitenrand | 32px | 32px | 20px |
| Karte S-01 bis S-03 | zentriert, Breite höchstens 560px, Innenabstand 32px (`--space-8`) | wie 1280 | volle Breite abzüglich Rand, Innenabstand 24px (`--space-6`) |
| Abstand oben | 96px (`--space-24`) | 64px (`--space-16`) | 48px (`--space-12`) |
| Schaltflächen | Breite nach Inhalt, links ausgerichtet | wie 1280 | volle Breite; Textaktion darunter, linksbündig |
| S-03 Lesetext | 17px, Zeilenhöhe 1.7, höchstens 70 Zeichen je Zeile | wie 1280 | wie 1280, Umbruch frei |
| Dialog EIN-T30 | höchstens 480px breit | wie 1280 | volle Breite abzüglich Rand; Aktionen gestapelt, Hauptaktion oben |

**EIN-R70** Bei 320 px und bei 200 % Zoom kein waagrechtes Rollen; lange Organisationsnamen umbrechen (`overflow-wrap: anywhere`).
**EIN-R71** Schaltflächen, Checkbox-Zeile, Radio-Zeilen und Suchfeld mindestens 48px hoch (ganze Zeile klickbar), Bedienschrift mindestens 16px, Zusatztext 14px. Abstände nur `--space-*`, Radius 10px für Bedienelemente, 20px für Karten.
**EIN-R72** Farben nur aus den Hausstil-Tokens, umgeschaltet über `prefers-color-scheme`:

| Element | Fläche | Text oder Linie |
|---|---|---|
| Seite | `page` | `text` |
| B1 Kopf | `header` | `on-header`, Fokus `focus-on-header` |
| Karten, Dialog | `surface` | `text`; Rolle, Fassung, Einleitung `text-muted`; Trennlinien `line` |
| Statushinweis EIN-T09, EIN-T35 | `accent-soft` | `text` |
| Fehlerbox | `surface` | linker Rand 4px und Titel `danger`, Text `text`, dazu Symbol als Inline-SVG mit Textalternative im Titel |
| Felder, Checkbox, Radio | `surface` | Rand `field-border`; bei Fehler Rand und Feldfehler `danger` |
| Primäre Schaltfläche | `brand` | `on-brand` |
| Textaktion | – | `brand`, unterstrichen |
| Fokusring | – | `focus`, 3px durchgezogen, 3px Abstand |

Kontraste nachgerechnet (WCAG-Formel, `python3`, Standardbibliothek; hell | dunkel): `text` auf `page` 16.42 | 16.20; `text` auf `surface` 17.92 | 14.66; `text-muted` auf `surface` 7.77 | 7.90; `on-brand` auf `brand` 10.59 | 9.77; `brand` auf `surface` 10.59 | 8.85; `brand` auf `page` 9.71 | 9.77; `danger` auf `surface` 6.51 | 6.95; `text` auf `accent-soft` 14.31 | 10.53; `field-border` auf `surface` 4.13 | 6.00; `focus` auf `surface` 6.51 | 13.71; `focus` auf `page` 5.96 | 15.14. Alle Textpaare über 4.5:1, Ränder und Fokus über 3:1.

**EIN-R73** Übergänge 120 bis 160 ms, Dialog-Einblenden höchstens 200 ms; bei `prefers-reduced-motion: reduce` ohne Bewegung.
**EIN-R74** Abnahme je Bildschirm bei 1280 px hell und dunkel, 768 px hell, 390 px hell und dunkel, jeweils: S-01 Grundzustand, mit Einladung, jeder Fehler EIN-F1 bis EIN-F6; S-02 mit 2 und 9 Organisationen, Fehler ohne Auswahl, Wechselmodus, Dialog; S-03 Erstanzeige, Fehler, Lesefassung; dazu nur Tastatur, Screenreader-Durchgang, reduzierte Bewegung, 200 % Zoom.

## 12. Annahmen, Änderungsvorschläge, Demo D1

| Kennung | Art | Inhalt | Begründung |
|---|---|---|---|
| A1 | Annahme | Je Installation ein Identitätsanbieter oder eine organisationseigene Anmeldeadresse; S-01 braucht dann keine Anbieterwahl. | Eine Anbieterwahl per E-Mail-Eingabe widerspräche EIN-R10; Mehr-Issuer-Fall offen (Threat Model 9, Punkt 10) |
| A2 | Annahme | Anzeigehäufigkeit S-03 gemäss EIN-R44 (jede Anmeldung, bis serverseitige Speicherung entschieden ist). | GAP-UX-05, UX-106 |
| A3 | Annahme | Schwellen EIN-R20 (1 und 15 Sekunden) und EIN-R33 (8 Organisationen). | keine Messwerte |
| A4 | Annahme | Fassung und Datum der Hinweise liefert das Gateway; der Wortlaut in Abschnitt 6.1 ist die Plattformfassung 1. | GAP-UX-05 |
| ÄV-EIN-01 | Änderungsvorschlag zum API-Vertrag | Endpunkt `POST /api/v1/me/acceptable-use` (Bestätigung mit Fassungskennung) und Feld `acceptable_use` in `GET /api/v1/me` (`version`, `confirmed`). Ereignis inhaltsfrei. | Ohne Endpunkt ist UX-102 nicht umsetzbar; heute nur Annahme A2 möglich |
| ÄV-EIN-02 | Änderungsvorschlag zum UX-Konzept 3.2 | Der Navigationsfluss erhält die Abzweigung «keine Mitgliedschaft» und die Fehlerausgänge aus Abschnitt 2. | Konzeptfluss kennt nur Erfolgspfade |

Keine Abweichung von der Master-Spezifikation.

**Demo D1 (Charter §13):** Im Demo gibt es keine Endnutzer-Anmeldung über OIDC, sondern den lokalen Demo-Administrator mit Passwortformular (UX-Konzept 16.1). Dieses Dokument beschreibt das MVP-Ziel und wird in D1 nicht umgesetzt. **Vorschlag:** D1 übernimmt auf seiner Anmeldeseite EIN-T06 bis EIN-T08 und zeigt den Wortlaut aus 6.1 einmal nach dem Anmelden, mit `allgemein.app.demo_notice` darüber.

## Offene Punkte

1. **Speicherung der Bestätigung (GAP-UX-05, ÄV-EIN-01).** Optionen: (a) nur anzeigen; (b) einmal je Fassung und Organisation, inhaltsfrei protokolliert; (c) bei jeder Anmeldung. Empfehlung (b) wie UX-Konzept 15, Punkt 6; bis zum Entscheid gilt (c) als Annahme A2.
2. **Mehrere Identitätsanbieter (A1).** Optionen: (a) ein IdP je Installation; (b) organisationseigene Anmeldeadresse `/login/{slug}`; (c) Anbieterwahl auf S-01. Empfehlung (a) für den Piloten, (b) bei Mandanten mit eigenem IdP; (c) nur als Liste ohne Freitextfeld. Abhängig von ADR-002.
3. **Abmeldung beim Identitätsanbieter (EIN-R55).** Ob «Mit einem anderen Konto anmelden» möglich ist, hängt vom IdP-Entscheid ab.
4. **Englische Fassung** der Texte EIN-T01 bis EIN-T74 fehlt; sie folgt mit denselben Text-IDs im Katalog (§07: Deutsch und Englisch zum Start).
5. **Juristische Prüfung** des Wortlauts 6.1 als Teil der Acceptable-Use-Dokumentation (§09 Kundendokumentation) steht aus; der Text ist ein technischer Entwurf, keine Rechtsberatung.
