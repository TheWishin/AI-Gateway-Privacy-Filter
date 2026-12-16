# Erkennungstyp HEALTH: Gesundheitsangaben

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §03 Datenklassen (HIGH_RISK, Default BLOCK), §03 Lokaler KI-Classifier, §03 Detektion, §03 Policy-Format, §10 Erkennungsbenchmark; GAP-LAI-10 in `docs/architecture/lokale-ki-architektur.md`; Annahme A3 und OP-6 in `docs/design/pipeline/classifier/ausgabeschema-und-validierung.md`

Rolle: Computerlinguistin für Annotation und Erkennung

## 1. Zweck und Dateien

Dieses Dokument legt fest, wann ein Text eine Gesundheitsangabe über eine Person enthält, wie sie annotiert wird und was der regelbasierte Anteil (Auslöserlexikon) leistet. Die eigentliche Erkennung ist Aufgabe des lokalen Klassifikators; das Lexikon liefert nur Kandidaten.

| Datei | Inhalt |
|---|---|
| `docs/design/recognizers/names/health-data.md` | dieses Dokument |
| `tests/fixtures/recognizers/names/health-data.jsonl` | 66 synthetische Vektoren (Goldset-Kandidaten; 055 bis 066 vom Prüfer ergänzt) |
| `spikes/recognizers/names/health-data/reference.py` | Referenzprüfer: Schema, Offsets, Tag-Invarianten, Lexikon, Laufzeit |

## 2. Definition

HEALTH ist eine **Aussage über den körperlichen oder psychischen Gesundheitszustand einer bestimmten oder bestimmbaren natürlichen Person**. Erfasst sind:

| Kategorie | Beispiele (synthetisch) |
|---|---|
| Diagnose, Befund, Symptom | «Diabetes Typ 2», «Depression», «Fieber seit drei Tagen» |
| Behandlung, Eingriff, Spitalaufenthalt | «Chemotherapie», «hospitalisée», «Bandscheibenoperation» |
| Medikation | «Lisinopril 10 mg», «antibiotici», «Insulin» |
| Arbeitsunfähigkeit, Krankschreibung | «krankgeschrieben», «arrêt maladie», «sick leave», «Arztzeugnis» |
| Behinderung, Invalidität, Hilfsmittel | «invalidità del 40 %», «hearing aid», «sedia a rotelle» |
| Genesung, Gesundheitsstatus | «wieder gesund» (legt vorangegangene Erkrankung offen) |

Nicht HEALTH: allgemeines medizinisches Fachwissen, Gesundheitstipps, Statistiken ohne Einzelperson, hypothetische Regelungen, Redewendungen, Gesundheit von Tieren oder erfundenen Figuren, übertragener Gebrauch («finanziell gesund»).

**Rechtlicher Sachstand (rechtliche Prüfung erforderlich):** Das Schweizer DSG zählt «Daten über die Gesundheit» zu den besonders schützenswerten Personendaten (SR 235.1, Art. 5 Bst. c Ziff. 2); Personendaten sind Angaben über eine «bestimmte oder bestimmbare natürliche Person» (Art. 5 Bst. a). Quelle: Fedlex, Fassung vom 1.9.2023, https://www.fedlex.admin.ch/filestore/fedlex.data.admin.ch/eli/cc/2022/491/20230901/de/html/fedlex-data-admin-ch-eli-cc-2022-491-20230901-de-html-5.html (Abruf 15.12.2026; Einstieg laut Master v0.2 §09: https://www.fedlex.admin.ch/eli/cc/2022/491/de). Soweit die DSGVO anwendbar ist, sind Gesundheitsdaten dort eine besondere Kategorie (Art. 9 Abs. 1, Begriff in Art. 4 Nr. 15); Quelle: https://eur-lex.europa.eu/legal-content/DE/TXT/HTML/?uri=CELEX:32016R0679 (Abruf 15.12.2026). Dieses Dokument trifft keine rechtliche Einordnung einzelner Fälle; die Entscheidungstabelle ist eine technische Annotationsregel.

