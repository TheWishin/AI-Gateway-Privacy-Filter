# Recherche: kleine lokale Modelle für die Erkennung von Personendaten

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Stack-Vorschlag, §03 «Lokaler KI-Classifier» und «Modellvergleich vor Pilot», §08 «Local AI Deployment», §10 T20, §12 «Erster Sprint»

Dieses Verzeichnis sammelt Faktenblätter zu Modellkandidaten für den lokalen Klassifizierer und für ergänzende Eigennamen-Erkennung. Es bereitet den Local-AI-Spike und ADR-003 vor. Es enthält keine Messungen und trifft keine Modellentscheidung.

## 1. Was dieses Verzeichnis ist und was nicht

| Ist | Ist nicht |
|---|---|
| Vorauswahl nach Papierlage: Lizenz, Sprachen, Grösse, Kontextfenster, Ausgabeformat, Pflegezustand | Qualitätsaussage über ein Modell |
| Quellenbelegte Fakten mit URL und Abrufdatum | Ersatz für den Benchmark (Master v0.2 §12: «benchmarke, bevor ein Modell festgelegt wird») |
| Grundlage für Kandidatenliste und Evaluationsplan | Rechtsberatung; Lizenzfragen werden als Sachstand mit Vermerk «rechtliche Prüfung erforderlich» geführt |

Architektur, Runtime-Vergleich, Span-Verfahren und Benchmark-Matrix K0–K7 stehen in [`docs/architecture/lokale-ki-architektur.md`](../../architecture/lokale-ki-architektur.md). Die Lizenz-Gesamtliste und die Lizenzklassen A/B/X stehen in [`docs/architecture/tech-stack-und-lizenzen.md`](../../architecture/tech-stack-und-lizenzen.md). Die Dokumente hier ergänzen beides und wiederholen es nicht.

## 2. Lesereihenfolge

| Schritt | Dokument | Frage, die es beantwortet |
|---|---|---|
| 1 | [`kandidatenliste.md`](kandidatenliste.md) | Welche Kandidaten gehen in den Spike, welche nicht, und warum? |
| 2 | [`evaluationsplan-modellvergleich.md`](evaluationsplan-modellvergleich.md) | Wie wird verglichen, mit welchen Metriken und Abnahmekriterien? |
| 3 | [`lizenzen-kommerzielle-nutzung.md`](lizenzen-kommerzielle-nutzung.md) | Welche Lizenz erlaubt den kommerziellen Einsatz, mit welchen Auflagen? |
| 4 | [`qwen3-4b-8b-faktenblatt.md`](qwen3-4b-8b-faktenblatt.md) | Was gilt für die Spec-Kandidaten Qwen3 4B und 8B? |
| 5 | [`kleine-sprachmodelle-alternativen.md`](kleine-sprachmodelle-alternativen.md) | Welche weiteren kleinen Sprachmodelle mit offener Lizenz gibt es? |
| 6 | [`gliner-familie-pii-faktenblatt.md`](gliner-familie-pii-faktenblatt.md) | Was leisten GLiNER-Modelle und ihre PII-Varianten nach Herstellerangabe? |
| 7 | [`token-klassifikatoren-pii-faktenblatt.md`](token-klassifikatoren-pii-faktenblatt.md) | Welche Token-Klassifikatoren für PII kommen in Frage? |
| 8 | [`presidio-sprachmodelle-de-fr-it.md`](presidio-sprachmodelle-de-fr-it.md) | Wie lässt sich Presidio mit Sprachmodellen für DE/FR/IT betreiben? |
| 9 | [`mehrsprachigkeit-und-schweizer-besonderheiten.md`](mehrsprachigkeit-und-schweizer-besonderheiten.md) | Was ist bei DE/FR/IT, Mundart, Sprachmischung und Schweizer Formaten zu beachten? |
| 10 | [`json-ausgabe-erzwingen.md`](json-ausgabe-erzwingen.md) | Wie wird strukturierte Ausgabe je Runtime erzwungen, und wo liegen die Grenzen? |
| 11 | [`quantisierung-und-qualitaetsverlust.md`](quantisierung-und-qualitaetsverlust.md) | Welche Quantisierungsstufen gibt es, und was ist über den Qualitätsverlust bekannt? |
| 12 | [`speicherbedarf-24gb-grafikkarte.md`](speicherbedarf-24gb-grafikkarte.md) | Was passt auf eine 24-GB-Grafikkarte, und was ist Rechnung, was Messung? |

Für eine schnelle Entscheidungsvorlage genügen die Schritte 1 bis 3. Die Schritte 4 bis 12 sind Nachschlagewerke zu einzelnen Fragen.

## 3. Dokumentübersicht

