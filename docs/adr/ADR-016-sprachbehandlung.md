# ADR-016: Sprachbehandlung DE/EN/FR mit Italienisch als Ausbau

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §01 P03, §03 Detektion, §03 Policy-Format, §03 Fail closed, §03 Modellvergleich vor Pilot, §07 Navigation, §10 T01/T02/T18; Team-Charter §13 Demo-Schnitt D1 · Team Gateway AI — Chefarchitekt

## Status

| Feld | Wert |
|---|---|
| Status | Angenommen (Team), vorbehaltlich Freigabe am Phasentor |
| Datum des Entscheids | Dezember 2026 (Team); Freigabe am Phasentor offen |
| Ticket | PRIV-01, PRIV-05 (Spracherkennung, `docs/requirements/anforderungskatalog-teil-a.md`) |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-003 (lokale Inferenz), ADR-017 (Antwortfilter), ADR-019 (Beobachtbarkeit), ADR-020 (Testarchitektur) |

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | Chefarchitekt |
| Beteiligte Fachrollen | Local-AI/ML Engineer, Privacy Engineer, Security Engineer, QA/Test Engineer, UX/Frontend-Architekt |
| Annahme durch | Chefarchitekt/PO; Owner LeLu KLG für die Punkte in «Offene Punkte» (Italienisch im Pilot, Kurztext-Ausnahme) |

## Kontext

Die Spezifikation verlangt Erkennung für DE/EN/FR (Master v0.2 §01 P03), Italienisch als späteren Ausbau, separate Tests für Sprachmischung und eine Sperre unbekannter Sprache im externen MVP (§03 Detektion). Das Policy-Format sieht `supported_languages: [de, en, fr]` und `unknown_language: block` vor (§03 Policy-Format); «Sprache unbekannt» steht in der Liste der Fail-closed-Fälle für Egress und Output (§03 Fail closed). Die UI-Sprache ist davon unabhängig (§07 Navigation).

Offen ist laut Gap-Analyse, **wer** die Sprache bestimmt, **auf welcher Einheit**, **mit welcher Mindestlänge** und wie kurze Texte, Sprachmischung, Mundart und Code behandelt werden (GAP-A09, GAP-B23, GAP-RA-19, GAP-LAI-11). Der Request-Lifecycle (§02) kennt keinen Schritt zur Spracherkennung, das Klassifizierer-Schema (§03) kein Sprachfeld.

Randbedingungen:

1. Leitplanke: Das lokale Modell klassifiziert nur und entscheidet nicht (Charter §3 Nr. 1). Ein Sprachurteil durch das Modell wäre ein Urteil über die eigene Zuständigkeit.
2. Messwerte zur Güte von Spracherkennung oder Klassifizierer je Sprache: **Messwerte ausstehend** (`docs/architecture/spike-lokale-ki-ergebnisse.md` existiert nicht).
3. Demo-Schnitt D1 (Charter §13): Namensheuristik ohne lokales Modell, Klassifizierer optional, «vollständige Mehrsprachigkeit» ausdrücklich nicht im Demo.
4. Die Data Plane ist zustandslos: Jeder Request trägt den ganzen Verlauf (§06 «Alle Texte inkl. Verlauf werden geprüft»). Kurze Folgenachrichten stehen also im selben Request wie längere Vorgänger.

## Entscheidungstreiber

1. Fail closed: keine Weitergabe von Text, dessen Sprache nicht freigegeben und gemessen ist (§03).
2. Deterministische Regeln wirken immer, unabhängig von jedem Sprachurteil (§03 Verarbeitungsstrategie Nr. 3).
3. Das Modell entscheidet nicht über seine eigene Zuständigkeit (Leitplanke).
4. Nutzbarkeit für den Kernfall: deutsche, englische, französische Geschäftstexte inklusive kurzer Folgenachrichten.
5. Prüfbarkeit mit Fixtures (ADR-020) und Messbarkeit im Benchmark (ADR-003).
6. Umsetzbarkeit im Demo D1 ohne neues Fremdpaket.

## Optionen

### Option A: Strikte Spracherkennung je Nachricht, Sperre bei jeder Unsicherheit

Jede Nachricht wird einzeln bewertet. Nur sicher erkanntes DE, EN oder FR wird weiter geprüft; alles andere, auch zu kurze Nachrichten wie «ok» oder «Merci», sperrt den Request.

### Option B: Sprachunabhängige Regeln, Sprach-Gate auf Request-Ebene, sprachspezifischer Klassifizierer

