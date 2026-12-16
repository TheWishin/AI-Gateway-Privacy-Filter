# Faktenblatt Azure OpenAI: Regionen, Bereitstellungsarten und Modellverfügbarkeit

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §02 Schritt 6, §05 (`provider_configs.region_claim`), §07 (Model Routes), §08, §09 «Vor Providerfreigabe dokumentieren», T07; Charter Abschnitt 9

Rolle: Cloud-Integrationsarchitekt. Dieses Blatt beantwortet nur die Frage, **wo** bei Azure OpenAI (heute «Foundry Models sold by Azure» in Microsoft Foundry) verarbeitet und gespeichert wird. Aufbewahrungsfristen, Missbrauchsüberwachung im Detail, Adapter und Kontingente stehen in den Nachbardokumenten dieses Verzeichnisses.

## 1. Kernaussagen

1. Der Verarbeitungsort hängt von der **Bereitstellungsart (SKU) der einzelnen Bereitstellung** ab, nicht von der Region der Ressource allein und nicht vom Modellnamen [Q1][Q2].
2. Eine Ressource in Switzerland North kann Bereitstellungen enthalten, deren Inferenz in der Schweiz, in der EU-Datenzone oder weltweit läuft [Q2]. Alle drei Fälle sind am selben Endpunkt der Ressource erreichbar und unterscheiden sich nur im Bereitstellungsnamen: UNVERIFIZIERT (Modellwissen), im Spike zu bestätigen (OP-4).
3. Mit Verarbeitung in der Schweiz (Art «Standard» oder «Regional Provisioned») sind in Switzerland North nur ältere Modellgenerationen aufgeführt: `gpt-4.1`, `gpt-4.1-mini`, `gpt-4o`, `gpt-4o-mini` (nur Provisioned), `gpt-5.1`, `o3-mini` (nur Provisioned) [Q2].
4. Die neueren Familien (`gpt-5.4` bis `gpt-6.2`) sind aus Switzerland North nur als Data Zone (EU) oder Global bereitstellbar [Q2].
5. Modelle anderer Hersteller, die Azure selbst verkauft (Mistral, DeepSeek, Llama, Grok, Phi, Cohere, Kimi), sind in Switzerland North ausschliesslich als Global aufgeführt [Q2].
6. Gespeicherte Daten (Daten im Ruhezustand) bleiben laut Dokumentation bei allen Arten in der Geografie der Ressource; einzige Ausnahme ist die Art Developer ohne Zusage zum Datenstandort (B9). Das ändert nichts am Verarbeitungsort der Inferenz [Q1][Q3].

## 2. Begriffe laut Microsoft-Dokumentation

| Begriff | Bedeutung | Quelle |
|---|---|---|
| Region | Einzelner Standort, z. B. `switzerlandnorth` (Zürich), `switzerlandwest` (Genf) | [Q4] |
| Geografie | Gruppe von Regionen. Switzerland North und Switzerland West bilden die Geografie «Switzerland». Switzerland West ist eine Region mit eingeschränktem Zugang und das Regionspaar von Switzerland North | [Q4] |
| Datenzone (Data Zone) | Von Microsoft festgelegte Zone: USA, EU oder Asien-Pazifik | [Q1] |
| EU-Datenzone | Laut [Q1] folgt sie der «EU Data Boundary», die neben EU-Staaten auch EFTA-Staaten wie Norwegen und die Schweiz umfassen kann. Laut [Q2] und [Q3] wird «in jedem EU-Mitgliedstaat» verarbeitet. Die Seiten sind nicht deckungsgleich, siehe OP-2. Laut [Q1] kann Microsoft einer Datenzone ohne vorherige Ankündigung Regionen hinzufügen | [Q1][Q2][Q3][Q5] |
| Global | Verarbeitung in jeder Azure-Region, in der das Modell bereitgestellt ist | [Q1][Q2] |

## 3. Bereitstellungsarten: Verarbeitungsort und Speicherort

Verarbeitungsort = Ort der Inferenz (Prompt und Antwort). Speicherort = Ort der Daten im Ruhezustand (z. B. hochgeladene Dateien, gespeicherter Verlauf zustandsbehafteter Funktionen, Datenspeicher der Missbrauchsüberwachung).