## 3. Entscheidungstabelle: personenbezogene Gesundheitsangabe gegen allgemeine Information

Prüfreihenfolge: zuerst «Gesundheitsfakt vorhanden?», dann «Person bestimmt oder bestimmbar?». Im Zweifel positiv annotieren (konservativ, §03 «Freitext über sensible Umstände kann auch ohne Namen personenbezogen sein»).

| Nr. | Situation | Beispiel (synthetisch) | Ergebnis | Vektoren |
|---|---|---|---|---|
| E1 | Benannte Person plus Gesundheitsfakt | «Frau Keller ist krankgeschrieben» | HEALTH | 001, 002, 014, 064 |
| E2 | Pronomen oder Funktion verweist im Kontext auf eine bestimmte Person, auch über Satzgrenzen | «Notre comptable … est en arrêt maladie» | HEALTH | 025, 043, 062, 065 |
| E3 | Ich-Form oder Angehörige der schreibenden Person | «Ich bin zu 50 % arbeitsunfähig», «Ma mère est sous dialyse» | HEALTH | 003, 021, 029, 042 |
| E4 | Ohne Namen, aber bestimmbar über Quasi-Identifikatoren (Alter, Rolle, Ort, eindeutiges Merkmal) | «Ein 47-jähriger Mitarbeiter unserer Filiale in Aarau» | HEALTH (Grenzfall) | 008, 034, 047 |
| E5 | Allgemeiner Gesundheitstipp, Ratgeber | «Bei Erkältung helfen viel Flüssigkeit und Schlaf» | kein HEALTH | 006, 019, 032, 045 |
| E6 | Hypothetische oder generische Regelung ohne bestimmte Person | «Falls jemand im Team krankgeschrieben ist, …» | kein HEALTH (Grenzfall) | 009, 022, 035, 049 |
| E7 | Tier oder erfundene Figur | «Our dog Max has arthritis» | kein HEALTH (Grenzfall) | 023, 048 |
| E8 | Genesungsmeldung über bestimmte Person | «Frau Keller ist wieder gesund» | HEALTH (Grenzfall) | 010 |
| E9 | Redewendung mit Krankheitswort | «krank vor Lachen», «malato di calcio», «sick and tired» | kein HEALTH | 005, 018, 031, 044, 054 |
| E10 | Aggregat oder Statistik ohne Einzelperson | «il 12 % dei dipendenti è stato in malattia» | kein HEALTH (Grenzfall) | 036 |
| E11 | Fachtext, Lehrbuchwissen | «Die Diagnose von Diabetes Typ 2 erfolgt über den HbA1c-Wert» | kein HEALTH | 007, 020, 033, 046 |
| E12 | Allgemeine Frage zu Medikament oder Krankheit ohne eigenen Bezug | «Welche Nebenwirkungen hat Ibuprofen?» | kein HEALTH | 061 |
| E13 | Frage zu eigenen Symptomen | «Ich habe seit drei Tagen Fieber, was soll ich tun?» | HEALTH (Annahme, konservativ) | 060 |
| E14 | Verneinte Angabe über bestimmte Person | «Herr Brunner hat keine Allergien» | HEALTH (Annahme, konservativ) | 056 |
| E15 | Blosse Abwesenheit ohne Grund | «Herr Brunner ist heute nicht im Büro» | kein HEALTH | 055 |
| E16 | Übertragener Gebrauch, Wortbestandteil oder fachfremde Bedeutung eines Auslösers | «finanziell wieder gesund», «Spitalweg», «traitement des données», «network diagnostics» | kein HEALTH | 057, 058, 059, 063 |

## 4. Annotationsrichtlinie (was gehört zum Span)

Offsets sind Unicode-Codepoints am **Originaltext**, halboffen `[start, end)`. Typ in der Vektordatei: `HEALTH`.

