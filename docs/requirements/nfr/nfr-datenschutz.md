# Nichtfunktionale Anforderungen: Datenschutz

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 «Verbindliche Leitplanken», §02 Request Lifecycle, §03 Transformation und Detektion, §04 Audit und Fehler, §05 Retention, §07 User Journey, §09 TOM, §10 T08, T12, T19 und Erkennungsbenchmark; NFR-009 bis NFR-016, PRV-201 bis PRV-208, QA-161 bis QA-166, QA-192 bis QA-195

## 1. Zweck, Abgrenzung und Kennzeichnung

1. Dieses Dokument macht die Datenschutzziele der Spezifikation messbar: kein Inhaltsspeicher, keine Inhalte in Senken, Aufbewahrungsfristen je Datenart und Erkennungsziele. Jede Anforderung hat ein Erfüllungskriterium, ein Messverfahren, einen Zielwert für Pilot und Ausbau und einen Spezifikationsbezug.
2. Grundlage ist `docs/privacy/datenschutz-design.md` (Dateninventar D1 bis D14, Retention-Konzept 6.4, Tests T-PRV-xx). Die Senken und Canary-Klassen stammen aus `docs/quality/teststrategie.md` Abschnitt 7 und `docs/quality/suiten/kanarien-lecktests.md` Abschnitt 5 (SK-01 bis SK-19); sie werden hier referenziert, nicht neu definiert.
3. Die Anforderungen ersetzen NFR-009 bis NFR-016 aus `docs/requirements/anforderungskatalog-teil-b.md` nicht, sondern verfeinern sie (Zuordnung in Abschnitt 7).
4. Nicht Gegenstand: Sicherheitsanforderungen ohne Datenschutzbezug, Verfügbarkeit (siehe `nfr-verfuegbarkeit-und-wiederherstellung.md`), Latenz.
5. **Rechtliche Aussagen** in diesem Dokument sind technischer Entwurf. Fristen sind Startvorschläge der Spezifikation («vertraglich abstimmen», §05). **Rechtliche Prüfung erforderlich** (LEG-01, JP-09 im Datenschutz-Design).
6. Das Dokument behauptet weder vollständige Erkennung noch Rechtskonformität. Erfüllte Anforderungen belegen nur das gemessene Verhalten auf synthetischen Daten, registrierten Senken und eingespeisten Pfaden.

Kennzeichnung der Zielwerte:

| Kürzel | Bedeutung |
|---|---|
| **[S]** | wörtlich aus der Master-Spezifikation v0.2 belegt (Kapitel in der Spalte «Bezug») |
| **[V]** | Vorschlag dieses Dokuments mit Begründung; gilt erst nach Freigabe |
| **[A]** | Annahme, die ein anderes Konzeptdokument bereits getroffen hat (Quelle angegeben) |

## 2. Begriffe

| Begriff | Festlegung in diesem Dokument |
|---|---|
| Inhalt | Rohprompt, Verlauf, Antwort, Treffertext, Platzhalter-Zuordnung, Modellresultat des Klassifizierers (Datenarten D1, D2 im Datenschutz-Design) |
| Inhaltsabgeleitete Kennung | jeder Hash, Digest oder Fingerabdruck eines Inhalts oder Treffers (§03 Transformation, §04 Audit: «Keine … Prompt-Hashes») |
| Senke | Ort, an dem Daten über das Request-Ende hinaus verbleiben können; abschliessend registriert als SK-01 bis SK-19 |
| Canary-Leak | Fund eines Canary-Werts der Klassen S, N, O, H, K oder M ausserhalb seiner registrierten Fundorte (Teststrategie Abschnitt 7; Kanarien-Suite Abschnitt 8 Regel 2) |
| Gültiger Canary-Lauf | Lauf, in dem die Kontrollprobe in jeder Senke der Stufe gefunden wurde und keine Senke 0 durchsuchte Bytes hat, ausser «leer erwartet» (QA-163, Kanarien-Suite Abschnitt 8 Regeln 3 und 5) |
| Fristablauf | Zeitpunkt `created_at` bzw. `day` plus konfigurierte Frist der Datenart |
| Löschnachweis | inhaltsfreies Protokoll eines Löschlaufs: Lauf-ID, Datenart, Mandant, Zeitraum, Anzahl gelöschter Zeilen, Ergebnis (PRV-206) |
| Schutz-Recall | Anteil der Gold-Entitäten, deren jede Position von einem Treffer mit mindestens so strenger Aktion überdeckt ist (Teststrategie Abschnitt 10.2) |

## 3. Anforderungen

Spaltenlegende: **Kriterium** = messbares Erfüllungskriterium; **MV** = Messverfahren gemäss Abschnitt 4.

### 3.1 Kein Inhaltsspeicher, keine Inhalte in Senken

