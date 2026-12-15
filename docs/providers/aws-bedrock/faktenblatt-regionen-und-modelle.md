# Faktenblatt AWS Bedrock: Region Zürich, Modellverfügbarkeit und Inferenzprofile

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Schritt 6, §08 Varianten und Release Gate, §09 «Vor Providerfreigabe dokumentieren»

Rolle: Cloud-Integrationsarchitekt. Abrufdatum aller Quellen: 15.12.2026 (Schweizer Zeit). Quellenkürzel [Q1] bis [Q12] stehen in Abschnitt 9.

Abgrenzung: Dieses Blatt beantwortet nur die Frage, **wo** eine Anfrage an Amazon Bedrock verarbeitet werden kann. Datenaufbewahrung, Missbrauchsüberwachung, Adapter, Authentisierung, Kontingente und Preise sind eigene Arbeitspakete.

## 1. Kernaussagen

1. In der Region `eu-central-2` (Zürich) ist laut AWS-Dokumentation **kein Textgenerierungsmodell regionsgebunden aufrufbar**. Das einzige Modell mit Aufrufart «In-Region» in Zürich ist das Einbettungsmodell Titan Text Embeddings V2 [Q1].
2. Claude-Modelle sind aus Zürich nur über regionsübergreifende Inferenzprofile erreichbar: geografisch (`eu.`) oder global (`global.`) [Q1].
3. Ein Aufruf aus Zürich mit einem `eu.`-Profil **kann die Schweiz verlassen**. Zielregionen sind Zürich, Frankfurt, Stockholm, Mailand, Spanien, Irland und Paris. AWS wählt die Zielregion je Anfrage selbst [Q2] [Q4].
4. Ein Aufruf aus Zürich mit einem `global.`-Profil kann in jeder unterstützten kommerziellen AWS-Region weltweit verarbeitet werden [Q5] [Q6].
5. Amazon Nova, Mistral und Meta (Llama) haben in Zürich **keine** Aufrufart: weder regionsgebunden noch über ein Profil mit Quellregion Zürich [Q1].
6. Folge für das Produkt: Eine Route «Bedrock, Verarbeitung ausschliesslich in der Schweiz» ist für Textgenerierung nach heutigem Dokumentationsstand **nicht herstellbar**. Erreichbar ist höchstens die Einstufung «nur EU» (genauer: Schweiz oder EU, nicht steuerbar).

## 2. Begriffe und Aufrufarten

| Aufrufart | Kennung im Feld `modelId` | Verarbeitungsort laut AWS | Quelle |
|---|---|---|---|
| On-Demand in der Region («In-Region») | Modell-ID ohne Präfix, z. B. `anthropic.claude-sonnet-5-5` | «Request is processed entirely within the single AWS Region you specify» | [Q1] |
| Inferenzprofil geografisch («Geo») | Präfix der Geografie, z. B. `eu.anthropic.claude-sonnet-5-5` | Eine Region innerhalb der Geografie; Prompts und Ausgaben können sich innerhalb der Geografie bewegen, nicht darüber hinaus | [Q1] [Q4] |
| Inferenzprofil global | Präfix `global.`, z. B. `global.anthropic.claude-sonnet-5-5` | Jede unterstützte kommerzielle Region weltweit, keine geografische Einschränkung | [Q1] [Q5] |
| Provisioned Throughput | ARN des bereitgestellten Modells | Region des Kaufs; Inferenzprofile unterstützen Provisioned Throughput nicht | [Q3] [Q7] |
| Anwendungs-Inferenzprofil | ARN im eigenen Konto | Erbt den Verarbeitungsort des zugrunde liegenden Modells oder Systemprofils | [Q2] |

Begriffe der Profile [Q2]:

- **Quellregion:** Region, an deren Endpunkt die Anfrage gestellt wird.
- **Zielregion:** Region, in die Bedrock die Anfrage weiterleiten kann.
- Die Zielregionen eines Profils **hängen von der Quellregion ab**. AWS schreibt ausdrücklich: «Don't rely on the geographic prefix in an inference profile ID alone to determine where requests can be routed.» [Q2]
- Geografische Profile haben laut AWS eine unveränderliche Liste von Zielregionen; die Zielregionen eines globalen Profils können mit neuen Regionen wachsen [Q2].

Endpunkte: Regionsübergreifende Inferenz gibt es nur am Endpunkt `bedrock-runtime.{region}.amazonaws.com`, nicht am Endpunkt `bedrock-mantle.{region}.api.aws` [Q8]. In Zürich ist für kein Modell der vier untersuchten Familien eine Aufrufart am Endpunkt `bedrock-mantle` ausgewiesen [Q1].

## 3. Tabelle A: Quellregion Zürich (`eu-central-2`)

Lesehilfe: «ja» und «nein» entsprechen den Symbolen der AWS-Tabelle «Regional availability by models» [Q1], Zeile `eu-central-2 (Zurich)`. Fehlt die Zeile Zürich in der Modelltabelle, steht «keine Zeile». Die Tabelle wurde am 15.12.2026 als HTML abgerufen und maschinell ausgewertet (Abschnitt 8).

### 3.1 Anthropic Claude

| Modell | In-Region | Profil EU | Profil global | Profil-IDs laut Modellkarte | Einstufung |
|---|---|---|---|---|---|
| Claude Sonnet 5.5 | nein | ja | ja | `eu.anthropic.claude-sonnet-5-5`, `global.anthropic.claude-sonnet-5-5` | EU-Profil: nur EU · global: nur global |
| Claude Opus 5.5 | nein | ja | ja | `eu.anthropic.claude-opus-5-5`, `global.anthropic.claude-opus-5-5` | EU-Profil: nur EU · global: nur global |
| Claude Haiku 5.5 | nein | ja | ja | `eu.anthropic.claude-haiku-5-5`, `global.anthropic.claude-haiku-5-5` | EU-Profil: nur EU · global: nur global |
| Claude Opus 5 | nein | ja | ja | `eu.anthropic.claude-opus-5`, `global.anthropic.claude-opus-5` | EU-Profil: nur EU · global: nur global |
| Claude Sonnet 5 | nein | ja | ja | `eu.anthropic.claude-sonnet-5`, `global.anthropic.claude-sonnet-5` | EU-Profil: nur EU · global: nur global |
| Claude Opus 4.8 | nein | ja | ja | `eu.anthropic.claude-opus-4-8`, `global.anthropic.claude-opus-4-8` | EU-Profil: nur EU · global: nur global |
| Claude Opus 4.7 | nein | ja | ja | `eu.anthropic.claude-opus-4-7`, `global.anthropic.claude-opus-4-7` | EU-Profil: nur EU · global: nur global |
| Claude Sonnet 4.6 | nein | ja | ja | `eu.anthropic.claude-sonnet-4-6`, `global.anthropic.claude-sonnet-4-6` | EU-Profil: nur EU · global: nur global |
| Claude Opus 4.6 | nein | ja | ja | `eu.anthropic.claude-opus-4-6-v1`, `global.anthropic.claude-opus-4-6-v1` | EU-Profil: nur EU · global: nur global |
| Claude Haiku 4.5 | nein | ja | ja | `eu.anthropic.claude-haiku-4-5-20251001-v1:0`, `global.anthropic.claude-haiku-4-5-20251001-v1:0` | EU-Profil: nur EU · global: nur global |
| Claude Sonnet 4.5 | nein | Eintrag «EOL: 2027-04-08» | Eintrag «EOL: 2027-04-08» | Modellkarte nicht ausgewertet | auslaufend, nicht als Route vorsehen |
| Claude Opus 4.5 | nein | Eintrag «EOL: 2027-05-23» | Eintrag «EOL: 2027-05-23» | Modellkarte nicht ausgewertet | auslaufend, nicht als Route vorsehen |
| Claude Fable 5.2 | nein | nein | ja | `global.anthropic.claude-fable-5-2` | nur global |
| Claude Mythos 5.2 | nein | nein | ja | `global.anthropic.claude-mythos-5-2` | nur global |
| Claude Fable 5.1, Mythos 5.1, Fable 5 | nein | nein | ja | Fable 5.1: `global.anthropic.claude-fable-5-1`; übrige Modellkarten nicht ausgewertet | nur global |
| Claude 3 Haiku, Claude 3.5 Sonnet | Eintrag «EOL: 2026-11-13» bzw. «EOL: 2026-07-30» | nein | nein | – | Datum überschritten, keine Route |