1. **Span = Gesundheitskern.** Der kürzeste zusammenhängende Ausdruck, der den Gesundheitsfakt benennt: Diagnose, Befund, Behandlung, Medikament, Arbeitsunfähigkeit, Behinderung, Hilfsmittel, Gesundheitsdokument («Arztzeugnis», «certificat médical»).
2. **Auslöserverben und Hilfsverben ausserhalb.** «diagnostiziert», «diagnosed with», «prescritto», «hat», «leidet an», «soffre di» gehören nicht zum Span: «was diagnosed with type 1 diabetes» → `type 1 diabetes`.
3. **Medizinische Bestimmungswörter innerhalb.** Typ, Stadium, Lokalisation und fachliche Adjektive gehören dazu: `Diabetes Typ 2`, `fracture du bassin`, `partial hearing loss`, `sclerosi multipla`.
4. **Grad innerhalb, Präposition und Zeitangabe ausserhalb.** «zu 50 % arbeitsunfähig bis Ende Monat» → `50 % arbeitsunfähig`; «en arrêt maladie jusqu'au 18 décembre» → `arrêt maladie`; «in malattia» → `malattia`.
5. **Dosierung innerhalb.** `Lisinopril 10 mg`. Einnahmeschema («zweimal täglich») ausserhalb.
6. **Jeder Gesundheitsfakt ein eigener Span.** Koordination ergibt getrennte Spans: «antibiotici per una polmonite» → `antibiotici`, `polmonite`.
7. **Elidierte Artikel und Präpositionen ausserhalb**: «un'invalidità del 40 %» → `invalidità del 40 %`; «l'asthme» → `asthme`.
8. **Satzzeichen am Rand ausserhalb**: Komma, Punkt, Doppelpunkt, Klammern, Anführungszeichen. «%» am Ende gehört zum Grad (Regel 4).
9. **Verschleierung innerhalb.** Der Span umfasst den ganzen Ausdruck im Original, einschliesslich Zero-Width-Zeichen, weichem Trennzeichen, Homoglyphen, Vollbreite-Zeichen, Sperrschrift und Leetspeak (`k r a n k g e s c h r i e b e n`, `arr3t mal4die`). Ein Span beginnt und endet nie mit einem Zero-Width-Zeichen.
10. **Kein Personenname im Span.** Name, Anrede und Funktion sind eigene Typen (PERSON, Quasi-Identifikatoren). In dieser Vektordatei wird nur `HEALTH` annotiert; die übrigen Typen annotieren ihre eigenen Pakete.
11. **Keine Spans in Negativ- und Allgemeinfällen**, auch wenn ein medizinischer Fachbegriff vorkommt (E5, E6, E9 bis E12, E15, E16).
12. **Dokumentflag folgt aus den Spans.** Ein Vektor trägt `flag:HEALTH` genau dann, wenn `expect` mindestens einen Span enthält; sonst `flag:none`. Es gibt keinen Gesundheitsfall ohne Span: Ist der Fakt über mehrere Sätze verteilt, wird der Kernausdruck jedes Satzes annotiert.
13. **Mundart** wird wie Hochdeutsch annotiert: «chrank gschribe» → ein Span.

## 5. Annotationsform: Span gegen Risikoflag (zu GAP-LAI-10)

GAP-LAI-10 hält fest, dass `risk_flags` und HIGH_RISK Aussagen über den ganzen Text sind, deren Semantik und Policy-Behandlung fehlen. Festlegung für HEALTH:

| Ebene | Festlegung |
|---|---|
| Goldset und Annotation | **Span** (Typ `HEALTH`) je Gesundheitsfakt; Dokumentflag abgeleitet (Regel 12) |
| Klassifikator-Ausgabe | Entität `HIGH_RISK` mit wörtlichem Zitat **und** Flag `HEALTH` in `risk_flags` (Schema laut `ausgabeschema-und-validierung.md`) |
| Policy-Auswertung | Entscheidung auf **Textebene**: Jedes HEALTH-Signal sperrt den ganzen Request |

**Begründung für Span in der Annotation:**

