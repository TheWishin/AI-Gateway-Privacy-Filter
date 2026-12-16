# Katalog der Entitätstypen mit Standardaktion

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 «Datenklassen und Standardregeln», «Policy-Format», «Transformation», «Fail closed»; §07 «Policy Editor»; GAP-A01, GAP-A02, GAP-A05, GAP-A07 (`docs/requirements/gap-analyse-entwurf-a.md`); Charter Abschnitte 10 bis 13

## 1. Zweck und Abgrenzung

Dieses Dokument legt den Katalog fest, den der Rule Builder (`policies-liste-und-editor.md`, Abschnitt 5) und die Katalogansicht anzeigen: Entitätstyp, deutsche Bezeichnung, Kurzbeschreibung, Datenklasse, Standardaktion und ob die Zeile eine Mindestregel ist. Grundlage für Begriffe und Kategorienbezeichnungen ist `docs/ux/ux-konzept.md` (Abschnitt 4.4); sie werden hier nicht wiederholt, sondern auf Typebene verfeinert.

Kennzeichnung: **[S]** steht in der Spezifikation, **[A]** ist eine Annahme dieses Dokuments, **[ÄV]** ist ein Änderungsvorschlag gegenüber der Spezifikation.

Nicht Teil dieses Dokuments: eigene Begriffe und Ausnahmen der Organisation (separates Arbeitspaket, `eigene-begriffe-und-ausnahmen.md` im selben Verzeichnis, Dateiname [A]).

## 2. Verbindliche Regeln

1. **Zwei Ebenen [A], in Anlehnung an Empfehlung (b) zu GAP-A01:** Jeder Entitätstyp gehört zu genau einer Datenklasse aus §03. Die Standardaktion eines Typs ist die Aktion seiner Klasse. Eine Richtlinie darf einzelne Typen verschärfen oder, ausserhalb der Mindestregeln, lockern. **[ÄV]:** Empfehlung (b) sieht je Typ nur Verschärfungen vor; die Lockerung je Typ ist eine Erweiterung dieses Entwurfs, die stets die zweite Freigabe auslöst (`policies-liste-und-editor.md`, Abschnitt 7).
2. **Feste Rangfolge [S]:** sperren > schwärzen > durch Platzhalter ersetzen > durchlassen (BLOCK > REDACT > PSEUDONYMIZE > ALLOW). Treffen mehrere Typen auf dieselbe Textstelle, gilt die stärkere Aktion [S §03 Detektion].
3. **Mindestregeln [S §03, §07; Inhalt A wegen GAP-A07]:** Zeilen mit «Mindestregel, nicht änderbar» haben im Editor kein Auswahlfeld. Der Server lehnt jede Richtlinie ab, die sie unterschreitet. Die Oberfläche bietet ausserdem in keinem Auswahlfeld einen Wert unterhalb einer Mindestregel an.
4. **Kein Typ ohne Aktion [A]:** Eine Richtlinie, in der ein Typ des Katalogs keine Aktion hat, ist ungültig. Fehlen bedeutet nie «durchlassen» (Leitplanke Deny by default).
5. **Keine Rohwerte:** Der Katalog zeigt Beschreibungen, nie Beispiele aus echten Daten. Beispielwerte in Hilfetexten sind synthetisch und unvollständig (Charter Abschnitt 11).
6. **Ehrliche Grenze:** Jede Katalogansicht zeigt den Hinweis aus Abschnitt 6, Schlüssel `catalog.limit_notice`.
7. **Technische Kennung nur ergänzend:** Die Spalte «Kennung» erscheint in der Katalogansicht klein unter der deutschen Bezeichnung, nie im Chat (Schreibregeln SR-09).

## 3. Die vier Aktionen in Alltagssprache

Diese Texte erscheinen wörtlich in der Katalogansicht, im Rule Builder als Hilfetext zum Auswahlfeld und im Hilfe-Dialog «Was bedeuten die Aktionen?».

| Aktion (intern) | Bezeichnung | Erklärung (wörtlich) |
|---|---|---|
| BLOCK | Sperren | Die ganze Anfrage wird nicht gesendet. Der Anbieter erhält nichts. Die Person sieht, welche Art von Angabe die Sperre ausgelöst hat. |
| REDACT | Schwärzen | Die Angabe wird durch `[REDACTED]` ersetzt. Das Modell erfährt nicht, was dort stand, und auch nicht, ob zwei geschwärzte Stellen gleich waren. |
| PSEUDONYMIZE | Durch Platzhalter ersetzen | Die Angabe wird durch einen nummerierten Platzhalter wie `[PERSON_1]` ersetzt. Dieselbe Angabe erhält in einer Anfrage denselben Platzhalter. So kann das Modell Bezüge erkennen, aber nicht den Wert. Auch ersetzte Texte können Rückschlüsse auf Personen zulassen. |
| ALLOW | Durchlassen | Die Angabe geht unverändert an den Anbieter. |