| Nr. | Bereitstellungsart | SKU-Name | Verarbeitungsort (Inferenz) | Speicherort (Ruhezustand) | Quelle |
|---|---|---|---|---|---|
| B1 | Standard (regional) | `Standard` | In der vom Kunden gewählten Azure-Geografie; kann aus Betriebsgründen zwischen Regionen dieser Geografie stattfinden. [Q2] formuliert enger: «in der Region der Bereitstellung» | Geografie der Ressource | [Q1][Q2][Q3] |
| B2 | Regional Provisioned | `ProvisionedManaged` | Wie B1 | Geografie der Ressource | [Q1][Q2] |
| B3 | Data Zone Standard | `DataZoneStandard` | Irgendwo innerhalb der Datenzone (für die EU: siehe Abschnitt 2) | Geografie der Ressource | [Q1][Q2][Q3] |
| B4 | Data Zone Provisioned | `DataZoneProvisionedManaged` | Wie B3 | Geografie der Ressource | [Q1][Q2] |
| B5 | Data Zone Batch | `DataZoneBatch` | Wie B3, asynchron | Geografie der Ressource | [Q1][Q2] |
| B6 | Global Standard | `GlobalStandard` | Jede Azure-Region, in der das Modell bereitgestellt ist | Geografie der Ressource | [Q1][Q2][Q3] |
| B7 | Global Provisioned | `GlobalProvisionedManaged` | Wie B6 | Geografie der Ressource | [Q1][Q2] |
| B8 | Global Batch | `GlobalBatch` | Wie B6, asynchron. Die Eingabedatei liegt bis zur Verarbeitung in der Geografie der Ressource | Geografie der Ressource | [Q1][Q3] |
| B9 | Developer | `DeveloperTier` | Jede Azure-Region; ausdrücklich ohne Zusage zum Datenstandort; nur für feinabgestimmte Modelle | keine Zusage | [Q1] |

Anmerkungen zur Tabelle:

1. Die Aussage zum Speicherort lautet in [Q1] «Data stored at rest remains in the designated Azure geography». [Q2] nennt als Geografien an dieser Stelle «Americas, Europe, Asia Pacific, Middle East and Africa», [Q4] führt für Switzerland North die Geografie «Switzerland». Welche Lesart für eine Schweizer Ressource vertraglich gilt, ist offen (OP-1).
2. Für B1/B2 bedeutet «Geografie Switzerland» laut [Q4] die Regionen Zürich und Genf. Eine Zusage «nur Zürich» lässt sich aus [Q1] und [Q3] nicht ableiten.
3. Eine regionale Batch-Art gibt es laut [Q2] nicht («not available for batch deployments»).
4. Laut [Q1] erscheinen neue Modelle zuerst als Global, dann als Data Zone, zuletzt regional. Für regionale Arten nennt Microsoft kein zugesichertes Verfügbarkeitsdatum.
5. Global Standard unterstützt pro Anfrage die Verarbeitungsstufen Flex und Priority, Data Zone Standard nur Priority [Q1]. [Q2] führt Flex für Global Standard als Vorschau («preview»). Die Stufe wird pro Anfrage gewählt; die SKU der Bereitstellung bleibt dieselbe (Ableitung aus [Q1], dort nicht ausdrücklich zum Verarbeitungsort gesagt). Vorschlag: Der Adapter setzt im MVP keine Verarbeitungsstufe (Flex ist Vorschau, siehe Z7).
6. Laut [Q1] lassen sich unterstützte Modelle über «instant access (preview)» ohne eigene Bereitstellung direkt mit dem Modellnamen aufrufen. Dieser Weg hat keine Bereitstellungsart und damit keinen aus diesem Blatt ableitbaren Verarbeitungsort; er ist als Route ausgeschlossen (R1).

## 4. Switzerland North: Chat-Modellfamilien je Bereitstellungsart