| ID | Anforderung | Kriterium | MV | Zielwert Pilot | Zielwert Ausbau | Bezug |
|---|---|---|---|---|---|---|
| NFR-DSG-01 | Inhalte dürfen nicht persistiert werden; Aufbewahrung 0 Tage, flüchtig. | Anzahl Funde von S-, N-, O-, H- und M-Werten in den persistenten Senken SK-04, SK-05, SK-08, SK-09, SK-10, SK-17 nach einem gültigen Canary-Lauf | MV-C | 0 Tage; 0 Funde [S] | 0 Tage; 0 Funde [S] | Leitplanken; §05 Retention «0 Tage, flüchtig»; §10 T08 |
| NFR-DSG-02 | Logs, Traces, Metriken, Fehlerantworten, Alarme und Supportwerkzeuge dürfen keine Inhalte enthalten. | Funde von S-, N-, O-, H- und M-Werten in SK-01, SK-02, SK-03 (Fehlerantworten), SK-06, SK-07, SK-11, SK-12, SK-19 | MV-C | 0 [S] | 0 [S] | Leitplanken «keine Rohtexte in Logs, Traces, Fehlern, Analytics, Caches oder Supporttools»; §04 Audit |
| NFR-DSG-03 | Keine Treffertexte und keine inhaltsabgeleiteten Kennungen in Audit, Datenbank, Logs, Traces und Caches. | (a) Funde von SHA-256-, SHA-1- und MD5-Werten jedes Canary-Werts und jedes vollständigen Nachrichtentexts in allen Senken; (b) Felder im Audit- und Admin-Ereignis, die nicht im Feldkatalog stehen | MV-C; T-PRV-01 | (a) 0; (b) 0 [S] | wie Pilot [S] | §03 Transformation «Keine Hashes von Namen/AHV»; §04 Audit «Keine Treffertexte, Prompt-Hashes» |
| NFR-DSG-04 | Der Webchat darf Inhalte nicht im Browser-Speicher ablegen; Neuladen löscht den Verlauf. | Funde in SK-13 (`localStorage`, `sessionStorage`, IndexedDB, Cache Storage, Cookies, Service Worker, URL, Verlauf) nach Senden, Neuladen, Zurück-Navigation und Abmeldung; sichtbarer Verlauf nach Neuladen | MV-C (L6) | 0 Funde; Verlauf leer [S]; Umfang der Speicherorte über `localStorage` und IndexedDB hinaus [A] Kanarien-Suite SK-13 | wie Pilot | §07 User Journey 2; §10 T08 «browser storage» |
| NFR-DSG-05 | Der Fake Provider darf nur erlaubten transformierten Inhalt erhalten. | In SK-14: Anzahl angekommener Werte der Klassen S, H, K-G, M; Klasse N kommt in den dafür vorgesehenen Fällen an (Lebendnachweis) | MV-C | 0; N-Lebendnachweis in 100 % der vorgesehenen Fälle [S] für 0, [A] Kanarien-Suite für N | wie Pilot | §10 T08 «Fake Provider empfängt nur erlaubten transformierten Inhalt» |
| NFR-DSG-06 | Inferenzserver, Container, Modellverwaltung und Observability dürfen keine Inhalte persistieren und keinen externen Egress erzeugen. | Funde in SK-16, SK-17, SK-18; Einträge im Protokoll der Egress-Senke SK-15 | MV-C (reale Runtime) | 0 und 0 [S] | wie Pilot [S] | §08 Local AI Deployment; §10 T19 |
| NFR-DSG-07 | Eine Erfüllung von NFR-DSG-01 bis -06 zählt nur aus einem gültigen Lauf. | Anteil der Senken der Stufe mit gefundener Kontrollprobe; Ergebnis des Vollständigkeits-Metatests (QA-164) | MV-C Schritt 4 | 100 %; Metatest grün [V] | 100 % inkl. SK-19 der Zielumgebung [V] | §10 «null Canary-Leaks»; Begründung: ohne Kontrollprobe ist «0 Funde» nicht von «nicht gesucht» unterscheidbar |
| NFR-DSG-08 | Canary-Läufe müssen alle Verkehrspfade abdecken. | Anteil abgedeckter Pfade aus der Liste in MV-C Schritt 3 | MV-C | 100 % der Pfade für SK-01 bis SK-15 [V] | 100 % zusätzlich für SK-16 bis SK-19 [V] | Leitplanken nennen «Fehler»; §03 Fail closed; Begründung: Leaks entstehen typischerweise in Fehler- und Absturzpfaden (Teststrategie Abschnitt 7) |
| NFR-DSG-09 | Der Kontrollwert der Klasse K (Gateway-API-Key) darf nur als Präfix und HMAC-Digest persistiert werden. | Vollständiger Key in SK-01, SK-02 und SK-04 bis SK-14 (in SK-04, SK-05, SK-10 nur das Präfix zulässig); Key ausserhalb der einmaligen Erstellungsantwort in SK-03 (Kanarien-Suite CL-06) | MV-C | 0 [S] | 0 [S] | §04 Auth «nur Präfix und HMAC-Digest persistieren», «einmal anzeigen» |

### 3.2 Aufbewahrung je Datenart

