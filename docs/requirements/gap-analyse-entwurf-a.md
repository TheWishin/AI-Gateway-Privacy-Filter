# Gap-Analyse Entwurf A — innere Konsistenz, Vollständigkeit, Testbarkeit

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Gap-Analyst (Konsistenz, Vollständigkeit, Testbarkeit) · Bezug: Master-Spezifikation v0.2

## 1. Zweck und Abgrenzung

Dieser Entwurf prüft die Master-Spezifikation v0.2 (Kapitel 01–12 samt «Verbindliche Leitplanken») ausschliesslich auf **innere Konsistenz, Vollständigkeit und Testbarkeit**. Er wird später mit den Befunden der Fach-Tracks zur finalen Gap-Analyse zusammengeführt.

Nicht Gegenstand: Umsetzbarkeits- und Betriebsszenarien (Track gap-b), fachliche Tiefenprüfungen zu Security, lokaler KI und Datenmodell (Fach-Tracks), rechtliche Beurteilung (keine Rechtsberatung; rechtliche Aussagen sind technische Entwürfe).

Die Befunde lösen keine Widersprüche stillschweigend auf. Jeder Befund nennt Optionen, eine Empfehlung und den Entscheider.

## 2. Methodik

1. **Vollständige Lektüre** aller 514 Zeilen; Zerlegung jedes Kapitels in einzelne prüfbare Aussagen (Anforderung, Verbot, Zahl, Bezeichner, Rolle, Feld).
2. **Kreuzvergleich der Bezeichner und Zahlen** über Kapitelgrenzen: Datenklassen (§03 Tabelle) gegen Policy-YAML (§03), Audit-Allowlist (§04) gegen Tabellenentwurf (§05) gegen API (§06) gegen UI-Screens (§07); Limits (§02, §06, §08); Rollen und Scopes (§04, §06).
3. **Traceability-Kette** je Anforderung: P01–P10 und Leitplanken → Request Lifecycle (§02) → API (§06) → Datenmodell (§05) → Test T01–T20 (§10) → Ticket (§11). Fehlende Glieder sind Befunde.
4. **Testbarkeitsprüfung** je Abnahmeaussage: Gibt es Messgrösse, Schwellenwert, Messverfahren, Datenbasis und ein eindeutiges Bestanden/Nicht-bestanden?
5. **Graphprüfung des Backlogs** (§11): deklarierte Abhängigkeiten als gerichteter Graph, Zyklenprüfung, Vergleich mit den impliziten Abhängigkeiten aus den Done-Kriterien und den Phasen S0–S7.
6. **Rollen-Checklisten** aus dem Methodik-Paket ECC 2.2.3 (nur Methodik): `planner` (Erfolgskriterien, Annahmen, Abhängigkeiten, Reihenfolge, unabhängig lieferbare Phasen, Teststrategie je Schritt) und `architect` (System-Design-Checkliste: funktionale und nichtfunktionale Anforderungen, Fehlerbehandlung, Betrieb).

Grenzen dieser Prüfung: Es wurde nichts gemessen und kein Code ausgeführt. Aussagen über Drittprodukte werden hier bewusst nicht als Fakten verwendet, mit einer Ausnahme (Parameterliste in GAP-A44, mit Quelle und Abrufdatum); wo eine Annahme über übliches Verhalten Dritter einfliesst, ist sie als "Annahme" markiert. Die Zahlenangaben in GAP-A30 und GAP-A43 sind nachgerechnet (Rechenweg jeweils angegeben). Wörtliche Zitate aus der Spezifikation stehen in «…» (Auslassungen mit …); eigene Benennungen, Lesarten und vorgeschlagene Testfälle stehen in "…".

Die sieben Aufzählungspunkte «Verbindliche Leitplanken» werden in diesem Dokument als **LP1–LP7** bezeichnet (Arbeitsbezeichnung dieser Analyse, in der Reihenfolge der Spezifikation: LP1 Modell klassifiziert nur, LP2 Deny by default, LP3 kein Rohtextspeicher, LP4 Mandantentrennung/Policy-Versionen/Autorisierung, LP5 keine Vollständigkeitsversprechen, LP6 MVP-Scope, LP7 nur synthetische Daten).

## 3. Schweregrade und Kategorien

| Schweregrad | Kriterium |
|---|---|
| kritisch | Zwei Spec-Stellen verlangen Unvereinbares oder ein sicherheitsrelevantes Kernverhalten ist unbestimmt; je nach Lesart kann eine Leitplanke verletzt werden. Die betroffene Komponente kann ohne Entscheid nicht begonnen werden. |
| hoch | Betrifft mehrere Komponenten, den API-Vertrag oder das Datenmodell; spätere Korrektur ist teuer. Oder: eine Must-Anforderung bzw. ein Release Gate ist nicht nachweisbar. |
| mittel | Lokale Mehrdeutigkeit oder Lücke; innerhalb eines Tickets oder ADR lösbar, ohne Strukturänderung. |
| niedrig | Redaktionell oder terminologisch; kein Einfluss auf Verhalten, aber Quelle von Missverständnissen. |

Kategorien: **Widerspruch** (zwei Stellen unvereinbar), **Lücke** (erklärtes Ziel ohne Anforderung, Schnittstelle, Datenfeld oder Test), **Mehrdeutigkeit** (mehrere plausible Lesarten), **Nicht testbar** (kein eindeutiges Bestanden-Kriterium), **Terminologie**, **Roadmap** (§11/§12).

## 4. Befundübersicht

| ID | Schweregrad | Kategorie | Befund | Spec-Stellen | Entscheider |
|---|---|---|---|---|---|
| GAP-A01 | kritisch | Widerspruch | Datenklassen der Tabelle und Entitäten im Policy-YAML passen nicht zusammen | §03 Tabelle, §03 Policy-Format, §04 Audit, §05 | Team |
| GAP-A02 | kritisch | Lücke | "Low-Risk-Anwendungsfall" ist der zentrale Freigabemechanismus, aber nirgends definiert oder modelliert | §03, §04, §06, §10 | Auftraggeber + Team |
| GAP-A03 | kritisch | Widerspruch | Schwellenwerte im YAML gegen «Modellkonfidenz ist keine verlässliche Freigabebedingung»; Quelle des Scores und Verhalten unter der Schwelle offen | §03 Classifier, Detektion, Policy-Format | Team |
| GAP-A04 | hoch | Lücke | Resultatschema des Classifiers unvollständig (`risk_flags`, `status`, spanlose Signale) | §03 Detector-Port | Team |
| GAP-A05 | hoch | Lücke | CONFIDENTIAL und mandantenspezifische Regeln: Default ohne Mechanismus | §03 Tabelle, Detektion, §05 | Auftraggeber + Team |
| GAP-A06 | hoch | Mehrdeutigkeit | Lokale Route: keine Defaults; drei konkurrierende Steuergrössen | §03, §05 | Team |
| GAP-A07 | hoch | Lücke | «Plattform-Minimum» ohne Inhalt, Speicherort, Version | §03, §05, §07 | Team + Auftraggeber |
| GAP-A08 | hoch | Mehrdeutigkeit | «Lockerung» und Vier-Augen-Prinzip nicht operationalisiert | §03, §04, §05, §06 | Auftraggeber + Team |
| GAP-A09 | hoch | Lücke | Spracherkennung: Sperrregel ohne Komponente, Verfahren, Test | §03 Detektion, Policy-Format, §10 | Auftraggeber + Team |
| GAP-A10 | hoch | Lücke | Mehrere Gesprächsrunden: Platzhalter «pro Request» gegen clientseitigen Verlauf | §03 Transformation, Output, §06, §07 | Team |
| GAP-A11 | mittel | Mehrdeutigkeit | Egress-Recheck «unabhängig»: Umfang und Prüfmittel offen | §02 Lifecycle 5, §03 | Team |
| GAP-A12 | mittel | Mehrdeutigkeit | Output-Filter: «blockieren oder redigieren», `mode`/`output_mode` ohne Wertebereich | §03 Output, Policy-Format, §10 T04 | Team |
| GAP-A13 | mittel | Mehrdeutigkeit | Normalisierung: welche Textfassung wird geprüft, transformiert, versendet | §03 Detektion, Detector-Port | Team |
| GAP-A14 | hoch | Lücke | Webchat-Authentisierung und Session fehlen im API-Vertrag | §04, §06, §07 | Team |
| GAP-A15 | hoch | Lücke | Control-Plane-API deckt UI-Screens und Must-Funktionen nicht ab | §06, §07, §01 | Team |
| GAP-A16 | hoch | Widerspruch | Fehlervertrag gegen UX; fehlende Fehlercodes; Entscheidungswerte undefiniert | §06 Fehlervertrag, §07, §03 | Team |
| GAP-A17 | hoch | Lücke | Rollen-/Scope-Matrix fehlt; «Scope» fünffach belegt | §04, §05, §06 | Team |
| GAP-A18 | hoch | Widerspruch | Audit-Allowlist, Tabelle `request_events` und Reproduzierbarkeit decken sich nicht | §02 Lifecycle, §04 Audit, §05 | Team |
| GAP-A19 | hoch | Mehrdeutigkeit | «pseudonymer actor_id»: Ableitung und Auflösbarkeit offen | §04, §05, §07, §09 | Auftraggeber + Recht |
| GAP-A20 | hoch | Lücke | Rate- und Budgetlimits ohne Datenmodell, Einheit, Periode, Verhalten | §01 P08, §04, §05, §06 | Auftraggeber + Team |
| GAP-A21 | mittel | Lücke | Grössenlimits nicht aufeinander abgestimmt; Eingabe-Tokenlimit fehlt | §02, §03, §06, §08 | Team |
| GAP-A22 | mittel | Mehrdeutigkeit | Tenant-Auswahl: «explizite Auswahl» gegen «nicht aus Client-Headern» | §01 P02, §06 | Team |
| GAP-A23 | mittel | Lücke | Freigabe von Providern und Routen: Zuständigkeit und Nachweis | §02, §05, §09, §10 T07 | Auftraggeber + Recht |
| GAP-A24 | mittel | Mehrdeutigkeit | Lokale Generationsroute: Must (P05) oder optional (§02) | §01 P05, §02, §10 T15 | Auftraggeber |
| GAP-A25 | mittel | Lücke | Kein clientseitiger System-Role: Zielkonflikt mit «kompatible API»; Systemvorlage ohne Modell | §01, §06 | Auftraggeber + Team |
| GAP-A26 | mittel | Mehrdeutigkeit | Preview, Dry-run, Simulation, Verbindungstest: vier Mechanismen ohne Abgrenzung | §01 P10, §03, §06, §07 | Team |
| GAP-A27 | mittel | Lücke | Retention und Löschung unvollständig spezifiziert | §04, §05, §09 | Auftraggeber + Recht |
| GAP-A28 | hoch | Nicht testbar | Anforderungskatalog P01–P11 zu grob für das Gate «Alle Must-Anforderungen» | §01, §10 | Team |
| GAP-A29 | hoch | Lücke | Abdeckungslücken zwischen Must-Anforderungen und T01–T20 | §01, §04, §10 | Team |
| GAP-A30 | hoch | Nicht testbar | Benchmark-Abnahmekriterien nicht eindeutig | §03 Modellvergleich, §10 | Team + Auftraggeber |
| GAP-A31 | hoch | Mehrdeutigkeit | T01: feste Abnahme für probabilistische Erkennung, Art des Testsatzes offen | §10 T01, Benchmark, §11 S2 | Team |
| GAP-A32 | mittel | Nicht testbar | Technische Ziele ohne Messdefinition | §07, §08, §10 T11 | Team + Auftraggeber |
| GAP-A33 | mittel | Nicht testbar | Metrik «falsch positive Entscheidungen» ohne Erhebungsweg | §01, LP3 | Auftraggeber + Team |
| GAP-A34 | mittel | Widerspruch | Vier Gate-Definitionen, uneinheitliche Begriffe; Evidence im Repo | §04, §08, §10, §11, §12 | Auftraggeber |
| GAP-A35 | hoch | Roadmap | Done-Kriterien verweisen auf Tests, die spätere Tickets voraussetzen | §11 Backlog, §10 | Team |
| GAP-A36 | hoch | Roadmap | Fehlende und verkehrte Abhängigkeiten im Backlog | §11 | Team |
| GAP-A37 | hoch | Roadmap | Fehlende Tickets für spezifizierte Funktionen | §11, §01–§10 | Team |
| GAP-A38 | mittel | Roadmap | Reihenfolge Spike, Discovery, ADRs widersprüchlich; ADR-Liste unvollständig | §02 ADRs, §11, §12 | Team + Auftraggeber |
| GAP-A39 | mittel | Roadmap | On-Prem: gleichzeitig Must, optional, vor Build und nach MVP | §01 P09, §02, §08, §10, §11 | Auftraggeber |
| GAP-A40 | niedrig | Terminologie | «Telemetrie», «Fallback», «Cache» mit wechselnder Reichweite | LP2, §02, §04, §08, §10 T18, §12 | Team |
| GAP-A41 | niedrig | Terminologie | Redaktionelle Unstimmigkeiten (README-Verweis, «IT», Reidentifikation, Hochrisikobegriffe) | Kopf, §01, §03, §11, §12 | Team |
| GAP-A42 | niedrig | Lücke | Architekturdiagramm weicht von Lifecycle und Trust Boundaries ab | §02 | Team |
| GAP-A43 | mittel | Widerspruch | Verfügbarkeitsziel 99.5 % monatlich gegen RTO ≤ 4 h | §02 Lifecycle 3, §04, §08 | Auftraggeber + Team |
| GAP-A44 | mittel | Lücke | Zulässige Request-Parameter der Chat-Schnittstelle nicht aufgezählt; texttragende Nebenfelder ungeregelt | §02 Lifecycle 2 und 4, §06 | Team |
| GAP-A45 | mittel | Mehrdeutigkeit | Modellvergleich: Nicht-LLM-Alternative Pflicht oder optional; Verhältnis zu P03 | §01 P03, LP1, §02, §03, §12 | Auftraggeber + Team |
| GAP-A46 | mittel | Roadmap | Zeitplan: «12–16 Wochen» gegen Phasentabelle; S0-Umfang gegen «Aufwände nach Discovery schätzen» | §01, §04, §11 | Auftraggeber + Team |

## 5. Detailbefunde

### 5.1 Privacy- und Policy-Engine (§03)

#### GAP-A01 — Datenklassen und Policy-Entitäten passen nicht zusammen (kritisch, Widerspruch)
- **Spec-Stellen:** §03 Tabelle: Klassen `SECRET, HIGH_RISK, CH_ID, FINANCIAL, CONTACT, PERSON, CONFIDENTIAL, UNKNOWN`. §03 Policy-Format: Regeln für `SECRET, CH_AHV, HIGH_RISK, PERSON, EMAIL, IBAN`. §03 Transformation: Platzhalter `[EMAIL_1]`. §04 Audit: «Kategorienzählung». §05: `model_routes.data_class_limit`, `request_events.category_counts`.
- **Befund:** `CH_AHV`, `EMAIL`, `IBAN` kommen in der Tabelle nicht vor; `CH_ID`, `FINANCIAL`, `CONTACT`, `CONFIDENTIAL` kommen im YAML nicht vor. Für Telefon, Adresse, Karten, Kontonummern, «andere behördliche Identifikatoren» und CONFIDENTIAL enthält das Beispiel keine Regel. Offensichtlich existieren zwei Ebenen (Datenklasse, Entitätstyp), die Zuordnung ist aber nirgends festgelegt. Unklar ist auch, auf welcher Ebene `category_counts`, `data_class_limit` und Benchmark-Kategorien (§10) zählen. Einschränkung: Das YAML ist als «Policy-Format (illustrativ)» überschrieben; die fehlenden Regeln allein wären deshalb kein Widerspruch. Der Befund stützt sich darauf, dass ein normatives Schema und die Zuordnung der beiden Ebenen überhaupt fehlen. §02 Lifecycle 4 sagt zwar «Unbekannte/unsichere Kategorien nach Policy behandeln», das Policy-Beispiel hat dafür aber nur die Schalter `uncertain` und `unknown_content`; ob diese auch einen erkannten Entitätstyp ohne eigene Regel erfassen, ist nicht festgelegt.
- **Auswirkung:** Policy-Compiler, Audit-Schema, Routenfreigabe, Benchmark-Annotation und UI-Anzeige würden auf unterschiedlichen Kategoriensystemen aufbauen. Fehlt eine Regel für einen Entitätstyp, ist das Verhalten unbestimmt (ALLOW durch Auslassung wäre ein Verstoss gegen LP2).
- **Optionen:** (a) nur Klassen, Policy-Regeln auf Klassenebene; (b) zweistufige Taxonomie: Entitätstyp → genau eine Datenklasse, Regeln auf Klassenebene mit optionaler Verschärfung je Entitätstyp; (c) nur Entitätstypen, Klassen als reine Dokumentation.
- **Empfehlung:** (b). Verbindliche Zuordnungstabelle als versioniertes Artefakt in `packages/contracts`; Policy-Validierung verlangt, dass jede Klasse eine Aktion hat (fehlende Regel = Ablehnung der Policy, nicht ALLOW). `category_counts` zählt Entitätstypen, `data_class_limit` referenziert Klassen.
- **Backlog-Folge:** neues Arbeitspaket "Taxonomie und Policy-Schema" vor POL-01 und PRIV-01; ADR-Kandidat.