Quelle aller Zeilen: [Q2], Tabellen «Europe», Spalte `switzerlandnorth`, Abruf 15.12.2026. «ja» = in der Tabelle mit Haken geführt. «nein» = Strich oder Spalte fehlt. Die Liste ist eine Momentaufnahme; Microsoft ändert sie laufend.

Einstufung: **CH** = Verarbeitung Schweiz (Geografie Switzerland). **EU** = nur EU (Data Zone). **GLOBAL** = nur global.

### 4.1 Azure-OpenAI-Modelle

| Modell (Version) | Standard B1 | Reg. Provisioned B2 | Data Zone Std. B3 | Data Zone Prov. B4 | Global Std. B6 | Global Prov. B7 | Global Batch B8 | Beste Einstufung |
|---|---|---|---|---|---|---|---|---|
| `gpt-4.1` (2025-04-14) | ja | ja | nein | nein | ja | ja | ja | CH |
| `gpt-4.1-mini` (2025-04-14) | ja | ja | nein | nein | ja | ja | ja | CH |
| `gpt-4.1-nano` (2025-04-14) | nein | nein | nein | nein | ja | ja | ja | GLOBAL |
| `gpt-4o` (2024-11-20) | ja | ja | nein | nein | ja | ja | ja | CH |
| `gpt-4o` (2024-05-13, 2024-08-06) | nein | ja | nein | nein | ja | ja | ja | CH (nur B2) |
| `gpt-4o-mini` (2024-07-18) | nein | ja | nein | nein | ja | ja | ja | CH (nur B2) |
| `gpt-5` (2025-08-07) | nein | nein | nein | nein | ja | ja | ja | GLOBAL |
| `gpt-5-mini` (2025-08-07) | nein | nein | nein | nein | ja | ja | nein | GLOBAL |
| `gpt-5-nano`, `gpt-5-pro`, `gpt-5-codex` | nein | nein | nein | nein | ja | nein | nein | GLOBAL |
| `gpt-5.1` (2025-11-13) | ja | ja | nein | nein | ja | ja | ja | CH |
| `gpt-5.1-codex` | nein | nein | nein | nein | ja | ja | nein | GLOBAL |
| `gpt-5.1-codex-max`, `gpt-5.1-codex-mini` | nein | nein | nein | nein | ja | nein | nein | GLOBAL |
| `gpt-5.2`, `gpt-5.2-codex`, `gpt-5.3-codex` | nein | nein | nein | nein | ja | ja | nein | GLOBAL |
| `gpt-5.4` (2026-03-05) | nein | nein | ja | nein | ja | ja | ja | EU |
| `gpt-5.4-mini` (2026-03-17) | nein | nein | ja | nein | ja | ja | ja | EU |
| `gpt-5.4-nano`, `gpt-5.4-pro` | nein | nein | nein | nein | ja | nein | nein | GLOBAL |
| `gpt-5.5` (2026-04-24) | nein | nein | ja | nein | ja | ja | nein | EU |
| `gpt-5.6-luna`, `-sol`, `-terra` (2026-07-09) | nein | nein | ja | ja | ja | ja | nein | EU |
| `gpt-6-astra` (2026-09-03) | nein | nein | ja | nein | ja | ja | nein | EU |
| `gpt-6-luna`, `gpt-6-sol` (2026-09-22) | nein | nein | ja | nein | ja | ja | nein | EU |
| `gpt-6.1-sol` (2026-09-29) | nein | nein | ja | nein | ja | ja | nein | EU |
| `gpt-6.1-terra` (2026-10-26) | nein | nein | ja | nein | ja | nein | nein | EU |
| `gpt-6.2-astra`, `gpt-6.2-sol` (2026-11-17) | nein | nein | ja | nein | ja | nein | nein | EU |
| `gpt-chat-latest` (2026-05-05, 2026-08-06, 2026-10-07) | nein | nein | nein | nein | ja | nein | nein | GLOBAL |
| `o1`, `o3`, `o4-mini` | nein | nein | nein | nein | nein | ja | o3, o4-mini: ja | GLOBAL |
| `o3-mini` (2025-01-31) | nein | ja | nein | nein | nein | ja | ja | CH (nur B2) |
| `model-router` (2025-11-18) | nein | nein | ja | nein | ja | nein | nein | nicht einstufbar, siehe Regel R7 |