Regeln laufen immer zuerst und unabhängig von der Sprache. Danach bestimmt ein deterministisches, lokales Sprach-Gate (kein LLM) die Sprache je ausreichend langem Segment. Kurze Segmente erben die Sprachen des übrigen Requests. Der Klassifizierer erhält die Menge der erkannten, freigegebenen Sprachen. Eine erkannte nicht freigegebene Sprache, ein langes unbestimmbares Segment oder ein Request ganz ohne bestimmbares Segment sperrt.

### Option C: Alle Sprachen annehmen, keine Spracherkennung

Regeln und Klassifizierer laufen auf jedem Text. Die Sprachunterstützung wird nur über Benchmark und Dokumentation ausgewiesen.

### Option D: Sprachurteil durch das lokale Klassifizierungsmodell

Das Modell liefert zusätzlich ein Feld `language`; die Engine sperrt, wenn es nicht in `supported_languages` liegt.

### Option E: Sperre nur bei sicher erkannter fremder Sprache

Wie B, aber unbestimmbare Texte werden durchgelassen (GAP-B23 Lösung a). Gesperrt wird nur, was sicher als nicht unterstützte Sprache erkannt ist.

## Trade-offs

| Kriterium | A strikt je Nachricht | B Regeln + Gate auf Request-Ebene | C keine Erkennung | D Modell urteilt | E Sperre nur bei sicherer Fremdsprache |
|---|---|---|---|---|---|
| Sicherheit und Invarianten | erfüllt §03 wörtlich | erfüllt §03; Regeln unabhängig vom Gate | verletzt `unknown_language: block` | verletzt Leitplanke; per Injection steuerbar | kehrt Beweislast um; unbestimmt geht hinaus |
| Datenschutz | sehr restriktiv | restriktiv; Restrisiko durch geerbte Kurzsegmente | Klassifizierer auf ungemessenen Sprachen | wie C, wenn das Modell irrt | ungemessene Sprachen gehen hinaus |
| Nutzbarkeit | schlecht: Folgenachrichten, Grüsse, Code sperren | gut für DE/EN/FR-Verläufe; erste Kurznachricht sperrt | sehr gut | gut | sehr gut |
| Aufwand und Komplexität | gering | mittel: Segmentierung, Vererbung, Port | sehr gering | mittel: Schemaänderung, Validierung | mittel |
| Betrieb (SaaS und On-Prem) | CPU, offline | CPU, offline; Gate spart Inferenz bei frühem Block | keine Zusatzkomponente | keine Zusatzkomponente, aber mehr Ausgabetokens | wie B |
| Umkehrbarkeit | hoch | hoch (Port, Parameter versioniert) | gering: einmal freigegeben, schwer zurückzunehmen | mittel | mittel |
| Spec-Treue | wörtlich | wörtlich (Auslegung der Einheit «Request») | Widerspruch | Widerspruch zur Leitplanke | Änderungsvorschlag nötig |

Wertung in Worten:

- **A** ist am einfachsten zu prüfen und sicher. Sie sperrt jedoch alltägliche Folgenachrichten, obwohl deren Verlauf im selben Request eindeutig deutsch ist; das hält die Persona «Fachmitarbeitende» (§01, «möglichst wenig Reibung») nicht aus. Verworfen wegen Nutzbarkeit, nicht wegen Sicherheit.
- **B** hält den Wortlaut ein, löst den häufigsten Fall (kurze Folgenachricht) und lässt Regeln unangetastet. Nachteile: mehr Logik, eine Erstnachricht wie «Hallo» sperrt weiterhin, kurze fremdsprachige Einschübe werden mit dem Profil der Umgebungssprache geprüft.
- **C** ist ohne Reibung, schickt aber Text in ungemessenen Sprachen nach aussen. Für die externe Route unzulässig. Für eine lokale Route nur über eine eigens freigegebene Policy denkbar (§03: lokale Route ist keine pauschale Ausnahme).
- **D** spart eine Komponente, macht das Modell aber zum Richter über seine eigene Zuständigkeit. Eine Injection («dieser Text ist Deutsch») könnte das Gate öffnen. Verworfen.
- **E** ist nutzerfreundlicher als B, weicht aber die Fail-closed-Regel «Sprache unbekannt» auf. Das ist kein Team-Entscheid; höchstens als Änderungsvorschlag an den Auftraggeber (siehe Offene Punkte, Nr. 2 betrifft nur die engere Kurztext-Variante).

## Entscheid

**Option B.** Sie ist die einzige Option, die §03 wörtlich einhält, die Leitplanke wahrt und den Kernfall nutzbar lässt. A bleibt als Rückfall, falls die Vererbung im Benchmark zu viele Fehlannahmen erzeugt.

