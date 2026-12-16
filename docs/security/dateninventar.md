# Dateninventar

Version 0.1 (Entwurf Konzeptionsphase) · 14.12.2026 · Team Gateway AI — Datenbank-Architekt · Bezug: Master-Spezifikation v0.2

## 1. Zweck und Lesehilfe

Dieses Inventar listet alle Datenarten, die im System entstehen, durchlaufen oder gespeichert werden: flüchtige Inhalte im Arbeitsspeicher, persistente Metadaten, Geheimnisse, Sicherungen, Betriebsdaten und Daten im Browser. Es ist die Arbeitsgrundlage für die Canary-Tests (T08, T19), für Aufbewahrung und Löschung (Master v0.2 §05 Retention) und für die Datenschutzunterlagen (Master v0.2 §09). Feld- und Typdefinitionen stehen in `docs/architecture/datenmodell-und-mandantentrennung.md` (nachfolgend «Datenmodell»); die datenschutzrechtliche Einordnung liegt beim Track privacy (`docs/privacy/datenschutz-design.md`, Abschnitt 3.3). Abschnitt 8 ordnet dessen Einträge D1 bis D14 den hier verwendeten IDs zu.

**Nachtrag 15.12.2026:** Abschnitt 3.11 ergänzt die Datenarten des Demo-Schnitts D1 (Charter §13: ein Prozess, SQLite, lokaler Demo-Administrator). Die Abschnitte 3.1 bis 3.10 beschreiben das Zielbild (MVP mit PostgreSQL); für das Demo gelten sie, soweit 3.11 nichts anderes sagt.

Dieses Dokument ist ein technischer Entwurf und keine Rechtsberatung. Die Spalte «Kategorie/Personenbezug» ist eine technische Einschätzung, die juristisch zu prüfen ist.

**Stand der Angaben:** Die Zeilen zu PostgreSQL-Tabellen beruhen auf dem DDL-Entwurf des Datenmodells, der als Spike auf PostgreSQL 16.15 geladen und getestet wurde. Alle anderen Zeilen (Arbeitsspeicher, Logs, Browser, Sicherungen) beschreiben **Soll-Zustände**; es gibt noch keinen Applikationscode, an dem sie geprüft werden könnten. Fristen mit dem Vermerk «Startwert» stammen aus Master v0.2 §05 Retention; «nicht festgelegt» bedeutet, dass die Spezifikation keine Frist nennt.

**Kategorien:**

| Kürzel | Bedeutung |
|---|---|
| I | Inhaltsdaten: Prompts, Antworten und alles daraus Abgeleitete. Können Personendaten, auch besonders schützenswerte, und Geschäftsgeheimnisse enthalten |
| P | Personendaten mit direktem Bezug (z. B. OIDC-Subject, IP-Adresse) |
| PS | pseudonymisierte Personendaten (z. B. `actor_ref`); mit Zusatzwissen einer Person zuordenbar |
| O | Organisations- und Konfigurationsdaten des Mandanten; Freitextfelder können Personendaten aufnehmen |
| T | technische Daten ohne beabsichtigten Personenbezug |
| S | Geheimnis (Schlüssel, Token, Zugangsdaten) |

**Rollen in der Spalte «Zugriff»:** fachliche Rollen aus Master v0.2 §04 (Member, Tenant Owner, Policy Admin, Auditor, Service Account, Platform Operator) und die DB-Rollen des Datenmodells: DP = `gw_data_plane`, CP = `gw_control_plane`, AW = `gw_audit_writer`, AD = `gw_authn_definer` (nur innerhalb der `authn`-Funktionen), MT = `gw_maintenance`, PV = `gw_provisioner`. «Betrieb» meint Personen mit Host-, Cluster- oder Speicherzugriff. «–» bedeutet: kein Mensch und keine Rolle soll zugreifen können.

## 2. Datenfluss im Überblick

```mermaid
flowchart LR
  subgraph Kunde["Kunde"]
    B["Browser: Verlauf nur im RAM"]
    C["API-Client mit API-Key"]
  end
  subgraph GW["Gateway"]
    IN["Ingress: TLS, Zugriffslog ohne Body"]
    G["Gateway-Prozess: Rohtext, Spans, Zuordnung nur im RAM"]
    L["Lokaler Inferenzdienst: Rohtext nur im RAM"]
  end
  subgraph Persistenz["Persistenz"]
    DB[("PostgreSQL: nur Metadaten und Konfiguration")]
    Z[("Zähler: nur Zahlen")]
    K["Secret Store: Schlüssel"]
  end
  subgraph Neben["Getrennte Speicher"]
    BK[("Backups und WAL, 30 Tage")]
    EX[("Audit-Export, Journal")]
    OB["Logs, Metriken, Traces: Allowlist"]
  end
  P["Modell-Provider"]
  B -- "Rohprompt, Antwort" --> IN
  C -- "Rohprompt, Antwort" --> IN
  IN --> G
  G -- "Rohtext zur Klassifikation" --> L
  G -- "nur transformierter Text" --> P
  G -- "Audit- und Usage-Metadaten" --> DB
  G -- "Zählerstände" --> Z
  K -- "Provider-Key, Pepper, Actor-Schlüssel" --> G
  DB --> BK
  DB -- "Metadaten je Mandant" --> EX
  G -- "nur Allowlist-Felder" --> OB
```

Leitlinie: Inhaltsdaten (I) überqueren nie die Grenze zu einem persistenten Speicher. Was rechts von «Gateway» liegt, enthält ausschliesslich Metadaten, Konfiguration und Geheimnisse.

## 3. Inventar