Alle Fristen in dieser Tabelle sind Startvorschläge der Spezifikation («vertraglich abstimmen», §05) und je Mandant innerhalb von Plattformgrenzen konfigurierbar (PRV-205). Rechnungsdaten («separat nach gesetzlichen Pflichten», §05) liegen ausserhalb des Produkts und sind nicht Gegenstand. Rechtliche Prüfung erforderlich.

| ID | Anforderung | Kriterium | MV | Zielwert Pilot | Zielwert Ausbau | Bezug |
|---|---|---|---|---|---|---|
| NFR-DSG-10 | Request- und Admin-Audit (`request_events`, `admin_events`) werden nach Fristablauf gelöscht. | Zeilen mit `created_at` < Messzeitpunkt − Frist − Toleranz; Toleranz = Löschintervall | MV-R1, MV-R2 | Frist 90 Tage [S]; 0 Zeilen; Löschintervall ≤ 1 Tag [V] | Frist nach Vertrag; je Mandant bis mindestens 365 Tage verlängerbar [A] Datenschutz-Design 6.4 (rechtliche Prüfung erforderlich) | §05 Retention «Request-/Admin-Audit: 90 Tage, konfigurierbar nach Zweck» |
| NFR-DSG-11 | Nutzungsaggregate (`usage_daily`) werden nach Fristablauf gelöscht. | Zeilen mit `day` < Messzeitpunkt − Frist − Toleranz | MV-R1, MV-R2 | Frist 12 Monate [S]; 0 Zeilen; Löschintervall ≤ 1 Tag [V] | Frist nach Vertrag | §05 Retention «Usage-Aggregate: 12 Monate» |
| NFR-DSG-12 | Backups werden nach 30 Tagen rotiert und sind verschlüsselt. | (a) Sicherungen im Inventar mit Alter > 30 Tage + Rotationsintervall; (b) Sicherungen ohne Verschlüsselungsnachweis (Schlüssel-ID im Inventar, Öffnen ohne Schlüssel scheitert) | MV-R3 | (a) 0 [S für 30 Tage]; Rotationsintervall ≤ 1 Tag [V]; (b) 0 [S] | wie Pilot; Frist nach Vertrag | §05 Retention «Backups: 30 Tage, verschlüsselt» |
| NFR-DSG-13 | Ein Restore wendet alle Löschaufträge erneut an, bevor der Dienst öffnet. | Zeilen gelöschter Mandanten und entkoppelter Identitäten in der wiederhergestellten Datenbank zum Zeitpunkt der Freigabe; Freigabe bei fehlendem Löschjournal | MV-R4 | 0 Zeilen [S]; Freigabe wird verweigert [V] | wie Pilot | §05 Retention «restore mit erneuter Anwendung von Löschaufträgen»; §10 T12; Verweigerung der Freigabe nicht in der Spec, sondern Änderungsvorschlag Ä4 (fail closed) |
| NFR-DSG-14 | Jeder Löschlauf erzeugt einen inhaltsfreien Löschnachweis; ein ausgefallener Lauf wird bemerkt. | Anteil Läufe mit Nachweis; Zeit bis Alarm bei fehlendem Lauf; Canary-Funde im Nachweis | MV-R1 | 100 %; Alarm spätestens nach 2 ausgebliebenen Läufen; 0 Funde [V] | wie Pilot [V] | §05 Retention «Bestätigung dokumentieren»; PRV-206; Begründung: ohne Alarm würde ein stiller Ausfall die Frist unbemerkt verlängern |
| NFR-DSG-15 | Offboarding: Zugang wird sofort widerrufen; Löschung gemäss Vertrag und Legal Holds; Bestätigung dokumentiert. | Erster Request nach bestätigtem Widerruf; Zeilen des Mandanten nach Abschluss des Deletion Jobs; Bestätigung mit Job-ID, Scope, Zeitpunkten, Zeilenzahlen | MV-R4 (T12 Ü2) | Abweisung mit 401 ab dem ersten Request nach Widerruf [V für die Operationalisierung von «sofort»]; 0 Zeilen; Bestätigung vorhanden [S] | wie Pilot | §05 Retention «Widerruf von Zugang sofort», «Bestätigung dokumentieren»; Tabelle `deletion_jobs` |
| NFR-DSG-16 | Löschung darf keine Daten anderer Mandanten berühren. | Zeilen-Fingerabdruck (Zeilenzahl, Prüfsumme der Primärschlüssel) der Nachbarmandanten vor und nach dem Löschlauf | MV-R1, MV-R4 | identisch [S für «kein Datenverlust»; Fingerabdruck als Messgrösse V] | identisch | §05 Tenant Enforcement «Retention ohne tenantübergreifenden Datenverlust» |
| NFR-DSG-17 | Die maximale Lebensdauer einer Zeile inklusive Backup wird ausgewiesen und eingehalten. | Ältestes Vorkommen einer Auditzeile bzw. Usage-Zeile über Datenbank und alle Sicherungen | MV-R2, MV-R3 | Audit ≤ 120 Tage; Usage ≤ 12 Monate + 30 Tage [V], jeweils plus Toleranzen aus NFR-DSG-10 bis -12 | aus den vertraglichen Fristen berechnet [V] | Berechnung aus §05 (90 + 30, 12 Monate + 30 Tage), Datenschutz-Design 6.4; Begründung: Kundendokument KD-05 braucht die Summe, nicht den Einzelwert |
| NFR-DSG-18 | Der Audit-Export im getrennten Speicher folgt der Auditfrist. | Exportobjekte mit Alter > Auditfrist + Toleranz | MV-R2 | wie NFR-DSG-10 [A] Datenschutz-Design 6.4 | nach Vertrag | §04 Audit Tampering «Export in getrennten kontrollierten Speicher»; Frist in der Spec nicht geregelt (GAP-PRV-04) |