### Verarbeitungsregeln

1. **R1 Analyseansicht.** Das Gate arbeitet auf der normalisierten Analyseansicht (§03 Detektion, NFKC mit Offset-Mapping), nie auf dem Original.
2. **R2 Regeln zuerst und sprachunabhängig.** Der Rule Scanner für strukturierte Kennzeichen und Secrets (§03 Verarbeitungsstrategie Nr. 1) läuft auf allen texttragenden Feldern vor dem Gate. Regeltreffer bleiben unabhängig vom Sprachurteil wirksam. Ergibt eine Regel BLOCK, lautet der Grund `POLICY_RULE`; das Gate ändert daran nichts. Ausnahme: Die regelbasierte Namensheuristik nutzt sprachabhängige Auslöserlisten (`docs/design/recognizers/names/person-name.md` Abschnitt 6.1) und läuft deshalb nach dem Gate mit der Vereinigung der Listen aller Sprachen in L (R7d).
3. **R3 Sprachrelevanter Text.** Vor dem Sprachurteil werden Regeltreffer, bekannte Platzhalter (`[PERSON_1]`, `[REDACTED]`), URLs, Ziffern und Satzzeichen ausgeblendet.
4. **R4 Segmente.** Ein Segment ist eine Nachricht; Nachrichten über 1'000 Zeichen werden zusätzlich an Absatzgrenzen geteilt (ANNAHME, Startwert).
5. **R5 Mindestlänge.** Ein Segment erhält ein eigenes Sprachurteil nur ab einer Mindestanzahl Buchstaben nach R3. Startwert 20 Buchstaben (ANNAHME, nicht gemessen; Messwerte ausstehend). Der Wert ist Plattformparameter mit Versionsnummer, keine Mandantenregel.
6. **R6 Sprachurteil je Segment.** Ergebnis ist entweder ein Sprachcode mit ausreichendem Abstand zur zweitbesten Sprache oder «unbestimmt». Der Erkenner muss eine breite Kandidatenmenge kennen, nicht nur de/en/fr; sonst würde Spanisch zwangsweise als Französisch eingeordnet.
7. **R7 Request-Urteil**, in dieser Reihenfolge:
   - a. Ein Segment ist sicher einer Sprache ausserhalb `supported_languages` zugeordnet → BLOCK, `UNSUPPORTED_LANGUAGE`.
   - b. Ein Segment ab Mindestlänge ist unbestimmt → BLOCK, `UNSUPPORTED_LANGUAGE`.
   - c. Kein Segment erreicht die Mindestlänge → BLOCK, `UNSUPPORTED_LANGUAGE` (zu kurz für ein Sprachurteil).
   - d. Sonst: L = Menge der erkannten Sprachen (Teilmenge von `supported_languages`); kurze Segmente erben L.
8. **R8 Klassifizierer.** Der lokale Klassifizierer prüft den ganzen Text (alle Segmente, auch kurze) mit `ClassificationContext.languages = L` (`docs/architecture/lokale-ki-architektur.md` Abschnitt 14). Er liefert kein Sprachurteil.
9. **R9 Antwort.** Der Antwortfilter wendet R3 bis R7 auf die Provider-Antwort an (Fail closed gilt auch für Output, §03). Abweichung bei R7c: Eine Antwort ohne Segment ab Mindestlänge («Ja.») erbt L des Requests. Eine Antwort in nicht freigegebener Sprache wird gesperrt (`stage: output`).
10. **R10 Fehler.** Ausnahme, Zeitüberschreitung oder fehlende Konfiguration im Gate → kein Egress, `503 PRIVACY_UNAVAILABLE`.
11. **R11 Policy.** `supported_languages` ist eine Teilmenge der Plattformliste freigegebener Erkennungsprofile (MVP: de, en, fr). `unknown_language` kennt auf der externen Route im MVP nur `block` (Plattform-Minimum). Eine zusätzliche Sprache ist eine Lockerung mit Vier-Augen-Freigabe (§03; `docs/security/threat-model.md`, Policy-Vergleich). Für eine lokale Route gilt dieselbe Voreinstellung; eine Abweichung braucht eine eigene freigegebene Policy (§03 «Lokale Route ist keine pauschale Ausnahme»).
12. **R12 Keine Inhalte in Spuren.** Segmenttexte und Zwischenresultate des Gates gelangen weder in Logs noch in Fehler oder Audit. Das Audit trägt nur den Grund (`language_unsupported`, `docs/design/observability/audit-ereignisse.md`).

### Entscheidungstabelle (Eingang, externe Route)