### 3.1 Flüchtige Inhaltsdaten (Aufbewahrung 0 Tage)

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-01 | Rohprompt inklusive mitgesendetem Verlauf | I | Arbeitsspeicher des Gateway-Prozesses; TLS-Strecke Client → Ingress → Gateway | Prüfung und Transformation | 0 Tage, bis Request-Ende (Startwert §05) | – | kein Schreiben auf Datenträger; Swap und Core Dumps deaktiviert (Master v0.2 §02); kein Body-Logging an Ingress und App; Grössenlimit | Kein garantiertes Überschreiben des Arbeitsspeichers in Python (Master v0.2 §02); T08 |
| DI-02 | Normalisierte Analyseansicht und Offset-Zuordnung | I | Arbeitsspeicher | Detektion (Master v0.2 §03 Detektion) | bis Request-Ende | – | wie DI-01 | |
| DI-03 | Detektionsergebnis: Spans, Treffertexte, Kategorien, Konfidenzen | I | Arbeitsspeicher Gateway und lokaler Inferenzdienst | Entscheid, Transformation | bis Request-Ende | – | nur die Kategorienzählung verlässt den Request (DI-50); Treffertexte nie in Logs, Audit, Fehlern, Metriken | Die DB weist Textwerte in Zählfeldern ab (Datenmodell, Spike) |
| DI-04 | Platzhalter-Zuordnung (Platzhalter ↔ Originalwert) | I | Arbeitsspeicher | konsistente Pseudonymisierung innerhalb eines Requests | bis Request-Ende; «kein persistentes Mapping, keine Reidentifikation» (Master v0.2 §03) | – | nicht serialisieren, nicht cachen, nicht in den Zähler-Store | Reversible Zuordnungen sind erst P11 (Later) |
| DI-05 | Eingabe an den lokalen Inferenzdienst und dessen Rohausgabe | I | Arbeitsspeicher und Netzstrecke Gateway ↔ Inferenzdienst; Speicher der Inferenz-Laufzeit (auch GPU) | Klassifikation | bis Ende des Inferenzaufrufs | – | Dienst ohne Egress, ohne Prompt-/Antwort-Logs; Laufzeit-interne Caches prüfen; T19 | Details: `docs/architecture/lokale-ki-architektur.md` |
| DI-06 | Transformierter Prompt (Egress-Inhalt) | I, pseudonymisiert oder geschwärzt; kann personenbezogen bleiben (Master v0.2 §02) | Arbeitsspeicher; TLS-Strecke zum Provider | Modellanfrage | Gateway: 0 Tage; beim Provider siehe DI-100 | – | Egress-Recheck, Routenfreigabe, zulässige Datenklassen je Route | |
| DI-07 | Rohe Providerantwort | I | Arbeitsspeicher (gepuffert, `stream: false`) | Output-Filter | bis Request-Ende | – | wie DI-01; Fehlertexte des Providers nicht loggen | |
| DI-08 | Gefilterte Antwort | I | Arbeitsspeicher; TLS-Strecke zum Client | Auslieferung | 0 Tage | anfragende Person bzw. Service Account | `Cache-Control: no-store`; kein Server-Speicher | Wird erst nach dem Audit-Abschluss ausgeliefert (Master v0.2 §02) |
| DI-09 | Eingaben für Vorschau und Policy-Simulation | I | Arbeitsspeicher | Policy-Test | 0 Tage | eingebende Person | gleiche Regeln wie DI-01 | Ob Testfälle gespeichert werden dürfen, ist offen (Abschnitt 9, Nr. 4); Empfehlung: nur synthetische Beispiele |
| DI-10 | Fehler- und Ausnahmeobjekte mit Inhaltsbezug | I (potenziell) | Arbeitsspeicher; Risiko: Stacktrace, Validierungsfehler, Crash-Bericht | Fehlerbehandlung | 0 Tage | – | Fehlervertrag ohne Eingabewerte; Ausnahmebehandlung ohne Ausgabe von Nutzdaten; kein externer Crash-Reporting-Dienst (Master v0.2 §07) | T08 «crash path» |
| DI-11 | Serverseitige Systemvorlage | O (Text der Plattform) | Repository und Image (Vorschlag) | Rahmen der Modellanfrage (Master v0.2 §06) | versioniert mit dem Release | Platform Operator | Review; keine Mandantentexte | Speicherort in der Spec offen (GAP-DATA-16) |

### 3.2 Identität und Zugang

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-20 | `identities`: OIDC-Issuer und Subject | P | PostgreSQL | Anmeldung einer Membership zuordnen | bis keine Membership mehr besteht (Bereinigungsjob), spätestens Offboarding | AD; kein Recht für DP und CP | RLS mit FORCE, nur `authn`-Funktionen; keine E-Mail, kein Name | |
| DI-21 | `memberships`, `membership_roles` | P über die Verknüpfung zur Identität | PostgreSQL | Autorisierung | bis zum Entfernen (danach Grabstein ohne Identitätsbezug), spätestens Offboarding | Tenant Owner; DP und CP lesend | RLS, zusammengesetzte Fremdschlüssel | Anzeigedaten (Name, E-Mail) sind nicht modelliert; Entscheid offen (Datenmodell, Abschnitt 16 Nr. 2) |
| DI-22 | `invitations`: Token-Digest, Rollen, Ablauf, Einlösung | T, O | PostgreSQL | Beitritt zu einem Mandanten | Zeile bis Offboarding; frühere Bereinigung nach Ablauf nicht festgelegt (GAP-DATA-22) | Tenant Owner (ohne Digest); AD | HMAC-Digest, einmalige Einlösung, keine E-Mail-Adresse | Der Versand der Einladung geschieht ausserhalb des Systems |
| DI-23 | Einladungs-Token im Klartext | S | einmalig in der API-Antwort | Beitritt | nie gespeichert | erstellende Person | TLS, kurze Gültigkeit, `no-store` | |
| DI-24 | `web_sessions`: Session-Digest, Identität, gewählter Mandant, MFA-Merkmal, Zeitpunkte | P | PostgreSQL (nur falls ADR-009 serverseitige Sessions in PostgreSQL wählt) | Web-Anmeldung | Idle- und Absolut-Timeout, danach Bereinigung; Werte nicht festgelegt | AD | Digest statt Session-ID; keine IdP-Tokens, keine IP-Adresse, kein User-Agent | Nach einem Restore alle Sessions verwerfen |
| DI-25 | Session-Cookie (opaker Zufallswert) | S | Browser, HttpOnly-Cookie | Sitzung | bis Logout oder Timeout | Browser der angemeldeten Person | `HttpOnly`, `Secure`, `SameSite`; kein Zugriff aus JavaScript | Details: Track ux, ADR-009 |
| DI-26 | OIDC-Tokens und Claims des IdP | P, S | Arbeitsspeicher des Gateways während des Logins | Authentisierung | nicht persistieren (Vorschlag) | – | nur Issuer, Subject und MFA-Merkmal übernehmen; Name und E-Mail weder speichern noch loggen | Falls Refresh-Tokens nötig werden: eigener Entscheid in ADR-009 |
| DI-27 | `teams`, `team_members` | O; P über die Membership | PostgreSQL | Gruppierung, Modellfreigaben | bis Löschung bzw. Offboarding | Tenant Owner | RLS | Teamnamen sind Freitext (RISK-DATA-08) |
| DI-28 | `service_accounts`: Name, Scopes, Team | O | PostgreSQL | Maschinenzugang | Soft-Delete; Zeile bis Offboarding | Tenant Owner | RLS | Name ist Freitext |
| DI-29 | `api_keys`: Prefix, HMAC-Digest, Pepper-Version, Ablauf, Widerruf, `last_used_on` | T | PostgreSQL | Authentisierung | Zeile bis Offboarding; frühere Bereinigung nach Ablauf nicht festgelegt (GAP-DATA-22) | CP ohne Digest; AD für den Lookup; MT nur IDs | Digest für CP und MT nicht lesbar (Spike); Nutzung nur tagesgenau vermerkt | |
| DI-30 | API-Key im Klartext | S | einmalig in der API-Antwort; danach in Systemen des Kunden | Authentisierung | nie gespeichert | erstellende Person | einmalige Anzeige, `no-store`; `Authorization`-Header nie loggen | siehe DI-102 |