Quellen: Spalten 2 bis 4 [Q1]; Profil-IDs und Zielregionen [Q9]. Für alle zehn Modelle mit EU-Profil nennt die jeweilige Modellkarte für die Quellregion Zürich dieselbe Liste von Zielregionen (Abschnitt 4.1).

### 3.2 Amazon, Mistral AI, Meta

| Modell oder Familie | In-Region | Profil EU | Profil global | Einstufung für Zürich | Quelle |
|---|---|---|---|---|---|
| Titan Text Embeddings V2 (`amazon.titan-embed-text-v2:0`, Einbettungen, keine Textgenerierung) | ja | nein | nein | **Verarbeitung Schweiz** | [Q1] [Q10] |
| Amazon Ergo-1.0 | nein | nein | ja (`global.amazon.ergo-1.0`) | nur global | [Q1] [Q10] |
| Amazon Nova Pro, Nova Lite, Nova Micro, Nova 2 Lite, Nova 2 Sonic, Nova 2.5 Sonic | keine Zeile | keine Zeile | keine Zeile | aus Zürich nicht aufrufbar | [Q1] |
| Mistral AI, alle 14 gelisteten Modelle | keine Zeile | keine Zeile | keine Zeile | aus Zürich nicht aufrufbar | [Q1] |
| Meta Llama, alle 12 gelisteten Modelle | keine Zeile | keine Zeile | keine Zeile | aus Zürich nicht aufrufbar | [Q1] |

Ausserhalb der vier untersuchten Familien zeigt [Q1] für Zürich nur Profile: Cohere mit `eu.`- und `global.`-Profil, OpenAI, Moonshot AI und xAI nur mit `global.`-Profil. Keine dieser Zeilen hat «In-Region».

Bestätigung über die Modellkarten: Die EU-Profile `eu.amazon.nova-pro-v1:0`, `eu.amazon.nova-2-lite-v1:0` und `eu.mistral.pixtral-large-2502-v1:0` führen Zürich weder als Quell- noch als Zielregion [Q10] [Q11].

### 3.3 Provisioned Throughput in Zürich

| Aussage | Quelle |
|---|---|
| Die Liste «Supported Region and models for Provisioned Throughput» enthält `eu-central-2` nicht. | [Q7] |
| EU-Regionen kommen dort nur für Einbettungsmodelle vor (Titan Multimodal Embeddings G1, Cohere Embed) und nur in `eu-central-1`, `eu-west-1`, `eu-west-2`, `eu-west-3`. | [Q7] |
| Inferenzprofile unterstützen Provisioned Throughput nicht. | [Q3] |
| Die Dienststufe «Reserved» ist in den ausgewerteten Modellkarten für Claude Sonnet 5.5, Opus 5.5, Haiku 5.5 und Opus 5 als nicht unterstützt markiert. | [Q9] |

Ergebnis: Provisioned Throughput ist kein Weg zu einer Schweizer Verarbeitung für Textgenerierung.

## 4. Regionsübergreifende Inferenzprofile im Detail

### 4.1 EU-Profile mit Quellregion Zürich

Gilt laut Modellkarten identisch für die zehn Claude-Modelle mit EU-Profil aus Tabelle 3.1 [Q9].

