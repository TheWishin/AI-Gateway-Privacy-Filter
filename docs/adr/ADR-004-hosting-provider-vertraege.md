# ADR-004: Hosting und Provider-Verträge (Hosting-Kategorie der Variante A, Vertragspartei der externen Anbieter)

Version 0.1 (Entwurf Konzeptionsphase) · 16.12.2026 · Team Gateway AI — DevOps/Platform Engineer · Bezug: Master-Spezifikation v0.2 §02 «Trust Boundaries», «ADRs (vor Build)», Request Lifecycle Schritt 6; §05 Retention; §08 «Varianten», «Baseline», «Local AI Deployment», «Initiale technische Ziele», «Release Gate»; §09

## Status

| Feld | Wert |
|---|---|
| Status | Vorgeschlagen - Entscheid des Inhabers ausstehend |
| Datum des Entscheids | offen (Vorschlag vom 16.12.2026) |
| Ticket | ARCH-01; Umsetzung INFRA-02, OPS-01, LEG-01, IAM-04, ROUTE-01, ROUTE-02, AUD-03 |
| Ersetzt / ersetzt durch | – |
| Abhängige ADRs | ADR-001 (Zonen, Egress-Proxy, Profil `split`), ADR-002 (IdP im selben Hosting), ADR-003 (Inferenzinstanz), ADR-005 (PostgreSQL), ADR-006 (Exportspeicher), ADR-007 (E3: KMS bzw. Secret Store), ADR-008 (Variante B), ADR-011 (Zähler in PostgreSQL), ADR-018 (Routen und Regionen), ADR-023 (AB-6) |

Die Spezifikation weist die Wahl des Hosting-Anbieters dem Auftraggeber zu; solche Entscheide nimmt der Owner LeLu KLG an ([README](README.md), Regel 5). Die Vertragspartei der externen Anbieter behandelt dieser ADR ebenso als Entscheid des Inhabers. Dieses Dokument enthält deshalb eine **Empfehlung**, keinen Entscheid. Es wählt keinen Anbieter, sondern eine Kategorie und ein Vorgehen; die Anbieterwahl folgt nach dem technischen Nachweis INFRA-02 und wird als dessen Validierungsergebnis nachgetragen ([README](README.md), Regel 4), wie die Modellwahl in ADR-003 Stufe 2. Aussagen zu Verträgen sind technischer Sachstand, keine Rechtsberatung. Massgebend ist die rechtliche Prüfung LEG-01.

## Owner

| Feld | Wert |
|---|---|
| ADR-Owner | DevOps/Platform Engineer |
| Beteiligte Fachrollen | Security Engineer, Privacy Engineer, Datenbank-Architekt, Local-AI/ML Engineer, Chefarchitekt |
| Annahme durch | Owner LeLu KLG |

## Kontext

1. **Fragen:** (1) In welcher Hosting-Kategorie betreibt LeLu die Variante A (`shared`, später `dedicated`)? (2) Wer ist Vertragspartei der externen Anbieter OpenAI und Anthropic: der Kunde mit eigenem Konto und Schlüssel oder LeLu? Google ist nicht Gegenstand dieses ADR.
2. **Warum jetzt:** R0 verlangt ADR-001 bis ADR-008 im Status «entschieden» (`release-plan.md` 5.2); für diesen ADR heisst das: die offenen Punkte 1 bis 9 sind bis G-R0 zu entscheiden. Die Anbieterwahl selbst folgt nach INFRA-02 und ist bis G-R2 nötig, damit PILOT Teil A starten kann (`release-plan.md` OP-04; offener Punkt 7). ADR-005 (Validierung «Hosting»), ADR-007 (E3), ADR-002 (IdP in derselben Hosting-Umgebung, Hochverfügbarkeit) und ADR-006 (Ort des Exportspeichers, OP 2) warten darauf. LEG-01 läuft ab R0 ([release-plan.md](../backlog/release-plan.md) Abschnitt 10) und braucht die Vertragskonstellation als Prüfgegenstand.
3. **Spezifikation:** §08 «Varianten»: Variante A mit Schweizer Rechenzentrum als Ziel; Datenbank, Backups, Secrets und Monitoring in der freigegebenen Region; ein Schweizer Gateway bedeutet nicht Schweizer Modellverarbeitung. §08 «Baseline»: keine öffentlich erreichbare Datenbank, eigene Egress-Policy für den Router, IaC nach Review, Kubernetes erst bei Bedarf. §08 «Initiale technische Ziele»: 99.5 % Verfügbarkeit monatlich (Anbieter separat), RPO ≤ 24 h, RTO ≤ 4 h. §05 Retention: Backups 30 Tage. §02 Lifecycle 6: feste Endpunkte, kein automatischer Regionswechsel. §08 «Release Gate»: Region- und Unterauftragsbearbeiterliste. §09: Rollen, Providerprüfung vor der Freigabe, DSG Art. 9 und Art. 16 ff.
4. **Vorarbeiten**, auf die dieser ADR sich stützt und die er nicht wiederholt:

| Kürzel | Dokument | Inhalt für diesen ADR |
|---|---|---|
| IP | [infrastrukturplanung.md](../infrastructure/infrastrukturplanung.md) | Zonen Z1 bis Z7 (3.1), Flussmatrix (3.4), Egress-Klassen E1 bis E4 (3.5), Plattform P1 (6.2), Topologie T-2 (6.3), Anbietervergleich (7), Backup (10), kleines Team (16), E-01, E-04 |
| DA | [datenstandort-und-auslandzugriff.md](../research/hosting/datenstandort-und-auslandzugriff.md) | Zusagen der Hoster, Fragenkatalog F01 bis F14 (7), Feldliste der Region- und Unterauftragsbearbeiterliste (8) |
| PG | [verwaltetes-postgresql-schweiz.md](../research/hosting/verwaltetes-postgresql-schweiz.md) | Prüfmassstab A1 bis C2, Prüfaufträge PT-01 bis PT-13 |
| DD | [datenschutz-design.md](../privacy/datenschutz-design.md) | Konstellationen K1 bis K4 (3.2), Providerfreigabe PF-01 bis PF-16 (8), juristische Prüfpunkte JP-01 bis JP-19 (11) |
| TM | [threat-model.md](../security/threat-model.md) | Egress-Kontrolle (10), Gates G-01 bis G-14 vor dem ersten echten Anbieteraufruf (14.2) |

5. **ANNAHME A-04-1:** Der erste Pilot läuft in Variante A (`release-plan.md` OP-05, [ADR-008](ADR-008-offline-deployment.md) OP 1). **ANNAHME A-04-2:** Plattform P1 (VMs mit Docker Compose) bleibt für den MVP gesetzt (IP 6.2, E-02); Managed Kubernetes ist keine Voraussetzung.

## Entscheidungstreiber

Teil 1, Hosting (Sicherheitsinvarianten zuerst):

