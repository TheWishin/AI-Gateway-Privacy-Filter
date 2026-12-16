# Richtlinien: Liste, Editor, Vergleich, Simulation und Freigabe (Policies)

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 «Datenklassen und Standardregeln», «Policy-Format»; §04 «Rollen und Rechte», «Policy Tampering»; §06 `GET/POST /api/v1/policies`, `POST /api/v1/policies/{id}/activate`, Fehlervertrag, «concurrency via Version/If-Match»; §07 «Policy Editor», «UX Acceptance»; §10 T09; Charter Abschnitte 10 bis 13

## 1. Zweck und Abgrenzung

Dieses Dokument legt die Bildschirme S-30 (Liste und Historie), S-31 (Editor mit Rule Builder), S-32 (Vergleich und Freigabe) und S-33 (Simulation) fest. Grundlage ist `docs/ux/ux-konzept.md` (Screen-Inventar 3.1, Rollenmatrix 3.3, Wireframe 5.2, RISK-UX-03, RISK-UX-05, RISK-UX-06); was dort steht, wird hier nicht wiederholt. Der Katalog der Entitätstypen, die Erklärung der vier Aktionen und die Mindestregeln stehen in `entitaetstypen-katalog.md`. Eigene Begriffe und Ausnahmen sind ein separates Paket (`eigene-begriffe-und-ausnahmen.md`, Dateiname [A]) und werden hier nur verlinkt. API-Details: `docs/architecture/api-vertrag.md`, Abschnitt 6.11.

Kennzeichnung: **[S]** Spezifikation, **[A]** Annahme, **[ÄV]** Änderungsvorschlag. Im sichtbaren Text heisst eine Policy «Richtlinie» (Schreibregeln SR-08, Navigation «Richtlinien»).

## 2. Verbindliche Regeln

1. **Versionen sind unveränderlich [S §03].** «Speichern» erzeugt immer eine neue Version mit fortlaufender Nummer. Es gibt kein «Version bearbeiten» und kein «Version löschen».
2. **Aktiv ist genau eine Version je Geltungsbereich [S §05 `policy_activations`].** Aktivieren ersetzt die bisherige aktive Version; diese wird «Abgelöst» und bleibt in der Historie.
3. **Lockerung braucht zwei Personen [S §03, §04].** Ob eine Version lockert, berechnet der Server gegenüber der aktiven Version desselben Geltungsbereichs (`relaxes_active_policy`). Wer einen lockernden Entwurf erstellt hat, kann ihn nicht aktivieren. Die Oberfläche kann die Einstufung nicht übersteuern.
4. **Mindestregeln sind nicht editierbar [S §07].** Sie stehen sichtbar in der Tabelle, mit Text «Mindestregel, nicht änderbar», ohne Auswahlfeld.
5. **Rollback ist eine neue Aktivierung [S §07].** Er läuft über denselben Vergleich und dieselben Freigaberegeln wie jede Aktivierung.
6. **Simulation ist nie ein Versandweg [S §03 «Dry-run nie als externe Bypass-Route»].** Es gibt keine Schaltfläche, die simulierten Text an ein Modell, in den Chat oder in die Zwischenablage als «freigegeben» übergibt.
7. **Kein Freitext im Freigabeweg [A, api-vertrag 6.11].** Versionen tragen Nummer, Zeit, pseudonyme Autorkennung und Geltungsbereich. Es gibt kein Feld «Änderungsnotiz», weil Freitext im Admin-Protokoll Personendaten enthalten könnte.
8. **Ungespeicherte Entwürfe leben nur im Arbeitsspeicher des Tabs [A].** Kein `localStorage`, keine automatische Zwischenspeicherung auf dem Server. Beim Verlassen mit Änderungen erscheint der Dialog aus Abschnitt 10.4.
9. **Die Oberfläche versteckt unzulässige Aktionen, der Server erzwingt die Rechte [S §07].** Jede Sperre der Oberfläche hat ein serverseitiges Gegenstück (403, 412, Ablehnung beim Speichern).
10. **Information nie nur über Farbe [Charter 12].** Jeder Status ist ein Wort; Symbole und Farbe sind Zusatz.

## 3. Rollen und Rechte je Schritt

Rollen gemäss §04 und Rollenmatrix `ux-konzept.md` 3.3. «Freigeber» ist dort als eigene Rolle geführt. Anzeigenamen in der Oberfläche gemäss `benutzer-und-rollen.md` Abschnitt 2: Richtlinienverwaltung (Policy admin), Freigabe (Freigeber), Inhaberin oder Inhaber (Tenant owner), Protokolleinsicht (Auditor). Legende: **ja**, **lesen**, **–** (nicht sichtbar). Der befristete Supportzugriff sieht Liste und Vergleich nur lesend (`ux-konzept.md` 3.3, Fussnote 5).