| Quellregion | Zielregionen des `eu.`-Profils | Schweiz verlassen möglich |
|---|---|---|
| `eu-central-2` (Zürich) | `eu-central-1` (Frankfurt), `eu-central-2` (Zürich), `eu-north-1` (Stockholm), `eu-south-1` (Mailand), `eu-south-2` (Spanien), `eu-west-1` (Irland), `eu-west-3` (Paris) | ja: nach Deutschland, Schweden, Italien, Spanien, Irland, Frankreich |
| `eu-central-1` (Frankfurt) und die übrigen EU-Regionen | Frankfurt, Stockholm, Mailand, Spanien, Irland, Paris | Zürich ist **kein** Ziel |
| `eu-west-2` (London) | wie Frankfurt, zusätzlich `eu-west-2` (London) | Vereinigtes Königreich nur bei Quellregion London |

Feststellungen:

1. Zürich ist nur dann Zielregion, wenn Zürich auch Quellregion ist. Aus Zürich ist London kein Ziel.
2. Die Wahl der Zielregion trifft Bedrock je Anfrage («automatically routed to one of the destination Regions […] optimizing for performance») [Q2]. Eine Einstellung «nur Zürich» innerhalb des Profils ist in der Dokumentation nicht beschrieben.
3. Die tatsächliche Zielregion steht nachträglich im CloudTrail-Eintrag der Quellregion im Feld `additionalEventData.inferenceRegion` [Q3].
4. AWS zur Datenhaltung bei geografischen Profilen: Die Daten verbleiben in der Geografie; Prompts und Ausgaben können die Quellregion verlassen; soweit AWS für die Missbrauchserkennung speichert, geschieht das in der Zielregion [Q4]. Details gehören in das Paket Aufbewahrung.
5. Übertragung zwischen Regionen laut AWS verschlüsselt und im AWS-Netz, nicht über das öffentliche Internet [Q3].
6. Zielregionen können Regionen sein, die im eigenen Konto nicht aktiviert sind [Q2] [Q3].
7. Sperrt eine Service Control Policy eine der Zielregionen ohne Profil-Ausnahme, schlägt die Anfrage fehl [Q2] [Q4]. Ein Regionsverbot auf Organisationsebene verengt das Profil also nicht auf Zürich, sondern macht es unbrauchbar.

### 4.2 Globale Profile mit Quellregion Zürich

| Punkt | Sachstand | Quelle |
|---|---|---|
| Zielregionen | Alle unterstützten kommerziellen AWS-Regionen weltweit; die Menge kann wachsen | [Q2] [Q5] |
| Beispiel Claude Opus 4.6 | Modellkarte listet Regionen in Amerika, EMEA (inkl. Zürich, London, Tel Aviv, VAE, Bahrain, Kapstadt) und Asien-Pazifik | [Q9] |
| Verlassen der Schweiz | ja, in jede dieser Regionen, auch ausserhalb Europas | [Q5] |
| Sperre | Explizites Deny mit `aws:RequestedRegion` gleich `unspecified` und `bedrock:InferenceProfileArn` passend auf `…:inference-profile/global.*` | [Q5] |
| Protokoll | CloudWatch und CloudTrail schreiben in der Quellregion | [Q5] |

Widerspruch in der AWS-Dokumentation: [Q2] enthält noch den Satz, das globale Profil werde «currently only» für Claude Sonnet 4 aus fünf Quellregionen unterstützt. Die Verfügbarkeitstabelle [Q1] und die Modellkarten [Q9] weisen globale Profile für viele Modelle und für Zürich aus. Wir stützen uns auf [Q1] und [Q9] und halten den Widerspruch als offenen Punkt fest.

### 4.3 Sonderstatus Zürich

AWS führt die Aufrufart «In-Region inference» in `eu-central-2` als «inference profile with limited model selection»: engere Modellauswahl, neue Modelle oder Versionen erscheinen möglicherweise nicht oder deutlich später, Nachfolgemodelle sind nach einem Lebensende nicht zugesichert, Kontingenterhöhungen können länger dauern [Q12]. Dasselbe gilt für London (`eu-west-2`).