Gemeinsamer Zusatz unter der Tabelle (wörtlich): «Platzhalter werden nach der Antwort nicht durch die Originalwerte ersetzt. Die Zuordnung wird nicht gespeichert.» [S §03 Transformation, §07 User Journey 4]

## 4. Katalogtabelle

Spalten: **Kennung** (englisch, stabil, Vorschlag [A]); **Bezeichnung** und **Kurzbeschreibung** wörtlich für die Oberfläche; **Klasse** gemäss §03; **Standard** = Standardaktion für die externe Route [S]; **Änderbar** = «Mindestregel, nicht änderbar» oder die wählbaren Aktionen.

| Kennung | Bezeichnung | Kurzbeschreibung | Klasse | Standard | Änderbar |
|---|---|---|---|---|---|
| `API_TOKEN` | Zugangsschlüssel und Tokens | Schlüssel und Tokens für Programmierschnittstellen und Dienste. | SECRET | Sperren | Mindestregel, nicht änderbar |
| `PASSWORD` | Passwörter | Passwörter und Kennwörter, auch in Konfigurationszeilen. | SECRET | Sperren | Mindestregel, nicht änderbar |
| `PRIVATE_KEY` | Private Schlüssel | Private kryptografische Schlüssel, zum Beispiel für Zertifikate oder Server-Zugänge. | SECRET | Sperren | Mindestregel, nicht änderbar |
| `HEALTH` | Gesundheitsangaben | Angaben zu Krankheiten, Behandlungen oder Gesundheitszustand einer Person. | HIGH_RISK | Sperren | Mindestregel, nicht änderbar |
| `SOCIAL_ASSISTANCE` | Angaben zur Sozialhilfe | Angaben dazu, ob und wie eine Person Sozialhilfe bezieht. | HIGH_RISK | Sperren | Mindestregel, nicht änderbar |
| `BIOMETRIC` | Biometrische Daten | Biometrische Angaben, mit denen sich eine Person eindeutig erkennen lässt. | HIGH_RISK | Sperren | Mindestregel, nicht änderbar |
| `CRIMINAL` | Strafrechtliche Angaben | Angaben zu Strafverfahren, Verurteilungen oder Strafen. | HIGH_RISK | Sperren | Mindestregel, nicht änderbar |
| `CH_AHV` | AHV-Nummer | Schweizer Sozialversicherungsnummer mit 13 Ziffern, beginnend mit 756. | CH_ID | Sperren | Mindestregel, nicht änderbar |
| `OFFICIAL_ID_OTHER` | Andere behördliche Nummern | Weitere amtliche Kennnummern einer Person, zum Beispiel aus Ausweisen. | CH_ID | Sperren | Mindestregel, nicht änderbar |
| `IBAN` | IBAN | Internationale Kontonummer. Auch ähnlich aussehende Nummern mit falscher Prüfziffer werden erfasst. | FINANCIAL | Schwärzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `PAYMENT_CARD` | Kartennummer | Nummer einer Kredit- oder Debitkarte. Auch ähnlich aussehende Nummern mit falscher Prüfziffer werden erfasst. | FINANCIAL | Schwärzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `ACCOUNT_NUMBER` | Kontonummer | Konto- oder Depotnummern ohne IBAN-Format. | FINANCIAL | Schwärzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `EMAIL` | E-Mail-Adresse | Adressen im Format name@domain. | CONTACT | Durch Platzhalter ersetzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `PHONE` | Telefonnummer | Schweizer und internationale Telefonnummern. | CONTACT | Durch Platzhalter ersetzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `ADDRESS` | Postadresse | Strasse, Hausnummer, Postleitzahl und Ort einer Person oder Firma. | CONTACT | Durch Platzhalter ersetzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `PERSON` | Personenname | Vor- und Nachnamen von Personen. | PERSON | Durch Platzhalter ersetzen | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `PROJECT_CODE` | Interne Projektcodes | Interne Kürzel und Codes für Projekte, Mandate oder Produkte. | CONFIDENTIAL | Sperren | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `TRADE_SECRET` | Geschäftsgeheimnisse | Inhalte, die erkennbar als vertraulich oder geheim gelten. | CONFIDENTIAL | Sperren | Sperren, Schwärzen, Durch Platzhalter ersetzen, Durchlassen |
| `CUSTOM_TERM` | Eigene Begriffe | Begriffe und Muster, die Ihre Organisation selbst festlegt. Pflege unter «Eigene Begriffe und Ausnahmen». | CONFIDENTIAL | Sperren | Sperren, Schwärzen, Durch Platzhalter ersetzen |
| `UNKNOWN` | Nicht einordenbarer Inhalt | Text, den die Prüfung keiner Kategorie zuordnen kann. | UNKNOWN | Sperren | Mindestregel, nicht änderbar; Ausnahme nur über einen freigegebenen Anwendungsfall |