#### GAP-A02 — "Low-Risk-Anwendungsfall" undefiniert (kritisch, Lücke)
- **Spec-Stellen:** §03 Tabelle UNKNOWN: «nur für freigegebene Low-Risk-Anwendungsfälle nach Policy; sonst BLOCK». §03 Verarbeitungsstrategie 4: «ALLOW innerhalb freigegebener Low-Risk-Workflows». §03 YAML: `unknown_content: block_unless_approved_low_risk_use_case`. §04: «Low-Risk-Scope». §06: «explizit erlaubte lokale Low-Risk-Textvorschau». §10: «Pilot nur freigegebene Low-Risk-Workflows».
- **Befund:** Fast jeder Text besteht überwiegend aus Inhalt ohne Treffer. Wenn dieser Resttext «UNKNOWN» ist, wird ohne freigegebenen Anwendungsfall jede Anfrage gesperrt. Damit ist der Anwendungsfall der eigentliche Freigabeschalter des Produkts. Es fehlen: Definition, Kriterien für "low risk", Freigabeinstanz, Datenmodell (keine Tabelle in §05), API (kein Feld und kein Endpunkt in §06), UI (kein Screen in §07), Test (kein T-Fall) und Ticket (§11). Drei Bezeichnungen (Anwendungsfall, Workflow, Scope) stehen nebeneinander.
- **Auswirkung:** Kernverhalten "wann darf Text ohne Treffer extern gesendet werden" ist unbestimmt. Ein frei wählbares Clientfeld wäre ein Bypass; ohne Mechanismus bleibt nur "alles sperren" oder "alles erlauben".
- **Optionen:** (a) Anwendungsfall als serverseitig gebundenes Objekt (Servicekonto bzw. Webchat-Profil → Use Case → Route, Systemvorlage, Policy); (b) Anwendungsfall implizit = Tenant mit aktiver Policy (ein einziger Use Case je Tenant im MVP, vertraglich bestätigt); (c) Client deklariert den Use Case je Request, Server prüft gegen Allowlist.
- **Empfehlung:** Für den MVP (b) als bewusst einfache Stufe, datenmodellseitig bereits als eigenes Objekt mit ID und Freigabevermerk angelegt, sodass (a) ohne Migration der Bedeutung folgen kann. (c) nur als Auswahl aus serverseitig freigegebenen Einträgen, nie als Freitext. Definitionsvorschlag siehe Abschnitt 7. (Abschnitt 10, Frage 1 stellt dieselbe Entscheidung aus Sicht des Auftraggebers; die dortigen Optionsbuchstaben sind eigenständig: dortige Option (a) entspricht hier (b).)
- **Backlog-Folge:** neues Ticket (Use-Case-Freigabe) vor POL-01; Ergänzung §05, §06, §07; neuer Testfall "Text ohne Treffer ausserhalb freigegebenem Use Case → Block".

#### GAP-A03 — Schwellenwerte gegen Aussage zur Modellkonfidenz (kritisch, Widerspruch)
- **Spec-Stellen:** §03 Classifier: «Selbst gemeldete Modellkonfidenz ist keine verlässliche Freigabebedingung.» §03 Detektion: «heuristischer Treffer mit eigener Konfidenz», «Konfidenz pro Kategorie kalibrieren». §03 YAML: `threshold: 0.35` bis `0.50` für jede Regel, auch für `SECRET` und `CH_AHV`; `uncertain: block`. Beispielresultat des Classifiers ohne Konfidenzfeld.
- **Befund:** Ein Schwellenwert setzt einen Score je Treffer voraus. Für LLM-Treffer gibt es laut Beispielschema keinen, und ein selbst gemeldeter wäre laut Spec keine Freigabebedingung. Für Regeltreffer mit bestandener Prüfziffer ist ein Schwellenwert bedeutungslos. Nicht festgelegt ist, was mit einem Treffer **unter** der Schwelle geschieht: Verwerfen (dann wirkt die Konfidenz faktisch als Freigabe) oder `uncertain` (dann Block). Für «Ungültige, aber ähnlich aussehende Werte nicht automatisch freigeben» ist die Aktion ebenfalls offen. Einordnung: Die Spec verbietet Konfidenzwerte nicht generell; sie unterscheidet die selbst gemeldete Modellkonfidenz von einer je Kategorie kalibrierten Konfidenz und bezeichnet die Schwellen als «Startwerte». Unvereinbar wird es dort, wo eine Kategorie im MVP nur vom LLM geliefert wird: Für `PERSON` (Schwelle 0.50) gibt es ohne das optionale NER-Modell keine andere Score-Quelle als das Modell selbst, und das Resultatschema sieht keinen Score vor. Für die übrigen Regeln ist es eine Mehrdeutigkeit (Quelle des Scores, Verhalten unter der Schwelle).
- **Auswirkung:** Je nach Lesart entsteht ein Pfad, auf dem ein Modell- oder Heuristikwert einen Treffer stillschweigend entfernt. Das berührt LP1 und LP2. T01/T17 sind ohne diese Festlegung nicht eindeutig auswertbar.
- **Optionen:** (a) Schwellen im MVP streichen: jeder validierte Treffer zählt; (b) Schwellen nur für kalibrierte Nicht-LLM-Quellen (heuristische Regeln, optionale NER-Modelle); LLM-Treffer zählen immer; (c) Treffer unter Schwelle werden zu `uncertain` und folgen dessen Aktion.
- **Empfehlung:** (b), kombiniert mit (c) für die Klassen mit Default BLOCK. Regel: Ein Score darf eine Aktion nur auslösen oder verschärfen, nie einen Treffer unsichtbar machen, ohne dass dies als Entscheidung im Audit gezählt wird. Wenn im MVP keine kalibrierte Quelle eingesetzt wird, gilt (a).
- **Backlog-Folge:** Festlegung im Policy-Schema (GAP-A01); ADR-Kandidat "Konfidenz- und Schwellensemantik"; Testfälle für Treffer unter Schwelle.

#### GAP-A04 — Resultatschema des Classifiers unvollständig (hoch, Lücke)
- **Spec-Stellen:** §03 Beispiel: `{"schema_version":1,"status":"complete","risk_flags":[],"entities":[…]}`. §03 Verarbeitungsstrategie 2: «Lokales LLM erkennt kontextuelle Entitäten, vertraulichen Freitext und Risikosignale».
- **Befund:** Nicht definiert sind: weitere Werte von `status` und deren Wirkung; Wertebereich und Wirkung von `risk_flags`; wie spanlose Befunde (z. B. Text über sensible Umstände ohne Namen, §03: «Freitext über sensible Umstände kann auch ohne Namen personenbezogen sein») in eine Aktion übersetzt werden; Zuordnung eines Treffers zu einer von bis zu 30 Nachrichten; zulässige `type`-Werte.
- **Auswirkung:** HIGH_RISK und CONFIDENTIAL (beide Default BLOCK) hängen an genau diesen undefinierten Feldern. «Schema-validieren, Typen und Wertebereiche prüfen» ist ohne Wertebereiche nicht umsetzbar.
- **Optionen:** (a) `risk_flags` als geschlossene Aufzählung; jedes Flag wirkt wie ein Treffer der zugeordneten Klasse auf den ganzen Text; (b) spanlose Signale verbieten, alles muss als Span kommen; (c) `risk_flags` nur informativ.
- **Empfehlung:** (a). (c) wäre mit dem Default BLOCK für HIGH_RISK nicht vereinbar; (b) ist für semantische Befunde unrealistisch (Annahme, im Local-AI-Spike zu prüfen). Klassifikation je Textfeld einzeln aufrufen oder Feldindex im Schema führen.
- **Backlog-Folge:** Detector-Vertrag (PRIV-01) um vollständiges JSON-Schema ergänzen; T16/T17 um Fälle zu `status` und unbekannten Flags erweitern.

#### GAP-A05 — CONFIDENTIAL und mandantenspezifische Regeln ohne Mechanismus (hoch, Lücke)
- **Spec-Stellen:** §03 Tabelle: CONFIDENTIAL «interne Projektcodes, Geschäftsgeheimnisse, kundenspezifische Muster», Default «BLOCK bei Treffer». §03 Detektion: «Wörterbücher und mandantenspezifische Regeln». §05: «Keine Textpayloads». §01 P03 nennt CONFIDENTIAL nicht. §11 R1.1: «erweiterte Recognizer».
- **Befund:** Für mandantenspezifische Muster gibt es weder Tabelle, API, UI, Test noch Ticket. Ein Wörterbuch vertraulicher Begriffe ist selbst vertraulicher Inhalt und müsste persistiert werden; das Verhältnis zu «Keine Textpayloads» und «Admins sehen keine Rohinhalte» (§02) ist offen.
- **Auswirkung:** Die Klasse hat im MVP einen Default, aber keine Erkennungsquelle ausser dem LLM, für die kein Zielwert existiert (GAP-A30). Die Tabelle weckt eine Erwartung, die der MVP nicht erfüllt.
- **Optionen:** (a) CONFIDENTIAL im MVP nur über LLM-Signal, ausdrücklich als "best effort" dokumentiert; (b) einfache mandantenspezifische Musterliste (Regex/Begriffe) als verschlüsselte Konfiguration im MVP; (c) Klasse auf R1.1 verschieben.
- **Empfehlung:** (a) für den MVP mit klarer Grenzdokumentation; (b) als früher Ausbau, weil deterministisch testbar. Entscheid durch Auftraggeber, da Pilotnutzen betroffen.
- **Backlog-Folge:** Grenzdokument "Erkennungsgrenzen"; Ticket für mandantenspezifische Muster (Release-Zuordnung offen).

#### GAP-A06 — Lokale Route und Geltungsbereich einer Policy (hoch, Mehrdeutigkeit)
- **Spec-Stellen:** §03 Titel: «Datenklassen und Standardregeln für externe Route». §03: «Lokale Route ist keine pauschale Ausnahme: eigene freigegebene Policy». §03 YAML: `route: external-approved`. §05: `policy_activations.scope_id`, `model_routes.data_class_limit`, Index «aktive Version/Scope eindeutig».
- **Befund:** Für die lokale Route fehlen Defaults. Ob eine Policy genau eine Route, einen Routentyp oder einen Tenant betrifft, ist offen; `route` im YAML, `scope_id` der Aktivierung und `data_class_limit` der Route steuern dasselbe aus drei Richtungen. Bei Konflikt ist keine Rangfolge definiert.
- **Auswirkung:** Die effektive Policy (§02 Lifecycle 3) ist nicht eindeutig berechenbar; T09 («konsistente Policy-Version») hat kein eindeutiges Soll.
- **Optionen:** (a) Aktivierung je (Tenant, Routentyp extern/lokal); (b) Aktivierung je (Tenant, Route); (c) eine Policy je Tenant mit Abschnitten je Routentyp.
- **Empfehlung:** (a) im MVP; `data_class_limit` als zusätzliche, nur einschränkende Allowlist der Route. Effektive Entscheidung = strengste aus Plattform-Minimum, Tenant-Policy, Routen-Allowlist.
- **Backlog-Folge:** Policy-Schema und Datenmodell (`policy_activations`) präzisieren; Defaults für lokale Route festlegen.

#### GAP-A07 — «Plattform-Minimum» ohne Inhalt, Ort und Version (hoch, Lücke)
- **Spec-Stellen:** §03: «Plattform-Minimum kann nicht durch Tenant-Regeln abgeschwächt werden.» §07: «Plattform-Mindestregeln nicht editierbar.» §05: `policies` nur mit `tenant_id`. §04 Audit-Allowlist: nur `policy_version`.
- **Befund:** Welche Regeln das Minimum bilden, wo es gespeichert ist, wer es ändert und wie seine Version in Entscheidungen einfliesst, ist nicht spezifiziert. Kein Test prüft die Nichtabschwächbarkeit.
- **Auswirkung:** LP4 verlangt «reproduzierbare Policy-Versionen». Ändert sich das Minimum, ändert sich das Verhalten bei gleicher Tenant-Policy-Version; das Audit kann dies nicht belegen.
- **Optionen:** (a) Minimum als Code-Konstante, Version = Release-Version; (b) Minimum als plattformweit versionierter Datensatz ausserhalb der Tenant-Tabellen; (c) Minimum als Vorlage, die in jede Tenant-Policy kopiert wird.
- **Empfehlung:** (a) für den MVP (einfach, reviewbar), mit `platform_baseline_version` in jedem Audit-Ereignis; (b) erst bei Bedarf.
- **Backlog-Folge:** Inhalt des Minimums als Anforderung festlegen; Audit-Feld ergänzen (GAP-A18); Testfall "Tenant-Policy schwächer als Minimum wird abgelehnt".

#### GAP-A08 — «Lockerung» und Vier-Augen-Prinzip nicht operationalisiert (hoch, Mehrdeutigkeit)
- **Spec-Stellen:** §03: «Vier-Augen-Prinzip für produktive Lockerungen». §04: «Policy admin: Entwurf; zweiter berechtigter Freigeber aktiviert Lockerungen». §06: «policy:approve, getrennte Freigabe bei Lockerung». §07: «Rollback als neue Aktivierung». §05: `policy_activations(… approved_by, active_from, revoked_at)`.
- **Befund:** Es fehlt eine berechenbare Definition, wann Version B gegenüber A eine Lockerung ist (Aktion, Schwelle, Sprachen, Route, `uncertain`, `mode`). Offen sind: Erstaktivierung (Lockerung gegenüber was?), Rollback auf eine frühere, lockerere Version im Notfall, Tenants mit nur einer berechtigten Person (Zielkunden sind laut §01 KMU), und der Nachweis im Datenmodell (nur `approved_by`, kein Antragsteller, kein Lockerungskennzeichen).
- **Auswirkung:** T09 («Approval enforced») ist nicht eindeutig prüfbar. Eine zu enge Definition lässt Lockerungen unbemerkt durch, eine zu weite blockiert jede Änderung.
- **Optionen:** (a) jede Aktivierung braucht zwei Personen; (b) deterministischer Vergleich durch den Policy-Compiler, nicht vergleichbare Änderungen gelten als Lockerung; (c) Lockerung wird vom Antragsteller selbst deklariert.
- **Empfehlung:** (b); (c) ist als Kontrolle ungeeignet. Für Tenants mit einer Person: Auftraggeber entscheidet zwischen "zweite Person zwingend", "Wartefrist mit Benachrichtigung" oder "Freigabe durch Plattformbetreiber auf Kundenauftrag". Definitionsvorschlag in Abschnitt 7.
- **Backlog-Folge:** POL-01 um Vergleichslogik und Datenfelder (`requested_by`, `is_relaxation`, Vergleichsbasis) erweitern; Tests für Erstaktivierung und Rollback.

#### GAP-A09 — Spracherkennung ohne Komponente und Test (hoch, Lücke)
- **Spec-Stellen:** §03 Detektion: «Unbekannte Sprache im externen MVP blockieren», «Italienisch als späterer Ausbau; Sprachmischung separat testen». §03 YAML: `supported_languages: [de, en, fr]`, `unknown_language: block`. §03 Fail closed: «Sprache unbekannt». §02 Lifecycle: kein Schritt zur Spracherkennung.
- **Befund:** Wer die Sprache bestimmt (Bibliothek, Regel, LLM), mit welcher Mindestsicherheit und auf welcher Einheit (Nachricht, ganzer Request), ist nicht festgelegt. Ungeklärt sind kurze Texte, Code, Tabellen, Namen, gemischte Sprache und Schweizerdeutsch. Italienisch, eine Landessprache des Zielmarkts, ist im MVP nicht unterstützt; ob eine erkannte, aber nicht unterstützte Sprache wie eine «unbekannte» gesperrt wird, sagt die Spec nicht ausdrücklich (das YAML kennt nur `unknown_language`, keinen Schalter für nicht unterstützte Sprachen). Bei der naheliegenden Lesart würden italienische Texte auf der externen Route gesperrt. Kein Test T01–T20 verlangt ausdrücklich "unbekannte Sprache → Block".
- **Auswirkung:** Hohe Sperrquote bei legitimen Eingaben oder, bei grosszügiger Erkennung, ungeprüfte Sprachen auf der externen Route. Ticket und Benchmark-Kriterium fehlen.
- **Optionen:** (a) deterministische lokale Spracherkennung je Nachricht mit Mindestlänge; darunter gilt "unbestimmt" mit eigener Policy-Aktion; (b) Spracherkennung durch das Klassifikationsmodell; (c) keine Spracherkennung, stattdessen Benchmark-Nachweis je Sprache und Sperre nur über Policy-Schalter.
- **Empfehlung:** (a); (b) würde das Modell zum Entscheidungsträger über die eigene Zuständigkeit machen (Spannung zu LP1). Verhalten für Italienisch im Pilot durch Auftraggeber festlegen.
- **Backlog-Folge:** neues Ticket Spracherkennung; neuer Testfall; Lifecycle-Schritt ergänzen.

