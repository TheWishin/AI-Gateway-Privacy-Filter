# Datensicherheit und Datenschutz: Zusammenfassung für den Inhaber

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 Verbindliche Leitplanken, §02 Request Lifecycle und Trust Boundaries, §03 Datenklassen und Standardregeln, §04 Audit und Grenzen, §05 Retention, §09; Team Charter §9 und §13 · Rolle: Qualitäts- und Freigabeverantwortlicher, Team Gateway AI

Diese Zusammenfassung erklärt, wie Gateway AI Daten schützt und wo die Grenzen liegen. Die Verweise in Klammern zeigen, wo eine Aussage belegt ist. Kürzel: **DD** = `docs/privacy/datenschutz-design.md`, **TM** = `docs/security/threat-model.md`, **FC** = `docs/konzeption/freigabe-checkliste.md`.

Alles hier Beschriebene ist geplant. Es ist noch nichts gebaut, geprüft oder zertifiziert (Master v0.2 «Entscheidungen, die der Auftraggeber noch bestätigen muss»; DD 9.2). Rechtliche Aussagen sind ein technischer Sachstand und keine Rechtsberatung.

| Begriff | Bedeutung in diesem Dokument |
|---|---|
| Anbieter | Firma, die das KI-Modell betreibt, z. B. Anthropic (Claude), OpenAI (ChatGPT-Modelle), Google (Gemini) |
| API | Programmierschnittstelle. Programme tauschen darüber direkt Daten aus, ohne Bildschirm |
| Gateway | Prüfstelle zwischen den Programmen Ihrer Kunden und dem Anbieter. Jede Anfrage läuft hindurch |
| Prompt | Der Text, den jemand an die KI schickt |
| Platzhalter | Ersatz für eine erkannte Angabe, z. B. `[PERSON_1]` statt eines Namens. Dieses Ersetzen heisst Pseudonymisierung |
| Lokales Modell | Kleines KI-Modell auf einem eigenen Rechner ohne Internetzugang. Es hilft beim Erkennen, entscheidet aber nichts |
| Metadaten | Angaben über eine Anfrage (Zeit, Ergebnis, Anzahl Funde), nicht ihr Inhalt |

## 1. Was das Gateway tut

Der Weg einer Anfrage (Master v0.2 §02 Request Lifecycle):

1. Ein Programm oder der Webchat des Kunden schickt den Text verschlüsselt an das Gateway. Das Gateway prüft Login oder Schlüssel. Zu welcher Kundenorganisation die Anfrage gehört, bestimmt der Server, nie die Anfrage selbst (§02 Schritt 1; Leitplanken).
2. Das Gateway prüft Grösse und Form. Dateien, Bilder und Werkzeugaufrufe lehnt es ab (§06 Data Plane).
3. Es lädt die gültige Richtlinie der Organisation. Fehlt sie, wird gesperrt (§02 Schritt 3).
4. Es sucht nach schützenswerten Angaben. Feste Regeln erkennen E-Mail, Telefon, IBAN, AHV-Nummer, Kartennummer und Zugangsschlüssel und rechnen Prüfziffern nach. Das lokale Modell sucht zusätzlich nach Namen und vertraulichem Inhalt. Es liefert nur Hinweise und kann einen Regeltreffer nicht aufheben (§03 Verarbeitungsstrategie; Leitplanken).
5. Die Richtlinie entscheidet je Datenklasse, siehe Tabelle.
6. Das Gateway ersetzt die Fundstellen und prüft das Ergebnis ein zweites Mal (§03 Transformation).
7. Es schreibt einen Protokolleintrag ohne Inhalt. Erst danach geht der Text an einen freigegebenen Anbieter (§02 Schritt 6; §04 Audit).
8. Die Antwort des Anbieters wird vollständig geprüft, bevor sie zurückgeht. Neue sensible Angaben werden gesperrt oder entfernt (§03 Output).

Standardaktionen auf dem Weg zu einem externen Anbieter (§03 Datenklassen):

| Datenklasse | Beispiele | Standardaktion |
|---|---|---|
| Zugangsdaten (SECRET) | API-Schlüssel, Passwörter | Anfrage sperren |
| Hochrisiko (HIGH_RISK) | Gesundheit, Sozialhilfe, Strafdaten | Anfrage sperren |
| Behördliche Kennungen (CH_ID) | AHV-Nummer | Anfrage sperren |
| Vertrauliches (CONFIDENTIAL) | interne Projektcodes, eigene Begriffe des Kunden | Anfrage sperren bei Treffer |
| Finanzangaben (FINANCIAL) | IBAN, Kartennummer | entfernen, wird zu `[REDACTED]` |
| Kontaktdaten (CONTACT) | E-Mail, Telefon, Adresse | durch Platzhalter ersetzen |
| Namen (PERSON) | Personenname | durch Platzhalter ersetzen |
| Unklar (UNKNOWN) | nicht einordenbarer Inhalt | sperren, ausser in ausdrücklich freigegebenen Anwendungsfällen mit geringem Risiko |