Die Einschränkung betrifft laut [Q12] nur die Aufrufart «In-Region». Geografische und globale Profile, die aus Zürich aufgerufen werden, behalten die normale Modellauswahl, leiten aber eben auch aus Zürich hinaus («route requests outside these Regions»). Neue Modelle kommen in Zürich also voraussichtlich zuerst als `eu.`- oder `global.`-Profil, nicht als Schweizer Route.

## 5. Tabelle B: EU-Regionen (ohne Zürich), direkter Aufruf und Profile

Nur Textgenerierung. «rt» steht für Endpunkt `bedrock-runtime`, «mantle» für `bedrock-mantle`. London liegt im Vereinigten Königreich und gehört nicht zur EU; es ist nur aufgeführt, weil AWS es unter dem Regionspräfix `eu-` führt. Quelle aller Zeilen: [Q1].

| Familie | Modell | In-Region aufrufbar in | Profil EU aus EU-Regionen | Profil global | Einstufung |
|---|---|---|---|---|---|
| Claude | Sonnet 5.5, Opus 5.5, Haiku 5.5 | London (rt) | ja | ja | London: Vereinigtes Königreich · sonst nur EU bzw. nur global |
| Claude | Sonnet 5 | London (rt); Stockholm, Irland (mantle) | ja | ja | In-Region Stockholm oder Irland: nur EU |
| Claude | Opus 5, Opus 4.8, Opus 4.7, Haiku 4.5 | Stockholm, Irland (mantle) | ja | ja | In-Region: nur EU |
| Claude | Sonnet 4.6, Opus 4.6 | London (rt) | ja | ja | London: Vereinigtes Königreich · sonst nur EU bzw. nur global |
| Claude | Fable 5.2, Mythos 5.2, Fable 5.1, Mythos 5.1, Fable 5 | keine | nein | ja | nur global |
| Nova | Nova Pro, Nova Micro | London (rt) | ja (Frankfurt, Stockholm, Mailand, Spanien, Irland, Paris) | nein | EU-Profil: nur EU |
| Nova | Nova Lite | London, Stockholm (rt) | ja | nein | Stockholm In-Region: nur EU |
| Nova | Nova 2 Lite | keine | ja (nicht London) | ja | EU-Profil: nur EU · global: nur global |
| Mistral | Mistral Large (`mistral.mistral-large-2402-v1:0`), Mixtral 8x7B, Mistral 7B | Irland, London, Paris (rt) | nein | nein | In-Region Irland oder Paris: nur EU |
| Mistral | Ministral 3B, Ministral 3 8B, Ministral 14B 3.0, Magistral Small 2509, Voxtral Mini, Voxtral Small | Mailand, Irland, London (rt und mantle) | nein | nein | In-Region Mailand oder Irland: nur EU |
| Mistral | Devstral 2 123B (Status «Legacy», EOL 30.03.2027) | Frankfurt, Stockholm, Mailand, Irland, London | nein | nein | auslaufend |
| Mistral | Pixtral Large | keine | ja (Frankfurt, Stockholm, Irland, Paris) | nein | nur EU |
| Mistral | Mistral Large 3, Mistral Small, Mistral Large 2407 | keine EU-Zeile | nein | nein | in EU-Regionen nicht aufrufbar |
| Meta | Llama 3 70B, Llama 3 8B (70B: Status «Legacy», EOL 30.03.2027) | London (rt) | nein | nein | nur Vereinigtes Königreich, auslaufend |
| Meta | Llama 4, Llama 3.3, Llama 3.1, Llama 3.2 11B und 90B | keine EU-Zeile | nein | nein | in EU-Regionen nicht aufrufbar |
| Meta | Llama 3.2 1B und 3B | – | EU-Zeilen ohne Unterstützungssymbol (auslaufend) | nein | keine Route |

Zielregionen der EU-Profile für Nova und Pixtral unterscheiden sich von jenen für Claude (zum Beispiel Nova Pro aus Frankfurt: nur Frankfurt, Stockholm, Irland, Paris) [Q10] [Q11]. Die Liste ist also je Profil und je Quellregion einzeln zu prüfen.