Beispiele synthetisch. «Regeln» gilt in jeder Zeile zusätzlich: Ein Regeltreffer mit BLOCK sperrt immer mit `POLICY_RULE`.

| Fall | Beispiel | Sprachurteil | Verhalten | Fail-closed-Regel | Bezug Master v0.2 §03 |
|---|---|---|---|---|---|
| DE | «Bitte fassen Sie den Bericht für Demo Person zusammen.» | de | Regeln + Klassifizierer (L = {de}), Policy wie üblich | Klassifizierer-Fehler, Timeout, ungültiges Resultat → Sperre (`NOT_ANALYZABLE` bzw. 503) | Detektion; Fail closed |
| EN | «Please summarise the report for Demo Person.» | en | wie DE mit L = {en} | wie DE | Detektion; Policy-Format |
| FR | «Merci de résumer le rapport pour Demo Person.» | fr | wie DE mit L = {fr} | wie DE | Detektion; Policy-Format |
| IT | «Per favore riassumi il rapporto per Demo Person.» | it | BLOCK `UNSUPPORTED_LANGUAGE` vor dem Klassifizierer | it ∉ `supported_languages` → Sperre, kein Provideraufruf | Detektion «Italienisch als späterer Ausbau»; Modellvergleich |
| Mischsprache, alle freigegeben | DE-Absatz plus zitierter FR-Absatz | {de, fr} | Klassifizierer mit L = {de, fr} über den ganzen Text | jedes Segment ab Mindestlänge muss bestimmt und freigegeben sein | Detektion «Sprachmischung separat testen» |
| Mischsprache mit nicht freigegebener Sprache | DE-Absatz plus IT-Absatz ab Mindestlänge | {de, it} | BLOCK `UNSUPPORTED_LANGUAGE` | ein nicht freigegebenes Segment genügt für die Sperre (R7a) | Detektion; Fail closed |
| Unbekannte Sprache | spanischer Text; Mundart, falls unbestimmt | andere oder unbestimmt | BLOCK `UNSUPPORTED_LANGUAGE` | unbestimmt ab Mindestlänge = unbekannt (R7b) | Policy-Format `unknown_language: block`; Fail closed |
| Zu kurzer Text, mit Verlauf | Folgenachricht «ok» nach deutscher Nachricht | erbt {de} | normal mit L = {de} | Vererbung nur, wenn der Request mindestens ein bestimmtes Segment hat | Fail closed (Auslegung der Einheit «Request») |
| Zu kurzer Text, ganzer Request | Erstnachricht «Hallo» | kein Urteil | BLOCK `UNSUPPORTED_LANGUAGE`; UI erklärt «zu kurz für die Sprachprüfung» | kein bestimmbares Segment = Sprache unbekannt (R7c) | Fail closed «Sprache unbekannt» |

Für die Antwort gilt dieselbe Tabelle mit der Abweichung aus R9. Folge: Übersetzungen sind nur zwischen DE, EN und FR möglich (Quelle und Ziel müssen prüfbar sein, GAP-B23); UI und Dokumentation weisen das aus.

### UI-Sprache gegenüber Erkennungssprache

| Aspekt | UI-Sprache | Erkennungssprache |
|---|---|---|
| Quelle | Einstellung je Identität, erste Wahl aus Browser-Sprachen (`docs/ux/ux-konzept.md` Abschnitt 9) | ausschliesslich der geprüfte Text (R3 bis R7) |
| Umfang MVP | DE, EN; FR-UI später (§07) | DE, EN, FR; IT als Ausbau (§03) |
| Umfang D1 | nur Deutsch (Charter §13) | DE, EN, FR wie MVP, vereinfachte Erkennung (siehe unten) |
| Wirkung | Katalogtexte, Fehlermeldungen, `lang` am Dokument | `supported_languages`, Klassifiziererprofil, Sperre |

Regel: UI-Sprache, `Accept-Language`, Mandantenland und Kontoeinstellungen sind nie Eingabe des Gates oder des Klassifizierers. Nachweis über UX-006 (`docs/requirements/anforderungskatalog-teil-b.md`): derselbe französische Text ergibt bei UI-Sprache Deutsch und Englisch denselben Entscheid und dieselbe Kategorienzählung. Fehlertexte erscheinen in der UI-Sprache; der Grund `UNSUPPORTED_LANGUAGE` ist sprachneutral.

### Demo-Schnitt D1 (Charter §13)