Data Zone Batch (B5) führt in [Q2] keine Spalte `switzerlandnorth`; die Art ist dort aus der Schweiz nicht verfügbar. Switzerland West erscheint in [Q2] nur bei Global Standard und Global Provisioned sowie bei Regional Provisioned für `gpt-4o` (2024-08-06).

### 4.2 Modelle anderer Hersteller, von Azure verkauft

| Modellfamilie | Standard / Reg. Provisioned | Data Zone | Global Standard | Global Provisioned | Einstufung |
|---|---|---|---|---|---|
| Mistral (`Mistral-Large-3`, `mistral-large-4-latest`, `mistral-medium-3-5`) | nein | nein (EU-Datenzone ohne Spalte `switzerlandnorth`) | ja | nein | GLOBAL |
| DeepSeek (`DeepSeek-V3.2`, `-V4-Flash`, `-V4-Pro`) | nein | nein | ja | nur `DeepSeek-V3.2` | GLOBAL |
| Meta (`Llama-3.3-70B-Instruct`, `Llama-4-Maverick-…`) | nein | nein | ja | nur `Llama-3.3-70B-Instruct` | GLOBAL |
| Grok (`grok-4-1-fast-*`, `grok-4-20-*`, `grok-4.3`, `grok-4.6`, `grok-4.7`) | nein | nein | ja | nein | GLOBAL |
| Microsoft (`Phi-4`-Familie, `MAI-Thinking-1`) | nein | nein | ja | nein | GLOBAL |
| Cohere (`cohere-command-a`, `Cohere-command-a-plus-05-2026`) | nein | nein | ja | nein | GLOBAL |
| Moonshot (`Kimi-K2.5`, `Kimi-K2.6`, `Kimi-K2.7-Code`) | nein | nein | ja | nein | GLOBAL |

Für diese Modelle weist [Q2] in Europa bei Standard/Regional und Regional Provisioned «Not available» aus. Claude-Modelle sind in den Tabellen von [Q2] nicht enthalten; ihre Verfügbarkeit auf dieser Plattform ist hier **nicht geprüft** (OP-5).

### 4.3 Vergleich mit EU-Regionen (Auszug)

| Frage | Befund | Quelle |
|---|---|---|
| Welche EU-Region führt die meisten regionalen Standard-Modelle? | `swedencentral`: alle sieben Chat-Zeilen der Tabelle (`gpt-4.1`, `gpt-4.1-mini`, `gpt-4o` in drei Versionen, `gpt-4o-mini`, `gpt-5.1`) | [Q2] |
| Gibt es neuere Familien (`gpt-5.4` und neuer) als Standard regional in Europa? | Nein, in keiner europäischen Region | [Q2] |
| Neuere Familien als Regional Provisioned in Europa? | Vereinzelt: `gpt-5.4` in `germanywestcentral`, `swedencentral`, `uksouth`; `gpt-5.4-mini` in `swedencentral`, `uksouth`; `gpt-5.6-luna` und `gpt-5.6-sol` nur in `uksouth` (Vereinigtes Königreich, keine EU-Region). Nicht in Switzerland North | [Q2][Q4] |
| Mistral in der EU-Datenzone? | Ja, aus sieben EU-Regionen (`francecentral`, `germanywestcentral`, `italynorth`, `polandcentral`, `spaincentral`, `swedencentral`, `westeurope`) | [Q2] |
| Data Zone Batch in Europa? | Nur aus `francecentral`, `germanywestcentral`, `polandcentral`, `swedencentral`, `westeurope` | [Q2] |

## 5. Regeln für Modellrouten im Gateway

Bezug: Master v0.2 §02 Schritt 6 («kein automatischer Regionswechsel»), §09 («Region ist nicht aus einem Modellnamen ableitbar»), T07, Charter Abschnitt 9 («kein stiller Wechsel von Anbieter oder Jurisdiktion»).