| Schritt | Scope [S §06] | Policy admin | Freigeber | Tenant owner | Auditor |
|---|---|---|---|---|---|
| Liste und Historie ansehen | `policy:read` | ja | lesen | lesen | lesen |
| Entwurf bearbeiten, als Version speichern | `policy:write` | ja | – | – | – |
| Vergleich ansehen | `policy:read` | ja | ja | lesen | lesen |
| Simulation | `privacy:preview` [A] | ja | ja | – | – |
| Freigabe anfordern | `policy:write` | ja | – | – | – |
| Aktivieren ohne Lockerung | `policy:approve` | ja | ja | – | – |
| Aktivieren mit Lockerung | `policy:approve` + Autor ungleich Freigeber | – | ja, nicht eigene Entwürfe | – | – |
| Frühere Version erneut aktivieren | wie Aktivieren | wie Aktivieren | wie Aktivieren | – | – |

Hinweis: `api-vertrag.md` (Abschnitt 5) gibt `policy:approve` dem Tenant owner und dem Freigeber, aber nicht dem Policy admin, und `privacy:preview` nicht dem Freigeber. Die Rollenmatrix des UX-Konzepts lässt dagegen den Policy admin ohne Lockerung aktivieren und den Tenant owner nicht. Diese Spezifikation folgt der Rollenmatrix; der Widerspruch ist unter «Offene Punkte» aufgeführt.

## 4. S-30 Liste und Historie

Pfad `/policies`, Seitentitel «Richtlinien». Oben je Geltungsbereich eine Karte «Aktive Richtlinie», darunter die Versionsliste (`GET /api/v1/policies`, Cursor-Pagination, 50 je Seite).

**Karte «Aktive Richtlinie»** (je Geltungsbereich): «Route {route_alias}: Version {n} aktiv seit {datum} {zeit}», «Aktiviert durch {actor_ref}», Schaltflächen «Neuen Entwurf beginnen» (nur `policy:write`) und «Kategorien ansehen» (Link zum Katalog).

**Versionsliste**

| Spalte | Inhalt |
|---|---|
| Version | «Version {n}» als Link zum Vergleich |
| Status | Entwurf · Wartet auf Freigabe · Aktiv · Abgelöst |
| Lockerung | «Lockert» oder leer; nur bei Status Entwurf oder Wartet auf Freigabe |
| Geltungsbereich | Route-Alias |
| Erstellt | Datum, Zeit (Europe/Zurich), pseudonyme Autorkennung |
| Aktion | je nach Recht: «Vergleichen», «Freigeben», «Erneut aktivieren» (nur bei Abgelöst) |

Filter (Auswahlfelder mit sichtbarer Beschriftung): «Status» (Alle, Entwurf, Wartet auf Freigabe, Aktiv, Abgelöst), «Geltungsbereich». Filterwerte stehen in der URL nur als feste Werte (UX-101). Für Freigeber ist der Filter beim ersten Aufruf auf «Wartet auf Freigabe» gesetzt, wenn solche Versionen existieren [A].

Unterhalb der Liste: «Weitere 50 laden». Keine Gesamtzahl (der Vertrag liefert keine).

## 5. S-31 Editor mit Rule Builder

Pfad `/policies/new?base={id}`. Ein Entwurf beginnt immer als Kopie einer bestehenden Version (Basis), standardmässig der aktiven.

**Kopfbereich:** «Entwurf auf Basis von Version {b}», Geltungsbereich als Auswahlfeld «Geltungsbereich» (Hilfetext: «Für welche Route gilt diese Richtlinie?»), Statuszeile «Nicht gespeichert» bzw. «Gespeichert als Version {n}».

**Bereich «Kategorien»** (`<h2>`): Tabelle mit einer Zeile je Entitätstyp aus `entitaetstypen-katalog.md` Abschnitt 4, gruppiert nach Klasse (Zwischenzeile mit Klassenname).

| Spalte | Inhalt |
|---|---|
| Kategorie | Bezeichnung, darunter Kurzbeschreibung |
| Aktive Version | Aktion als Wort |
| Entwurf | Auswahlfeld «Aktion für {Bezeichnung}» mit den wählbaren Aktionen; bei Mindestregeln Text «Mindestregel, nicht änderbar» mit Schloss-Symbol, kein Feld |
| Änderung | Unverändert · Verschärft · Gelockert · Mindestregel |

Jede Option im Auswahlfeld zeigt die Alltagsbezeichnung (Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen). Unter der Tabelle die Schaltfläche «Was bedeuten die Aktionen?» (öffnet Dialog mit Katalogabschnitt 3). Kontrollkästchen «Nur Änderungen zeigen».

