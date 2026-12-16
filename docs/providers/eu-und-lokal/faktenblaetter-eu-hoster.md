# Faktenblätter EU-Hoster mit OpenAI-kompatiblen Endpunkten

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master-Spezifikation v0.2 §02 Request Lifecycle Schritt 6, §08 Varianten, §09 «Vor Providerfreigabe dokumentieren», P05, P09; Kompatibilitäts-Checkliste KC-DPA-01 bis -10

## 1. Zweck und Regeln

EU-Hoster sind Ausweichkandidaten, wenn kein Schweizer Angebot passt (P09: CH-Hosting als Ziel). Mistral La Plateforme hat ein eigenes Faktenblatt und fehlt hier. Die Rubriken entsprechen den Faktenblättern der Schweizer Hoster.

1. Jede Aussage zu Modellen, Limits, Standorten, Aufbewahrung und Verträgen trägt eine Quellen-ID aus Abschnitt 6. Ohne Quelle steht «UNVERIFIZIERT (Modellwissen)».
2. Alle Angaben sind Selbstauskünfte der Anbieter aus öffentlicher Dokumentation. Keine Aussage wurde mit einem Konto, einem Vertrag oder einer Testanfrage geprüft.
3. Region und Zero-Retention werden nie aus dem Modellnamen, dem Hostnamen oder einem Marketingtext allein abgeleitet. Ein Kürzel wie `eu01` im Hostnamen ist ein Hinweis, kein Beleg.
4. Rechtliches ist Sachstand, keine Bewertung. Für jeden Kandidaten gilt: rechtliche Prüfung erforderlich. Kein Kandidat wird hier als zulässig oder unbedenklich eingestuft.
5. Preise sind nicht erfasst. Kommerzielle Bewertung siehe internes Dokument, nicht im Repo.
6. Ohne vollständige Belege nach §09 bleibt jede Route deaktiviert (§09, Checkliste Regel 1). §02 Schritt 6 verbietet einen automatischen Regionswechsel; Kandidaten mit dynamischer Standortwahl sind entsprechend markiert.
7. Abrufdatum aller Quellen: 15.12.2026 (Zürcher Zeit). Einige Seiten lieferten beim Abruf HTTP 403; dort stützt sich der Text auf Suchergebnis-Auszüge der amtlichen Anbieterseite und ist so gekennzeichnet.

Kompatibilitätsgrad (Skala dieses Dokuments):

| Stufe | Bedeutung |
|---|---|
| K1 | Anbieter dokumentiert `POST /v1/chat/completions` und die Nutzung mit offiziellen OpenAI-SDKs. Abweichungen nicht dokumentiert, nicht selbst geprüft. |
| K2 | Wie K1, zusätzlich dokumentierte Abweichungen oder Einschränkungen. |
| K3 | Durch uns mit der Kompatibilitäts-Checkliste geprüft. Erreicht noch kein Kandidat. |

## 2. Übersicht

| Kandidat | Konzernsitz (Muttergesellschaft) | Verarbeitung laut Anbieter | Inhalte gespeichert | Training | Kompatibilität | Reifegrad |
|---|---|---|---|---|---|---|
| Scaleway Generative APIs | Frankreich | Paris, Frankreich [Q1, Q2] | nein (Standard), Batch 24 h [Q1] | nein [Q1] | K1 | produktiv (Anbieterangabe) |
| OVHcloud AI Endpoints | Frankreich | Gravelines, Frankreich / EU [Q5, Q6] | nein, nur Abrechnungsdaten [Q5, Q6] | nein [Q6] | K2 | produktiv; Batch Beta [Q6] |
| IONOS AI Model Hub | Deutschland | Deutschland, nur dort [Q8] | nein, Metadaten ja [Q8] | nein [Q8, Q9] | K1 | produktiv; häufige Modellwechsel [Q10] |
| STACKIT AI Model Serving | Deutschland | Region `eu01`, Standort nicht belegt | nein; E-Mail und Subject-ID 30 Tage in Logs [Q13] | nein [Q12, Q14] | K1 | produktiv mit SLA; Preview-Modelle ohne SLA [Q13] |
| Nebius Token Factory | Niederlande | öffentliche Endpunkte dynamisch, auch USA, Israel, Kanada möglich [Q15, Q17] | ja, ausser ZDR aktiv [Q15] | nein [Q15] | K1 | produktiv; für EU-Bindung nur dedizierte Endpunkte |