| Nr. | Kriterium | Herkunft |
|---|---|---|
| H1 | Datenstandort Schweiz für Nutzdaten, Backups, Secrets und Monitoring, schriftlich zugesichert | §08 «Varianten»; DA 5 Nr. 1 und 2 |
| H2 | Unterauftragsbearbeiter und Auslandbekanntgabe: Konzernzugehörigkeit, Zugriffsländer für Betrieb und Support, Partner hinter verwalteten Diensten | §09; DSG Art. 9 Abs. 3, Art. 16 ff.; DA 3, 4.3 |
| H3 | PostgreSQL nach ADR-005: Version ≥ 16, Rollen-Bootstrap ohne Superuser-Laufzeitrolle, keine Rolle mit `BYPASSRLS`, `log_parameter_max_length = 0` auch bei Fehlern, keine öffentlich erreichbare Datenbank | [ADR-005](ADR-005-rls-db-rollen.md) R5-02, R5-13, Validierung «Hosting»; §08 «Baseline»; GAP-INF-18 |
| H4 | Private Netze ohne Standard-Egress; externer Verkehr nur über den Egress-Proxy mit FQDN-Allowlist; keine externe DNS-Auflösung für Workloads mit Rohtext | [ADR-001](ADR-001-modularer-monolith.md) Regeln 5 und 6; IP 3.1, 3.5; TM 10 |
| H5 | Eigene GPU- oder CPU-Instanz für die lokale Inferenz, ohne öffentliche Adresse und ohne Egress; Ersatzhost innert RTO | [ADR-003](ADR-003-lokale-inferenz.md); ADR-001 Regel 5; IP 6.3 |
| H6 | KMS bzw. Secret Store am Standort mit den Kriterien E3 (a) bis (h) | [ADR-007](ADR-007-schluesselmanagement.md) E3 |
| H7 | Backups mit RPO ≤ 24 h, RTO ≤ 4 h, Aufbewahrung 30 Tage, zweiter Schweizer Standort, Restore-Test ohne Eingriff des Anbieters; Objektspeicher mit aufhebbarer Löschsperre für Audit-Exporte | §05, §08; IP 10; ADR-006 OP 2 |
| H8 | Verfügbarkeitsziel 99.5 % monatlich, gerechnet über die ganze Kette, inklusive IdP für neue Anmeldungen | §08; IP 6.3, GAP-INF-07; ADR-002 (RISK-SEC-06) |
| H9 | Anzufordernde Nachweise: ISO/IEC-27001-Zertifikat mit Geltungsbereich für die Schweizer Standorte und die gebuchten Dienste, ergänzend ISO/IEC 27017 und 27018, Prüfbericht ISAE 3000/3402 oder SOC 2 Typ 2. Angaben der Anbieter ersetzen weder Vertrags- noch Auditprüfung | DA F13; IP 7 |
| H10 | Exit und Portabilität: Aufbau aus IaC, Standard-Container, exportierbare Backups, nachweisbare Löschung bei Vertragsende | §08 «Baseline»; DA F11; PG 5 |
| H11 | Betrieb durch ein sehr kleines Team; gleiche Topologie wie Variante B | IP 16; ADR-001 Treiber 5; ADR-008 |

Teil 2, Provider-Verträge: V1 Rollen und Weisungskette nach DSG Art. 9 sind eindeutig (§09). V2 PF-01 bis PF-16 sind je Route nachweisbar. V3 Region, Aufbewahrung, Modellfreigabe und Ausgabenlimit beim Anbieter sind für den Prüfenden einsehbar (TM G-10, G-13). V4 der Datenfluss bleibt technisch gleich (ADR-001). Kosten sind nicht Gegenstand dieses ADR (siehe internes Dokument, nicht im Repo).

## Optionen Teil 1: Hosting der Variante A

### Option A: Schweizer Anbieter mit Rechenzentren in der Schweiz

IaaS-VMs nach Plattform P1 in Topologie T-2: `app`-VM, Inferenz-VM ohne öffentliche Adresse, Datenbank, `mgmt`-VM (IP 6.3). Managed Kubernetes desselben Anbieters ist eine Unterform, im MVP aber nicht nötig (IP 6.2). Dedizierte GPU-Server und Colocation aus IP E-01 (b) und (c) zählen zu dieser Kategorie. Laut Anbieterangaben bieten mehrere Schweizer IaaS-Anbieter GPU-Instanzen an; bei den drei geprüften IaaS-Anbietern mit GPU-Instanzen kommt verwaltetes PostgreSQL nicht ohne weiteren Beteiligten aus. Bei dedizierten Servern mit vom Anbieter verwaltetem Betriebssystem ist der Anbieter als Unterauftragsbearbeiter mit Zugriffsmöglichkeit zu bewerten (IP 7).

### Option B: Hyperscaler-Region in der Schweiz

Dieselbe Topologie in der Schweizer Region eines grossen Cloud-Anbieters, mit dessen verwalteten Diensten für Datenbank und KMS. Vertragspartner bzw. Konzernmutter sind US-Gesellschaften (DA 3, dort teils als UNVERIFIZIERT markiert).

### Option C: Nur beim Kunden (Variante B nach ADR-008)

LeLu betreibt keine eigene Instanz. Jeder Kunde betreibt das signierte Compose-Bundle auf eigener Hardware, mit eigenem IdP und eigenen Geheimnissen (ADR-008, Regeln OPS-OFF-01 bis OPS-OFF-14).

### Option D: Kombination

Eine von LeLu betriebene Instanz (Kategorie A oder B) für kleine Kunden ohne eigene GPU und ohne eigenen Betrieb, dazu Variante B für Kunden, die sie verlangen. Beide aus demselben Image (ADR-001 Regel 1).

## Trade-offs Teil 1