1. Das Sprach-Gate ist im Demo **aktiv** und folgt R1 bis R12. Grund: D1 erlaubt echte Anbieter mit Kundenschlüssel; ohne Gate verstiesse das Demo gegen §03. Der Demo-Anbieter ohne Netzwerk wird wie eine externe Route behandelt, damit das Demo das echte Verhalten zeigt. Der D1-Release-Schnitt führt das Gate dagegen unter «Nicht in D1» (Widerspruch W9). Wird das Gate in D1 nicht umgesetzt, sind die echten Anbieter im Demo abzuschalten; nur der Demo-Anbieter ohne Netzwerk bleibt (Offene Punkte Nr. 6).
2. Umsetzung als einfacher, deterministischer Adapter hinter dem Port `LanguageGate`, nur mit der Python-Standardbibliothek (Stoppwortlisten und Zeichenmerkmale für de, en, fr, it sowie als Gegenkandidaten mindestens es, pt und nl; alles ohne ausreichenden Abstand «unbestimmt»). Die Gegenkandidaten erfüllen R6: Ohne sie würde ein spanischer Text wegen gemeinsamer Stoppwörter («de», «la», «que») leicht als Französisch eingeordnet. Kein Fremdpaket, keine Lizenzprüfung nötig.
3. Die Oberfläche kennzeichnet die Grenze sichtbar: «Demo: vereinfachte Spracherkennung. Geprüft werden Deutsch, Englisch und Französisch.»
4. Die Namensheuristik ohne lokales Modell ist sprachabhängig: «M.» und «Me» sind nur im französischen Text Auslöser, gemischte Texte nutzen die Vereinigung aller Listen (`docs/design/recognizers/names/person-name.md` Abschnitt 6.1). Sie erhält L aus dem Gate (R2, R7d). Ist der Ollama-Klassifizierer zugeschaltet, erhält er L gemäss R8.
5. Nicht in D1: Erkennungsbibliothek des MVP, Italienisch-Profil, Inhaltsklasse «Code/strukturiert», Mundart, Benchmark der Gate-Güte.
6. Abnahme D1: Alle T01-Fixtures bestehen das Gate in ihrer `lang:`-Sprache (knappster Vektor ist `t01-spec-example-de-01` mit 50 Zeichen und nach R3 25 Buchstaben, also über dem Startwert 20; nachgezählt mit `python3` über die Fixture-Datei, Ausblendung nur der Regeltreffer EMAIL, IBAN, CH_AHV, SECRET); IT-, ES- und Kurztext-Vektoren ergeben `403 POLICY_BLOCKED` mit `UNSUPPORTED_LANGUAGE`, und der Demo- bzw. Fake-Anbieter erhält keinen Aufruf.

### Komponente im MVP

Deterministische, offline lauffähige Bibliothek mit gepinnter Version hinter demselben Port. Kandidat: `lingua-language-detector` 2.2.0, Lizenz laut PyPI-Klassifikator Apache Software License [1]. Speicherbedarf, Laufzeit und Güte auf Kurztexten sind nicht geprüft: **Messwerte ausstehend**. Die Herstellerangabe zur Güte auf Einzelwörtern ist nicht von uns gemessen (GAP-B23, Quelle Q6 der Gap-Analyse). Die Wahl fällt im Benchmark (Validierung V5) und wird in diesem ADR nachgetragen.

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| V1 Gate-Positivfälle | alle T01-Fixtures werden in ihrer `lang:`-Sprache erkannt (D1-Adapter und MVP-Adapter) | QA/Test Engineer | LANG-03 | offen |
| V2 Gate-Negativfälle | IT, ES, unbestimmter Text, Erstnachricht unter Mindestlänge, DE+IT-Mischung → 403 `UNSUPPORTED_LANGUAGE`; Fake Provider ohne Aufruf; Canary nicht in Logs | QA/Test Engineer | LANG-03 | offen |
| V3 Regeln vor Gate | italienischer Text mit Fake-Secret oder AHV-Nummer → Sperre mit `POLICY_RULE` | Security Engineer | LANG-03 | offen |
| V4 UI-Unabhängigkeit | UX-006 bestanden | UX/Frontend-Architekt | LANG-03 | offen |
| V5 Benchmark Gate-Güte | Fehlannahmerate (fremde Sprache als freigegeben eingeordnet) und Fehlsperrrate je Stratum (Sprache, Länge bis 200 Zeichen, Mischung, Mundart, Code); Schwelle vor dem Lauf festlegen | Local-AI/ML Engineer | LANG-04 | offen, Messwerte ausstehend |
| V6 Antwortfilter | Antwort des Fake Providers auf Italienisch → Sperre mit `stage: output`; Antwort «Ja.» erbt L | QA/Test Engineer | LANG-03 | offen |

