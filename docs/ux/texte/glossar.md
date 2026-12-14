# Glossar der Oberflächenbegriffe von Gateway AI

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 (Datenklassen und Standardregeln, Policy-Format, Transformation), §06, §07; UX-Konzept Abschnitte 3 bis 5 und 9 (insbesondere 3.2, 4.4, 4.5); `schreibregeln.md` (SR-07, SR-08, SR-09); Team-Charter Abschnitte 11 bis 13

## 1. Zweck und Regeln

Dieses Glossar legt fest, welche Begriffe die Oberfläche, die Textkataloge und die Kundentexte verwenden. Es setzt SR-08 um: ein Begriff für eine Sache. Die Alltagsnamen der Aktionen und Kategorien stehen als Texte im Katalog `begriffe.de.json` und `begriffe.en.json`; dieses Glossar ist die Referenz dazu.

| Nr. | Regel |
|---|---|
| G-01 | Je Begriff gilt genau eine deutsche und eine englische Form (Spalten 1 und 2). Abweichende Formen aus der Spalte «nicht verwenden» werden in Katalogen ersetzt. |
| G-02 | Zulässige Fachwörter sind mit **(Fachwort)** gekennzeichnet: API, Gateway, Token, Prompt, Login (Charter Abschnitt 12). Weitere englische Wörter nur über dieses Glossar (SR-07). Eigennamen und Normbezeichnungen wie IBAN, AHV-Nummer und IP-Adresse gelten nicht als Fachwortausnahme, sondern als feste Bezeichnung. |
| G-03 | Technische Kennungen der Spezifikation (BLOCK, PSEUDONYMIZE, CH_ID, Tenant) erscheinen nicht im Fliesstext für Mitarbeitende (SR-09). In Verwaltungsansichten und Exporten dürfen sie ergänzend in Klammern stehen. |
| G-04 | Die Spalten FR und IT bleiben leer, bis die Sprachen eingeführt werden (SR-75). Wer sie füllt, übernimmt die Bedeutung, nicht das deutsche Wort. |
| G-05 | Englisch in britischer Schreibweise, Kleinschreibung im Fliesstext (SR-72). In der Tabelle steht die Grundform. |
| G-06 | Ein neuer Begriff wird zuerst hier eingetragen, dann im Katalog verwendet. |

Kennzeichnung: **[S]** aus Spezifikation, UX-Konzept oder bestehenden Katalogen übernommen, **[V]** Festlegung dieses Glossars, **[A]** Annahme.

## 2. Glossar

### 2.1 Produkt, Anfrage und Verarbeitung