## 3. Faktenblätter

### 3.1 Scaleway Generative APIs

| Rubrik | Sachstand | Quelle |
|---|---|---|
| Konzernsitz und Rechtsordnung | Scaleway SAS, Paris; Teil der Iliad-Gruppe; französisches Recht. | UNVERIFIZIERT (Modellwissen) |
| Modelle | Open-Weight-Modelle als Serverless-API; aktuelle Liste nicht abgerufen (Seite HTTP 403). | UNVERIFIZIERT (Modellwissen) |
| Kompatibilitätsgrad | K1. Anbieter: offizielle OpenAI-Bibliotheken nutzbar, z. B. der Python-Client. Basis-URL `https://api.scaleway.ai/v1` nicht belegt. | [Q3]; Basis-URL UNVERIFIZIERT (Modellwissen) |
| Datenstandort | FAQ: alle Modelle in einem Rechenzentrum in Paris, betrieben von OPCORE. Datenschutzerklärung: Personendaten «may be stored» in Paris. | [Q2, Q4] (Suchauszug) |
| Zugriffsländer | Nicht belegt (Support, Betrieb, Konzerngesellschaften). | offen |
| Aufbewahrung und Missbrauchslogs | Inhalte von Eingaben und Ausgaben werden nicht erhoben, gelesen oder ausgewertet; Standardverarbeitung speichert keine Daten. Batch: Eingaben 24 h. Anfrage-Metadaten (HTTP-Aufrufe, Statuscodes, Zeitstempel) werden gespeichert; aggregierte, anonymisierte Daten bis 6 Monate. Missbrauchsprüfung nicht beschrieben. | [Q1] (Suchauszug) |
| Trainingsnutzung | Keine Wiederverwendung der Inhalte. | [Q1] (Suchauszug) |
| Vertragsgrundlagen | AVV/DPA und Liste der Unterauftragsbearbeiter nicht gesichtet. | offen |
| Reifegrad (EU-Hoster) | produktiv laut Anbieter. Begründung: öffentlich buchbar, OpenAI-Kompatibilität dokumentiert. Einschränkung: Kernseiten für uns nur über Suchauszüge lesbar, Vertrag nicht gesichtet. | [Q3] |

§09 belegt: Region (Anbieterangabe), Aufbewahrung, Training. Offen: Vertrag/AVV, Unterauftragsbearbeiter, Supportregionen, Löschbarkeit, Sicherheitsnachweise, Transfermechanismus.

### 3.2 OVHcloud AI Endpoints

| Rubrik | Sachstand | Quelle |
|---|---|---|
| Konzernsitz und Rechtsordnung | OVH Groupe SA, Roubaix; französisches Recht; börsenkotiert. | UNVERIFIZIERT (Modellwissen) |
| Modelle | «More than 20 open-weight models»; Beispiele auf der Produktseite: Olala 1.0 mini, DeepSeek 4.1 Flash 1017 (Sprachmodelle), Solaria-3 (Audio). Vollständiger Katalog nicht abgerufen. | [Q6] |
| Kompatibilitätsgrad | K2. «designed to be compatible with the OpenAI API»; JSON-Modus, Function Calling, Structured Outputs dokumentiert. Responses-API ohne Zustand (Verlauf muss jedes Mal mitgesendet werden). Basis-URL laut Suchauszug unter `oai.endpoints.kepler.ai.cloud.ovh.net/v1`. | [Q5]; Basis-URL [Q7] (Suchauszug) |
| Limits | Anonym 2 Anfragen/Minute je IP und Modell; mit Schlüssel 400 Anfragen/Minute je Projekt und Modell; Überschreitung HTTP 429. | [Q5] |
| Datenstandort | Dokumentation: «hosted in Europe»; Suchauszug: Infrastruktur in Gravelines, Frankreich. Produktseite: «hosted and run in the European Union». | [Q5, Q6, Q7] |
| Zugriffsländer | Nicht belegt. | offen |
| Aufbewahrung und Missbrauchslogs | «Data is not stored or shared during or after model use.» Produktseite: «We keep only the data required for billing purposes.» Formulierungen nicht deckungsgleich; Vertragstext entscheidet. Missbrauchsprüfung nicht beschrieben. | [Q5, Q6] |
| Trainingsnutzung | «Your data is never used to train our models». | [Q6] |
| Vertragsgrundlagen | Public Cloud Special Conditions gelten laut Dokumentation; eigene AI-Endpoints-Bedingungen und AVV nicht gesichtet. Unterauftragsbearbeiter nicht gesichtet. | [Q5]; Rest offen |
| Reifegrad (EU-Hoster) | produktiv für den Basismodus («Already available»); Batch-Modus Beta ohne SLA. Ein Nutzungslimit ist erst angedacht. | [Q5, Q6] |