#### GAP-A10 — Platzhalter über mehrere Gesprächsrunden (hoch, Lücke)
- **Spec-Stellen:** §03 Transformation: «Platzhalter pro Request, gleiche Entität im Request konsistent; Kollisionen mit nutzereigenen Platzhaltern erkennen und neutralisieren». §03 Output: «bekannte Platzhalter sind zulässig». §06: «Alle Texte inkl. Verlauf werden geprüft». §07: «Chat-Verlauf nur im Browser-RAM».
- **Befund:** Im Folge-Request sendet der Client Originaltexte der Nutzerin und frühere Antworten, die Platzhalter wie `[PERSON_1]` enthalten. Diese gelten dann als nutzereigene Platzhalter und würden neutralisiert, oder sie kollidieren mit neu vergebenen Nummern. Stabil bleibt die Nummerierung nur, wenn die Erkennung deterministisch ist und die Vergabereihenfolge festgelegt wurde; beides ist nicht spezifiziert. Was «neutralisieren» technisch bedeutet, ist nicht definiert. Assistant-Nachrichten kommen vom Client und sind damit nicht vertrauenswürdig.
- **Auswirkung:** Im Webchat kann sich die Bedeutung von `[PERSON_1]` zwischen zwei Runden ändern (falsche Zuordnung in der Antwort). Kein Test deckt mehrere Runden oder Platzhalterkollisionen ab.
- **Optionen:** (a) deterministische Nummerierung nach erstem Auftreten über den gesamten Request; Platzhalter in Assistant-Nachrichten werden als eigene Token-Klasse erkannt und in die Nummerierung einbezogen; (b) pro Request zufällige, nicht erratbare Platzhalter-Suffixe; alte Platzhalter aus dem Verlauf werden neutral umgeschrieben; (c) MVP ohne Verlauf (nur eine Runde).
- **Empfehlung:** (a) als Zielbild, im Local-AI-Spike zu validieren; (c) als Rückfallposition, falls Stabilität nicht nachweisbar ist.
- **Backlog-Folge:** Anforderung und Tests zu Mehrrunden-Konsistenz in PRIV-02; Entscheidung als ADR-Kandidat.

#### GAP-A11 — Egress-Recheck: Umfang offen (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §02 Lifecycle 5: «Transformieren; unabhängig erneut prüfen.» §03 Verarbeitungsstrategie 5: «ein erneuter Egress-Check untersucht verbleibende Treffer, Platzhalter und sensible Kontexte».
- **Befund:** «Unabhängig» kann heissen: andere Implementierung, nur Regeln, oder vollständige zweite LLM-Klassifikation. Der Begriff «sensible Kontexte» ist undefiniert. Offen ist, ob die finale Provider-Payload inklusive Systemvorlage geprüft wird und was bei einem Fund geschieht (Block oder zweite Transformation).
- **Auswirkung:** Verdoppelung der Inferenzzeit je nach Lesart; Latenzziel (§08) und Testdesign (T01, T08) hängen davon ab.
- **Optionen:** (a) deterministische Regeln plus Platzhalter-Integritätsprüfung auf der finalen serialisierten Payload; (b) vollständige zweite LLM-Klassifikation; (c) zweite, unabhängig implementierte Regelprüfung (andere Bibliothek oder anderes Regelwerk).
- **Empfehlung:** (a): Recheck = deterministische Regeln plus Platzhalter-Integritätsprüfung auf der finalen serialisierten Payload; Fund → Block (keine zweite Transformation). (b) als messbare Option im Spike.
- **Backlog-Folge:** Präzisierung in PRIV-02; ADR-Kandidat.

#### GAP-A12 — Output-Filter: Aktion und Modi offen (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §03 Output: «neue sensible Daten blockieren oder redigieren». §03 YAML: `mode: enforce`, `output_mode: enforce`. §10 T04: «Block/Redaction».
- **Befund:** Wann blockiert und wann redigiert wird, ist offen; ebenso der Wertebereich von `mode` und `output_mode` (welcher Wert ausser `enforce`?), der Umgang mit Platzhaltern, die im Request nicht vergeben wurden, und mit Antworten in nicht unterstützter Sprache.
- **Auswirkung:** T04 («Block/Redaction») hat kein eindeutiges Soll; ein nicht definierter weiterer Wert von `mode`/`output_mode` könnte als nicht erzwingender Modus auf der externen Route gelesen werden (berührt LP2).
- **Optionen:** (a) Output folgt den Klassenaktionen des Inputs, PSEUDONYMIZE wird zu REDACT; (b) jede neue sensible Angabe im Output sperrt die ganze Antwort; (c) eigene Output-Regeln je Policy.
- **Empfehlung:** (a): Output folgt denselben Klassenaktionen wie der Input; PSEUDONYMIZE wird im Output zu REDACT (kein Mapping). Unbekannte Platzhalter werden als Text behandelt und maskiert. Wertebereiche als Enum im Policy-Schema; ein nicht erzwingender Modus ist auf externer Route unzulässig (vgl. «Dry-run nie als externe Bypass-Route»).
- **Backlog-Folge:** Policy-Schema; PRIV-03; T04 präzisieren.

#### GAP-A13 — Normalisierung: geprüfte, transformierte und versendete Textfassung (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §03 Detektion: «NFKC als separate Analyseansicht mit Offset-Mapping», «entferne/erkenne Zero-Width-Zeichen und prüfe alternative Schreibweisen», «Transformiere das Original anhand validierter Spans». §03 Detector-Port: «nimmt nur normalisierte Textfelder». §03 Beispiel: «Unicode-Codepoint-Indizes».
- **Befund:** «entferne/erkenne» lässt offen, ob Zero-Width-Zeichen aus dem versendeten Text entfernt werden. Offsets des Modells beziehen sich auf die normalisierte Ansicht, transformiert wird das Original. Welche Fassung den Provider erreicht, ist nicht gesagt. Die Vorgabe «prüfe alternative Schreibweisen» ist ohne Liste nicht testbar.
- **Auswirkung:** Abweichungen zwischen Analyseansicht und Original führen zu falsch gesetzten oder verfehlten Spans; ohne Zeichen- und Variantenkatalog ist T02 nicht reproduzierbar.
- **Optionen:** (a) drei benannte Fassungen, Versandfassung = Original mit ersetzten Spans und entfernten unsichtbaren Zeichen; (b) Versandfassung = normalisierter Text (kein Rück-Mapping nötig, verändert aber den Nutzertext); (c) Requests mit unsichtbaren Zeichen auf der externen Route grundsätzlich sperren.
- **Empfehlung:** (a): Drei Fassungen benennen (Original, Analyseansicht, Versandfassung) und je Schritt festlegen, welche gilt. Versandfassung = Original mit ersetzten Spans und entfernten unsichtbaren Zeichen; Liste der behandelten Zeichenklassen und Schreibvarianten als Testkatalog zu T02.
- **Backlog-Folge:** Teil des Detector-Vertrags (PRIV-01); eigenes Normalizer-Arbeitspaket.

### 5.2 API, Lifecycle, Datenmodell (§02, §04–§07)

#### GAP-A14 — Webchat-Authentisierung fehlt im Vertrag (hoch, Lücke)
- **Spec-Stellen:** §06: «Auth: `Authorization: Bearer <gateway-token>` (nie Provider-Key)». §04: «OIDC Code + PKCE, keine Tokens im localStorage», «session CSRF-Schutz, sichere Cookies». §07: «CSP, no-store, CSRF und sichere Cookie-Einstellungen».
- **Befund:** Der Vertrag kennt nur Bearer; §04/§07 setzen Cookies und CSRF-Schutz voraus. «gateway-token» ist nicht definiert (API-Key, OIDC-Token oder eigenes Session-Token). Login-, Callback-, Logout- und Session-Endpunkte fehlen in §06. Wie der Webchat `POST /v1/chat/completions` aufruft, ist offen.
- **Auswirkung:** IAM-01, API-01 und UI-01 können nicht konsistent begonnen werden; die Token- und Rollenmatrix (§04 Nachweis) hat keine Grundlage.
- **Optionen:** (a) Session-Cookie über serverseitige Vermittlung (BFF) im Gateway, Bearer nur für Servicekonten; (b) Access-Token nur im Browser-Arbeitsspeicher, Bearer für alle; (c) separates Web-Backend.
- **Empfehlung:** (a), deckt sich mit Arbeitshypothese H5 der Charter und mit den Cookie-/CSRF-Vorgaben der Spec. Entscheidung als ADR.
- **Backlog-Folge:** neues Ticket Webchat-Session/BFF; §06 um Auth-Endpunkte ergänzen; T06 um Session- und CSRF-Fälle erweitern.

#### GAP-A15 — Control-Plane-API unvollständig (hoch, Lücke)
- **Spec-Stellen:** §07 Navigation: «Webchat | Dashboard | Policies | Model Routes | Audit | API Keys | Organisation». §07: «Einladung und OIDC-Login», «Erstellen/Rotieren/Widerrufen», «Filter und autorisierter Export». §04: «Supportzugriff zeitlich begrenzt, mit Kundengenehmigung und Audit». §06 Control-Plane-Tabelle.
- **Befund:** Für folgende spezifizierte Funktionen fehlt ein Endpunkt: Model Routes (nur `provider-configs`), Mitglieder/Einladungen/Teams, Tenant-Anlage, Aktivierungshistorie und Rollback, Policy-Vergleich und Dry-run (P10), Audit-Export (P10), Schlüsselrotation, Auflisten/Löschen von Servicekonten, Ändern/Deaktivieren von Provider-Konfigurationen, Löschaufträge, Supportzugriff, Limits/Budgets (GAP-A20), Systemvorlagen (GAP-A25).
- **Auswirkung:** UI-01 kann nicht gegen den Vertrag gebaut werden; «OpenAPI 3.1 … als verbindlicher Vertrag» (§06) ist unvollständig.
- **Optionen:** (a) vollständiges Endpunktinventar vor API-01, MVP-Zuordnung je Endpunkt; (b) MVP-UI auf die spezifizierten Endpunkte kürzen, übrige Verwaltung vorerst durch den Betreiber nach Runbook; (c) Endpunkte ticketweise ergänzen (Vertrag bleibt dann lange unvollständig).
- **Empfehlung:** (a): Endpunktinventar aus den UI-Screens und Rollen ableiten; je Endpunkt Scope, Audit-Ereignis und Negativtest festlegen; MVP-Zuordnung je Endpunkt entscheiden.
- **Backlog-Folge:** API-Vertragsentwurf als eigenes Arbeitspaket vor API-01; fehlende Tickets siehe GAP-A37.

#### GAP-A16 — Fehlervertrag gegen UX; Entscheidungswerte undefiniert (hoch, Widerspruch)
- **Spec-Stellen:** §06 Fehlerobjekt mit `code`, `message`, `request_id`. §06: «403 FORBIDDEN/POLICY_BLOCKED». §07: «Zeige Kategorien und verständlichen Hinweis ohne Rohwerte.» §06: Header `X-Privacy-Decision`. §03 Fail closed: «Antwort sperren und Ereignis dokumentieren».
- **Befund:** (1) Die UI soll Kategorien zeigen, das Fehlerobjekt enthält keine. (2) Derselbe Status 403 für fehlende Berechtigung und für Inhaltssperre. (3) Kein Code für: gesperrte Antwort nach Provideraufruf, Audit nicht verfügbar, Budget erschöpft, nicht unterstützte Sprache, Versionskonflikt (`If-Match`). (4) Werte von `X-Privacy-Decision` und die Aggregation mehrerer Aktionen zu einer Request-Entscheidung sind nicht definiert (die Rangfolge «BLOCK > REDACT > PSEUDONYMIZE > ALLOW» ist als Ordnung der Aktionen genannt, ihre Anwendung aber nur für überlappende Treffer beschrieben; ein Gesamtwert je Request ist nicht definiert).
- **Auswirkung:** Clients können Sperre und Rechtefehler nicht unterscheiden; Webchat-Zustände `blocked`/`error` (§07) sind nicht ableitbar; T04/T10/T14 haben kein eindeutiges Soll für den Statuscode.
- **Optionen:** (a) eigene Codes bei gleichem HTTP-Status, Fehlerobjekt um `category_counts` erweitert; (b) eigener HTTP-Status für Inhaltssperren (z. B. 422); (c) HTTP 200 mit Sperrhinweis im Antwortobjekt.
- **Empfehlung:** (a) mit vollständigem Codekatalog; (c) verwerfen, weil ein Client eine Sperre als Erfolg verarbeiten würde. Request-Entscheidung = stärkste angewandte Aktion.
- **Backlog-Folge:** Fehlerkatalog im API-Vertrag; Ergänzung der Tests.

#### GAP-A17 — Rollen-/Scope-Matrix fehlt; «Scope» fünffach belegt (hoch, Lücke)
- **Spec-Stellen:** §04 Rollen: Platform operator, Tenant owner, Policy admin, Auditor, Member, Service account. §04 Nachweis: «Token- und Rollenmatrix». §05: `memberships(tenant_id, identity_id, role, status)`. §06: Scopes `policy:read` … `provider:manage`; Preview: «separater Scope».
- **Befund:** Keine Zuordnung Rolle → Scopes. Kein Scope für Chat, Modelle und Preview benannt. `role` ist einwertig (eine Person als Policy admin **und** Auditor?). Der Platform operator ist kein Tenant-Mitglied und im Modell nicht abgebildet. «Scope» bezeichnet API-Berechtigung, `policy_activations.scope_id`, `deletion_jobs.scope`, «Low-Risk-Scope» und «Pilot-Scope».
- **Auswirkung:** T06 («falscher Scope») ohne Sollmatrix nicht vollständig; Vier-Augen-Prüfung (GAP-A08) nicht ableitbar.
- **Optionen:** (a) feste Rollen mit normativer Scope-Zuordnung, mehrere Rollen je Mitgliedschaft möglich; (b) feste Rollen, genau eine je Mitgliedschaft; (c) frei kombinierbare Scopes je Mitglied ohne Rollenbegriff.
- **Empfehlung:** (a) oder (b) nach Entscheid zu Mehrfachrollen; Matrix Rolle × Scope × Endpunkt als normatives Artefakt; Mehrfachrollen je Mitgliedschaft entscheiden; Begriff «Scope» auf API-Berechtigungen beschränken, übrige Verwendungen umbenennen (Abschnitt 7).
- **Backlog-Folge:** Arbeitspaket Berechtigungsmodell vor IAM-01.

#### GAP-A18 — Audit-Allowlist, `request_events` und Reproduzierbarkeit (hoch, Widerspruch)
- **Spec-Stellen:** §04: «request_id, tenant_id, pseudonymer actor_id, Zeit, policy_version, action, Kategorienzählung, route, status, latency, Tokens/Kosten sofern verfügbar». §05 `request_events`: `… event_type, actor_ref, policy_id, route_id, decision, category_counts, status, latency_ms, created_at`. §03: «Modell- und Runtime-Version, Digest, Schema- und Prompt-Version pinnen». §02 Lifecycle 8: «Auditabschluss schreiben». §04: «Bei Auditstart nicht verfügbar keine externe Anfrage».
- **Befund:** (1) Tokens/Kosten stehen in der Allowlist, aber nicht in der Tabelle `request_events` (nur aggregiert in `usage_daily`). Eine Allowlist erlaubt und verpflichtet nicht; schwerer wiegt die Gegenrichtung: `request_events` führt mit `event_type` ein Feld, das die Allowlist nicht nennt, und der Inhalt von `admin_events.safe_metadata` ist nicht festgelegt. (2) `policy_version` gegen `policy_id`, `action` gegen `decision`: Benennung uneinheitlich. (3) Modell-Digest, Prompt-, Schema-, Regelwerks- und Plattform-Minimum-Version fehlen in beiden; ohne sie ist eine Entscheidung nicht einer Konfiguration zuordenbar. (4) `event_type` ohne Wertebereich. (5) Der Lifecycle nennt keinen Schritt «Auditstart», obwohl §04 und T03/T14 ihn voraussetzen. (6) Offen ist, ob gesperrte Requests und abgelehnte Authentisierungen ein Audit-Ereignis erzeugen und was gilt, wenn das Audit bei einem ohnehin gesperrten Request nicht verfügbar ist. (7) P02 verlangt Teamzuordnung, das Audit führt kein Team.
- **Auswirkung:** «Entscheidungen nachvollziehbar» (Auftrag) und LP4 sind mit dem Entwurf nicht belegbar; AUD-01 hat kein eindeutiges Schema.
- **Optionen:** (a) ein normatives Schema, Allowlist = Tabellenspalten = Exportspalten; (b) Allowlist als Obermenge, Tabelle als dokumentierte Teilmenge; (c) Versionsfelder nicht je Ereignis, sondern über eine referenzierte, unveränderliche Konfigurations-Momentaufnahme.
- **Empfehlung:** (a), für die Versionsfelder ist (c) eine zulässige Umsetzungsvariante: Ein einziges normatives Audit-Schema (Allowlist = Tabellenspalten = Exportspalten) mit Ereignistypen `started`, `blocked`, `completed`, `failed_after_send`; Versionsfelder ergänzen; Lifecycle um Auditstart vor Schritt 6 ergänzen.
- **Backlog-Folge:** AUD-01 präzisieren; Abgleich mit Datenmodell-Track.