**Bereich «Weitere Prüfregeln»** (`<h2>`): Prüfeinstellungen aus Katalogabschnitt 5. «Geprüfte Sprachen» als `fieldset` mit Legende und drei Kontrollkästchen.

**Bereich «Eigene Begriffe»** (`<h2>`): nur Anzahl und Link (wörtlich): «Diese Richtlinie verwendet {k} eigene Begriffe. Begriffe verwalten →». Kein Inhalt der Begriffe auf diesem Bildschirm.

**Aktionsleiste** am Formularende (nicht fixiert, damit sie keinen Fokus verdeckt): «Als Version speichern» (Hauptaktion), «Verwerfen» (Nebenaktion).

## 6. Ablauf vom Entwurf zur Aktivierung

```mermaid
stateDiagram-v2
    state "Bearbeitung (nicht gespeichert)" as Bearbeitung
    state "Entwurf (gespeicherte Version)" as Entwurf
    state "Vergleich mit aktiver Version" as Vergleich
    state "Simulation mit synthetischem Testtext" as Simulation
    state "Wartet auf Freigabe" as Wartet
    state "Aktiv" as Aktiv
    state "Abgelöst" as Abgeloest
    [*] --> Bearbeitung: Neuen Entwurf beginnen (Policy admin)
    Bearbeitung --> Bearbeitung: Aktion ändern, vorläufige Einstufung
    Bearbeitung --> [*]: Verwerfen, nichts gespeichert
    Bearbeitung --> Entwurf: Als Version speichern, POST /api/v1/policies (Policy admin)
    Entwurf --> Vergleich: Vergleich öffnen (alle mit Leserecht)
    Vergleich --> Simulation: Simulieren (Policy admin, Freigeber)
    Simulation --> Vergleich: Ergebnis ansehen, kein Versand an ein Modell
    Vergleich --> Bearbeitung: Neuen Entwurf auf dieser Basis (Policy admin)
    Vergleich --> Aktiv: Ohne Lockerung aktivieren, If-Match (Policy admin, Freigeber)
    Vergleich --> Wartet: Bei Lockerung Freigabe anfordern (Autor)
    Vergleich --> Aktiv: Bei Lockerung freigeben und aktivieren, If-Match (Freigeber, nicht Autor)
    Vergleich --> Vergleich: 412, Vergleich neu laden
    Wartet --> Aktiv: Freigeben und aktivieren, If-Match (Freigeber, nicht Autor)
    Wartet --> Vergleich: 412, aktive Version hat sich geändert
    Aktiv --> Abgeloest: andere Version aktiviert
    Abgeloest --> Vergleich: Erneut aktivieren, Rollback mit gleichen Regeln
```

Die Scopes je Schritt stehen in Abschnitt 3. Ein 403 mit `FOUR_EYES_REQUIRED` lässt den Zustand unverändert (Abschnitt 12).

Regeln zum Ablauf:

1. «Als Version speichern» ist nur möglich, wenn es mindestens eine Änderung gegenüber der Basis gibt und keine Feldfehler bestehen.
2. Nach dem Speichern öffnet sich automatisch der Vergleich (S-32) gegen die **jetzt** aktive Version desselben Geltungsbereichs. Gibt es dort keine aktive Version, vergleicht er gegen die Standardwerte des Katalogs [A].
3. Die Simulation ist empfohlen, nicht erzwungen. Ohne Simulation zeigt der Vergleich den Hinweis `cmp.no_simulation` (Abschnitt 9).
4. «Freigabe anfordern» setzt den Status «Wartet auf Freigabe» [A: §06 hat dafür keinen Endpunkt]. Eine Benachrichtigung ist im MVP nicht vorgesehen [A]; der Text sagt das.
5. Jede Aktivierung sendet `If-Match` mit dem ETag aus dem zuletzt geladenen Vergleich (api-vertrag 6.11).

## 7. Lockerungen erkennen und markieren

| Änderung gegenüber aktiver Version | Einstufung |
|---|---|
| Aktion eines Typs sinkt in der Rangfolge (zum Beispiel Schwärzen → Durch Platzhalter ersetzen) | Gelockert |
| Aktion eines Typs steigt | Verschärft |
| Geprüfte Sprache hinzugefügt | Gelockert |
| Geprüfte Sprache entfernt | Verschärft |
| Eigener Begriff entfernt (im Paket «Eigene Begriffe») | Gelockert |
| Rückkehr zu einer früheren Version, die eine der obigen Lockerungen enthält | Gelockert |

Darstellung:

1. Im Editor berechnet die Oberfläche eine **vorläufige** Einstufung je Zeile. Der Banner sagt dann «vorläufig». Nach dem Speichern gilt ausschliesslich die Einstufung des Servers; weicht sie ab, zeigt die Oberfläche die des Servers.
2. Zeile «Gelockert»: Wort «Gelockert» in fetter Schrift, Symbol Pfeil nach unten (↓), linker Rand in Farbe `danger`. Zeile «Verschärft»: Wort plus Pfeil nach oben (↑).
3. Banner über der Tabelle, `role="status"` beim Entstehen (Text `lock.banner`), mit Link «Zu den gelockerten Zeilen», der den Filter «Nur Änderungen zeigen» setzt und den Fokus auf die erste gelockerte Zeile legt.

| Schlüssel | Text (wörtlich) |
|---|---|
| `lock.banner` | Dieser Entwurf lockert {k} Einstellungen gegenüber Version {a}. Für die Aktivierung braucht es eine zweite Person mit der Rolle «Freigabe». |
| `lock.banner_preliminary` | Vorläufige Einschätzung: Dieser Entwurf lockert {k} Einstellungen gegenüber Version {a}. Die verbindliche Einstufung erfolgt beim Speichern. |
| `lock.own_draft` | Sie können diese Version nicht aktivieren, weil Sie sie erstellt haben und sie Einstellungen lockert. Eine zweite Person mit der Rolle «Freigabe» muss sie aktivieren. |
| `lock.requested` | Version {n} wartet auf Freigabe. Das Gateway verschickt keine Benachrichtigung. Teilen Sie der freigebenden Person mit, dass Version {n} bereitsteht. |
| `lock.no_approver` | Diese Version wurde nicht aktiviert. Für eine Lockerung braucht es eine zweite Person mit der Rolle «Freigabe», und in Ihrer Organisation hat derzeit keine andere Person diese Rolle. Bitten Sie die Inhaberin oder den Inhaber Ihrer Organisation, unter «Organisation» eine weitere Person mit der Rolle «Freigabe» einzuladen. Änderungen ohne Lockerung brauchen keine zweite Person. |

`lock.no_approver` setzt voraus, dass der Server ohne Namen mitteilt, ob eine andere Person mit `policy:approve` existiert (Feld `approver_available`, [A]). Fehlt das Feld, zeigt die Oberfläche `lock.requested`.

## 8. S-32 Vergleich und Freigabe

Pfad `/policies/{id}/compare/{base}`. Kopf: «Version {n} im Vergleich mit Version {a} (aktiv)», Autor, Zeit, Geltungsbereich, Kurzkennung des Digest (erste 8 Zeichen, zur Abstimmung zwischen Autor und Freigeber).

Inhalt: dieselbe Tabelle wie im Editor, nur lesend; standardmässig «Nur Änderungen zeigen» aktiv; Summenzeile «{x} gelockert, {y} verschärft, {z} unverändert». Darunter Bereich «Simulation» (S-33) und die Aktionsleiste je nach Recht und Zustand:

| Zustand | Sichtbare Aktion |
|---|---|
| Keine Lockerung, Person darf aktivieren | «Version {n} aktivieren» |
| Lockerung, Person ist Autor | «Freigabe anfordern» und Text `lock.own_draft` |
| Lockerung, Person ist Freigeber und nicht Autor | «Version {n} freigeben und aktivieren» |
| Lockerung, Person ist Autor, Status «Wartet auf Freigabe» | keine Schaltfläche; Text `lock.requested` |
| Nur Leserecht | keine Aktion; Text «Sie können diese Version ansehen. Aktivieren dürfen Personen mit der Rolle ‹Freigabe› oder ‹Richtlinienverwaltung›.» |

Aktivierungsdialog (`role="dialog"`, `aria-modal="true"`):

- Titel: «Version {n} aktivieren?»
- Text: «Version {n} gilt ab sofort für die Route {route_alias} und ersetzt Version {a}. Anfragen, die bereits laufen, werden noch mit Version {a} geprüft. Die Aktivierung wird im Protokoll mit Ihrer Kennung, dem Zeitpunkt und beiden Versionsnummern festgehalten.»
- Bei Lockerung zusätzlich: «Diese Version lockert {k} Einstellungen. Sie geben sie als zweite Person frei.»
- Schaltflächen: «Abbrechen» (Nebenaktion), «Aktivieren» (Hauptaktion).
- Nach Erfolg: Statusmeldung «Version {n} ist aktiv.», Rückkehr zur Liste, Fokus auf die Statusmeldung.

## 9. S-33 Simulation

Bereich im Vergleich und im Editor (nach dem Speichern), Überschrift «Simulation mit Testtext».