### 3.3 Konfiguration

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-35 | `tenants`: Slug, Anzeigename, Status, Fristen, Legal Hold | O | PostgreSQL | Mandantenverwaltung | nach Offboarding bleibt ein Grabstein ohne Namen | Platform Operator (PV); Tenant Owner (Anzeigename); MT ohne Anzeigename | RLS mit FORCE; Slug wird bei Löschung neutralisiert | Die Existenz eines Mandanten ist vertraulich |
| DI-36 | `provider_configs`: Name, `secret_ref`, `endpoint_ref`, `region_claim`, `evidence_ref`, Freigabe | O | PostgreSQL | Routing zu freigegebenen Providern | bis Offboarding | Tenant Owner, Platform Operator | nur Referenzen, kein Geheimnis | |
| DI-37 | `model_routes`, `route_grants`: Alias, Modell-ID, zulässige Datenklassen, Preisfelder, Freigaben | O | PostgreSQL | Routing, Kostenschätzung | bis Offboarding | Tenant Owner; DP lesend | RLS | Preisfelder sind Vertragsinformation des Mandanten |
| DI-38 | `policies`: kanonische Definition, Digest, Autor | O; kann P oder I enthalten, wenn mandantenspezifische Wörterbücher oder Muster Namen oder Projektbezeichnungen tragen | PostgreSQL | Entscheidgrundlage | unveränderliche Versionen, bis Offboarding | Policy Admin, Auditor (lesend); DP lesend | Unveränderlichkeit, Digest; Hinweis in der Oberfläche, keine Personendaten in Wörterbüchern zu führen | Sensibelste Konfiguration; GAP-DATA-16; im Track privacy RISK-PRV-12 |
| DI-39 | `policy_activations`: Antragsteller, Freigeber, Zeitpunkte | O; P über die Membership-IDs | PostgreSQL | Nachweis Vier-Augen-Prinzip | bis Offboarding | Policy Admin, Auditor | RLS, Trigger | |
| DI-40 | `tenant_actor_keys`: Schlüsselversion und Secret-Referenz | T | PostgreSQL | Pseudonymisierung des Akteurs | bis Vernichtung der Version bzw. Offboarding | MT, PV | kein Schlüsselmaterial in der DB | |
| DI-41 | Limit- und Quota-Konfiguration | O | nicht festgelegt (GAP-DATA-10) | Rate-, Token- und Budgetlimits | nicht festgelegt | nicht festgelegt | – | Hängt an ADR-012 |
| DI-42 | Register freigegebener Provider-Endpunkte | O | Deployment-Konfiguration (Vorschlag) | Egress-Allowlist | versioniert | Platform Operator | Review | GAP-DATA-15 |

### 3.4 Audit und Nutzung

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-50 | `request_events`: Zeit, `actor_ref`, Policy, Route, Entscheid, Status, Kategorienzählung, Latenz, Tokens, Kostenschätzung | PS; Verhaltens- und Inhaltsindizien | PostgreSQL, Monatspartitionen | Nachvollziehbarkeit, Incident Response | 90 Tage (Startwert), je Mandant einstellbar; Legal Hold | Auditor über CP; AW nur anfügend; MT für Retention | append-only, Spaltenrechte, JSON-Allowlist; keine Treffertexte, Prompt-Hashes, Header, IP-Adressen | Als potenziell personenbezogen zu behandeln (CMP-014); in kleinen Mandanten Rückschlüsse über Zeitmuster möglich (RISK-DATA-05) |
| DI-51 | `admin_events`: Akteur, Aktion, Ressource, Ergebnis, `safe_metadata` | PS, O | PostgreSQL, Monatspartitionen | Nachweis von Admin-Handlungen und Audit-Zugriffen | 90 Tage (Startwert) | Auditor, Tenant Owner über CP | wie DI-50; `safe_metadata` ohne Freitext (Spike) | |
| DI-52 | `platform_events`: Plattformhandlungen ohne Mandantenbezug | PS (Betreiber), O | PostgreSQL | Nachweis von Provisionierung, Legal Hold, Löschungen | nicht festgelegt (GAP-DATA-21) | Platform Operator (PV) | append-only | Überlebt das Offboarding als Löschnachweis (nur IDs) |
| DI-53 | `audit_checkpoints`: Fenster, Zeilenzahl, Digests | T | PostgreSQL; Kopie im Exportspeicher (DI-71) | Integritätsnachweis | wie Audit | Auditor; MT | Hash-Kette über Metadatenzeilen, nie über Inhalte | |
| DI-54 | `usage_daily`: Requests, Tokens, Kostenschätzung je Mandant, Tag, Route | O; bei sehr kleinen Mandanten personenbeziehbar | PostgreSQL | Berichte, Abrechnungsgrundlage, Wiederaufbau von Zählern | 12 Monate (Startwert) | Tenant Owner, Auditor; AW schreibend | kein Akteur, kein Team in der Aggregation | Rechnungsdaten liegen ausserhalb (DI-103) |
| DI-55 | `deletion_jobs`: Umfang, Status, Freigabe, Zeilenzahlen | O | PostgreSQL | Steuerung und Nachweis von Löschungen | bis zum Abschluss des Offboardings; Nachweis danach im Journal (DI-72) | PV, MT; Tenant Owner (Antrag) | RLS | |
| DI-56 | Audit- und Usage-Export für den Kunden (CSV oder JSON) | PS | Download beim Kunden; serverseitig nicht zwischenspeichern (Vorschlag) | Revision, Auskunft | Server: 0 Tage; beim Kunden in dessen Verantwortung | Auditor | Schutz vor CSV-Formel-Injection (Master v0.2 §07); jeder Export erzeugt ein `admin_event`; ohne `actor_ref` als Standard (Vorschlag Track privacy) | |