#### GAP-A19 — «pseudonymer actor_id» (hoch, Mehrdeutigkeit)
- **Spec-Stellen:** §04: «pseudonymer actor_id». §05: `actor_ref`. §09: «Unterstützung für Auskunft/Löschung über vorhandene Metadaten». §01: «keine verdeckte Mitarbeitendenüberwachung». §07: «keine individuellen Produktivitätsprofile». §06: Audit-Filter «Zeit/Action/Route».
- **Befund:** Ableitung, Stabilität und Auflösbarkeit des Pseudonyms sind nicht definiert. Auskunft und Löschung je Person verlangen Auflösbarkeit; der Überwachungsschutz verlangt deren Begrenzung. Ist `actor_ref` schlicht die Identity-ID, ist es ein direkter Identifikator. Kategorienzählung je Actor erlaubt Rückschlüsse auf individuelles Verhalten.
- **Auswirkung:** Datenschutzrelevante Grundentscheidung mit Folgen für Datenmodell, Rollen und Kundendokumentation.
- **Optionen:** (a) zufällige, stabile Kennung je Mitgliedschaft, Auflösung nur mit eigenem Scope und protokolliertem Zugriff; (b) periodisch rotierendes Pseudonym (keine Langzeitprofile, Auskunft nur innerhalb der Periode); (c) kein Actor im Audit, nur Team/Servicekonto.
- **Empfehlung:** (a) als technischer Entwurf; rechtliche Beurteilung der Auskunfts- und Überwachungsfragen vor Pilot (kein Rechtsrat). Definitionsvorschlag in Abschnitt 7.
- **Backlog-Folge:** ADR-Kandidat; Ergänzung Rollenmatrix (Auflösungs-Scope).

#### GAP-A20 — Rate- und Budgetlimits ohne Modell (hoch, Lücke)
- **Spec-Stellen:** §01 P08: «Rate-/Budgetlimits». §04: «tenantbezogene Quoten». §10 T11: «parallele Budgets … Limits atomar». §05: `usage_daily(… estimated_cost_minor, currency)`; keine Tabelle für Limits. §06: «Usage nur wenn Provider liefert, sonst weglassen».
- **Befund:** Nicht festgelegt: Einheit (Requests, Tokens, Währung), Periode, Bezug (Tenant, Team, Servicekonto, Person), Verhalten bei Erschöpfung (Statuscode), Vorreservierung von `max_tokens` für atomare Budgets, Herkunft der Preise für `estimated_cost_minor`, Verhalten wenn der Provider keine Usage liefert. Konfigurationstabelle und Endpunkt fehlen.
- **Auswirkung:** P08 ist Must, T11 ohne Sollwerte nicht prüfbar; COST-01 nicht schätzbar.
- **Optionen:** (a) Request- und Tokenlimits je Tenant und Servicekonto, Kosten nur als Schätzanzeige; (b) harte Währungsbudgets mit gepflegter Preistabelle und Vorreservierung; (c) nur technisches Rate-Limit, keine Budgets im MVP (P08 müsste dafür angepasst werden).
- **Empfehlung:** (a): MVP auf Request- und Tokenlimits je Tenant und Servicekonto beschränken; Währungsbudgets nur als Anzeige (Schätzung) bis eine Preisquelle definiert ist. Auftraggeber entscheidet, ob harte Kostenbudgets Pilotbedingung sind.
- **Backlog-Folge:** Datenmodell und API für Limits; COST-01 aufteilen (Rate-Limit, Budget, Usage).

#### GAP-A21 — Grössenlimits nicht aufeinander abgestimmt (mittel, Lücke)
- **Spec-Stellen:** §02: «Bodylimit (64 KiB)», «Limit für Kontext und Tokens». §06: «max_tokens ≤ 2048, Nachrichten ≤ 30, Payload ≤ 64 KiB». §03: «bei Überlänge oder Trunkierung blockieren statt stillschweigend abschneiden». §08: «≤ 5 s … bei 2 KiB Text».
- **Befund:** Zulässig sind 64 KiB, das Latenzziel gilt für 2 KiB, die wirksame Obergrenze ist das Kontextfenster des Klassifikationsmodells (unbekannt bis zur Modellwahl). Ein Eingabe-Tokenlimit ist nicht beziffert. Ob Aufteilen in Abschnitte zulässig ist, sagt die Spec nicht; die Vorgabe «bei Überlänge oder Trunkierung blockieren» spricht dagegen. Die Stellen widersprechen sich nicht wörtlich (ein Latenzziel für eine Referenzgrösse ist zulässig); es fehlt die Beziehung zwischen den Limits.
- **Auswirkung:** Requests innerhalb des dokumentierten Limits können systematisch mit 503/Block enden; das Latenzziel sagt nichts über den zulässigen Maximalfall.
- **Optionen:** (a) aus der Modellwahl abgeleitetes Prüflimit, Bodylimit darauf abgestimmt; (b) Segmentierung langer Texte mit Überlappung; (c) 64 KiB beibehalten und Überlänge als dokumentierten Sperrgrund akzeptieren.
- **Empfehlung:** (a), (b) nur nach ADR: Ein abgeleitetes, dokumentiertes Prüflimit (Zeichen bzw. Tokens je Request) aus dem gewählten Modell; Bodylimit darauf abstimmen; Latenzziele für Normal- und Maximalfall getrennt angeben. Segmentierung als ADR-Frage (Überlappung, Spans über Segmentgrenzen).
- **Backlog-Folge:** Messauftrag an Local-AI-Spike; Limits im API-Vertrag.

#### GAP-A22 — Tenant-Auswahl (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §01 P02: «aus vertrauenswürdiger Identität, nicht aus Client-Headern». §06: «bei mehreren Tenants nur explizite Auswahl mit serverseitiger Prüfung».
- **Befund:** Wie die explizite Auswahl übertragen wird, ist offen. Ein Header oder Pfadparameter wäre ein Clientwert und muss von der verbotenen Variante abgegrenzt werden.
- **Auswirkung:** Ohne Abgrenzung kann eine Implementierung die Auswahl als Header umsetzen und damit dem Wortlaut von P02 widersprechen; T05 hat für Mehrfachmitgliedschaften kein eindeutiges Soll.
- **Optionen:** (a) Auswahl in der Session gebunden und serverseitig gegen Mitgliedschaften geprüft; (b) Tenant im Pfad oder Header, bei jedem Request gegen Mitgliedschaften geprüft; (c) eine Identität gehört im MVP genau einem Tenant.
- **Empfehlung:** (a). Regel präzisieren: Der Client darf einen Tenant **wählen**, nie **behaupten**; die Wahl wird gegen aktive Mitgliedschaften geprüft und in der Session gebunden. API-Keys sind immer genau einem Tenant zugeordnet.
- **Backlog-Folge:** IAM-01; Negativtest "gewählter Tenant ohne Mitgliedschaft".

#### GAP-A23 — Freigabe von Providern und Routen (mittel, Lücke)
- **Spec-Stellen:** §01 P05: «jeweils explizit freigegeben». §05: `provider_configs(tenant_id, … endpoint_ref, region_claim, approved_at, status)`. §02 Lifecycle 6: «Providervertrag und Modellroute aktiv prüfen; kein automatischer Regionswechsel». §04: «feste Providerendpunkte». §10 T07: «unapproved model/region».
- **Befund:** Wer freigibt (Plattformbetreiber nach §09-Prüfung oder Tenant mit `provider:manage`), ist offen; `approved_by` fehlt. Provider-Konfigurationen existieren nur je Tenant; ein vom Betreiber bereitgestellter Provider ist nicht modelliert. Ob `endpoint_ref` auf einen Plattformkatalog zeigt oder frei wählbar ist, entscheidet über die SSRF-Fläche. «Region» ist eine Angabe (`region_claim`), technisch nicht prüfbar; T07 kann nur den Konfigurationszustand testen.
- **Auswirkung:** Ohne festgelegten Freigeber und Nachweis ist «jeweils explizit freigegeben» (P05) nicht prüfbar; ein frei wählbarer Endpunkt vergrössert die SSRF-Fläche.
- **Optionen:** (a) Katalog des Betreibers plus Aktivierung durch den Tenant; (b) Tenant konfiguriert Endpunkte frei; (c) ausschliesslich der Betreiber konfiguriert Provider.
- **Empfehlung:** (a): Endpunkte nur aus einem vom Betreiber gepflegten Katalog; Freigabe zweistufig (Betreiber: Vertrag/Region dokumentiert; Tenant: Aktivierung). T07 entsprechend umformulieren.
- **Backlog-Folge:** ROUTE-01 und LEG-01 verknüpfen; Datenmodell ergänzen.

#### GAP-A24 — Lokale Generationsroute: Must oder optional (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §01 P05 (Must): «Zwei Adapter: OpenAI-kompatibler externer API-Endpunkt und lokaler OpenAI-kompatibler Inferenzserver». §02: «der optionale lokale Generationsserver». §10 T15: «lokale Route funktionsfähig» (nur on-prem).
- **Befund:** P05 verlangt den lokalen Adapter als Must, §02 nennt den lokalen Generationsserver optional. Das ist kein zwingender Widerspruch (ein Adapter kann Pflicht sein, während der Server dahinter optional bleibt), die Spec sagt aber nicht, welche Lesart gilt. «Inferenzadapter»/«Inferenzserver» bezeichnet sowohl den Klassifikator (P03) als auch die Generierung (P05). Ausser T15 prüft kein Test die lokale Route.
- **Auswirkung:** Umfang von ROUTE-01 und der Tests für die lokale Route ist nicht schätzbar.
- **Optionen:** (a) Adapter-Code Must, Betrieb eines lokalen Generationsmodells optional; (b) lokale Generationsroute wird im MVP betrieben; (c) lokaler Adapter erst nach dem MVP (P05 müsste dafür angepasst werden).
- **Empfehlung:** (a). Klarstellen: Adapter-Code ist Must (gegen Fake getestet), Betrieb eines lokalen Generationsmodells ist Deployment-Option. Begriffe trennen: "Classifier-Adapter" und "Provider-Adapter (extern/lokal)".
- **Backlog-Folge:** P05 aufteilen; Testfall lokale Route mit Fake-Server.

#### GAP-A25 — Kein clientseitiger System-Role: Zielkonflikt mit «kompatible API», Systemvorlage ohne Modell (mittel, Lücke)
- **Spec-Stellen:** §06: «Nur user/assistant-Nachrichten, optionale serverseitig ausgewählte Systemvorlage; kein clientseitiger system/developer-Role im MVP», «begrenzte OpenAI-kompatible Text-Schnittstelle, keine vollständige Kompatibilität behaupten». §01: «Entwickler: kompatible API», «Es reduziert den Integrationsaufwand».
- **Befund:** Die Spec schränkt die Kompatibilität bewusst ein; ein Widerspruch im strengen Sinn liegt deshalb nicht vor, wohl aber ein Zielkonflikt mit dem erklärten Nutzen für Entwickler. Bestehende Anwendungen senden üblicherweise eine System-Nachricht (Annahme, nicht gemessen); sie würden abgelehnt (gemäss Fehlervertrag vermutlich 400 INVALID_REQUEST). Die eigentliche Lücke: Für die Systemvorlage fehlen Datenmodell, Verwaltung, Auswahlregel und die Aussage, ob sie selbst geprüft wird.
- **Auswirkung:** Integrationsaufwand für bestehende Anwendungen; ohne Modell ist die «serverseitig ausgewählte Systemvorlage» nicht umsetzbar.
- **Optionen:** (a) Ablehnung beibehalten, klar dokumentieren; (b) clientseitige System-Nachricht als untrusted Text annehmen, voll prüfen und als User-Kontext weitergeben; (c) Systemvorlagen je Servicekonto durch Admin hinterlegen.
- **Empfehlung:** (a) für den MVP plus (c) als minimaler Mechanismus; Entscheid mit Pilotanforderungen abgleichen. Systemvorlage ist ein naheliegender Bestandteil des Use-Case-Objekts (GAP-A02).
- **Backlog-Folge:** Anforderung "Systemvorlagen"; Hinweis in API-Dokumentation.

#### GAP-A26 — Preview, Dry-run, Simulation, Verbindungstest (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §06: `POST /api/v1/privacy/preview` — «synthetische Testtexte oder explizit erlaubte lokale Low-Risk-Textvorschau; kein Provideraufruf, keine Persistenz». §01 P10: «Dry-run mit synthetischen Testdaten». §03: «Dry-run nie als externe Bypass-Route». §07: «synthetische Simulation», «Verbindungstest mit synthetischem Text», «optional lokale Vorschau».
- **Befund:** Vier Mechanismen ohne Abgrenzung. "Synthetisch" ist technisch nicht durchsetzbar. Die Vorgabe «keine Persistenz» lässt offen, ob ein Metadaten-Audit entsteht (ohne dieses ist Missbrauch als Erkennungsorakel nicht feststellbar). Der Verbindungstest ruft einen echten Provider auf: unter welcher Policy und mit welchem Audit? Der Preview-Pfad steht unter «Data Plane», trägt aber das Präfix `/api/v1` der Control Plane (§02 verlangt getrennte Routen und Netzwerkregeln).
- **Auswirkung:** Überschneidende Implementierungen; Missbrauch der Vorschau als Erkennungsorakel wäre ohne Metadaten-Audit nicht feststellbar; der Verbindungstest wäre ein Versandpfad ohne festgelegte Policy-Prüfung (berührt LP2).
- **Optionen:** (a) ein Vorschau-Mechanismus für alle lokalen Zwecke, Verbindungstest mit festem Testtext; (b) getrennte Endpunkte je Zweck mit eigenen Scopes; (c) Vorschau im MVP nur für Policy-Admins.
- **Empfehlung:** (a): Ein Mechanismus "Vorschau" (volle Pipeline bis vor Egress, Metadaten-Audit, Rate-Limit) für Mitglieder und Policy-Simulation; Verbindungstest mit fest hinterlegtem, nicht editierbarem Testtext. Pfadpräfixe je Ebene festlegen.
- **Backlog-Folge:** API-Vertrag; eigenes Ticket Vorschau/Simulation.

#### GAP-A27 — Retention und Löschung (mittel, Lücke)
- **Spec-Stellen:** §05: `tenants.retention_days`; «Request-/Admin-Audit: 90 Tage … Usage-Aggregate: 12 Monate … Backups: 30 Tage … restore mit erneuter Anwendung von Löschaufträgen»; `deletion_jobs(… scope …)`. §04: «Export in getrennten kontrollierten Speicher».
- **Befund:** Ein einziges Feld `retention_days` für mehrere Fristen. Exportierte Auditkopien unterliegen keiner beschriebenen Löschung. Löschaufträge müssen einen Restore überleben, liegen aber in derselben Datenbank. Wertebereich von `deletion_jobs.scope` fehlt (Tenant, Person?). Kein Test für Fristablauf (T12 nennt nur «tenant deletion»).
- **Auswirkung:** Fristen sind nicht je Datenart einstellbar; nach einem Restore können gelöschte Daten wieder vorhanden sein; exportierte Kopien entziehen sich der Löschung.
- **Optionen:** (a) Fristen je Datenart, Löschprotokoll ausserhalb des wiederherstellbaren Bestands; (b) eine einheitliche Frist je Tenant; (c) feste Plattformfristen, Löschung auf Antrag nur beim Offboarding.
- **Empfehlung:** (a): Fristen je Datenart als eigene Konfiguration; Löschprotokoll ausserhalb des wiederherstellbaren Bestands; Test "Ablauf der Aufbewahrungsfrist" und "Restore wendet Löschaufträge erneut an". Fristen vertraglich und rechtlich abstimmen.
- **Backlog-Folge:** Ticket Löschaufträge/Retention (fehlt in §11); Abgleich Datenmodell-Track.