| Element | Festlegung |
|---|---|
| Hinweis (dauerhaft sichtbar über dem Feld) | «Nur für erfundene Testtexte. Verwenden Sie keine echten Namen, Nummern oder Kundendaten. Es wird nichts an ein Modell gesendet und nichts gespeichert.» |
| Feld | Mehrzeiliges Textfeld, Beschriftung «Testtext», Zeichenzähler «{x} von {max} Zeichen» |
| Hilfe | Schaltfläche «Beispieltext einsetzen» setzt diesen festen synthetischen Text ein (wörtlich): «Bitte schreiben Sie eine kurze Nachricht an Demo Person (demo@example.test).» |
| Aktion | «Simulieren» |
| Ergebnis | je Version (aktiv und Entwurf) nebeneinander bzw. untereinander: Entscheidung als Wort, Kategorien mit Anzahl, umgewandelter Text sofern nicht gesperrt [S §06 Preview]. Unterschiede in einer Zeile «Unterschied: …» als Text |
| Nicht vorhanden | «So senden», «In den Chat übernehmen», Speichern des Testtexts, automatische Simulation beim Tippen |

Regeln: Das Feld wird beim Verlassen des Bildschirms geleert. Der Testtext steht nie in der URL. Die Simulation verwendet `POST /api/v1/privacy/preview` mit Angabe der Version; diese Angabe fehlt im Vertrag (GAP-API-15). `cmp.no_simulation` (wörtlich): «Für diese Version wurde in dieser Sitzung keine Simulation durchgeführt. Eine Simulation zeigt an einem Testtext, wie sich die Änderungen auswirken.»

## 10. Rollback, Konflikte und Verlassen

### 10.1 Frühere Version erneut aktivieren

Auslöser: Aktion «Erneut aktivieren» in der Liste bei einer abgelösten Version. Die Oberfläche öffnet den Vergleich «Version {alt} im Vergleich mit Version {a} (aktiv)» mit allen Regeln aus Abschnitt 7 und 8. Dialog:

- Titel: «Version {alt} erneut aktivieren?»
- Text: «Version {alt} wird als neue Aktivierung wirksam und ersetzt Version {a}. Version {a} bleibt in der Historie erhalten und kann später wieder aktiviert werden. Die Aktivierung wird im Protokoll mit Ihrer Kennung, dem Zeitpunkt und beiden Versionsnummern festgehalten.»
- Bei Lockerung: «Diese Rückkehr lockert {k} Einstellungen gegenüber Version {a}. Sie braucht die Freigabe einer zweiten Person.» Statt «Aktivieren» erscheint dann «Freigabe anfordern» (für die anfordernde Person) bzw. «Freigeben und aktivieren» (für eine zweite Person).
- Schaltflächen: «Abbrechen», «Version {alt} aktivieren».
- Wird bei Lockerung die Freigabe angefordert, erscheint die frühere Version in der Liste mit Status «Wartet auf Freigabe» und Kennzeichnung «Lockert» [A].

### 10.2 Konflikt bei gleichzeitiger Bearbeitung

| Situation | Erkennung | Meldung (wörtlich) | Nächster Schritt |
|---|---|---|---|
| Aktive Version hat sich zwischen Vergleich und Aktivierung geändert | 412 `PRECONDITION_FAILED` | «Version {n} wurde nicht aktiviert. Seit Sie den Vergleich geöffnet haben, wurde eine andere Version aktiv. Prüfen Sie die Unterschiede zur jetzt aktiven Version und aktivieren Sie dann erneut.» | Schaltfläche «Vergleich neu laden» |
| Basis des Entwurfs ist nicht mehr aktiv | Basis ungleich aktive Version beim Öffnen des Vergleichs | «Ihr Entwurf beruht auf Version {b}. Inzwischen ist Version {a} aktiv. Der Vergleich zeigt die Unterschiede zu Version {a}. Prüfen Sie diese, bevor Sie die Freigabe anfordern.» | keiner nötig; Hinweis bleibt sichtbar |
| Mehrere Entwürfe auf derselben Basis | Liste enthält weitere Entwürfe seit Version {a} | «Seit Version {a} gibt es {k} weitere Entwürfe. Beim Aktivieren gilt nur die gewählte Version; die Änderungen anderer Entwürfe werden nicht übernommen.» | Link «Entwürfe anzeigen» |

Weil Versionen unveränderlich sind, überschreibt kein Entwurf einen anderen. Verloren geht höchstens ein ungespeicherter Entwurf im eigenen Tab.

### 10.3 Version wurde zwischenzeitlich aktiviert

Öffnet jemand «Freigeben» für eine Version, die schon aktiv ist: «Version {n} ist bereits aktiv. Es ist nichts weiter zu tun.» Schaltfläche «Zur Liste».

### 10.4 Verlassen mit ungespeicherten Änderungen