1. **R1 Route = Bereitstellung.** Eine Modellroute zeigt auf genau eine Azure-Bereitstellung (Ressource + Bereitstellungsname). Der Adapter ruft nie einen Modellnamen ohne festen Bereitstellungsbezug auf; der Aufruf über «instant access (preview)» ohne Bereitstellung [Q1] ist ausgeschlossen.
2. **R2 SKU ist Pflichtnachweis.** Bei der Freigabe wird die SKU der Bereitstellung über die Verwaltungsschnittstelle ausgelesen und mit Ressourcenregion, Modellname und Modellversion in der Route festgehalten. Ohne diesen Nachweis bleibt die Route deaktiviert (§09).
3. **R3 Abbildung auf den Regionsanspruch.** `region_claim` (§05) erhält genau einen der Werte der folgenden Tabelle. Andere Kombinationen sind nicht zulässig. Weil `region_claim` laut §05 an `provider_configs` hängt (ein Endpunkt, also eine Ressource) und nicht an `model_routes`, setzt R3 voraus, dass eine Ressource nur Bereitstellungen mit demselben Wert enthält (R11).

   | SKU | Ressource in | `region_claim` | Anzeige in der Oberfläche (§07) |
   |---|---|---|---|
   | `Standard`, `ProvisionedManaged` | `switzerlandnorth` | `ch` | «Verarbeitung in der Azure-Geografie Schweiz» |
   | `Standard`, `ProvisionedManaged` | EU-Region mit Landesgeografie (z. B. `germanywestcentral`, `swedencentral`) | `eu-<land>` | «Verarbeitung in der Azure-Geografie <Land>» |
   | `DataZoneStandard`, `DataZoneProvisionedManaged` | `switzerlandnorth` oder EU-Region | `eu-zone` | «Verarbeitung in der EU-Datenzone von Microsoft, nicht auf die Schweiz beschränkt» |
   | `GlobalStandard`, `GlobalProvisionedManaged` | beliebig | `global` | «Verarbeitung weltweit möglich» |
   | `GlobalBatch`, `DataZoneBatch` (R8), `DeveloperTier`, unbekannte SKU | beliebig | keiner | Route nicht zulässig |

   Hinweis zur zweiten Zeile: `northeurope` (Irland) und `westeurope` (Niederlande) bilden zusammen die Geografie «Europe» [Q4]; dort kann die Verarbeitung zwischen beiden Ländern wechseln, ein Wert `eu-<land>` wäre falsch. Regionen ausserhalb der EU (z. B. `uksouth`, `norwayeast`) erhalten keinen `eu-`Wert. Der genaue Wertebereich für diese Fälle wird im ADR festgelegt (Annahme 3).