### 5.3 Testbarkeit und Abnahme (§10)

#### GAP-A28 — Anforderungskatalog zu grob für das Release Gate (hoch, Nicht testbar)
- **Spec-Stellen:** §01 Tabellenkopf «Funktion / Abnahmekriterium». §10: «Alle Must-Anforderungen und T01–T14 sowie T16–T20 bestanden». §01 P09 (Must): «CH-Hosting als Ziel; optional vollständig isoliertes Single-Tenant-Deployment».
- **Befund:** P01–P10 sind Bündel (P03 enthält rund ein Dutzend Einzelanforderungen), Abnahmekriterien fehlen. Sicherheits-, Betriebs-, Datenschutz- und UX-Anforderungen aus §02–§09 tragen keine ID. Eine Must-Anforderung mit «als Ziel» und «optional» hat kein Bestanden-Kriterium.
- **Auswirkung:** Das Gate «Alle Must-Anforderungen … bestanden» ist nicht feststellbar; §12 verlangt «Anforderungen auf Tickets und Akzeptanztests mappen», was ohne atomare IDs nicht geht.
- **Optionen:** (a) atomarer Katalog mit eigenen IDs, P-IDs als Gruppen; (b) P-IDs beibehalten und je P-ID nummerierte Unterpunkte mit Kriterium; (c) Gate nur über Tests definieren und den Bezug auf «Alle Must-Anforderungen» streichen.
- **Empfehlung:** (a): Atomare Anforderungen mit den Präfixen der Charter (`FR-`, `NFR-`, `SEC-`, `PRV-`, `OPS-`, `UX-`, `QA-`) und je einem prüfbaren Kriterium; P-IDs bleiben als Gruppen erhalten.
- **Backlog-Folge:** Requirements-Katalog als Voraussetzung für das Phase-Gate.

#### GAP-A29 — Abdeckungslücken Must → Tests (hoch, Lücke)
- **Spec-Stellen:** §01 P01–P10, LP1–LP7, §04 Spalte «Nachweis», §10 T01–T20.
- **Befund:** Siehe Kreuzmatrix in Abschnitt 6. Wesentliche Lücken: P03 nennt Telefon und Adressen, T01 nicht. Kein Test für den ALLOW-Pfad (unbedenklicher Text passiert unverändert), für Sprachsperre, Plattform-Minimum, Platzhalterkollision, Kodierungs-/Base64-Fälle, Teamzuordnung, Nutzungsübersicht, Policy-Historie, P10 insgesamt. §04-Nachweise ohne T-ID: «Lösch-/Änderungsversuch» (Audit Tampering), «CI-Reports» (Supply Chain), MFA, CSRF.
- **Auswirkung:** Must-Funktionen können das Gate ungetestet passieren; umgekehrt haben T12 und T20 keine Must-Anforderung als Anker.
- **Optionen:** (a) Testkatalog mit neuen IDs erweitern; (b) bestehende Tests T01–T20 um Teilfälle ergänzen (IDs bleiben, Umfang wächst); (c) nicht automatisiert prüfbare Anforderungen über benannte Review-Nachweise abdecken.
- **Empfehlung:** (a), ergänzt um (c) für Dokumentnachweise: Testkatalog um die in Abschnitt 6.2 gelisteten Fälle erweitern (neue IDs ab T21, bestehende IDs unverändert); jede atomare Anforderung erhält mindestens einen Test oder einen benannten Nachweis anderer Art.
- **Backlog-Folge:** QA-Arbeitspaket "Traceability-Matrix" vor Implementierungsstart.

#### GAP-A30 — Benchmark-Abnahmekriterien nicht eindeutig (hoch, Nicht testbar)
- **Spec-Stellen:** §10: «Mindestens 300 annotierte synthetische Texte je DE/EN/FR», «mindestens 100 Treffer pro kritischer strukturierter Kategorie über den gesamten Holdout», «≥ 99 % Recall für standardformatierte AHV/IBAN/Secrets», «≥ 90 % Recall und ≥ 85 % Precision für unterstützte NER-Kategorien», «Nichterfüllung → Kategorie/Route einschränken». §03: «Wähle das kleinste Modell, das die definierten Abnahmekriterien erfüllt».
- **Befund:** (1) «unterstützte NER-Kategorien» nicht aufgezählt. (2) Zählregel offen (exakter Span, Überlappung, je Sprache oder gesamt). (3) Mit 100 Fällen je Kategorie lässt sich ≥ 99 % nicht statistisch belegen: selbst bei 100 von 100 Treffern liegt die einseitige 95-%-Untergrenze bei rund 97 % (exakt 0.05^(1/100) ≈ 0.970; Faustregel 3/n). Für eine Untergrenze von 99 % braucht es mindestens 299 fehlerfreie Fälle (ln 0.05 / ln 0.99 ≈ 298.1); mit der Mindestmenge von 100 je Kategorie wäre das nur erreichbar, wenn AHV, IBAN und Secrets zusammengezählt werden (3 × 100) und kein einziger Fall verfehlt wird. Da die 100 Treffer «über den gesamten Holdout» gelten, die Auswertung aber «pro Kategorie und Sprache» verlangt ist, bleiben bei gleichmässiger Verteilung je Sprache rund 33 Fälle; dort liegt die Untergrenze selbst bei fehlerfreiem Ergebnis bei rund 91 %. (4) Unklar, ob 300 Texte den Holdout oder Holdout plus Calibration meinen. (5) «Start-Ziel» gegen Gate: ob Verfehlen den Release blockiert, ist offen. (6) Für HIGH_RISK, CONFIDENTIAL, Leak-Rate und Injektionsrobustheit fehlen Zielwerte. (7) «standardformatiert» und die Liste der Secret-Formate fehlen.
- **Auswirkung:** Die Modellwahl nach §03 ist nicht entscheidbar; ADR-003 hat keine Entscheidungsregel.
- **Optionen:** (a) Benchmark-Protokoll mit aus der gewünschten Konfidenz abgeleiteten Stichprobengrössen; (b) Zielwerte ausdrücklich als Beobachtungswerte ohne Gate-Wirkung führen; (c) Zielwerte beibehalten, aber als Punktschätzung ohne statistische Aussage dokumentieren.
- **Empfehlung:** (a): Benchmark-Protokoll als eigenes Dokument: Kategorienliste, Zählregel, Stichprobengrössen aus gewünschter Konfidenz abgeleitet, Unterscheidung "Gate" und "Beobachtungswert", Regel bei Verfehlen. Für deterministische Regeln zusätzlich vollständige Fixture-Abdeckung statt Stichprobenstatistik.
- **Backlog-Folge:** Ticket Benchmark-Datensatz und -Protokoll vor PRIV-01.

#### GAP-A31 — T01 deterministisch, Erkennung probabilistisch (hoch, Mehrdeutigkeit)
- **Spec-Stellen:** §10 T01: «E-Mail, Name, IBAN, AHV, Secret, Hochrisiko-Text DE/EN/FR» → «erwartete Transformation/Sperre, kein Original am Fake Provider». §10: «≥ 90 % Recall … für unterstützte NER-Kategorien», «Semantische Hochrisikodaten sind besonders unsicher». §11 S2 Gate: «deterministische Securityfixtures grün».
- **Befund:** T01 verlangt für Namen und Hochrisikotext ein festes Ergebnis, während dieselbe Spec für diese Kategorien eine Fehlquote zulässt. Ob T01 ein kuratierter Fixture-Satz (muss immer bestehen) oder eine Stichprobe ist, bleibt offen; nur bei der Lesart "Stichprobe" stehen T01 und die Benchmark-Zielwerte im Widerspruch. Reproduzierbarkeit der Inferenz (fixe Parameter, gepinnte Version) ist als Testvoraussetzung nicht gefordert.
- **Auswirkung:** Instabiles Merge-Gate oder stillschweigend auf "leichte" Beispiele reduzierter Test.
- **Optionen:** (a) T01 in einen deterministischen und einen modellabhängigen Teil trennen; (b) T01 als kuratierter Fixture-Satz, den das freigegebene Modell vollständig bestehen muss; (c) T01 als Stichprobe mit Toleranzschwelle.
- **Empfehlung:** (a): T01 aufteilen: T01-D (deterministische Regeln, mit Fake-Classifier, Merge-Gate) und T01-M (modellabhängig, gegen Benchmark-Protokoll, Release-Gate mit Toleranzregel). Reproduzierbarkeitsanforderung für die Inferenz aufnehmen.
- **Backlog-Folge:** Testkonzept; CI-Design (kein GPU-Modell im Standard-CI-Lauf, Annahme).

#### GAP-A32 — Technische Ziele ohne Messdefinition (mittel, Nicht testbar)
- **Spec-Stellen:** §08: «99.5 % Gateway-Verfügbarkeit monatlich (Provider separat)», «≤ 5 s für vollständige lokale Privacy-Prüfung bei 2 KiB Text und geringer Parallelität», «dokumentierter Referenzhardware». §10 T11: «kontrollierte Degradation». §07: «WCAG 2.2 AA als Ziel».
- **Befund:** Nicht definiert: ob ein fail-closed 503 bei Classifier-Ausfall als "verfügbar" zählt; was «geringer Parallelität» bedeutet; ob die 5 s Input-Prüfung, Recheck und Output-Prüfung umfassen; Referenzhardware; was «kontrollierte Degradation» konkret heisst; Prüfverfahren für WCAG. Timeout-Werte (Classifier, Provider, Gesamtanfrage) sind nirgends beziffert, obwohl §08 «Hard limits und Timeouts» verlangt und T03, T10 und T16 Timeout-Fälle prüfen.
- **Auswirkung:** Die Ziele sind weder abnehmbar noch als SLO verwendbar; die Timeout-Fälle der Tests haben keine Sollwerte.
- **Optionen:** (a) Messdefinition je Ziel im NFR-Katalog, Werte nach dem Spike; (b) Ziele bis nach dem Modellbenchmark ausdrücklich als unverbindlich kennzeichnen; (c) nur Latenz und Verfügbarkeit definieren, übrige Ziele streichen.
- **Empfehlung:** (a): Je Ziel Messgrösse, Messpunkt, Lastprofil und Auswertefenster festlegen; Verfügbarkeit als "Anteil korrekt beantworteter oder korrekt gesperrter Requests" definieren und Classifier-Ausfall als Nichtverfügbarkeit zählen.
- **Backlog-Folge:** NFR-Katalog; Abgleich mit Performance-Track.

#### GAP-A33 — Metrik «falsch positive Entscheidungen» nicht erhebbar (mittel, Nicht testbar)
- **Spec-Stellen:** §01 Metriken: «falsch positive Entscheidungen». LP3: «keine Rohtexte in Logs, Traces, Fehlern, Analytics, Caches oder Supporttools».
- **Befund:** Ohne gespeicherten Text und ohne Rückmeldekanal kann im Betrieb nicht festgestellt werden, ob eine Sperre falsch war. Ein Rückmeldemechanismus ist nicht spezifiziert.
- **Auswirkung:** Eine der in §01 genannten Metriken ist im Betrieb nicht erhebbar; die Pilotbewertung müsste sich auf Schätzungen stützen.
- **Optionen:** (a) Metrik nur im Benchmark erheben; (b) Rückmeldung "Sperre unzutreffend" als reines Metadatum (Request-ID, Kategorie), ohne Text; (c) Metrik streichen.
- **Empfehlung:** (a) sofort, (b) als kleine MVP-Funktion prüfen; kein Texteinbehalt.
- **Backlog-Folge:** optionales Ticket Rückmeldung; Metrikdefinition anpassen.

#### GAP-A34 — Gate-Definitionen und Begriffe uneinheitlich (mittel, Widerspruch)
- **Spec-Stellen:** §08 «Release Gate», §10 «Release Gates», §11 Phasen-Gates, §12 «Vor Pilot». §04: «Unabhängiger Pentest vor produktivem Pilot». §11: S5 «Release Candidate», S6–7 «Pentest, Fixes, Verträge, begrenzter Pilot». LP7: «bis zur Datenschutz- und Security-Freigabe». §10: «Testberichte und Evidence im Repo, keine Rohdaten».
- **Befund:** Vier Listen mit unterschiedlichem Inhalt; §10 nennt «unabhängiger Security-Review», §04/§12 einen Pentest. Die Reifestufen Pilot, begrenzter Pilot, produktiver Pilot, Release Candidate und MVP sind nicht gegeneinander abgegrenzt. Wer die «Datenschutz- und Security-Freigabe» erteilt, wann und nach welchen Kriterien, fehlt; sie bestimmt aber das Ende der Phase "nur synthetische Daten". Evidence (z. B. Pentest-Fixliste, Fehlerbeispiele) im Repo steht in Spannung zum öffentlichen Repository gemäss Charter.
- **Auswirkung:** Nicht feststellbar, wann welches Gate erreicht ist und ab wann andere als synthetische Daten verarbeitet werden dürfen.
- **Optionen:** (a) eine konsolidierte Gate-Tabelle mit Freigebern; (b) §10 als einzig massgebliche Liste, übrige Stellen als Erläuterung; (c) getrennte Gates je Reifestufe.
- **Empfehlung:** (a), bei Bedarf nach Reifestufen gegliedert: Eine konsolidierte Gate-Tabelle (Gate, Kriterien, Nachweis, Freigeber) und ein Glossar der Reifestufen; Ablageort für sicherheitsrelevante Evidence durch Auftraggeber festlegen (nicht im öffentlichen Repository).
- **Backlog-Folge:** Dokument "Gates und Freigaben"; Entscheid Evidence-Ablage.

### 5.4 Roadmap und Backlog (§11, §12)

#### GAP-A35 — Done-Kriterien setzen spätere Tickets voraus (hoch, Roadmap)
- **Spec-Stellen:** §11 Backlog, Spalte «Done»; §10 Testmatrix.
- **Befund:** PRIV-01 nennt T01, das Policy (POL-01), Transformation (PRIV-02) und einen Versandpfad braucht; ebenso T18–T20 (parallele Tenants, Observability-Canaries, Freigabe). PRIV-02 nennt T03 (Auditstart, braucht AUD-01) und T08 (Redis, Backups, Browser-Storage: COST-01, OPS-01, UI-01). AUD-01 nennt T14 (Versand, braucht ROUTE-01). DB-01 nennt T05 (Jobs, Exporte: spätere Funktionen). OPS-01 nennt T12 (Tenant-Löschung: kein Ticket; Schlüsselrotation: IAM-01/ROUTE-01). PRIV-03 nennt T13 («keine Script-Ausführung»: UI-01).
- **Auswirkung:** Tickets können formal nie «Done» werden, oder Tests werden teilweise als bestanden gewertet. Widerspricht der DoD in §12 («Akzeptanzkriterien erfüllt, Tests grün»).
- **Optionen:** (a) Tests in ticketbezogene Teilfälle zerlegen; (b) Done-Spalte auf ticketeigene Akzeptanzkriterien umstellen, T-IDs nur an Phasen-Gates; (c) Tickets zu grösseren Einheiten zusammenlegen, die einen Test vollständig erfüllen.
- **Empfehlung:** (a): Tests in Teilfälle je Ticket zerlegen (z. B. T08a Logs/Traces, T08b Redis, T08c Backups, T08d Browser) und die Gesamt-ID erst am Integrations-Gate fordern.
- **Backlog-Folge:** Done-Spalte aller Tickets überarbeiten; siehe Abschnitt 8.

#### GAP-A36 — Fehlende und verkehrte Abhängigkeiten (hoch, Roadmap)
- **Spec-Stellen:** §11 Spalte «Abhängigkeit»; «AUD-01 muss spätestens vor erstem echten Provideraufruf abgeschlossen sein».
- **Befund:** Der deklarierte Graph ist zyklenfrei. Sachlich bestehen jedoch: (1) eine Umkehr IAM-01/DB-01 (IAM braucht Tabellen für Identitäten, Mitgliedschaften, Schlüssel; DB-01 ist aber als Nachfolger deklariert) – faktisch ein Zyklus; (2) fehlende Kante AUD-01 → ROUTE-01 trotz der zitierten Regel; (3) fehlende Kante AUD-01 → PRIV-02 (T03); (4) UI-01 ohne ROUTE-01, PRIV-03, COST-01, obwohl Webchat, Model Routes und Dashboard diese brauchen; (5) echte Adapter in ROUTE-01 ohne Kante zu LEG-01 (§12: «echte Adapter nur nach Freigabe»); (6) QA-01 «alle Must» ohne Ticketbezug; (7) der Holdout steckt in QA-01 am Ende, wird aber für PRIV-01 (S2 «Modellbenchmark», T20) gebraucht.
- **Auswirkung:** Reihenfolge und Parallelisierbarkeit werden falsch eingeschätzt; nach dem deklarierten Graph könnte ROUTE-01 vor AUD-01 abgeschlossen werden, was der zitierten Regel widerspricht.
- **Optionen:** (a) Kanten F1–F7 aufnehmen und DB-01 teilen; (b) Tickets entlang vertikaler Slices neu schneiden (§12: «kleine überprüfbare vertikale Slices»); (c) Abhängigkeiten nur auf Phasenebene führen.
- **Empfehlung:** (a): Graph gemäss Abschnitt 8 korrigieren; DB-01 in Basis-Schema und RLS-Kontext teilen; Benchmark-Datensatz vorziehen.
- **Backlog-Folge:** Neufassung des Abhängigkeitsgraphen im Backlog-Dokument.