Regeln dazu:

1. Rangfolge: Sperren vor Entfernen vor Ersetzen vor Durchlassen. Mindestregeln der Plattform kann kein Kunde abschwächen (§03 Policy-Format).
2. Beispiel mit erfundenen Daten: «Bitte schreibe an Demo Person (demo@example.test).» wird zu «Bitte schreibe an [PERSON_1] ([EMAIL_1]).» Die Zuordnung besteht nur während der Anfrage im Arbeitsspeicher. Die Antwort enthält die Platzhalter. Das Gateway setzt die Originale nicht wieder ein (§03 Transformation; DD 5.2).
3. Fällt ein Prüfschritt aus, geht nichts an den Anbieter. Beispiele: Das Modell antwortet nicht, die Richtlinie fehlt, die Sprache ist unbekannt, das Protokoll lässt sich nicht schreiben. Es gibt keine Ausweichroute. Fachlich heisst das «fail closed» (§03 Fail closed; Leitplanken).

## 2. Was gespeichert wird und was nicht

| Gespeichert | Zweck | Frist (Startvorschlag) |
|---|---|---|
| Protokoll je Anfrage: Anfragenummer, Organisation, Kürzel der Person, Zeit, Richtlinienversion, Entscheidung, Anzahl Funde je Klasse, Route, Status, Dauer, Tokens und Kosten | Nachweis, Fehlersuche, Vorfälle | 90 Tage |
| Protokoll der Einstellungen durch Administratoren | Nachvollziehbarkeit | 90 Tage |
| Nutzungszahlen je Tag und Route | Übersicht, Abrechnung | 12 Monate |
| Login-Kennung (nur Herausgeber und Kennnummer aus dem Login-Dienst), Rollen | Zugang | bis zum Austritt |
| API-Schlüssel nur als Anfang und geschützter Prüfwert | Zugang | bis zum Widerruf |
| Sicherungskopien, verschlüsselt | Wiederherstellung | 30 Tage |

Belege: §04 Audit und Fehler, §05 Retention, DD 3.3 und 6.4. Tokens sind die Abrechnungseinheiten der Anbieter.

Nicht gespeichert, Aufbewahrung 0 Tage (Leitplanken; §04 Audit; DD 6.2):

- Prompt, Chat-Verlauf und Antwort
- Zuordnung von Platzhalter zu Original
- gefundene Texte und Prüfsummen von Prompts
- Kopfzeilen der Anfrage und IP-Adresse im Protokoll

Was Sie dazu wissen sollten:

1. Das Protokoll ist nicht anonym. Das Kürzel lässt sich einer Person zuordnen, in kleinen Teams auch ohne Zuordnungstabelle. Auswertungen je Person bietet das Produkt deshalb nicht an (DD 6.2, 6.6; RISK-PRV-04).
2. Ein Protokolleintrag existiert höchstens 120 Tage: 90 Tage Frist plus 30 Tage in Sicherungskopien (DD 6.4).
3. Der Webchat hält den Verlauf nur im Arbeitsspeicher des Browsers. Neu laden löscht ihn (§07 User Journey 2).
4. Dass Python den Arbeitsspeicher physisch überschreibt, ist nicht sichergestellt. Auslagerungsdatei und Absturzabbilder werden abgeschaltet (§02 Schritt 8).
5. Fragt eine Person, die nur im Text vorkam, nach ihren Daten, gibt es im Gateway nichts zu finden (DD 6.5).
6. Die Fristen sind Startvorschläge. Rechtliche Prüfung erforderlich (DD 11, JP-09).

## 3. Was der Anbieter sieht

| Der Anbieter erhält | Der Anbieter erhält nicht |
|---|---|
| den bearbeiteten Text mit Platzhaltern | Originale der ersetzten oder entfernten Angaben |
| gewähltes Modell und Längenbegrenzung | Name oder Kennung der Person, die fragt |
| den Anbieter-Schlüssel (des Kunden oder von LeLu) | IP-Adresse und Kopfzeilen der Kundenanwendung |
| technische Verbindungsdaten des Gateways | gesperrte Anfragen, sie verlassen das Gateway nicht |