| Nr. | Begriff DE | Begriff EN | FR | IT | Bedeutung | nicht verwenden |
|---|---|---|---|---|---|---|
| 1 | Gateway AI | Gateway AI | | | [S] Produktname, ausgeschrieben «LeLu Gateway AI». | LeLu AI Privacy Gateway, Placeholder, Privacy-Filter |
| 2 | Gateway | gateway | | | **(Fachwort)** [S] Der Dienst zwischen den Anwendungen einer Organisation und den Modellen der Anbieter. | Proxy, Filter, Firewall, Schutzschild |
| 3 | Anfrage | request | | | [S] Was an das Gateway geht und geprüft wird: eine Nachricht mit dem mitgesendeten Verlauf oder ein API-Aufruf. | Request (im Deutschen), Query, Auftrag |
| 4 | Nachricht | message | | | [S] Ein einzelner Beitrag im Chat, von der Person oder vom Modell. | Chatnachricht, Post, Eingabe |
| 5 | Prompt | prompt | | | **(Fachwort)** [V] Nur in Texten für Entwicklerinnen und Entwickler (API-Dokumentation): der Eingabetext an ein Modell. Im Chat heisst es «Nachricht». | Eingabeaufforderung, Befehl |
| 6 | Antwort | response | | | [S] Text, den das Modell zurückgibt. | Output, Completion, Ergebnis, answer |
| 7 | Verlauf | conversation | | | [S] Die Nachrichten eines Chats im aktuellen Browser-Tab. Wird nicht gespeichert. | Chatverlauf, Historie, Session, thread, history |
| 8 | Senden | send | | | [S] Handlung der Person: Nachricht an das Gateway geben. | Abschicken, Absenden, submit |
| 9 | Übermitteln | transmit | | | [S] Weitergabe der geprüften Anfrage vom Gateway an das Modell. Bestimmt den Versandstand (SR-21). | Weiterleiten, Forwarden, Senden (für diesen Schritt), forward |
| 10 | Zurückhalten | withhold | | | [S] Eine Antwort des Modells wird nicht angezeigt, weil die Antwortprüfung sie sperrt oder fehlschlägt. | Unterdrücken, Blockieren (für Antworten), suppress |
| 11 | Lokale Prüfung | local check | | | [S] Erkennung und Entscheidung im Gateway, bevor etwas übermittelt wird, und erneut für die Antwort. | Scan, KI-Prüfung, Filterung, Screening |
| 12 | Lokale Vorschau | local preview | | | [S] Lokale Prüfung ohne Versand. Zeigt Entscheidung, Kategorien und den Text, der übermittelt würde. | Preview, Vorab-Check, Testlauf |
| 13 | Erkennung | detection | | | [S] Das Finden von Angaben im Text durch feste Regeln und, falls eingeschaltet, das lokale Modell. Nie lückenlos. | Detektion, Analyse, Scan, Erfassung |
| 14 | Lokales Modell | local model | | | [S] Das KI-Modell im Gateway, das Treffer nur vorschlägt. Es entscheidet nicht. | Lokale KI, Classifier, Detektor, Klassifizierer (UI) |
| 15 | Feste Regel | fixed rule | | | [V] Erkennung über ein Muster, teils mit Prüfziffer. Herkunft eines Treffers. | Regex, Pattern, Scanner |
| 16 | Modell | model | | | [S] Ein KI-Sprachmodell eines Anbieters, in der Oberfläche über seinen Alias gewählt. | LLM, KI, Engine, Bot, Assistent |
| 17 | Token | token | | | **(Fachwort)** [V] Recheneinheit, nach der Anbieter die Nutzung eines Modells abrechnen. Für Zugangsdaten gilt «Zugangs-Token». | Wortteil, Tokens als Synonym für Schlüssel oder Platzhalter |

### 2.2 Prüfergebnis, Aktionen und Kategorien