#### GAP-A37 — Fehlende Tickets (hoch, Roadmap)
- **Spec-Stellen:** §11 Backlog gegen §01–§10.
- **Befund:** Für folgende spezifizierte Inhalte existiert kein Ticket oder nur eine unklare Zuordnung: Rate-Limiting samt Zählerdienst (§02, §08), Health-Endpunkte (§06), Webchat-Session/BFF (GAP-A14), Benchmark-Datensatz (§10), Spracherkennung (§03), Normalizer und Secret-Scanner (PRIV-01 nennt nur «CH-Recognizer»), Vorschau/Dry-run/Policy-Vergleich/CSV-Export (P10), Löschaufträge und Offboarding (§05), Mitglieder/Einladungen/Teams (§07), Observability und Alarmierung (§08; S5 nennt sie, OPS-01 nicht), On-Prem/Offline-Paket (§08, T15), Systemvorlagen (§06), Supportzugriff (§04), Use-Case-Freigabe (GAP-A02), klickbare Demo und synthetischer Prototyp der Discovery (§01).
- **Auswirkung:** Aufwand und Dauer werden unterschätzt; spezifizierte Funktionen fehlen in der Planung oder werden stillschweigend anderen Tickets zugeschlagen.
- **Optionen:** (a) Tickets ergänzen; (b) Funktionen ausdrücklich aus dem MVP nehmen (Scope-Entscheid je Funktion); (c) bestehende Tickets erweitern und neu schätzen.
- **Empfehlung:** (a), je Funktion mit Scope-Entscheid nach (b): Tickets ergänzen (Vorschlagsliste in Abschnitt 8.3) und jedem Ticket Anforderungs-IDs zuordnen.
- **Backlog-Folge:** siehe Abschnitt 11.

#### GAP-A38 — Reihenfolge Spike, Discovery, ADRs (mittel, Roadmap)
- **Spec-Stellen:** §02: «ADRs (vor Build)», ADR-003 «Modellqualität». §02: «Endgültige Modellwahl nach Benchmark». §11: S0 «Interviews, Threat Model, Datenflüsse, ADRs, klickbare Demo», S2 «Modellbenchmark»; Kette DISC-01 → ARCH-01 → SEC-01. §12: «Starte mit einem lokalen Classifier-Spike (4B/8B)», «Erster Sprint: erwartete Lieferobjekte».
- **Befund:** ADR-003 soll vor dem Build stehen, der Benchmark liegt in S2. §12 startet mit dem Spike, §11 macht alles Technische von der Discovery abhängig. «Erster Sprint» in §12 enthält Lieferobjekte aus S0 und S1 der Roadmap. Die ADR-Liste 001–008 deckt mehrere in der Spec selbst als ADR-pflichtig bezeichnete Entscheide nicht ab: Positionsauflösung per Zitat (§03), LiteLLM (§02), Stack (§12), dazu Frontend/Session.
- **Auswirkung:** Unklar, was vor dem Phase-Gate vorliegen muss; ADR-003 kann «vor Build» nur ohne Messwerte entschieden werden.
- **Optionen:** (a) Spikes parallel zur Discovery, ADR-003 zweistufig; (b) strikt sequenziell nach §11 (Benchmark erst in S2, ADR-003 bis dahin offen); (c) Spike vor der Discovery gemäss §12.
- **Empfehlung:** (a): Technische Spikes (Local AI, RLS/Identity) parallel zur Discovery; ADR-003 zweistufig (Vorgehen und Kriterien vorab, Modellwahl nach Benchmark); ADR-Liste erweitern. Das Phasenmodell der Charter (Konzeption vor Implementierung) ist dabei massgebend.
- **Backlog-Folge:** Roadmap-Neufassung; ADR-Register.

#### GAP-A39 — On-Prem-Umfang widersprüchlich (mittel, Roadmap)
- **Spec-Stellen:** §01 P09 (Must): «optional vollständig isoliertes Single-Tenant-Deployment». §02: ADR-008 «Offline-Deployment» vor Build. §08: «On-prem zusätzlich offline install/upgrade test und SBOM für Kunden». §10: «(T15 für on-prem)». §11: «R1.1: … On-prem-Hardening»; kein Ticket.
- **Befund:** On-Prem ist zugleich Must-Bestandteil, optional, ADR-pflichtig vor Build, Release-Gate-Bedingung und Thema nach dem MVP. Ein Ticket fehlt; T15 steht in keiner Done-Spalte von §11.
- **Auswirkung:** Umfang von OPS-01, ADR-008 und des Release Gates (T15) ist nicht bestimmbar.
- **Optionen:** (a) MVP nur Managed SaaS, Architektur on-prem-fähig halten (keine harten Cloud-Abhängigkeiten), T15 als Architekturtest mit Compose; (b) On-Prem als gleichwertige MVP-Lieferform; (c) On-Prem zuerst.
- **Empfehlung:** (a), sofern kein Pilotkunde On-Prem zwingend verlangt. Entscheid durch Auftraggeber.
- **Backlog-Folge:** P09 aufteilen; Ticket "Offline-Fähigkeit nachweisen" oder Verschiebung nach R1.1.

### 5.5 Terminologie und Redaktion

#### GAP-A40 — «Telemetrie», «Fallback», «Cache» (niedrig, Terminologie)
- **Spec-Stellen:** LP2: «Keine ungeprüften Payloads, Telemetrie oder Fallbacks.» §02: «OpenTelemetry nur mit Metadaten-Allowlist». §01 P09: «ohne externe Telemetrie». §12: «unkontrollierte Fallbacks». §04: «circuit breaker». §08: «persistente Prompt-/KV-Caches». §10 T18: «keine Wiederverwendung von History/Cache zwischen Actor- oder Tenant-Kontexten».
- **Befund:** LP2 lässt sich als "keine Telemetrie" oder "keine ungeprüfte Telemetrie" lesen; §02 erlaubt interne Telemetrie mit Allowlist. Ob eine konfigurierte, freigegebene Ausweichroute zulässig ist, bleibt offen. T18 impliziert, dass flüchtige Caches innerhalb eines Kontexts zulässig sein könnten, LP3 verbietet Rohtexte in Caches generell.
- **Auswirkung:** Kein unmittelbarer Verhaltenseinfluss; abweichende Lesarten von LP2 können aber zu unterschiedlichen Entscheiden über interne Observability und Ausweichrouten führen.
- **Empfehlung:** Definitionen: "Telemetrie" = Datenabfluss an Dritte (verboten); "Observability" = interne Metadaten nach Allowlist (erlaubt). Automatische Routenwechsel im MVP generell ausschliessen. Flüchtige Inferenz-Caches: ausschalten, wo möglich; sonst als Restrisiko dokumentieren.
- **Backlog-Folge:** Glossar.

#### GAP-A41 — Redaktionelle Unstimmigkeiten (niedrig, Terminologie)
- **Spec-Stellen und Befund:** (1) §12: «Lies README und alle nummerierten Dokumente vollständig» und «Security-Invarianten aus README/04», während der Kopf sagt, die Datei sei «eigenständig» und benötige keine weiteren Dateien; gemeint sind vermutlich die Leitplanken. (2) §11 R1.1 «IT-Self-Service» gegen §03 «IT als zusätzliche Ausbauvalidierung»: «IT» einmal vermutlich Informatik, einmal Italienisch. (3) §01 P07 «keine automatische Reidentifikation» gegen §03 «keine Reidentifikation» und §05 «Mapping: 0 Tage, flüchtig». (4) Vier Bezeichnungen für eine Datenart: `HIGH_RISK`, «Hochrisikodaten», «besonders schützenswerte Daten», «interne Hochrisikokategorien». (5) Produktname in der Spec ist ein früherer Arbeitstitel; laut Charter gilt "Gateway AI". (6) PSEUDONYMIZE und REDACT unterscheiden sich im MVP nur durch die Form des Platzhalters (typisiert und nummeriert gegen `[REDACTED]`), weil kein Mapping aufbewahrt wird; die Spec definiert den Unterschied nicht, und die Bezeichnung "Pseudonymisierung" für ein Verfahren ohne aufbewahrte Zuordnung ist erklärungsbedürftig.
- **Auswirkung:** Missverständnisse bei der Lektüre und bei der Übernahme in Folgedokumente; kein unmittelbarer Verhaltenseinfluss.
- **Empfehlung:** Bereinigen in der nächsten Spec-Fassung; Begriffe für (4) und (6) mit juristischer Prüfung abgleichen.
- **Backlog-Folge:** Glossar; Spec-Pflege.

#### GAP-A42 — Architekturdiagramm weicht ab (niedrig, Lücke)
- **Spec-Stellen:** §02 Mermaid-Diagramm; §02 Lifecycle 8; §02 Trust Boundaries: «Client, IdP, Gateway, Detector, DB, Secret Store, Provider und Observability»; §08 Baseline: «Ingress (TLS, WAF/Rate-Limit)».
- **Befund:** Im Diagramm fehlen IdP, Observability, Zählerdienst und lokaler Generationsserver. Der Pfad `O --> C` zeigt die Antwort ohne vorherigen Auditabschluss. Der Router schreibt kein Audit. Ein Ingress mit inhaltsprüfender Komponente wäre ein eigener Vertrauensbereich, der in der Liste fehlt.
- **Auswirkung:** Massgebend ist der Lifecycle-Text; das Diagramm kann jedoch als Vorlage gelesen werden, in der die Antwort vor dem Auditabschluss zurückgeht.
- **Empfehlung:** Diagramm im Architekturdokument neu zeichnen und mit Lifecycle nummerngleich halten.
- **Backlog-Folge:** Architektur-Track.

### 5.6 Weitere Befunde (kapitelübergreifend)

#### GAP-A43 — Verfügbarkeitsziel gegen RTO (mittel, Widerspruch)
- **Spec-Stellen:** §08: «99.5 % Gateway-Verfügbarkeit monatlich (Provider separat)», «RPO ≤ 24 h, RTO ≤ 4 h für persistente Metadaten». §02 Lifecycle 3: «Bei Fehler: blockieren.» §04: «Bei Auditstart nicht verfügbar keine externe Anfrage».
- **Befund:** 0.5 % eines Monats sind 3.6 h (30 Tage) bis 3.72 h (31 Tage). Ein einziger Wiederherstellungsfall, der das RTO von 4 h ausschöpft, verbraucht mehr als das gesamte monatliche Ausfallbudget. Ohne Datenbank lädt das Gateway keine Policy und schreibt keinen Auditstart, sperrt also jede Anfrage; ob das als "verfügbar" zählt, ist nicht definiert (GAP-A32).
- **Auswirkung:** Die beiden Ziele sind nach heutigem Wortlaut nicht gleichzeitig zusagbar; ein späteres SLO auf dieser Grundlage wäre im ersten Wiederherstellungsfall verletzt.
- **Optionen:** (a) RTO unter das monatliche Ausfallbudget senken, mit Reserve für weitere Störungen; (b) Verfügbarkeit über einen längeren Zeitraum messen oder Wiederherstellungsfälle ausdrücklich ausnehmen; (c) Verfügbarkeitsziel senken.
- **Empfehlung:** Zusammen mit der Messdefinition aus GAP-A32 entscheiden; bis ein Restore gemessen wurde, beide Werte als unverbindliche Startwerte kennzeichnen. Die Wahl zwischen (a) und (b) ist ein Kosten- und Vertragsentscheid des Auftraggebers.
- **Backlog-Folge:** NFR-Katalog; Abgleich mit Infrastruktur-Track (Restore-Messung in OPS-01).

#### GAP-A44 — Zulässige Request-Parameter nicht aufgezählt (mittel, Lücke)
- **Spec-Stellen:** §06: «Unbekannte Felder und doppelte JSON-Schlüssel ablehnen.», «tools, URLs als Abrufauftrag, Bilder, Dateien, function_call, response_format ausser Text und unbekannte Parameter ablehnen». §02 Lifecycle 2: «Nicht unterstützte Felder ablehnen»; Lifecycle 4: «Alle texttragenden Clientfelder»; Lifecycle 6: «Provideradapter baut neue allowlist-basierte Payload».
- **Befund:** Die Spec nennt abzulehnende Felder, aber keine abschliessende Liste der angenommenen. Belegt sind nur `model`, `messages`, `max_tokens`, `stream` (Beispiel). Offen ist, ob «unbekannt» "dem Gateway unbekannt" oder "in der nachgebildeten Schnittstelle nicht definiert" meint. Die nachgebildete Schnittstelle kennt weitere Parameter, darunter `stop`, `n`, `user`, `metadata` (Quelle: OpenAI API-Referenz "Create chat completion", https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create.md, Abruf 14.12.2026). `stop` (Stoppsequenzen), `metadata` (Schlüssel-Wert-Paare) und das Nachrichtenfeld `name` tragen frei wählbaren Text; `user` ist ein vom Client gesetzter Wert, den die Referenz durch `safety_identifier` und `prompt_cache_key` ablöst (Zweck als Endnutzerkennung: UNVERIFIZIERT (Modellwissen)). Würden diese Felder angenommen, müssten sie nach Lifecycle 4 geprüft werden und dürften den Provider nicht ungeprüft erreichen. Mit `n` grösser als 1 entstehen mehrere Antworten, für die Output-Filter und Abrechnung nicht beschrieben sind. Kein Test verlangt die Ablehnung doppelter JSON-Schlüssel.
- **Auswirkung:** Der OpenAPI-Vertrag ist ohne Positivliste nicht abschliessbar; T07 («unbekannte Felder») hat kein vollständiges Soll; ein angenommenes, aber nicht geprüftes Textfeld wäre ein ungeprüfter Datenpfad (LP2).
- **Optionen:** (a) geschlossene Positivliste (`model`, `messages` mit `role` und `content`, `max_tokens`, `stream: false`), alles andere 400; (b) Positivliste zusätzlich mit reinen Zahlenparametern der Generierung (z. B. `temperature`), keine weiteren Textfelder; (c) weitere Textfelder annehmen und wie Nachrichten prüfen.
- **Empfehlung:** (a) als Start, (b) nach Bedarf der Pilotanwendungen; (c) nicht im MVP. Endnutzerkennungen werden nie an den Provider weitergegeben.
- **Backlog-Folge:** API-Vertragsentwurf (Abschnitt 8.3, API-00); Negativtests je abgelehntem Parameter und für doppelte Schlüssel.

#### GAP-A45 — Modellvergleich: Nicht-LLM-Alternative Pflicht oder optional (mittel, Mehrdeutigkeit)
- **Spec-Stellen:** §02: «ein kleineres spezialisiertes NER-Modell als Vergleich». §03: «Vergleiche LLM 4B, 8B, Regel-Baseline und optional Presidio/NER», «Wähle das kleinste Modell, das die definierten Abnahmekriterien erfüllt». §12: «begründete Entscheidung (inkl. Alternative ohne general-purpose LLM)». §01 P03 (Must): «Hybride lokale LLM- und Regelerkennung». §03 Überschrift: «Lokaler KI-Classifier — verbindliche Implementierung». LP1: «Ein kleines lokales KI-Modell analysiert Inhalte.»
- **Befund:** Der Vergleich mit einem NER-Modell ist in §02 ohne Einschränkung genannt, in §03 «optional», und in §12 ist eine Alternative ohne allgemeines LLM erwartetes Lieferobjekt des ersten Sprints. Nicht gesagt ist, was gilt, wenn diese Alternative im Benchmark besser abschneidet: P03 und die Überschrift in §03 legen ein LLM fest, die Auswahlregel in §03 verlangt das kleinste ausreichende Modell.
- **Auswirkung:** Umfang des Local-AI-Spikes und von T20 ist nicht eindeutig; ein Benchmark-Ergebnis zugunsten eines Nicht-LLM-Verfahrens stünde im Konflikt mit einer Must-Anforderung, ohne dass ein Entscheidweg beschrieben ist.
- **Optionen:** (a) Nicht-LLM-Vergleich ist Pflichtbestandteil des Benchmarks, und P03 wird technologieneutral formuliert ("lokales Klassifikationsmodell"); (b) LLM ist gesetzt, der Vergleich dient nur als Referenzwert; (c) Vergleich bleibt optional.
- **Empfehlung:** (a), weil die Spec selbst die Wahl an gemessene Kriterien bindet; Entscheid durch Auftraggeber, da P03 betroffen ist.
- **Backlog-Folge:** Benchmark-Protokoll (QA-00); Formulierung von P03 im Anforderungskatalog; ADR-003.

