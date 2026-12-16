# Datenstandort und Zugriff aus dem Ausland: Zusagen von Hosting-Anbietern mit Schweizer Standort

Status: Entwurf Feinkonzept (vorbehaltlich Architekturentscheide) · Stand: Dezember 2026 · Bezug: Master v0.2 §08 (Varianten, Release Gate: Region-/Subprocessor-Liste), §09 (Rollen und Datenflüsse, Vor Providerfreigabe dokumentieren, Rechtsrahmen DSG Art. 9 und Art. 16 ff.), §02 ADR-004; Infrastrukturplanung RG-03, E-01, INFRA-02

Rolle: Infrastruktur-Rechercheur. Das Dokument ist ein technischer Sachstand und keine Rechtsberatung. **Rechtliche Prüfung erforderlich** für jede Aussage zu Auslandbekanntgabe, Behördenzugriff und Vertragsauslegung (LEG-01).

## 1. Zweck und Abgrenzung

1. Erhoben wird, was Hosting-Anbieter mit Schweizer Standort zu Datenstandort, Supportzugriff, Unterauftragnehmern und Konzernzugehörigkeit **schriftlich** sagen. Gegenstand ist das Hosting von Gateway, Datenbank und Inferenz (Variante A, §08), nicht die Modellanbieter (OpenAI, Anthropic, Google). Für diese gilt §09 «Vor Providerfreigabe dokumentieren» separat.
2. Ein Schweizer Gateway bedeutet nicht automatisch Schweizer Modellverarbeitung (§08 Varianten). Dieses Dokument betrifft nur die Hosting-Schicht.
3. Geprüft wurden öffentlich abrufbare Dokumente (AVV/DPA, Nutzungsbedingungen, Trust-, Datenschutz- und Wissensseiten). Nicht abrufbare oder nur im Kundenkonto verfügbare Dokumente sind als Lücke ausgewiesen.
4. Keine Preise in diesem Dokument. Die Anbieterauswahl folgt der Infrastrukturplanung (Abschnitt 7); weitere Schweizer Anbieter sind nicht erhoben (siehe Offene Punkte).
5. Abrufdatum aller Quellen: 15.12.2026 (Nacht vom 14. auf den 15.12.2026, Zürcher Zeit), sofern nicht anders vermerkt. Anbieterangaben sind Selbstauskünfte.
6. Prüfvermerk (unabhängige Prüfung, 15.12.2026): gegen die Quelle nachgelesen wurden Exoscale DPA und Datenschutzerklärung, Infomaniak DPA, AWS DPA (§3, §4, §6.1, §12.1), Google Service Terms «Data Location», cloudscale.ch «Location Switzerland», 18 U.S.C. § 2713, 50 U.S.C. § 1881a und die Fundstelle AS 2024 435. Microsoft Product Terms, AWS-Unterauftragsverarbeiterliste und Azure-Regionenliste wurden nicht erneut geprüft.

## 2. Legende für die Belegart je Zelle

| Kürzel | Bedeutung |
|---|---|
| **[V]** | Vertragliche Zusage: steht in AVV/DPA, Nutzungsbedingungen oder Service Terms, die Vertragsbestandteil werden |
| **[Ö]** | Öffentliche Aussage ausserhalb des Vertrags: Website, Wissensdatenbank, Blog, Trust-Seite. Nicht automatisch einklagbar |
| **[—]** | In den geprüften Dokumenten keine Angabe gefunden. Heisst nicht, dass es keine Regelung gibt |
| **[U]** | UNVERIFIZIERT (Modellwissen): nicht gegen eine abrufbare Quelle geprüft |
| **[S]** | Nur aus einem Suchergebnis-Auszug belegt; die Seite selbst war nicht vollständig lesbar. Vor Verwendung erneut prüfen |

## 3. Eigentümerschaft und Konzernsitz