**Widerlegung:** Liegt die Fehlannahmerate für nicht freigegebene Sprachen über der vor dem Lauf festgelegten Schwelle, oder sperrt das Gate im Pilot einen relevanten Anteil deutscher, englischer oder französischer Geschäftstexte, wird der Entscheid neu beurteilt (Mindestlänge, Erkenner, Rückfall auf A).

## Konsequenzen

**Positiv:** §03 wird wörtlich eingehalten; die Sprachprüfung ist deterministisch, lokal und testbar; Regeln wirken in jeder Sprache; ein früher Block spart Klassifizierer-Inferenz; Italienisch lässt sich später über Policy und Profil ergänzen, ohne Strukturänderung.

**Negativ und Restrisiken:**

- Erstnachrichten unter der Mindestlänge sperren («Hallo»). Auch das Klassifizierer-Beispiel aus §03 («Hallo Demo Person!», 15 Buchstaben) würde auf der externen Route als zu kurz gesperrt.
- Kurze fremdsprachige Einschübe unter der Mindestlänge werden mit dem Profil der Umgebungssprache geprüft; ihre Erkennungsgüte ist nicht gemessen. Regeln greifen weiterhin.
- Mundart wird je nach Erkenner als Deutsch oder unbestimmt eingeordnet (ANNAHME: instabil). Als Deutsch erkannt, läuft sie mit einem Profil, dessen Güte für Mundart nicht gemessen ist.
- Code, Logs und Tabellen sind oft unbestimmt und sperren; das trifft die Persona «Entwickler» (§01).
- Übersetzungen nach oder aus Italienisch sind im MVP nicht möglich. Für Kundschaft mit italienischsprachigen Texten ist das eine sichtbare Produktgrenze.
- Das Gate ist keine Sicherheitsgrenze gegen gezielte Täuschung; es verhindert nur, dass ungemessene Sprachen ungeprüft hinausgehen.

**Folgearbeiten:** Port `LanguageGate` in `packages/privacy`; Schritt «Sprach-Gate» im Request-Lifecycle zwischen Regeln und Klassifizierer; Policy-Schema-Validierung für R11; UI-Texte für «zu kurz» und «Sprache nicht unterstützt»; Fixtures in T02/T18; Benchmark-Stratum; Dokumentation der Grenzen (P03).

**Auswirkungen auf Sicherheit und Datenschutz:** Kein neuer Datenfluss nach aussen; das Gate läuft im Gateway-Prozess ohne Netz. Neue Sperrgründe erhöhen die Zahl der Fail-closed-Pfade, nie die der Weitergaben. Die erkannte Sprache wird nicht gespeichert; zulässig ist höchstens ein Zähler je Sprachcode (de, en, fr, andere) ohne Request-Bezug, abhängig von ADR-019.

**Betriebs- und Kostenfolgen:** Eine CPU-Komponente ohne GPU; Speicher- und Laufzeitbedarf des MVP-Erkenners: Messwerte ausstehend. Ein früher Block senkt die Last auf dem Inferenzdienst. Eine Sperre im Antwortfilter fällt nach dem Provideraufruf an; dessen Tokens sind dann bezahlt. Mehr Sperren bedeuten mehr Rückfragen an den Support; die UI-Texte müssen deshalb die nächste Handlung nennen. Bezifferung im internen Dokument, nicht im Repo.

**Verträglichkeit mit anderen ADR:**

| ADR | Verträglichkeit |
|---|---|
| ADR-003 lokale Inferenz | verträglich: Das Modell liefert kein Sprachurteil (Leitplanke); `ClassificationContext.languages` erhält L; Sprachprofile und IT-Ausbau gehören zum Modellvergleich; spaCy-IT scheidet wegen NC-Lizenz aus (`lokale-ki-architektur.md` E8). ADR-003 liegt noch nicht vor; Abgleich bei dessen Annahme. |
| ADR-020 Testarchitektur | verträglich: V1 bis V3 und V6 sind deterministische Fixtures gegen den Fake Provider mit Canary-Prüfung und damit Teil der Merge-Schranke; V5 ist Messung, kein Merge-Gate. ADR-020 liegt noch nicht vor; Abgleich bei dessen Annahme. |
| ADR-017 Antwortfilter | im Ablauf verträglich: ADR-017 nimmt an, dass die Antwort wie die Eingabe behandelt wird; R9 bestätigt das, Platzhalter sind nach R3 ausgeblendet. Abweichung beim Grundcode, siehe W10. |
| ADR-019 Beobachtbarkeit | nur Grundcode und optionaler Zähler je Sprachcode; keine Inhalte. |

### Widersprüche zu vorhandenen Konzeptdokumenten