Dialog «Änderungen verwerfen?», Text: «Ihr Entwurf ist nicht gespeichert. Wenn Sie die Seite verlassen, gehen die Änderungen verloren.» Schaltflächen «Weiter bearbeiten» (sichere Aktion, in der Tab-Reihenfolge zuerst; `Esc` entspricht ihr), «Verwerfen». Fokus beim Öffnen wie in Abschnitt 14, Punkt 5.

## 11. Zustände

| Zustand | Anzeige (wörtlich) | Nächster Schritt |
|---|---|---|
| Leer: keine Richtlinie aktiv | «Für diese Route ist keine Richtlinie aktiv. Ohne aktive Richtlinie sendet das Gateway keine Anfragen an den Anbieter.» | Policy admin: «Entwurf mit Standardwerten beginnen». Andere: «Wenden Sie sich an die Person, die Richtlinien in Ihrer Organisation verwaltet.» |
| Leer: Filter ohne Treffer | «Für diesen Filter gibt es keine Versionen.» | «Filter zurücksetzen» |
| Lädt | Platzhalterzeilen in Tabellenform, Text für Screenreader «Richtlinien werden geladen.» (`aria-busy="true"` am Bereich) | nach 10 Sekunden Zusatz «Das Laden dauert länger als üblich.» mit «Erneut versuchen» [A] |
| Fehler beim Laden | «Die Richtlinien konnten nicht geladen werden. Die aktive Richtlinie gilt weiterhin. Laden Sie die Seite neu. Bleibt der Fehler bestehen, geben Sie dem Support die Referenz {request_id} an.» | «Neu laden» |
| Fehlende Berechtigung | «Sie haben keinen Zugriff auf Richtlinien. Dafür braucht es eine der Rollen ‹Richtlinienverwaltung›, ‹Freigabe›, ‹Protokolleinsicht› oder ‹Inhaberin oder Inhaber›. Bitten Sie die Inhaberin oder den Inhaber Ihrer Organisation um die passende Rolle.» | Link «Zur Übersicht». Es werden keine Daten geladen. |
| Version nicht gefunden (404) | «Diese Version gibt es nicht oder sie gehört nicht zu Ihrer Organisation.» | «Zur Liste» |
| Sitzung abgelaufen (401) | «Ihre Sitzung ist abgelaufen. Ungespeicherte Änderungen gehen beim erneuten Anmelden verloren. Notieren Sie wichtige Einstellungen, bevor Sie sich anmelden.» | «Neu anmelden» |

## 12. Validierung und Fehlermeldungen

Fehler stehen am Feld (`aria-describedby`, `aria-invalid="true"`) **und** in einer Zusammenfassung über dem Formular. Die Zusammenfassung erhält nach dem Absenden den Fokus; jeder Eintrag ist ein Link zum Feld. Eingaben bleiben erhalten.

Zusammenfassung (wörtlich): «Der Entwurf wurde nicht gespeichert. Bitte korrigieren Sie {k} Angaben:»

| Auslöser | Am Feld (wörtlich) |
|---|---|
| Geltungsbereich fehlt | «Wählen Sie eine Route. Ohne Geltungsbereich kann die Richtlinie nicht gespeichert werden.» |
| Keine Sprache gewählt | «Wählen Sie mindestens eine Sprache. Ohne Sprache würde jede Anfrage gesperrt.» |
| Keine Änderung zur Basis | «Der Entwurf entspricht Version {b}. Ändern Sie mindestens eine Einstellung oder verwerfen Sie den Entwurf.» |
| Server: Mindestregel unterschritten (`PLATFORM_MINIMUM_VIOLATION`, [A]) | «Für {Bezeichnung} gilt die Mindestregel ‹Sperren›. Der Entwurf wurde nicht gespeichert. Die Seite hat ‹Sperren› für {Bezeichnung} eingesetzt, Ihre übrigen Änderungen bleiben erhalten. Speichern Sie erneut.» [A: Oberfläche setzt die Zeile auf die Mindestregel zurück] |
| Server: Typ ohne Aktion | «Für {Bezeichnung} fehlt eine Aktion. Wählen Sie eine Aktion aus der Liste.» |

Weitere Meldungen nach dem Muster «was ist passiert, was bedeutet es, was können Sie tun»:

| Code | Text (wörtlich) |
|---|---|
| 403 `FORBIDDEN` mit `FOUR_EYES_REQUIRED` | «Version {n} wurde nicht aktiviert. Sie lockert Einstellungen und Sie haben sie selbst erstellt. Bitten Sie eine zweite Person mit der Rolle ‹Freigabe›, die Version zu aktivieren.» |
| 403 `FORBIDDEN` | «Diese Aktion ist für Sie nicht freigegeben. Die Richtlinie bleibt unverändert. Wenden Sie sich an die Person, die Rechte in Ihrer Organisation vergibt.» |
| 429 `RATE_LIMITED` (Simulation) | «Zu viele Simulationen in kurzer Zeit. Es wurde nichts geprüft. Versuchen Sie es in {Sekunden} Sekunden erneut.» |
| 503 `PRIVACY_UNAVAILABLE` (Simulation) | «Die Simulation ist zurzeit nicht verfügbar. Ihr Entwurf ist davon nicht betroffen. Versuchen Sie es später erneut.» |
| Netzwerkfehler beim Speichern | «Keine Verbindung zum Gateway. Ob Ihr Entwurf gespeichert wurde, ist nicht bekannt. Öffnen Sie die Liste und prüfen Sie, ob eine neue Version erscheint, bevor Sie erneut speichern.» |
| unbekannter Fehler | «Die Aktion konnte nicht ausgeführt werden. Die aktive Richtlinie gilt weiterhin. Versuchen Sie es erneut. Bleibt der Fehler bestehen, geben Sie dem Support die Referenz {request_id} an.» |

## 13. Verhalten bei 1280, 768 und 390 px

| Element | 1280 px | 768 px | 390 px |
|---|---|---|---|
| Navigation | Seitenleiste | Menü hinter beschrifteter Schaltfläche «Menü» | wie 768 |
| Liste | Tabelle mit allen Spalten | Tabelle ohne Spalte «Geltungsbereich»; Wert erscheint unter der Versionsnummer | je Version eine Karte: Version, Status, Lockerung, Erstellt, Aktion |
| Rule Builder | Tabelle mit vier Spalten | drei Spalten; «Aktive Version» als Zeile «Aktiv: {Aktion}» unter der Kategorie | je Kategorie ein `fieldset` mit Legende = Bezeichnung, darin «Aktiv: {Aktion}», Auswahlfeld in voller Breite, Änderungsstatus als Text |
| Vergleich | Tabelle, Simulation darunter, Ergebnisse beider Versionen nebeneinander | Ergebnisse untereinander | Ergebnisse untereinander, je mit Überschrift «Version {n}» |
| Aktionsleiste | Schaltflächen rechtsbündig in einer Zeile | wie 1280 | Schaltflächen untereinander, volle Breite, Hauptaktion zuerst in DOM und Anzeige |
| Dialoge | höchstens 560 px breit, zentriert | wie 1280 | volle Breite mit 20 px Rand, Inhalt scrollbar, Schaltflächen bleiben sichtbar |

Kein horizontales Scrollen der Seite. Lange Bezeichnungen umbrechen. Textvergrösserung auf 200 % ohne Inhaltsverlust; Umbruch ohne horizontales Scrollen bis 320 CSS-Pixel Breite (entspricht 400 % Zoom bei 1280 px), dabei gilt die 390-px-Darstellung.

## 14. Tastaturbedienung und Fokus

1. **Tab-Reihenfolge im Editor:** Seitentitel-Bereich mit Statuszeile → Lockerungsbanner mit Link (falls vorhanden) → Geltungsbereich → Auswahlfelder der Kategorien in Tabellenreihenfolge → «Was bedeuten die Aktionen?» → «Nur Änderungen zeigen» → Weitere Prüfregeln → Link «Begriffe verwalten» → «Als Version speichern» → «Verwerfen». Mindestregel-Zeilen enthalten kein fokussierbares Element; ihr Text wird beim Lesen der Tabelle vorgelesen.
2. **Auswahlfelder** sind native `<select>`-Elemente. Eine Änderung verschiebt den Fokus nicht. Die neue Einstufung wird über eine höfliche Live-Region angesagt: «{Bezeichnung}: gelockert gegenüber Version {a}.»
3. **Nach dem Speichern** liegt der Fokus auf der Überschrift des Vergleichs; die Statusmeldung «Version {n} gespeichert» steht in einer Live-Region.
4. **Nach einem Fehler** liegt der Fokus auf der Fehlerzusammenfassung.
5. **Dialoge:** Fokus beim Öffnen auf der Dialogüberschrift (`tabindex="-1"`), danach Tab zu «Abbrechen», dann zur Hauptaktion. Fokus bleibt im Dialog. `Esc` entspricht «Abbrechen». Beim Schliessen kehrt der Fokus auf die auslösende Schaltfläche zurück; nach erfolgreicher Aktivierung auf die Statusmeldung der Liste.
6. **Liste:** Zeilen sind nicht als Ganzes klickbar; nur Link «Version {n}» und die Aktionsschaltflächen sind fokussierbar. «Weitere 50 laden» setzt den Fokus auf den ersten neu geladenen Eintrag.
7. Keine eigenen Tastenkürzel. Kein Ziehen und Ablegen; die Reihenfolge der Regeln ist bedeutungslos, weil die Rangfolge fest ist.

## 15. WCAG-2.2-AA-Punkte