§09 belegt: Region (Anbieterangabe, zwei Detailgrade), Aufbewahrung, Training. Offen: AVV, Unterauftragsbearbeiter, Supportregionen, Löschbarkeit, Sicherheitsnachweise, Transfermechanismus.

### 3.3 IONOS AI Model Hub

| Rubrik | Sachstand | Quelle |
|---|---|---|
| Konzernsitz und Rechtsordnung | IONOS SE, Montabaur; Mehrheitsaktionärin United Internet AG; deutsches Recht. | UNVERIFIZIERT (Modellwissen) |
| Modelle | Gelistet: Qwen3.5 9B, Mistral Small 24B, Qwen3.8 27B, Llama 3.3 70B, GPT-OSS 120B, Qwen3.5 397B A17B. Seit 2025 sieben Modelle zurückgezogen, zuletzt Mistral Nemo am 22.10.2026. | [Q10, Q11] |
| Kompatibilitätsgrad | K1. Dokumentation verweist auf «OpenAI compatible AI Model Hub endpoints». Basis-URL nicht belegt. | [Q9a]; Basis-URL UNVERIFIZIERT (Modellwissen) |
| Datenstandort | Alle Inferenz in Rechenzentren in Deutschland, «processed there and nowhere else». | [Q8] |
| Zugriffsländer | Betriebsdaten nur für Personal in der EU; kein Zugriff von ausserhalb der EU für Betrieb, Wartung, Support oder Fehleranalyse. | [Q8] |
| Aufbewahrung und Missbrauchslogs | Inhalte von Prompts und Ausgaben werden nie protokolliert. Metadaten (Zeit, Modell, Tokenzahl) für Abrechnung und Betrieb; Aufbewahrung «only for the period necessary», ohne Frist. Missbrauchsprüfung nicht beschrieben. | [Q8] |
| Trainingsnutzung | Inhalte werden nicht für Training, Fine-Tuning oder Verbesserung von Modellen genutzt (laut AVV). | [Q8, Q9] |
| Vertragsgrundlagen | AVV ist Vertragsbestandteil ohne separate Unterschrift; je Vertragsgesellschaft (DE, ES, FR, UK). «No third-party sub-processors are engaged for AI Model Hub.» Konzerninterne Stellen nicht aufgeschlüsselt. | [Q8] |
| Reifegrad (EU-Hoster) | produktiv. Begründung: Datenhandhabung schriftlich und konkret beschrieben. Risiko: kurze Modelllebenszyklen erzwingen wiederholte Abnahme (Checkliste Regel 8). | [Q8, Q10] |

§09 belegt: Region, Supportregion, Aufbewahrung (ohne Frist), Training, AVV-Verweis, Unterauftragsbearbeiter (keine Dritten). Offen: AVV-Text gesichtet, Löschfristen der Metadaten, Sicherheitsnachweise (ISO 27001 nur als Aussage [Q9]), Transfermechanismus.

### 3.4 STACKIT AI Model Serving