4. **R4 Standardfreigabe.** Für Mandanten mit der Vorgabe «Verarbeitung Schweiz» sind nur Routen mit `region_claim = ch` zulässig. Routen mit `eu-zone` oder `global` brauchen eine ausdrückliche, protokollierte Freigabe des Mandanten pro Route.
5. **R5 Kein Ausweichen.** Bei Fehler, Drosselung oder Kapazitätsmangel einer Route wechselt das Gateway weder auf eine andere SKU noch auf eine andere Region, Ressource oder einen anderen Anbieter. Die Anfrage endet mit dem Fehlervertrag (§06). Das gilt auch dann, wenn dieselbe Ressource eine Global-Bereitstellung desselben Modells enthält.
6. **R6 Prüfung im Betrieb.** Die SKU wird beim Verbindungstest (§07) und danach periodisch erneut ausgelesen. Weicht sie vom freigegebenen Stand ab, wird die Route gesperrt (fail closed) und ein Audit-Ereignis ohne Inhalt geschrieben. Begründung: Eine Bereitstellung kann auf Azure-Seite unter gleichem Namen mit anderer SKU neu angelegt werden (Annahme, im Spike zu bestätigen, OP-4).
7. **R7 Keine Sammel- und Laufnamen.** `model-router` und `gpt-chat-latest` sind als Route nicht zulässig. Beim ersten ist das ausführende Modell nicht fest, beim zweiten wechselt die Version unter gleichem Namen ([Q2] führt mehrere Versionen). Beides widerspricht der reproduzierbaren Route.
8. **R8 Keine Batch-Arten im MVP.** `GlobalBatch` und `DataZoneBatch` setzen hochgeladene Dateien voraus, die auf Azure-Seite gespeichert werden [Q3]. Das widerspricht der Leitplanke «kein persistenter Prompt-/Antwortspeicher» für den MVP-Pfad.
9. **R9 Zustandsbehaftete Funktionen aus.** Funktionen, die auf Azure-Seite Verlauf speichern (Responses API mit gespeichertem Verlauf, Assistants/Threads, Stored completions) [Q3], werden vom Adapter nicht verwendet. Damit entsteht ausser der Missbrauchsüberwachung kein Speicherort beim Anbieter. Details im Nachbardokument zur Aufbewahrung.
10. **R10 Schutz auf Azure-Seite.** In der Subscription des Gateways wird per Azure Policy das Anlegen nicht freigegebener SKU verhindert. [Q1] dokumentiert die Regel auf das Feld `Microsoft.CognitiveServices/accounts/deployments/sku.name`. Das ist eine zweite Schranke, kein Ersatz für R2 und R6.
11. **R11 Getrennte Ressourcen.** Routen mit unterschiedlichem `region_claim` liegen in getrennten Azure-Ressourcen mit getrennten Zugangsdaten und je eigener `provider_configs`-Zeile. So kann ein vertauschter Bereitstellungsname keine Global-Route treffen. Pflicht, solange `region_claim` gemäss §05 nur je Anbieterkonfiguration geführt wird (Ausgestaltung per ADR).
12. **R12 Aussagen nach aussen.** Die Formulierung lautet «Verarbeitung in der Azure-Geografie Schweiz gemäss Dokumentation des Anbieters» und nicht «Daten bleiben in der Schweiz». Grund: Abschnitt 6 und OP-1 bis OP-3.

```mermaid
flowchart TD
  A[Route anlegen] --> B{SKU ausgelesen?}
  B -- nein --> X[Route bleibt deaktiviert]
  B -- ja --> C{SKU}
  C -- Standard / ProvisionedManaged --> D[region_claim = Geografie der Ressource]
  C -- DataZone* --> E[region_claim = eu-zone, Freigabe Mandant nötig]
  C -- GlobalStandard / GlobalProvisionedManaged --> F[region_claim = global, Freigabe Mandant nötig]
  C -- Batch, DeveloperTier, model-router, ohne Bereitstellung, unbekannt --> X
  D --> G[Verbindungstest mit synthetischem Text]
  E --> G
  F --> G
  G --> H[periodische SKU-Prüfung, bei Abweichung sperren]
```

## 6. Zugriffsland und Konzernsitz des Betreibers

Dieser Punkt ist vom Verarbeitungsort getrennt zu dokumentieren (§09 «tatsächliche Verarbeitungs-/Supportregionen»). Sachstand ohne rechtliche Wertung; **rechtliche Prüfung erforderlich**.

| Nr. | Sachverhalt | Beleg |
|---|---|---|
| Z1 | Betreiber der Modelle ist Microsoft in der eigenen Azure-Umgebung. Prompts und Antworten stehen laut Dokumentation weder OpenAI noch anderen Modellherstellern zur Verfügung | [Q3] |
| Z2 | Konzernsitz des Betreibers: Vereinigte Staaten (Microsoft Corporation, Redmond). Vertragspartner für Schweizer Kunden | UNVERIFIZIERT (Modellwissen); im Vertragsdossier zu belegen |
| Z3 | Der Datenspeicher der Missbrauchsüberwachung liegt in der Geografie der Ressource. Menschliche Prüfer sind befugte Microsoft-Mitarbeitende. Für im EWR bereitgestellte Modelle sitzen sie laut Dokumentation im EWR. Für die Schweiz (nicht EWR) enthält die Seite keine Aussage zum Standort der Prüfer | [Q3] |
| Z4 | Für Dienste in der EU Data Boundary (umfasst laut Microsoft EU- und EFTA-Staaten, Rechenzentren unter anderem in der Schweiz) beschreibt Microsoft fortbestehende Fälle von Fernzugriff durch Personal ausserhalb der Grenze, ohne dauerhafte Speicherung am Zugriffsort | [Q5][Q6] |
| Z5 | Für Sicherheitszwecke werden pseudonymisierte Protokolldaten und in seltenen Fällen begrenzte Kundendaten ausserhalb der EU Data Boundary verarbeitet, vorwiegend in den Vereinigten Staaten | [Q6] |
| Z6 | Netzwerkpfade können laut Microsoft gelegentlich ausserhalb der EU Data Boundary verlaufen | [Q6] |
| Z7 | Dienste in Vorschau (Preview) sind von der EU Data Boundary ausgenommen; Vorschaumodelle können laut [Q3] abweichende Datenschutzpraktiken haben | [Q3][Q6] |