#### GAP-A46 — Zeitplan rechnerisch nicht konsistent (mittel, Roadmap)
- **Spec-Stellen:** §11: «12–16 Wochen bis zu begrenztem Pilot als Planungshypothese, keine Zusage», «Aufwände nach Discovery schätzen»; Phasentabelle: S5 (Woche 11–12) «Release Candidate», S6–7 (Woche 13–16) «Pentest, Fixes, Verträge, begrenzter Pilot»; PILOT-01 hängt von QA-01 («Holdout, DAST, unabh. Pentest») ab. §04: «Unabhängiger Pentest vor produktivem Pilot». §01: «Interviewe 10–15 Unternehmen aus mindestens drei Branchen».
- **Befund:** (1) Die Untergrenze von 12 Wochen ist mit der eigenen Tabelle nicht erreichbar: Der Release Candidate liegt am Ende von Woche 12, Pentest und Fixes folgen erst danach, und der Pilot setzt den Pentest voraus. (2) In Woche 13–16 stehen Pentest, Fixes, Verträge und Pilot im selben Feld; für den Pilot selbst ist keine Dauer ausgewiesen. (3) S0 bündelt in zwei Wochen die gesamte Discovery (10–15 Interviews), Threat Model, ADRs, Demo und Reviews; zugleich sollen die Aufwände erst nach der Discovery geschätzt werden, während die Phasen S1–S7 bereits wochengenau feststehen.
- **Auswirkung:** Die Planungshypothese taugt nicht als Grundlage für Zusagen an Pilotinteressenten; die Realisierbarkeit beurteilt Track gap-b.
- **Optionen:** (a) Zeitangabe auf "frühestens nach Abschluss von S6–7" korrigieren und Pilotdauer getrennt ausweisen; (b) Phasenplan erst nach Discovery und Schätzung festlegen, bis dahin nur Reihenfolge und Gates; (c) Pentest vorziehen (verlangt früheren Funktionsstopp).
- **Empfehlung:** (b) mit der Korrektur aus (a); das Phasenmodell der Charter (Konzeption vor Implementierung) ersetzt S0 ohnehin teilweise.
- **Backlog-Folge:** Roadmap-Neufassung im Backlog-Dokument.

## 6. Kreuzmatrix Anforderungen gegen Tests

Legende: **X** = Test prüft die Anforderung direkt; **o** = teilweise oder indirekt; leer = kein Bezug. Zuordnung nach Wortlaut von §10; sie ist eine Interpretation dieser Analyse, weil die Spec selbst keine Zuordnung enthält. P01–P09 sind Must, P10 ist Should und damit nicht Teil des Gates «Alle Must-Anforderungen»; P10 ist der Vollständigkeit halber aufgeführt. P11 (Later) ist nicht enthalten.

### 6.1 Matrix

| Anf. | T01 | T02 | T03 | T04 | T05 | T06 | T07 | T08 | T09 | T10 | T11 | T12 | T13 | T14 | T15 | T16 | T17 | T18 | T19 | T20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | | | | | | X | | | | | | o | | | | | | | | |
| P02 | | | | | X | o | | | | | | | | | | | | o | | |
| P03 | X | X | | | | | | | | | | | | | | X | X | X | | o |
| P04 | X | o | | | | | | | X | | | | | | | | o | | | |
| P05 | | | | | | | X | | | o | | | | | o | | | | | |
| P06 | | | | o | | | o | o | | | o | | X | | | | | | | |
| P07 | | | | X | | | | | | | | | o | | | | | | | |
| P08 | | | o | | | | | o | o | | X | | | o | | | | | | |
| P09 | | | | | | | | | | | | | | | X | | | | o | |
| P10 | | | | | o | | | | | | | | | | | | | | | |
| LP1 | | | | | | | | | | | | | X | | | o | X | | | |
| LP2 | | | X | | | o | X | | | X | | | | | o | X | | | o | |
| LP3 | | | | | | | | X | | | | | | | | | | o | X | |
| LP4 | | | | | X | o | | | X | | | | o | | | | | o | o | |
| LP5 | | | | | | | | | | | | | | | | | | | | |
| LP6 | | | | o | | | o | | | | | | o | | | | | | | |
| LP7 | | | | | | | | | | | | | | | | | | | | |

Hinweis zu P05/T10: T10 prüft das Fehlerverhalten des Provider-Adapters, nicht dessen Freigabe; deshalb nur "o" bei P05 und "X" bei LP2. Hinweis zu P08/T14: T14 prüft ein Auditverhalten, das nur in §04 beschrieben ist; P08 nennt lediglich «Metadaten-Audit», deshalb "o".

### 6.2 Lesetabelle: Anforderungen ohne (vollständigen) Test

| Anf. | Abgedeckt durch | Nicht abgedeckte Teile |
|---|---|---|
| P01 | T06 (Scope, JWT, widerrufener Key), T12 teilweise (Rotation) | OIDC-Login-Ablauf mit PKCE, Session/CSRF, MFA für Admins, Schlüsselablauf (`expires_at`) |
| P02 | T05, T06 teilweise, T18 teilweise | ausdrücklicher Test "Tenant aus Client-Header wird ignoriert"; **Teamzuordnung gar nicht** |
| P03 | T01, T02, T16, T17, T18, T20 teilweise | **Telefon und Adressen** fehlen in T01; Sprachsperre; Kodierungs-/Base64-Fälle; «dokumentierte Grenzen» (Dokumentnachweis) |
| P04 | T01, T09, T02/T17 teilweise | **ALLOW-Pfad** (unbedenklicher Text unverändert); Rangfolge der Aktionen; Platzhalterkonsistenz und -kollision; Plattform-Minimum |
| P05 | T07 (nicht freigegebenes Modell), T10 teilweise, T15 teilweise | lokaler Adapter ausserhalb On-Prem; Freigabeablauf selbst |
| P06 | T13, T04/T07/T08/T11 teilweise | Ablehnung von `stream: true`, `tools`, Bildern (bekannte, aber nicht unterstützte Felder) und doppelter JSON-Schlüssel (GAP-A44); Webchat-Ende-zu-Ende; Limits 30 Nachrichten und `max_tokens` |
| P07 | T04, T13 teilweise | Nachweis "kein Mapping persistiert" nur indirekt über T08 |
| P08 | T11, T03/T08/T09/T14 teilweise | Vollständigkeit und Korrektheit der Audit-Felder (Normalfall); Nutzungsübersicht; Policy-Historie; Audit-Manipulationsversuch; Protokollierung des Audit-Zugriffs |
| P09 | T15, T19 teilweise | «CH-Hosting als Ziel» ist kein testbares Kriterium |
| P10 (Should) | nur T05 am Rand («Exporte») | **Dry-run, Policy-Vergleich, CSV-Export, CSV-Formel-Injection ohne Test** |
| LP1 | T13, T17, T16 teilweise | – |
| LP2 | T03, T07, T10, T16; T06/T15/T19 teilweise | kein ausdrücklicher Test "keine externe Telemetrie des Gateways" ausserhalb von On-Prem (T15) und Inferenzserver (T19) |
| LP3 | T08, T19 | «Analytics» und «Supporttools» nicht in der Canary-Liste von T08 |
| LP4 | T05, T09 | Reproduzierbarkeit der effektiven Policy inklusive Plattform-Minimum |
| LP5 | kein Test | nur durch Dokumenten- und Claim-Review nachweisbar; Gate fehlt |
| LP6 | T04/T07/T13 teilweise | Ablehnung von Datei-/Bildinhalten nicht ausdrücklich |
| LP7 | kein Test | prüfbar als CI-Regel für Fixtures (z. B. nur reservierte Testdomains); nicht spezifiziert |

### 6.3 Tests ohne eindeutige Must-Anforderung

| Test | Befund |
|---|---|
| T12 | Restore und Tenant-Löschung haben keine P-Anforderung; Anker nur in §05/§08. Schlüsselrotation → P01. |
| T20 | Kandidatenvergleich und rollbackfähiger Modellwechsel: nur §03 «Modellvergleich vor Pilot», keine P-Anforderung (P03 nennt nur «austauschbarer Inferenzadapter»). |
| T03, T08, T10, T19 | Direkter Anker («X») nur in Leitplanken (LP2, LP3); in P01–P10 höchstens Teilbezug. |
| T14 | P08 nennt «Metadaten-Audit», das geprüfte Verhalten (keine Antwort ohne Auditabschluss) steht nur in §04; in der Matrix deshalb nur "o". |
| T15 | Anker P09, dort «optional»; im Gate nur «für on-prem». |
| T03/T16, T13/T17, T02/T18 | Überschneidungen (Classifier-Ausfall, Injection, Mehrsprachigkeit) ohne Abgrenzung, welches Ticket welchen Teil nachweist. |

## 7. Begriffe ohne Definition und Definitionsvorschläge

Die Vorschläge sind Entwürfe für das Projektglossar; verbindlich werden sie erst durch Entscheid.

| Begriff (Fundstelle) | Problem | Definitionsvorschlag |
|---|---|---|
| Low-Risk-Anwendungsfall / -Workflow / -Scope (§03, §04, §06, §10) | zentral, undefiniert, drei Namen | **Freigegebener Anwendungsfall (Use Case):** versioniertes, serverseitig gespeichertes Objekt je Tenant mit Zweckbeschreibung, zulässigen Routen, optionaler Systemvorlage und ausgeschlossenen Datenklassen; freigegeben durch berechtigte Rolle mit Audit. Nur innerhalb eines freigegebenen Use Case darf Text ohne Treffer eine externe Route erreichen. Bindung über Servicekonto bzw. Webchat-Profil, nie über ein frei befüllbares Clientfeld. |
| unklassifizierter Inhalt / UNKNOWN / `unknown_content` (§03) | Resttext oder nicht analysierbarer Inhalt? | Zwei getrennte Begriffe: **Resttext** = Text ausserhalb aller Treffer nach vollständiger Klassifikation; Behandlung gemäss Use-Case-Freigabe. **Nicht analysierbarer Inhalt** = unvollständiges Resultat, nicht dekodierbare Kodierung, unbestimmte Sprache; immer BLOCK, nicht per Policy lockerbar. UNKNOWN ist kein vom Modell gemeldeter Entitätstyp. |
| pseudonymer actor_id / `actor_ref` (§04, §05) | Ableitung, Auflösbarkeit | Zufällig erzeugte, je Tenant eindeutige und stabile Kennung einer Mitgliedschaft oder eines Servicekontos; nicht aus E-Mail, Name oder OIDC-Subject berechnet. Auflösung zur Identität nur mit eigenem Scope und protokolliertem Zugriff. |
| Lockerung (§03, §04, §06) | nicht berechenbar | Version B ist gegenüber der aktiven Version A eine Lockerung, wenn mindestens eines zutrifft: schwächere Aktion für eine Klasse/Entität (Ordnung BLOCK > REDACT > PSEUDONYMIZE > ALLOW); Regel entfällt; Schwelle steigt; zusätzliche Sprache, Route oder Use Case; schwächerer Wert für `uncertain`, `unknown_content`, `unknown_language`, `mode`, `output_mode`. Nicht vergleichbare Änderungen und Erstaktivierungen gelten als Lockerung. Berechnung durch den Policy-Compiler, Ergebnis im Aktivierungsdatensatz. |
| Konfidenz / `threshold` (§03) | Quelle und Wirkung | Score in [0,1] **nur** für Nicht-LLM-Quellen: bestandene Prüfziffer = 1.0; formatähnlich ohne gültige Prüfziffer = fester heuristischer Wert je Regel; optionale NER-Modelle = am Calibration-Set kalibrierter Wert. LLM-Treffer tragen keinen Score und zählen immer. Ein Treffer unter Schwelle wird nicht verworfen, sondern als `uncertain` behandelt. |
| `uncertain` (§03 YAML) | undefiniert | Zustand eines Treffers oder Requests, wenn ein Score unter der Schwelle liegt, Quellen sich widersprechen oder ein Span nicht eindeutig zuordenbar ist. Aktion gemäss Policy, Plattform-Minimum: `block` auf externer Route. |
| Scope bei `policy_activations.scope_id` (§05) | kollidiert mit API-Scopes | **Geltungsbereich der Aktivierung:** im MVP das Paar (Tenant, Routentyp). Feld umbenennen (z. B. `target_route_type`), um die Verwechslung mit API-Scopes zu vermeiden. Ebenso `deletion_jobs.scope` → `target`. |
| Plattform-Minimum (§03, §07) | Inhalt, Ort, Version | Plattformweit einheitlicher, versionierter Mindestregelsatz (Mindestaktion je Klasse, Fail-closed-Parameter). Effektive Aktion = strengere aus Minimum und Tenant-Policy. Version wird in jedem Audit-Ereignis geführt. |
| `data_class_limit` (§05) | «Limit» setzt Ordnung voraus | Menge der auf einer Route zulässigen Datenklassen (Allowlist); wirkt nur einschränkend. Umbenennen in `allowed_data_classes`. |
| Datenklasse, Entität, Kategorie (§03, §04, §05) | drei Wörter, zwei Ebenen | **Entitätstyp** = Erkennungseinheit (z. B. EMAIL, CH_AHV); **Datenklasse** = Schutzgruppe mit Default-Aktion (z. B. CONTACT, CH_ID); «Kategorie» nicht mehr als eigener Begriff verwenden. |
| gateway-token (§06) | Art des Tokens | Sammelbegriff ersetzen durch: **API-Key** (Servicekonto) und **Session** (Webchat); kein OIDC-Token als Bearer vom Browser. |
| Route, Modellroute, Alias, `route` (§02, §03, §05, §06) | Typ oder Instanz? | **Routentyp** (extern, lokal), **Modellroute** = konfigurierte Instanz (Provider, Modell), **Alias** = clientseitig sichtbarer Name einer Modellroute. |
| freigegeben (durchgehend) | Objekt und Instanz der Freigabe wechseln | Je Objekt (Provider, Modellroute, Policy, Use Case, Modell des Classifiers) Freigeber, Kriterien und Nachweis in einer Tabelle festhalten. |
| Risikosignale / `risk_flags`, «sensible Kontexte» (§03) | Wertebereich und Wirkung | Geschlossene Aufzählung spanloser Befunde, je Wert einer Datenklasse zugeordnet; wirkt wie ein Treffer dieser Klasse auf das ganze Textfeld. |
| Pilot, begrenzter Pilot, produktiver Pilot, Release Candidate, MVP (§04, §10, §11) | Reifestufen unklar | Glossar der Reifestufen mit je einem Gate (GAP-A34). |
| Telemetrie, Fallback (LP2, §02, §12) | Reichweite | siehe GAP-A40. |

## 8. Prüfung der Ticket-Abhängigkeiten (§11)

### 8.1 Deklarierter Graph und fehlende Kanten

Durchgezogen: in §11 deklariert. Gestrichelt (F1–F7): nach dieser Analyse sachlich nötig, aber nicht deklariert. Die Kanten in QA-01 sind eine Interpretation von «alle Must».

```mermaid
flowchart TD
  DISC01["DISC-01"] --> ARCH01["ARCH-01"]
  ARCH01 --> SEC01["SEC-01"]
  SEC01 --> IAM01["IAM-01"]
  IAM01 --> DB01["DB-01"]
  DB01 --> API01["API-01"]
  API01 --> PRIV01["PRIV-01"]
  PRIV01 --> POL01["POL-01"]
  POL01 --> PRIV02["PRIV-02"]
  PRIV02 --> ROUTE01["ROUTE-01"]
  ROUTE01 --> PRIV03["PRIV-03"]
  DB01 --> AUD01["AUD-01"]
  ROUTE01 --> COST01["COST-01"]
  API01 --> UI01["UI-01"]
  POL01 --> UI01
  AUD01 --> UI01
  SEC01 --> OPS01["OPS-01"]
  DISC01 --> LEG01["LEG-01"]
  PRIV03 --> QA01["QA-01"]
  COST01 --> QA01
  UI01 --> QA01
  OPS01 --> QA01
  QA01 --> PILOT01["PILOT-01"]
  LEG01 --> PILOT01
  AUD01 -.->|F1| ROUTE01
  AUD01 -.->|F2| PRIV02
  ROUTE01 -.->|F3| UI01
  PRIV03 -.->|F3| UI01
  COST01 -.->|F3| UI01
  LEG01 -.->|F4| ROUTE01
  DB01 -.->|F5| IAM01
  BENCH["Benchmark-Datensatz (kein Ticket)"] -.->|F6| PRIV01
  IAM01 -.->|F7| OPS01
```