| Rubrik | Sachstand | Quelle |
|---|---|---|
| Konzernsitz und Rechtsordnung | STACKIT GmbH & Co. KG, Neckarsulm; Schwarz Gruppe; deutsches Recht. Leistungsschein trägt die Marke «schwarz digits». | [Q13] für Markenzugehörigkeit; Rest UNVERIFIZIERT (Modellwissen) |
| Modelle | Qwen3-VL 235B, Qwen3.8 27B, Llama 3.3 70B (FP8), GPT-OSS 120B, Gemma 4 31B, GPT-OSS 20B unterstützt; Bienenelfe 1.1 Public Preview. | [Q11a] |
| Kompatibilitätsgrad | K1. OpenAI-kompatible REST-API mit `/v1/chat/completions` und `/v1/embeddings`; Basis-URL `https://api.openai-compat.model-serving.eu01.onstackit.cloud/v1`. | [Q12, Q11a] |
| Limits | 200'000 bis 350'000 TPM und 30 bis 80 RPM je Modell; Ausgabetokens zählen fünffach. Limits als Antwort-Header. | [Q11a, Q13] |
| Datenstandort | Region `eu01` im Hostnamen; öffentliche IP «randomly assigned». Rechenzentrumsstandort Deutschland nicht belegt. | [Q12]; Standort UNVERIFIZIERT (Modellwissen) |
| Zugriffsländer | Nicht belegt. | offen |
| Aufbewahrung und Missbrauchslogs | Keine Speicherung von Kundendaten aus Anfragen; kein Backup von Anfragen. E-Mail und Subject-ID 30 Tage in Service-Logs. Keine kundenspezifischen Systemmetriken. Missbrauchsprüfung nicht beschrieben. | [Q12, Q13] |
| Trainingsnutzung | «We do not train any models using your data.» | [Q12, Q14] |
| Vertragsgrundlagen | Leistungsschein V1.4, gültig ab 06.11.2026; SLA 99,5 % je Monat, Preview-Modelle ausgenommen; Abkündigung 6 Monate, bei Nachfolger 3 Monate. AVV und Unterauftragsbearbeiter nicht gesichtet. | [Q13] |
| Reifegrad (EU-Hoster) | produktiv. Begründung: verfügbar seit 06.05.2025, vertragliches SLA. Hinweis: ein Suchtreffer der Anbieterseite trägt noch «(Beta)» im Titel; widersprüchlich, im Vertrag klären. | [Q13, Q14] |

§09 belegt: Aufbewahrung (inkl. 30-Tage-Logs), Training, Vertrag (Leistungsschein). Offen: AVV, Unterauftragsbearbeiter, physischer Standort, Supportregionen, Löschbarkeit, Sicherheitsnachweise, Transfermechanismus.

### 3.5 Nebius Token Factory

| Rubrik | Sachstand | Quelle |
|---|---|---|
| Konzernsitz und Rechtsordnung | Nebius Group N.V., Amsterdam; niederländisches Recht; Nasdaq-kotiert. Konzerngesellschaften u. a. in USA, Israel, Serbien, Vereinigtes Königreich. Vertragsgesellschaft und anwendbares Recht laut Terms of Service, dort nicht abgerufen. | Konzerngesellschaften [Q17]; Sitz UNVERIFIZIERT (Modellwissen) |
| Modelle | Open-Weight-Modelle; Liste nicht abgerufen. | UNVERIFIZIERT (Modellwissen) |
| Kompatibilitätsgrad | K1. Basis-URL `https://api.tokenfactory.nebius.com/v1/`; Beispiele mit offiziellen OpenAI-SDKs; Abweichungen nicht dokumentiert. | [Q16] |
| Datenstandort | Öffentliche Endpunkte: Verarbeitungsort «decided dynamically», an kein Rechenzentrum gebunden. Dedizierte Endpunkte: Verarbeitung in der gewählten Region. Ohne ZDR gespeicherte Ein- und Ausgaben liegen in Finnland. | [Q15] |
| Zugriffsländer | Unterauftragsbearbeiter für Modellverarbeitung in USA, Frankreich, Island, Finnland, UK, Israel, Kanada; Betrieb und Support u. a. aus USA, Israel, Serbien. | [Q17] |
| Aufbewahrung und Missbrauchslogs | Ohne ZDR: Ein- und Ausgaben werden für Speculative Decoding gespeichert. ZDR: auf Organisationsebene einschaltbar, dann keine Speicherung nach Verarbeitung; Geschwindigkeit kann sinken. Missbrauchsprüfung nicht beschrieben. | [Q15] |
| Trainingsnutzung | Keine Nutzung für Training, Fine-Tuning oder Verbesserung. | [Q15] |
| Vertragsgrundlagen | DPA gilt mit Annahme der Terms of Service. Unterauftragsbearbeiterliste öffentlich (Stand 23.09.2026); Änderungen mit 15 Tagen Vorankündigung. | [Q15, Q17] |
| Reifegrad (EU-Hoster) | produktiv als Dienst. Für eine EU-Route nur eingeschränkt geeignet: öffentliche Endpunkte widersprechen §02 Schritt 6 (Region nicht festgelegt); in Frage kommen nur dedizierte Endpunkte in EU-Region mit ZDR. | [Q15, Q17] |