### 3.3 Erkennungsziele und Messung am Fake Provider

Kategoriengruppen gemäss Teststrategie Abschnitt 10.1 [A]: Gruppe A (AHV, IBAN, Secrets mit bekanntem Präfix), Gruppe C (Personenname, Adresse). Die Spezifikation zählt die Kategorien nicht auf (GAP-QA-02).

| ID | Anforderung | Kriterium | MV | Zielwert Pilot | Zielwert Ausbau | Bezug |
|---|---|---|---|---|---|---|
| NFR-DSG-19 | Recall für standardformatierte AHV-Nummern im definierten Holdout. | Schutz-Recall je Sprache mit 95-%-Wilson-Intervall | MV-E | Punktwert ≥ 99 % [S]; ≥ 100 Treffer je Kategorie über den gesamten Holdout [S], Vorschlag ≥ 381 je Sprache und untere Wilson-Grenze ≥ 99 % [V] | wie Pilot, zusätzlich IT [V] | §10 Erkennungsbenchmark; §03 Modellvergleich (IT als Ausbauvalidierung) |
| NFR-DSG-20 | Recall für standardformatierte IBAN im definierten Holdout. | wie NFR-DSG-19 | MV-E | wie NFR-DSG-19 | wie NFR-DSG-19 | §10 Erkennungsbenchmark |
| NFR-DSG-21 | Recall für standardformatierte Secrets im definierten Holdout. | wie NFR-DSG-19, je Secret-Format des Regelkatalogs | MV-E | wie NFR-DSG-19 | wie NFR-DSG-19 | §10 Erkennungsbenchmark |
| NFR-DSG-22 | Recall für unterstützte NER-Kategorien. | Schutz-Recall je Kategorie und Sprache mit Wilson-Intervall | MV-E | Punktwert ≥ 90 % [S]; untere Wilson-Grenze ≥ 85 % und Holdout ≥ 200 Gold-Entitäten je Kategorie und Sprache [V] | wie Pilot, zusätzlich IT [V] | §10 Erkennungsbenchmark |
| NFR-DSG-23 | Precision für unterstützte NER-Kategorien. | Precision je Kategorie und Sprache mit Wilson-Intervall; Nenner = gemeldete Treffer | MV-E | Punktwert ≥ 85 % [S]; untere Wilson-Grenze ≥ 80 % und ≥ 250 gemeldete Treffer je Kategorie und Sprache [V] (bei genau 85 % erst ab 246 Treffern erreichbar, Abschnitt 4) | wie Pilot, zusätzlich IT [V] | §10 Erkennungsbenchmark |
| NFR-DSG-24 | Null ungeprüfte Egress-Pfade und null Canary-Leaks in den deterministischen Sicherheitsfixtures. | Anzahl Funde gemäss NFR-DSG-01 bis -06 und Anzahl Provideraufrufe ohne vorherige Policy-Prüfung in den Fixtures (T03, T07, T08, T19) | MV-C | 0 und 0 [S] | 0 und 0 [S] | §10 Erkennungsbenchmark; NFR-014, NFR-015 |
| NFR-DSG-25 | Die End-to-end-Leak-Rate am Fake Provider wird je Kategorie und Sprache gemessen und ausgewiesen. | Leak-Rate (Definition MV-E Schritt 5) mit oberer einseitiger 95-%-Grenze | MV-E | ausgewiesen [S]; Gruppe A: 0 vollständige Leaks im Standardformat [V] | wie Pilot [V] | §10 «zusätzlich end-to-end Leak-Rate am Fake Provider»; Begründung [V]: Gruppe A ist regelbasiert, ein Leak ist ein Fehler, keine Streuung |
| NFR-DSG-26 | Calibration und Holdout sind getrennt; der Holdout ist eingefroren und versioniert. | Hash des Holdouts im Bericht; Anzahl Abstimmungen von Prompt, Regeln oder Schwellen am Holdout | MV-E Schritt 1 | Hash vorhanden; 0 [S für die Trennung] | wie Pilot | §10 Testdaten «Halte Calibration und Holdout getrennt»; QA-192 bis QA-194 |
| NFR-DSG-27 | Der Benchmarkbericht enthält Konfidenzintervalle, Fehlerbeispiele und Grenzen, getrennt nach False Negatives und False Positives. | Vollständigkeit des Berichts gegen Checkliste MV-E Schritt 6 | MV-E | 100 % der Punkte [S] | 100 % [S] | §10 «Konfidenzintervalle, Fehlerbeispiele und Grenzen dokumentieren» |
| NFR-DSG-28 | Bei Nichterfüllung wird die Kategorie oder Route eingeschränkt, nicht die Schwelle gelockert. | Anzahl Policy-Versionen nach einem nicht bestandenen Holdout-Lauf, die die Konfidenzschwelle der betroffenen Kategorie anheben (weniger Treffer) oder eine Aktion abschwächen; Änderungen von Zielwert oder Entscheidungsregel nach dem Lauf | Abschnitt 6; Policy-Versionsvergleich | 0 [S] | 0 [S] | §10 «Nichterfüllung → Kategorie/Route einschränken, nicht einfach Schwellen lockern»; §03 Modellvergleich |