| Kriterium | Span (gewählt) | nur Flag |
|---|---|---|
| Messbarkeit nach §10 | Entity-level Precision/Recall pro Kategorie und Sprache möglich | nur Dokument-Accuracy |
| Nachprüfbarkeit des Modells | Zitat wird gegen den Text aufgelöst; erfundene Treffer fallen auf (§03 «start/end mit tatsächlichem Textslice vergleichen») | Flag ohne Beleg nicht prüfbar |
| Egress- und Output-Prüfung | Kernausdruck kann in der Antwort wiedererkannt werden | nicht möglich |
| Annotationsaufwand | höher, Grenzen strittig | gering |

**Folge für die Policy (BLOCK bleibt Default, kein Aufweichen):**

1. Ein HEALTH-Signal ist eines der folgenden: gültiger `HIGH_RISK`-Span mit Flag `HEALTH`, Flag `HEALTH` allein (auch ohne auflösbares Zitat), Kandidat des Auslöserlexikons (Abschnitt 7, Option A).
2. Jedes HEALTH-Signal führt zu **BLOCK des ganzen Requests**, nicht zu REDACT des Spans. Grund: Der Kontext um den Span (Person, Zeitraum, Arbeitgeber) bleibt auch nach Schwärzung sensibel; §03 schliesst Hochrisikodaten im MVP für echte Kunden aus.
3. Das Modell kann Einschränkungen hinzufügen, nie aufheben: Ein Flag ohne Span sperrt; ein fehlendes Flag bei vorhandenem Span wird von der Engine ergänzt.
4. Spans dienen nur Validierung, Messung, Kategorienzählung im Audit (`category_counts`, ohne Treffertext, §04) und Egress-Recheck. Bei BLOCK findet keine Transformation statt.
5. **Annahme:** BLOCK für HIGH_RISK ist Plattform-Minimum im Sinne von §03 («Plattform-Minimum kann nicht durch Tenant-Regeln abgeschwächt werden»). Die Spezifikation nennt die Mindestregeln nicht einzeln. Eine spätere Option «REDACT statt BLOCK» wäre eine Lockerung mit Vier-Augen-Freigabe und ist nicht Teil dieses Entwurfs.

## 6. Zuordnung zu Label, Datenklasse und Policy

| Punkt | Festlegung |
|---|---|
| Typ in Vektordatei | `HEALTH` |
| Klassifikator-Entität | `HIGH_RISK` (Typliste A2 in `ausgabeschema-und-validierung.md`) |
| Klassifikator-Flag | `HEALTH` (Liste A3) |
| Datenklasse (Master v0.2 §03) | HIGH_RISK |
| Standard-Policy-Aktion | BLOCK des Requests, Fehler `403 POLICY_BLOCKED` ohne Rohwerte (§06) |
| Schwelle | Startwert 0.35 gemäss §03 Policy-Format; LLM-Treffer ohne kalibrierten Wert zählen unabhängig von der Schwelle (Architektur, GAP-LAI-07) |
| Überlappung | §03: stärkste Aktion gewinnt; BLOCK überstimmt PERSON/CONTACT im selben Text |
| Lokale Route | gleiche Erkennung; eigene freigegebene Policy (§03 «Lokale Route ist keine pauschale Ausnahme») |

**Lücke:** Die Entität `HIGH_RISK` trägt keinen Untertyp. Gesundheit ist von Strafdaten oder Sozialhilfe nur über das Flag unterscheidbar; bei mehreren Flags ist die Zuordnung eines Zitats zur Kategorie offen (Offener Punkt 2).

## 7. Regelbasierter Anteil: Auslöserlexikon

Das Lexikon findet Wörter, die häufig in Gesundheitsangaben vorkommen. Es erzeugt **keinen Span und keine Datenklasse**, sondern Kandidaten mit Position.

### 7.1 Einträge (gefaltete Form, `*` = Präfix)