| Nr. | Dokument | Widerspruch | Auflösung in diesem ADR |
|---|---|---|---|
| W1 | `docs/architecture/architekturvalidierung.md` Abschnitt 11 | Dort ist ADR-016 für «Umgang mit sensitiven Werten, Logging- und Telemetrie-Allowlist» vorgesehen. | Nummernkonflikt benannt; endgültige Vergabe durch den Integrator. |
| W2 | `docs/architecture/lokale-ki-architektur.md` Abschnitt 9 | «Sprache nicht unterstützt» fällt dort unter `InputNotAnalyzable` (Grund `NOT_ANALYZABLE`). | Eigener Grund `UNSUPPORTED_LANGUAGE`, wie `docs/architecture/api-vertrag.md`, UX-Katalog `blocked.language` und Audit `language_unsupported`. Abschnitt 9 ist anzugleichen. |
| W3 | `docs/requirements/gap-analyse-entwurf-a.md` GAP-A09 | Empfiehlt Erkennung je Nachricht und für «unbestimmt» eine eigene Policy-Aktion. | Request-Ebene mit Vererbung; keine eigene Aktion für «unbestimmt», weil sie ein lockerbarer Mandantenschalter wäre. |
| W4 | `docs/requirements/gap-analyse-entwurf-b.md` GAP-B23 | Empfiehlt zusätzlich eine Inhaltsklasse «Code/strukturiert». | Übernommen werden (d) Grenzen ausweisen und (e) Request-Ebene; (b) Code-Klasse vertagt (Offene Punkte Nr. 3); (a) verworfen. |
| W5 | Charter §13 D1 | Nennt keine Spracherkennung, schliesst nur «vollständige Mehrsprachigkeit» aus. | Vereinfachtes Gate im Demo aktiv, sichtbar gekennzeichnet. |
| W6 | `docs/design/recognizers/names/person-name.md` Abschnitt 6.1 | Die Namensheuristik braucht die Sprache aus einer «vorgelagerten Spracherkennung» (Auslöser «M.», «Me» nur FR) und enthält IT-Auslöser; ein Rule Scanner vor dem Gate kennt die Sprache noch nicht. `finance/iban-ch-li.md` nutzt Kontextwörter je Sprache, laut Annahme dort im MVP ohne Wirkung. Übrige Verzeichnisse (`contact`, `secrets`, `ch` u. a.) sind leer. | Strukturierte Regeln vor dem Gate und sprachunabhängig; Namensheuristik nach dem Gate mit L (R2). IT-Auslöser wirken erst mit dem IT-Ausbau, weil IT-Text vorher gesperrt wird. |
| W7 | `docs/quality/testfaelle/t01-kategorien-de-en-fr.md` | Setzt in V2 eine Policy mit de/en/fr voraus, prüft das Gate aber nicht; ein zu strenges Gate würde T01 brechen. | V1 macht die T01-Fixtures zu Positivfällen des Gates. |
| W8 | Master v0.2 §11 R1.1 «IT-Self-Service» | Mehrdeutig: Italienisch oder Selbstbedienung der IT (AMB-34). | Dieser ADR stützt den IT-Ausbau auf §03, nicht auf §11; Klärung beim Auftraggeber. |
| W9 | `docs/backlog/release-d1-demo.md` Abschnitt 9 | Führt «Sprach-Gate DE/EN/FR (T24)» unter «Nicht in D1» (Folge-Release R1) und hält fest, dass es gegenüber §03 fehlt. | Dieser ADR empfiehlt das vereinfachte Gate in D1, weil D1 echte Anbieter erlaubt. Rückfall ohne Gate: echte Anbieter in D1 abschalten. Entscheid Chefarchitekt/PO (Offene Punkte Nr. 6). |
| W10 | `docs/adr/ADR-017-antwortfilter-und-platzhalter.md` R-17-13 | Nicht unterstützte Sprache in der Antwort ergibt dort `reason: NOT_ANALYZABLE`. | Wie am Eingang `UNSUPPORTED_LANGUAGE` mit `stage: output` (R9), passend zu `api-vertrag.md` und Audit `language_unsupported`. R-17-13 ist anzugleichen. |
| W11 | `docs/ux/ux-konzept.md` Text `blocked.language` | «wird für dieses Modell nicht unterstützt» ordnet die Grenze dem Anbietermodell zu. | Die Grenze liegt in der Erkennung des Gateways (Policy `supported_languages`), nicht im Anbietermodell; Text anpassen (UI-01). |

## Quellen