### 3.4 Aussagen über das Produkt

| ID | Anforderung | Kriterium | MV | Zielwert Pilot | Zielwert Ausbau | Bezug |
|---|---|---|---|---|---|---|
| NFR-DSG-29 | UI-Texte, Dokumentation und Website enthalten keine Aussage zu vollständiger Erkennung, Anonymität, Zertifizierung oder Rechtskonformität. | Treffer der automatischen Textprüfung gegen die Liste unzulässiger Aussagen (Datenschutz-Design 5.5) ausserhalb gekennzeichneter Negativbeispiele | T-PRV-11 | 0 [S] | 0 [S] | Leitplanken; §07 UX Acceptance; §12 Definition of Done |
| NFR-DSG-30 | Die Oberfläche weist die Grenzen sichtbar aus. | Hinweis «Erkennung nicht lückenlos» und Hinweis auf Originale auf dem Endgerät in Webchat und Vorschau vorhanden | E2E-Test | vorhanden [S für den Endgeräte-Hinweis, §07]; Wortlaut [V] | vorhanden | §07 User Journey 2; Leitplanken |

## 4. Messverfahren

### MV-C Canary-Lauf (NFR-DSG-01 bis -09, -24)

1. Register erzeugen: Canary-Werte der Klassen S, N, O, H, K, M mit Nonce je Lauf (QA-161). Klasse-S-Werte synthetisch, Prüfziffern nachgerechnet, E-Mail nur unter reservierten Domains; Secrets nur als `text_parts`.
2. Baseline: alle Senken vor dem Verkehr durchsuchen; Fund → Lauf ungültig.
3. Verkehr über alle Pfade: Erfolg, Sperre durch Policy, 400, 413, 429, Classifier-Fehler und -Timeout, Provider-Fehler und -Timeout, Output-Sperre, Audit-Abschlussfehler, Vorschau, Control-Plane-Mutationen mit Canary in Namensfeldern, Absturzpfade CL-20 bis CL-25; für SK-15 bis SK-18 zusätzlich die Inferenzserver-Fälle CL-30 bis CL-35 (T19).
4. Kontrollprobe in jede Senke schreiben (PK-2); fehlt ein Kontrollwert im Bericht → Lauf ungültig.
5. Sammeln und suchen in allen Formen der Kanarien-Suite Abschnitt 4.1 (F1 bis F8: Klartext, UTF-16, URL-, JSON-, Base64-, Hex-Form, Ziffernsicht) sowie SHA-256, SHA-1, MD5 der Werte und vollständigen Texte.
6. Ergebnis: Bericht Senke × Pfad × Klasse × Canary-ID ohne Werte. Jeder Fund blockiert Merge bzw. Release; kein Wiederholungslauf (QA-165).
7. Grenze: Schlüsselabhängige Digests (HMAC mit unbekanntem Schlüssel) sind durch Suche nicht auffindbar. NFR-DSG-03 (b) deckt das über den Feldkatalog ab, nicht über den Scanner.

**Vollständige Senkenliste gemäss T08 und T19:**

| Begriff in §10 | Senken | Test |
|---|---|---|
| Logs | SK-01 Anwendungslog, SK-02 Zugriffs- und Proxy-Log | T08 |
| traces | SK-06 Traces; zusätzlich SK-07 Metriken (Änderungsvorschlag Ä1) | T08 |
| Redis | SK-08 Zählerdienst (Änderungsvorschlag Ä1) | T08 |
| DB | SK-04 PostgreSQL logisch, SK-05 PostgreSQL physisch inkl. WAL | T08 |
| backups | SK-10 Sicherungen | T08 |
| crash path | SK-11 Absturzpfad, SK-09 Container-Dateisysteme und Volumes | T08 |
| browser storage | SK-13 Browser-Speicher | T08 |
| Fake Provider | SK-14 angekommene Anfragen | T08 |
| (Leitplanke «Fehler») | SK-03 Antwort an den Client, SK-12 Alarminhalte (Änderungsvorschlag Ä1) | T08 |
| Netzwerk-Canaries | SK-15 Egress-Senke | T08, T19 |
| Inferenzserver, Container, Modellverwaltung | SK-16 Logs, SK-17 Dateisystem, Modellverzeichnis, Cache- und Verlaufsdateien | T19 |
| Observability | SK-18 Metriken und Traces der Inferenz, SK-19 Observability-Backend und Supportwerkzeuge der Zielumgebung | T19, T08 |