## 6. Regeln für die Routenfreigabe im Gateway (Bezug §02 Schritt 6)

1. **Eine Route ist ein festes Tripel.** Freigegeben wird genau `(Endpunkt-Host, Quellregion, modelId)`, zum Beispiel `(bedrock-runtime.eu-central-2.amazonaws.com, eu-central-2, eu.anthropic.claude-sonnet-5-5)`. Keine Platzhalter, keine Präfix-Muster, keine Ableitung aus einem Modellnamen.
2. **Die Jurisdiktionsklasse wird aus der Zielregionsliste abgeleitet, nicht aus dem Präfix.** Klasse `CH` nur, wenn alle Zielregionen in der Schweiz liegen. Klasse `EU` nur, wenn alle Zielregionen in der Schweiz oder in EU-Mitgliedstaaten liegen. Sonst `GLOBAL`. Eine Zielregion London führt zu einer eigenen Klasse `UK`, nicht zu `EU`.
3. **Modell-IDs ohne Präfix** sind nur in Regionen zulässig, in denen [Q1] für dieses Modell «In-Region» ausweist. Für Zürich betrifft das derzeit kein Textgenerierungsmodell.
4. **`eu.`-Profile** dürfen höchstens als Klasse `EU` freigegeben werden, auch bei Quellregion Zürich. Die Bezeichnung «Verarbeitung Schweiz» ist für diese Routen verboten.
5. **`global.`-Profile** sind immer Klasse `GLOBAL`. Sie sind standardmässig deaktiviert und brauchen eine ausdrückliche Freigabe je Mandant.
6. **Andere Geografie-Präfixe** (`us.`, `ca.`, `apac.`, `au.`, `jp.`, `in.`) lehnt die Routenprüfung ab, solange keine eigene Freigabe mit Zielregionsliste vorliegt.
7. **Kein Ausweichen.** Bei Drosselung, Fehler oder Nichtverfügbarkeit wechselt das Gateway weder Profil noch Region noch Modell. Insbesondere kein Wechsel von `eu.` auf `global.` und kein Wechsel der Quellregion. Die Anfrage endet mit dem Fehlervertrag aus §06.
8. **Anwendungs-Inferenzprofile und ARN bereitgestellter Modelle** sind nur zulässig, wenn die Freigabe das darunterliegende Modell oder Systemprofil nennt. Die Klasse wird von dort geerbt.
9. **Technische Zweitsicherung im AWS-Konto:** Die IAM-Richtlinie der Gateway-Rolle erlaubt `bedrock:InvokeModel` nur auf die ARN der freigegebenen Profile und Modelle. Ein explizites Deny für globale Profile gemäss [Q5] ist gesetzt, solange keine Route der Klasse `GLOBAL` freigegeben ist.
10. **Nachweis bei Freigabe:** Für jede Route wird in der Quellregion `GetInferenceProfile` aufgerufen und die Liste der Zielregionen mit Datum abgelegt (Verfahren laut [Q2]). Weicht die Liste von der dokumentierten ab, bleibt die Route deaktiviert.
11. **Wiederholte Prüfung:** Der Nachweis aus Regel 10 wird bei jeder Änderung der Route und mindestens monatlich wiederholt. Bei `global.`-Profilen kann sich die Liste ohne Änderung der Profil-ID ändern [Q2]; eine Abweichung deaktiviert die Route.
12. **Laufende Kontrolle:** Das Feld `additionalEventData.inferenceRegion` aus CloudTrail [Q3] wird als Metadatum ausgewertet. Eine Region ausserhalb der freigegebenen Liste löst einen Alarm «unerwarteter Egress» nach §08 aus. Annahme: CloudTrail ist im AWS-Konto für Bedrock aktiviert; Inhalte werden dabei nicht protokolliert (im Paket Aufbewahrung zu belegen).
13. **Lebensende:** Eine Route wird nicht freigegeben, wenn [Q1] für die Kombination ein EOL-Datum statt eines Unterstützungssymbols zeigt. Ein Nachfolgemodell ist eine neue Route mit eigener Freigabe, kein automatischer Ersatz.
14. **Anzeige für Kundschaft:** Oberfläche und Unterlagen nennen je Route die Klasse und die Liste der Zielländer. Für `eu.`-Routen aus Zürich lautet die Angabe: «Verarbeitung in der Schweiz oder in Deutschland, Schweden, Italien, Spanien, Irland, Frankreich; die Region wird vom Anbieter je Anfrage gewählt.»