Folgerung für das Gateway (technisch): In der Routenansicht (§07) stehen drei getrennte Angaben: Verarbeitungsort laut Bereitstellungsart, Speicherort laut Dokumentation, Betreiber mit Sitzland. Keine der drei wird aus einer anderen abgeleitet. Modelle mit Vermerk «Preview» werden nicht als Route freigegeben.

## 7. Quellen

Abrufdatum aller Quellen: 15.12.2026 (kurz nach Mitternacht MEZ; Arbeitstag 14.12.2026). «Stand der Seite» ist das von der Seite gemeldete Änderungsdatum.

| Kürzel | Titel | URL | Stand der Seite |
|---|---|---|---|
| Q1 | Understanding deployment types in Microsoft Foundry Models | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types | 12.08.2026 |
| Q2 | Region availability for Foundry Models sold by Azure | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability | 19.10.2026 |
| Q3 | Data, privacy, and security for Foundry Models sold by Azure | https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy | 05.06.2026, Änderungsprotokoll bis 17.11.2026 |
| Q4 | List of Azure Regions | https://learn.microsoft.com/en-us/azure/reliability/regions-list | 08.12.2026 |
| Q5 | What is the EU Data Boundary? | https://learn.microsoft.com/en-us/privacy/eudb/eu-data-boundary-learn | 22.07.2026 |
| Q6 | Continuing data transfers that apply to all EU Data Boundary Services | https://learn.microsoft.com/en-us/privacy/eudb/eu-data-boundary-transfers-for-all-services | 09.12.2026 |
| Q7 | Foundry Models sold by Azure (Modellübersicht) | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure | 24.11.2026 |

Grenzen der Prüfung:

1. Geprüft wurde die öffentliche Dokumentation, nicht ein eigenes Azure-Konto. Was in einer konkreten Subscription tatsächlich bereitstellbar ist, kann abweichen (Kontingent, Zugangsbeschränkung).
2. Die Verfügbarkeitstabelle [Q2] trägt den Stand 19.10.2026, enthält aber bereits Modellversionen vom November 2026. Sie wird offenbar laufend ergänzt; die Tabellen in Abschnitt 4 sind vor jeder Freigabe neu abzugleichen.
3. Modellnamen und Versionen sind wörtlich aus [Q2] übernommen. Eigenschaften der Modelle, Preise, Kontingente und Abkündigungsdaten wurden nicht geprüft und stehen nicht in diesem Blatt.
4. Vertragstexte (Datenschutznachtrag, Produktbedingungen) wurden nicht ausgewertet. Die Dokumentation ist keine vertragliche Zusage.

## 8. Annahmen

1. Annahme: Das Gateway betreibt eigene Azure-Ressourcen pro Regionsanspruch; Kunden bringen im MVP keine eigene Azure-Ressource mit.
2. Annahme: Die SKU einer Bereitstellung lässt sich mit Leserechten über die Verwaltungsschnittstelle auslesen (Feld `sku.name`, belegt durch das Policy-Beispiel in [Q1]). Der genaue Aufruf gehört in die Adapter-Spezifikation.
3. Annahme: `region_claim` ist ein Freitextfeld der Spezifikation (§05), dessen Wertebereich noch nicht festgelegt ist. Die Werte in R3 sind ein Vorschlag, kein Änderungsvorschlag an der Spezifikation.