| Nr. | Fehlende Kante | Begründung (Spec-Stelle) |
|---|---|---|
| F1 | AUD-01 → ROUTE-01 | §11: «AUD-01 muss spätestens vor erstem echten Provideraufruf abgeschlossen sein»; §04: kein externer Request ohne Auditstart. |
| F2 | AUD-01 → PRIV-02 | Done von PRIV-02 enthält T03 («Auditstart down»). |
| F3 | ROUTE-01, PRIV-03, COST-01 → UI-01 | §07: Webchat braucht vollständige Pipeline, Screen «Model Routes», Dashboard mit Kosten; Done «E2E + UX». |
| F4 | LEG-01 → ROUTE-01 (echter Adapter) | §12: «echte Adapter nur nach Freigabe»; §09: «Bei fehlender Prüfung Route deaktiviert lassen». |
| F5 | DB-Basis → IAM-01 | IAM braucht `identities`, `memberships`, `api_keys` (§05). Mit der deklarierten Kante IAM-01 → DB-01 entsteht sachlich ein Zyklus. |
| F6 | Benchmark-Datensatz → PRIV-01 | §11 S2 «Modellbenchmark», Done T20; der Holdout ist aber erst in QA-01 genannt. |
| F7 | IAM-01 (und ROUTE-01) → OPS-01 | Done von OPS-01 ist T12 mit «key rotation»; ausserdem «tenant deletion» ohne Ticket. |

### 8.2 Ergebnis der Prüfung

| Prüfpunkt | Ergebnis |
|---|---|
| Zyklen im deklarierten Graph | Keine. Alle Abhängigkeiten verweisen auf früher gelistete Tickets. |
| Sachliche Zyklen | Einer: IAM-01 ↔ DB-01 (F5). Auflösung: DB-01 teilen in Basis-Schema/Rollen/Migrationsgerüst (vor IAM-01) und RLS-Tenant-Kontext (nach IAM-01). |
| Verhältnis AUD-01 zu ROUTE-01 | Regel im Fliesstext, keine Kante (F1). In der Roadmap steht «Audit» in S3 gemeinsam mit Router; T03 wird jedoch bereits für PRIV-02 (S2) verlangt (F2). Audit-Start gehört damit sachlich in S2. |
| UI-01 | Abhängigkeiten unvollständig (F3). Session/BFF (GAP-A14) als Voraussetzung fehlt ganz. |
| Falsche Reihenfolge | Holdout/Benchmark am Ende (QA-01), gebraucht in S2 (F6). LEG-01 ohne Phase, obwohl S0 «Lizenz-/Provider-Review» und S6–7 «Verträge» nennt. PRIV-01 hängt an API-01, obwohl §12 den Classifier-Spike an den Anfang stellt (GAP-A38). |
| Done-Kriterien | Mehrere Tickets verweisen auf Tests, die erst später erfüllbar sind (GAP-A35). |
| Bezug zu Anforderungen | Kein Ticket nennt P-IDs; P10 (Should) hat kein Ticket; «alle Must» in QA-01 ist kein prüfbarer Verweis. |
| Phasen gegen Tickets | S5 nennt «Observability» und «Dokumentation» ohne Ticket; S0 nennt «klickbare Demo» ohne Ticket. |
| Tests gegen Tickets | T15 steht in keiner Done-Spalte; alle übrigen Tests T01–T20 sind mindestens einem Ticket zugeordnet (T01 und T08 je zwei Tickets). |
| Zeitplan | Untergrenze «12–16 Wochen» mit der Phasentabelle nicht vereinbar (GAP-A46). |

### 8.3 Fehlende Tickets (Vorschlag)

Die IDs sind vorläufig; die endgültige Vergabe erfolgt bei der Backlog-Integration. Bestehende Spec-Tickets bleiben erhalten. Zu beachten bei der Integration: Andere Entwürfe der Konzeptionsphase vergeben teils dieselben Ticket-IDs mit anderem Inhalt (z. B. `API-02` im API-Vertragsentwurf); zudem liegen Ticket-IDs (`OPS-01`, zweistellig) und Anforderungs-IDs (`OPS-001`, dreistellig) optisch nahe beieinander.

| Vorschlag | Inhalt | Grundlage | Sachliche Voraussetzung |
|---|---|---|---|
| REQ-01 | Atomarer Anforderungskatalog und Traceability-Matrix | GAP-A28, GAP-A29, §12 Arbeitsweise 1 | – |
| API-00 | API-Vertragsentwurf (OpenAPI 3.1): Endpunktinventar, Parameter-Positivliste, Fehlerkatalog, Entscheidungswerte | GAP-A15, A16, A44, §06 | REQ-01 |
| POL-00 | Taxonomie (Entität → Klasse), Policy-Schema, Schwellen- und Lockerungssemantik, Plattform-Minimum | GAP-A01, A03, A07, A08 | REQ-01 |
| POL-02 | Freigegebene Anwendungsfälle (Use Cases) inkl. Systemvorlagen | GAP-A02, A25 | POL-00 |
| QA-00 | Benchmark-Protokoll und synthetischer Datensatz (Calibration/Holdout) | GAP-A30, §10 | POL-00 |
| PRIV-00 | Normalizer, Spracherkennung, Secret-Scanner als eigene Arbeitspakete | GAP-A09, A13, §03 | POL-00 |
| IAM-02 | Webchat-Session/BFF, CSRF, Tenant-Auswahl | GAP-A14, A22 | IAM-01 |
| IAM-03 | Rollen-/Scope-Matrix (Konzept, muss vor IAM-01 vorliegen); Mitglieder, Einladungen, Teams (Umsetzung) | GAP-A15, A17 | Matrix: REQ-01; Umsetzung: IAM-01 |
| COST-02 | Rate-Limiting und Zählerdienst (getrennt von Usage/Budget) | GAP-A20, §02, §08 | API-01 |
| API-02 | Health-/Readiness-Endpunkte; Umsetzung des Fehlerkatalogs aus API-00 | GAP-A16, §06 | API-00, API-01 |
| PRIV-04 | Vorschau/Simulation, Policy-Vergleich (P10) | GAP-A26 | PRIV-02 |
| AUD-02 | Audit-Export (CSV, Formel-Injection), Zugriff auf Audit protokollieren | P10, §04, §07 | AUD-01 |
| DATA-01 | Löschaufträge, Retention-Jobs, Offboarding | GAP-A27, §05 | DB-01, AUD-01 |
| OPS-02 | Observability mit Metadaten-Allowlist, Alarmierung | §08, T19 | SEC-01 |
| OPS-03 | Offline-/On-Prem-Nachweis (Umfang gemäss Entscheid GAP-A39) | P09, T15, ADR-008 | OPS-01 |
| SUP-01 | Supportzugriff (zeitlich begrenzt, Kundengenehmigung, Audit) | §04 Rollen | IAM-03, AUD-01 |

## 9. Top 10: vor Implementierungsstart zu entscheiden

| Rang | Befund | Zu entscheiden | Begründung der Dringlichkeit |
|---|---|---|---|
| 1 | GAP-A02 | Modell des freigegebenen Anwendungsfalls | Bestimmt, ob überhaupt Text ohne Treffer extern gesendet werden darf; betrifft Datenmodell, API, UI, Vertrag. |
| 2 | GAP-A01 | Taxonomie Entität/Klasse und Policy-Schema | Grundlage für Classifier-Vertrag, Policy-Compiler, Audit, Benchmark-Annotation. |
| 3 | GAP-A03 (mit A04) | Konfidenz- und Schwellensemantik, Resultatschema | Sicherheitsrelevante Lesartfrage (LP1/LP2); ohne sie ist der Detector-Vertrag nicht fixierbar. |
| 4 | GAP-A14 | Webchat-Session/BFF und Tokenarten | Voraussetzung für IAM-01, API-01, UI-01 und die Rollenmatrix. |
| 5 | GAP-A08 (mit A07) | Lockerungsdefinition, Vier-Augen-Regel, Plattform-Minimum | Kern der Policy-Governance; beeinflusst Datenmodell und KMU-Tauglichkeit. |
| 6 | GAP-A10 | Platzhalterverhalten über mehrere Runden | Entscheidet, ob der Webchat Verlauf unterstützen kann; Rückfall "eine Runde" ändert den Scope. |
| 7 | GAP-A19 (mit A18) | Actor-Pseudonym und normatives Audit-Schema | Datenschutzentscheid mit rechtlicher Prüfung; Audit-Tabellen sind append-only und später schwer zu ändern. |
| 8 | GAP-A16 (mit A15, A44) | Fehlerkatalog, Entscheidungswerte, Endpunktinventar, Parameter-Positivliste | §06 verlangt Review des OpenAPI-Vertrags vor Implementation. |
| 9 | GAP-A28 (mit A29, A30, A31, A45) | Atomare Anforderungen, Testzuordnung, Benchmark-Protokoll samt Vergleichskandidaten | Ohne sie ist kein Release Gate feststellbar und die Modellwahl nicht entscheidbar. |
| 10 | GAP-A36 (mit A35, A37, A39, A46) | Korrigierter Abhängigkeitsgraph, fehlende Tickets, On-Prem-Umfang, Zeitplan | Voraussetzung für Schätzung und Release-Planung. |

## 10. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Wie wird ein "Low-Risk-Anwendungsfall" freigegeben? (GAP-A02) | (a) ein Use Case je Tenant, vertraglich bestätigt; (b) mehrere Use Cases je Tenant mit Freigabe im Produkt; (c) Katalog des Betreibers | (a) für den Pilot, Datenmodell bereits für (b) auslegen |
| 2 | Vier-Augen-Prinzip bei Tenants mit nur einer berechtigten Person? (GAP-A08) | (a) zweite Person zwingend; (b) Wartefrist mit Benachrichtigung; (c) Gegenzeichnung durch Betreiber auf Kundenauftrag | (a) als Standard; (b) nur als ausdrücklich dokumentierte Ausnahme |
| 3 | Verhalten bei Italienisch und unbestimmter Sprache im Pilot? (GAP-A09) | (a) sperren; (b) nur lokale Route; (c) zulassen nach eigenem Benchmark | (a) bis ein Benchmark für Italienisch vorliegt; als Grenze dokumentieren |
| 4 | Auflösbarkeit des Actor-Pseudonyms im Audit? (GAP-A19) | (a) stabil, auflösbar mit eigenem Recht; (b) rotierend; (c) kein Actor | (a), vorbehältlich juristischer Prüfung |
| 5 | Ist die lokale Generationsroute Teil des MVP-Betriebs? (GAP-A24) | (a) nur Adapter, Betrieb optional; (b) Betrieb im MVP | (a) |
| 6 | On-Prem im MVP? (GAP-A39) | (a) nur Architekturfähigkeit; (b) gleichwertige Lieferform; (c) zuerst On-Prem | (a), sofern kein Pilot es zwingend verlangt |
| 7 | Clientseitige System-Nachrichten annehmen? (GAP-A25) | (a) ablehnen; (b) als nicht vertrauenswürdigen Nutzertext annehmen und voll prüfen; (c) Vorlagen je Servicekonto | (a) plus (c) |
| 8 | Sind harte Kostenbudgets Pilotbedingung? (GAP-A20) | (a) nur Request-/Tokenlimits; (b) Währungsbudgets mit Preisquelle | (a) |
| 9 | Wer gibt Provider und Routen frei? (GAP-A23) | (a) Betreiber-Katalog plus Tenant-Aktivierung; (b) Tenant frei | (a) |
| 10 | Sind die Benchmark-Zielwerte harte Gates? (GAP-A30) | (a) hart je Kategorie; (b) Beobachtungswerte mit Einschränkungsregel | (a) für strukturierte Kennzeichen und Secrets, (b) für modellabhängige Kategorien mit dokumentierter Einschränkung |
| 11 | Wo wird sicherheitsrelevante Evidence abgelegt? (GAP-A34) | (a) privates Repository/Ablage; (b) öffentliches Repository | (a) |
| 12 | CONFIDENTIAL im MVP? (GAP-A05) | (a) nur Modellsignal, als Grenze dokumentiert; (b) einfache mandantenspezifische Muster; (c) später | (a), (b) als früher Ausbau |
| 13 | Darf das Ergebnis des Modellvergleichs ein Verfahren ohne allgemeines LLM sein? (GAP-A45) | (a) ja, P03 technologieneutral fassen; (b) nein, LLM ist gesetzt; (c) Vergleich optional | (a) |
| 14 | Verfügbarkeitsziel und RTO (GAP-A43) | (a) RTO unter das monatliche Ausfallbudget senken; (b) Messzeitraum verlängern oder Wiederherstellungsfälle ausnehmen; (c) Verfügbarkeitsziel senken | nach Restore-Messung entscheiden; bis dahin beide Werte unverbindlich |
| 15 | Zeitplan (GAP-A46) | (a) Zeitangabe korrigieren, Pilotdauer getrennt ausweisen; (b) Phasenplan erst nach Discovery und Schätzung; (c) Pentest vorziehen | (b) mit Korrektur aus (a) |

Rechtlich zu prüfen (keine Rechtsberatung in diesem Dokument): Auskunft und Löschung über Audit-Metadaten und Überwachungsschutz (GAP-A19), Aufbewahrungsfristen (GAP-A27), Begriffe für Hochrisikodaten (GAP-A41), Zuständigkeit bei Provider-Freigaben (GAP-A23).

## 11. Auswirkungen auf das Backlog

1. **Vor allen Implementierungstickets** einzuplanen: REQ-01 (Anforderungskatalog, Traceability), POL-00 (Taxonomie, Policy-Schema, Lockerung, Plattform-Minimum), QA-00 (Benchmark-Protokoll und Datensatz), API-00 (API-Vertragsentwurf mit Endpunktinventar, Parameter-Positivliste und Fehlerkatalog), Rollen-/Scope-Matrix aus IAM-03.
2. **Abhängigkeiten korrigieren:** DB-01 teilen (Basis vor IAM-01, RLS-Kontext danach); Kanten F1–F7 aus Abschnitt 8.1 aufnehmen; Audit-Start in dieselbe Phase wie den ersten Versandpfad legen.
3. **Done-Kriterien neu fassen:** Tests in ticketbezogene Teilfälle zerlegen; Gesamt-IDs T01–T20 erst an den Integrations-Gates fordern (GAP-A35). T01 in deterministischen und modellabhängigen Teil trennen (GAP-A31).
4. **Tickets ergänzen** gemäss Abschnitt 8.3 (API-Vertragsentwurf, Session/BFF, Rollenmatrix und Mitgliederverwaltung, Rate-Limiting, Health/Fehlerkatalog, Use Cases, Vorschau/Simulation, Audit-Export, Löschaufträge, Observability, Offline-Nachweis, Supportzugriff).
5. **Testkatalog erweitern** (neue IDs ab T21, bestehende unverändert): ALLOW-Pfad, Sprachsperre, Telefon/Adresse, Platzhalter über mehrere Runden und Kollision, Plattform-Minimum, Treffer unter Schwelle, Audit-Manipulation, Audit-Feldvollständigkeit, Session/CSRF/MFA, Ablehnung nicht unterstützter Felder (`stream`, `tools`, Bilder, weitere Parameter gemäss GAP-A44, doppelte JSON-Schlüssel), Timeout-Fälle mit Sollwerten, Nutzungsübersicht, P10-Funktionen, Fristablauf der Retention, Fixture-Lint für synthetische Daten.
6. **ADR-Kandidaten** über ADR-001 bis 008 hinaus: Taxonomie und Policy-Schema; Konfidenz-/Schwellensemantik; Use-Case-Modell; Platzhalterstrategie über mehrere Runden; Egress-Recheck-Umfang; Webchat-Session/BFF; Actor-Pseudonym; Segmentierung langer Texte; Evidence-Ablage. ADR-003 zweistufig führen (GAP-A38).
7. **Spec-Pflege** (nächste Fassung): Glossar aus Abschnitt 7 übernehmen; Lifecycle um Auditstart, Limitprüfung und Spracherkennung ergänzen; Diagramm angleichen; redaktionelle Punkte aus GAP-A41 bereinigen.
8. **Schnittstellen zu anderen Tracks:** GAP-A21, GAP-A32 und GAP-A45 an Performance/Local-AI (Messwerte, Vergleichskandidaten), GAP-A43 an Infrastruktur (Restore-Messung), GAP-A46 an Track gap-b und Backlog, GAP-A18 und GAP-A27 an Datenmodell, GAP-A14, A17, A23 an Security/API, GAP-A19 an Privacy; Umsetzbarkeitsfragen an Track gap-b.