§09 belegt: Unterauftragsbearbeiter, Regionen (inkl. Drittstaaten), Aufbewahrung, Training, DPA-Mechanismus. Offen: Vertragsgesellschaft, Supportzugriff je Konfiguration, Löschbarkeit, Sicherheitsnachweise, Transfermechanismus für Drittstaaten.

## 4. Abdeckung von §09 je Kandidat

Legende: B = öffentlich belegt (Anbieterangabe mit Quelle) · T = teilweise belegt · O = offen. B bedeutet nicht geprüft oder vertraglich gesichert.

| Prüfpunkt (Checkliste) | Scaleway | OVHcloud | IONOS | STACKIT | Nebius |
|---|---|---|---|---|---|
| KC-DPA-01 Vertrag und AVV | O | T (Special Conditions) | T (AVV-Verweis) | T (Leistungsschein) | T (DPA via ToS) |
| KC-DPA-02 Unterauftragsbearbeiter | O | O | T (keine Dritten) | O | B |
| KC-DPA-03 Verarbeitungs- und Supportregionen | T | T | B | T (`eu01` nur Kürzel) | B (inkl. Drittstaaten) |
| KC-DPA-04 Aufbewahrung, Missbrauchslogs | T (ohne Missbrauch) | T (ohne Missbrauch) | T (ohne Frist) | T (30-Tage-Logs) | T (ZDR nötig) |
| KC-DPA-05 Training, Rückmeldung | B | B | B | B | B |
| KC-DPA-06 Löschbarkeit | O | O | O | O | O |
| KC-DPA-07 Sicherheitsnachweise | O | O | T (ISO 27001 als Aussage) | O | O |
| KC-DPA-08 Auslandbekanntgabe | O | O | O | O | O |

Sachstand Transfer (rechtliche Prüfung erforderlich): Die Schweiz führt EU/EWR-Staaten als Staaten mit angemessenem Datenschutz (Anhang 1 DSV; UNVERIFIZIERT (Modellwissen)). Bei Nebius sind zusätzlich USA, Israel, Kanada, UK und Serbien als Verarbeitungs- oder Zugriffsorte gelistet [Q17]. Bei allen Kandidaten ist offen, ob Behörden eines Drittstaats über Konzerngesellschaften Zugriff verlangen können.

## 5. Geprüft, aber nicht bewertet

| Angebot | Grund |
|---|---|
| Open Telekom Cloud / T-Systems, KI-Plattform | Suchbudget der Sitzung erschöpft; nicht recherchiert. UNVERIFIZIERT (Modellwissen) |
| Berget AI (Schweden), Regolo.ai (Italien) | wie oben |
| Aleph Alpha | auf STACKIT als Preview-Modell sichtbar [Q11a]; eigenes Angebot nicht recherchiert |
| Mistral La Plateforme | eigenes Faktenblatt |

## 6. Quellen

Alle abgerufen am 15.12.2026. «Suchauszug» heisst: Direktabruf mit HTTP 403, Aussage aus dem Suchergebnis der genannten Anbieterseite.

