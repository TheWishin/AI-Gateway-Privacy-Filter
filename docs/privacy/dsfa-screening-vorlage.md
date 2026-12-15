# DSFA-Screening-Vorlage Gateway AI

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Privacy Engineer · Bezug: Master-Spezifikation v0.2

> **Wichtiger Hinweis.** Diese Vorlage ist ein **technischer Entwurf** und ein Arbeitsinstrument. Sie ist **keine Rechtsberatung**, **keine Zertifizierung** und ersetzt weder die Beurteilung durch den Verantwortlichen noch eine juristische Prüfung. Vor dem Pilot ist die Vorlage juristisch zu prüfen (Ticket LEG-01, Prüfpunkt JP-12 im Datenschutz-Design). Vorbelegte Produktangaben beschreiben den **geplanten** Stand; nichts davon ist implementiert oder gemessen. Ausgefüllte Exemplare enthalten Kundenangaben und gehören **nicht** in das öffentliche Repository.

## 1. Zweck und Anwendung

Master v0.2 §09 verlangt eine DSFA-Vorlage mit den Feldern Zweck, Datenarten, Betroffene, Empfänger, Notwendigkeit, Risiken, Massnahmen, Restrisiko, Verantwortlicher und Freigabe (CMP-024) und nennt für das Backlog ein «DSFA-Screening» (LEG-01). Diese Vorlage verbindet beides:

- **Teil B** ist das Screening (Risikovorprüfung): Muss eine Datenschutz-Folgenabschätzung erstellt werden, und ist der Anwendungsfall im MVP überhaupt zulässig?
- **Teil C** enthält die zehn Felder aus §09. Ausgefüllt ist er die Kurzdokumentation des Anwendungsfalls und, falls eine DSFA nötig ist, deren Ausgangspunkt.

Wer füllt aus: Der **Kunde als Verantwortlicher** (Art. 22 Abs. 1 DSG) beurteilt und entscheidet. Felder mit **[K]** füllt der Kunde aus. Felder mit **[P]** sind vom Betreiber vorbelegt (Produktangaben) und vom Kunden zu prüfen. Der Betreiber unterstützt, entscheidet aber nicht über Risiko und Freigabe.

Wann: vor dem Pilot, je Anwendungsfall und je Kombination aus Deployment-Variante und Modellroute; erneut bei den Auslösern in Abschnitt 7. Mehrere ähnliche Bearbeitungen können gemeinsam beurteilt werden (Art. 22 Abs. 1 DSG).

Nicht für das Demo: Der Demo-Schnitt D1 verarbeitet ausschliesslich synthetische Daten. Dafür ist nach Einschätzung dieses Tracks kein Screening nötig (Annahme); massgebend sind die Vorgaben PRV-221 bis PRV-229 und die Vorführcheckliste im Datenschutz-Design, Abschnitt 13. Sollen Daten eines Interessenten verwendet werden, ist das kein Demo mehr: Dann gilt diese Vorlage vollständig, und vor den Release Gates aus Master v0.2 §10 ist es ausgeschlossen.

Aufbewahrung: Eine erstellte DSFA ist nach Beendigung der Bearbeitung mindestens zwei Jahre aufzubewahren (Art. 14 DSV). Empfehlung: das Screening gleich behandeln, auch wenn es keine DSFA auslöst.