Hinweise zur Tabelle:

1. Die Kennungen `CH_AHV`, `EMAIL`, `IBAN` und `PERSON` stammen aus dem illustrativen Policy-Format [S]. Dort stehen auch `SECRET` und `HIGH_RISK`, allerdings als Regel auf Klassenebene; dieser Katalog teilt sie in Typen auf. Alle weiteren Kennungen sind Vorschläge [A]; die verbindliche Liste entsteht im Arbeitspaket «Taxonomie und Policy-Schema» (GAP-A01). Die in §03 bei HIGH_RISK genannten «internen Hochrisikokategorien» sind kein eigener Typ des Katalogs; ihr Mechanismus ist offen (GAP-A05).
2. Welche Zeilen Mindestregeln sind, legt die Spezifikation nicht fest (GAP-A07). Annahme [A]: alle Typen der Klassen mit Standard «Sperren» und Schutzcharakter (SECRET, HIGH_RISK, CH_ID) sowie UNKNOWN. Das deckt sich mit dem Wireframe in `ux-konzept.md`, Abschnitt 5.2.
3. CONFIDENTIAL ist änderbar [A], weil die Klasse mandantenspezifisch ist (§03 «kundenspezifische Muster»). `CUSTOM_TERM` bietet «Durchlassen» nicht an, weil ein eigener Begriff ohne Wirkung sinnlos ist; wer ihn nicht schützen will, entfernt ihn im Paket «Eigene Begriffe» [A].
4. `UNKNOWN`: Ohne freigegebenen Anwendungsfall würde fast jede Anfrage gesperrt (GAP-A02). Der Editor zeigt die Zeile gesperrt mit dem Text aus Abschnitt 6, `catalog.unknown_note`. Wie Anwendungsfälle freigegeben werden, ist offen.
5. Die Erkennungsqualität ist je Typ verschieden. Strukturierte Typen mit Prüfziffer (AHV, IBAN, Karte) werden regelbasiert erkannt; Namen, Gesundheitsangaben, Geschäftsgeheimnisse nur über das lokale Modell oder Heuristiken [S §03 Detektion].

## 5. Prüfeinstellungen ohne Entitätstyp

Diese Einstellungen stehen im Rule Builder unter der Typtabelle im Bereich «Weitere Prüfregeln». Sie sind keine Entitätstypen.

| Kennung | Bezeichnung | Erklärung (wörtlich) | Standard | Änderbar |
|---|---|---|---|---|
| `uncertain` | Unsicheres Prüfergebnis | Kann die Prüfung nicht sicher entscheiden, wird die Anfrage gesperrt. | Sperren | Mindestregel, nicht änderbar [A; Sperren gemäss S §03 Policy-Format, §02 Lifecycle 4] |
| `unknown_language` | Nicht unterstützte Sprache | Texte in anderen als den gewählten Sprachen werden gesperrt. | Sperren | Mindestregel, nicht änderbar [A; Sperren gemäss S §03 Detektion] |
| `supported_languages` | Geprüfte Sprachen | Sprachen, für die die Prüfung freigegeben ist. Wählbar: Deutsch, Englisch, Französisch. | Deutsch, Englisch, Französisch [S §03 Policy-Format, illustrativ] | Auswahl; jede hinzugefügte Sprache gilt als Lockerung |
| `not_analyzable` | Nicht vollständig prüfbarer Inhalt | Zu lange, kodierte oder unklar zusammengesetzte Texte werden gesperrt. | Sperren | Mindestregel, nicht änderbar [A; Sperren gemäss S §03 Fail closed] |

## 6. Texte der Katalogansicht

| Schlüssel | Text (wörtlich) |
|---|---|
| `catalog.title` | Kategorien und Standardaktionen |
| `catalog.intro` | Diese Tabelle zeigt, welche Arten von Angaben die Prüfung erkennt und was standardmässig mit ihnen geschieht. Sie ändern die Aktionen im Entwurf einer Richtlinie. |
| `catalog.limit_notice` | Die Erkennung ist nicht lückenlos. Prüfen Sie Texte mit vertraulichem Inhalt vor dem Senden selbst. |
| `catalog.minimum_label` | Mindestregel, nicht änderbar |
| `catalog.minimum_help` | Diese Regel gilt für alle Organisationen. Sie lässt sich nicht abschwächen. |
| `catalog.unknown_note` | Text ohne erkannte Kategorie wird gesperrt, solange für diese Route kein Anwendungsfall freigegeben ist. Wenden Sie sich für eine Freigabe an die Person, die Ihre Organisation im Gateway verwaltet. |
| `catalog.filter_label` | Klasse filtern |
| `catalog.filter_all` | Alle Klassen |
| `catalog.empty_filter` | Für diesen Filter gibt es keine Kategorien. Wählen Sie «Alle Klassen». |
| `catalog.loading` | Kategorien werden geladen. |
| `catalog.error` | Die Kategorien konnten nicht geladen werden. Die Prüfung im Gateway ist davon nicht betroffen. Laden Sie die Seite neu. Bleibt der Fehler bestehen, geben Sie dem Support die Referenz {request_id} an. |