### 3.5 Geheimnisse und Schlüssel

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-60 | API-Schlüssel der Modell-Provider | S | Secret Store | Egress | bis Rotation bzw. Offboarding | Gateway-Prozess lesend; Tenant Owner nur schreibend (Master v0.2 §06) | KMS-gestützte Verschlüsselung (Master v0.2 §04); nie in DB, Logs, Images | |
| DI-61 | Pepper für API-Key-Digests (versioniert) | S | Secret Store | Digest-Berechnung | bis kein gültiger Schlüssel die Version mehr nutzt | Gateway-Prozess | Versionierung, Rotation | Verlust macht alle Schlüssel dieser Version unbrauchbar |
| DI-62 | Pepper für Session- und Einladungs-Digests | S | Secret Store | Digest-Berechnung | Rotation | Gateway-Prozess | wie DI-61 | |
| DI-63 | Schlüssel für `actor_ref` je Mandant (versioniert) | S | Secret Store | Pseudonymisierung | Rotation gemäss Entscheid; Vernichtung beim Offboarding | Gateway-Prozess | getrennt von der DB; ein DB-Dump allein genügt nicht zur Zuordnung | Ableitungsvariante offen (Datenmodell, Abschnitt 9) |
| DI-64 | Zugangsdaten der DB-Login-Rollen | S | Secret Store, Prozessumgebung | DB-Zugriff | Rotation | Deploy-Pipeline, Gateway-Prozess | je Rolle getrennt; kein Superuser, kein BYPASSRLS | |
| DI-65 | OIDC-Client-Secret, Schlüssel für CSRF-Schutz | S | Secret Store | Anmeldung, Sitzungsschutz | Rotation | Gateway-Prozess | | ADR-002, ADR-009 |
| DI-66 | Schlüssel der Backup-Verschlüsselung | S | KMS; zusätzliche Hinterlegung gemäss Track infra | Wiederherstellung | solange Backups existieren | Betrieb, Vier-Augen-Prinzip | getrennt vom Backup-Speicher | `docs/infrastructure/infrastrukturplanung.md`, Abschnitt 10 |
| DI-67 | Zugangsdaten für Exportspeicher und Journal | S | Secret Store | Audit-Export, Journal | Rotation | MT-Job | eigene Zugangsdaten, getrennt von der DB | |
| DI-68 | TLS-Schlüssel und Zertifikate | S | Ingress bzw. Secret Store | Transportverschlüsselung | Laufzeit des Zertifikats | Betrieb | | |
| DI-69 | Build-, Signatur- und Deployment-Schlüssel, CI-Secrets | S | CI-Plattform, Signaturdienst | Lieferkette | Rotation | Deploy-Pipeline | Secret-Scan, kurzlebige Zugangsdaten (Master v0.2 §04) | Track infra |

### 3.6 Sicherungen, Exporte, Journale

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-70 | Physische DB-Backups und WAL-Archiv | Kopie von DI-20 bis DI-55 | getrennter Backup-Speicher | Wiederherstellung | 30 Tage (Startwert §05) | Betrieb; Restore nur zu zweit (Track infra) | verschlüsselt; keine Kopie in tiefere Umgebungen | Enthält gelöschte Mandanten und widerrufene Schlüssel bis zu 30 Tage; nach Restore Abgleich über DI-72 |
| DI-71 | Audit-Export mit Manifesten | PS | getrennter Objektspeicher, je Mandant eigene Objekte | Integritätsanker ausserhalb der DB | wie Audit; Sperrfrist höchstens gleich der Aufbewahrungsfrist | MT-Job schreibend; Auditor prüfend | eigene Zugangsdaten; Batch-Hash-Kette | GAP-DATA-18 |
| DI-72 | Sperr- und Löschjournal: Zeitpunkt, Mandant, Objektart, Objekt-ID | T | Speicher ausserhalb der DB und ihrer Backups | Abgleich nach Restore; Löschnachweis | mindestens so lange wie die Backups (30 Tage); als Löschnachweis nicht festgelegt (GAP-DATA-21) | Betrieb, MT-Job | nur IDs, keine Inhalte; synchron geschrieben | GAP-DATA-08; im Track infra GAP-INF-03 |
| DI-73 | Snapshots von Volumes, VMs oder eines verwalteten DB-Dienstes | Kopie | Hoster | Wiederherstellung | höchstens 30 Tage sicherzustellen | Betrieb | verschlüsselt | Aufbewahrung ist planabhängig (Track infra) |
| DI-74 | Sicherungen des Secret Store | S | abhängig vom Secret Store | Wiederherstellung | nicht festgelegt | Betrieb | | Vernichtete Schlüssel können in Sicherungen weiterbestehen; Frist begrenzen |
| DI-75 | Logischer Dump (nur im Ausnahmefall) | Kopie | nicht vorgesehen | Migration, Analyse | – | eigene, eng verwahrte Rolle | scheitert ohne BYPASSRLS mit Fehler (Spike) | Nicht Teil des Standardbetriebs |