| Kriterium | Umsetzung auf diesen Bildschirmen |
|---|---|
| 1.3.1 Info und Beziehungen | Tabellen mit `th scope`; Gruppen als `fieldset`/`legend`; Klassen-Zwischenzeilen als Zeilenüberschrift |
| 1.4.1 Benutzung von Farbe | Status, Lockerung und Mindestregel immer als Wort; Farbe und Pfeil nur zusätzlich |
| 1.4.4 / 1.4.10 Textgrösse, Umbruch | 200 % Text ohne Verlust, Umbruch bis 320 CSS-Pixel ohne horizontales Scrollen (Abschnitt 13) |
| 1.4.3 / 1.4.11 Kontrast | Text mindestens 4.5:1, Feldränder `field-border` und Fokusring mindestens 3:1 (Token aus Charter 12) |
| 2.1.1 Tastatur | alle Aktionen mit nativen Elementen bedienbar (Abschnitt 14) |
| 2.4.3 Fokusreihenfolge, 2.4.7 Fokus sichtbar | Reihenfolge nach Abschnitt 14; Fokusring 3 px |
| 2.4.11 Fokus nicht verdeckt | keine fixierten Leisten über dem Formular |
| 2.5.8 Zielgrösse | Schaltflächen und Felder mindestens 48 px hoch, kleine Verwaltungsaktionen mindestens 44 px |
| 3.3.1 / 3.3.3 Fehlererkennung und Vorschläge | Fehler am Feld und in der Zusammenfassung, mit Korrekturhinweis (Abschnitt 12) |
| 3.3.2 Beschriftungen | dauerhaft sichtbare Beschriftungen; kein Platzhalter als Beschriftung |
| 3.3.4 Fehlervermeidung | Aktivierung und Rollback nur nach Bestätigungsdialog mit Folgen und Protokollhinweis |
| 4.1.2 Name, Rolle, Wert | Auswahlfelder mit Namen «Aktion für {Bezeichnung}»; Dialoge mit `aria-labelledby` |
| 4.1.3 Statusmeldungen | Speichern, Aktivieren, Einstufungswechsel über Live-Regionen |

## 16. Demo-Schnitt D1

Der Demo-Schnitt (Charter 13) umfasst «Richtlinie lesen und ändern (versioniert)», aber kein Rollenmodell mit Vier-Augen-Prinzip. Für das Demo gilt [A]:

1. Liste, Editor, Vergleich, Simulation und Rollback wie beschrieben, mit einem lokalen Demo-Administrator.
2. Lockerungen werden erkannt und markiert wie in Abschnitt 7. Statt `lock.own_draft` erscheint (wörtlich): «Demo: Diese Version lockert {k} Einstellungen. Im Betrieb müsste eine zweite Person sie freigeben. Im Demo können Sie sie selbst aktivieren.» Das Protokoll vermerkt «ohne zweite Freigabe (Demo)».
3. Dies ist eine bewusste Abweichung nur für das Demo mit synthetischen Daten, kein Muster für den MVP.

## 17. Offene Punkte

1. Rollenwiderspruch zwischen `api-vertrag.md` Abschnitt 5 und Rollenmatrix `ux-konzept.md` 3.3: Darf der Tenant owner aktivieren, darf der Policy admin ohne Lockerung aktivieren, und erhält der Freigeber `privacy:preview` für die Simulation? Empfehlung: Tenant owner nicht; Policy admin ohne Lockerung ja; Freigeber mit `privacy:preview`, damit er die Wirkung prüfen kann.
2. Status «Wartet auf Freigabe» und Feld `approver_available` fehlen im API-Vertrag. Empfehlung: Ergänzung im Rahmen von API-12.
3. Simulation gegen eine bestimmte Version (GAP-API-15) und Vergleichsendpunkt (GAP-API-12) fehlen.
4. Demo-Abweichung zum Vier-Augen-Prinzip (Abschnitt 16) durch Auftraggeber bestätigen. Option A wie beschrieben (Empfehlung), Option B: zweiter Demo-Benutzer.
5. Benachrichtigung bei «Wartet auf Freigabe» ist nicht vorgesehen; für den Pilot klären, ob ein inhaltsfreier Hinweis in der Übersicht genügt.
6. D1-12 (`docs/backlog/release-d1-demo.md`) bearbeitet Aktionen je Datenklasse und sieht für die Richtlinie den Text «Änderungen gelten ab der nächsten Anfrage. Eine zweite Freigabe gibt es im Demo nicht.» vor. Dieses Dokument arbeitet je Entitätstyp und mit eigenem Demo-Text (Abschnitt 16). Empfehlung: im Demo Zeilen je Klasse, Typen als Unterzeilen nur lesend; Demo-Texte im Textkatalog vereinheitlichen.