## 7. Zugriffsland und Konzernsitz des Betreibers

Dieser Punkt ist vom Verarbeitungsort getrennt zu dokumentieren (§09 «Subprozessoren und Zugriffsländer»). Sachstand ohne Wertung; rechtliche Prüfung erforderlich.

| Punkt | Sachstand | Beleg |
|---|---|---|
| Vertragspartei für Kundschaft in Europa, Nahost und Afrika (ohne Südafrika) | Amazon Web Services EMEA SARL, 38 Avenue John F. Kennedy, L-1855 Luxemburg | [Q13], Stand der Vereinbarung «Last Updated: October 29, 2026» |
| Zuordnung der Schweiz zu dieser Ländergruppe | nicht abgerufen (verwiesene Länderliste) | UNVERIFIZIERT (Modellwissen): die Schweiz zählt zur Gruppe EMEA |
| Vertragspartei für nicht gelistete Länder | Amazon Web Services, Inc., 410 Terry Avenue North, Seattle, WA, USA | [Q13] |
| Konzernmutter | Amazon.com, Inc. mit Sitz in den USA | UNVERIFIZIERT (Modellwissen) |
| Anbieter der Claude-Modelle auf Bedrock | Drittanbietermodell, über AWS Marketplace angeboten und abgerechnet | [Q9] |
| Länder, aus denen Betriebs- und Supportpersonal zugreifen kann | in diesem Paket nicht erhoben | offen, siehe Offene Punkte |

Eine Verarbeitung in einer Schweizer oder EU-Region sagt nichts darüber aus, aus welchen Ländern Personal oder Behörden auf den Betreiber einwirken können. Beide Angaben gehören getrennt in die Subprozessorliste und in die Kundendokumentation. Rechtliche Prüfung erforderlich (DSG Art. 16 ff.).

## 8. Vorgehen der Prüfung

| Schritt | Befehl oder Vorgehen | Ergebnis |
|---|---|---|
| Abruf Verfügbarkeitstabelle | `curl` auf [Q1] | HTTP 200, 1'716'636 Bytes |
| Auswertung | Python-Standardbibliothek: je Modelltabelle die Zeilen `eu-*` gelesen, Symbole «supported» und «not-supported» gezählt | 41 Modelltabellen mit Zeile `eu-central-2`; davon genau eine mit «In-Region» (Titan Text Embeddings V2) |
| Abruf Modellkarten | `curl` auf 25 Modellkarten ([Q9] bis [Q11]) | je HTTP 200; Abschnitt «Geo inference details» gelesen |
| Übrige Seiten | Webabruf [Q2] bis [Q8], [Q12], [Q13] | Zitate oben wörtlich übernommen |
| Zweitprüfung (15.12.2026, 00:45) | erneuter `curl` auf [Q1], [Q2], [Q5], [Q7], [Q12] und Modellkarte Sonnet 5.5; Auswertung der Zeile `eu-central-2` mit Python-Standardbibliothek | unverändert: 41 Tabellen mit Zeile Zürich, nur eine «In-Region»; Zielregionsliste Zürich wie Abschnitt 4.1; `eu-central-2` fehlt in [Q7]; Satz «currently only … Claude Sonnet 4» weiterhin in [Q2] |

Grenzen: Ausgewertet wurde die öffentliche Dokumentation, kein AWS-Konto. Ein Aufruf von `ListInferenceProfiles` und `GetInferenceProfile` in `eu-central-2` steht aus (Regel 10). Die Dokumentation ändert häufig; alle Angaben gelten für den 15.12.2026.