Belege: §02 Trust Boundaries, DD 3.4 (Fluss DF-05), TM LP-21. Die rechte Spalte ist eine Annahme aus dem Entwurf. Sie wird mit Test T08 geprüft (DD 3.4 Feststellung e).

Was Sie dazu wissen sollten:

1. Der bearbeitete Text kann eine Person trotzdem erkennbar machen, etwa über Funktion, Ort, Datum oder ein seltenes Ereignis (§02 Trust Boundaries; DD 5.3).
2. Was der Anbieter speichert, wer dort zugreift und ob er Daten zum Trainieren nutzt, regelt der Vertrag mit dem Anbieter. Die Technik des Gateways kann das nicht verhindern. Deshalb braucht jede Anbieter-Route eine Freigabe mit Nachweisen. Ohne Freigabe bleibt sie abgeschaltet (§09 Vor Providerfreigabe; DD 8, PF-01 bis PF-16).
3. Ein Gateway in der Schweiz heisst nicht, dass das Modell in der Schweiz rechnet. Die Region ist eine Angabe des Anbieters und technisch nicht prüfbar (§08 Varianten; DD RISK-PRV-07).
4. Typischerweise ist der Kunde Verantwortlicher, LeLu Auftragsbearbeiter und der Anbieter Unterauftragsbearbeiter. Für jeden Anbieter ist zu klären, ob die Bekanntgabe ins Ausland zulässig ist (§09 Rollen; DD 3.2). Rechtliche Prüfung erforderlich (JP-01, JP-04).
5. Ersetzte Angaben machen einen Text nicht anonym. Nach einem Leitfaden des EDÖB bleiben pseudonymisierte Daten Personendaten (DD 2 und 5.1; Leitplanken). Rechtliche Prüfung erforderlich (JP-07).

## 4. Grenzen und Restrisiken

**Abdeckung: nur API-Verkehr.** Gateway AI schützt nur Anfragen, die über die API durch das Gateway laufen. Die eigenen Apps der Anbieter für Endkunden, also Webseiten und Handy-Apps von ChatGPT, Claude oder Gemini, lassen sich nicht durch das Gateway leiten. Wer dort Text eingibt, ist nicht geschützt. Dafür braucht es eigene Massnahmen auf den Geräten, im Netzwerk oder per interner Weisung (Charter §9; Master v0.2 §01 Nicht-Ziele, §04 Grenzen).

**Die Erkennung ist nicht lückenlos.** Startziel im Test mit erfundenen Texten: mindestens 90 % der Namen und ähnlichen Angaben erkannt, bei AHV, IBAN und Schlüsseln mindestens 99 % (§10 Erkennungsbenchmark). Auch bei erreichtem Ziel kann im Test bis zu jede zehnte Namensangabe durchrutschen. Für echte Texte gibt es keine Zusage. Ein Ergebnis ohne Fund beweist nicht, dass ein Text unbedenklich ist (§03; DD 5.3; TM RISK-SEC-02).

| Nr. | Restrisiko | Was dagegen getan wird | Einschätzung, Beleg |
|---|---|---|---|
| 1 | Text bleibt über den Zusammenhang einer Person zuordenbar | nur Anwendungsfälle mit geringem Risiko, Hinweise an Nutzende | hoch bei kleinen Personenkreisen (RISK-PRV-01) |
| 2 | Sensible Umstände ohne Namen (Gesundheit, Strafverfahren) werden nicht erkannt | Sperre bei Unklarheit, keine solchen Anwendungsfälle im Pilot | hoch (RISK-PRV-03) |
| 3 | Gezielte Umgehung durch Verschleierung oder Umschreibung | Text vereinheitlichen, unlesbare Inhalte sperren | bleibt wesentlich (TM RISK-SEC-13) |
| 4 | Anbieter speichert Daten oder greift aus dem Ausland zu | Vertrag und Freigabe je Route | mittel bis hoch je Anbieter (RISK-PRV-06, -07) |
| 5 | Betreibt LeLu das Gateway als Mietdienst (SaaS), erreicht der Rohtext kurz die Server von LeLu, bevor die Sperre greift | nur Arbeitsspeicher, keine Logs; Alternative: Betrieb beim Kunden | mittel; rechtliche Prüfung erforderlich (RISK-PRV-05, JP-06) |
| 6 | Ein Angreifer übernimmt den Server; Software allein schützt dann nicht | Härtung, Überwachung, Abschaltung | akzeptiert (§02 Trust Boundaries; TM RISK-SEC-22) |
| 7 | Originale bleiben auf dem Gerät der Nutzenden (Bildschirm, Zwischenablage) | kein Speicher im Browser, Warnhinweis | ausserhalb der Produktkontrolle (RISK-PRV-10) |
| 8 | Die Antwort enthält falsche oder neue Personenangaben | Prüfung der Antwort | mittel (RISK-PRV-08) |
| 9 | Fällt die Prüfung aus, steht der Dienst still | so gewollt: Schutz geht vor Verfügbarkeit | TM RISK-SEC-09 |