| Anbieter | Typ | Vertragspartner (laut Dokument) | Eigentümerschaft / Konzern | Beleg |
|---|---|---|---|---|
| Exoscale | Schweizer Gesellschaft in ausländischem Konzern | Akenes SA, Lausanne (CHE-423.524.322); Schweizer Recht, Gerichtsstand Waadt [V] | «Member of A1 Digital»; EU-Vertreter nach DSGVO Art. 27 ist A1 Digital International GmbH, Wien [Ö]. Weitere Konzernstruktur (Mutter der A1-Gruppe) [U] | [Q1] [Q2] |
| Infomaniak | Schweizer Eigentümerschaft (laut Anbieter) | Infomaniak Network SA, Les Acacias (Genf); Schweizer Recht, Gerichtsstand Genf [V] | «independent Swiss company, controlled by its own employees»; eine Stiftung übt Aktionärsrechte zum Schutz der Unabhängigkeit aus [S] | [Q8] [Q10] |
| cloudscale.ch | Schweizer Gesellschaft | cloudscale.ch AG, Zürich [V] | Eigentümer nicht genannt [—]; Hardware «owned by cloudscale.ch Ltd. and managed by our own engineers» [Ö] | [Q4] [Q5] [Q7] |
| Nine | Schweizer Gesellschaft [U] | Nine Internet Solutions AG, Zürich [U]; in keiner geprüften Quelle belegt | nicht erhoben [—] | — |
| AWS, Region Europe (Zurich) | Schweizer Region eines US-Konzerns | Amazon Web Services, Inc. und die jeweilige «AWS Contracting Party» [V]; Infrastruktur-Entität für Zürich: Amazon Data Services Switzerland GmbH [V über Liste] | Konzernsitz USA [U] | [Q11] [Q12] |
| Google Cloud, Region `europe-west6` (Zürich) | Schweizer Region eines US-Konzerns | Vertragsentität nicht erhoben [—] | Konzernsitz USA [U] | [Q14] |
| Microsoft Azure, Switzerland North (Zürich) / Switzerland West (Genf) | Schweizer Regionen eines US-Konzerns | Vertragsentität nicht erhoben [—] | Konzernsitz USA [U] | [Q17] [Q18] |

Feststellung: Bei Exoscale ist der Vertragspartner eine Schweizer Gesellschaft, die zu einer österreichischen Gruppe gehört [Ö]. Bei den Hyperscalern ist der Vertragspartner bzw. die Konzernmutter eine US-Gesellschaft. Die rechtliche Bedeutung (Abschnitt 6) ist nicht Teil dieses Sachstands.

## 4. Zusagen je Anbieter

### 4.1 Datenstandort

| Anbieter | Nutzdaten | Backups / Replikation | Metadaten, Logs, Kontodaten |
|---|---|---|---|
| Exoscale | Zonen CH-GVA-2 (Genf), CH-DK-2 (Zürich) in Equinix-Rechenzentren [Ö, aus Infrastrukturplanung Q2]. Der DPA nennt keinen Verarbeitungsort; §11.1 verbietet Transfers zwischen Ländern «unless authorized by Company», §11.2 begrenzt auf Schweiz, EU, EWR und Angemessenheitsstaaten, sonst Standardvertragsklauseln [V] | Dienst-Backups des DBaaS: Standort [—]. DBaaS wird von Aiven Oy (Helsinki) orchestriert [V] | Kontodaten gehen an Dienstleister u. a. in den USA (Zahlung, Archivierung, Authentisierung); «Under no circumstances is data uploaded by Clients to Exoscale Services transferred to these providers» [Ö, Datenschutzerklärung] |
| Infomaniak | «designs and operates its own data centers in Switzerland» [Ö]. DPA Art. 13.1: keine Übermittlung ausserhalb EU/EWR ohne vorgängige schriftliche Zustimmung [V]. Hinweis: Die Klausel nennt EU/EWR, nicht die Schweiz als Grenze | [—] | [—] |
| cloudscale.ch | «cloudscale operates all infrastructure exclusively in datacenters in Switzerland» (Green, Lupfig AG; NTT, Rümlang ZH); laut Seite Bestandteil der Nutzungsbedingungen [Ö mit Verweis auf V; Nutzungsbedingungen selbst nicht geprüft] | AVV: Drittländer = alle Länder ausserhalb Schweiz und EWR; Übermittlung nur mit geeignetem Schutz, z. B. Standarddatenschutzklauseln [V] | [—] |
| Nine | Rechenzentren im Raum Zürich, GPU-Server bei NTT Rümlang [Ö, aus Infrastrukturplanung Q19] | [—] | [—] |
| AWS Zürich | DPA §12.1: nach Wahl der Region kein Transfer «except as necessary to provide the Services initiated by Customer, or as necessary to comply with the law or valid and binding order of a governmental body» [V] | innerhalb der gewählten Region gemäss §12.1 [V]; regionsübergreifende Funktionen (z. B. Bedrock Cross-Region Inference) verschieben Prompts und Antworten in andere Regionen [Ö, S] | Kontodaten [—] |
| Google Cloud Zürich | Service Terms, Data Location 1.b: Speicherung «at rest only within the selected Region» für die gelisteten Dienste [V] | Replikation erlaubt «within any other Region located within the country of the selected Region … for backup, reliability, debugging, support, maintenance, or security purposes» [V] | «Customer Data does not include resource identifiers, attributes, or other data labels» [V]: Ressourcennamen und Labels fallen nicht unter die Zusage |
| Azure Switzerland | «Customer may configure certain Azure services to be deployed within a specific Geo»; «Certain services may not enable Customer to configure deployment in a particular Geo» [V, Product Terms] | Switzerland West ist eine Region mit beschränktem Zugang (Notfallwiederherstellung) [Ö] | DPA (aka.ms/DPA) nicht gelesen [—] |