| Kriterium | A: Schweizer Anbieter | B: Hyperscaler-Region CH | C: nur Variante B | D: Kombination |
|---|---|---|---|---|
| H1 Standort | Standort Schweiz öffentlich angegeben; die gelesenen AVV regeln nur Übermittlungen, keine Zusage «nur Schweiz» (DA 5 Nr. 1 und 2); F01 schriftlich nachfordern | Standortzusage im Vertrag, mit Ausnahmen: vom Kunden ausgelöste Dienste, Rechtspflicht, Ressourcennamen und Labels (DA 4.1; DA 5 Nr. 1 und 3) | beim Kunden | wie A bzw. B; für Variante-B-Kunden wie C |
| H2 Unterauftrag, Ausland | Schweizer Vertragspartner, teils in ausländischem Konzern; verwaltete Dienste bringen weitere Beteiligte (DA 3; DA 5 Nr. 5); Zugriff über Konzern und Partner prüft LEG-01 je Kandidat | US-Konzern; 18 U.S.C. § 2713 erfasst Daten unabhängig vom Speicherort [Q12], Anwendbarkeit prüft LEG-01; Support weltweit organisiert (DA 4.2; DA 5 Nr. 4) | kein Hoster als Unterauftragsbearbeiter von LeLu; LeLu Auftragsbearbeiter nur bei Support- oder Fernzugriff (DD 3.2, K3) | zwei Dokumentationsstränge |
| H3 PostgreSQL | Selbstbetrieb auf VM im privaten Netz erfüllt das Rollenmodell (Spike auf 16.15); verwaltete Angebote: öffentlicher Endpunkt mit IP-Filter oder private Anbindung nur aus anbietereigenen Plattformen, bei einem Angebot Admin-Rolle mit `BYPASSRLS` (PG 3, 4.1, 4.3) | privater Zugriff bei zwei Anbietern dokumentiert; Superuser bleibt beim Anbieter; ob dessen Admin-Rolle RLS umgeht, ist offen (PG 4.1, PT-02) | Bundle-PostgreSQL, Bootstrap durch den Installer (ADR-005) | wie A bzw. B und C |
| H4 Netz, Egress | private Netze; Egress-Regeln je Anbieter verschieden, Untergrenze Host-Firewall (IP 7) | Regeln für ausgehenden Verkehr im virtuellen Netz: UNVERIFIZIERT (Modellwissen) | Kundennetz; interne Container-Netze, Egress-Proxy nur im Profil `external-route`, Host-Firewall; prüfbar in T15 und T19 (ADR-008) | wie A bzw. B und C |
| H5 Inferenz | GPU-Instanzen laut Anbietern verfügbar; Freischaltung und Kontingent je Konto offen (IP 7) | GPU-Instanzen in der Region bei zwei Anbietern belegt, beim dritten nicht verifiziert (IP 7) | Kunden-GPU | wie A bzw. B und C |
| H6 KMS | KMS bei einem Anbieter als Produkt angekündigt, Funktionsumfang und E3 (a) bis (h) nicht geprüft (ADR-007 Option C); Rückfall OpenBao Transit (ADR-007 E3) | Hyperscaler-KMS; Kontext als AAD bei einem Anbieter belegt (ADR-007 [Q2]) | Hauptschlüssel beim Kunden (ADR-007 D1 bis D3) | wie A bzw. B und C |
| H7 Backup, Exportspeicher | WAL-Archiv und verschlüsselter Dump an zweiten Schweizer Standort unter eigener Kontrolle (IP 10). Audit-Exporte: Objektspeicher am zweiten Standort noch zu verifizieren (IP 7), aufhebbare Löschsperre je Anbieter nicht geprüft; ohne Sperre gilt ADR-006 OP 2 (b) | PITR des Dienstes in eine neue Instanz, Aufbewahrung einstellbar; Backups bei einem Dienst nicht exportierbar (PG 4.2, 5). Audit-Exporte: aufhebbare Löschsperre (Modus «governance») bei einem Anbieter dokumentiert, Verfügbarkeit in der Schweizer Region nicht geprüft (ADR-006 Quelle 6); übrige Anbieter nicht geprüft | Kunde, Dump auf Kundenziel (IP 10); Audit-Exporte nach ADR-006 OP 2 (b) oder (c) beim Kunden (ADR-008) | wie A bzw. B und C |
| H8 Verfügbarkeit | Kette aus einfach vorhandenen Gliedern, unter anderem Datenbank, Egress-Proxy, GPU-Host und IdP; der GPU-Host ist eines dieser Einzelglieder, bei fail closed stoppt sein Ausfall alle Anfragen, die Inferenz brauchen (IP 16). Ein IdP-Ausfall verhindert neue Anmeldungen für alle Mandanten der Instanz (ADR-002, RISK-SEC-06). 99.5 % im Pilot als Messgrösse, nicht als Zusage (IP E-06) | wie A | Kunde verantwortet | wie A bzw. B |
| H9 Nachweise | ISO/IEC 27001 bei den geprüften Anbietern mit GPU-Angebot laut Anbieter; weitere je Anbieter verschieden (IP 7) | nicht geprüft (IP 7) | entfällt für LeLu | wie A bzw. B |
| H10 Exit | hoch: P1, OpenTofu, PostgreSQL ohne Anbieterbindung | mittel: verwaltete Datenbank und KMS binden | entfällt | wie A bzw. B; Variante B bleibt Rückfallebene |
| H11 Betrieb | GPU-Treiber, Patches und Datenbank beim Team; gleiche Compose-Topologie wie Variante B | weniger Eigenbetrieb mit verwalteten Diensten, dafür abweichende Topologie | kein Betrieb durch LeLu; kein Angebot für Kunden ohne eigene GPU | zwei Betriebsmodelle, ein Artefakt |

Kernaussagen: **A** kann H1 bis H7 mit eigenem Betrieb von Datenbank und gegebenenfalls KMS erfüllen, vorbehaltlich schriftlicher Standortzusage (F01), Klärung von Konzernzugehörigkeit und Partnern hinter verwalteten Diensten (H2, LEG-01) und GPU-Freischaltung mit Kontingent (INFRA-02). **B** bietet verwaltete Datenbankdienste, bei zwei Anbietern mit privatem Zugriff (PG 4.3); ihr Rollenmodell ist wie bei den verwalteten Angeboten der Kategorie A nur mit Auflagen erfüllbar und ungetestet (PG 4.1, PT-01, PT-02). Dazu kommen US-Konzern und weltweite Supportorganisation; das ist wie H2 bei A eine Rechtsfrage für LEG-01, keine technische. **C** allein lässt Kunden ohne eigene Infrastruktur aussen vor. **D** deckt beide Kundengruppen mit einem Artefakt ab.

## Optionen und Trade-offs Teil 2: Vertragspartei der externen Anbieter

**Option 1, Kunde ist Vertragspartei (BYOK):** Der Kunde schliesst den Vertrag mit OpenAI bzw. Anthropic und hinterlegt seinen Schlüssel. Das entspricht D1 ([ADR-023](ADR-023-abweichungen-demo-d1.md) AB-6) und Konstellation K2 (DD 3.2). Der Anbieter ist nach Arbeitsannahme Auftragsbearbeiter des Kunden.

**Option 2, LeLu ist Vertragspartei (Weiterverkauf):** LeLu schliesst die Anbieterverträge und stellt die Routen den Mandanten bereit (K1). Der Anbieter wird Unterauftragsbearbeiter von LeLu; das braucht die vorgängige Genehmigung des Kunden (DSG Art. 9 Abs. 3, DSV Art. 7; DD 4).