| Nr. | Begriff DE | Begriff EN | FR | IT | Bedeutung | nicht verwenden |
|---|---|---|---|---|---|---|
| 18 | Angabe | detail | | | [S] Ein Stück Information im Text, etwa ein Name oder eine IBAN. Wort für Mitarbeitende. | Entität, Entity, Datum, Element, item |
| 19 | Treffer | match | | | [V] Eine erkannte Angabe mit Kategorie, in Verwaltungsansichten und Protokoll. Im Chat heisst es «erkannte Angabe». | Fund, Hit, Finding, Befund |
| 20 | Kategorie | category | | | [S] Alltagsname einer Datenklasse aus §03 (Abschnitt 3). Die Oberfläche zeigt Kategorien mit Anzahl, nie den Wert. | Datenklasse (nur Fachdokumentation), Klasse, Entitätstyp, Label, data class |
| 21 | Erkennungstyp | detection type | | | [V] Die konkrete Art einer Angabe innerhalb einer Kategorie, etwa E-Mail-Adresse in «Kontaktangaben» (Abschnitt 4). | Entitätstyp, Entity type, Muster |
| 22 | Aktion | action | | | [S] Was mit einer erkannten Angabe geschieht: Sperren, Schwärzen, Ersetzen oder Zulassen. | Massnahme, Behandlung, Modus, Reaktion |
| 23 | Sperren | block | | | [S] Die Anfrage wird nicht übermittelt (BLOCK). Status: «Gesperrt» / "Blocked". | Blockieren, Ablehnen, Verweigern, Stoppen, reject, deny |
| 24 | Schwärzen | redact | | | [S] Die Angabe wird durch `[REDACTED]` ersetzt (REDACT). Status: «Geschwärzt» / "Redacted". | Redigieren, Maskieren, Löschen, Zensieren, mask |
| 25 | Ersetzen | replace | | | [S] Die Angabe wird durch einen nummerierten Platzhalter ersetzt (PSEUDONYMIZE). Der Text kann personenbezogen bleiben. Status: «Ersetzt» / "Replaced". | Pseudonymisieren (nur Fachdokumentation), Anonymisieren, Maskieren, Tokenisieren, anonymise |
| 26 | Zulassen | allow | | | [S] Die Angabe wird unverändert übermittelt, wenn die Richtlinie es vorsieht (ALLOW). Status: «Unverändert» / "Unchanged". | Freigeben (reserviert für Richtlinien), Erlauben, Durchlassen, Whitelisten, permit |
| 27 | Entscheidung | decision | | | [S] Gesamtergebnis der lokalen Prüfung einer Anfrage; es gilt die strengste Aktion. | Verdict, Urteil, Bewertung, Status (für das Ergebnis) |
| 28 | Platzhalter | placeholder | | | [S] Ersatz in eckigen Klammern wie `[PERSON_1]` oder `[EMAIL_1]`. Gleiche Nummer bedeutet gleiche Angabe in einer Anfrage. Wird nie übersetzt. | Token, Pseudonym, Variable, Marker, Tag, Alias |
| 29 | Originalwert | original value | | | [S] Die Angabe, wie sie im Text stand, bevor sie ersetzt oder geschwärzt wurde. Wird nicht gespeichert. | Klartext, Rohwert, Rohdaten, Echtwert, raw value |
| 30 | Personendaten | personal data | | | [V] Angaben, die sich auf eine bestimmte oder bestimmbare Person beziehen; Begriff des Schweizer Datenschutzrechts. | PII, personenbezogene Informationen, Personeninfos |
| 31 | Zugangs-Token | access token | | | [V] Zeichenkette, mit der eine Anwendung Zugang zu einem Dienst erhält; Erkennungstyp in «Zugangsdaten und Schlüssel». | Token (allein), Secret, Zugangscode |

### 2.3 Richtlinien, Anbieter und Organisation