## Offene Punkte

| Nr. | Offener Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-1 | Speicherort bei Ressource in Switzerland North: Geografie «Switzerland» [Q4] oder «Europe» im Sinn von [Q2]? | a) schriftliche Bestätigung des Anbieters einholen; b) nur mit R9 arbeiten, sodass ausser der Missbrauchsüberwachung nichts gespeichert wird | a und b zusammen; bis zur Bestätigung keine Aussage «Speicherung in der Schweiz». Rechtliche Prüfung erforderlich |
| OP-2 | Umfang der EU-Datenzone für eine Schweizer Ressource: EU-Mitgliedstaaten [Q2][Q3] oder EU Data Boundary inklusive EFTA [Q1]? [Q3] beschreibt Data Zone nur für Ressourcen in einem EU-Mitgliedstaat, die Tabelle «Data Zone Standard / Europe» in [Q2] führt aber auch `switzerlandnorth` und `norwayeast`. Laut [Q1] kann Microsoft die Zone ohne Ankündigung erweitern | a) als «EU-Datenzone, nicht Schweiz» einstufen; b) Klärung beim Anbieter | a sofort (vorsichtige Lesart), b vor Pilot. Rechtliche Prüfung erforderlich |
| OP-3 | Standort der menschlichen Prüfer der Missbrauchsüberwachung bei Ressource in der Schweiz (nicht EWR) ist nicht dokumentiert [Q3] | a) Anfrage beim Anbieter; b) geänderte Missbrauchsüberwachung beantragen (laut [Q3] für Modelle ab 01.11.2026 künftig nicht mehr verfügbar) | a; Einzelheiten im Nachbardokument zur Aufbewahrung. Rechtliche Prüfung erforderlich |
| OP-4 | Tatsächliches Verhalten prüfen: SKU-Auslesen, Verhalten bei Kapazitätsmangel einer Standard-Bereitstellung, Neuanlage unter gleichem Namen | Spike mit synthetischem Text in einer Testsubscription | nach dem Phasentor einplanen; bis dahin gelten R5 und R6 als Entwurf |
| OP-5 | Claude- und weitere Partnermodelle auf dieser Plattform: Verfügbarkeit und Verarbeitungsort nicht geprüft. [Q6] erwähnt Verarbeitung «einiger» Claude-Modelle in der EU Data Boundary und der übrigen in den Vereinigten Staaten, bezogen auf Microsoft-Onlinedienste | a) eigenes Faktenblatt; b) im MVP nicht über Azure anbieten | b für den Pilot |
| OP-6 | Nur ältere Modellgenerationen mit Einstufung CH; Abkündigungsdaten nicht geprüft. Regionale Arten kommen laut [Q1] zuletzt und ohne zugesichertes Datum | a) Pilot mit `gpt-5.1` und `gpt-4.1` als CH-Routen; b) EU-Datenzone als zweite, ausdrücklich gekennzeichnete Stufe anbieten | a und b; Abkündigungsdaten vor Angebot prüfen |
| OP-7 | Konzernsitz und Vertragspartner (Z2) sind nur aus Modellwissen angegeben | im Vertragsdossier (privater Bereich) mit Vertragstext belegen | vor Providerfreigabe erledigen |

## Auswirkungen auf das Backlog

1. Änderungsvorschlag zu §05: `model_routes` um Pflichtfelder `deployment_sku`, `resource_region`, `model_version` ergänzen (heute nur `provider_id`, `alias`, `model_id`). Begründung: Der Verarbeitungsort hängt an der SKU der Bereitstellung (Kernaussage 1). Zusätzlich den Wertebereich von `provider_configs.region_claim` festlegen (Bezug §05, §07, Annahme 3).
2. Test zu T07 erweitern: Route mit nicht freigegebener SKU, mit `model-router` und mit abweichender SKU nach Freigabe muss blockiert werden.
3. Betriebsaufgabe: periodische SKU-Prüfung und Abgleich mit [Q2] vor jeder Freigabe einer neuen Route.
4. Infrastruktur: Azure Policy gegen nicht freigegebene SKU als Teil der IaC-Vorlage (R10).