| Kriterium | Option 1: Kunde (BYOK) | Option 2: LeLu |
|---|---|---|
| Technik (V4) | Route, Adapter, Allowlist gleich; es unterscheiden sich nur `secret_ref` und die Vertragspartei | gleich |
| Rollen (V1) | Kunde und Anbieter direkt; LeLu übermittelt weisungsgemäss; Einordnung offen (JP-01) | Kette Kunde → LeLu → Anbieter |
| Nachweise (V2) | Bei BYOK liefert der Kunde die Nachweise (DD 3.2, Konsequenz 2). Aufteilung nach Vorschlag dieses ADR: PF-01 bis PF-11 der Kunde; PF-12 und PF-14 LeLu (Konfiguration, Verbindungstest); PF-13 der Privacy Owner (Datenklassen je Route); PF-15 Privacy Owner und Security Engineer, zusätzlich der Tenant owner; PF-16 LeLu (Kundendokumente) | LeLu einmal je Anbieter und Region für alle Mandanten |
| Einstellungen beim Anbieter (V3) | im Konto des Kunden, für LeLu nicht einsehbar; `region_claim` beruht auf dessen Nachweisen (ADR-018 R-18-09) | von LeLu gesetzt und dokumentiert, z. B. Projekt je Kunde und Region (`api-faktenblatt.md` K1) |
| Zero-Retention | jeder Kunde beantragt sie selbst beim Anbieter [Q1][Q9] | LeLu beantragt sie für die eigene Organisation |
| Unterauftragsänderungen des Anbieters | gehen an den Kunden | LeLu muss sie innert der Widerspruchsfrist des Anbieters weitergeben: OpenAI 30 Tage ab Mitteilung [Q4], Anthropic 15 Tage [Q7] |
| Vorfallmeldung | Anbieter meldet dem Kunden; LeLu erfährt davon nicht zwingend | Anbieter meldet LeLu (Fristen unten), LeLu meldet dem Kunden weiter (DD 2, Art. 24 Abs. 3 DSG) |
| Schlüssel | Kundenschlüssel nach ADR-007 | LeLu-Schlüssel je Kunde und Region; Rotation und Widerruf durch LeLu |
| Abrechnung | direkt zwischen Kunde und Anbieter | über LeLu; LeLu trägt das Vertragsrisiko gegenüber dem Anbieter; Bewertung im internen Dokument, nicht im Repo |

### Vertragliche Prüfpunkte je Anbieter

Stand der öffentlichen Dokumente am 16.12.2026, gegliedert nach DD 8. Die Tabelle ersetzt die Prüfung durch LEG-01 nicht.

| Prüfpunkt | OpenAI | Anthropic |
|---|---|---|
| Vertragspartei, AVV (PF-01, PF-02) | Business Terms, wirksam 01.01.2026: für Kunden im EWR oder in der Schweiz OpenAI Ireland Ltd.; DPA ist Vertragsbestandteil [Q3]; DPA wirksam 01.01.2026 [Q4] | Commercial Terms, wirksam 17.06.2025: für Kunden im EWR, in der Schweiz oder im UK Anthropic Ireland, Limited; DPA ist Vertragsbestandteil [Q6]; DPA wirksam 24.02.2025 [Q7] |
| Aufbewahrung (PF-06, PF-11) | Logs der Missbrauchsüberwachung standardmässig bis 30 Tage [Q1]; bei Chat Completions ist `store=true` ausserhalb der US-Region nicht zulässig [Q2] | Eingaben und Ausgaben werden innert 30 Tagen gelöscht; bei Markierung durch die Trust-and-Safety-Systeme bis 2 Jahre, Klassifikationswerte bis 7 Jahre [Q8] |
| Zero-Retention (PF-06) | nur nach vorgängiger Genehmigung und mit Zusatzanforderungen; Chat Completions mit Einschränkungen zulässig; `store` gilt dann immer als `false` [Q1] | je Organisation über den Vertrieb; Messages API zulässig, Batch und Files nicht; einzelne Modelle verlangen 30 Tage Aufbewahrung; bei Markierung oder Rechtspflicht Aufbewahrung trotz Vereinbarung [Q9] |
| Training (PF-07) | API-Daten standardmässig nicht für Training [Q1]; keine Nutzung zur Verbesserung der Dienste ohne ausdrückliche Zustimmung [Q3] | «Anthropic may not train models on Customer Content from Services» [Q6] |
| Region (PF-04) | Region «Europe (EEA + Switzerland)» über `eu.api.openai.com` mit regionaler Speicherung und Verarbeitung; Zugang über den Vertrieb; «system data» kann die Region verlassen; keine eigene Region Schweiz [Q2] | `inference_geo` nur `global` (Standard, jede verfügbare Geografie) oder `us`; Speicherort des Workspace nur `us`; keine EU- oder Schweizer Option; die Antwort meldet `usage.inference_geo` [Q10] |
| Unterauftragsbearbeiter (PF-03, PF-05) | Liste vom 15.12.2026: Cloud-Infrastruktur in mehreren Staaten inklusive USA, Support und Inhaltsmoderation unter anderem in Indien und auf den Philippinen [Q5]; Mitteilung per Blog, im Dienst oder per E-Mail-Abonnement, Widerspruch innert 30 Tagen, Vorankündigungsfrist nicht gefunden [Q4] | Liste ohne Stand-Datum, Staaten unter anderem USA, Kanada, Südafrika, UK und «Worldwide» [Q11]; angemessene Vorankündigung, Widerspruch innert 15 Tagen, sonst gilt die Zustimmung [Q7] |
| Transfer USA (PF-10) | EWR- und Schweizer Daten bearbeitet OpenAI Ireland; Übermittlungen ausserhalb von EWR und Schweiz auf Basis von Standardvertragsklauseln oder eines EU-Angemessenheitsbeschlusses; kein Schweizer Zusatz genannt [Q4] | Standardvertragsklauseln (Module 2 und 3) mit Schweizer Zusatz für Bearbeitungen nach Schweizer Datenschutzrecht; dessen Definition nennt das DSG von 1992 «and any new or revised version» [Q7] |
| Vorfälle (PF-09) | ohne unangemessene Verzögerung, keine feste Frist [Q4] | ohne unangemessene Verzögerung, spätestens 48 Stunden [Q7] |
| Löschung (PF-08) | Rückgabe oder Löschung nach Weisung bei Vertragsende, keine Frist genannt [Q4] | Löschung innert 30 Tagen nach Vertragsende; Ausnahmen, unter anderem zur Abwehr schädlicher Nutzung [Q7] |

Nicht belegt: Zertifizierung von OpenAI und Anthropic unter dem Swiss-U.S. Data Privacy Framework; beide DPA erwähnen es nicht, die offizielle Liste war nicht lesbar: UNVERIFIZIERT (Modellwissen). Für LEG-01 offen, unter anderem: ob Standardvertragsklauseln ohne Schweizer Zusatz (OpenAI) nach DSG Art. 16 genügen; ob die Aufbewahrung bei Missbrauchsverdacht ein eigener Zweck des Anbieters ist (JP-01); ob eine Verarbeitung in den USA (Anthropic) mit den Zusagen an Kunden vereinbar ist; Zugriff von US-Behörden [Q12].

## Entscheid