| Nr. | Begriff DE | Begriff EN | FR | IT | Bedeutung | nicht verwenden |
|---|---|---|---|---|---|---|
| 32 | Richtlinie | policy | | | [S] Die versionierten Regeln einer Organisation, die festlegen, welche Aktion je Kategorie gilt. | Policy (im Deutschen), Regelwerk, Filter, Profil, Konfiguration, ruleset |
| 33 | Regel | rule | | | [S] Ein Eintrag der Richtlinie: Kategorie oder eigener Begriff, Aktion, Schwelle. | Filter, Bedingung, Eintrag (für Regeln) |
| 34 | Mindestregel | minimum rule | | | [S] Regel der Plattform, die eine Organisation nicht abschwächen kann. | Systemregel, Pflichtregel, Basisregel, platform rule |
| 35 | Standardregel | default rule | | | [S] Aktion, die §03 je Kategorie für externe Modelle vorschlägt, solange die Richtlinie nichts anderes festlegt. | Defaultwert, Voreinstellung, Werkseinstellung |
| 36 | Version | version | | | [S] Unveränderliche Fassung einer Richtlinie mit Nummer. | Revision, Stand, Release |
| 37 | Entwurf | draft | | | [S] Gespeicherte, noch nicht aktive Version. | Vorlage, Skizze |
| 38 | Aktivieren | activate | | | [S] Eine Version in Kraft setzen. Auch ein Rollback ist eine Aktivierung. | Veröffentlichen, Deployen, Live schalten, publish, deploy |
| 39 | Freigabe | approval | | | [S] Zustimmung einer zweiten berechtigten Person, bevor eine Lockerung aktiv wird. Das Verb heisst «freigeben». | Approval, Genehmigung, OK, Abnahme |
| 40 | Lockerung | relaxation | | | [S] Änderung, nach der weniger streng geprüft wird als in der aktiven Version. | Ausnahme, Abschwächung, weakening |
| 41 | Simulation | simulation | | | [S] Prüfung erfundener Texte gegen eine Version ohne Versand. | Dry-Run, Testlauf, Probe |
| 42 | Eigener Begriff | custom term | | | [S] Wort, das eine Organisation in der Richtlinie als vertraulich einträgt. | Keyword, Stichwort, Blacklist-Eintrag |
| 43 | Anbieter | provider | | | [S] Firma, die Modelle über ihre API bereitstellt, oder der Demo-Anbieter. | Provider (im Deutschen), Hersteller, Lieferant, Plattform, vendor |
| 44 | Modellroute | model route | | | [S] Freigegebene Verbindung aus Alias, Anbieter, Modell, Region und Limits. | Route (allein), Endpoint, Model Route (im Deutschen) |
| 45 | Region | region | | | [S] Vom Anbieter dokumentierter Ort der Verarbeitung. | Rechenzentrum, Standort, Jurisdiktion, Hosting-Ort |
| 46 | Demo-Anbieter | demo provider | | | [S] Lokale Simulation eines Anbieters ohne Netzwerk, Standard in der Demo. | Mock, Fake Provider, Dummy |
| 47 | Anbieterschlüssel | provider key | | | [V] Zugangsschlüssel der Organisation beim Anbieter. Nach dem Speichern nie mehr angezeigt. | Provider-Token, Secret, Anbieter-Passwort |
| 48 | API | API | | | **(Fachwort)** [S] Programmierschnittstelle, über die Anwendungen das Gateway und das Gateway die Anbieter ansprechen. | Interface, Programmierinterface |
| 49 | API-Schlüssel | API key | | | [S] Schlüssel, mit dem eine Anwendung das Gateway nutzt. Wird nur einmal angezeigt. | API-Key, Token (für Gateway-Schlüssel), Secret, Zugangscode |
| 50 | Widerrufen | revoke | | | [S] Einen API-Schlüssel dauerhaft ungültig machen. | Löschen, Deaktivieren, Sperren (für Schlüssel), delete |
| 51 | Erneuern | rotate | | | [V] Einen API-Schlüssel durch einen neuen ersetzen; der alte läuft ab. | Rotieren, Ersetzen (für Schlüssel), Neu generieren, renew |
| 52 | Ablaufdatum | expiry date | | | [S] Datum, ab dem ein Schlüssel nicht mehr gilt. | Verfallsdatum, TTL, Gültigkeit |
| 53 | Servicekonto | service account | | | [S] Konto, mit dem eine Anwendung über die API arbeitet, nicht über die Oberfläche. | Technischer User, Bot, Dienstkonto, Systembenutzer |
| 54 | Organisation | organisation | | | [S] Die Kundin oder der Kunde mit eigenen Richtlinien, Mitgliedern und Daten. Im technischen Modell «Mandant» (Tenant). | Mandant, Tenant, Firma, Kunde, Workspace, organization |
| 55 | Mitglied | member | | | [S] Person mit Zugang zu einer Organisation. | Benutzer, User, Nutzer, Anwender |
| 56 | Rolle | role | | | [S] Bündel von Berechtigungen, das einem Mitglied zugewiesen wird. | Profil, Gruppe, Berechtigungsgruppe |
| 57 | Berechtigung | permission | | | [S] Einzelnes Recht, eine Ansicht oder Aktion zu nutzen. | Recht, Scope (in der Oberfläche), Zugriffsrecht |
| 58 | Anmelden | sign in | | | [S] Verb für den Zugang zur Oberfläche; Gegenstück «Abmelden» / "sign out". | Einloggen, Ausloggen, log in, log out |
| 59 | Login | sign-in | | | **(Fachwort)** [V] Nur als Substantiv für die Anmeldung über den Identitätsdienst der Organisation («Login über Ihre Organisation»). Als Verb gilt «anmelden». | Log-in, Einloggen |
| 60 | Sitzung | session | | | [S] Angemeldeter Zeitraum im Browser. Endet mit Abmelden oder Ablauf. | Session (im Deutschen) |
| 61 | Nutzungshinweise | usage notes | | | [S] Hinweise der Organisation zur erlaubten Nutzung, je Fassung bestätigt. | AGB, Nutzungsbedingungen, Policy, acceptable use policy |