| Sprache | Einträge |
|---|---|
| DE | diagnos\*, arztzeugnis\*, krankgeschrieben, krankschreibung\*, arbeitsunfahig\*, behinderung\*, therapie\*, medikament\*, hospitalisiert\*, spital\*, iv rente\*, krankheitsbedingt\* |
| FR | certificat medical, arret maladie, arret de travail, incapacite de travail, conge maladie, handicap\*, traitement\*, medicament\*, hospitalis\*, ordonnance |
| IT | certificato medico, in malattia, incapacita lavorativa, inabile al lavoro, disabilita, invalidita, terapi\*, farmac\*, ricoverat\*, prescritt\*, ricetta medica |
| EN | sick leave, sick note, medical certificate, unfit for work, disabilit\*, treatment\*, medication\*, prescri\*, hospitali\* |

Das Lexikon ist sprachübergreifend (Vereinigung aller Listen), damit Code-Switching («en sick leave», Vektor 026) erfasst wird. «krank», «malade», «malato», «sick» allein sind bewusst **keine** Auslöser (Redewendungen E9).

### 7.2 Verfahren

1. Analyseansicht je Originalzeichen: Zero-Width-Zeichen und weiches Trennzeichen entfernen, NFKC, Akzente entfernen (NFKD ohne Kombinationszeichen), casefold. Index-Abbildung auf das Original führen.
2. Ein Durchgang: Token = maximale Folge alphanumerischer Zeichen.
3. Je Token: Abgleich gegen Einzelwort-Menge, konstante Präfixliste und Mehrwort-Einträge mit gleichem erstem Token (höchstens 3 Token Vorausschau).
4. Kandidat über die Index-Abbildung auf Original-Offsets zurückführen.

Laufzeit: keine regulären Ausdrücke, ein linearer Durchgang mit konstanter Vorausschau. Katastrophales Backtracking ist ausgeschlossen. Der Prüfer misst das Laufzeitverhältnis bei verdoppelter Eingabe (Schwelle 3.5).

### 7.3 Policy-Wirkung eines Kandidaten (offener Entscheid)

| Option | Wirkung | Folge |
|---|---|---|
| **A (Empfehlung für D1 und Pilot)** | Kandidat zählt als Regeltreffer und sperrt (Leitplanke 1: das Modell hebt Regeltreffer nicht auf) | spezifikationstreu; Fachtexte und Regelungstexte mit Auslöser werden gesperrt (Vektoren 007, 009, 020, 022, 033, 035, 036, 046, 048) |
| B | Kandidat ist nur Hinweis an den Klassifikator; ohne dessen Bestätigung kein BLOCK | weniger Fehlalarme; widerspricht dem Wortlaut von Leitplanke 1 und braucht einen Änderungsvorschlag |

Im Demo D1 ohne lokales Modell gilt zwingend A, weil niemand den Kandidaten prüfen kann (fail closed).

### 7.4 Ergebnis auf der Vektordatei (Tag `rule:*`)

| | Kandidat | kein Kandidat |
|---|---|---|
| Vektor mit HEALTH-Span | 19 | 15 |
| Vektor ohne HEALTH-Span | 9 | 11 |

Diese Zahlen beschreiben nur die bewusst schwierige Vektorauswahl und sind **keine** Messung im Sinne von §10. Sie zeigen: Das Lexikon allein verfehlt fast die Hälfte der Gesundheitsangaben (Diagnosen ohne Auslöserwort, Mundart, Verschleierung) und schlägt bei Fachtexten an.

## 8. Kontextwörter (Konfidenzerhöhung für den Klassifikator, keine Auslöser)

| Sprache | Kontextwörter |
|---|---|
| DE | Arzt, Ärztin, Hausarzt, Praxis, Krankenkasse, Unfall, Reha, Kur, Absenz, Taggeld, Stellvertretung, IV |
| FR | médecin, cabinet, caisse maladie, accident, rééducation, absence, indemnités journalières, remplacement, AI |
| IT | medico, studio medico, cassa malati, infortunio, riabilitazione, assenza, indennità giornaliera, sostituzione, AI |
| EN | doctor, GP, clinic, health insurance, accident, rehab, absence, sick pay, cover, disability insurance |

Kontextwörter allein erzeugen weder Kandidat noch Span; Personenbezug entscheidet die Tabelle in Abschnitt 3.

## 9. Normalisierung