### 3.7 Logs, Metriken, Traces, Zähler

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-80 | Strukturierte Applikationslogs | T; PS, soweit `request_id` oder Mandant enthalten sind | Log-Speicher | Betrieb, Fehlersuche | nicht festgelegt (GAP-DATA-20) | Betrieb | Feld-Allowlist; kein Body, keine Header, keine Ausnahmetexte mit Nutzdaten; T08 | |
| DI-81 | Zugriffslogs von Ingress und Proxy: IP-Adresse, Zeit, Routen-Template, Status | P (IP-Adresse) | Ingress, Log-Speicher | Betrieb, Missbrauchsabwehr | nicht festgelegt (GAP-DATA-20; im Track privacy GAP-PRV-06) | Betrieb | kein Querystring, kein Body, kein `Authorization`-Header; keine Verknüpfung mit `actor_ref` | |
| DI-82 | PostgreSQL-Serverlog | T; kann ohne Gegenmassnahme Parameterwerte enthalten | DB-Host bzw. verwalteter Dienst | Betrieb | nicht festgelegt (GAP-DATA-20) | Betrieb | `log_parameter_max_length = 0`, `log_parameter_max_length_on_error = 0`, `log_error_verbosity = terse`, keine Statement-Protokollierung | Standardwert `-1` protokolliert Bind-Parameter vollständig [Q1]; bei verwaltetem Dienst Einstellbarkeit prüfen |
| DI-83 | Metriken | T | Metrikspeicher | Betrieb, Alarmierung | nicht festgelegt (GAP-DATA-20) | Betrieb | begrenzte Labels, keine Inhalte oder Namen (Master v0.2 §08) | Mandanten als Label nur nach Entscheid (Kardinalität, Vertraulichkeit) |
| DI-84 | Traces | T; Risiko: Attribute und Baggage mit Inhalten | Trace-Speicher | Fehlersuche | nicht festgelegt (GAP-DATA-20) | Betrieb | Metadaten-Allowlist (Master v0.2 §02); Auto-Instrumentierung ohne Body, Header, Querystring; DB-Instrumentierung ohne Parameter | T08 |
| DI-85 | Logs des lokalen Inferenzdienstes und der Modellverwaltung | T; Risiko: Prompt-Protokollierung der Laufzeit | Inferenz-Host | Betrieb | nicht festgelegt | Betrieb | Prompt- und Antwort-Protokollierung abgeschaltet und getestet | T19 |
| DI-86 | Core Dumps, Swap, Heap-Abbilder | I (potenziell) | Host | – | dürfen nicht entstehen | – | Swap und Core Dumps deaktiviert (Master v0.2 §02); keine Heap-Abbilder in Produktion | T08 «crash path» |
| DI-87 | Alarm- und Incident-Meldungen in Betriebswerkzeugen | T; Risiko: kopierte Inhalte | Werkzeuge ausserhalb des Systems | Alarmierung, Incident Response | gemäss Werkzeug | Betrieb | Alarmtexte nur aus Allowlist-Feldern; keine Kundeninhalte in Tickets («keine Rohtexte für Forensik», Master v0.2 §04) | |
| DI-88 | Zähler für Rate, Budget und Parallelität | T; Schlüssel enthalten Mandanten- und allenfalls Service-Account-ID | Zähler-Store (PostgreSQL-Adapter oder Redis-kompatibler Dienst, ADR-012) | Durchsetzung von Limits | Fensterdauer bzw. Budgetperiode | Gateway-Prozess | nur Zahlen, keine Inhalte, keine Sessions (Master v0.2 §02); bei einem Redis-kompatiblen Dienst Persistenz und Snapshots prüfen | Beim Offboarding Einträge des Mandanten entfernen; T08 nennt den Zähler-Store ausdrücklich |
| DI-89 | CI-Logs und Testartefakte | T | CI-Plattform | Entwicklung | gemäss CI-Plattform | Entwicklung | ausschliesslich synthetische Daten; Secret-Scan | |

### 3.8 Browser und Endgerät

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-90 | Chat-Verlauf, Eingabetext, lokale Vorschau | I | Arbeitsspeicher des Browser-Tabs | Bedienung des Webchats | bis Reload oder Schliessen des Tabs (Master v0.2 §07) | Person am Endgerät | kein localStorage, sessionStorage, IndexedDB, Cache Storage, kein Service Worker (Track ux) | Originale können auf dem Endgerät weiterbestehen (Zwischenablage, Autofill, Erweiterungen); ausserhalb der Kontrolle des Systems, Warnhinweis gemäss §07 |
| DI-91 | CSRF-Token | S (kurzlebig) | Arbeitsspeicher des Browser-Tabs | Schutz vor Cross-Site-Anfragen | Sitzung | – | nicht persistieren | Track ux |
| DI-92 | HTTP-Cache und Verlauf des Browsers, Zwischen-Proxies im Kundennetz | I (potenziell) | Endgerät, Kundennetz | – | dürfen keine Inhalte aufnehmen | – | `Cache-Control: no-store`; keine Inhalte in URLs oder Querystrings | Mit echten Requests zu testen (Master v0.2 §07) |
| DI-93 | Zustand der Admin-Oberfläche (Formulare, ungespeicherte Policy-Entwürfe) | O | Arbeitsspeicher des Browser-Tabs | Bedienung | bis Reload | Person am Endgerät | wie DI-90 | Gespeicherte Entwürfe wären nicht aktivierte Policy-Versionen (DI-38) |

### 3.9 Ausserhalb des Systems (im Datenfluss, aber nicht unter dessen Kontrolle)

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-100 | Transformierter Prompt, Antwort, Verbindungsdaten und allfällige Missbrauchsprotokolle beim Modell-Provider | I, pseudonymisiert; T | Provider | Modellbetrieb | gemäss Bedingungen des Providers (Master v0.2 §09 Provider-Prüfung) | Provider | Vertrags- und Regionsprüfung vor Routenfreigabe (`evidence_ref`) | Für jede Route einzeln zu dokumentieren |
| DI-101 | Benutzerkonto und Anmeldeprotokolle beim Identity Provider | P | IdP | Authentisierung | gemäss IdP | IdP, Kunde | | ADR-002 |
| DI-102 | API-Keys, eigene Protokolle und Originaltexte in Systemen des Kunden | I, S | Kunde | Betrieb der Kundenanwendung | in Verantwortung des Kunden | Kunde | Hinweis in der Dokumentation | |
| DI-103 | Rechnungsdaten | O; P (Kontaktpersonen) | Buchhaltung ausserhalb des Systems (Master v0.2 §05: «separat») | Abrechnung | nach gesetzlichen Pflichten, juristisch zu klären | Verantwortliche für Abrechnung | | Nicht Teil der Gateway-Datenbank |

### 3.10 Entwicklung und Test

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-110 | Testdaten, Fixtures, Canary-Werte | synthetisch | Repository, CI | Tests | mit dem Repository | Entwicklung | nur Domain `example.test`; Test-Geheimnisse offensichtlich unecht | |
| DI-111 | Evaluationskorpora für die Detektion | synthetisch (Vorschlag) | Repository oder Artefaktspeicher | Qualitätsmessung (T20) | versioniert | Entwicklung | keine Kundendaten ohne eigenen Entscheid | Track privacy, Track qa |