## 9. Quellen

Alle abgerufen am 15.12.2026.

| Kürzel | Seite | URL |
|---|---|---|
| Q1 | Regional availability by models | https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html |
| Q2 | Supported Regions and models for inference profiles | https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html |
| Q3 | Cross-Region inference, Übersicht | https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html |
| Q4 | Geographic cross-Region inference | https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html |
| Q5 | Global cross-Region inference | https://docs.aws.amazon.com/bedrock/latest/userguide/global-cross-region-inference.html |
| Q6 | Models at a glance | https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html |
| Q7 | Supported Region and models for Provisioned Throughput | https://docs.aws.amazon.com/bedrock/latest/userguide/prov-thru-supported.html |
| Q8 | Inference endpoints supported by Amazon Bedrock | https://docs.aws.amazon.com/bedrock/latest/userguide/endpoints.html |
| Q9 | Modellkarten Claude (Sonnet 5.5, Opus 5.5, Haiku 5.5, Opus 5, Sonnet 5, Opus 4.8, Opus 4.7, Sonnet 4.6, Opus 4.6, Haiku 4.5, Fable 5.2, Mythos 5.2, Fable 5.1) | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html (übrige nach demselben Muster `model-card-anthropic-claude-<name>.html`) |
| Q10 | Modellkarten Amazon (Nova Pro, Nova Lite, Nova Micro, Nova 2 Lite, Ergo-1.0, Titan Text Embeddings V2) | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-pro.html (übrige nach demselben Muster) |
| Q11 | Modellkarten Mistral AI und Meta (Pixtral Large, Mistral Large, Devstral 2 123B, Magistral Small 2509, Llama 3 70B, Llama 3.2 3B) | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-mistral-ai-pixtral-large.html (übrige nach demselben Muster) |
| Q12 | Inference profiles with limited model selection | https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-limited-model-selection.html |
| Q13 | AWS Customer Agreement, Abschnitt 12 | https://aws.amazon.com/agreement/ |

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Bedrock bietet aus Zürich keine Textgenerierung mit Verarbeitung nur in der Schweiz. | a) Bedrock nur als Route der Klasse `EU` anbieten · b) Bedrock im Pilot weglassen · c) Schweizer Verarbeitung über andere Anbieter oder lokale Modelle abdecken | a) und c) kombiniert; in Unterlagen ausdrücklich «Schweiz oder EU» schreiben |
| 2 | Nachweis im echten Konto fehlt (`GetInferenceProfile` in `eu-central-2`). | vor Pilot ausführen und ablegen | Pflicht vor Routenfreigabe (Regel 10) |
| 3 | Widerspruch in der AWS-Dokumentation zu globalen Profilen ([Q2] gegen [Q1], [Q9]). | beim Anbieter klären oder nur auf Kontonachweis stützen | Kontonachweis; `global.`-Routen bleiben deaktiviert |
| 4 | Zugriffsländer für Betrieb und Support sowie Zuordnung der Schweiz zur Vertragspartei sind nicht belegt. | im Paket Vertragsgrundlagen erheben | vor Providerfreigabe dokumentieren (§09), rechtliche Prüfung erforderlich |
| 5 | London ist bei mehreren Modellen die einzige Region mit «In-Region» unter dem Präfix `eu-`. | eigene Klasse `UK` führen oder London ausschliessen | London im Pilot ausschliessen |
| 6 | Sonderstatus «limited model selection» für Zürich: Modellnachschub nicht zugesichert. | bei Planung als Risiko führen | Risiko in ADR-004 Hosting/Provider-Verträge aufnehmen |
| 7 | Regel 2 führt die Klasse `UK` ein, die in der Spezifikation nicht vorkommt. | Änderungsvorschlag: Jurisdiktionsklassen `CH`, `EU`, `UK`, `GLOBAL` im Routenmodell festlegen | per ADR entscheiden |