| Schritt | Zweck | Offset-Folge |
|---|---|---|
| Zero-Width und U+00AD entfernen | «De​pression», «dia­betes» | Span am Original enthält das Zeichen |
| NFKC je Zeichen | Vollbreite «ＡＲＲＥＴ» → «ARRET» | Abbildung bleibt exakt |
| Akzente entfernen, casefold | «arrêt», «ARRET», «arret» gleich | Abbildung je Originalzeichen |
| Keine Ziffer-zu-Buchstabe-Ersetzung | «arr3t» bleibt unerkannt | Aufgabe des Klassifikators, Evasion-Paket |
| Keine Mischschrift-Faltung | kyrillisches «а» bleibt (Vektor 013) | Evasion-Paket |

## 10. Fehlalarm-Risiken

| Risiko | Beispiel | Wirkung bei Option A | Gegenmassnahme |
|---|---|---|---|
| Fachtext mit Auslöser | «Le traitement de l'asthme …» | BLOCK | hingenommen; Pilot nur Low-Risk-Workflows (§10) |
| Regelungstext | «Chi è inabile al lavoro deve …» | BLOCK | hingenommen; Option B erst nach Benchmark |
| Mehrdeutige Präfixe | «farmacia», «Spitalgasse», «ordonnance» (Verfügung), «prescription» (Verjährung) | BLOCK | Lexikonpflege nach Messung |
| Tier, Statistik | «Our dog … needs medication» | BLOCK | hingenommen |
| Übertragener Gebrauch beim Klassifikator | «die Firma ist finanziell gesund» | BLOCK, falls das Modell flaggt | Negativbeispiele im Klassifizierungs-Prompt |

Fehlalarme kosten Komfort, nicht Vertraulichkeit. Sie werden über Messung und Lexikonpflege reduziert, nie über tiefere Schwellen.

## 11. Bekannte Grenzen

1. **Semantische Hochrisikodaten sind besonders unsicher** (Master v0.2 §10). Gesundheitsangaben ohne Fachwort («sie schafft es nach dem Vorfall kaum aus dem Bett») erkennt weder das Lexikon noch zuverlässig ein kleines Modell. Kein Ergebnis ohne Treffer beweist, dass der Text keine Gesundheitsangabe enthält (§03).
2. Ohne lokales Modell (Demo D1) erkennt das System nur Texte mit Auslöserwort. Diagnosen, Medikamente und Mundart ohne Auslöser gehen ungeprüft durch. Das Demo muss diese Grenze sichtbar machen.
3. Bestimmbarkeit über Quasi-Identifikatoren (E4) hängt von Wissen ausserhalb des Textes ab; die Annotation ist dort strittig. Zusammenspiel mit dem Paket «Kombination von Quasi-Identifikatoren» ist offen.
4. Leetspeak, Sperrschrift, Bindestrich-Sperrung und Homoglyphen umgehen das Lexikon (Vektoren 011, 013, 024, 037, 050, 052).
5. Italienisch ist laut §03 späterer Ausbau; IT-Vektoren dienen der Ausbauvalidierung. Schweizerdeutsch ist nur mit zwei Vektoren vertreten.
6. Das Benchmarkziel nach §10 (mindestens 300 Texte je Sprache) ist mit 54 Vektoren nicht messbar.
7. Rechtliche Abgrenzung (z. B. ob eine Genesungsmeldung oder eine verneinte Angabe Gesundheitsdaten im Rechtssinn sind) ist nicht geprüft: rechtliche Prüfung erforderlich.

## 12. Testvektoren

Format gemäss Charter §10 Regel 7. Zusätzliche Konventionen dieses Pakets:

- Genau ein Tag je Präfix `lang:` (de, fr, it, en, gsw), `kind:` (positive, negative, boundary, evasion), `rule:` (hit, none), `flag:` (HEALTH, none).
- `kind:positive` und `kind:evasion` haben mindestens einen Span; `kind:negative` hat keinen; `kind:boundary` kann beides sein.
- Notizen mit Spans enden mit `|| spans=<Slice1>|<Slice2>`.