### 2.4 Protokoll, Nutzung und Betrieb

| Nr. | Begriff DE | Begriff EN | FR | IT | Bedeutung | nicht verwenden |
|---|---|---|---|---|---|---|
| 62 | Protokoll | audit log | | | [S] Liste der Ereignisse mit Metadaten, ohne Texte aus Anfragen oder Antworten. | Audit (im Deutschen), Log, Logbuch, Verlauf, history |
| 63 | Ereignis | event | | | [S] Ein Eintrag im Protokoll. | Log-Eintrag, Record, Vorgang |
| 64 | Referenz | reference | | | [S] Kennung einer Anfrage für den Support, ohne Inhalt (`{request_id}`). | Request-ID, Ticketnummer, Vorgangsnummer, Fehlercode |
| 65 | Übersicht | dashboard | | | [S] Ansicht mit zusammengefassten Nutzungszahlen. | Dashboard (im Deutschen), Cockpit, Statistik |
| 66 | Nutzung | usage | | | [S] Zusammengefasste Zahlen zu Anfragen, Sperren und Kosten, nie je Person. | Verbrauch, Statistik, Analytics, Tracking |
| 67 | Geschätzte Kosten | estimated cost | | | [S] Aus den Angaben des Anbieters berechnete Kosten, immer mit «geschätzt» beschriftet. | Preis, Gebühren, Rechnung |
| 68 | Budget | budget | | | [S] Obergrenze für die Nutzung einer Organisation in einem Zeitraum. | Kontingent, Quota, Guthaben |
| 69 | Limit | limit | | | [S] Technische Grenze, etwa Anfragen je Minute oder Textlänge. | Quota, Rate-Limit (in der Oberfläche), Drosselung |
| 70 | Support | support | | | [S] Die Stelle, die bei Störungen hilft; erhält nur die Referenz. | Helpdesk, Kundendienst, Hotline |
| 71 | Supportzugriff | support access | | | [S] Zeitlich begrenzter, von der Organisation genehmigter Zugriff des Supports auf Metadaten. | Fernzugriff, Impersonation, Admin-Zugang |
| 72 | Demo | demo | | | [S] Vorführversion mit erfundenen Testdaten, kein Produktivsystem. | Testversion, Trial, Sandbox, Beta |
| 73 | Erfundene Testdaten | made-up test data | | | [S] Synthetische Daten nach Charter Abschnitt 11. | Dummy-Daten, Fake-Daten, anonymisierte Daten, Beispieldaten, sample data |

Anzahl der Begriffe: 73.

## 3. Kategorien: Zuordnung zu den Datenklassen aus §03

Kurzname und Erklärung stehen im Katalog unter `begriffe.class.<klasse>.label` und `.description`, die Standardregel unter `.default_rule`. Die Kurznamen übernehmen UX-Konzept 4.4 und den Katalog `blockierung`.