| Datei | Inhalt | Status bei Erstellung dieses Index |
|---|---|---|
| `README.md` | Index, Lesereihenfolge, Regeln des Verzeichnisses | vorhanden |
| `kandidatenliste.md` | Kriterienkatalog (Muss/Soll), Bewertung von 22 Kandidaten in vier Klassen, kurze Liste mit fünf Kandidaten, Alternative ohne General-Purpose-LLM, zurückgestellte Kandidaten | vorhanden |
| `evaluationsplan-modellvergleich.md` | Messplan für den Spike: Korpus, Metriken, Abnahmekriterien, Reihenfolge der Läufe | geplant |
| `qwen3-4b-8b-faktenblatt.md` | Varianten, Thinking-Modus, Kontext, Quantisierungen, Tags und Digests | geplant |
| `kleine-sprachmodelle-alternativen.md` | weitere kleine LLM mit offener Lizenz | geplant |
| `gliner-familie-pii-faktenblatt.md` | GLiNER, GLiNER2, PII-Finetunes, Eingabe- und Spangrenzen | geplant |
| `token-klassifikatoren-pii-faktenblatt.md` | Encoder-Modelle mit BIO/BIOES-Labels für PII | geplant |
| `presidio-sprachmodelle-de-fr-it.md` | Presidio-Konfiguration mit spaCy- oder Transformer-Modellen je Sprache | geplant |
| `lizenzen-kommerzielle-nutzung.md` | Lizenzen der Modelle und Trainingsdaten, Auflagen, Sonderlizenzen | geplant |
| `mehrsprachigkeit-und-schweizer-besonderheiten.md` | Sprachabdeckung, Mundart, Sprachmischung, Schweizer Namen, Adressen, Kennzeichen | geplant |
| `json-ausgabe-erzwingen.md` | Constrained Decoding je Runtime, Schema-Grenzen, Sättigungsfall | geplant |
| `quantisierung-und-qualitaetsverlust.md` | GGUF-Stufen, AWQ, INT8 für Encoder, publizierte Qualitätsvergleiche | geplant |
| `speicherbedarf-24gb-grafikkarte.md` | Gewichte, KV-Cache, Parallelität, Rechnung gegen Messung | geplant |

Hinweis: «geplant» heisst, dass das Faktenblatt zum Zeitpunkt dieses Index noch nicht im Verzeichnis lag. Einzelne Blätter entstehen parallel und können fehlen.

## 4. Regeln für alle Dokumente dieses Verzeichnisses

1. **Quelle je Fremdangabe.** Version, Lizenz, Grösse, Kontextfenster, Sprachen und Benchmarks tragen eine Quelle mit URL und Abrufdatum (Model Card, offizielle Dokumentation, Registry, Paper).
2. **Nicht Prüfbares sichtbar markieren** als «UNVERIFIZIERT (Modellwissen)». Keine Zahl, Lizenz oder Versionsnummer erfinden.
3. **Aktualität je Kandidat angeben:** Veröffentlichungs- oder Änderungsdatum der Quelle (z. B. Feld `lastModified` der Hugging-Face-API) und Commit-Hash, auf den sich die Angabe bezieht.
4. **Herstellerbenchmarks sind Herstellerangaben.** Sie werden als solche gekennzeichnet und nicht als Eignungsnachweis verwendet.
5. **Keine eigenen Messwerte behaupten.** Was nur der Spike liefern kann, steht als «vom Spike zu liefern» im Text. Rechnungen aus belegten Werten heissen «Rechnung».
6. **Keine Modellaufrufe, keine Downloads von Gewichten, keine Installationen** im Rahmen der Recherche. Nichts unter `spikes/local-ai/` und nichts an Ollama anfassen.
7. **Nur neutrale Suchanfragen** ohne Firmen-, Produkt- oder Personennamen des Auftraggebers.
8. **Beispiele nur synthetisch** gemäss Team-Charter Abschnitt 11 (reservierte Domains, erfundene Namen, rechnerisch gültige, erfundene Kennzeichen).
9. **Spezifikationstreue:** Annahmen als «Annahme», Abweichungen als «Änderungsvorschlag» mit Begründung.
10. **Dokumentkopf und Abschnitt «Offene Punkte»** gemäss Charter Abschnitt 10; Richtwert 100 bis 350 Zeilen; Tabellen vor Prosa.

## 5. Zusammenhang mit Spike und Backlog

```mermaid
flowchart LR
  R["Faktenblätter (dieses Verzeichnis)"] --> K["kandidatenliste.md"]
  K --> E["evaluationsplan-modellvergleich.md"]
  E --> S["Local-AI-Spike: Messung"]
  S --> A["ADR-003: Modell, Runtime, Lizenz"]
  A --> M["Freigabemanifest: Commit, Digest, Lizenz"]
```

| Ergebnis dieses Verzeichnisses | Abnehmer | Backlog-Bezug |
|---|---|---|
| kurze Liste und Ausschlussgründe | Spike, ADR-003 | LAI-01, LAI-02 |
| Lizenzbefunde | Supply-Chain/Lizenz-Analyse, juristische Prüfung | LIC-03 (siehe `tech-stack-und-lizenzen.md`) |
| Commit-Hashes der Kandidaten | Modellbeschaffung | LAI-09 |
| Evaluationsplan | Benchmark-Harness, Holdout | LAI-02, QA-01 |

Für den Demo-Schnitt D1 (Team-Charter Abschnitt 13) ist der lokale Klassifizierer optional. D1 hängt nicht von einer Entscheidung aus diesem Verzeichnis ab.

## 6. Offene Punkte

| Nr. | Punkt | Empfehlung |
|---|---|---|
| O1 | Zehn der zwölf geplanten Faktenblätter lagen bei Erstellung dieses Index noch nicht vor | Statusspalte in Abschnitt 3 nachführen, sobald die Blätter vorliegen |
| O2 | Doppelungen zwischen den Faktenblättern und `lokale-ki-architektur.md` | jedes Blatt verweist auf die Architektur und führt nur Ergänzungen oder Korrekturen |
| O3 | Recherchestand altert schnell (mehrere Repositories wurden im Dezember 2026 geändert) | vor dem Spike Commit-Hashes neu abrufen und im Freigabemanifest pinnen |