Geprüfte Grundlagen (Abruf 14.12.2026): DSG Art. 22 und 23, Stand 7. Juli 2025 (https://www.fedlex.admin.ch/eli/cc/2022/491/de); DSV Art. 14, Stand 1. Dezember 2025 (https://www.fedlex.admin.ch/eli/cc/2022/568/de); Merkblatt des EDÖB zur Datenschutz-Folgenabschätzung nach Art. 22 und 23 DSG, Stand August 2023 (https://www.edoeb.admin.ch/de/datenschutz-folgenabschaetzung), daraus das dreistufige Prüfschema (Anhang 1) und der mögliche Aufbau (Anhang 2); DSGVO Art. 35, Fassung Amtsblatt L 119 vom 4.5.2016 (https://eur-lex.europa.eu/eli/reg/2016/679/oj), nur soweit anwendbar.

Zuordnung der Felder:

| Feld gemäss Master v0.2 §09 | Abschnitt | Art. 22 Abs. 3 DSG | Art. 35 Abs. 7 DSGVO (soweit anwendbar) |
|---|---|---|---|
| Zweck | 5.1 | Beschreibung der geplanten Bearbeitung | lit. a |
| Datenarten | 5.2 | Beschreibung | lit. a |
| Betroffene | 5.3 | Beschreibung | lit. a |
| Empfänger | 5.4 | Beschreibung | lit. a |
| Notwendigkeit | 5.5 | – (Grundsätze nach Art. 6 DSG) | lit. b |
| Risiken | 5.6 | Bewertung der Risiken | lit. c |
| Massnahmen | 5.7 | Massnahmen zum Schutz | lit. d |
| Restrisiko | 5.8 | – (massgebend für Art. 23 DSG) | lit. d |
| Verantwortlicher | 5.9 | – | – |
| Freigabe | 5.10 | – | – |

## 2. Ablauf

```mermaid
flowchart TD
  S["Anwendungsfall und Route beschreiben, Teil A"] --> X{"Ausschlusskriterium MVP erfüllt, 4.1"}
  X -->|Ja| N["Nicht zulässig im MVP, Anwendungsfall anpassen oder verwerfen"]
  X -->|Nein| A{"Schritt 1: absoluter Risikofaktor, 4.2"}
  A -->|Ja| D["DSFA erstellen, Teil C vollständig"]
  A -->|Nein| B{"Schritt 2: notorische Risikofaktoren, 4.3"}
  B -->|Ja| Z["Im Zweifel DSFA erstellen, Teil C vollständig"]
  B -->|Nein| C{"Schritt 3: hohes Risiko nach Gesamtumständen, 4.4"}
  C -->|Ja| D
  C -->|Nein| K["Keine DSFA nötig, Teil C als Kurzdokumentation"]
  D --> R{"Restrisiko hoch, 5.8"}
  Z --> R
  R -->|Ja| E["Datenschutzberatung oder EDÖB konsultieren, im MVP kein Start"]
  R -->|Nein| F["Freigabe durch Verantwortlichen, 5.10"]
  K --> F
```

Die Schritte 1 bis 3 folgen dem Prüfschema des EDÖB-Merkblatts (Anhang 1). Das Ausschlusskriterium und die Regel «im MVP kein Start bei hohem Restrisiko» sind Vorgaben dieses Projekts (Master v0.2 Leitplanken: keine produktiven besonders schützenswerten Daten; §10 Release Gates: keine echte Hochrisikoverarbeitung).

**Erwartbares Ergebnis für Gateway AI.** In Schritt 2 sind bei jedem Einsatz mindestens die Faktoren «neue Technologien, inkl. künstliche Intelligenz» und, bei externer Route, «Bekanntgabe an Dritte» gegeben. Das Merkblatt hält fest, dass bei notorischen Risikofaktoren im Zweifelsfall eine DSFA durchgeführt werden soll. Empfehlung dieses Tracks (Annahme): Im Pilot wird Teil C immer vollständig ausgefüllt.

## 3. Teil A — Stammdaten

| Feld | Eingabe | Ausfüllhinweis |
|---|---|---|
| A1 Screening-ID und Version | [K] | Fortlaufend, z. B. `DSFA-S-001 v1`. Jede Änderung ergibt eine neue Version. |
| A2 Datum | [K] | Datum der Beurteilung. |
| A3 Organisation (Verantwortlicher) | [K] | Firma und zuständige Stelle; keine Privatangaben. |
| A4 Anwendungsfall | [K] | Ein Satz, konkret: wer nutzt was wofür. Beispiel: «Sachbearbeitung formuliert Antwortschreiben an Kundschaft um.» |
| A5 Zugang | [K] | Webchat, Text-API über Servicekonto oder beides. |
| A6 Deployment-Variante | [P] | A Managed SaaS oder B Single-Tenant On-Prem (Master v0.2 §08 Varianten). |
| A7 Modellroute(n) | [P] | Alias je Route, extern oder lokal; Vertragspartei des Anbieters (Betreiber oder Kunde bei BYOK). |
| A8 Aktive Policy-Version | [P] | Version und Digest der Policy, die für den Anwendungsfall gilt. |
| A9 Freigabedossier der Route | [P] | Verweis und Datum der Providerfreigabe (Prüfpunkte PF-01 bis PF-16 im Datenschutz-Design). Ohne Dossier keine externe Route. |
| A10 DSGVO anwendbar | [K] | Ja, Nein oder offen. Bei Ja zusätzlich Art. 35 DSGVO beachten. |
| A11 Beteiligte | [K] | Nur Rollen: Fachverantwortung, IT, Datenschutzberatung (falls vorhanden), Betreiber. |

## 4. Teil B — Screening

Jede Frage mit Ja oder Nein und einer kurzen Begründung beantworten. «Unklar» zählt als Ja.

### 4.1 Ausschlusskriterien im MVP

Ist eine Antwort Ja, ist der Anwendungsfall im MVP nicht zulässig; das Screening endet hier.

| Nr. | Frage | Ja / Nein | Begründung | Ausfüllhinweis |
|---|---|---|---|---|
| X1 | Sollen besonders schützenswerte Personendaten bestimmungsgemäss eingegeben werden (Art. 5 lit. c DSG: u. a. Gesundheit, Intimsphäre, religiöse oder politische Ansichten, genetische und biometrische Daten, Strafverfolgung, Sozialhilfe)? | ☐ / ☐ | [K] | Massgebend ist der vorgesehene Gebrauch, nicht der Einzelfall. Die Standard-Policy sperrt HIGH_RISK auf externen Routen; die Erkennung von Freitext ist unsicher (Master v0.2 §10). |
| X2 | Unterliegen die Nutzenden einem Berufs- oder Amtsgeheimnis oder einer vergleichbaren Geheimhaltungspflicht, ohne dass dies gesondert rechtlich geprüft wurde? | ☐ / ☐ | [K] | Art. 9 Abs. 1 lit. b DSG, Art. 321 StGB; Prüfpunkt JP-05. |
| X3 | Werden Ergebnisse als Grundlage für Entscheide mit Rechtsfolge oder erheblicher Wirkung für einzelne Personen verwendet (z. B. Personal-, Kredit- oder Leistungsentscheide)? | ☐ / ☐ | [K] | Nicht-Ziel des Produkts (Master v0.2 §01); Art. 21 DSG. |
| X4 | Soll die Nutzung einzelner Mitarbeitender ausgewertet werden? | ☐ / ☐ | [K] | Nicht-Ziel (Master v0.2 §01); Art. 26 ArGV 3. |
| X5 | Fehlt für eine vorgesehene externe Route das freigegebene Dossier? | ☐ / ☐ | [P] | Route bleibt deaktiviert (Master v0.2 §09 Providerfreigabe). |
| X6 | Sollen Dateien, Bilder, Tools oder Streaming genutzt werden? | ☐ / ☐ | [K] | Nicht im MVP (Master v0.2 Leitplanken, §06). |

### 4.2 Schritt 1 — Absolute Risikofaktoren (Art. 22 Abs. 2 DSG)

Ist eine Antwort Ja, ist eine DSFA zu erstellen. Für Gateway AI führt Ja bei S1 zugleich zum Ausschluss nach X1.

| Nr. | Frage | Ja / Nein | Begründung |
|---|---|---|---|
| S1 | Umfangreiche Bearbeitung besonders schützenswerter Personendaten? | ☐ / ☐ | [K] |
| S2 | Systematische, umfangreiche Überwachung öffentlicher Bereiche? | ☐ / ☐ | [P] Nein; das Produkt bearbeitet eingegebene Texte, keine Überwachungsdaten. |

### 4.3 Schritt 2 — Notorische Risikofaktoren

Liste gemäss EDÖB-Merkblatt (nicht abschliessend). Die Spalte «Vorbelegung» ist die Einschätzung des Betreibers für die Standardkonfiguration und vom Kunden zu prüfen.

| Nr. | Frage | Vorbelegung [P] | Ja / Nein [K] | Begründung [K] |
|---|---|---|---|---|
| N1 | Liegt ein Profiling mit hohem Risiko vor? | Nein; keine Bewertung persönlicher Aspekte durch das Produkt. Vom Anwendungsfall abhängig. | ☐ / ☐ | |
| N2 | Wird eine automatisierte Einzelentscheidung vorgenommen? | Nein; siehe X3. | ☐ / ☐ | |
| N3 | Kommen neue Technologien, inkl. künstliche Intelligenz, zur Anwendung? | **Ja, immer**: lokales Klassifikationsmodell und generatives Modell. | ☐ / ☐ | |
| N4 | Werden Personendaten geheim, ohne Wissen der betroffenen Person, beschafft? | Für Nutzende Nein (Hinweis im Webchat). Für Dritte in Eingaben: abhängig von der Information durch den Kunden. | ☐ / ☐ | |
| N5 | Grosse Datenmenge oder grosse Anzahl Personen? | Abhängig vom Volumen. Startlimits je Anfrage: 64 KiB, 30 Nachrichten (Master v0.2 §06). | ☐ / ☐ | |
| N6 | Zeitlich oder geografisch umfangreich? | Abhängig von Route und Dauer. | ☐ / ☐ | |
| N7 | Werden Datenbestände verknüpft oder abgeglichen? | Nein; kein Zugriff auf Kundendatenbanken (Master v0.2 §01 Nicht-Ziele), keine Speicherung von Inhalten. | ☐ / ☐ | |
| N8 | Werden Personendaten an Dritte bekanntgegeben? | **Ja bei externer Route**: transformierter Text geht an den Modellanbieter. Nein bei ausschliesslich lokaler Route. | ☐ / ☐ | |
| N9 | Führt die Bearbeitung zu einer Überwachung betroffener Personen? | Nein in der Standardkonfiguration (Audit pseudonym, nur aggregierte Auswertung). Ja, falls der Kunde Akteure regelmässig auflöst. | ☐ / ☐ | |
| N10 | Werden Personen an der Ausübung eines Rechts, der Nutzung einer Dienstleistung oder der Erfüllung eines Vertrags gehindert? | Nein; eine gesperrte Anfrage betrifft die Nutzenden, nicht Dritte. | ☐ / ☐ | |

### 4.4 Schritt 3 — Gesamtumstände

| Nr. | Frage | Ja / Nein | Begründung | Ausfüllhinweis |
|---|---|---|---|---|
| G1 | Besteht ein Abhängigkeitsverhältnis zwischen Verantwortlichem und Betroffenen? | ☐ / ☐ | [K] | Bei Mitarbeitenden als Nutzenden in der Regel Ja (Arbeitsverhältnis). Das Merkblatt nennt das Subordinationsverhältnis als Beispiel. |
| G2 | Sind besonders verletzliche Personen betroffen (z. B. Minderjährige, Patientinnen und Patienten, Sozialhilfebeziehende)? | ☐ / ☐ | [K] | Bezieht sich auf Personen, die in Eingaben vorkommen. |
| G3 | Sind die Personenkreise so klein, dass Einzelne trotz ersetzter Namen bestimmbar bleiben? | ☐ / ☐ | [K] | Restrisiko RISK-PRV-01. Kleine Gemeinden, kleine Teams, seltene Ereignisse. |
| G4 | Erfolgt eine Bekanntgabe in einen Staat ohne angemessenen Schutz (nicht in Anhang 1 DSV)? | ☐ / ☐ | [P] | Aus dem Freigabedossier (PF-04, PF-05, PF-10). |
| G5 | Hätte eine Offenlegung der Eingaben schwerwiegende Folgen für Betroffene (Ruf, wirtschaftliche Lage, Sicherheit)? | ☐ / ☐ | [K] | Schwere unabhängig von der Wahrscheinlichkeit beurteilen. |

### 4.5 Produktspezifische Zusatzfragen

Diese Fragen ändern das Ergebnis nicht automatisch, liefern aber die Begründungen für Teil C.

| Nr. | Frage | Antwort |
|---|---|---|
| P1 | Welche Datenklassen sind auf der Route zugelassen (`data_class_limit`)? | [P] |
| P2 | Ist für den Anwendungsfall ein Low-Risk-Workflow freigegeben, der unklassifizierten Inhalt (UNKNOWN) passieren lässt? | [P] |
| P3 | Welche Sprachen kommen vor? Unterstützt sind DE, EN, FR; unbekannte Sprachen werden auf externen Routen gesperrt. | [K] |
| P4 | Wurde der Benchmark für das eingesetzte Modell bestanden, und welche Grenzen weist der Bericht aus? | [P] Verweis auf Benchmarkbericht; ohne Bericht keine Aussage. |
| P5 | Wie werden die Nutzenden über Zweck, Protokollierung und Grenzen informiert? | [K] |
| P6 | Wie werden Personen informiert, die in Eingaben vorkommen können? | [K] Datenschutzhinweise des Kunden (KD-06). |
| P7 | Welche Aufbewahrungsfristen gelten (Audit, Nutzung, Backups) und wie lange ist ein Eintrag höchstens vorhanden? | [P] Startwerte 90 Tage, 12 Monate, 30 Tage; höchstens 120 Tage für Auditeinträge (eigene Berechnung: 90 + 30). |
| P8 | Wer darf Akteure auflösen, und in welchen Fällen? | [K] |

### 4.6 Ergebnis des Screenings

| Ergebnis | Ankreuzen | Folge |
|---|---|---|
| Ausschlusskriterium erfüllt (X1 bis X6) | ☐ | Anwendungsfall im MVP nicht zulässig. |
| DSFA erforderlich (Schritt 1 oder 3 Ja) | ☐ | Teil C vollständig; Freigabe erst nach Abschluss der DSFA. |
| DSFA im Zweifel durchführen (Schritt 2 Ja) | ☐ | Teil C vollständig (Empfehlung für den Pilot); abweichender Entscheid ist zu begründen. |
| Keine DSFA erforderlich | ☐ | Teil C als Kurzdokumentation; Begründung: [K] |

## 5. Teil C — Die zehn Felder

### 5.1 Zweck

| Feld | Eingabe | Ausfüllhinweis |
|---|---|---|
| Zweck der Bearbeitung | [K] | Konkret und abschliessend. Nicht: «KI-Nutzung». Sondern: «Umformulieren und Übersetzen von Geschäftskorrespondenz». |
| Rechtfertigung bzw. Rechtsgrundlage | [K] | Sache des Verantwortlichen; bei DSGVO Rechtsgrundlage nennen. |
| Zweck der Metadaten | [P] | Nachvollziehbarkeit der Entscheide, Sicherheit, Abrechnung. Keine Leistungsbeurteilung, kein Training (Master v0.2 §09 TOM). |
| Ausgeschlossene Zwecke | [P] | Entscheidungsautomaten, Mitarbeitendenüberwachung, Modelltraining. |

### 5.2 Datenarten

Zutreffendes ankreuzen und Bemerkung ergänzen. Vorbelegt ist die Standardaktion der externen Route (Master v0.2 §03 Datenklassen).

| Datenart | Kommt vor [K] | Standardaktion extern [P] | Bemerkung [K] |
|---|---|---|---|
| Namen von Personen | ☐ | Ersetzen durch Platzhalter | |
| Kontaktdaten (E-Mail, Telefon, Adresse) | ☐ | Ersetzen durch Platzhalter | |
| Finanzangaben (IBAN, Karten, Kontonummern) | ☐ | Entfernen (`[REDACTED]`) | |
| Behördliche Kennzeichen (z. B. AHV-Nummer) | ☐ | Sperren | |
| Zugangsdaten und Schlüssel | ☐ | Sperren | |
| Besonders schützenswerte Personendaten | ☐ | Sperren; im MVP ausgeschlossen (X1) | |
| Vertrauliche Geschäftsinformationen, Projektcodes | ☐ | Sperren bei Treffer auf konfigurierte Muster | |
| Übriger Freitext | ☐ | Nur in freigegebenen Low-Risk-Workflows | |
| Metadaten der Nutzung (Zeit, Entscheid, Kategorienzählung, pseudonymer Akteur) | immer | Gespeichert gemäss Fristen | |
| Identitätsangaben der Nutzenden (OIDC-Issuer und -Subject, Mitgliedschaft) | immer | Gespeichert bis Austritt | |

Nicht gespeichert werden Eingaben, Antworten, Treffertexte und die Zuordnung der Platzhalter (0 Tage, flüchtig).

### 5.3 Betroffene

| Gruppe | Kommt vor [K] | Ungefähre Anzahl [K] | Bemerkung |
|---|---|---|---|
| Nutzende (Mitarbeitende) | ☐ | | Abhängigkeitsverhältnis beachten (G1). |
| Kundschaft des Verantwortlichen | ☐ | | In Eingaben genannt; dem Gateway nicht bekannt. |
| Geschäftspartner, Lieferanten | ☐ | | |
| Mitarbeitende als Gegenstand von Eingaben | ☐ | | Erhöhtes Risiko; Abgrenzung zu X3 und X4. |
| Verletzliche Personen (G2) | ☐ | | Führt in der Regel zu X1 oder zur DSFA. |
| Administrierende, Auditoren | ☐ | | Admin-Protokolle. |

### 5.4 Empfänger

Je Route eine Zeile. Angaben aus dem Freigabedossier; «Region» ist die dokumentierte Angabe des Anbieters für diese Konfiguration, kein technischer Nachweis. Der Modellanbieter ist auch dann als Empfänger aufzuführen, wenn er die Personen im transformierten Text voraussichtlich nicht bestimmen kann: Der EuGH beurteilt die Identifizierbarkeit für die Informationspflicht aus Sicht des Verantwortlichen (C-413/23 P, Rn. 111, ergangen zur Verordnung 2018/1725; Übertragbarkeit juristisch zu prüfen, JP-07 im Datenschutz-Design).

| Empfänger | Rolle (Annahme, juristisch zu bestätigen) | Daten | Staat bzw. dokumentierte Region | Zugriffsländer inkl. Support | Dokumentierte Aufbewahrung | Transfergrundlage |
|---|---|---|---|---|---|---|
| Betreiber des Gateways | [P] Auftragsbearbeiter (SaaS) oder entfällt (On-Prem) | Rohtext flüchtig; Metadaten | [P] | [P] | [P] 0 Tage Inhalte; Fristen Metadaten | [P] |
| Hosting-Anbieter | [P] | Verschlüsselte Metadaten, Backups | [P] | [P] | [P] | [P] |
| Modellanbieter Route 1 | [P] | Transformierter Text | [P] | [P] | [P] | [P] |
| Identity Provider | [K] oder [P] | Anmeldedaten | | | | |
| Weitere | | | | | | |

### 5.5 Notwendigkeit und Verhältnismässigkeit

| Frage | Antwort [K] | Ausfüllhinweis |
|---|---|---|
| Lässt sich der Zweck ohne Personendaten erreichen? | | Z. B. Eingaben ohne Namen, Vorlagen mit Platzhaltern. |
| Genügt die lokale Route statt eines externen Anbieters? | | Lokale Route vermeidet die Bekanntgabe an Dritte, hat aber eine eigene Policy. |
| Sind die zugelassenen Datenklassen auf das Nötige beschränkt? | | Abgleich mit 5.2 und P1. |
| Sind die Aufbewahrungsfristen so kurz wie möglich? | | Abgleich mit P7. |
| Welche Alternative wurde verworfen und warum? | | Z. B. direkte Nutzung eines KI-Dienstes ohne Prüfung. |

### 5.6 Risiken (vor Massnahmen)

Skala als Vorschlag dieses Tracks (Annahme): Eintrittswahrscheinlichkeit E und Schwere S je 1 (gering), 2 (mittel), 3 (hoch); Produkt E × S: 1 bis 2 = tief, 3 bis 4 = mittel, 6 bis 9 = hoch. Die Bewertung erfolgt aus Sicht der betroffenen Personen, nicht des Unternehmens. Die Liste ist vorbelegt mit den Restrisiken aus dem Datenschutz-Design (Abschnitt 5.4 dort) und nicht abschliessend.

| Nr. | Risiko | Betroffene | E [K] | S [K] | Stufe | Begründung [K] |
|---|---|---|---|---|---|---|
| R1 | Person bleibt trotz ersetzter Namen über den Kontext bestimmbar (RISK-PRV-01) | Dritte in Eingaben | | | | |
| R2 | Name, Kontakt oder Kennzeichen wird nicht erkannt und erreicht den Anbieter (RISK-PRV-02) | Dritte in Eingaben | | | | |
| R3 | Sensibler Freitext ohne Namen wird nicht als Hochrisiko erkannt (RISK-PRV-03) | Dritte in Eingaben | | | | |
| R4 | Nutzungsmetadaten erlauben Rückschlüsse auf einzelne Mitarbeitende (RISK-PRV-04) | Nutzende | | | | |
| R5 | Rohtext erreicht die Betreiberumgebung, bevor die Sperre greift (RISK-PRV-05; nur SaaS) | alle | | | | |
| R6 | Anbieter bewahrt Eingaben länger auf oder nutzt sie zu eigenen Zwecken (RISK-PRV-06) | Dritte in Eingaben | | | | |
| R7 | Zugriff aus dem Ausland oder durch Behörden beim Anbieter (RISK-PRV-07) | Dritte in Eingaben | | | | |
| R8 | Antwort enthält falsche oder neue Personenangaben (RISK-PRV-08) | Dritte in Eingaben | | | | |
| R9 | Nutzende geben im Vertrauen auf «Schutz» mehr preis als nötig (RISK-PRV-11) | Dritte in Eingaben | | | | |
| R10 | Originale verbleiben auf dem Endgerät (RISK-PRV-10) | alle | | | | |
| R11 | Unbefugter Zugriff auf Metadaten, z. B. mandantenübergreifend (RISK-SEC-01 im Threat Model) | Nutzende | | | | |
| R12 | Weitere Risiken des Anwendungsfalls | | | | | |

### 5.7 Massnahmen

Produktmassnahmen sind vorbelegt und haben den Status «geplant». Massgebend ist der tatsächlich ausgelieferte und getestete Stand zum Zeitpunkt der Freigabe (Verweis auf Testbericht eintragen).

| Zu Risiko | Massnahme des Betreibers [P] | Nachweis [P] | Massnahme des Verantwortlichen [K] |
|---|---|---|---|
| R1, R9 | Hinweis vor der ersten Nutzung; keine Aussage «anonym»; Low-Risk-Workflows | UI-Review, T-PRV-11 | Schulung, Acceptable Use, Beispiele für ungeeignete Eingaben |
| R2 | Regeln mit Prüfziffern, lokales Klassifikationsmodell, zweite Prüfung vor Versand, Sperre bei Unsicherheit | T01, T02, T16 bis T20, Benchmarkbericht | Eingaben auf das Nötige beschränken |
| R3 | Sperre der Hochrisiko-Klasse, `uncertain: block`, Ausschluss im Pilot | T01, T17 | Anwendungsfall so wählen, dass solche Inhalte nicht vorkommen |
| R4 | Audit nur mit Allowlist-Feldern, zufälliges Pseudonym, Auflösung nur protokolliert, Exporte ohne Akteur | T-PRV-01 bis T-PRV-04, T-PRV-12 | Regelung, wer wann auflösen darf; Information der Mitarbeitenden |
| R5 | Keine Speicherung, keine Inhaltsprotokolle, Swap und Core Dumps aus; Alternative On-Prem | T08, T19 | Keine Hochrisikodaten eingeben; Variante B prüfen |
| R6, R7 | Providerfreigabe mit Dossier, feste Endpunkte, kein automatischer Regionswechsel | T07, T-PRV-08, Dossier | Dossier prüfen; Transfergrundlage bestätigen |
| R8 | Prüfung der Antwort, Kennzeichnung der Platzhalter | T04 | Ergebnisse vor Verwendung prüfen |
| R10 | Kein Browser-Speicher, Warnhinweis | T08 | Gerätesicherheit, Bildschirmsperre |
| R11 | Mandantentrennung mit RLS, Rollen und Scopes, MFA für Admins | T05, T06 | Rollen sparsam vergeben |

### 5.8 Restrisiko (nach Massnahmen)

| Nr. | E nach Massnahmen [K] | S nach Massnahmen [K] | Stufe | Durch den Verantwortlichen beeinflussbar? | Begründung [K] |
|---|---|---|---|---|---|
| R1 | | | | | |
| R2 | | | | | |
| … | | | | | |

Entscheidregel: Bleibt ein Restrisiko **hoch**, holt der Verantwortliche vorgängig die Stellungnahme des EDÖB ein (Art. 23 Abs. 1 DSG) oder konsultiert, falls die Voraussetzungen erfüllt sind, die Datenschutzberaterin oder den Datenschutzberater (Art. 23 Abs. 4, Art. 10 Abs. 3 DSG). Projektvorgabe für den MVP: In diesem Fall startet der Anwendungsfall nicht. Risiken, die der Verantwortliche nicht beeinflussen kann (z. B. Behördenzugriff im Ausland), sind gesondert auszuweisen; das Merkblatt des EDÖB hält fest, dass das Restrisiko in solchen Fällen hoch bleiben kann.

Ausdrücklich festzuhalten: Die Erkennung ist nicht vollständig, ersetzte Angaben sind keine Anonymisierung, und Benchmarkergebnisse gelten nur für den synthetischen Holdout (Master v0.2 §10).

### 5.9 Verantwortlicher

| Feld | Eingabe [K] |
|---|---|
| Verantwortlicher (Organisation) | |
| Fachlich verantwortliche Rolle | |
| Datenschutzberaterin oder -berater konsultiert (falls vorhanden) | ☐ Ja ☐ Nein ☐ nicht ernannt |
| Auftragsbearbeiter (Betreiber) und Vertragsreferenz | |
| Gemeinsam Verantwortliche (falls vorhanden) | |
| Ansprechrolle für Betroffenenbegehren | |
| Incident-Kontakt (Rolle, Kanal) | |

### 5.10 Freigabe

| Feld | Eingabe [K] |
|---|---|
| Entscheid | ☐ freigegeben ☐ freigegeben mit Auflagen ☐ nicht freigegeben |
| Auflagen | |
| Geltungsbereich (Anwendungsfall, Route, Policy-Version) | |
| Gültig bis bzw. nächste Überprüfung | |
| Freigebende Rolle, Datum, Unterschrift | |
| Kenntnisnahme Betreiber (Rolle, Datum) | Bestätigt nur die Richtigkeit der Produktangaben [P], nicht die rechtliche Beurteilung. |

## 6. Ausfüllbeispiel (synthetisch, gekürzt)

Frei erfundenes Beispiel zur Veranschaulichung der Form. Es ist keine Musterbeurteilung; alle Werte sind Platzhalter.

| Feld | Beispielangabe |
|---|---|
| A3 Organisation | Beispiel Handel AG (fiktiv), Kundendienst |
| A4 Anwendungsfall | Kundendienst formuliert Antwortschreiben auf Lieferanfragen um und übersetzt sie von Deutsch nach Französisch. |
| A6, A7 | Variante A; Route `approved-general`, extern, Vertrag durch Betreiber |
| X1 bis X6 | alle Nein |
| S1, S2 | Nein |
| N3, N8 | Ja (KI; Bekanntgabe an Modellanbieter) |
| G1 | Ja (Mitarbeitende als Nutzende) |
| Ergebnis 4.6 | DSFA im Zweifel durchführen; Teil C vollständig |
| 5.2 Datenarten | Namen, Kontaktdaten; Beispiel einer Eingabe: «Bitte schreibe an Demo Person (demo@example.test).» wird zu «Bitte schreibe an [PERSON_1] ([EMAIL_1]).» |
| 5.6 R1 | E 2, S 1, Stufe tief: Lieferanfragen ohne persönliche Umstände |
| 5.6 R2 | E 2, S 2, Stufe mittel |
| 5.8 R2 | E 1, S 2, Stufe tief, mit Verweis auf Benchmarkbericht und T01 (Platzhalterwerte, nicht gemessen) |
| 5.10 | freigegeben mit Auflage: Überprüfung bei Routenwechsel, spätestens nach zwölf Monaten |

## 7. Überprüfung

Das Screening ist zu wiederholen bei: neuem oder geändertem Anwendungsfall; neuer Route, neuem Anbieter, geänderter Region oder Aufbewahrung; Wechsel oder Lockerung der Policy; Modellwechsel des Klassifikators; Wechsel der Deployment-Variante; einem Datenschutzvorfall; Einführung von Funktionen ausserhalb des MVP (Dateien, reversible Zuordnung, Agententools; Master v0.2 §11 verlangt für reversible Pseudonymisierung ein eigenes DSFA-Screening); spätestens nach zwölf Monaten (Vorschlag).

## 8. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Verbindlichkeit im Pilot | (a) Screening freiwillig; (b) Screening je Pilotkunde und Anwendungsfall als Voraussetzung für die Aktivierung einer externen Route | (b); passt zum Release Gate «Datenschutz-/Providerfreigabe» (Master v0.2 §10) |
| 2 | Umfang bei Schritt 2 | (a) Teil C nur bei bejahter DSFA-Pflicht; (b) Teil C im Pilot immer vollständig | (b), weil «neue Technologien» und «Bekanntgabe an Dritte» regelmässig zutreffen |
| 3 | Risikoskala | (a) Skala 3 × 3 dieser Vorlage; (b) Skala des Kunden übernehmen | (a) als Voreinstellung, (b) zulassen, wenn der Kunde eine eigene Methode hat |
| 4 | Ablage ausgefüllter Exemplare | (a) nur beim Kunden; (b) Kopie beim Betreiber | (a) plus Vermerk beim Betreiber mit ID, Datum und Ergebnis, ohne Inhalte |
| 5 | Unterstützung durch das Produkt | (a) nur Dokumentvorlage; (b) Vorbelegung der [P]-Felder als Export aus dem Mandanten | (a) für den MVP, (b) zusammen mit dem Bearbeitungssteckbrief (PRV-220) |
| 6 | Eigene Beurteilung des Betreibers | Ob LeLu für den Plattformbetrieb zusätzlich eine eigene Risikobeurteilung führt | Ja, als internes Dokument; rechtliche Pflicht in JP-12 klären |
| 7 | Screening für Vorführungen des Demos | (a) kein Screening, solange nur synthetische Daten verwendet werden; (b) Kurzscreening je Vorführung | (a), mit Vorführcheckliste (Datenschutz-Design 13.4); jede Verwendung echter Daten führt zum vollständigen Screening |

Nicht geklärt: ob die Vorlage den Erwartungen einzelner Branchen oder kantonaler Stellen genügt; die Formulierungen sind juristisch nicht geprüft.

## 9. Auswirkungen auf das Backlog

| Ticket | Inhalt | Bezug | Release |
|---|---|---|---|
| LEG-01 | Juristische Prüfung dieser Vorlage (JP-12) | Hinweis, 5.8 | vor R1.0 |
| LEG-02 | Vorlage in das Kundendokumentationspaket aufnehmen | CMP-022, CMP-024 | R0.5 |
| DS-09 | Screening mit jedem Pilotkunden durchführen; Vermerk ohne Inhalte ablegen | Entscheid 1, 4 | R1.0 |
| DS-05 | Angaben des Freigabedossiers so strukturieren, dass 5.4 daraus befüllbar ist | A9, 5.4 | R0.3 |
| DS-08 | Export der [P]-Felder zusammen mit dem Bearbeitungssteckbrief (optional) | Entscheid 5 | R0.5 |
| PILOT-01 | Pilotvereinbarung verweist auf das freigegebene Screening und den Geltungsbereich | 5.10 | R1.0 |
| DS-13 | Demo-Anleitung enthält den Hinweis, dass Vorführungen nur mit synthetischen Daten ohne Screening zulässig sind | Abschnitt 1, Entscheid 7 | Demo-Schnitt D1 |