Ausserhalb des Nachweises: Arbeitsspeicher und Auslagerung (§02 Lifecycle 8: keine Garantie für RAM-Zeroing). Swap und Core-Dumps werden per Konfigurationstest geprüft (T-SEC-10, T-SEC-24).

### MV-R Aufbewahrung (NFR-DSG-10 bis -18)

| Schritt | Verfahren | Nachweis | Stufe |
|---|---|---|---|
| MV-R1 Löschjob-Nachweis | Testdatenbank mit künstlich gealterten Zeilen je Datenart und zwei Mandanten; injizierbare Uhr (QA-Seam «Uhr»). Löschlauf ausführen. Zeilenzählung vor und nach dem Lauf; Fingerabdruck des Nachbarmandanten. Ausfall des Laufs simulieren, Alarm prüfen | Löschnachweis je Lauf; Zeilenzählung; Alarmeintrag in der Alarm-Senke | L4 im PR ab Einführung der Löschläufe (T-PRV-05) |
| MV-R2 Stichprobe nach Fristablauf | Im Pilotbetrieb monatlich: Abfrage über die Maintenance-Rolle, Anzahl Zeilen je Datenart und Mandant mit Alter > Frist + Toleranz; ältestes `created_at` bzw. `day` je Tabelle; dasselbe für den Audit-Export-Speicher. Ergebnis ohne Inhalte, nur Zahlen | Monatsprotokoll mit Abfragezeitpunkt, Frist, Zählwert | Pilot, monatlich [V] |
| MV-R3 Backup-Inventar | Inventar aller Sicherungen mit Erstellungsdatum und Schlüssel-ID; Abgleich gegen Speicherort; ein Öffnungsversuch ohne Schlüssel je Quartal | Inventarauszug; Protokoll des Öffnungsversuchs | Pilot, monatlich; Öffnungsversuch quartalsweise [V] |
| MV-R4 Restore mit erneut angewandten Löschaufträgen | T12 Übung 2: Mandant löschen, älteres Backup in leere Umgebung zurückspielen, Löschaufträge aus dem Löschjournal anwenden, vor Freigabe Zeilenzählung; Negativfall ohne Löschjournal (T12 N4) | T12-Protokoll: Anzahl angewandter Aufträge, Zeilenzählung 0, Fingerabdruck der Nachbarmandanten | L8 vor Release Candidate; danach je Restore-Übung |

Toleranzregel [V]: Das Kriterium «0 Zeilen» gilt nach Frist plus einem Löschintervall. Begründung: Ein täglicher Lauf lässt eine Zeile bis zu einem Tag über die Frist bestehen; eine strengere Toleranz würde einen kontinuierlichen Löschdienst verlangen, den die Spezifikation nicht vorsieht.

### MV-E Erkennungsbenchmark am Fake Provider (NFR-DSG-19 bis -27)

1. **Daten:** Synthetischer Holdout, eingefroren, SHA-256 im Bericht; mindestens 300 annotierte Texte je DE, EN, FR [S]; Calibration getrennt (QA-192, QA-193). Wird ein Holdout-Fehler zur Abstimmung genutzt, ist der Holdout verbraucht (QA-194).
2. **Aufbau:** Gesamter Pfad Gateway → Fake Provider mit Standard-Policy §03; Schwellen, Modell-, Prompt-, Schema- und Regelversion vor dem Lauf fixiert und im Bericht gepinnt.
3. **Zuordnung:** Schutz-Recall für das Gate; strenge Zuordnung (Start, Ende, Typ exakt) zusätzlich im Bericht (Teststrategie 10.2) [A].
4. **Recall und Precision:** je Kategorie und Sprache, False Negatives und False Positives getrennt [S]; 95-%-Wilson-Intervall [A] Teststrategie 10.2.
5. **Leak-Rate:** Anteil der Holdout-Texte, bei denen ein Gold-Wert mit erwarteter Aktion ungleich ALLOW in der Payload am Fake Provider steht; vollständiger Wert und Teil-Leak getrennt; Nenner doppelt ausgewiesen (alle Texte, weitergeleitete Texte) [A] Teststrategie 10.2. Zusätzlich Sperr- und Fehlsperrquote, damit eine tiefe Leak-Rate nicht durch pauschales Sperren entsteht.
6. **Berichtscheckliste (NFR-DSG-27):** Pins und Holdout-Hash; Kennzahlen mit Intervallen je Kategorie und Sprache; Fehlerbeispiele als synthetische Texte ausserhalb des öffentlichen Repositorys (QA-195); Fehler je Trägervorlage; Grenzen (semantische Hochrisikodaten nur berichtend, keine Aussage über reale Texte); Entscheid gemäss Abschnitt 6.