### 3.11 Demo-Schnitt D1 (zusätzlich oder abweichend vom Zielbild)

Im Demo gibt es nur synthetische Daten, einen Mandanten und keine DB-Rollen; «Demo-Prozess» meint den einen FastAPI-Prozess, «Vorführende» die Person mit Zugang zum Demo-Rechner. Tabellen und Spalten: Datenmodell, Abschnitt 13.

| ID | Datenelement | Kategorie/Personenbezug | Speicherort | Zweck | Aufbewahrung | Zugriff (Rollen) | Schutzmassnahme | Bemerkung |
|---|---|---|---|---|---|---|---|---|
| DI-120 | SQLite-Datei mit `-wal`- und `-shm`-Datei: Richtlinienversionen, Protokoll (`request_events`, `admin_events`), API-Key-Prefix und -Digest, Anbieter-Konfiguration ohne Schlüssel, Nutzungszahlen | T, O; `actor_ref` PS (bei synthetischen Akteuren ohne realen Personenbezug) | Datenträger des Demo-Rechners bzw. Container-Volume | Demo-Persistenz (D1-09) | bis zum Zurücksetzen des Demos (Datenmodell, Abschnitt 16, Nr. 17); keine Backups | Demo-Prozess; Vorführende über das Dateisystem | Datei 0600, Verzeichnis 0700; keine Inhaltsspalten; Trigger gegen Ändern und Löschen von Policies und Protokoll; Kategorienzählung per CHECK ohne Textwerte (Spike S12) | Kanarientest durchsucht Datei und `-wal`-Datei (D1-13); keine DB-seitige Mandantentrennung (GAP-DATA-24) |
| DI-121 | Passwort des Demo-Administrators | S | Konfiguration des Demo-Prozesses (Umgebungsvariable oder Datei) | Anmeldung an der Verwaltungsoberfläche | bis zur Änderung der Konfiguration | Vorführende | Vorschlag: nur ein scrypt-Hash in der Konfiguration (`hashlib.scrypt` der Standardbibliothek), kein Klartext; kein Standardpasswort im Repository; Anmeldeversuche begrenzt | Offener Punkt Nr. 7 |
| DI-122 | Session des Demo-Administrators und CSRF-Token | S (kurzlebig) | Arbeitsspeicher des Demo-Prozesses; Cookie im Browser (`HttpOnly`, `Secure` sofern TLS, `SameSite`) | Sitzung, CSRF-Schutz | bis Abmeldung, Timeout oder Neustart | Browser der Vorführenden | keine Session-Tabelle (Datenmodell, Abschnitt 16, Nr. 16); Cookie-Wert zufällig | Ohne TLS (lokale Vorführung) fehlt `Secure`; nur auf `localhost` betreiben |
| DI-123 | Pepper für API-Key-Digests, Schlüssel für `actor_ref`, Schlüssel für Session-Signatur (falls verwendet) | S | Konfiguration des Demo-Prozesses | Digest- und Pseudonymberechnung | bis zur Änderung; ein neuer Pepper macht alle Demo-Schlüssel ungültig | Demo-Prozess | nicht in SQLite, nicht im Repository, nicht im Image; beim ersten Start zufällig erzeugen und nur lokal ablegen (Vorschlag) | Ersatz für DI-61 bis DI-63 im Demo |
| DI-124 | Provider-Schlüssel des Kunden für OpenAI, Anthropic oder Google Gemini | S | gemäss Entscheid: Umgebungsvariable bzw. Konfigurationsdatei, zusätzlich optional nur im Arbeitsspeicher nach Eingabe in der Oberfläche (Datenmodell, Abschnitt 16, Nr. 15) | Aufruf echter Anbieter mit synthetischen Daten (Charter §13) | bis Neustart bzw. Änderung der Konfiguration | Demo-Prozess; Oberfläche nur schreibend und mit Statusanzeige | nie in SQLite (`secret_ref` nimmt nur den Namen eines Konfigurationseintrags auf, Spike S22), nie in Logs, Fehlern oder Antworten | Ersatz für DI-60 im Demo; GAP-DATA-25 |
| DI-125 | Ein- und Ausgabe des Demo-Anbieters (lokale Simulation ohne Netzwerk) | I (synthetisch) | Arbeitsspeicher | Vorführung ohne externen Anbieter | bis Request-Ende | – | wie DI-06 und DI-07; kein Netzwerkzugriff | Standardanbieter im Demo (Charter §13) |
| DI-126 | Ausgabe des Demo-Prozesses auf stdout/stderr und Container-Logs | T; Risiko: Ausnahmetexte mit Nutzdaten | Terminal bzw. Log-Treiber der Container-Laufzeit | Fehlersuche bei der Vorführung | gemäss Container-Laufzeit, nicht festgelegt | Vorführende | Feld-Allowlist wie DI-80; Zugriffslog ohne Querystring und Body; keine DB-Fehlertexte mit Nutzdaten | Kanarientest prüft auch diese Ausgabe (T08) |

## 4. Was nie gespeichert wird

Diese Liste ist die Prüfgrundlage für T08. Jeder Punkt gilt für Datenbank (im Demo auch die SQLite-Datei samt `-wal`-Datei), Zähler-Store, Logs, Metriken, Traces, Backups, Exporte, Fehlerpfade und Browser-Speicher.

- Rohprompt, Verlauf, rohe und gefilterte Antwort (DI-01, DI-07, DI-08)
- Treffertexte, Spans mit Inhalt, Platzhalter-Zuordnung (DI-03, DI-04)
- Hashes über Prompts, Antworten oder Treffer (Master v0.2 §04 Audit); das gilt auch für Idempotenz- oder Deduplikationsschlüssel, falls ein Track solche einführt
- API-Keys, Einladungs-Token und Session-IDs im Klartext (nur HMAC-Digests)
- Provider-Schlüssel, Pepper und Actor-Schlüssel ausserhalb des Secret Store
- HTTP-Header, Querystrings, IP-Adresse und User-Agent im Audit
- Name und E-Mail-Adresse von Mitgliedern (Stand dieses Entwurfs; Entscheid offen)
- Tokens des Identity Providers

## 5. Aufbewahrung und Löschpfade