RISK-PRV-Nummern stehen in DD 5.4. Die Einschätzungen sind fachlich, nicht gemessen.

## 5. Was vor dem Pilot noch offen ist

Stand heute: Kein Punkt der Freigabe-Checkliste ist erfüllt (FC 1). Bis zur Freigabe gelten nur erfundene Daten (Leitplanken).

| Thema | Was fehlt | Beleg |
|---|---|---|
| Rechtliche Prüfung | Rollen, Auslandbekanntgabe je Anbieter, Fristen, Berufsgeheimnis, Haftung für die Erkennungsleistung. Rechtliche Prüfung erforderlich | DD 11 (JP-01 bis JP-19); FC-DS, FC-VT |
| Unabhängiger Angriffstest (Pentest) und Sicherheitsprüfung durch eine externe Stelle | beauftragen und durchführen; nicht ersetzbar | FC-SP-05, FC-SP-07; §04 Grenzen |
| Messung der Erkennung | Testlauf mit erfundenen Texten in DE, EN und FR; Annahme durch den Privacy Owner | FC-DS-07; §10 |
| Freigabe je Anbieter-Route | Vertrag, Region, Aufbewahrung und Trainingsausschluss belegt | FC-VT-04; DD 8 |
| Kundendokumente | Auftragsbearbeitungsvertrag, Anhang mit Schutzmassnahmen, Liste der Unterauftragsbearbeiter, Datenschutzhinweise | FC-VT-01 bis -03, FC-DS-09 |
| Vorprüfung Folgenabschätzung (DSFA-Screening) | je Pilotkunde. Rechtliche Prüfung erforderlich (JP-12) | FC-DS-03 |
| Pilot-Umfang | schriftlich auf Anwendungsfälle mit geringem Risiko begrenzt | FC-DS-08 |
| Betrieb | Notfallkontakte, Vorfallübung, Test der Wiederherstellung | FC-BT-04, -08, -09 |
| Tests | T01 bis T14 und T16 bis T20 bestanden | FC-TS-01 |

**Demo am Abend des 15.12.2026.** Das Demo (Schnitt D1) zeigt die Funktionsweise. Es ersetzt keinen der Punkte oben (FC 1). Dafür gilt (Charter §13; DD RISK-PRV-14):

1. Nur erfundene Daten verwenden. Keine echten Namen, Kundendaten oder Geheimnisse eintippen.
2. Standard ist ein simulierter Anbieter ohne Netzwerk. Echte Anbieter nur mit dem Schlüssel des Kunden und nur mit erfundenen Daten.
3. Ohne lokales Modell erkennt das Demo Namen nur mit einer einfachen, sichtbar gekennzeichneten Regel.
4. Gespeichert werden nur Metadaten. Das Demo ist kein Produktivsystem und zeigt «Demo» und «Erkennung nicht lückenlos» an.

## Offene Punkte

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Juristische Stelle und Pentest-Stelle | (a) jetzt anfragen; (b) erst nach dem Release Candidate | (a), sonst verzögert sich der Pilot (FC 9 Nr. 3) |
| 2 | Zulässige Regionen für Anbieter-Routen im Pilot | (a) nur Schweiz; (b) Schweiz und Staaten mit anerkanntem Datenschutz ohne USA; (c) zusätzlich zertifizierte US-Anbieter | (b); (c) erst nach JP-04 (DD 13 Nr. 2). Ob Routen zu Anthropic, OpenAI und Google im Pilot zulässig sind, hängt von dieser Prüfung ab |
| 3 | Kunden mit Berufsgeheimnis, z. B. Anwaltskanzleien oder Arztpraxen | (a) im Pilot ausschliessen; (b) nur Betrieb beim Kunden mit lokalem Modell | (a) für den Pilot, (b) als späterer Ausbau (DD 13 Nr. 8); rechtliche Prüfung erforderlich (JP-05) |
| 4 | Mindestregeln für Zugangsdaten, Hochrisiko und AHV im MVP | (a) nie lockerbar; (b) lockerbar, wenn zwei berechtigte Personen zustimmen | (a) (DD 13 Nr. 7) |
| 5 | Privacy Owner und Security Owner | Benennung durch den Auftraggeber | vor dem Release Candidate (FC 9 Nr. 4) |

Änderungsvorschläge zur Spezifikation: keine.