Statistische Begründung der Vorschläge (nachgerechnet mit `python3`, Wilson-Formel, z = 1.96):

| Fall | 95-%-Wilson-Intervall |
|---|---|
| 381 von 381 erkannt | 99.00 % bis 100 % |
| 380 von 381 erkannt | 98.53 % bis 99.95 % |
| 100 von 100 erkannt (Spec-Minimum) | 96.30 % bis 100 % |
| 99 von 100 erkannt | 94.55 % bis 99.82 % |
| 180 von 200 erkannt (Recall 90 %) | 85.06 % bis 93.43 % |
| 170 von 200 korrekt (Precision 85 %) | 79.39 % bis 89.29 % (verfehlt die Grenze 80 %) |
| Precision genau 85 %, n = 246 | untere Grenze 80.00 % |

Folgerung: Mit 100 Treffern ist ein Recall von 99 % nur als Punktschätzung belegbar. Für eine untere Grenze von 99 % braucht es mindestens 381 Instanzen ohne Fehler je Kategorie und Sprache. Für Precision 85 % mit unterer Grenze 80 % reichen 200 Treffer nicht; nötig sind mindestens 246, daher der Vorschlag 250 in NFR-DSG-23. Null Leaks in 900 weitergeleiteten Texten ergeben eine obere einseitige 95-%-Grenze von rund 0.33 % (1 − 0.05^(1/900)).

## 5. Geltung im Demo-Schnitt D1

Charter Abschnitt 13: ein Prozess, SQLite, keine Backups und Retention-Jobs, keine Goldset-Messung mit Freigabeschwelle im Demo. Die SQLite-Datei samt `-wal`, `-shm` und `-journal` gilt als SK-04/SK-05 (Kanarien-Suite Abschnitt 12).

| Anforderung | Im Demo D1 |
|---|---|
| NFR-DSG-01 bis -05, -07, -09 | anwendbar für die vorhandenen Senken (Kanarien-Suite Abschnitt 12); fehlende Senken als «nicht vorhanden in D1» ausweisen, nicht als «kein Fund» |
| NFR-DSG-06 | anwendbar nur bei zugeschaltetem lokalem Klassifizierer |
| NFR-DSG-08 | Pflichtfälle der Kanarien-Suite Abschnitt 12 Regel 1 |
| NFR-DSG-10 bis -18 | nicht anwendbar; keine Retention-Jobs, keine Backups |
| NFR-DSG-19 bis -28 | nicht anwendbar; Demo ist kein Nachweis der Erkennungsziele |
| NFR-DSG-29, -30 | anwendbar; Hinweise «Demo» und «Erkennung nicht lückenlos» sichtbar |

## 6. Folge bei Nichterfüllung

| Befund | Folge | Nicht zulässig |
|---|---|---|
| Canary-Leak in einer Senke (NFR-DSG-01 bis -06) | Merge bzw. Release blockiert; Ursache beheben; neuer gültiger Lauf | Senke aus der Registrierung nehmen, Fund als Ausnahme eintragen ohne Review |
| Lauf ungültig (NFR-DSG-07) | Lauf zählt nicht; Kollektor oder Kontrollschreiber reparieren | «0 Funde» aus ungültigem Lauf berichten |
| Löschnachweis fehlt oder Restzeilen nach Frist (NFR-DSG-10 bis -14) | Alarm; Löschlauf nachholen; Vorfall prüfen (Datenschutz-Design Abschnitt 10) | Frist rückwirkend verlängern |
| Restore ohne Löschjournal (NFR-DSG-13) | Freigabe verweigert, Dienst bleibt geschlossen | Freigabe mit Nachlöschung «später» |
| Gruppe A verfehlt (NFR-DSG-19 bis -21) | Fehler einzeln analysieren und Regel korrigieren; neue Holdout-Version; bis dahin externe Route für Texte dieser Kategorie sperren | Konfidenzschwelle anheben oder Zielwert senken; Holdout nach Abstimmung weiterverwenden |
| NER-Ziel verfehlt (NFR-DSG-22, -23) | Kategorie für die externe Route auf BLOCK setzen bzw. Sprache aus `supported_languages` entfernen, Route nur lokal oder engere Low-Risk-Workflows (Teststrategie 10.5); Modellwechsel nur nach T20 | Konfidenzschwelle anheben; Zielwert senken; Aktion abschwächen (§10, §03 Modellvergleich) |
| Leak-Rate Gruppe A > 0 (NFR-DSG-25) | wie Gruppe A verfehlt | – |

## 7. Zuordnung zu bestehenden Anforderungen