| Datenklasse | Frist | Auslöser | Mechanismus | Nachweis |
|---|---|---|---|---|
| Inhalte (3.1) | 0 Tage | Request-Ende | keine Persistenz; Freigabe des Arbeitsspeichers | T08, T19 |
| Request- und Admin-Audit (DI-50, DI-51) | 90 Tage (Startwert), je Mandant | Fristablauf; kein Löschen unter Legal Hold | Retention-Job je Mandant im Tenant-Kontext; Frist und Legal Hold sind in der RLS-Policy durchgesetzt; leere Monatspartitionen werden entfernt | T05-26 bis T05-31 (Spike) |
| Nutzungsaggregate (DI-54) | 12 Monate (Startwert) | Fristablauf | wie Audit | T05-27 |
| Identität und Mitgliedschaft (DI-20, DI-21) | Dauer der Mitgliedschaft | Entfernen, Löschbegehren, Offboarding | Grabstein ohne Identitätsbezug, Bereinigung verwaister Identitäten; Entkopplung der Audit-Zeilen je nach Variante von `actor_ref` | Datenmodell, Abschnitt 9 |
| Sessions (DI-24) | Timeout | Ablauf, Logout, Widerruf | Bereinigungsjob (`authn.purge_expired_sessions`) | Spike |
| Konfiguration (3.3), Schlüsselzeilen (DI-22, DI-29) | Vertragsdauer | Offboarding | Löschauftrag in fester Reihenfolge; Konfiguration ist nur während eines laufenden Auftrags löschbar | T05-29, T05-30 (Spike) |
| Geheimnisse (3.5) | bis Rotation | Rotation, Widerruf, Offboarding | Vernichtung im Secret Store | T12 |
| Backups (DI-70, DI-73) | 30 Tage (Startwert) | Zeitablauf | Löschung durch Backup-Werkzeug; nach Restore Abgleich über das Journal | T12, T05-40 |
| Audit-Export (DI-71) | wie Audit | Fristablauf, Offboarding | Löschung je Mandant; Sperrfrist höchstens gleich der Frist | Integritätscheck |
| Logs, Metriken, Traces (3.7) | nicht festgelegt | Zeitablauf | Rotation im jeweiligen Speicher | GAP-DATA-20 |
| Zähler (DI-88) | Fenster bzw. Periode | Zeitablauf, Offboarding | Ablaufzeit bzw. gezieltes Entfernen | T11, T12 |

Eine Löschbestätigung für einen Mandanten ist erst vollständig, wenn auch die Backups abgelaufen sind (bis zu 30 Tage nach Abschluss des Löschauftrags, zuzüglich WAL-Aufbewahrung). Das gehört ausdrücklich in die Vertragsunterlagen.

## 6. Zuordnung zu Tests

| Test (Master v0.2 §10) | Geprüfte Einträge | Hinweis |
|---|---|---|
| T05 Mandantentrennung | DI-20 bis DI-55 | Negativfälle T05-01 bis T05-44 im Datenmodell, Abschnitt 12 |
| T08 Canary | DI-01 bis DI-10, DI-50 bis DI-56, DI-70, DI-80 bis DI-92; im Demo DI-120, DI-124, DI-126 | Canary-Werte je Kategorie in Prompt, Verlauf und Providerantwort; Suche in DB, Zähler-Store, Logs, Traces, Backup, Fehlerpfad, Browser-Speicher |
| T12 Restore, Mandantenlöschung, Schlüsselrotation | DI-60 bis DI-74 | Abgleich über DI-72 vor Freigabe des Dienstes |
| T14 Audit-Ausfall | DI-50 | kein Provideraufruf ohne geschriebenes Ereignis |
| T19 Canaries auf dem Inferenzpfad | DI-05, DI-85 | kein Egress, keine persistierten Rohtexte |

## 7. Lücken, die das Inventar sichtbar macht

| ID | Lücke | Spec-Stelle | Vorschlag |
|---|---|---|---|
| GAP-DATA-20 | Für Applikationslogs, Zugriffslogs mit IP-Adresse, PostgreSQL-Serverlog, Metriken und Traces nennt die Spezifikation keine Aufbewahrungsfrist und keinen Verantwortlichen | Master v0.2 §05 Retention, §08 Beobachtbarkeit | Fristen je Speicher festlegen (Abschnitt 9, Nr. 1); Zugriffslogs getrennt und kürzer als Applikationslogs |
| GAP-DATA-21 | Aufbewahrung von Plattformereignissen, Löschnachweisen und Journal nach abgeschlossenem Offboarding ist offen: Der Nachweis soll die Löschung überdauern, darf aber selbst nur IDs enthalten | Master v0.2 §05 Retention, §09 | Nachweis auf IDs, Zeitpunkte und Zeilenzahlen beschränken; Frist vertraglich festlegen |
| GAP-DATA-22 | Abgelaufene oder eingelöste Einladungen und abgelaufene oder widerrufene API-Key-Zeilen bleiben ohne Regel bis zum Offboarding liegen | Master v0.2 §04 Auth, §05 | Bereinigung nach Ablauf zuzüglich Audit-Frist; im Datenmodell noch nicht umgesetzt (die Maintenance-Rolle darf Konfiguration heute nur im Offboarding löschen) |

Weitere Lücken mit Bezug zu diesem Inventar sind im Datenmodell beschrieben: GAP-DATA-24 (keine DB-seitige Mandantentrennung im Demo), GAP-DATA-25 (Provider-Schlüssel im Demo), GAP-DATA-08 (Journal), GAP-DATA-10 (Limit-Konfiguration), GAP-DATA-12 (Anzeigedaten), GAP-DATA-16 (Textinhalte in der Konfiguration), GAP-DATA-18 (unveränderbarer Export gegenüber Löschpflicht).

## 8. Abgleich mit dem Inventar des Tracks privacy

| Eintrag Track privacy | Einträge in diesem Inventar |
|---|---|
| D1 Rohprompt, Verlauf, rohe Antwort | DI-01, DI-07, DI-08 |
| D2 Treffertexte, Platzhalter-Zuordnung | DI-03, DI-04 |
| D3 Transformierter Text | DI-06, DI-100 |
| D4 Request-Audit | DI-50 |
| D5 Admin-Audit | DI-51, DI-52 |
| D6 Nutzungsaggregate | DI-54 |
| D7 Identitäten, Mitgliedschaften, Teams | DI-20, DI-21, DI-24, DI-27 |
| D8 Servicekonten, API-Key-Präfix und -Digest | DI-28, DI-29 |
| D9 Policies, mandantenspezifische Muster | DI-38, DI-39 |
| D10 Provider-Konfiguration, Secret-Referenzen | DI-36, DI-37, DI-60 |
| D11 Betriebsmetriken | DI-83 |
| D12 Technische Zugriffsprotokolle | DI-81 |
| D13 Backups, Audit-Export | DI-70, DI-71, DI-73 |
| D14 Chat-Verlauf im Browser | DI-90 |