Darstellung: Die Katalogansicht ist eine reine Leseansicht unter «Richtlinien > Kategorien», sichtbar für alle Rollen mit `policy:read`. Mindestregeln tragen ein Schloss-Symbol (Inline-SVG, `aria-hidden="true"`) **und** den Text `catalog.minimum_label`; die Information hängt nie nur am Symbol oder an der Farbe. Tabellenkopf mit `<th scope="col">`, Bezeichnung als `<th scope="row">`. Bei 390 px wird jede Zeile zu einer Karte mit den Feldern in Tabellenreihenfolge; die Kennung bleibt sichtbar, aber nachgeordnet.

## 7. Ergänzungen aus dem Demo-Schnitt D1

Der Demo-Schnitt (Charter Abschnitt 13) nennt Erkennungsregeln, die §03 nicht als eigene Typen führt.

| Kennung | Bezeichnung | Vorschlag | Kennzeichnung |
|---|---|---|---|
| `IP_ADDRESS` | IP-Adresse | Klasse CONTACT, Standard «Durch Platzhalter ersetzen», änderbar | [ÄV]: §03 nennt IP-Adressen nicht; Zuordnung im Paket «Taxonomie und Policy-Schema» bestätigen |
| `CONFIDENTIALITY_MARKER` | Vertraulichkeitsvermerk | Klasse CONFIDENTIAL, Standard «Sperren», änderbar; erkennt Vermerke wie «VERTRAULICH» oder «INTERN» | [ÄV]: in §03 nur als «Geschäftsgeheimnisse» umschrieben |

Im Demo prüfen deterministische Regeln nur die Typen aus der Erkennerliste von D1-03 (`docs/backlog/release-d1-demo.md`): `CH_AHV`, `IBAN`, `PAYMENT_CARD`, `EMAIL`, `PHONE`, `API_TOKEN` (bekannte Präfixe), `IP_ADDRESS`, `CONFIDENTIALITY_MARKER`, `CUSTOM_TERM`. Ohne lokales Modell erscheinen die übrigen Typen mit einem Zusatz (wörtlich):

- `PERSON`: «Im Demo ohne lokales Modell nur über eine einfache Namenserkennung geprüft. Viele Namen werden nicht gefunden.»
- alle anderen Typen ohne Demo-Regel: «Im Demo ohne lokales Modell nicht erkannt.» D1 führt HIGH_RISK nur mit zugeschaltetem Modell und Adressen gar nicht (D1, Abschnitt 9 «Nicht in D1»).

## 8. Offene Punkte

1. Verbindliche Liste der Entitätstypen und ihre Zuordnung zu Klassen (GAP-A01). Empfehlung: Tabelle aus Abschnitt 4 als Ausgangspunkt für das versionierte Artefakt in `packages/contracts`.
2. Inhalt des Plattform-Minimums (GAP-A07). D1-04 nennt als Minimum nur SECRET und CH_ID; dieser Katalog zusätzlich HIGH_RISK, UNKNOWN und die Prüfeinstellungen aus Abschnitt 5. Empfehlung: Annahme aus Abschnitt 4, Hinweis 2, durch Auftraggeber bestätigen lassen und D1-04 angleichen.
6. Lockerung je Entitätstyp (Abschnitt 2, Regel 1) weicht von Empfehlung (b) zu GAP-A01 ab. Option A: zulassen mit zweiter Freigabe (dieser Entwurf). Option B: je Typ nur Verschärfung. Empfehlung: im Paket «Taxonomie und Policy-Schema» entscheiden.
3. Soll «Durchlassen» für FINANCIAL überhaupt wählbar sein? Option A: ja, mit Vier-Augen-Freigabe (dieser Entwurf). Option B: Untergrenze «Durch Platzhalter ersetzen». Empfehlung: B für den Pilot, weil Finanzangaben selten für die Aufgabe des Modells nötig sind.
4. Freigabe von Anwendungsfällen für `UNKNOWN` (GAP-A02): Bildschirm und Rolle fehlen.
5. `IP_ADDRESS` und `CONFIDENTIALITY_MARKER` als Typen in die Taxonomie aufnehmen (Abschnitt 7).