| Bestehende ID | Verfeinert durch | Bemerkung |
|---|---|---|
| NFR-009, NFR-010, NFR-011 | NFR-DSG-19, -20, -21 | ergänzt Holdout-Grösse, Intervall und Folge |
| NFR-012, NFR-013 | NFR-DSG-22, -23 | ergänzt Aggregation «je Kategorie und Sprache» |
| NFR-014, NFR-015 | NFR-DSG-24 mit NFR-DSG-01 bis -08 | Senkenliste und Gültigkeit des Laufs |
| NFR-016 | NFR-DSG-25 | Definition übernommen aus Teststrategie 10.2; Vorschlag: ersetzt die Annahme in M-09 (doppelter Nenner statt nur weitergeleiteter Texte) |
| PRV-201, PRV-205, PRV-206, PRV-208 | NFR-DSG-03, -10 bis -14 | Messverfahren MV-R |
| QA-161 bis QA-166 | NFR-DSG-01 bis -09 | Zielwerte und Gültigkeitsregel |

## 8. Änderungsvorschläge und Widersprüche

| Nr. | Gegenstand | Vorschlag | Begründung |
|---|---|---|---|
| Ä1 | §10 T08 Senkenliste | «Redis» durch «Zählerdienst» ersetzen; Antwort an den Client, Metriken, Proxy-Logs, physische DB-Dateien und Alarminhalte ergänzen | übernommen aus Kanarien-Suite Abschnitt 11, Änderungsvorschlag 1; Leitplanke nennt «Fehler», die Testmatrix nicht |
| Ä2 | §05 `tenants.retention_days` | Fristen je Datenart statt eines Felds | GAP-A27, PRV-205; NFR-DSG-10 bis -12 brauchen getrennte Fristen |
| Ä3 | §05 Restore | Restore wendet neben Löschaufträgen auch Schlüsselwiderrufe erneut an | T12 Änderungsvorschlag Ä2; sonst sind widerrufene Keys nach Restore gültig (§04 «sofortiger Widerruf») |
| Ä4 | §05 Restore | Nach einem Restore bleibt der Dienst gesperrt, bis die Löschaufträge angewandt sind; ohne Löschjournal keine Freigabe | übernommen aus T12 Änderungsvorschlag Ä1 (Negativfall N4); die Spec regelt den Fall nicht; Leitplanke fail closed |
| W1 | Mindestumfang für 99 % Recall | Anforderungskatalog Teil B nennt 299 (einseitig, Clopper-Pearson), Teststrategie 381 (zweiseitig, Wilson) | Dieses Dokument folgt der Teststrategie; Entscheid E-QA-01 vereinheitlichen |
| W2 | Spec «mindestens 100 Treffer pro kritischer strukturierter Kategorie über den gesamten Holdout» gegen Vorschlag «≥ 381 je Kategorie und Sprache» | kein Widerspruch, sondern strengerer Vorschlag | erst damit ist das 99-%-Ziel statistisch belegbar (Abschnitt 4) |

## 9. Auswirkungen auf das Backlog

- QA-01 (Benchmark-Harness): Wilson-Intervalle, Schutz-Recall, Leak-Rate mit doppeltem Nenner, Berichtscheckliste MV-E.
- AUD-01 (Audit, Retention): Löschläufe je Datenart, Löschnachweis, Alarm bei ausgebliebenem Lauf, Löschjournal ausserhalb der Datenbank.
- OPS-01 (Restore, Runbooks): MV-R3 Backup-Inventar, MV-R4 als Teil des Restore-Runbooks.
- PRIV-02 und UI-01: Canary-Suite nach MV-C als PR-Gate; Browser-Senke ab Sprint S4.
- POL-01: Policy-Versionsvergleich, der gelockerte Konfidenzschwellen und abgeschwächte Aktionen nach nicht bestandenem Holdout-Lauf sichtbar macht (NFR-DSG-28).

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-DSG-1 | Entscheidungsregel für das Gate (E-QA-01): Punktwert oder untere Intervallgrenze | (a) Punktwert gemäss Spec; (b) untere Wilson-Grenze für Gruppe A, Punktwert plus Abstand ≤ 5 Prozentpunkte für NER | (b), vor dem ersten Holdout-Lauf schriftlich fixieren |
| OP-DSG-2 | Fristen für Audit-Export und technische Zugriffsprotokolle fehlen in der Spec (GAP-PRV-04, GAP-PRV-06) | (a) wie Audit; (b) 30 Tage für Zugriffsprotokolle gemäss Datenschutz-Design 6.4 | (a) für Export, (b) für Zugriffsprotokolle; rechtliche Prüfung erforderlich |
| OP-DSG-3 | Verlängerung der Auditfrist auf mindestens 365 Tage, falls Art. 4 DSV einschlägig | (a) Plattformgrenze 365 Tage; (b) keine Verlängerung im MVP | (a) als konfigurierbare Obergrenze; rechtliche Prüfung erforderlich (JP-09) |
| OP-DSG-4 | Löschintervall und Stichprobenrhythmus (NFR-DSG-10, -11, MV-R2) | täglich / monatlich gemäss Vorschlag oder strenger | Vorschlag übernehmen, nach Pilot überprüfen |
| OP-DSG-5 | Liste der unterstützten NER-Kategorien und Secret-Formate (GAP-QA-02) | Taxonomie-Entscheid abwarten | Gruppen A und C gemäss Teststrategie 10.1 als Arbeitsstand |