| ID | Quelle |
|---|---|
| Q1 | https://www.scaleway.com/en/docs/generative-apis/reference-content/data-privacy/ (Suchauszug) und https://scaleway.com/en/docs/generative-apis/reference-content/security-and-reliability (Suchauszug) |
| Q2 | https://www.scaleway.com/en/docs/generative-apis/faq (Suchauszug) |
| Q3 | https://www.scaleway.com/generative-apis/ (Suchauszug) |
| Q4 | https://www.scaleway.com/privacy-policy (Suchauszug) |
| Q5 | https://docs.ovhcloud.com/en/guides/public-cloud/ai-machine-learning/ai-endpoints-capabilities |
| Q6 | https://www.ovhcloud.com/en/public-cloud/ai-endpoints |
| Q7 | https://docs.ovhcloud.com/fr/guides/public-cloud/ai-machine-learning/ai-endpoints-capabilities und https://corporate.ovhcloud.com/en/newsroom/news/ai-endpoints/ (Suchauszug) |
| Q8 | https://docs.ionos.com/cloud/ai/ai-model-hub/governance-and-compliance/data-handling |
| Q9 | https://docs.ionos.com/cloud/ai/ai-model-hub/governance-and-compliance/eu-ai-act |
| Q9a | https://docs.ionos.com/cloud/ai/ai-model-hub |
| Q10 | https://docs.ionos.com/cloud/ai/ai-model-hub/models |
| Q11 | https://docs.ionos.com/cloud/ai/ai-model-hub/models/llms |
| Q11a | https://docs.stackit.cloud/products/data-and-ai/ai-model-serving/basics/available-shared-models |
| Q12 | https://docs.stackit.cloud/products/data-and-ai/ai-model-serving/faq/ |
| Q13 | https://stackit.com/en/asset/download/61500/file/Service_Certificate_STACKIT_AI_Model_Serving_1-4.pdf?version=10 (Leistungsschein V1.4) |
| Q14 | https://docs.stackit.cloud/products/data-and-ai/ai-model-serving/release-notes/ |
| Q15 | https://docs.tokenfactory.nebius.com/legal/legal-quick-guide |
| Q16 | https://docs.tokenfactory.nebius.com/api-reference/introduction |
| Q17 | https://docs.nebius.com/legal/sub-processors_tofa |

## 7. Auswirkungen auf das Backlog

| Ticket | Auswirkung |
|---|---|
| LEG-01 | Je Kandidat AVV, Unterauftragsbearbeiterliste und Vertragsgesellschaft beschaffen; Transfer-Sachstand rechtlich prüfen lassen. |
| ROUTE-01 | Alle Kandidaten über den generischen OpenAI-kompatiblen Adapter mit Profil; Kompatibilitäts-Checkliste vor Freigabe (K3). Nebius nur mit festem dedizierten Endpunkt. |
| ROUTE-01 | Modell-IDs je Route pinnen; Abkündigungen (IONOS, STACKIT) lösen erneute Abnahme aus. |
| Demo D1 | Keine Änderung: EU-Hoster sind nicht im Demo-Schnitt (Charter §13). |

## Offene Punkte

1. Scaleway-Dokumentation war direkt nicht abrufbar (HTTP 403); Aussagen beruhen auf Suchauszügen und sind vor Freigabe am Originaltext zu prüfen.
2. Basis-URLs von Scaleway und IONOS sowie die Modellkataloge von Scaleway, OVHcloud und Nebius sind nicht belegt.
3. Konzernsitze sind bis auf Nebius-Konzerngesellschaften und STACKIT-Markenzugehörigkeit UNVERIFIZIERT (Modellwissen); Handelsregisterauszüge fehlen.
4. Missbrauchsprüfung und Löschbarkeit sind bei keinem Kandidaten beschrieben; Anfrage an die Anbieter nötig.
5. Weitere EU-Angebote (Abschnitt 5) wurden wegen erschöpften Suchbudgets nicht recherchiert.
6. Entscheidung für den Auftraggeber: Soll ein EU-Ausweichkandidat überhaupt für den Piloten vorbereitet werden? Optionen: (a) nein, nur Schweiz und lokal; (b) ein Kandidat mit der breitesten Belegung (derzeit IONOS) als Reserve; (c) zwei Kandidaten. Empfehlung: (b), Route bleibt bis zur rechtlichen Prüfung deaktiviert.