### 4.2 Support, Personalzugriff, Behördenanfragen

| Anbieter | Standort des Supports | Zugriffsregel für Personal | Behördenanfragen im Vertrag |
|---|---|---|---|
| Exoscale | [—] | DPA §3: Zugriff «strictly limited to those individuals who need to know/access», Vertraulichkeitspflicht [V] | kein allgemeiner Behördenartikel gefunden; §6 regelt nur Anfragen betroffener Personen [—] |
| Infomaniak | [—] (Telefon- und Premium-Support beworben, Ort nicht genannt) | DPA Art. 2.1.11 Zugriffsverwaltung für Support und Wartung nach «least privilege» und «need to know»; Art. 3.1 Vertraulichkeit [V] | DPA Art. 2.1.13: Information des Kunden bei Behördenanfragen, sofern nicht verboten, und Beschränkung auf das konkret Verlangte [V] |
| cloudscale.ch | Firmensitz Zürich, Ort des Supports nicht ausdrücklich genannt [—] | eigene Techniker betreiben die Hardware [Ö]; TOM-Anhang im AVV vorhanden, Details nicht ausgewertet [—] | in der AVV-Fassung 2023-09-01 keine eigene Klausel gefunden (Stichwortsuche) [—] |
| Nine | [—] | [—] | [—] |
| AWS Zürich | Supportgesellschaften u. a. in USA, Indien, Irland, Kanada, Japan, Australien, Südafrika, Costa Rica; diese verarbeiten Kundendaten nur, wenn der Kunde sie im Supportfall teilt [V über Liste] | DPA §4: Personal darf Kundendaten nur mit Autorisierung bearbeiten [V] | DPA §3: Umleitung der Behörde an den Kunden; bei Zwang angemessene Benachrichtigung, sofern nicht rechtlich verboten [V] |
| Google Cloud Zürich | Replikation «for … support» innerhalb des Landes erlaubt [V]; Supportstandorte laut Unterauftragsverarbeiterliste nicht lesbar [—] | [—] | [—] (Data Processing Terms nicht gelesen) |
| Azure Switzerland | [—] | [—] | [—] (DPA nicht gelesen) |

### 4.3 Unterauftragnehmer