### Empfehlung Hosting (Entscheid des Inhabers ausstehend)

1. **Option D als Zielbild, gestaffelt:** im ersten Pilot nur eine von LeLu betriebene Instanz der Kategorie **A**; Variante B erst nach bestandenem T15 und RG-11/RG-12 (ADR-008 OP 1).
2. **Aufbau:** Plattform P1, Topologie T-2, getrennte Konten für Staging und Produktion (IP 4, 6). Inferenz auf eigener VM ohne öffentliche Adresse und ohne Egress; Fluss F03 verschlüsselt.
3. **Datenbank:** PostgreSQL im Pilot selbst betrieben auf einer VM im privaten Netz, Zielversion 17 oder 18 (Untergrenze 16, Wahl mit dem Kandidaten ADR-021 nach PT-11), WAL-Archiv und verschlüsselter Dump an einen zweiten Schweizer Standort (PG 5, IP 10, IP E-04). Ein verwalteter Dienst erst nach bestandenen PT-01 bis PT-08 und nachgewiesenem privatem Zugriff. Zähler liegen in derselben Datenbank (ADR-011).
4. **KMS:** KMS des gewählten Hosters, wenn E3 (a) bis (h) belegt sind; sonst OpenBao Transit selbst betrieben (ADR-007 E3).
5. **IdP:** Bei [ADR-002](ADR-002-identitaetsprovider.md) Option A läuft der IdP in derselben Hosting-Umgebung, mit eigener Datenbank, Backup und Restore-Test mit Abgleich nach RISK-SEC-25 (IAM-04). Verfügbarkeit im Pilot nach Entscheid Nr. 8, Empfehlung (a): eine Instanz ohne Hochverfügbarkeit, Ersatz aus IaC und Restore innert RTO; die Verfügbarkeit des IdP wird als Teil der Kette gemessen (IP E-06). Bei ADR-002 Option B ist der IdP ein externes Glied der Kette; seine Verfügbarkeit regelt der Vertrag mit dessen Anbieter.
6. **Exportspeicher für Audit-Exporte** ([ADR-006](ADR-006-auditintegritaet.md) E4, OP 2; Entscheid Nr. 9): Objektspeicher des gewählten Hosters am zweiten Schweizer Standort, getrennt verwaltet von Datenbank und Backups (eigene Zugangsdaten, Zugang nur schreibend, Löschen nur durch die Retention-Identität; ADR-006 Regeln 14 bis 16), mit aufhebbarer Löschsperre höchstens gleich der Aufbewahrungsfrist (ADR-006 OP 2 (a), Regel 21). Bietet der gewählte Kandidat keine aufhebbare Löschsperre, gilt ADR-006 OP 2 (b): Speicher ohne Sperre, Zugang nur schreibend. Variante B: ADR-008.
7. **Anbieterwahl:** Kurzliste aus zwei Anbietern der Kategorie A, technischer Nachweis INFRA-02 gegen H1 bis H11, schriftliche Antworten auf F01 bis F14 (IP E-01, DA 7). Der Owner wählt unter den Kandidaten, die INFRA-02 bestehen; die Wahl wird mit dem Prüfbericht als Validierungsergebnis nachgetragen (README Regel 4, Entscheid Nr. 7).
8. **Ausweichoption B**, wenn kein Kandidat der Kategorie A INFRA-02 besteht und LEG-01 die Auslandsfragen für B positiv beurteilt.

Begründung: A kann die technischen Kriterien im Eigenbetrieb erfüllen, ohne verwaltete Dienste, deren Rollenmodell nach PG 4.1 nur mit Auflagen erfüllbar und ungetestet ist (PT-01, PT-02) und deren private Anbindung je Angebot verschieden ist (PG 4.3). A hält Datenbank, Backups und Schlüssel unter eigener Kontrolle und lässt einen Wechsel des Hosters offen (H10). Die Vorbehalte bei A (F01, H2, GPU-Kontingent) klären INFRA-02 und LEG-01 vor der Anbieterwahl. B verschiebt Aufwand vom Team zum Anbieter, bindet aber Datenbank und KMS an den Anbieter (H10) und lässt H2 für US-Konzern und weltweiten Support als Rechtsfrage offen. C allein deckt kleine Kunden nicht ab.

### Empfehlung Provider-Verträge (Entscheid des Inhabers ausstehend)

1. **Pilot: Option 1 (BYOK).** Sie setzt den heutigen Stand (AB-6) fort, lässt Vertrag und Anbieter-Einstellungen beim Verantwortlichen und schafft keine Unterauftragskette, bevor LEG-01 die Verträge geprüft hat.
2. **Option 2 erst nach LEG-01** und mit einem neuen ADR, der Teil 2 dieses ADR ersetzt (README Regel 4): Weitergabe von Unterauftragsänderungen innert 15 bzw. 30 Tagen (JP-03), Meldefristen gegenüber Kunden, Projekt- bzw. Workspace-Trennung je Kunde.
3. In beiden Optionen bleibt jede Route deaktiviert, bis PF-01 bis PF-16 erfüllt sind (PRV-210, TM G-13).

### Freigabe von Regionen und Anbietern (ADR-018 OP-18-02, AMB-39)

Dieser ADR empfiehlt für [ADR-018](ADR-018-mehranbieter-routing.md) OP-18-02 die Option (c), getrennt nach Schlüsselart, und schlägt für AMB-39 ([anforderungskatalog-teil-b.md](../requirements/anforderungskatalog-teil-b.md)) die freigebende Instanz und die zulässige Hosting-Region vor.

| Gegenstand | Freigabe bzw. Eintrag | Zulässig | Bezug |
|---|---|---|---|
| Hosting der Variante A: Nutzdaten, Backups, Exportspeicher, Secrets, Monitoring | Owner LeLu KLG; eine Abweichung braucht seine dokumentierte Freigabe | Schweiz (H1) | AMB-39, OPS-001, OPS-073 |
| Anbieterroute mit Plattformschlüssel (Vertrag LeLu, Option 2) | Anbieter und Region: Owner LeLu KLG (ADR-018, Vermerk zur Reichweite); `approved_at`: Privacy Owner und Security Engineer (PF-15); `region_claim`: LeLu nach der Prüfung nach §09 (PF-04) | Regionen des Mandanten nach R-18-15 | OP-18-02 (a) |
| Anbieterroute mit Kundenschlüssel (BYOK, Option 1) | Anbieter und Region: Tenant owner des Kunden (ADR-018, Vermerk zur Reichweite); `approved_at`: Privacy Owner und Security Engineer, zusätzlich Tenant owner (PF-15); `region_claim`: auf Nachweis des Kunden (R-18-09) | Regionen des Mandanten nach R-18-15 | OP-18-02 (b) |

### Konsequenzen für die Architektur