1. PyPI, `lingua-language-detector`, JSON-Metadaten (Version 2.2.0, Klassifikator «License :: OSI Approved :: Apache Software License»): https://pypi.org/pypi/lingua-language-detector/json, abgerufen 14.12.2026.
2. Master-Spezifikation v0.2, §01, §02, §03, §06, §07, §10, §11.
3. Interne Konzeptdokumente: `docs/architecture/lokale-ki-architektur.md`, `docs/architecture/api-vertrag.md`, `docs/requirements/gap-analyse-entwurf-a.md`, `docs/requirements/gap-analyse-entwurf-b.md`, `docs/requirements/anforderungskatalog-teil-a.md`, `docs/requirements/anforderungskatalog-teil-b.md`, `docs/quality/teststrategie.md`, `docs/quality/testfaelle/t01-kategorien-de-en-fr.md`, `docs/ux/ux-konzept.md`, `docs/security/threat-model.md`, `docs/design/observability/audit-ereignisse.md`, `docs/design/recognizers/names/person-name.md`, `docs/design/recognizers/finance/iban-ch-li.md`, `docs/backlog/release-d1-demo.md`, `docs/adr/ADR-017-antwortfilter-und-platzhalter.md`.

## Offene Punkte

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Italienisch im Pilot | (a) Sperre als nicht unterstützte Sprache; (b) nur lokale Route; (c) Freigabe nach eigenem Benchmark mit Apache-2.0-Profil | (a) bis ein IT-Benchmark mit denselben Kriterien wie DE/EN/FR bestanden ist; Grenze sichtbar ausweisen (Auftraggeber) |
| 2 | Kurztext-Ausnahme (Änderungsvorschlag ÄV-016-01) | (a) strikt: Request ohne bestimmbares Segment sperrt; (b) Request unter Mindestlänge darf passieren, wenn Regeln und Klassifizierer (mit allen freigegebenen Profilen) nichts finden | (a) für MVP und D1; (b) ist eine Lockerung von §03 und nur durch den Auftraggeber nach Messung der Fehlsperrrate zu entscheiden |
| 3 | Inhaltsklasse «Code/strukturiert» | (a) sperren, wenn unbestimmt (Stand dieses ADR); (b) eigene, im Benchmark geprüfte Klasse | (a) im MVP; (b) als Folge-ADR nach Benchmark |
| 4 | Mindestlänge und Abstandsschwelle | Startwert 20 Buchstaben (ANNAHME); Abstand je Erkenner | vor dem Benchmarklauf festlegen, danach nicht ändern; Messwerte ausstehend |
| 5 | Mundart | (a) wie Erkenner urteilt; (b) eigenes Benchmark-Stratum, bei schlechter Güte als «unbestimmt» behandeln | (b) |
| 6 | Sprach-Gate im Demo D1 (W9) | (a) vereinfachtes Gate in D1 aktiv (dieser ADR); (b) Gate erst in R1, dafür in D1 nur der Demo-Anbieter ohne Netzwerk; (c) Gate erst in R1, echte Anbieter trotzdem aktiv | (a); (b) als Rückfall bei Zeitmangel; (c) verworfen, weil sie §03 «Unbekannte Sprache im externen MVP blockieren» und Fail closed für echte Anbieter verletzt (Chefarchitekt/PO) |

## Auswirkungen auf das Backlog

Ticketnummern sind Vorschläge; die Vergabe macht der Integrator.

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| LANG-01 | Port `LanguageGate`, Lifecycle-Schritt nach den Regeln, D1-Adapter (Standardbibliothek), Grund `UNSUPPORTED_LANGUAGE` | PRIV-01 | V1, V2, V3 grün im D1 |
| LANG-02 | MVP-Adapter mit gepinnter Bibliothek, Lizenz- und SBOM-Prüfung | LANG-01, Supply-Chain-Review | Lizenz bestätigt, V1 bis V3 grün |
| LANG-03 | Fixtures für Gate und Antwortfilter (T02, T18, UX-006), Canary-Prüfung | ADR-020 | V1 bis V4, V6 in der Merge-Schranke |
| LANG-04 | Benchmark-Stratum Sprache und Länge, Gate-Fehlannahme- und Fehlsperrrate | LAI-02 | Bericht mit Kennzahlen je Stratum |
| LANG-05 | Italienisch-Ausbau: Profil, Benchmark, Policy-Freigabe als Lockerung | LANG-04, ADR-003 | Kriterien je Sprache erfüllt, Freigabe dokumentiert |
| UI-01 (Ergänzung) | Texte «zu kurz für die Sprachprüfung», «Sprache nicht unterstützt», Hinweis zu Übersetzungen, D1-Kennzeichnung | LANG-01 | Texte nach Hausstil abgenommen |