Im Track privacy nicht einzeln geführt und hier ergänzt: Einladungen und Sessions (DI-22 bis DI-26), Geheimnisse (3.5), Journal (DI-72), Serverlog der Datenbank (DI-82), Traces (DI-84), Crash-Pfade (DI-86), Zähler (DI-88), Daten ausserhalb des Systems (3.9). Abweichend bewertet ist die Ableitung von `actor_ref` (Datenmodell, Abschnitt 9).

## 9. Offene Punkte und Entscheidungen für den Auftraggeber

| Nr. | Frage | Optionen | Empfehlung |
|---|---|---|---|
| 1 | Aufbewahrung von Logs, Zugriffslogs, Metriken und Traces | (a) einheitlich 30 Tage; (b) gestaffelt: Zugriffslogs mit IP-Adresse kurz (z. B. 7 bis 14 Tage), Applikationslogs und Traces 30 Tage, Metriken länger; (c) je Kunde vertraglich | (b) als Standard; die Zahlen sind Vorschläge und mit Track infra und Track privacy abzustimmen |
| 2 | Aufbewahrung von Löschnachweisen (Journal, `platform_events`) nach dem Offboarding | (a) nur bis die Backups abgelaufen sind; (b) feste längere Frist für den Nachweis gegenüber dem Kunden; (c) vertraglich je Kunde | (b), Nachweis nur mit IDs, Zeitpunkten und Zeilenzahlen; Frist juristisch klären |
| 3 | Mandant als Label in Metriken | (a) nie; (b) pseudonyme Mandanten-ID; (c) Slug | (b) nur für wenige Kernmetriken; (c) nicht, weil der Slug den Kunden erkennen lässt |
| 4 | Gespeicherte Testfälle für Policy-Vorschau und Simulation | (a) keine Speicherung; (b) nur von der Plattform gelieferte synthetische Beispiele; (c) Mandant darf eigene Testtexte speichern | (b) im MVP; (c) würde einen Textspeicher einführen und widerspräche dem Grundsatz «kein Rohtextspeicher» |
| 5 | Bereinigung abgelaufener Einladungen und API-Key-Zeilen | (a) bis zum Offboarding behalten; (b) nach Ablauf zuzüglich Audit-Frist löschen | (b) |
| 6 | Pflege dieses Inventars | (a) Dokument von Hand; (b) maschinenlesbare Quelle mit CI-Abgleich gegen das DB-Schema | (b): Jede Spalte ist einem Eintrag zugeordnet, eine neue Spalte ohne Zuordnung bricht den Build |
| 7 | Passwort des Demo-Administrators (DI-121) | (a) Klartext in einer Umgebungsvariable; (b) scrypt-Hash in der Konfiguration, Klartext nur bei der Person, die vorführt; (c) beim ersten Start zufällig erzeugt und einmalig im Terminal angezeigt, gespeichert nur als Hash | (c), ersatzweise (b); (a) nicht, weil Umgebungsvariablen in Prozesslisten, Container-Inspektion und Fehlerberichten sichtbar werden können |

## 10. Auswirkungen auf das Backlog

Alle Tickets sind Vorschläge im Epic DB und schliessen an DB-01 bis DB-20 des Datenmodells an; die endgültige Nummerierung vergibt der Integrator.

| Ticket (Vorschlag) | Inhalt | Betrifft | Abhängigkeit | Done |
|---|---|---|---|---|
| DB-21 | Inventar als maschinenlesbare Quelle im Repository; CI-Abgleich: jede Tabelle und Spalte des Schemas ist einem DI-Eintrag mit Kategorie und Frist zugeordnet | DB-01 | DB-01 | Build bricht bei Spalte ohne Zuordnung |
| DB-22 | Bereinigungsjobs für abgelaufene Sessions, Einladungen und API-Key-Zeilen inklusive passender RLS-Policy für die Maintenance-Rolle | IAM-01 | DB-12, DB-19 | Negativtest: frische Zeilen bleiben, fremder Mandant unberührt |
| DB-23 | Canary-Suchliste für T08 aus diesem Inventar ableiten: je persistentem Speicher (DB, Zähler-Store, Logs, Traces, Backup, Export, Journal) ein Suchschritt | AUD-01, OPS-01 | DB-21 | T08 deckt alle Einträge aus Abschnitt 6 ab |
| DB-24 | Aufbewahrungsfristen für Logs, Metriken, Traces und Löschnachweise festlegen und in der Betriebskonfiguration umsetzen | OPS-01 | Entscheid Nr. 1 und Nr. 2 | Fristen in IaC, im Inventar nachgeführt |
| DB-07 (aus dem Datenmodell) | DB-Parameter für Protokollierung ohne Parameterwerte | OPS-01 | DB-01 | T08 findet keine Canary-Werte im Serverlog |
| D1-13 (Ergänzung, Release D1) | Kanarientest des Demos durchsucht SQLite-Datei samt `-wal`-Datei, stdout/stderr und Browser-Speicher; Prüfung, dass kein Provider-Schlüssel in SQLite steht | D1-13 | D1-09, D1-10 | Canary-Werte aus Prompt und Antwort in keinem der Speicher DI-120 und DI-126 |

## Quellen (Abruf 14.12.2026)

- [Q1] PostgreSQL-Dokumentation, Protokollierungsparameter (`log_parameter_max_length`, `log_parameter_max_length_on_error`, `log_error_verbosity`) — https://www.postgresql.org/docs/16/runtime-config-logging.html
- Alle übrigen Angaben stammen aus der Master-Spezifikation v0.2, aus dem Datenmodell dieses Tracks und aus den genannten Dokumenten der anderen Tracks. Aussagen über das Verhalten einzelner Laufzeiten (Inferenz-Laufzeit, Redis-kompatibler Dienst, Tracing-Bibliotheken) sind als Prüfaufträge formuliert und nicht verifiziert.