| Regel | Inhalt | Bezug |
|---|---|---|
| ARC-04-01 | Anbieter, Verträge und Hoster wirken nur über Konfiguration: `provider_configs` (Endpunkt aus dem Betreiberkatalog, `region_claim`, `approved_at`, Vertragspartei nach PF-01), `model_routes` und die Allowlist des Egress-Proxys (Egress-Klasse E1, ein Eintrag je Host). Ein Wechsel der Vertragspartei setzt die Freigabe zurück. Die Module ändern sich nicht. | ADR-001; [ADR-018](ADR-018-mehranbieter-routing.md); PRV-210 |
| ARC-04-02 | Kein Hoster-SDK und kein hosterspezifischer Code im Gateway; Hoster-Spezifika nur in IaC und Betreiberkonfiguration; KMS hinter `SecretPort`, Datenbank hinter dem Persistenz-Adapter. | ADR-001 Regel 1; ADR-007 |
| ARC-04-03 | Je Instanz eine Region- und Unterauftragsbearbeiterliste mit den Feldern aus DA 8: Hoster, verwaltete Dienste, Backup-Ziel, Exportspeicher (ADR-006), KMS, IdP, Alarmdienst und je Route der Anbieter mit dem Ort der Modellverarbeitung und der Vertragspartei. Bei BYOK erscheint der Anbieter als Empfänger des Kunden. | §08 «Release Gate»; DA 8 |
| ARC-04-04 | OpenAI: EU-Route nur über `eu.api.openai.com` mit Schlüssel aus einem EU-Projekt; kein Wechsel zum globalen Host. | `api-faktenblatt.md` E1 bis E3; [Q2] |
| ARC-04-05 | Anthropic: `inference_geo` setzt immer die Route, nie der Client. Nach R-18-13 ist nur `us` freigabefähig, solange die Prüfung nach §09 für `global` keine Region dokumentiert; jede Anthropic-Route ist damit eine Bekanntgabe in die USA. Im Workspace des Anbieters ist `allowed_inference_geos` auf die freigegebene Geo beschränkt (Nachweis nach PF-04, bei BYOK durch den Kunden). | ADR-018 R-18-13, R-18-14; [Q10] |
| ARC-04-06 | Hoster-Dienste im Anfragepfad (KMS, gegebenenfalls Datenbank) erhalten eigene Einträge der Egress-Klasse E4, getrennt von E1 und E2. | IP 3.5 |

## Validierung

| Nachweis | Abnahmekriterium | Zuständig (Rolle) | Ticket | Ergebnis |
|---|---|---|---|---|
| Technischer Nachweis bei zwei Kandidaten | H1 bis H11 je Kandidat mit Quelle bewertet; GPU-Freischaltung, private Netze, Egress nur über den Proxy und Objektspeicher am zweiten Standort praktisch geprüft, beim Objektspeicher inklusive aufhebbarer Löschsperre und nur schreibendem Zugang (ADR-006 OP 2, Regeln 15 und 16) | DevOps/Platform Engineer | INFRA-02 | offen |
| Schriftliche Antworten der Hoster | F01 bis F14 beantwortet; kein Eintrag mit Belegart «—» oder «U» bei Standort und Zugriffsländern (DA 8, Regel 1) | Privacy Engineer | INFRA-02, LEG-01 | offen |
| PostgreSQL nach ADR-005 | Rollen-Bootstrap ohne Superuser-Laufzeitrolle; `log_parameter_max_length` und `log_parameter_max_length_on_error` wirksam auf 0 (`DBI-CAT-14`); bei verwaltetem Dienst zusätzlich PT-01 bis PT-08 und PT-10 | Datenbank-Architekt | OPS-01, DB-01 | offen |
| KMS-Kriterien | E3 (a) bis (h) je Kandidat mit Quelle belegt | DevOps/Platform Engineer (Review Security Engineer), wie ADR-007 | INFRA-02 | offen |
| Netz und Egress | Nachweise aus IP 5.4 beim gewählten Hoster: Inferenz ohne Verbindung nach aussen (TCP und DNS), nur der Egress-Proxy erreicht freigegebene Hosts, nicht gelistete Hosts werden abgelehnt und alarmiert (T07, T19); `control` ohne Egress (ARCH-09); Datenbank ohne öffentlichen Endpunkt (H3) | Security Engineer | ARCH-09, OPS-01 | offen |
| Restore | PITR in eine neue Instanz mit Lösch- und Widerrufsabgleich (RISK-SEC-25, T-SEC-26), RTO gemessen ≤ 4 h (T12, PT-06); bei ADR-002 Option A zusätzlich Restore des IdP mit Abgleich nach RISK-SEC-25 | DevOps/Platform Engineer | OPS-01, IAM-04 | offen |
| Vertragskonstellation und Anbieter | externe rechtliche Prüfung von Option 1 bzw. 2 und der Prüfpunkte je Anbieter abgeschlossen | Privacy Engineer | LEG-01 | offen |
| Route je Anbieter | PF-01 bis PF-16 erfüllt; Verbindungstest mit synthetischem Text; bei Anthropic `usage.inference_geo` gleich `region_claim` (T07-R09) | Security Engineer, Privacy Engineer | ROUTE-02, LEG-01 | offen |

Neubeurteilung, wenn: kein Kandidat der Kategorie A INFRA-02 besteht; LEG-01 die Auslandsfragen für B anders beurteilt als hier angenommen; ein Anbieter DPA, Regionen oder Aufbewahrung ändert, insbesondere wenn Anthropic eine EU- oder Schweizer Option anbietet; der Lasttest mehr Inferenz-VMs verlangt, als der Hoster bereitstellen kann; die Messung im Pilot zeigt, dass Ausfälle des IdP das Monatsziel gefährden (Entscheid Nr. 8).

## Konsequenzen

**Positiv:** Datenbank, Backups und Schlüssel liegen unter eigener Kontrolle in der Schweiz. Ein Artefakt trägt SaaS und Variante B. Wechsel von Hoster, Anbieter oder Vertragsmodell ändern Konfiguration und IaC, keinen Code. Die Region- und Unterauftragsbearbeiterliste entsteht je Instanz aus derselben Konfiguration, die das Gateway durchsetzt.

**Negativ und Restrisiken:**