| Datenklasse (§03) | Kategorie DE | Kategorie EN | Standardregel (§03) | Aktion DE |
|---|---|---|---|---|
| SECRET | Zugangsdaten und Schlüssel | Credentials and keys | BLOCK | Sperren |
| HIGH_RISK | Besonders schützenswerte Angaben | Highly sensitive information | BLOCK | Sperren |
| CH_ID | Behördliche Identifikatoren | Official identifiers | BLOCK | Sperren |
| FINANCIAL | Finanzangaben | Financial details | REDACT | Schwärzen |
| CONTACT | Kontaktangaben | Contact details | PSEUDONYMIZE | Ersetzen |
| PERSON | Personennamen | Personal names | PSEUDONYMIZE | Ersetzen |
| CONFIDENTIAL | Vertrauliche Geschäftsinformationen | Confidential business information | BLOCK bei Treffer | Sperren |
| UNKNOWN | Nicht einordenbarer Inhalt | Unclassifiable content | BLOCK, ausser freigegebener Low-Risk-Anwendungsfall | Sperren |

Abgleich mit UX-Konzept 4.4: Die Kurznamen sind wortgleich bis auf CH_ID und FINANCIAL. Dort stand der Beispielzusatz «(z. B. AHV-Nummer)» bzw. «(z. B. IBAN, Kartennummer)» im Namen. Im Katalog `begriffe` steht er in der Erklärung, damit der Kurzname in Tabellen, Filtern und Zählungen («Finanzangaben: 2») kurz bleibt (siehe Offene Punkte, Punkt 2).

Reihenfolge der Aktionen [S] §03: Sperren vor Schwärzen vor Ersetzen vor Zulassen (`begriffe.action.order.description`).

## 4. Erkennungstypen der Demo D1 und ihre Kategorie

Die Erkennungstypen folgen der Liste im Demo-Schnitt D1 (Charter Abschnitt 13). Die Zuordnung zu den Datenklassen ist in der Spezifikation nicht festgelegt (UX-Konzept 4.4: GAP-A01, GAP-API-05); die Tabelle ist deshalb eine **Annahme** für Texte und Demo.

| Erkennungstyp DE | EN | Schlüssel | Kategorie (Annahme) | Beleg |
|---|---|---|---|---|
| E-Mail-Adresse | Email address | `begriffe.entity.email` | Kontaktangaben | [S] §03 Tabelle |
| Telefonnummer | Phone number | `begriffe.entity.phone` | Kontaktangaben | [S] §03 Tabelle |
| Postadresse | Postal address | `begriffe.entity.postal_address` | Kontaktangaben | [S] §03 Tabelle |
| Personenname | Personal name | `begriffe.entity.person_name` | Personennamen | [S] §03 Tabelle |
| IBAN | IBAN | `begriffe.entity.iban` | Finanzangaben | [S] §03 Tabelle |
| Kartennummer | Card number | `begriffe.entity.card_number` | Finanzangaben | [S] §03 Tabelle |
| AHV-Nummer | AHV number | `begriffe.entity.ahv_number` | Behördliche Identifikatoren | [S] §03 Tabelle |
| Zugangs-Token | Access token | `begriffe.entity.access_token` | Zugangsdaten und Schlüssel | [S] §03 Tabelle |
| Passwort | Password | `begriffe.entity.password` | Zugangsdaten und Schlüssel | [S] §03 Tabelle |
| Privater Schlüssel | Private key | `begriffe.entity.private_key` | Zugangsdaten und Schlüssel | [S] §03 Tabelle |
| IP-Adresse | IP address | `begriffe.entity.ip_address` | Kontaktangaben | [A] in §03 nicht genannt |
| Vertraulichkeitsvermerk | Confidentiality marking | `begriffe.entity.confidentiality_marker` | Vertrauliche Geschäftsinformationen | [A] |
| Eigener Begriff | Custom term | `begriffe.entity.custom_term` | Vertrauliche Geschäftsinformationen | [S] §03 «kundenspezifische Muster» |

## 5. Synthetische Beispielwerte

Alle Beispiele im Katalog sind erfunden (Charter Abschnitt 11) und rechnerisch geprüft:

| Wert | Art | Prüfung (python3, Standardbibliothek) |
|---|---|---|
| `anna.beispiel@example.com` | E-Mail | reservierte Domain `example.com` |
| `044 123 45 67` | Telefon | Ziffernfolge nach Charter Abschnitt 11 |
| `756.1234.5678.97` | AHV-Nummer | EAN-13-Prüfziffer 7 nachgerechnet (Gewichtung 1/3 der ersten 12 Ziffern, Summe 123) |
| `CH35 0000 0123 4567 8901 2` | IBAN | MOD-97 ergibt 1; Clearingnummer 00000 ist erfunden |
| `4111 1111 1111 1111` | Kartennummer | öffentliche Testnummer, Luhn gültig |
| `192.0.2.10` | IP-Adresse | Dokumentationsbereich TEST-NET-1 (RFC 5737) |
| `demo_token_…` | Zugangs-Token | gekürzt, kein echtes Schlüsselformat |
| `Demo-Passwort-0000` | Passwort | offensichtlich unecht |

## 6. Prüfung der Kataloge

Ausgeführt im Verzeichnis `docs/ux/texte/` mit dem Referenzprüfer aus `schreibregeln.md` Abschnitt 10 (als Datei gespeichert, Argument `begriffe`):

```text
$ python3 -I check.py begriffe
begriffe: de=93 en=93 Schlüssel, Fehler=0
rc=0
```

Geprüft: gültiges flaches JSON in UTF-8, Schlüsselform und Präfix `begriffe.`, gleiche Schlüsselmenge und gleiche Platzhalter DE/EN, kein Eszett, kein Ausrufezeichen, keine gesperrten Unicode-Bereiche. Zusätzlich geprüft: Alle E-Mail-Adressen nutzen `example.com`; keine der Wortstämme «anonym», «zertifiz», «garantiert», «nahtlos» und ihre englischen Entsprechungen.

## 7. Auswirkungen auf das Backlog

- T-UX-18 prüft zusätzlich, dass Wörter aus der Spalte «nicht verwenden» in keinem Katalog vorkommen (Liste aus diesem Glossar maschinenlesbar ableiten).
- Die Demo-Oberfläche bezieht Aktions- und Kategorienamen ausschliesslich aus `begriffe.*`; `blockierung.category.*.label` wird nach Entscheid zu Punkt 3 entfernt oder auf `begriffe` umgestellt.

## Offene Punkte

1. **Neue Schlüsselendungen.** Der Katalog verwendet `effect`, `status`, `example` und `default_rule`; SR-48 kennt diese Endungen nicht. Empfehlung: SR-48 in `schreibregeln.md` ergänzen (Arbeitspaket Schreibregeln).
2. **Kurznamen ohne Beispielzusatz.** CH_ID und FINANCIAL weichen von UX-Konzept 4.4 und `blockierung.category.*.label` ab (Zusatz «z. B.» in die Erklärung verschoben). Option A: Kurzform überall (Empfehlung). Option B: Zusatz im Namen behalten.
3. **Doppelte Kategorienamen.** `blockierung.category.*` und `begriffe.class.*` enthalten dieselben Namen (SR-50). Empfehlung: Sperrkarten verwenden `begriffe.class.*.label`; `blockierung.category.*.hint` bleibt als kontextbezogener Hinweis.
4. **«Token» in `blockierung.category.secret.hint`.** Dort steht «Token» für Zugangsdaten; nach Zeile 17 und 31 heisst es «Zugangs-Token». Anpassung im Arbeitspaket Blockierung.
5. **Zuordnung der Erkennungstypen** (Abschnitt 4), insbesondere IP-Adresse und Vertraulichkeitsvermerk, ist eine Annahme bis zum Entscheid zu GAP-A01 und GAP-API-05.
6. **Navigation der Demo.** Charter Abschnitt 13 nennt «Ausprobieren», «Richtlinie» und «Anbieter»; das Glossar übernimmt «Richtlinie», «Anbieter» und «Modellroute» als Begriffe, offen bleibt der Navigationsname (siehe `schreibregeln.md`, Offene Punkte, Punkt 1).