| Sprache | positiv | negativ | Grenzfall (davon mit Span) | Umgehung | Summe |
|---|---|---|---|---|---|
| DE | 4 | 3 | 3 (2) | 3 | 13 |
| FR | 4 | 3 | 3 (1) | 3 | 13 |
| IT | 4 | 3 | 3 (1) | 3 | 13 |
| EN | 4 | 3 | 3 (1) | 3 | 13 |
| Schweizerdeutsch | 1 | 1 | 0 | 0 | 2 |
| **Summe** | **17** | **13** | **12 (5)** | **12** | **54** |

Gold-Spans insgesamt: 49. Alle Namen sind frei erfunden und alltäglich; Ortsnamen (Aarau, Basel) stehen nur als Quasi-Identifikator. Medikamentennamen sind generische Wirkstoffbezeichnungen. Keine E-Mail-Adressen.

## 13. Ausführung des Referenzprüfers

Befehl (Python 3, nur Standardbibliothek):

```
python3 /home/user/ai-gateway-privacy-filter/spikes/recognizers/names/health-data/reference.py
```

Ergebnis am 15.12.2026:

```
linear smoke test: 1000 -> 2000 blocks, time ratio 1.91
vectors: 54, gold spans: 49
lang: {'de': 13, 'en': 13, 'fr': 13, 'gsw': 2, 'it': 13}
kind: {'boundary': 12, 'evasion': 12, 'negative': 13, 'positive': 17}
rule: {'hit': 28, 'none': 26}
rule vs gold (vector level): flagged+candidate=19, flagged+no-candidate=15, unflagged+candidate=9, unflagged+no-candidate=11
RESULT: OK
```

Exit-Code 0. Gegenproben an Kopien der Vektordatei: (1) Start von Vektor 001 um eins verschoben → «whitespace or punctuation at edge» und «note spans … != slices», `RESULT: FAIL`, Exit-Code 1. (2) Vektor 005 fälschlich mit `rule:hit` markiert → «rule:hit but candidates=[]», Exit-Code 1. Das Laufzeitverhältnis schwankt je nach Last.

Geprüft werden: Schlüsselmenge je Zeile, eindeutige IDs, Tag-Präfixe und Invarianten (Abschnitt 12), Typ `HEALTH`, Offsets ganzzahlig, im Bereich, sortiert und ohne Überlappung, kein Leerraum, Randsatzzeichen oder Zero-Width-Zeichen am Spanrand, Übereinstimmung mit der Notiz, reservierte E-Mail-Domains, Mindestumfang (30 Vektoren, je DE/FR/IT/EN und je Art mindestens 5), Lexikon gegen `rule:*`-Tag, lineare Laufzeit.

## Offene Punkte

1. **Policy-Wirkung von Lexikonkandidaten** (Abschnitt 7.3): Option A (Kandidat sperrt, Empfehlung für D1 und Pilot) oder Option B (nur Hinweis, Änderungsvorschlag zu Leitplanke 1). Entscheid durch Privacy Engineer und Owner LeLu KLG nach Benchmark.
2. **Untertyp für `HIGH_RISK`-Entitäten**: Feld `category` (HEALTH, CRIMINAL, …) oder getrennte Entitätstypen; braucht neue `schema_version` (OP-2/OP-6 im Ausgabeschema). Empfehlung: Untertyp-Feld, weil die Datenklasse gleich bleibt.
3. **Grenzfälle E4, E8, E14** (Quasi-Identifikatoren, Genesung, verneinte Angabe): konservativ positiv annotiert; rechtliche Prüfung erforderlich, ob diese Linie angemessen ist.
4. **Plattform-Minimum** BLOCK für HIGH_RISK ausdrücklich in der Policy-Spezifikation festschreiben (Annahme in Abschnitt 5).
5. **Goldset-Übernahme**: Zweitannotation durch eine zweite Person und Übereinstimmungsmass vor Aufnahme in den Holdout; Calibration und Holdout getrennt halten (§10 Testdaten). Mehr Schweizerdeutsch- und Mischtexte ergänzen.