| Anbieter | Veröffentlichte Liste | Inhalt (soweit gelesen) | Änderungsverfahren |
|---|---|---|---|
| Exoscale | ja, Datenschutzerklärung je Dienst und DPA §5.1 [V] | Compute, Storage, SKS: «currently no third-party processor»; DBaaS: Aiven Oy, Helsinki [V] | 30 Tage Vorankündigung, Kündigungsrecht bei Widerspruch [V] |
| Infomaniak | Verweis: Unterauftragnehmer stehen in den dienstspezifischen Bedingungen oder der Datenschutzerklärung (DPA Art. 5.1) [V]; Liste selbst nicht gefunden [—] | [—] | Vorabinformation, 30 Tage Widerspruchsfrist (DPA Art. 5.2) [V] |
| cloudscale.ch | keine öffentliche Liste gefunden [—] | AVV definiert Unterauftragsverarbeiter eng: Basisinfrastruktur (Konnektivität) und Nebenleistungen wie Herstellersupport oder Datenträgerentsorgung sind ausgenommen [V]. Rechenzentrumsbetreiber (Green, NTT) sind als Standorte genannt [Ö]; ob sie als Unterauftragsverarbeiter gelten, ist offen | Vorabinformation; nach 30 Tagen gilt Genehmigung, sonst Kündigung [V] |
| Nine | [—] | Managed-Variante: Anbieter administriert das Betriebssystem (Infrastrukturplanung Abschnitt 7) | [—] |
| AWS Zürich | ja, https://aws.amazon.com/compliance/sub-processors/ (Stand 30.10.2026) [V über DPA §6.1] | Infrastruktur-Entität Zürich; Supportgesellschaften weltweit; Dienstleister je gewählter Region | 30 Tage Vorankündigung; Widerspruch durch Kündigung, Nichtnutzung oder Wechsel der Region [V] |
| Google Cloud Zürich | Seite vorhanden (https://cloud.google.com/terms/subprocessors), Inhalt nicht lesbar [—] | [—] | [—] |
| Azure Switzerland | in den Product Terms nur für einzelne Gesundheitsprodukte verlinkt; allgemeine Liste nicht erhoben [—] | [—] | [—] |

### 4.4 Fundstellen

| Anbieter | Vertrag (AVV/DPA, Terms) | Öffentliche Seite |
|---|---|---|
| Exoscale | [Q2] DPA, «applicable starting May 5th, 2025» laut DPA-Seite | [Q1] Datenschutzerklärung |
| Infomaniak | [Q8] DPA (PDF, Dateierstellung 12.08.2025) | [Q9] FAQ Standort; [Q10] Unternehmensseite |
| cloudscale.ch | [Q5] AVV (Dateiname «avv-20230901»), Abschluss im Control Panel; [Q6] | [Q4] Standort; [Q7] Unternehmen |
| Nine | nicht gefunden | Infrastrukturplanung Q19 |
| AWS | [Q11] DPA (PDF-Metadaten 27.07.2023) | [Q12] Unterauftragsverarbeiter; [Q13] Blog |
| Google Cloud | [Q14] Service Terms §1; [Q15] Liste der Dienste | [Q16] Unterauftragsverarbeiter |
| Microsoft Azure | [Q18] Product Terms | [Q17] Regionenliste |

## 5. Beobachtungen aus der Erhebung

1. **Standortklausel im öffentlich lesbaren Vertrag nur bei den Hyperscalern:** Google beschreibt in den Service Terms den Speicherort «at rest» und die erlaubte Replikation im selben Land. AWS sagt zu, Daten nicht aus der Region zu bewegen, mit den Ausnahmen «Services initiated by Customer» und Rechtspflicht. Microsoft erlaubt die Konfiguration einer Geo, aber nicht für jeden Dienst. Bei den Schweizer Anbietern ist die Standortaussage öffentlich, im Vertrag ist nur die Auslandsübermittlung geregelt.
2. **Grenze der Transferklausel unterschiedlich:** Exoscale: Schweiz, EU, EWR, Angemessenheitsstaaten. cloudscale.ch: Schweiz und EWR. Infomaniak: EU/EWR. Bei cloudscale.ch und Infomaniak verbietet die Klausel eine Übermittlung in die EU bzw. den EWR nicht. Exoscale verlangt in §11.1 für jede Übermittlung zwischen Ländern die Autorisierung des Kunden und begrenzt in §11.2 die zulässigen Ziele. Eine ausdrückliche Zusage «nur Schweiz» steht in keinem der drei AVV/DPA.
3. **«Daten» ist nicht gleich «alle Daten»:** Google nimmt Ressourcen-Identifikatoren und Labels aus. Exoscale gibt Kontodaten an US-Dienstleister. Für das Gateway heisst das: keine personenbezogenen oder vertraulichen Werte in Ressourcennamen, Tags, Hostnamen oder Ticket-Texten.
4. **Support ist bei Hyperscalern weltweit organisiert** (AWS-Liste). Der Schutz besteht darin, im Supportfall keine Kundendaten zu teilen. Das ist eine organisatorische Massnahme auf unserer Seite (Runbook, §04 Supportzugriff).
5. **Verwaltete Dienste bringen weitere Beteiligte:** DBaaS bei Exoscale über Aiven (Finnland), bei cloudscale.ch über Marktplatz-Partner (Infrastrukturplanung Q17). Das stützt E-04 der Infrastrukturplanung.
6. **Regionsübergreifende KI-Funktionen** der Hyperscaler können Inhalte aus der Schweizer Region bewegen (AWS Cross-Region Inference [S], Google-Ausnahmen für einzelne Gemini-Funktionen [Q15]). Für das Gateway ist das relevant, wenn ein Modellanbieter über einen Hyperscaler angebunden wird (§09).

## 6. Sachstand: Behördenzugriff aus dem Ausland (ohne Würdigung)

Nur Wiedergabe von Normtexten und amtlichen Mitteilungen. Ob und wie diese Normen auf einen konkreten Anbieter anwendbar sind, ist nicht Gegenstand. **Rechtliche Prüfung erforderlich.**

| Nr. | Rechtsquelle | Inhalt laut Quelle | Quelle |
|---|---|---|---|
| R1 | USA, 18 U.S.C. § 2713 (eingefügt durch Pub. L. 115-141, März 2018, «CLOUD Act») | Anbieter elektronischer Kommunikations- oder Remote-Computing-Dienste müssen Inhalte und Kundendaten in ihrem Besitz oder Gewahrsam sichern oder herausgeben, «regardless of whether such communication, record, or other information is located within or outside of the United States» | [L1] |
| R2 | USA, 50 U.S.C. § 1881a (FISA Section 702) | Erlaubt die Erfassung bei Personen, «reasonably believed to be located outside the United States»; Anbieter elektronischer Kommunikationsdienste können per Weisung verpflichtet werden, «all information, facilities, or assistance» bereitzustellen | [L2] |
| R3 | USA, Executive Order 12333 | Rahmen für Auslandsaufklärung ausserhalb von FISA | [U] |
| R4 | Schweiz, DSG Art. 16 und 17 | Bekanntgabe ins Ausland bei angemessenem Schutz laut Bundesrat, sonst geeignete Garantien oder Ausnahmen | [L3] (Master §09) |
| R5 | Schweiz, Bundesratsbeschluss vom 14.08.2024, Änderung Anhang 1 DSV (AS 2024 435), in Kraft 15.09.2024 | USA in die Liste mit angemessenem Schutzniveau aufgenommen, beschränkt auf nach dem Swiss-U.S. Data Privacy Framework zertifizierte Organisationen | [L4] [S] |
| R6 | Schweiz, StGB Art. 271 (verbotene Handlungen für einen fremden Staat) | wird in der Praxis im Zusammenhang mit direkten Herausgabeverlangen ausländischer Behörden diskutiert | [U] |
| R7 | Österreich / EU (relevant bei Konzernzugehörigkeit von Exoscale) | nicht erhoben | [—] |

Vertragliche Gegenmittel laut Abschnitt 4.2: Benachrichtigungs- und Umleitungsklauseln bei AWS (DPA §3) und Infomaniak (DPA Art. 2.1.13). Bei den übrigen Anbietern wurde keine solche Klausel gefunden.

## 7. Fragenkatalog vor Vertragsschluss (schriftlich an den Anbieter)

Antworten sind als Vertragsbestandteil oder als unterzeichnete Erklärung anzufordern; Marketingseiten genügen nicht.

| Nr. | Frage | Bezug |
|---|---|---|
| F01 | In welchen Rechenzentren (Betreiber, Ort) werden Nutzdaten, Snapshots, Backups und Replikate der von uns gebuchten Dienste gespeichert? Ist der Standort Schweiz im Vertrag zugesagt, und wo genau? | §08, §05 Backups |
| F02 | Welche Daten fallen nicht unter die Standortzusage (Kontodaten, Ressourcennamen, Tags, Metadaten, Telemetrie, Logs der Steuerungsebene, Support-Tickets)? Wo werden diese gespeichert? | §09 Metadaten |
| F03 | Von welchen Ländern aus haben Mitarbeitende oder Unterauftragnehmer technisch Zugriff auf Hosts, Hypervisor, Speicher oder Datenbank (Betrieb, Bereitschaftsdienst, Support)? | §09 Zugriffsländer |
| F04 | Wie wird Supportzugriff gewährt, protokolliert und befristet? Erhalten wir das Protokoll? Ist ein Zugriff ohne unsere Freigabe möglich, und wann? | §04 Supportzugriff |
| F05 | Vollständige aktuelle Liste der Unterauftragsbearbeiter je gebuchtem Dienst mit Sitz, Zweck und Zugriffsmöglichkeit auf Kundendaten. Gelten Rechenzentrumsbetreiber und Partner hinter verwalteten Diensten als Unterauftragsbearbeiter? | DSG Art. 9, RG-03 |
| F06 | Wie und mit welcher Frist werden Änderungen der Unterauftragsbearbeiter angekündigt, und welches Widerspruchsrecht besteht? | DSV Art. 7 |
| F07 | Welche Gesellschaften kontrollieren den Vertragspartner direkt oder indirekt, und in welchen Staaten haben sie ihren Sitz? | Konzernzugehörigkeit |
| F08 | Unterliegt der Vertragspartner oder eine Konzerngesellschaft nach eigener Einschätzung ausländischen Gesetzen, die eine Herausgabe von in der Schweiz gespeicherten Daten verlangen können? Welche? | Abschnitt 6 |
| F09 | Wie verfahren Sie bei Herausgabeverlangen von Behörden (Prüfung, Anfechtung, Beschränkung, Benachrichtigung des Kunden)? Veröffentlichen Sie einen Transparenzbericht? | Abschnitt 6 |
| F10 | Sind Daten im Ruhezustand verschlüsselt? Wer hält die Schlüssel (Anbieter, Kunde, HSM)? Können wir eigene Schlüssel einsetzen, die der Anbieter nicht einsehen kann? | §04 KMS, Infrastrukturplanung K1 |
| F11 | Wie lange bewahren Sie Dienst-Backups, Logs der Steuerungsebene und gelöschte Ressourcen auf? Wie wird bei Vertragsende nachweisbar gelöscht? | §05 Retention |
| F12 | Welche Funktionen der gebuchten Dienste bewegen Daten ausserhalb der Schweiz, wenn sie aktiviert sind (regionsübergreifende Replikation, globale Dienste, KI-Funktionen)? Lassen sie sich technisch sperren? | §02 Lifecycle 6 |
| F13 | Welche aktuellen Prüfberichte (z. B. ISO/IEC 27001 Zertifikat mit Geltungsbereich, ISAE 3000/3402 oder SOC 2) decken die Schweizer Standorte und die gebuchten Dienste ab, und erhalten wir sie? | Infrastrukturplanung Abschnitt 7 |
| F14 | Ist der Anbieter Betreiber des Betriebssystems unserer Hosts (Managed-Variante)? Wenn ja: welche Zugriffe sind vertraglich geregelt? | Infrastrukturplanung Abschnitt 7 |

## 8. Vorschlag: Felder der Region-/Subprocessor-Liste (Release Gate §08, RG-03)

Änderungsvorschlag zur Präzisierung von §08 «Region-/Subprocessor-Liste»; die Spezifikation nennt die Liste, aber keine Felder. Ein Eintrag je Beteiligtem und Dienst (Hoster, verwaltete Dienste, Backup-Ziel, Alarmdienst, IdP, Modellanbieter je Route).

| Feld | Inhalt | Beispielwert (synthetisch) | Pflicht |
|---|---|---|---|
| `entry_id` | stabile Kennung | `SUB-HOST-01` | ja |
| `party_legal_name` | Vertragspartner laut Vertrag | `Beispiel Hosting AG` | ja |
| `party_seat_country` | Sitzstaat des Vertragspartners | `CH` | ja |
| `group_parent_country` | Sitzstaat der obersten Konzerngesellschaft | `CH` / `US` / unbekannt | ja |
| `role` | Unterauftragsbearbeiter, eigener Verantwortlicher, Infrastruktur ohne Datenzugriff | `subprocessor` | ja |
| `service` | gebuchter Dienst | `compute`, `managed-postgres` | ja |
| `data_categories` | betroffene Daten gemäss Dateninventar (Metadaten, Audit, Schlüssel-Chiffrat; keine Rohtexte im Ruhezustand) | `audit-metadata` | ja |
| `location_primary` | Region / Rechenzentrum der Nutzdaten | `CH, Zürich` | ja |
| `location_backup` | Ort von Backups und Replikaten | `CH, Genf` | ja |
| `location_metadata` | Ort von Konto-, Steuerungs- und Logdaten des Anbieters | `CH` / unbekannt | ja |
| `access_countries` | Länder mit technischem Zugriff (Betrieb, Support) | `CH` | ja |
| `evidence_type` | Belegart je Standortfeld: vertraglich, öffentlich, fehlend, unverifiziert | `V` / `Ö` / `—` / `U` | ja |
| `evidence_ref` | Fundstelle mit Dokumentversion und Klausel | `AVV 2023-09-01, Abschnitt Drittländer` | ja |
| `transfer_mechanism` | bei Ausland: Angemessenheit (Anhang 1 DSV), Standardklauseln, keiner | `n/a` | ja |
| `authority_request_clause` | Benachrichtigungs-/Anfechtungsklausel vorhanden | `ja, DPA Art. x` / nein | ja |
| `subprocessor_change_notice` | Frist und Widerspruchsrecht | `30 Tage, Kündigung` | ja |
| `encryption_key_holder` | wer hält die Schlüssel für Daten im Ruhezustand | `Kunde (KMS-Schlüssel)` | ja |
| `cross_region_features_disabled` | regionsübergreifende Funktionen technisch gesperrt und geprüft | `ja, Prüfung 2026-12-xx` | ja |
| `reviewed_by` / `reviewed_at` | Rolle und Datum der Prüfung | `Privacy Owner, 2026-12-xx` | ja |
| `legal_review_status` | rechtliche Prüfung offen / erfolgt | `offen` | ja |
| `next_review_due` | nächste Prüfung (Änderungsmitteilung oder spätestens jährlich, Annahme) | `2027-12` | ja |

Regeln für das Gate:

1. Ein Eintrag mit `evidence_type = —` oder `U` (auch Belege nur aus Suchergebnis-Auszügen, Legende [S]) bei `location_primary`, `location_backup` oder `access_countries` blockiert die Freigabe der betroffenen Komponente, bis eine schriftliche Antwort (Abschnitt 7) vorliegt.
2. `evidence_type = Ö` ist zulässig, wenn der Privacy Owner das Restrisiko dokumentiert annimmt.
3. Die Liste wird Teil der Kundendokumentation (§09 «Unterauftragsbearbeiterliste»), ohne interne Hostnamen.
4. Modellanbieter erscheinen je Route mit `location_primary` der Modellverarbeitung, nicht mit dem Standort des Gateways.

## 9. Quellen

Abrufdatum 15.12.2026, sofern nicht anders vermerkt.

| ID | Quelle |
|---|---|
| Q1 | Exoscale, Privacy Policy (Unterauftragsverarbeiter je Dienst, A1 Digital): https://www.exoscale.com/privacy/ |
| Q2 | Exoscale, Data Processing Addendum (Akenes SA; §3, §5.1, §6, §11, §12.4): https://www.exoscale.com/dpa/ |
| Q4 | cloudscale.ch, Knowledge Base «Location Switzerland»: https://www.cloudscale.ch/en/knowledge-base/location-switzerland |
| Q5 | cloudscale.ch, Vertrag zur Auftragsverarbeitung (PDF, Dateiname avv-20230901): https://www.cloudscale.ch/de/avv.pdf |
| Q6 | cloudscale.ch, Knowledge Base «Data processing agreement (DPA)»: https://www.cloudscale.ch/en/knowledge-base/data-processing-agreement-dpa |
| Q7 | cloudscale.ch, About: https://www.cloudscale.ch/en/about |
| Q8 | Infomaniak, Data Processing Agreement (PDF; Art. 2.1.11, 2.1.13, 3.1, 5, 13, 14): https://www.infomaniak.com/documents/privacy/DPA/Data_Processing_Agreement_(DPA).pdf |
| Q9 | Infomaniak, FAQ Standort der Server und Rechenzentren: https://www.infomaniak.com/en/support/faq/71/geographic-location-of-infomaniak-servers-and-datacenters |
| Q10 | Infomaniak, About (nur Suchergebnis-Auszug, Seite nicht vollständig lesbar): https://infomaniak.com/en/about |
| Q11 | AWS, Data Processing Addendum (PDF; §3, §4, §6.1, §12.1): https://d1.awsstatic.com/legal/aws-dpa/aws-dpa.pdf |
| Q12 | AWS, Sub-processors (Last Updated: 30.10.2026): https://aws.amazon.com/compliance/sub-processors/ |
| Q13 | AWS Alps Blog, Cross-Region Inference ab der Region Zürich (nur Suchergebnis-Auszug): https://aws.amazon.com/blogs/alps/unlocking-ai-flexibility-in-switzerland-a-guide-to-cross-region-inference-for-eu-data-processing-and-model-access |
| Q14 | Google Cloud, Service Terms, Abschnitt «Data Location»: https://cloud.google.com/terms/service-terms |
| Q15 | Google Cloud, Services with Data Residency: https://cloud.google.com/terms/data-residency |
| Q16 | Google Cloud, Subprocessors (Inhalt nicht lesbar): https://cloud.google.com/terms/subprocessors |
| Q17 | Microsoft Learn, Liste der Azure-Regionen (aktualisiert 08.12.2026): https://learn.microsoft.com/en-us/azure/reliability/regions-list |
| Q18 | Microsoft, Privacy and Security Product Terms: https://www.microsoft.com/licensing/terms/product/PrivacyandSecurityTerms/all |
| Q19-I | Infrastrukturplanung, Abschnitt 7 mit deren Quellen Q2 (Exoscale, Rechenzentren und Zonen: https://www.exoscale.com/datacenters/), Q17 und Q19 (Nine: https://www.nine.ch/en/products/gpu-server/), Abruf 14.12.2026: `docs/infrastructure/infrastrukturplanung.md` |
| L1 | 18 U.S.C. § 2713 (Cornell LII): https://www.law.cornell.edu/uscode/text/18/2713 |
| L2 | 50 U.S.C. § 1881a (Cornell LII): https://www.law.cornell.edu/uscode/text/50/1881a |
| L3 | DSG, SR 235.1 (Fedlex): https://www.fedlex.admin.ch/eli/cc/2022/491/de |
| L4 | Bundesrat, Medienmitteilung vom 14.08.2024 zum Swiss-U.S. Data Privacy Framework (nur Suchergebnis-Auszug): https://www.admin.ch/gov/de/start/dokumentation/medienmitteilungen.msg-id-102054.html |

Nicht abrufbar oder nicht gelesen: Microsoft DPA (aka.ms/DPA), Google Cloud Data Processing Terms und Unterauftragsverarbeiterliste, Nutzungsbedingungen von cloudscale.ch, Unterauftragsverarbeiterliste von Infomaniak, Vertragsdokumente von Nine, EDÖB-Seite zur Auslandbekanntgabe (Abrufkontingent erschöpft).

## Offene Punkte

| Nr. | Punkt | Optionen | Empfehlung |
|---|---|---|---|
| OP-01 | Vertragsdokumente von Nine, Microsoft (DPA) und Google (Data Processing Terms, Unterauftragsverarbeiter) fehlen | (a) nachrecherchieren; (b) nur über Fragenkatalog | (a) vor INFRA-02, dann (b) für die zwei Kandidaten der Kurzliste |
| OP-02 | Konzernstruktur Exoscale (Mutter der A1-Gruppe) und Eigentümerschaft cloudscale.ch, Nine nicht belegt | Handelsregister / Geschäftsbericht prüfen; F07 stellen | F07 schriftlich stellen, Handelsregisterauszug beilegen lassen |
| OP-03 | Rechtliche Würdigung von Abschnitt 6 (Anwendbarkeit R1, R2, R6, R7 je Anbieter) | intern / externe Fachperson | LEG-01, vor Hosting-Entscheid ADR-004; **rechtliche Prüfung erforderlich** |
| OP-04 | Feldliste Abschnitt 8 als Änderungsvorschlag zu §08 | übernehmen / kürzen | als Vorlage für RG-03 übernehmen, Entscheid Privacy Owner |
| OP-05 | Weitere Schweizer Anbieter (z. B. grosse Schweizer Telekom- und IT-Dienstleister) nicht erhoben | ergänzen / weglassen | nur ergänzen, wenn Kurzliste aus INFRA-02 dies verlangt |

Auswirkungen auf das Backlog: Fragenkatalog als Arbeitspaket in INFRA-02 und LEG-01; Feldliste als Vorlage für RG-03; Runbook-Regel «keine Kundendaten in Support-Tickets, Ressourcennamen oder Tags» im Betriebshandbuch (OPS-01).