- Selbstbetrieb von PostgreSQL, gegebenenfalls KMS und IdP bindet Betriebszeit des kleinen Teams (IP 16).
- Eine einzige Inferenz-VM ist ein Einzelglied; 99.5 % sind im Pilot eine Messgrösse, keine Zusage (IP E-06, E-11).
- Bei ADR-002 Option A ist nach der Empfehlung zu Entscheid Nr. 8 auch der IdP im Pilot ein Einzelglied: Sein Ausfall verhindert neue Anmeldungen für alle Mandanten der Instanz (RISK-SEC-06). Ein Restore des IdP ohne Abgleich nach RISK-SEC-25 kann widerrufene Zugänge wieder wirksam machen.
- Ohne aufhebbare Löschsperre beim gewählten Hoster bleiben bereits exportierte Audit-Fenster nur durch die getrennte Verwaltung des Speichers belastbar (ADR-006, OP 2 (b)).
- Bei BYOK kann LeLu Aufbewahrung, Zero-Retention und Region im Konto des Kunden nicht prüfen; die Freigabe stützt sich auf Nachweise des Kunden (RISK-PRV-06, RISK-PRV-07). Eine technische Gegenprobe gibt es nur bei Anthropic über `usage.inference_geo`.
- Anthropic dokumentiert keine Verarbeitung in der EU oder der Schweiz [Q10]; jede Anthropic-Route ist eine Bekanntgabe in die USA.
- Zero-Retention setzt bei beiden Anbietern eine Genehmigung voraus [Q1][Q9]; ohne sie gilt die Standardaufbewahrung von bis zu 30 Tagen, bei Markierung länger.
- Die Allowlist unterscheidet keine Konten am selben Host (TM RISK-SEC-27).

**Folgearbeiten:** IaC-Module für Topologie T-2 beim gewählten Hoster; Runbooks «Ersatz-GPU-Host», «Restore», «KEK-Rewrap»; Feld Vertragspartei in `provider_configs` (Antrag an Track data, DD GAP-PRV-02); Endpunktkatalog mit den Hosts aus ARC-04-04 und ARC-04-05; Vorlage der Region- und Unterauftragsbearbeiterliste (DA OP-04); Exportspeicher nach Empfehlung Hosting Nr. 6 mit dem Exportadapter (ADR-006, AUD-03); Bereinigung W-2 und W-3.

**Auswirkungen auf Sicherheit und Datenschutz:** keine neuen Datenflüsse ausser jenen aus IP 3.4. Festgelegt werden die Vertrauensgrenzen zum Hoster (Unterauftragsbearbeiter mit möglichem Zugriff auf Rohtext im Speicher, DD 3.4 Feststellung a) und zum Anbieter je Vertragspartei. Inhalte verlassen die Betreiberumgebung nur transformiert über DF-05; was der Anbieter speichert, regeln Vertrag und Freigabe, nicht die Technik (DD 3.4 Feststellung d).

### Benannte Widersprüche

| Nr. | Dokument und Aussage | Widerspruch | Behandlung |
|---|---|---|---|
| W-1 | IP E-01: Optionen Schweizer IaaS, dedizierte GPU-Server, Colocation, Hyperscaler | dieser ADR fasst die ersten drei als Kategorie A zusammen | Zuordnung in Option A; inhaltlich gleiche Empfehlung (Kurzliste aus zwei Anbietern) |
| W-2 | `anthropic/adapter-spezifikation.md` R11: ohne Angabe und ohne Workspace-Standard Fehler 400 `inference_geo_required` | [Q10] nennt `global` als Standard | ARC-04-05: die Route setzt den Wert immer; der Vertragstest klärt das Verhalten; Integrator gleicht R11 an |
| W-3 | `openai/api-faktenblatt.md`, `openai/adapter-spezifikation.md` und `anthropic/adapter-spezifikation.md` verweisen für Aufbewahrung, Training und Regionen auf `datenschutz-faktenblatt.md` im jeweiligen Verzeichnis | die Datei liegt in beiden Verzeichnissen nicht vor | die Prüfpunkttabelle oben ist der Zwischenstand; Integrator legt die Faktenblätter an oder passt die Verweise an |

## Quellen

Abrufdatum der Quellen Q1 bis Q12: 16.12.2026.

1. [Q1] OpenAI, «Data controls in the OpenAI platform» (Training, Logs der Missbrauchsüberwachung, Zero Data Retention nur mit Genehmigung, `store`): https://developers.openai.com/api/docs/guides/your-data
2. [Q2] OpenAI, «Data residency» (Regionen und Hosts, Europa inklusive Schweiz, Zugang über den Vertrieb, `store=true` bei Chat Completions ausserhalb der USA, «system data»): https://developers.openai.com/api/docs/guides/data-residency
3. [Q3] OpenAI, Business Terms, wirksam 01.01.2026 (Ziff. 4.2, 5.3, 17): https://openai.com/policies/business-terms/
4. [Q4] OpenAI, Data Processing Addendum, wirksam 01.01.2026, aktualisiert 01.12.2025 (Ziff. 2.7, 2.9, 2.11, 4.1): https://openai.com/policies/data-processing-addendum/
5. [Q5] OpenAI, Sub-processor List, Stand 15.12.2026: https://openai.com/policies/sub-processor-list/
6. [Q6] Anthropic, Commercial Terms of Service, wirksam 17.06.2025 (Vertragspartei, Trainingsverbot, Einbezug des DPA): https://www.anthropic.com/legal/commercial-terms
7. [Q7] Anthropic, Data Processing Addendum, wirksam 24.02.2025 (Ziff. C.3, G.1, H.1, I.1, Schedule 3 Abschnitt C): https://www.anthropic.com/legal/data-processing-addendum
8. [Q8] Anthropic Privacy Center, «How long do you store my organization's data?», aktualisiert 01.07.2026: https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data
9. [Q9] Anthropic, «API and data retention» (Zero Data Retention, Funktionsliste, Aufbewahrung unabhängig von der Vereinbarung): https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
10. [Q10] Anthropic, «Data residency» (`inference_geo`, Workspace-Geo, Einschränkungen je Workspace mit `allowed_inference_geos`): https://platform.claude.com/docs/en/manage-claude/data-residency
11. [Q11] Anthropic Trust Center, Subprocessors: https://trust.anthropic.com/subprocessors
12. [Q12] 18 U.S.C. § 2713 (Cornell LII): https://www.law.cornell.edu/uscode/text/18/2713
13. Übernommen, nicht erneut geprüft: Anbieterangaben der Hoster aus IP 7, DA und PG (Abruf dort 14. bzw. 15.12.2026); DSG Art. 9, Art. 16 f., Art. 24, DSV Art. 7 und Anhang 1 aus DD Abschnitte 2 und 4 (Fedlex war am 16.12.2026 ohne JavaScript nicht lesbar); AWS KMS Encryption Context aus ADR-007 [Q2]; Löschsperre von Amazon S3 (Modi «governance» und «compliance») aus ADR-006 Quelle 6 (Abruf dort 14.12.2026).
14. UNVERIFIZIERT (Modellwissen): Zertifizierung von OpenAI und Anthropic unter dem Swiss-U.S. Data Privacy Framework (Liste auf dataprivacyframework.gov am 16.12.2026 nicht lesbar); Steuerung des ausgehenden Verkehrs in den Netzen der Hyperscaler. Nicht geprüft und daher Teil der Validierung: Einstellbarkeit von `log_parameter_max_length` bei verwalteten Datenbankdiensten (Dateninventar DI-82).
15. Interne Grundlagen: IP, DA, PG, DD, TM (Kontext Nr. 4); `docs/backlog/release-plan.md`, `docs/backlog/backlog.json`; `docs/providers/openai/api-faktenblatt.md`; `docs/providers/anthropic/adapter-spezifikation.md`; ADR-001 bis ADR-003, ADR-005 bis ADR-008, ADR-011, ADR-018, ADR-023; `docs/requirements/anforderungskatalog-teil-b.md` (AMB-39, OPS-001, OPS-073).

## Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Entscheid | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Hosting-Kategorie | (a) A Schweizer Anbieter; (b) B Hyperscaler-Region Schweiz; (c) C nur Variante B; (d) D Kombination | (d) mit einer LeLu-Instanz der Kategorie A; Variante B nach T15 und RG-11/RG-12 (ADR-008 OP 1); B als Ausweichoption |
| 2 | Datenbankbetrieb im Pilot (IP E-04) | (a) selbst betrieben im privaten Netz; (b) verwalteter Dienst | (a); (b) nach bestandenen PT-01 bis PT-08 und nachgewiesenem privatem Zugriff |
| 3 | KMS bzw. Secret Store (mit ADR-007 OP 1) | (a) KMS des Hosters; (b) Secret Manager eines Hyperscalers; (c) OpenBao Transit selbst betrieben | (a), wenn E3 (a) bis (h) belegt sind; sonst (c) |
| 4 | Vertragspartei der externen Anbieter | (a) Option 1, Kunde (BYOK); (b) Option 2, LeLu; (c) beides je Mandant | (a) im Pilot; (b) nach LEG-01 mit einem neuen ADR, der Teil 2 ersetzt; (c) nicht im Pilot, weil die Nachweise doppelt zu führen wären |
| 5 | Region der Anthropic-Routen | (a) nur `inference_geo` `us`; (b) `global` zulassen; (c) keine Anthropic-Route bis zu einer EU- oder Schweizer Option | (a), vorbehaltlich LEG-01; (b) nur, wenn die Prüfung nach §09 eine Region dokumentiert (R-18-13) |
| 6 | Zero-Retention als Bedingung einer Route | (a) Pflicht für jede externe Route; (b) keine Pflicht, dokumentierte Aufbewahrung je Route sichtbar | (b) für den Pilot mit Anwendungsfällen geringen Risikos (PILOT-01); LEG-01 entscheidet, ob (a) für bestimmte Datenklassen gilt |
| 7 | Zeitpunkt der Anbieterwahl | (a) nach INFRA-02, spätestens zu G-R2; (b) sofort auf Basis von IP 7 | (a), entspricht `release-plan.md` OP-04. Die Entscheide Nr. 1 bis 6, 8 und 9 und dieser Zeitpunkt sind für G-R0 nötig (`release-plan.md` 5.2); die Anbieterwahl wird als Validierungsergebnis von INFRA-02 nachgetragen (README Regel 4, wie ADR-003 Stufe 2). README OP 2 («Entscheid vor Beginn der Implementierung») gilt damit zweistufig: Kategorie bis G-R0, Anbieter vor OPS-01 |
| 8 | Verfügbarkeit des IdP im Pilot (ADR-002 Option A) | (a) eine Instanz ohne Hochverfügbarkeit, Ersatz aus IaC und Restore innert RTO, Verfügbarkeit als Teil der Kette gemessen; (b) hochverfügbarer Betrieb ab Pilot (mindestens zwei Instanzen, Datenbank des IdP ohne Einzelglied) | (a) für den Pilot, analog IP E-06 und E-11; (b) vor einer vertraglichen Verfügbarkeitszusage an Kunden oder wenn die Messung im Pilot zeigt, dass Ausfälle des IdP das Monatsziel gefährden |
| 9 | Exportspeicher der Audit-Exporte in Variante A (ADR-006 OP 2) | (a) Objektspeicher des Hosters am zweiten Schweizer Standort mit aufhebbarer Löschsperre höchstens gleich der Frist; (b) Speicher ohne Sperre, Zugang nur schreibend | (a); (b), wenn der gewählte Kandidat keine aufhebbare Löschsperre bietet (Prüfung in INFRA-02) |

## Auswirkungen auf das Backlog

Ticketnummern ohne Eintrag in `backlog.json` sind Vorschläge; der Integrator vergibt sie endgültig.

| Ticket | Inhalt | Abhängigkeit | Fertig, wenn |
|---|---|---|---|
| ARCH-01 | Entscheid des Inhabers zu den offenen Punkten 1 bis 9 eintragen, Index nachführen; nach INFRA-02 die Anbieterwahl als Validierungsergebnis nachtragen | dieser ADR | Status «Angenommen» mit Datum; Anbieterwahl mit Prüfbericht eingetragen |
| INFRA-02 (IP 20) | Technischer Nachweis bei zwei Kandidaten der gewählten Kategorie, Fragenkatalog F01 bis F14 | Entscheid Nr. 1 | Prüfbericht mit H1 bis H11 und Quellen, inklusive Löschsperre und Zugang des Objektspeichers (ADR-006 OP 2) |
| LEG-01 | Prüfung der Vertragskonstellation, der Prüfpunkte je Anbieter und der AVV der Hoster; Region- und Unterauftragsbearbeiterliste | Entscheid Nr. 4; läuft ab R0 | externe Prüfung abgeschlossen, Freigaben dokumentiert |
| OPS-01 | Staging und Produktion aus IaC beim gewählten Hoster, Backup an zweiten Standort, Restore-Protokoll, Validierung «Hosting» aus ADR-005 | INFRA-02, DB-01 | T12 nachgewiesen |
| IAM-04 (ADR-002) | IdP-Einrichtung als Code in derselben Hosting-Umgebung, inklusive Backup und Restore des IdP; Betrieb nach Entscheid Nr. 8 | Entscheide Nr. 1 und 8, ADR-002 | Brokering-Negativtests grün; Restore des IdP geübt, mit Abgleich nach RISK-SEC-25 (Widerrufe und Sperren seit dem Backup-Zeitpunkt nachgezogen, Sessions rotiert) |
| AUD-03 (ADR-006, Vorschlag) | Exportadapter, Retention-Identität und Löschsperre gegen den Exportspeicher nach Entscheid Nr. 9 | Entscheid Nr. 9, INFRA-02, OPS-01 | SEC-049 und T12 nachgewiesen (ADR-006) |
| ROUTE-01, ROUTE-02 | `SecretPort`-Backend nach Entscheid Nr. 3; Feld Vertragspartei; Endpunktkatalog nach ARC-04-04 und ARC-04-05; Regionsprüfung über `usage.inference_geo` | Entscheide Nr. 3 bis 5 | Vertragstests gegen Fake Provider grün, T07-R09 grün |
| DB-01 | Zielversion 17 oder 18 nach PT-11 (Kandidat ADR-021) | Entscheid Nr. 2 | `DBI-CAT` grün auf der Zielversion |
